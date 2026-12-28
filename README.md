# Known Cause

**Says why an AI call failed, only when the error proves it.**

An app that guesses can send people to check their billing when the real cause
was something else. Known Cause names a cause only when the error proves it.
When it does not know, it says so or returns `None`, and your app chooses what
to say.

This error arrives:

```text
status_code = 429
code        = "credit_balance_exhausted"
```

Known Cause says this, in English or in Spanish:

```text
The credit balance for this request to the AI service has run out.
Se agotó el saldo de créditos para esta solicitud al servicio de IA.
```

It is one Python file for people who write programs that call an AI service.
It is useful when a request fails and the program has to tell someone why. It
does not guess:

- A 429 without a code from the table below gets a message saying that the cause
  is not determined.
- An error that Known Cause does not recognize gets `None`.

**It is made for the errors of OpenAI's Python library.** Errors from `requests`
or `urllib` give `None` unless your program
[adapts them](#errors-from-other-libraries).

[Try it](#try-it) · [Two 429 errors](#two-429-errors) ·
[Use it in a program](#use-it-in-a-program) ·
[Categories and messages](#categories-and-messages) ·
[How it decides](#how-it-decides) · [Limits](#limits) · [Tests](#tests) ·
[Origin and license](#origin-and-license)

## Try it

Open a terminal in the folder that contains this README and run:

```text
python examples.py
```

It shows three simulated errors and the answer to each. It needs Python and
nothing else: no installation, key or internet connection.

## Two 429 errors

| The error brings | Known Cause says |
| --- | --- |
| 429 and `credit_balance_exhausted` | The credit balance for this request to the AI service has run out. |
| 429 and no known code | The AI service rejected the request. The cause may be a rate, quota, spending or balance limit, or something else. |

Both arrive with the same status. Only the first one shows that the balance ran
out. The second one does not show the cause, and the message says so: it is a
sentence, not `None`. Neither says who pays for the request or what to do next.

## Use it in a program

Save this as `my_test.py` in the same folder and run `python my_test.py`:

```python
from known_cause import explain


class AIServiceError(Exception):
    status_code = 429
    code = "credit_balance_exhausted"


def call_ai_service():
    raise AIServiceError("simulated error")  # your real call goes here


try:
    call_ai_service()
except AIServiceError as error:
    print(explain(error) or "The request could not be completed.")
```

The text after `or` is yours. It appears when Known Cause returns `None`. **It
does not appear for a 429 without a known code,** because that one gets the
message about an undetermined cause. In your own program, copy `known_cause.py`
next to your code; there is nothing to install.

**To use your own text in that case too,** look at the category. This is a
complete program:

```python
from known_cause import classify, explain, read_evidence


class AIServiceError(Exception):
    status_code = 429  # and no code


def describe(error):
    category = classify(read_evidence(error))
    if category is None or category == "UNSPECIFIED_LIMIT":
        return "The request could not be completed."
    return explain(error)


print(describe(AIServiceError("simulated error")))
```

**For Spanish,** write `explain(error, language="es")`. The default is `"en"`.
Any other language raises `ValueError`.

**If you wrap the error,** write `raise MyError("...") from error`. Without
`from`, Known Cause does not treat the first error as the cause of the second.

**If you keep records instead of exceptions,** pass them as a list of
dictionaries, oldest first: `explain(None, calls)`. Known Cause reads only the
last one.

```python
from known_cause import explain

calls = [{"error": {"type": "RateLimitError", "code": "insufficient_quota"}}]
print(explain(None, calls))
```

Use a list, not a generator: a generator can be read only once. If you pass an
exception as well, the record is used only when the exception gives no evidence
and the record's `type` is its class name or that of a declared cause.

### Errors from other libraries

Known Cause looks for the status in `status_code` and for the code in `code`.
`requests` and `urllib` keep them elsewhere. To adapt one of their errors, raise
an exception of your own with those two attributes, as in the example above:
`status_code` is a number and `code` is text.

## Categories and messages

| Category | When | Message |
| --- | --- | --- |
| `CREDITS_EXHAUSTED` | Code `credit_balance_exhausted` | The credit balance for this request to the AI service has run out. |
| `SPENDING_OR_QUOTA_LIMIT` | Code `insufficient_quota`, `billing_hard_limit_reached` or `quota_exceeded` | The AI service rejected the request because of the balance, or because of a spending, quota or usage limit. |
| `PROJECT_SPEND_LIMIT` | Code `project_spend_limit_exceeded` | The AI service rejected the request because the project reached its spending limit. |
| `ORGANIZATION_SPEND_LIMIT` | Code `organization_spend_limit_exceeded` | The AI service rejected the request because the organization reached its spending limit. |
| `API_KEY_SPEND_LIMIT` | Code `api_key_spend_limit_exceeded` | The AI service rejected the request because the API key reached its spending limit. |
| `ORGANIZATION_USAGE_LIMIT` | Code `organization_usage_limit_exceeded` | The AI service rejected the request because the organization reached its usage limit. |
| `RATE_LIMITED` | Code `rate_limit_exceeded` or `slow_down` | The AI service rejected the request because of its rate limits. |
| `UNSPECIFIED_LIMIT` | 429, or `RateLimitError` | The AI service rejected the request. The cause may be a rate, quota, spending or balance limit, or something else. |
| `KEY_INVALID` | Code `token_invalidated`, `invalid_api_key`, `invalid_token`, `token_revoked` or `account_deactivated`; 401, or `AuthenticationError` | The AI service rejected the request because of an authentication problem. |
| `KEY_EXPIRED` | Code `token_expired`, `expired_token`, `key_expired` or `credential_expired` | The credential used to access the AI service has expired. |
| `NO_PERMISSION` | Code `insufficient_permissions`, `permission_denied` or `unsupported_country_region_territory`; 403, or `PermissionDeniedError` | The AI service did not allow this request. |
| `NO_CONNECTION` | `APIConnectionError` whose declared cause is `ConnectError`, `ReadError`, `WriteError` or `CloseError` from HTTPX or HTTPX2 | There was a connection problem with the AI service. |
| `TIMEOUT` | `APITimeoutError` whose declared cause is `ConnectTimeout`, `ReadTimeout` or `WriteTimeout` from HTTPX or HTTPX2 | The request to the AI service timed out. |
| `PROVIDER_ERROR` | 500 or higher | The AI service returned an error. |

Anything else gives `None`, including 400, 402, 404 and 408, and Python's own
`ConnectionError` and `TimeoutError`.

`KEY_INVALID` also covers a 401 without a code. That shows that authentication
failed, not that the key itself is wrong. `UNSPECIFIED_LIMIT` covers every 429
without a code from the table, even when the cause turns out not to be a limit:
it means that the cause is not determined.

In Spanish:

| Category | Message |
| --- | --- |
| `CREDITS_EXHAUSTED` | Se agotó el saldo de créditos para esta solicitud al servicio de IA. |
| `SPENDING_OR_QUOTA_LIMIT` | El servicio de IA rechazó la solicitud por el saldo, o por un límite de gasto, de cuota o de uso. |
| `PROJECT_SPEND_LIMIT` | El servicio de IA rechazó la solicitud porque el proyecto alcanzó su límite de gasto. |
| `ORGANIZATION_SPEND_LIMIT` | El servicio de IA rechazó la solicitud porque la organización alcanzó su límite de gasto. |
| `API_KEY_SPEND_LIMIT` | El servicio de IA rechazó la solicitud porque la clave de API alcanzó su límite de gasto. |
| `ORGANIZATION_USAGE_LIMIT` | El servicio de IA rechazó la solicitud porque la organización alcanzó su límite de uso. |
| `RATE_LIMITED` | El servicio de IA rechazó la solicitud por sus límites de frecuencia. |
| `UNSPECIFIED_LIMIT` | El servicio de IA rechazó la solicitud. La causa puede ser un límite de frecuencia, de cuota, de gasto o de saldo, u otra. |
| `KEY_INVALID` | El servicio de IA rechazó la solicitud por un problema de autenticación. |
| `KEY_EXPIRED` | La credencial de acceso al servicio de IA ha vencido. |
| `NO_PERMISSION` | El servicio de IA no permitió esta solicitud. |
| `NO_CONNECTION` | Hubo un problema de conexión con el servicio de IA. |
| `TIMEOUT` | La solicitud al servicio de IA superó el tiempo de espera. |
| `PROVIDER_ERROR` | El servicio de IA devolvió un error. |

## How it decides

1. A code from the table comes first, whatever the status or the class.
2. Without one, `APITimeoutError` and `APIConnectionError` come next, each with a
   cause from the table, and then the status and the other class names.
3. If the error has declared causes, Known Cause reads them all. A code from the
   table wins over a status; between equals, the deepest cause wins.

Class names must match exactly; a subclass with another name is not
recognized. In an exception, `RateLimitError`, `AuthenticationError` and
`PermissionDeniedError` need a status or a code beside them. In a call record,
the name is enough.

`APIConnectionError` and `APITimeoutError` are not enough, in an exception or in
a record. OpenAI's library may also raise them when something fails in your own
program before anything is sent. Known Cause looks at their declared cause, the
error they were raised from. HTTPX and HTTPX2 are the libraries that OpenAI's
library uses to connect. The table has the errors that they define as network
errors, and three of their timeouts. Their other errors give `None`:

- `UnsupportedProtocol` and `LocalProtocolError` come from the program that makes
  the request.
- `ProxyError` comes from a proxy.
- `RemoteProtocolError` covers a connection that was closed too soon, but also an
  answer that is not valid HTTP.
- `PoolTimeout` is a wait for a free connection inside your own program.

`type` means two things. In an exception it is the AI service's error type: Known
Cause compares it with the credit, spending and quota codes, and only if there
is also a status or a code. The four codes that name one limit come before the
type: OpenAI may send `project_spend_limit_exceeded` with the type
`insufficient_quota`, and the code is more precise. In a call record, `type` is
the name of the exception's class.

Known Cause never reads the text of the error message.

## Limits

- Known Cause trusts what it receives. It does not check that the error came from
  an AI service, so give it only errors from that request.
- `NO_CONNECTION` and `TIMEOUT` say that communication failed, not who caused it.
  They can also come from your computer's settings, a proxy or the network.
- If your own code runs inside a request, for example in an event hook, and makes
  another request with HTTPX that fails, Known Cause cannot tell that failure
  from one of the AI service.
- The class names in the table are those of OpenAI's Python library, HTTPX and
  HTTPX2. `slow_down` and the codes that end in `_limit_exceeded` come from
  [OpenAI's error guide](https://developers.openai.com/api/docs/guides/error-codes),
  read on 23 December 2026. Another service may use names and codes that Known
  Cause does not recognize.
- It has not been tested with live errors from any AI service. It has been tested
  with errors that OpenAI's library produced on one computer, against local test
  servers: openai 2.53.0 with httpx 0.28.1, and openai 3.76.1 with httpx2 2.14.0.
  Other versions may raise their errors in another way.
- It does not say whether anything was saved or can be recovered.
- Its tests have been run only with Python 3.10.6 on Windows, and with Python
  3.12.3 on Ubuntu 24.04.5 over WSL2.
- No study has checked how people understand the messages.

## Tests

From the same folder:

```text
python -m unittest discover -s tests
```

All the inputs are invented. The first 17 are in [cases.json](tests/cases.json).

## Origin and license

Known Cause comes from a system developed within Arquitectura Simbiótica.
[Provenance](PROVENANCE.md) tells where it comes from and who did what.

The code, documentation, examples and tests are all under the
[MIT License](LICENSE).
