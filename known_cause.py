# Known Cause - provider error evidence, classification and bounded messages.
# Preserved-source SHA-256: a4b1cd67108d053e24635a3c1b378a9a99d8f7eae9e29f82e51548e00226515d
# See PROVENANCE.md for derivation and LICENSE for the source notice.

PROVIDER_CREDIT_CODES = frozenset({
    "credit_balance_exhausted", "insufficient_quota",
    "billing_hard_limit_reached", "quota_exceeded",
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


PROVIDER_FAILURE_MESSAGES = {
    'CREDITS_EXHAUSTED': "La llamada al proveedor falló. Se agotaron los créditos de la API.",
    'RATE_LIMITED': "La llamada al proveedor falló. El proveedor está limitando la frecuencia de las llamadas.",
    'KEY_INVALID': "La llamada al proveedor fue rechazada por un problema de autenticación.",
    'KEY_EXPIRED': "La llamada al proveedor falló. La clave de acceso al proveedor ha vencido.",
    'NO_PERMISSION': "La llamada al proveedor falló. El proveedor no autoriza esta operación.",
    'NO_CONNECTION': "No se pudo establecer conexión con el proveedor.",
    'TIMEOUT': "El proveedor no respondió a tiempo.",
    'PROVIDER_ERROR': "El proveedor respondió con un error.",
}




def _provider_failure_evidence(error, calls=None):
    """What the provider itself said about this failure, or None.

    Read from the exception and the exceptions it was raised from, and failing
    that from the call record the turn already kept.  Never from how the
    message looked or how long the wait felt.
    """
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        name = type(error).__name__
        code = getattr(error, "code", None)
        status = getattr(error, "status_code", None)
        kind = getattr(error, "type", None)
        if name in ("APITimeoutError", "APIConnectionError") or isinstance(status, int) \
                or isinstance(code, str):
            return {
                "exception": name,
                "code": code if isinstance(code, str) else None,
                "type": kind if isinstance(kind, str) else None,
                "status_code": status if isinstance(status, int) else None,
                "source": "exception",
            }
        error = error.__cause__ or error.__context__
    for call in reversed(list(calls or ())):
        recorded = call.get("error") if isinstance(call, dict) else None
        if isinstance(recorded, dict) and (recorded.get("type") or recorded.get("code")):
            return {
                "exception": recorded.get("type"),
                "code": recorded.get("code"),
                "type": None,
                "status_code": None,
                "source": "provider_call_record",
            }
    return None


def _provider_failure_reason(evidence):
    """The one category the evidence establishes, or None.

    A status alone is a category and is reported as that category: a 429
    without a credit code is a frequency limit, not an exhausted balance, and
    a 401 without an expiry code is a key that is no longer valid, not an
    expired one.
    """
    if not evidence:
        return None
    code = (evidence.get("code") or "").strip().lower() or None
    kind = (evidence.get("type") or "").strip().lower() or None
    status = evidence.get("status_code")
    exception = evidence.get("exception") or ""
    if code in PROVIDER_CREDIT_CODES or kind in PROVIDER_CREDIT_CODES:
        return "CREDITS_EXHAUSTED"
    if code in PROVIDER_EXPIRED_CODES:
        return "KEY_EXPIRED"
    if code in PROVIDER_INVALID_KEY_CODES:
        return "KEY_INVALID"
    if code in PROVIDER_PERMISSION_CODES:
        return "NO_PERMISSION"
    if exception == "APITimeoutError":
        return "TIMEOUT"
    if exception == "APIConnectionError":
        return "NO_CONNECTION"
    if status == 429 or exception == "RateLimitError":
        return "RATE_LIMITED"
    if status == 401 or exception == "AuthenticationError":
        return "KEY_INVALID"
    if status == 403 or exception == "PermissionDeniedError":
        return "NO_PERMISSION"
    if isinstance(status, int) and status >= 500:
        return "PROVIDER_ERROR"
    return None


def _provider_failure_message(error, calls=None):
    """One short human sentence for a failure the provider explained, or None.

    Formed from the evidence already captured, with no further inference and
    no second call: this has to work precisely when the provider cannot be
    reached.  An unexplained failure returns None; any fallback message is the
    caller's responsibility. No persistence or task state is asserted here.
    """
    reason = _provider_failure_reason(_provider_failure_evidence(error, calls))
    if reason is None:
        return None
    return PROVIDER_FAILURE_MESSAGES[reason]

