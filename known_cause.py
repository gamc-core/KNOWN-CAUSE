# Known Cause - provider error evidence, classification and bounded messages.
# Preserved-source SHA-256: a4b1cd67108d053e24635a3c1b378a9a99d8f7eae9e29f82e51548e00226515d
# See PROVENANCE.md for derivation and LICENSE for the source notice.

PROVIDER_CREDIT_CODES = frozenset({
    "credit_balance_exhausted",
})


PROVIDER_LIMIT_CODES = frozenset({
    "insufficient_quota", "billing_hard_limit_reached", "quota_exceeded",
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


MESSAGES = {
    'CREDITS_EXHAUSTED': "La llamada al proveedor falló. Se agotaron los créditos de la API.",
    'SPENDING_OR_QUOTA_LIMIT': "El proveedor rechazó la llamada por un límite de gasto o de cuota.",
    'UNSPECIFIED_LIMIT': "El proveedor rechazó la llamada por un límite de uso. Puede ser de frecuencia, de cuota, de gasto o de saldo.",
    'KEY_INVALID': "La llamada al proveedor fue rechazada por un problema de autenticación.",
    'KEY_EXPIRED': "La llamada al proveedor falló. La clave de acceso al proveedor ha vencido.",
    'NO_PERMISSION': "La llamada al proveedor falló. El proveedor no autoriza esta operación.",
    'NO_CONNECTION': "No se pudo establecer conexión con el proveedor.",
    'TIMEOUT': "El proveedor no respondió a tiempo.",
    'PROVIDER_ERROR': "El proveedor respondió con un error.",
}




def _text(value):
    return value if isinstance(value, str) else None


def _status(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _evidence_in(error):
    name = type(error).__name__
    code = _text(getattr(error, "code", None))
    status = _status(getattr(error, "status_code", None))
    if name not in ("APITimeoutError", "APIConnectionError") and status is None and code is None:
        return None
    return {
        "exception": name,
        "code": code,
        "type": _text(getattr(error, "type", None)),
        "status_code": status,
        "source": "exception",
    }


def read_evidence(error, calls=None):
    """What the provider itself said about this failure, or None.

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


def _category_from_code(evidence):
    code = (_text(evidence.get("code")) or "").strip().lower()
    kind = (_text(evidence.get("type")) or "").strip().lower()
    if code in PROVIDER_CREDIT_CODES or kind in PROVIDER_CREDIT_CODES:
        return "CREDITS_EXHAUSTED"
    if code in PROVIDER_LIMIT_CODES or kind in PROVIDER_LIMIT_CODES:
        return "SPENDING_OR_QUOTA_LIMIT"
    if code in PROVIDER_EXPIRED_CODES:
        return "KEY_EXPIRED"
    if code in PROVIDER_INVALID_KEY_CODES:
        return "KEY_INVALID"
    if code in PROVIDER_PERMISSION_CODES:
        return "NO_PERMISSION"
    return None


def classify(evidence):
    """The one category the evidence establishes, or None.

    A status alone is a category and is reported as that category: a 429
    without a recognized code is a limit of unknown kind, and
    a 401 without an expiry code is a key that is no longer valid, not an
    expired one.
    """
    if not evidence:
        return None
    category = _category_from_code(evidence)
    if category:
        return category
    status = _status(evidence.get("status_code"))
    exception = _text(evidence.get("exception"))
    if exception == "APITimeoutError":
        return "TIMEOUT"
    if exception == "APIConnectionError":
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


def explain(error, calls=None):
    """One short human sentence for a failure the provider explained, or None.

    Formed from the evidence already captured, with no further inference and
    no second call: this has to work precisely when the provider cannot be
    reached.  An unexplained failure returns None; any fallback message is the
    caller's responsibility. No persistence or task state is asserted here.
    """
    reason = classify(read_evidence(error, calls))
    if reason is None:
        return None
    return MESSAGES[reason]

