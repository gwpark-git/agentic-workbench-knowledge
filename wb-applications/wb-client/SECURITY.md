# Security policy

Review each release's exact source, wheel, source archive and transport
configuration before using it on a Host. The researcher or repository
maintainer owns release approval and private handling of security reports.
For this candidate use the existing private review channel. A public disclosure
contact and supported production releases must be designated at publication.

| Boundary | Trust and enforcement |
| --- | --- |
| Host Client | Trusted code with ordinary process permissions. Explicit text context only, closed responses, bounded subprocess and byte I/O. Remote results and code are untrusted data. |
| Remote Endpoint | Independently authenticates through its deployment and authorizes operations, profiles, threads, principal receipts and artifacts. An authenticated general SSH shell has broader permissions. |
| Sandbox Workbench | Owns native execution, approval, identity and effects inside its permissions. Actual mounts and process isolation matter independently of protocol checks. |

The Client handles malformed and conflicting replies as protocol failures and
keeps known identities. It does not infer a successful mutation or replay an
uncertain one. Transport timeouts do not cancel native work. The Client provides
no reverse execution channel, local file collection, notebook/kernel inspection,
environment export, automatic generated code execution, package install or updater.
Explicit context can be sent to the Sandbox and to the configured model provider.

Trust the selected OpenSSH binary and, for Sandbox SSH, the chosen absolute
sbx executable, daemon, daemon communication path, reported key material and
explicit connection configuration. The Client fixes both helper subcommands
and the remote command. OpenSSH consults selected authentication/trust material.
Sandbox mode passes explicit HOME to the child for sbx state. SSH identity and
Endpoint authorization require separate verification. The code cannot establish
the actual restricted account or Host mount configuration by itself.

Python 3.11+ and its standard library suffice for the Python package. OpenSSH and
optional sbx are external trusted tools. Source builds run the declared
setuptools backend in a reviewed environment. Evaluate every new dependency,
build input or executable argument in the release review. A virtual environment
isolates dependencies and has ordinary Host user permissions.

Verify publication artifact membership, hashes against an independently
trusted release record, wheel RECORD and source identity. Install a reviewed
wheel with no dependency resolution from an approved Host-only location.
Follow the full Host review and staged verification procedures before execution.
If a release is vulnerable, issue an explicitly versioned reviewed fix and
document affected versions, mitigation and compatibility impact. Users select and
approve updates. A digest authenticates only when its provenance is trusted.

[Host review](docs/HOST_REVIEW.org) · [Deployment and limitations](docs/VERIFICATION.org) ·
[Public wire contract](protocol/v1/CONTRACT.md)
