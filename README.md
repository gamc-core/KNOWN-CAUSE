# Known Cause

An error message can explain a failed provider call and still promise something
its component cannot verify: “What you wrote was saved.” Known Cause separates those
responsibilities. Provider error metadata can support a failure category;
it cannot establish whether the calling application saved a request or can
recover a task.

This small Python extraction reads supplied error evidence, classifies known
failures and returns a bounded message. It does not contact a provider.

[Try](#try) · [Use](#use) · [Evidence and categories](#evidence-and-categories) ·
[Verify](#verify) · [Limits](#limits) · [Origin and license](#origin-and-license)

## Try

Python 3.10+ and its standard library; no installation, SDK or credentials:

```text
python -I -S -B examples.py
```

The [three synthetic examples](examples.py) show a known credit error, an
ambiguous error and a credit error carrying an untrusted “saved” flag.
The first and third return `CREDITS_EXHAUSTED` and:

```text
La llamada al proveedor falló. Se agotaron los créditos de la API.
```

The ambiguous error returns `null` for classification and message in the JSON
output. The flag does not add a promise of storage. Messages remain in Spanish,
as in the verified extraction; the guide is in English.

## Use

From a Python program with this directory on its module path:

```python
from known_cause import _provider_failure_evidence, _provider_failure_reason, _provider_failure_message

evidence = _provider_failure_evidence(error)
category = _provider_failure_reason(evidence)
message = _provider_failure_message(error)
```

`error` is a supplied exception object, or `None` when only call records are
available. These names retain the underscores of the extracted helpers.
There is no command-line classifier, adapter or persistence interface.

An optional `calls` iterable of dictionaries supplies a fallback: entries may
contain an `error` dictionary with `type` or `code`. Evidence records expose
`exception`, `code`, `type`, `status_code` and `source`. Inspect
[the implementation](known_cause.py) and [synthetic inputs and expected outputs](tests/cases.json).

## Evidence and categories

The extractor follows exception causes/contexts and then available call records.
It uses codes, status and recognized exception class names, never guesses from
the wording of an exception message. The classifier retains eight categories:
`CREDITS_EXHAUSTED`, `RATE_LIMITED`, `KEY_INVALID`, `KEY_EXPIRED`,
`NO_PERMISSION`, `NO_CONNECTION`, `TIMEOUT` and `PROVIDER_ERROR`.

Explicit credit codes take precedence over a generic 429. Without such a code,
429 maps to `RATE_LIMITED`. `token_invalidated` and a generic 401 map to
`KEY_INVALID`; expiry needs a recognized expiry code. These status-only labels
are inherited classification rules, not independently established root causes.
Messages use those categories; they do not authenticate the supplied evidence.

For `KEY_INVALID`, the message reports an authentication problem. Neither the
category name nor a bare 401 establishes that a previously valid key became
invalid. A recognized expiry code remains distinct from this generic outcome.

If no supported code, class or status matches, classification and message are
`None`. This does not prove that nothing failed. The caller decides how to
communicate an unexplained failure, without inventing a specific cause.

## Verify

From this directory:

```text
python -I -S -B -m unittest discover -s tests -v
```

The suite contains eight test methods, including 17 synthetic cases. It checks
expected evidence, categories and messages; status/code distinctions; unknown
causes; ignored task-state flags; the helper interface; imports; and examples.
There are no private source dependencies. These synthetic checks establish the
expected local behavior; they do not run the original system's historical suite
or establish live provider compatibility.

Local packaging verification uses Windows with Python 3.10.6. Other Python
versions and operating systems have not been tested. Runtime observation during
those runs records no attempted connections; this is scoped observation,
not an operating-system security sandbox or a universal non-interference proof.

## Limits

Known Cause does not verify storage, task completion or recovery, service availability,
human authority, provider identity or the authenticity of supplied metadata.
Use exception objects and call records supplied by trusted application code;
this is not a validator or sandbox for arbitrary objects or malformed JSON.
It neither imports SDKs nor establishes compatibility with every SDK version.
Human evaluation of the messages has not been established. This extraction
does not demonstrate complete functional equivalence with its source environment.

## Origin and license

Implemented with assistance from Codex. Known Cause derives from provider-failure
handling developed within Arquitectura Simbiótica. [Provenance](PROVENANCE.md) identifies
the preserved source and the deliberate message changes.

The whole package is distributed under the MIT License; see [LICENSE](LICENSE).
