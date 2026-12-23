"""Three simulated errors and what Known Cause says about each one."""
import sys

from known_cause import explain


class ProviderError(Exception):
    pass


EXAMPLES = (
    ("A 429 with a credit code", {"status_code": 429, "code": "credit_balance_exhausted"}),
    ("A 429 without a code", {"status_code": 429}),
    ("An error with no code or status", {}),
)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for title, attributes in EXAMPLES:
        error = ProviderError("simulated error")
        for name, value in attributes.items():
            setattr(error, name, value)
        print(title)
        print("  error:  ", attributes or "nothing Known Cause can use")
        print("  English:", explain(error))
        print("  Spanish:", explain(error, language="es"))
        print()


if __name__ == "__main__":
    main()
