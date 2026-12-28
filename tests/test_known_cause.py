"""Checks with invented inputs. No provider, key or connection is needed."""
import ast
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
import tarfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FORBIDDEN = {"openai", "httpx", "requests", "socket", "ctypes"}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


before = set(sys.modules)
known_cause = load_module("known_cause_portable_test", ROOT / "known_cause.py")
new_modules = set(sys.modules) - before
OBSERVED = []
FIXTURES = json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8"))["cases"]


def provider_error(name="ProviderError", **attributes):
    error = type(name, (Exception,), {})("synthetic error")
    for key, value in attributes.items():
        setattr(error, key, value)
    return error


def openai_error(name, cause=None):
    """An error like those of OpenAI's library, raised "from" the given cause."""
    error = provider_error(name)
    error.__cause__ = cause
    return error


def transport_error(name, library="httpx"):
    return type(name, (Exception,), {"__module__": library})("synthetic error")


def run_case(case):
    values = case["input"]
    error_type = type(values["exception_class"], (Exception,), {})
    text = "credit_balance_exhausted token_invalidated timeout" if values["mode"] == "text_only" else "Synthetic error"
    error = error_type(text)
    for key, value in values["attributes"].items():
        setattr(error, key, value)
    for key, value in values["untrusted_extra_attributes"].items():
        setattr(error, key, value)
    if values["mode"] == "cause":
        wrapper = Exception("Synthetic wrapper")
        wrapper.__cause__ = error
        error = wrapper
    evidence = known_cause.read_evidence(error, values["calls"])
    return {"evidence": evidence, "classification": known_cause.classify(evidence),
            "message": {language: known_cause.explain(error, values["calls"], language)
                        for language in ("en", "es")}}


