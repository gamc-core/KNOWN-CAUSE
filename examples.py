"""Three local, synthetic examples. No provider SDK or credentials."""
import importlib.util
import json
from pathlib import Path


def load_known_cause():
    path = Path(__file__).resolve().parent / "known_cause.py"
    spec = importlib.util.spec_from_file_location("known_cause_example", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SyntheticProviderError(Exception):
    pass


def examples():
    known_cause = load_known_cause()
    known = SyntheticProviderError("Synthetic error")
    known.code = "credit_balance_exhausted"
    known.status_code = 429
    unknown = SyntheticProviderError("An ambiguous synthetic error")
    flagged = SyntheticProviderError("Synthetic error with an untrusted flag")
    flagged.code = "credit_balance_exhausted"
    flagged.status_code = 429
    flagged.input_preservation_verified = True
    rows = []
    for name, error in (("known_code", known), ("insufficient_evidence", unknown),
                        ("untrusted_saved_flag", flagged)):
        evidence = known_cause._provider_failure_evidence(error)
        rows.append({"example": name, "classification": known_cause._provider_failure_reason(evidence),
                     "message": known_cause._provider_failure_message(error)})
    return rows


if __name__ == "__main__":
    print(json.dumps(examples(), ensure_ascii=True, indent=2))
