# wb-client user manual

**Python package 0.2.3 · Wire protocol v1**

Use `wb-client` from a Host Python process to list approved workbench Profiles
and, when authorized, submit a request to an existing Sandbox Thread and retrieve
its result. Start with an offline installation check and one Profile-list call.

[Practice tests](PRACTICE_TESTS.html) · [Summary slides](SUMMARY.html) ·
[Summary PDF](SUMMARY.pdf) · [Python API](API.org) ·
[Deployment and verification](VERIFICATION.org)

## Where things run

```text
Host Python                         Docker Sandbox
+----------------------+            +-----------------------------------+
| wb_client            |  SSH/JSON  | wb-python-endpoint                |
| selected text only   | ---------> | account and operation policy      |
| inert text and bytes | <--------- | existing wb Profile/Thread/Agent  |
+----------------------+            +-----------------------------------+
```

The Sandbox owns the Thread, queue, Agent execution, approvals and results.
Your Host process supplies the message and any context strings you select.
The Client does not collect Host files, notebook cells, kernel variables or
environment variables as context. Returned code and artifacts are data. Each
standard transport exchange invokes OpenSSH with the fixed
`wb-python-endpoint` command. An ordinary SSH login may have broader account
rights. The operator must review the actual account, fixed command binding and
endpoint policy before a live test. Existing Sandbox wb workflows can run
independently of the Host Client.

## 1. Review and install on the Host

You need Python 3.11 or later with `venv` and pip. The package has no Python
runtime dependencies. Live access also requires POSIX OpenSSH at
`/usr/bin/ssh` and one approved route. Docker Sandbox mode uses a separately
trusted `sbx` executable and its existing daemon and Host state.

Read the [Host review procedure](HOST_REVIEW.org) before installing. Review
the exact wheel and its source, then manually copy the wheel and any separately
reviewed examples to a Host-owned directory outside all Sandbox-writable mounts.
Verify this boundary against the actual mount configuration. A venv isolates
dependencies. The installed package still runs with the Host user's permissions.

Run the following in a fresh Host terminal after the review. Replace the
directory and digest placeholders with your own reviewed values. Obtain the
approved digest through a trusted record independent of the copied wheel. The
SHA-256 check confirms byte identity with that record.

```sh
cd /path/to/host-only/wb-client-review || exit 1
WB_CLIENT_WHEEL=wb_client-0.2.3-py3-none-any.whl
WB_CLIENT_APPROVED_SHA256=replace_with_the_approved_wheel_sha256
python3 -I - "$WB_CLIENT_WHEEL" "$WB_CLIENT_APPROVED_SHA256" <<'PY' || exit 1
import hashlib
import sys
from pathlib import Path

actual = hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()
if actual != sys.argv[2]:
    raise SystemExit(f"Wheel SHA-256 mismatch. Observed {actual}")
print(f"Wheel SHA-256 verified: {actual}")
PY
python3 -I -m venv .venv || exit 1
.venv/bin/python -I -m pip install --no-index --no-deps "./$WB_CLIENT_WHEEL" || exit 1
.venv/bin/python -I -B -c 'import wb_client; print(wb_client.__version__); print(wb_client.__file__)'
```

Expect `0.2.3` and a module path under the new `.venv`. This check uses a local
wheel and makes no SSH exchange. If the hash, version or path is unexpected,
stop and correct the artifact or environment before proceeding. If you also have
the reviewed source checkout, `python3 -B -m unittest discover -s tests -v`
from that checkout runs the local and synthetic Client tests. Run them only in
an environment approved for their local subprocesses. They establish no live
Host connection. The pure [generated-result example](../examples/generated_result.py)
can run offline with `/path/to/host-only/wb-client-review/.venv/bin/python -I -B
examples/generated_result.py` from the reviewed source root. Its output includes
`inert_text_only` and `independently_verified: false`.

## 2. Make the first read-only call

First confirm that the Sandbox operator has deployed the `wb-python`
Endpoint and allowed `profile.list` for the intended account and Profile.
Installing this Host Client wheel supplies the caller. The separate
`wb-python` package supplies `wb-python-endpoint` inside the Sandbox.

