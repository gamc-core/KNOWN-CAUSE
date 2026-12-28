# Where Known Cause comes from

[Back to Known Cause](README.md)

Known Cause was part of a system developed within Arquitectura Simbiótica. There
it turned the errors of an AI service into a sentence for the person using the
system. This package is that part, separated so that it works on its own.

Gonzalo Montero (GAMC) created and directs the project. Gonzalo Montero (GAMC)
decided what to extract, what to correct, the name and the license. Codex and
Claude Code, two AI tools, wrote and reviewed the code under that direction.

## Before this repository

Codex prepared the package in three stages in December 2026:

| Stage | What Codex did |
| --- | --- |
| 1 · 4 December | Copied three functions and their constants from that system without changes. One test showed a message claiming that the person's text had been saved, which the package cannot know. |
| 2 · 18 December | Removed that claim, and the mentions of that system's assistant and of a specific service. Wrote 17 test cases with invented data. |
| 3 · 18 December | Prepared the package and its documentation. Changed the message for a 401, which said that the key was no longer valid. |

Claude Code reviewed the result on 18 December. It ran the tests and 19 probes
of its own, and reported five defects and five risks. The tests passed because
they did not cover those cases.

## In this repository

The first commit is the stage 3 package with its public names and its license
stated. Its earlier history took place elsewhere and is not reproduced here.

Claude Code made the changes that follow, on 23 December 2026. Each one has its
own commit, with a test where behavior changed:

- An error code that is not text no longer breaks the program.
- A failure in the caller's own code is not blamed on an earlier error from the
  AI service.
- Only the last call record is used.
- An intermediate error no longer hides the code sent by the AI service.
- A 429 without a recognized code no longer names a cause.
- Spending and quota limits are no longer reported as exhausted credit.
- The limit codes that OpenAI documents for a 429 are recognized.
- The functions have public names, and the documentation was rewritten.
- The guide says which library's errors it is made for.

The messages changed too. They were only in Spanish and spoke of "el proveedor".
They now come in English, the default, and in Spanish, and say "the AI service"
and "el servicio de IA". Several were narrowed after reading OpenAI's guides,
because they said more than the error shows.

The reviewer of 18 December and the author of these changes are the same tool.
That review does not cover this version.

## After an independent review

On 28 December 2026, an independent review made with Codex examined the result.
Codex had prepared the first three stages, but took no part in the changes of
23 December. The review found three problems:

- A failure in the caller's own program could be explained as a connection
  problem with the AI service.
- Four codes that say which limit was reached all got the same general message.
- The README said that an error without a known cause always gives `None`, but a
  429 without a code gets a message.

Claude Code reproduced the three and corrected them the same day, each in its own
commit with a test. While doing so it found that timeouts had the first problem
too, and corrected that as well. The independent review took place before these
corrections and does not cover them.

## The local history

The commits of 23 December 2026 were rebuilt twice that day, before any
publication: to use the public name and the identity below, and to remove
internal names. Their order, dates and corrections were kept. The later commits
were added after them, without rebuilding anything.

`Known Cause Executor <known-cause-executor@local.invalid>` is the local Git
identity of these commits. It is not a person or an account. Claude Code made
them, as the `Co-Authored-By` line in each one says.

The original files, the working reports and the review are not included.
