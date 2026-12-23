# Provenance

[Known Cause](README.md) derives from provider-failure handling developed within
Arquitectura Simbiótica. Gonzalo Montero (GAMC) directs
this extraction; Codex assisted its implementation and packaging.
No independent adversarial review is claimed here.

The preserved implementation has SHA-256
`a4b1cd67108d053e24635a3c1b378a9a99d8f7eae9e29f82e51548e00226515d`.
The earlier independent version has SHA-256
`1eea7cc562ca6e63bb9eadbb206747cae9874e11c1e3bec5b6be9af9b82608b8`.
Private historical sources and execution reports are not included. Portable
tests use synthetic inputs; they are not the historical source test suite.

Evidence extraction, classification priorities, code sets and categories remain
unchanged. The independent extraction removed unconditional claims of saved
human input, caller availability and an unsupported provider identity. This
package further bounds the `KEY_INVALID` message to an authentication problem:
a generic 401 does not prove a particular key's history. No persistence or
recovery mechanism was added. Unknown causes still return `None`.

[LICENSE](LICENSE) is the MIT License. Its copyright line names Gonzalo Montero
(GAMC), the public name used throughout this package.
