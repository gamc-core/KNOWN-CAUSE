# Known Cause: says why a call to an AI service failed, only when the error proves it.
# MIT License, see LICENSE.

PROVIDER_CREDIT_CODES = frozenset({
    "credit_balance_exhausted",
})

PROVIDER_LIMIT_CODES = frozenset({
    "insufficient_quota", "billing_hard_limit_reached", "quota_exceeded",
})

# These four say which limit was reached.
PROVIDER_PROJECT_SPEND_CODES = frozenset({
    "project_spend_limit_exceeded",
})

PROVIDER_ORGANIZATION_SPEND_CODES = frozenset({
    "organization_spend_limit_exceeded",
})

PROVIDER_API_KEY_SPEND_CODES = frozenset({
    "api_key_spend_limit_exceeded",
})

PROVIDER_ORGANIZATION_USAGE_CODES = frozenset({
    "organization_usage_limit_exceeded",
})

PROVIDER_RATE_CODES = frozenset({
    "rate_limit_exceeded", "slow_down",
})

PROVIDER_EXPIRED_CODES = frozenset({
    "token_expired", "expired_token", "key_expired", "credential_expired",
})

PROVIDER_INVALID_KEY_CODES = frozenset({
    "token_invalidated", "invalid_api_key", "invalid_token",
    "token_revoked", "account_deactivated",
})

PROVIDER_PERMISSION_CODES = frozenset({
    "insufficient_permissions", "permission_denied", "unsupported_country_region_territory",
})

# The declared causes that show a connection problem: the NetworkError family of
# HTTPX and HTTPX2, "an error occurred while interacting with the network".
# Their other errors do not show it by themselves: UnsupportedProtocol and
# LocalProtocolError come from the caller, ProxyError from a proxy, and
# RemoteProtocolError also covers an answer that is not valid HTTP.
CONNECTION_CAUSES = frozenset({
    "ConnectError", "ReadError", "WriteError", "CloseError",
})

# The same for a timeout.  PoolTimeout is left out: it is the wait for a free
# connection inside the caller's own program, and nothing has been sent yet.
TIMEOUT_CAUSES = frozenset({
    "ConnectTimeout", "ReadTimeout", "WriteTimeout",
})

MESSAGES = {
    "en": {
        "CREDITS_EXHAUSTED": "The credit balance for this request to the AI service has run out.",
        "SPENDING_OR_QUOTA_LIMIT": "The AI service rejected the request because of the balance, or because of a spending, quota or usage limit.",
        "PROJECT_SPEND_LIMIT": "The AI service rejected the request because the project reached its spending limit.",
        "ORGANIZATION_SPEND_LIMIT": "The AI service rejected the request because the organization reached its spending limit.",
        "API_KEY_SPEND_LIMIT": "The AI service rejected the request because the API key reached its spending limit.",
        "ORGANIZATION_USAGE_LIMIT": "The AI service rejected the request because the organization reached its usage limit.",
        "RATE_LIMITED": "The AI service rejected the request because of its rate limits.",
        "UNSPECIFIED_LIMIT": "The AI service rejected the request. The cause may be a rate, quota, spending or balance limit, or something else.",
        "KEY_INVALID": "The AI service rejected the request because of an authentication problem.",
        "KEY_EXPIRED": "The credential used to access the AI service has expired.",
        "NO_PERMISSION": "The AI service did not allow this request.",
        "NO_CONNECTION": "There was a connection problem with the AI service.",
        "TIMEOUT": "The request to the AI service timed out.",
        "PROVIDER_ERROR": "The AI service returned an error.",
    },
    "es": {
        "CREDITS_EXHAUSTED": "Se agotó el saldo de créditos para esta solicitud al servicio de IA.",
        "SPENDING_OR_QUOTA_LIMIT": "El servicio de IA rechazó la solicitud por el saldo, o por un límite de gasto, de cuota o de uso.",
        "PROJECT_SPEND_LIMIT": "El servicio de IA rechazó la solicitud porque el proyecto alcanzó su límite de gasto.",
        "ORGANIZATION_SPEND_LIMIT": "El servicio de IA rechazó la solicitud porque la organización alcanzó su límite de gasto.",
        "API_KEY_SPEND_LIMIT": "El servicio de IA rechazó la solicitud porque la clave de API alcanzó su límite de gasto.",
        "ORGANIZATION_USAGE_LIMIT": "El servicio de IA rechazó la solicitud porque la organización alcanzó su límite de uso.",
        "RATE_LIMITED": "El servicio de IA rechazó la solicitud por sus límites de frecuencia.",
        "UNSPECIFIED_LIMIT": "El servicio de IA rechazó la solicitud. La causa puede ser un límite de frecuencia, de cuota, de gasto o de saldo, u otra.",
        "KEY_INVALID": "El servicio de IA rechazó la solicitud por un problema de autenticación.",
        "KEY_EXPIRED": "La credencial de acceso al servicio de IA ha vencido.",
        "NO_PERMISSION": "El servicio de IA no permitió esta solicitud.",
        "NO_CONNECTION": "Hubo un problema de conexión con el servicio de IA.",
        "TIMEOUT": "La solicitud al servicio de IA superó el tiempo de espera.",
        "PROVIDER_ERROR": "El servicio de IA devolvió un error.",
    },
}


def _text(value):
    return value if isinstance(value, str) else None


