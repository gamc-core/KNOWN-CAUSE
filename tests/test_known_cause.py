"""Checks with invented inputs. No provider, key or connection is needed."""
import ast
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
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
            "message": known_cause.explain(error, values["calls"])}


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
                    self.assertIsNone(run_case(case)["message"])

    def test_untrusted_state_flags_are_ignored(self):
        false_flag, true_flag = FIXTURES[-2:]
        self.assertFalse(false_flag["input"]["untrusted_extra_attributes"]["input_preservation_verified"])
        self.assertTrue(true_flag["input"]["untrusted_extra_attributes"]["input_preservation_verified"])
        self.assertEqual(run_case(false_flag), run_case(true_flag))
        self.assertNotIn("guardad", run_case(true_flag)["message"])

    def test_messages_do_not_claim_caller_state(self):
        for message in known_cause.MESSAGES.values():
            for word in ("guardad", "recuperad", "finalizad", "OpenAI"):
                self.assertNotIn(word, message)

    def test_message_interface_has_no_persistence_parameter(self):
        tree = ast.parse((ROOT / "known_cause.py").read_text(encoding="utf-8"))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                        and node.name == "explain")
        self.assertEqual([arg.arg for arg in function.args.args], ["error", "calls"])
        self.assertIsNone(function.args.kwarg)
        self.assertEqual(function.args.kwonlyargs, [])

    def test_examples_print_their_messages_with_accents(self):
        output = io.TextIOWrapper(io.BytesIO(), encoding="ascii")
        with contextlib.redirect_stdout(output):
            load_module("known_cause_examples_test", ROOT / "examples.py").main()
        output.flush()
        printed = output.buffer.getvalue().decode("utf-8")
        self.assertIn(known_cause.MESSAGES["CREDITS_EXHAUSTED"], printed)
        self.assertIn(known_cause.MESSAGES["UNSPECIFIED_LIMIT"], printed)
        self.assertIn("Known Cause:   None", printed)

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
        self.assertEqual(chain(provider_error(status_code=502), provider_error("APITimeoutError")), "TIMEOUT")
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
        message = known_cause.explain(provider_error(status_code=429))
        for possible_cause in ("puede ser", "frecuencia", "cuota", "gasto", "saldo", "otra"):
            self.assertIn(possible_cause, message)
        self.assertNotEqual(message, known_cause.explain(provider_error(status_code=429, code="credit_balance_exhausted")))

    def test_spending_and_quota_limits_do_not_claim_that_credit_ran_out(self):
        for code in ("insufficient_quota", "billing_hard_limit_reached", "quota_exceeded"):
            for error in (provider_error(code=code), provider_error(type=code, status_code=429)):
                with self.subTest(code=code, attributes=vars(error)):
                    self.assertEqual(known_cause.classify(known_cause.read_evidence(error)), "SPENDING_OR_QUOTA_LIMIT")
                    self.assertNotIn("crédito", known_cause.explain(error))

    def check_429_code(self, code, category):
        error = provider_error("RateLimitError", code=code, status_code=429)
        self.assertEqual(known_cause.classify(known_cause.read_evidence(error)), category)

    def test_code_rate_limit_exceeded(self):
        self.check_429_code("rate_limit_exceeded", "RATE_LIMITED")

    def test_code_slow_down(self):
        self.check_429_code("slow_down", "RATE_LIMITED")

    def test_code_organization_spend_limit_exceeded(self):
        self.check_429_code("organization_spend_limit_exceeded", "SPENDING_OR_QUOTA_LIMIT")

    def test_code_project_spend_limit_exceeded(self):
        self.check_429_code("project_spend_limit_exceeded", "SPENDING_OR_QUOTA_LIMIT")

    def test_code_api_key_spend_limit_exceeded(self):
        self.check_429_code("api_key_spend_limit_exceeded", "SPENDING_OR_QUOTA_LIMIT")

    def test_code_organization_usage_limit_exceeded(self):
        self.check_429_code("organization_usage_limit_exceeded", "SPENDING_OR_QUOTA_LIMIT")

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
        messages = known_cause.MESSAGES
        self.assertIn("saldo", messages["SPENDING_OR_QUOTA_LIMIT"])
        self.assertNotIn("establecer", messages["NO_CONNECTION"])
        self.assertNotIn("no respondió", messages["TIMEOUT"])
        self.assertNotIn("clave", messages["KEY_EXPIRED"])

    def test_messages_use_plain_words(self):
        for category, message in known_cause.MESSAGES.items():
            with self.subTest(category=category):
                self.assertIn("servicio de IA", message)
                for word in ("proveedor", "llamada", "falló", "API"):
                    self.assertNotIn(word, message)

    def test_the_readme_matches_the_code(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        table = readme.split("## Categories and messages")[1].split("## How it decides")[0]
        rows = [[cell.strip() for cell in line.strip("|").split("|")]
                for line in table.splitlines() if line.startswith("| `")]
        self.assertEqual({row[0].strip("`"): row[2] for row in rows}, known_cause.MESSAGES)
        for category, when, _ in rows:
            for code in re.findall(r"`([a-z_]+)`", when):
                self.assertEqual(known_cause.classify({"code": code}), category.strip("`"))
        documented = set(re.findall(r"`([a-z_]+)`", " ".join(row[1] for row in rows)))
        recognized = set().union(*(value for name, value in vars(known_cause).items() if name.endswith("_CODES")))
        self.assertEqual(documented, recognized)

        example = readme.split("```python\n")[1].split("```")[0]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(example, "README example", "exec"), {"__name__": "readme_example"})
        self.assertEqual(output.getvalue().strip(), known_cause.MESSAGES["CREDITS_EXHAUSTED"])


if __name__ == "__main__":
    unittest.main()
