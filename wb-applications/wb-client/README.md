# wb-client

A small independently installable Python client for the restricted **wb** stdio
endpoint. It needs Python 3.11+ and the standard library. The SSH transport needs
a POSIX OpenSSH client and explicitly selected connection/authentication inputs.
It imports no Sandbox wb runtime, Codex, Profile files, Jupyter or science package.

## Start here

- [Full English user manual](docs/USER_MANUAL.html) for installation, a first
  read-only call, and approved request submission and reconnection.
  [Editable Markdown source](docs/USER_MANUAL.md)
- [Practical verification worksheet](docs/PRACTICE_TESTS.html) and
  [personal sine example](examples/personal_sine.py).
- [Reveal.js summary](docs/SUMMARY.html) and [PDF summary](docs/SUMMARY.pdf).
- [Direct user review](docs/HOST_REVIEW.org) for reviewing the exact edition
  before installing or running Host code. Keep the reviewed copy and venv
  outside Sandbox-writable mounts.

The package is optional. Existing wb/terminal workflows work independently.
The review inventory, LICENSE, notices, examples and tests travel with an
independent source copy. Use the inventory to exclude local metadata and build
products. The linked Org documents are plain text in Emacs org-mode syntax.
Headings begin with `*` or `**`, links use `[[file:path][label]]`, and lines
such as `#+title:` are metadata. Any text editor can read them.

Version 0.2 adds `parse_generated_result(text)`, `request.generated(item_id=None)`
and no-I/O `client.capabilities()`. Structured code stays inert; exact source and
native-message provenance remain separate from agent-reported validation.
Run `python3 -B examples/generated_result.py` for a pure, connection-free example.
The wire remains v1. The optional Sandbox `wb_python.LocalTransport` can serve
the same Client API without becoming a Host package dependency. Host catalog,
approval replies, cancellation and Session creation remain unsupported.

Version 0.2.5 includes selected Thread settings in the optional connection projection. Version 0.2.4 adds [negotiated Notebook capacity and public request activity](protocol/v2/CONTRACT.md). Version 0.2.3 validates ACK and error evidence and pins observed terminal
messages and Artifact descriptors. SandboxSSHTransport accepts an explicitly
selected sbx executable and connection settings. The package stays on wire v1.
Use examples/reconnect.py with `direct` for explicit key and trust files, or
`sandbox` for sbx helpers and explicit sbx state.
[Staged verification](docs/VERIFICATION.org) documents source-only read/submit/result
probes in `verification/`, excluded from the wheel. Review/copy the selected edition
outside Sandbox mounts before Host use. `wait()` is polling, not a hard I/O deadline.

[API](docs/API.org) · [Security policy](SECURITY.md) · [Release ownership](docs/RELEASE.org) ·
[Public contract v1](protocol/v1/CONTRACT.md) · [Changelog](CHANGELOG.md) ·
[Wire compatibility](docs/COMPATIBILITY.org) · [Examples](examples/reconnect.py) ·
[License](LICENSE)

Earlier source and documentation were AI-generated with OpenAI Codex.
The model used for those earlier editions was unverified.
Project direction: Gunwoo Park.

Documentation workflow applied **wb-plugins Publication Support**, using its
Documentation System skill (0.5.4) and the local documentation rule revision.
[Documentation provenance](docs/USER_MANUAL.html#documentation-provenance)