class KnownCauseTests(unittest.TestCase):
    def test_17_synthetic_cases(self):
        self.assertEqual(len(FIXTURES), 17)
        self.assertEqual(len({case["id"] for case in FIXTURES}), 17)
        for case in FIXTURES:
            with self.subTest(case=case["id"]):
                actual = run_case(case)
                OBSERVED.append({"id": case["id"], "input": case["input"], "expected": case["expected"],
                                 "obtained": actual, "pass": actual == case["expected"]})
                self.assertEqual(actual, case["expected"])

    def test_no_private_imports_in_core(self):
        tree = ast.parse((ROOT / "known_cause.py").read_text(encoding="utf-8"))
        self.assertFalse(any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in ast.walk(tree)))
        self.assertFalse({name.split(".")[0] for name in new_modules} & FORBIDDEN)

    def test_unknown_returns_no_explanation(self):
        for case in FIXTURES:
            if case["expected"]["classification"] is None:
                with self.subTest(case=case["id"]):
                    self.assertEqual(run_case(case)["message"], {"en": None, "es": None})

    def test_untrusted_state_flags_are_ignored(self):
        false_flag, true_flag = FIXTURES[-2:]
        self.assertFalse(false_flag["input"]["untrusted_extra_attributes"]["input_preservation_verified"])
        self.assertTrue(true_flag["input"]["untrusted_extra_attributes"]["input_preservation_verified"])
        self.assertEqual(run_case(false_flag), run_case(true_flag))
        self.assertNotIn("guardad", run_case(true_flag)["message"]["es"])
        self.assertNotIn("saved", run_case(true_flag)["message"]["en"])

    def test_messages_do_not_claim_caller_state(self):
        for messages in known_cause.MESSAGES.values():
            for message in messages.values():
                for word in ("guardad", "recuperad", "finalizad", "saved", "recovered", "finished", "OpenAI"):
                    self.assertNotIn(word, message)

    def test_message_interface_has_no_persistence_parameter(self):
        tree = ast.parse((ROOT / "known_cause.py").read_text(encoding="utf-8"))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                        and node.name == "explain")
        self.assertEqual([arg.arg for arg in function.args.args], ["error", "calls", "language"])
        self.assertIsNone(function.args.kwarg)
        self.assertEqual(function.args.kwonlyargs, [])

    def test_examples_print_their_messages_with_accents(self):
        output = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        with contextlib.redirect_stdout(output):
            load_module("known_cause_examples_test", ROOT / "examples.py").main()
        output.flush()
        printed = output.buffer.getvalue().decode("utf-8")
        for messages in known_cause.MESSAGES.values():
            self.assertIn(messages["CREDITS_EXHAUSTED"], printed)
            self.assertIn(messages["UNSPECIFIED_LIMIT"], printed)
        self.assertIn("English: None", printed)

    def test_documented_status_fallback_distinctions(self):
        self.assertEqual(known_cause.classify({"status_code": 429}), "UNSPECIFIED_LIMIT")
        self.assertEqual(known_cause.classify({"code": "credit_balance_exhausted", "status_code": 429}), "CREDITS_EXHAUSTED")
        self.assertEqual(known_cause.classify({"code": "token_invalidated", "status_code": 401}), "KEY_INVALID")
        self.assertEqual(known_cause.classify({"status_code": 401}), "KEY_INVALID")
        self.assertEqual(known_cause.classify({"code": "key_expired", "status_code": 401}), "KEY_EXPIRED")

    def test_non_text_fields_are_ignored(self):
        records = ({"type": "HTTPError", "code": 429}, {"type": 5, "code": None},
                   {"type": ["x"], "code": {"y": 1}}, {"type": None, "code": 429})
        for record in records:
            with self.subTest(record=record):
                self.assertIsNone(known_cause.explain(None, [{"error": record}]))
        self.assertIsNone(known_cause.classify({"code": 429, "type": 7, "exception": ["x"]}))
        self.assertEqual(known_cause.classify({"code": 7, "status_code": 503}), "PROVIDER_ERROR")

    def test_only_the_last_call_counts(self):
        failed = {"error": {"type": "ProviderError", "code": "credit_balance_exhausted"}}
        unknown = {"error": {"type": "ProviderError", "code": "not_recognized"}}
        current = type("ProviderError", (Exception,), {})("current failure, no metadata")
        for later in ([{"error": None}], [{"status": "ok"}, {}], [unknown], [None]):
            for error in (None, current):
                with self.subTest(later=later, error=error):
                    self.assertIsNone(known_cause.explain(error, [failed] + later))
        self.assertEqual(known_cause.classify(known_cause.read_evidence(None, [{"error": None}, failed])), "CREDITS_EXHAUSTED")

    def test_a_local_failure_is_not_blamed_on_an_earlier_provider_error(self):
        provider = provider_error(code="credit_balance_exhausted", status_code=429)

        def implicit():
            try:
                raise provider
            except Exception:
                {}["missing key"]

        def suppressed():
            try:
                raise provider
            except Exception:
                raise RuntimeError("disk full") from None

        last_call = [{"error": {"type": "ProviderError", "code": "credit_balance_exhausted"}}]
        for function in (implicit, suppressed):
            for calls in (None, last_call):
                with self.subTest(case=function.__name__, calls=calls):
                    try:
                        function()
                    except Exception as local_failure:
                        self.assertIsNone(known_cause.explain(local_failure, calls))

    def test_a_declared_cause_is_followed(self):
        provider = provider_error(status_code=503)
        wrapper = RuntimeError("request failed")
        wrapper.__cause__ = provider
        self.assertEqual(known_cause.classify(known_cause.read_evidence(wrapper)), "PROVIDER_ERROR")
        wrapper.__cause__ = type("ProviderError", (Exception,), {})("no metadata")
        record = [{"error": {"type": "ProviderError", "code": "key_expired"}}]
        self.assertEqual(known_cause.classify(known_cause.read_evidence(wrapper, record)), "KEY_EXPIRED")

    def test_an_intermediate_error_does_not_hide_the_cause(self):
        def chain(*errors):
            for outer, inner in zip(errors, errors[1:]):
                outer.__cause__ = inner
            return known_cause.classify(known_cause.read_evidence(errors[0]))

        def credit():
            return provider_error(code="credit_balance_exhausted", status_code=429)

        self.assertEqual(chain(provider_error("GatewayError", status_code=502), credit()), "CREDITS_EXHAUSTED")
        self.assertEqual(chain(provider_error("AppError", code="E_UPSTREAM"), credit()), "CREDITS_EXHAUSTED")
        self.assertEqual(chain(provider_error("Wrapper", status_code=True), credit()), "CREDITS_EXHAUSTED")
        self.assertEqual(chain(provider_error(status_code=502), openai_error("APITimeoutError"),
                               transport_error("ReadTimeout")), "TIMEOUT")
        self.assertEqual(chain(provider_error("AppError", code="E_UPSTREAM"), provider_error(status_code=502),
                               credit()), "CREDITS_EXHAUSTED")
        # A recognized code is more specific than a deeper bare status.
        self.assertEqual(chain(credit(), provider_error(status_code=503)), "CREDITS_EXHAUSTED")
        # Nothing recognized: the outermost evidence is kept and nothing is explained.
        self.assertIsNone(chain(provider_error("AppError", code="E_UPSTREAM"), provider_error(status_code=404)))

    def test_a_boolean_is_not_a_status(self):
        self.assertIsNone(known_cause.read_evidence(provider_error(status_code=True)))

    def test_a_429_without_a_recognized_code_names_no_specific_cause(self):
        by_status = known_cause.read_evidence(provider_error(status_code=429))
        by_class = known_cause.read_evidence(None, [{"error": {"type": "RateLimitError"}}])
        for evidence in (by_status, by_class):
            self.assertEqual(known_cause.classify(evidence), "UNSPECIFIED_LIMIT")
        causes = {"en": ("may be", "rate", "quota", "spending", "balance", "something else"),
                  "es": ("puede ser", "frecuencia", "cuota", "gasto", "saldo", "otra")}
        for language, words in causes.items():
            message = known_cause.explain(provider_error(status_code=429), language=language)
            for word in words:
                self.assertIn(word, message)

    def test_spending_and_quota_limits_do_not_claim_that_credit_ran_out(self):
        for code in ("insufficient_quota", "billing_hard_limit_reached", "quota_exceeded"):
            for error in (provider_error(code=code), provider_error(type=code, status_code=429)):
                with self.subTest(code=code, attributes=vars(error)):
                    self.assertEqual(known_cause.classify(known_cause.read_evidence(error)), "SPENDING_OR_QUOTA_LIMIT")
                    self.assertNotIn("crédito", known_cause.explain(error, language="es"))
                    self.assertNotIn("credit", known_cause.explain(error, language="en"))

    def check_429_code(self, code, category):
        error = provider_error("RateLimitError", code=code, status_code=429)
        self.assertEqual(known_cause.classify(known_cause.read_evidence(error)), category)

    def test_a_code_that_names_the_limit_is_told_as_such(self):
        words = {"project_spend_limit_exceeded": ("the project", "spending", "el proyecto", "gasto"),
                 "organization_spend_limit_exceeded": ("the organization", "spending", "la organización", "gasto"),
                 "api_key_spend_limit_exceeded": ("the API key", "spending", "la clave de API", "gasto"),
                 "organization_usage_limit_exceeded": ("the organization", "usage", "la organización", "uso")}
        for code, (who, limit, quien, limite) in words.items():
            # OpenAI's errors also bring type "insufficient_quota": the code is more precise.
            error = provider_error("RateLimitError", code=code, type="insufficient_quota", status_code=429)
            with self.subTest(code=code):
                self.assertEqual(known_cause.explain(error), "The AI service rejected the request because "
                                 f"{who} reached its {limit} limit.")
                self.assertEqual(known_cause.explain(error, language="es"), "El servicio de IA rechazó la solicitud "
                                 f"porque {quien} alcanzó su límite de {limite}.")
                # The type is enough when there is no code, and gives way when there is one.
                by_type = provider_error("RateLimitError", type=code, status_code=429)
                self.assertEqual(known_cause.explain(by_type), known_cause.explain(error))
                by_type.code = "rate_limit_exceeded"
                self.assertEqual(known_cause.classify(known_cause.read_evidence(by_type)), "RATE_LIMITED")
        for code in ("insufficient_quota", "billing_hard_limit_reached", "quota_exceeded"):
            self.check_429_code(code, "SPENDING_OR_QUOTA_LIMIT")

    def test_code_rate_limit_exceeded(self):
        self.check_429_code("rate_limit_exceeded", "RATE_LIMITED")

    def test_code_slow_down(self):
        self.check_429_code("slow_down", "RATE_LIMITED")

    def test_code_organization_spend_limit_exceeded(self):
        self.check_429_code("organization_spend_limit_exceeded", "ORGANIZATION_SPEND_LIMIT")

    def test_code_project_spend_limit_exceeded(self):
        self.check_429_code("project_spend_limit_exceeded", "PROJECT_SPEND_LIMIT")

    def test_code_api_key_spend_limit_exceeded(self):
        self.check_429_code("api_key_spend_limit_exceeded", "API_KEY_SPEND_LIMIT")

    def test_code_organization_usage_limit_exceeded(self):
        self.check_429_code("organization_usage_limit_exceeded", "ORGANIZATION_USAGE_LIMIT")

    def test_the_readme_does_not_tell_people_what_to_do_about_an_error(self):
        readme = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
        for advice in ("has to add", "have to add", "have to wait", "has to pay"):
            self.assertNotIn(advice, readme)

    def test_errors_from_other_libraries_need_adapting(self):
        import urllib.error
        response = type("Response", (), {"status_code": 429})()
        others = [
            urllib.error.HTTPError("http://example.invalid", 429, "Too Many Requests", {}, io.BytesIO()),
            # Without a body, this one raises KeyError when an attribute is missing.
            urllib.error.HTTPError("http://example.invalid", 429, "Too Many Requests", {}, None),
            urllib.error.URLError("no route"),
            # Same shape as in requests: the status is in error.response.
            provider_error("HTTPError", response=response),
            provider_error("ConnectionError", response=None),
            provider_error("Timeout", response=None),
        ]
        for error in others:
            with self.subTest(error=type(error).__name__):
                self.assertIsNone(known_cause.explain(error))
        adapted = provider_error("MyError", status_code=response.status_code, code="slow_down")
        self.assertEqual(known_cause.classify(known_cause.read_evidence(adapted)), "RATE_LIMITED")
        opening = (ROOT / "README.md").read_text(encoding="utf-8").split("## ")[0]
        for name in ("OpenAI's Python library", "`requests`", "`urllib`"):
            self.assertIn(name, opening)

    def test_messages_do_not_claim_more_than_the_error_shows(self):
        english, spanish = known_cause.MESSAGES["en"], known_cause.MESSAGES["es"]
        for messages, category, word in (
                (english, "NO_CONNECTION", "established"), (spanish, "NO_CONNECTION", "establecer"),
                (english, "TIMEOUT", "respond"), (spanish, "TIMEOUT", "respondió"),
                (english, "KEY_EXPIRED", "key"), (spanish, "KEY_EXPIRED", "clave")):
            self.assertNotIn(word, messages[category])
        self.assertIn("balance", english["SPENDING_OR_QUOTA_LIMIT"])
        self.assertIn("saldo", spanish["SPENDING_OR_QUOTA_LIMIT"])

    def test_messages_use_plain_words(self):
        plain = {"en": ("AI service", ("provider", "call", "failed", "API")),
                 "es": ("servicio de IA", ("proveedor", "llamada", "falló", "API"))}
        for language, (service, avoided) in plain.items():
            for category, message in known_cause.MESSAGES[language].items():
                with self.subTest(language=language, category=category):
                    self.assertIn(service, message)
                    for word in avoided:
                        # "API key" is what OpenAI calls the thing that has this limit.
                        if (category, word) != ("API_KEY_SPEND_LIMIT", "API"):
                            self.assertNotIn(word, message)

    def test_no_message_is_missing_in_any_language(self):
        source = (ROOT / "known_cause.py").read_text(encoding="utf-8")
        categories = set(re.findall(r'return "([A-Z_]+)"', source))
        self.assertEqual(set(known_cause.MESSAGES), {"en", "es"})
        for language, messages in known_cause.MESSAGES.items():
            with self.subTest(language=language):
                self.assertEqual(set(messages), categories)
                self.assertTrue(all(message.strip() for message in messages.values()))

    def test_english_is_the_default_and_spanish_is_chosen(self):
        error = provider_error(status_code=503)
        self.assertEqual(known_cause.explain(error), known_cause.MESSAGES["en"]["PROVIDER_ERROR"])
        self.assertEqual(known_cause.explain(error, language="es"), known_cause.MESSAGES["es"]["PROVIDER_ERROR"])

    def test_a_connection_problem_needs_a_transport_error_as_its_cause(self):
        def category(cause):
            return known_cause.classify(known_cause.read_evidence(openai_error("APIConnectionError", cause)))

        for library in ("httpx", "httpx2"):
            for name in ("ConnectError", "ReadError", "WriteError", "CloseError"):
                with self.subTest(library=library, cause=name):
                    self.assertEqual(category(transport_error(name, library)), "NO_CONNECTION")
            for name in ("UnsupportedProtocol", "LocalProtocolError", "RemoteProtocolError", "ProxyError",
                         "DecodingError", "TooManyRedirects", "PoolTimeout"):
                with self.subTest(library=library, cause=name):
                    self.assertIsNone(category(transport_error(name, library)))

        # A local failure, such as a logging hook that breaks before anything is sent.
        for cause in (ValueError("hook failed"), ConnectionError("synthetic error"), None,
                      tarfile.ReadError("same name, another library")):
            with self.subTest(cause=type(cause).__name__):
                self.assertIsNone(category(cause))

        # The text of the cause and a cause that was only being handled prove nothing.
        self.assertIsNone(category(ValueError("httpx.ConnectError")))
        implicit = openai_error("APIConnectionError")
        implicit.__context__ = transport_error("ConnectError")
        self.assertIsNone(known_cause.explain(implicit))

        # A wrapper does not hide it, and a record with only the class name does not show it.
        wrapper = RuntimeError("request failed")
        wrapper.__cause__ = openai_error("APIConnectionError", transport_error("ConnectError"))
        self.assertEqual(known_cause.explain(wrapper), known_cause.MESSAGES["en"]["NO_CONNECTION"])
        self.assertIsNone(known_cause.explain(None, [{"error": {"type": "APIConnectionError"}}]))

    def test_a_timeout_needs_a_transport_error_as_its_cause(self):
        def category(cause):
            return known_cause.classify(known_cause.read_evidence(openai_error("APITimeoutError", cause)))

        for library in ("httpx", "httpx2"):
            for name in ("ConnectTimeout", "ReadTimeout", "WriteTimeout"):
                with self.subTest(library=library, cause=name):
                    self.assertEqual(category(transport_error(name, library)), "TIMEOUT")
            # PoolTimeout: every local connection was busy, so nothing was sent.
            for name in ("PoolTimeout", "TimeoutException", "ConnectError"):
                with self.subTest(library=library, cause=name):
                    self.assertIsNone(category(transport_error(name, library)))
        # Without a cause: a local function that provides the credential took too long.
        for cause in (None, TimeoutError("synthetic error")):
            with self.subTest(cause=type(cause).__name__):
                self.assertIsNone(category(cause))
        self.assertIsNone(known_cause.explain(None, [{"error": {"type": "APITimeoutError"}}]))

    def test_another_language_gives_a_clear_error(self):
        for language in ("fr", "EN", "", None, ["en"]):
            for error in (provider_error(status_code=503), provider_error()):
                with self.subTest(language=language):
                    with self.assertRaises(ValueError) as raised:
                        known_cause.explain(error, language=language)
                    self.assertEqual(str(raised.exception), f'Unknown language: {language!r}. Use "en" or "es".')

    def test_the_readme_says_ai_service(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotRegex(readme, r"(?i)provider(?!_ERROR)")

    def test_the_readme_explains_none_as_the_code_behaves(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        opening = " ".join(readme.split("## ")[0].split())
        self.assertIn("A 429 without a code from the table below gets a message saying that the cause is not determined",
                      opening)
        self.assertIn("An error that Known Cause does not recognize gets `None`", opening)
        self.assertNotIn("If the error does not show the cause, it returns `None`", opening)

        # Every Python example runs as it is.
        messages = known_cause.MESSAGES["en"]
        printed = []
        for example in readme.split("```python\n")[1:]:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                exec(compile(example.split("```")[0], "README example", "exec"), {"__name__": "readme_example"})
            printed.append(output.getvalue().strip())
        self.assertEqual(printed, [messages["CREDITS_EXHAUSTED"], "The request could not be completed.",
                                   messages["SPENDING_OR_QUOTA_LIMIT"]])

        # The fallback after "or" does not appear for a 429 without a code.
        self.assertEqual(known_cause.explain(provider_error(status_code=429)) or "fallback",
                         messages["UNSPECIFIED_LIMIT"])

    def test_the_readme_matches_the_code(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        table = readme.split("## Categories and messages")[1].split("## How it decides")[0]
        rows = [[cell.strip() for cell in line.strip("|").split("|")]
                for line in table.splitlines() if line.startswith("| `")]
        english = [row for row in rows if len(row) == 3]
        spanish = [row for row in rows if len(row) == 2]
        self.assertEqual({row[0].strip("`"): row[2] for row in english}, known_cause.MESSAGES["en"])
        self.assertEqual({row[0].strip("`"): row[1] for row in spanish}, known_cause.MESSAGES["es"])
        for category, when, _ in english:
            for code in re.findall(r"`([a-z_]+)`", when):
                self.assertEqual(known_cause.classify({"code": code}), category.strip("`"))
        documented = set(re.findall(r"`([a-z_]+)`", " ".join(row[1] for row in english)))
        recognized = set().union(*(value for name, value in vars(known_cause).items() if name.endswith("_CODES")))
        self.assertEqual(documented, recognized)

        example = readme.split("```python\n")[1].split("```")[0]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(example, "README example", "exec"), {"__name__": "readme_example"})
        self.assertEqual(output.getvalue().strip(), known_cause.MESSAGES["en"]["CREDITS_EXHAUSTED"])


if __name__ == "__main__":
    unittest.main()
