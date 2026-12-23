# Where Known Cause comes from

[Back to Known Cause](README.md)

Known Cause was part of a system developed within Arquitectura Simbiótica. There
it turned the errors of an AI service into a sentence for the person using the
system. This package is that part, separated so that it works on its own.

Gonzalo Montero (GAMC) created and directs the project. He decided what to
extract, what to correct and under which license. Codex and Claude Code, two AI
tools, wrote and reviewed the code under his direction.

## Before this repository

Codex prepared Known Cause in three stages in December 2026:

| Stage | What Codex did |
| --- | --- |
| 1 · 4 December | Copied three functions and their constants from that system without changes. One test showed a message claiming that the person's text had been saved, which Known Cause cannot know. |
| 2 · 18 December | Removed that claim, and the mentions of that system's assistant and of a specific provider. Wrote 17 test cases with invented data. |
| 3 · 18 December | Prepared the package and its documentation. Changed the message for a 401, which said that the key was no longer valid. |

Claude Code reviewed the result on 18 December. It ran the tests and 19 probes
of its own, and reported five defects and five risks. The tests passed because
they did not cover those cases.

## In this repository

The first commit is the stage 3 package with the attribution and license
wording corrected. Its earlier history took place elsewhere and is not
reproduced here.

Claude Code made the corrections that follow, on 23 December 2026. Each one has
its own commit, with a test where behavior changed:

- An error code that is not text no longer breaks Known Cause.
- A failure in the caller's own code is not blamed on an earlier provider error.
- Only the last call record is used.
- An intermediate error no longer hides the provider's code.
- A 429 without a recognized code no longer names a cause.
- Spending and quota limits are no longer reported as exhausted credit.
- The functions have public names, and the documentation was rewritten.
- The limit codes that OpenAI documents for a 429 are recognized.

`Known Cause Executor <known-cause-executor@local.invalid>` is the local Git identity used for
these commits. It is not a person or an account. Claude Code made them, as the
`Co-Authored-By` line in each one says.

These commits were rebuilt once, on the same day and before any publication, to
use that identity and to describe the source system without naming it. Their
order, dates and corrections were kept.

The reviewer of 18 December and the author of these corrections are the same
tool. That review does not cover this version.

The original files, the working reports and the review are not included.