For an existing Docker Sandbox, the operator can check the command lookup
from the Host. Replace `ExampleSandbox` with the actual Sandbox name.

```sh
sbx exec ExampleSandbox sh -c 'command -v wb-python-endpoint'
```

A path shows that the command resolves in the exec environment. If no path
is printed, check whether the reviewed `wb-python` distribution is installed
in the intended Sandbox Python environment and whether its executable is
available there. A virtual environment outside that shell's `PATH` can
still be used through an absolute path in the approved SSH binding.

The operator must separately check the authenticated SSH path. It must
launch the fixed Endpoint with the trusted private policy selected inside the
Sandbox. The Endpoint's `--policy` is a deployment argument. The Host sends
the structured request over stdio. For the first read, permit only
`profile.list` and the selected Profile, without admitting any native
Thread. The Endpoint reads one request, replies and exits. The existing SSH
transport starts it for each call. Use the [deployment checklist](VERIFICATION.org)
before attempting the live read.

Run the example from the Host-only installation directory. Save this block as
`connection.py`, fill in the operator-supplied settings, and run
`.venv/bin/python -B connection.py` from that directory.

```python
from wb_client import Client, ClientError, SandboxSSHTransport


def make_client():
    return Client(SandboxSSHTransport(
        "ExampleSandbox.sbx",
        user="_default_user_",
        hostname="examplesandbox.sbx",
        port=22,
        sbx_executable="/opt/homebrew/bin/sbx",
        sbx_home="/absolute/path/to/approved/sbx-state-home",
    ))


if __name__ == "__main__":
    try:
        with make_client() as client:
            print([profile.name for profile in client.profiles()])
    except ClientError as error:
        raise SystemExit(f"{error.code}: {error.message}") from None
```

These settings illustrate the adapter for the reported Docker `sbx` 0.54 route.
Use the approved Sandbox target, effective SSH user, hostname and port.
`sbx_home` is the absolute Host home needed by the selected tool for existing
daemon state. Set `host_key_alias` only when the approved route uses one.
The adapter reads no ambient SSH configuration. OpenSSH invokes the selected
`sbx` binary through fixed proxy and known-hosts helpers. The Host must trust
that binary, the daemon and its Host key source.

For an approved **direct SSH** deployment, replace the imports and factory above
with this block and keep the same `if __name__` block. Obtain the direct address,
account and trust/key file paths from the operator.

```python
from wb_client import Client, ClientError, SSHTransport


def make_client():
    return Client(SSHTransport(
        "sandbox.example",
        user="approved-account",
        port=22,
        known_hosts="/absolute/path/to/approved/known_hosts",
        identity_file="/absolute/path/to/approved/identity_key",
    ))
```

Constructing the Client is local. The first exchange is `client.profiles()`;
`client.connect()` would perform the same Profile-list check. Expect a Python
list of visible Profile names. An empty list indicates an empty visible scope.
On `operation_not_authorized`, have the operator check the account's endpoint
policy. For transport or trust failures, check the approved local tool, host key
source and account-to-endpoint binding. Keep the strict Host key checks enabled.

For a staged check with JSON output, use the separately reviewed
[Host probe](../verification/host_probe.py). Copy it beside `connection.py`
and run the following instead of the Python example, using the same approved
route values. It returns the version and `profiles` on success or structured
error metadata and exit code 3 on a Client error. Adding `--profile NAME`
requests a separate `profile.inspect` call and requires its own admission.

```sh
.venv/bin/python -I -B host_probe.py read --transport sandbox \
  --host ExampleSandbox.sbx --user _default_user_ --hostname examplesandbox.sbx \
  --port 22 --sbx-executable /opt/homebrew/bin/sbx \
  --sbx-home /absolute/path/to/approved/sbx-state-home
```

Keep probe output on the Host until you review it for sharing. The deployment
checklist covers the expected account, Profile and endpoint checks.
[Staged verification](VERIFICATION.org)

## 3. Select a Thread and submit one approved request