def _status(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _attribute(error, name):
    try:
        return getattr(error, name, None)
    except Exception:
        return None


def _transport_cause(error):
    # The module matters: Python's tarfile, for one, has a ReadError of its own.
    cause = type(error.__cause__)
    return cause.__name__ if cause.__module__ in ("httpx", "httpx2") else None


def _evidence_in(error):
    name = type(error).__name__
    code = _text(_attribute(error, "code"))
    status = _status(_attribute(error, "status_code"))
    cause = _transport_cause(error) if name in ("APIConnectionError", "APITimeoutError") else None
    if cause is None and status is None and code is None:
        return None
    evidence = {
        "exception": name,
        "code": code,
        "type": _text(_attribute(error, "type")),
        "status_code": status,
        "source": "exception",
    }
    if cause:
        evidence["cause"] = cause
    return evidence


def read_evidence(error, calls=None):
    """What the AI service itself said about this failure, or None.

    Read from the exception and from its declared causes ("raise ... from
    ...").  An exception that was only being handled when this one appeared is
    not a cause.  A recognized code anywhere in that chain comes first; then
    the deepest error with a category; then the first one with any evidence.

    Failing that, read from the last call record; when there is an exception,
    only if the record names its class or that of a cause.  Never read from
    the wording of a message.
    """
    seen = set()
    names = set()
    found = []
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        names.add(type(error).__name__)
        evidence = _evidence_in(error)
        if evidence:
            found.append(evidence)
        error = error.__cause__
    if found:
        with_code = [evidence for evidence in found if _category_from_code(evidence)]
        with_category = [evidence for evidence in found if classify(evidence)]
        return (with_code or with_category or found[:1])[-1]
    for call in list(calls or ())[-1:]:
        recorded = call.get("error") if isinstance(call, dict) else None
        if isinstance(recorded, dict) and (_text(recorded.get("type")) or _text(recorded.get("code"))):
            if names and _text(recorded.get("type")) not in names:
                return None
            return {
                "exception": _text(recorded.get("type")),
                "code": _text(recorded.get("code")),
                "type": None,
                "status_code": None,
                "source": "provider_call_record",
            }
    return None


def _named_limit(value):
    if value in PROVIDER_PROJECT_SPEND_CODES:
        return "PROJECT_SPEND_LIMIT"
    if value in PROVIDER_ORGANIZATION_SPEND_CODES:
        return "ORGANIZATION_SPEND_LIMIT"
    if value in PROVIDER_API_KEY_SPEND_CODES:
        return "API_KEY_SPEND_LIMIT"
    if value in PROVIDER_ORGANIZATION_USAGE_CODES:
        return "ORGANIZATION_USAGE_LIMIT"
    return None


def _category_from_code(evidence):
    code = (_text(evidence.get("code")) or "").strip().lower()
    kind = (_text(evidence.get("type")) or "").strip().lower()
    if _named_limit(code):
        return _named_limit(code)
    if code in PROVIDER_CREDIT_CODES or kind in PROVIDER_CREDIT_CODES:
        return "CREDITS_EXHAUSTED"
    if code in PROVIDER_RATE_CODES:
        return "RATE_LIMITED"
    if code in PROVIDER_LIMIT_CODES or kind in PROVIDER_LIMIT_CODES:
        return "SPENDING_OR_QUOTA_LIMIT"
    if _named_limit(kind):
        return _named_limit(kind)
    if code in PROVIDER_EXPIRED_CODES:
        return "KEY_EXPIRED"
    if code in PROVIDER_INVALID_KEY_CODES:
        return "KEY_INVALID"
    if code in PROVIDER_PERMISSION_CODES:
        return "NO_PERMISSION"
    return None


def classify(evidence):
    """The one category the evidence establishes, or None.

    A recognized code comes before the class name and the status.  Without
    one, a 429 is a limit of unknown kind and a 401 is an authentication
    problem: neither shows which limit was reached or what is wrong with the
    key.  Class names are matched exactly; subclasses do not count.

    APIConnectionError and APITimeoutError are not enough by themselves,
    because OpenAI's library also raises them for failures in the caller's own
    program.  Their declared cause has to be one of CONNECTION_CAUSES or
    TIMEOUT_CAUSES.
    """
    if not evidence:
        return None
    category = _category_from_code(evidence)
    if category:
        return category
    status = _status(evidence.get("status_code"))
    exception = _text(evidence.get("exception"))
    cause = _text(evidence.get("cause"))
    if exception == "APITimeoutError" and cause in TIMEOUT_CAUSES:
        return "TIMEOUT"
    if exception == "APIConnectionError" and cause in CONNECTION_CAUSES:
        return "NO_CONNECTION"
    if status == 429 or exception == "RateLimitError":
        return "UNSPECIFIED_LIMIT"
    if status == 401 or exception == "AuthenticationError":
        return "KEY_INVALID"
    if status == 403 or exception == "PermissionDeniedError":
        return "NO_PERMISSION"
    if status is not None and status >= 500:
        return "PROVIDER_ERROR"
    return None


def explain(error, calls=None, language="en"):
    """One short sentence for this failure, or None.

    The language is "en" or "es"; any other raises ValueError.  Both versions
    say the same.  None means that Known Cause does not recognize the error,
    not that nothing failed.  What to say then is up to the caller.

    A 429 without a recognized code is not None: its message says that the
    cause is not determined.  classify() gives UNSPECIFIED_LIMIT for it.
    """
    if language not in list(MESSAGES):
        raise ValueError(f'Unknown language: {language!r}. Use "en" or "es".')
    category = classify(read_evidence(error, calls))
    if category is None:
        return None
    return MESSAGES[language][category]