The first read-only check ends above. Continue only with an expressly approved
synthetic request and an existing Profile and Thread selected for submission.
The endpoint must admit `session.attach` and `request.submit`. The optional
`profile.inspect` and `session.list` operations have their own admission. If
approved, run this discovery block in `.venv/bin/python -B` from the same
directory. Replace the example Profile name with the one you intend to inspect.
Ask the operator for the exact Thread ID if there is no suitable visible Thread
or listing is unavailable.

```python
from connection import make_client

with make_client() as client:
    print(client.profile("approved-profile").inspect())
    for session in client.sessions():
        print(session.profile, session.thread_id)
```

Save the following as `submit_request.py` beside `connection.py`. Run
`.venv/bin/python -B submit_request.py` once and supply the operator-confirmed
values. The only model input in this example is the fixed synthetic message and
one explicit context string. A stateless connection may leave a Thread
unloaded. When it needs same-Thread resume and `session.resume` is approved,
use `resume=True` **inside the submit call**.

```python
import json

from connection import make_client
from wb_client import ClientError

profile = input("Approved Profile name: ").strip()
thread = input("Approved native Thread ID: ").strip()
if not profile or not thread:
    raise SystemExit("A Profile and Thread are required.")

try:
    with make_client() as client:
        session = client.attach(profile, thread)
        request = session.submit(
            "Return the square of 7 and explain the calculation.",
            context=["Use a synthetic scalar example."],
        )
        print(json.dumps({"handle": request.handle, "native": request.native}))
except ClientError as error:
    print(json.dumps(error.as_dict()))
    raise SystemExit(1) from None
```

A returned handle and native queue acknowledgement establish submission.
Record the handle and native IDs in your Host-only notes, then let the Python
process exit. The Sandbox may start the Turn automatically. If the request
remains queued, ask the operator whether an explicit start is needed and
admitted. The staged probe has no start action.

For an explicit approved `request.start` after native queue/idle checks, use
the existing handle. An independently approved same-Thread resume uses the
existing Session reference. These snippets are separate actions. Run only the
one the operator approved. Both start from the same Host-only directory.

```python
from connection import make_client

with make_client() as client:
    handle = input("Approved existing request handle: ").strip()
    print(client.request(handle).start())
```

```python
from connection import make_client

with make_client() as client:
    profile = input("Approved Profile name: ").strip()
    thread = input("Approved native Thread ID: ").strip()
    session = client.attach(profile, thread).resume()
    print(session.profile, session.thread_id, session.session_id)
```

For either action, stop on `ClientError` and reconcile the original reference
before taking further action. The start response concerns the existing request.
Resume should retain the selected Profile and Thread. A separate resume can
leave the Thread unloaded again before a later exchange.

## 4. Reconnect and retrieve an inert result

Save this as `read_result.py` and run it in a new process using
`.venv/bin/python -B read_result.py`. Supply the published handle, expected
Profile and Thread from your notes. The same principal needs admission to
`request.status`, `request.events` and `request.result`. Optional download
also needs `request.artifact`.

```python
import json

from connection import make_client
from wb_client import ClientError

handle = input("Published request handle: ").strip()
profile = input("Expected Profile name: ").strip()
thread = input("Expected native Thread ID: ").strip()
if not all((handle, profile, thread)):
    raise SystemExit("Handle, Profile and Thread are required.")

try:
    with make_client() as client:
        request = client.request(handle)
        status = request.status()
        native = status["native"]
        if (native["profile"], native["thread_id"]) != (profile, thread):
            raise SystemExit("The handle does not match the selected Thread.")
        print(status["state"], request.native)
        print("Events in snapshot:", len(request.events()["events"]))
        if status["state"] in {"completed", "failed", "interrupted"}:
            result = request.result()
            for message in result["messages"]:
                print(repr(message["text"]))
            descriptors = result["artifacts"]
            for descriptor in descriptors:
                print(descriptor)
            if descriptors:
                artifact_id = input("Approved artifact ID (blank to skip): ").strip()
                if artifact_id:
                    artifact = request.artifact(artifact_id)
                    print("Verified bytes in memory:", len(artifact.data))
except ClientError as error:
    print(json.dumps(error.as_dict()))
    raise SystemExit(1) from None
```

A nonterminal snapshot is a checkpoint. Read the **same** handle again later.
Events are a snapshot with no durable replay. A terminal result may contain
messages, artifacts, both or neither. Artifacts use registered IDs, not paths.
The Client checks the download against the terminal descriptor and verifies its
byte count and digest. A fresh Request establishes its own first observation.
The endpoint still supplies native provenance. The result-read path may append
server-side correlation records without changing the Agent's lifecycle.

For a completed request with a structured `wb.generated-result.v1` reply,
`request.generated()` returns parsed inert Python source, provenance and
descriptors from the validated result. It requires a unique final answer unless
you pass an observed `item_id`. You can call it inside the existing `with`
block above after checking the Profile and Thread. An ordinary prose reply is
valid result text and will fail structured parsing. Validation in the reply is
agent-reported. Review and execution of any returned code are separate actions.
[Generated-result format](API.org#wbpy-client-generated)

For an approved follow-up, select the **same** Profile and Thread with a new
explicit message. Record the resulting new handle and observe its Turn
separately. Closing a Client releases its transport resources without
cancelling Sandbox work. Actual Host-disconnect survival and Session
continuity depend on the deployed Sandbox and remain part of live verification.

## 5. Recover without replay

| Observation | Next action |
| --- | --- |
| `acceptance_unknown` after a mutation, handle available | Keep `known_reference` and read the same handle in a fresh process. |
| Queue/client IDs available, handle missing | Give the IDs to the authorized operator for reconciliation with existing Sandbox records. |
| ACK entirely missing | Preserve the selected Profile and Thread. Have the operator inspect existing records. The correlation ID has no public lookup or idempotency function. |
| Request failed or was interrupted | Read its result and use the established operator path for any approval or input. |
| Status polling expired | Poll the same handle later. The timeout neither cancels nor resubmits the request. |

The Client does not automatically replay mutations. Even a transport failure
can follow native acceptance. A missing trustworthy match leaves acceptance
unresolved. [Detailed error and recovery contract](API.org)

## Interactive Python and Jupyter

Use the same installed Python kernel environment if you import the Client in
Jupyter. Submit from one cell, then inspect the saved handle from later cells.
Every SSH exchange is synchronous. `request.wait(timeout=30)` occupies the
calling thread and sets a polling budget. Individual exchanges have separate
timeouts, so total elapsed time can exceed that budget. Serialize calls sharing
a Client, its references or its transport, including `close()`. In a background
UI, route those calls through one worker or one external lock.

`client.capabilities()` describes static library support and needs no
connection. Effective permission comes from endpoint policy. This Client
does not create Sessions, reply to approvals or user input, cancel requests,
replay events or discover the Sandbox template catalog.

## Payload and scope limits

A message may contain up to 32 KiB of UTF-8. You can include up to eight
explicit text fragments of 16 KiB each, within the 64 KiB total wire request
limit. The complete response limit is 2 MiB and a decoded artifact can be at
most 1 MiB. Supported artifact types are plain text, Python source, JSON, PNG
and PDF. Keep bulk research data in its own workflow.

Profile and Session lists reflect the admitted policy scope, with up to
32 Profiles and 32 Threads. They can be empty. When a list exceeds the v1
ceiling, the contract calls for refusal. Review the exact limits before
designing a workflow around large responses.
[Wire limits](../protocol/v1/CONTRACT.md#fixed-v1-ceilings)

## Practice tests and Agent requests

Use the [practical verification worksheet](PRACTICE_TESTS.html) to record
your environment, expected results, observed results and evidence separately.
It covers installation, the first JSON read, local plotting and three
separately approved live exercises. The workbook's [editable source](PRACTICE_TESTS.json)
describes planned actions. The [Markdown worksheet](PRACTICE_TESTS.md) has the
blank results fields if you prefer to fill them in as text.

### Select your Session Profile

In the Host-only directory with the reviewed `connection.py` from step 2,
run this in `.venv/bin/python -B`. The operator must already have approved the
read-only route. Select one name returned by the Sandbox. You can create a
local Profile reference immediately. For submission or a follow-up, choose
the exact admitted native Thread from the operator separately.

```python
from connection import make_client

with make_client() as client:
    names = [profile.name for profile in client.profiles()]
    print("Visible Profiles:", names)
    chosen = input("Session Profile from this list: ").strip()
    if chosen not in names:
        raise SystemExit("Choose a visible Profile or check the approved scope.")
    selection = client.profile(chosen)
    print("Selected Profile:", selection.name)
```

A Session Profile identifies your work grouping. An Agent Profile identifies
a specialist role. The public Client API selects a wb Profile and existing
Thread. With an approved submission, put the roles you want in your message,
for example, “use an available plotting specialist and ask a reviewer to
check the code.” The Sandbox determines whether those roles exist and may
participate. Record actual role use from available native evidence or as an
Agent-reported result. The Client has no separate role-dispatch command.

Use the worksheet prompts with step 3 and step 4. For a structured-code
exercise, use the handle from that single submission and
`request.generated()` after completion. Compare the returned source against
the fixed oracle. Approval to retrieve source leaves execution as a separate
decision. With a list-only policy, stop after the Profile list.
The live examples need an approved test Thread and operations.

### Run the synthetic personal-style plot offline

The [personal sine example](../examples/personal_sine.py) uses the Workbench
`wb-plot-styles` personal color preset. Its explicit codes are **`#185562`**
for sine and **`#e19752`** for the optional dashed cosine. They are sampled
from authentic `cmcrameri` batlow at 0.2 and 0.7. The input is synthetic over
0 to 2π radians. See the [rendered sine PNG](assets/personal-sine.png).

From the Client source root use a separate, reviewed plotting environment
with `wb-plot-styles`, Matplotlib, NumPy and the `cmcrameri` palette. Replace
the illustrative Python path with that environment's interpreter. Use unused
filenames in an existing output directory.

```sh
/path/to/plotting-venv/bin/python -B examples/personal_sine.py --output sine.png
/path/to/plotting-venv/bin/python -B examples/personal_sine.py --with-cosine --output sine-cosine.png
```

Each command writes its named PNG and prints the style, colors and five sine
checkpoints. At quarter turns, the sine values are 0, 1, 0, −1 and 0 within
floating-point tolerance. The comparison adds the dashed second curve.
The script refuses to overwrite an existing PNG. It performs no live request.

## Verification and references

The 0.2.3 documentation covers the Client's source interface. Local and
synthetic checks cannot establish the actual Host SSH route, account restriction,
mount isolation or live native continuity. Begin live verification with only an
admitted `profile.list`. Follow the staged plan for subsequent authorized tests.

- [Python API and limits](API.org), [wire contract v1](../protocol/v1/CONTRACT.md),
  and [compatibility testing](COMPATIBILITY.org)
- [Security model](../SECURITY.md), [release ownership](RELEASE.org), and
  [staged deployment checks](VERIFICATION.org)

## Documentation provenance

| Role or environment | Recorded for this edition |
| --- | --- |
| AI documentation | OpenAI Codex, model `gpt-6.2-sol` |
| Version and documentation edition | Package 0.2.3 · 2026-11-26 |
| Documentation oversight | Communication Agent role held by the integrating Agent, OpenAI Codex |
| Documentation review | Separately assigned Communication Agent, `P-Communication` |
| Codex environment | Codex TUI in Docker Sandbox. The Thread startup record identifies Codex CLI 0.171.0. |
| Documentation workflow | wb-plugins Publication Support, Documentation System 0.5.4, with the local document-format and provenance rules |
| Verification scope | Documentation links, navigation, code-example syntax and rendering. Use the staged deployment checks to establish the actual Host SSH route and access scope. |
| Project Director | Gunwoo Park, project owner and documentation decision authority |

[Project license](../LICENSE) · [Reveal.js summary](SUMMARY.html) ·
[PDF summary](SUMMARY.pdf)
