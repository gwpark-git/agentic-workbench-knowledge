# wb-notebook security

[AI-generated text](README.md#ai-generation-details)

## Notebook creation and sharing

Only **wb-python 3** fills in a newly allocated blank notebook. Jupyter chooses its name. The extension checks the folder, timestamps, write permission and empty cells before saving, then checks the saved content. Use a single writer during creation. Jupyter Contents cannot guarantee an atomic compare-and-save on every storage provider. If creation stops or the browser blocks a tab, inspect the folder before trying again.

The heading stores a creation time and, when available, the managed account’s User ID in plain Markdown. A User ID in a file proves no permission or authorship. Remove it before sharing the raw notebook if appropriate. Current Workbench reading and cell-context helpers omit intact `wb-reference:v1` blocks. Other viewers, edited blocks, quotations and raw notebook exports can retain them. Review the intended copy. Help and starter creation never request a model response or execute a cell. Opening an ordinary Jupyter tab may start a kernel.

## Saved answers

A managed broker can offer `wb.notebook.answer-review.v1`. The display option applies to result reads only. The original submit identity, authorization and byte limits stay in force. A typed answer may contain up to 64 ordered cells. The browser asks before inserting a sequence. An older 16-cell reader may receive adjacent Markdown sections together or a request to refresh. Code cells remain separate.

Strict JSON decoding runs first. For a Quick or Deep proposal below the request, the reader may double a lone invalid JSON escape before a recognized command in paired dollar math in a Markdown source. The reader checks at most 16 such corrections, reparses the original with only those escapes restored and rechecks the envelope and target. It preserves the stored reply. A checked proposal needs explicit insertion. It cannot repair all LaTeX, detect semantically wrong formulas or distinguish an intended command from an already valid JSON escape.

An explicit check can expose a malformed reply as inert text for its verified request. Unknown recipients, a stale cell and failed authorization do not gain insertion rights. Review even well-formed code, links and data before using them.

## Project calculations

An optional service can advertise `wb.notebook.project.v1` to an admitted ordinary study. It has a materially different permission from a fixed recipe. An Agent may write and run programs in an isolated temporary working copy for work the user explicitly requests. The browser sends a path fingerprint and Rule fingerprint with a current request. The operator must verify the live principal, recipient, grant, Notebook Rules, study, turn and selected inputs. Filenames, prompt text, digests and job IDs cannot grant access. Deciding whether a natural-language request authorizes computation still depends on the Agent. Keep the service disabled on an unreviewed connection.

Keep secrets, private homes, live source roots, kernels and Host sockets outside the worker. Use an operator-controlled Linux service with system isolation, a read-only toolchain, no network and an independent writable scratch area. Verify this boundary and resource controls on each destination. A shared system account cannot isolate mutually untrusted people. Treat all output as data. A file digest cannot establish scientific validity or permission to distribute it. Programs, logs, loaded data and saved notebooks can all disclose private information.

A project worker can read approved source copies and outputs from the same authorized study. Its program has no implicit permission to edit originals. Do not retry on a lost acknowledgement. Inspect the job ID and original operation in that study. Drain the queue before changing its owner. The supplied browser asks before cancellation and never inserts a result on job completion.

## Optional sandbox jobs

The preset panel expects a dedicated, authenticated single-account managed peer with a separately provisioned fixed worker. The ordinary remote Client protocol has no job command. Without a compatible service the operation is unavailable. Do not expose a managed Unix socket over the network.

Review the operation and numbers before submitting. Only the recipe, operation ID, cell ID and type, and digests of the path, source and Rule state go to the peer. Keep secrets out of parameters and labels. A path digest helps group jobs. It does not authorize a user or protect a predictable path from guessing. A file that later occupies the same path under the same account can see earlier job summaries. The operator owns storage, retention, access and identity binding. A different path starts a different view.

Completion leaves the Notebook untouched. Downloaded JSON and inserted snapshots can contain all returned numbers. Review audience and content before saving or sharing them. A digest checks the bytes, and source checks protect insertion. Review code and Markdown before manual application or execution. Notebook authors and the operator remain responsible for safe execution and rendering.

An optional Org editor companion reads the active buffer. Its text selections and comments may contain private text. Keep exported notes private and review clipboard contents before sharing. A changed document requires fresh passage selection.

## Saved reading copies

Install a reviewed wb-scientific-publishing 0.4.0 wheel in the Notebook server environment and use a trusted installation of Quarto. PDF additionally needs a working Chromium executable with its normal sandbox. The browser package and the renderer are separate. Configure this dedicated account after the existing Workbench factory, retaining all other Tornado settings.

```python
c.ServerApp.tornado_settings["wb_documentation"] = {
    "principal": "user-REPLACE",
    "quarto": "/opt/quarto/bin/quarto",
    "chromium": "/usr/bin/chromium",
}
```

Use the existing dedicated principal and absolute operator-controlled locations. Keep these out of the workbook drive. Use the existing Jupyter authentication, account, execute permission and Contents read permission. Enable the adapter only for a trusted local file drive. It reads a single saved Notebook, rejects hidden or linked paths and does not execute cell code, notebook HTML, arbitrary filters or AI responses. The renderer works in temporary private directories without the caller's tokens. The response is a private file transfer. Inspect copies, disclosures, static images, embedded data and links before sharing. A sandbox and operating-system separation remain the operator's responsibility.

An operator may supply a `presets` mapping keyed by exact Notebook path. Each approved `panels` entry supplies a local `path` and `sha256` for a wb saved-data panel bound to its code cell. Keep data within that account's clearance. A changed input requires review. This feature gives no arbitrary file argument to the browser. Restrict size and resource usage at the operating boundary. Never ship private presets, paths, credentials or evidence in a distribution.

## Configure a trusted connection

The browser sends Workbench requests to the authenticated, same-origin Jupyter Server extension. The server uses the authenticated Jupyter identity to select the operator's Workbench binding. Preserve Jupyter's authentication, authorization and cross-site request protections. Use localhost for a local session and HTTPS for network access. Keep Jupyter tokens, cookie secrets, endpoint credentials and policy files in operator-controlled configuration.

A server without a configured Workbench factory starts disconnected. Configure the `wb_jupyter_factory` entry in `ServerApp.tornado_settings` to return a separate Workbench instance for the authenticated username. The factory and the restricted endpoint must admit that account to the intended Session Profile, Thread and operations. Use a separate OS account or container security boundary for each mutually untrusted user. A user who can run kernel code can access what that kernel's operating-system identity can access.

Use the reviewed `wb-client` artifact and independently reviewed endpoint. In a sandbox-local deployment, the operator supplies the `wb-python` LocalTransport and its file-backed policy. For a proposed Host deployment, qualify the exact Client and endpoint pair in a Host-controlled environment before use. Review the existing restricted SSH adapter, pin the remote command and Host trust inputs, and keep reviewed artifacts and credentials outside sandbox-writable locations. Qualify allowed and denied requests, reconnect and status recovery in that actual environment. Host operation remains deployment-specific.

### Saved request link

This optional local extension requires a matching internal SDK that supplies
`wb_python.application.ApplicationLink` and wb-client 0.2.5. The version
range of the ordinary local extra alone does not confer this capability.
An authenticated, dedicated factory can return
`Workbench(application_link=link)` for the authorised account. Use one
exact drive and path. Do not mix this with managed studies or marked
notebooks. The receiver checks the epoch, read grant, saved cell identity,
type and text on both calls. The site authorises the source, recipient,
generation, persistent storage of both passages and subsequent readers.
A changed basis requires fresh review. Each effect is tied to the accepted
snapshot, without locking an external document. Leave this option disabled
when a kernel or another user could alter trusted state or credentials.
Neither runtime selection nor a manual API request can expand site rights.

### Set up a dedicated sandbox-local server

1. Make the reviewed `wb-client` and `wb-python` artifacts available to pip and install `wb-notebook` with the `notebook` and `local` extras. For a source checkout, use `python -m pip install ".[notebook,local]"`.
2. Copy the sandbox-local configuration example into a private Jupyter configuration location. Set `POLICY_PATH` to the approved endpoint policy, `JUPYTER_USER` to the dedicated Jupyter identity, and `WORKBENCH_PRINCIPAL` to the exact principal in that policy. Provision the private Jupyter token and cookie secret separately. [Configuration example](examples/jupyter_server_config.py)
3. Set `WB_JUPYTER_CONFIG` in your shell to the path of that private file and start the server with `jupyter notebook --config "$WB_JUPYTER_CONFIG"`. Sign in as the configured user and confirm that **Agent conversation** lists only destinations this user should see.

The example's optional template controls bind a reviewed catalog edition and exact template IDs to one admitted Profile, Thread and Session. Leave those controls unset when the deployment needs no external template context. Catalog entries exposed as lookup routes must be within the admitted Agent workspace.

Connection configuration shows the destination's effective capabilities and limits when available. Model capacity can be unknown. An unsupported capability can leave a bounded legacy path available. An authorization denial should be resolved through the operator and the existing permission system. Operations requiring separate admission include running workspace tasks, registering destinations and enabling scientific runners.

### Local Profile controls

Configure the server-owned `LocalProfileActions` with an exact Session Protocols script path and reviewed SHA-256, authenticated principal, admitted Profile/Thread tuples, operations, destination names and selectors. Session Protocols 0.8.0 rechecks the source binding, live policy and selected editions. Keep its configuration, helper, receipts and parent sources under the trusted operator's authority. The browser receives a scoped projection and submits structured selections to its authenticated Jupyter server.

Ordinary connections use the existing endpoint policy. Branch Agent actions additionally require a dedicated Mode A service, a matching endpoint (the local extra permits `wb-python` 0.6.0 through 0.10.0, with separate Branch qualification required), the actual socket and native Session ID, an operator-qualified contents server, and a live Session Protocols runtime admission. Provision the native worker and all contents/kernel paths under the restricted boundary. Keep control credentials and mutable policy outside the researcher's kernel. A shared same-user Jupyter server can support reviewed management operations only in a deployment where that user is already trusted with their effects. Browser controls and an endpoint's advertised features cannot establish confinement.

## What a request can disclose

The Jupyter Server receives the prompt, selected cell source and any included context for the request. The connected destination can pass the content to its model provider. Both can retain received material according to their respective settings. Review the destination, template references, source excerpts, traceback and data before submitting. Include only content you may share. Approval for additional source, a diagnostic or a text excerpt applies to one request.

The authoring controls select source text and optional excerpts. Kernel variables and ordinary cell outputs stay outside that selection. **Entire notebook** adds the reviewed source of its cells as context. Clicking **wb-F (Full Context)** explicitly sends the live source of the current Notebook for that request, including unsaved edits and any sensitive text in those cells. Error previews can contain sensitive paths, values or messages. Use the editable fields to remove those details before including the error. Opening a local text or CSV preview lets you choose its exact excerpt in the browser before sending it.

A request or result can outlive its notebook card. Use the original conversation for controls over accepted work and check the destination and provider for their data retention settings. For an ambiguous response, check the original handle or the original conversation before submitting again. For a revoked or expired connection, reconnect only to a currently admitted destination.

## Review results before execution

Notebook proposals and displayed IPython results are source or text for review. Run any inserted proposal explicitly from your kernel after checking what it reads, writes or transmits. The fixed scientific runner is a separate, explicitly submitted operation. The operator's runner configuration controls its permitted tasks and resources.

## Report a security issue

Report a suspected issue privately to the operator or maintainer for your distribution. Include the `wb-notebook`, Client and endpoint versions, connection type, expected behavior, and observed effects. Use a synthetic reproduction and remove credentials, notebook contents and private identifiers from any shared logs. See the [license and notices](README.md#author-and-project-information) for authorship and distribution terms.

### Visiting agent connection

The optional visit route uses a second Unix socket served by the matching wb-python package. Set both `WB_VISIT_SOCKET` and `WB_VISIT_BROKER_UID` in the dedicated Notebook server configuration. The operator runs `wb-agent-visit-gateway` with a protected runtime configuration, a commissioned Notebook endpoint, the exact Profile, activation, Sub Thread and session, the Notebook account's non-root client UID and its Workbench principal. The ordinary study broker independently verifies the selected Sub, and the visit runtime rechecks its enrollment and source permissions during execution. Each visiting-agent socket is reserved for exactly one operator-commissioned Sub. A valid sibling Sub is refused even when the caller uses the same UID and principal. Keep the operator's policy, native home, receipts and workspace outside the Notebook account's ownership.

This is a dedicated single-user deployment. A kernel running as the same operating-system account shares that principal's authorized Notebook access. Separate mutually untrusted users, kernels and operator credentials at the deployment boundary. A browser supplies its registered study tuple and reviewed cell contents. The gateway chooses the endpoint and does not expose native worker paths.

## Authorize research actions

The dedicated server configuration is trusted operator code. Neither new control has a default grant. For both, bind an authenticated principal and a rule-aware Notebook path with required origin checks. The attached owner must attest the active Sub role and state. Use a gateway that enforces the same saved notebook and revision for visit reads and sends. Supply the following optional keyword arguments to `configure_study_server` or `LocalStudies.from_peer` from the protected configuration. The browser never supplies a callback, path policy or command.

- **Peer release.** Bind the exact commissioned visit socket and supply `visit_release(review)`. Return the literal boolean `True` only for a currently authorized release. Verify `principal`, `target` (Profile, activation, Sub and Session), `notebook` (path and rule revision), `reply` (group, visit, operation, source, individual, SHA-256 of UTF-8 answer), and `purpose`. For `peer`, verify the exact `recipient` visit, group, source and individual plus operation and question digest (`question_sha256`). For `record`, those last three fields are null. Verify the destination document audience separately. Check the underlying current grant, provider and effective model at the owner. The broker still authorizes each lookup and each send. Failure to resolve an original, a changed digest, a closed visit or a refusal stops the affected action. Notebook controls cannot prevent a person already able to read an answer from copying it elsewhere.
- **Working copy.** Supply `workspace_request(step, *, principal, target, notebook, **intent)` only for a task owner with independent isolation, admission, original-ID recovery and release checks. The `preview` action receives `question` and returns a flat dictionary of text fields `owner, workspace, inputs, base_sha256, tools, scope, verification, missing`. Describe the admitted files, effects, tools and check accurately. Use `scratch-only` for scope and an empty string for no missing evidence. Preview must have no task side effect. A `start` receives the original question, plan and operation after rechecking the preview. At acceptance the owner must check the principal, target, current rule and document grants, input digests, isolation and exact plan again, serialize writes, reject changed intent and deduplicate by operation. Treat the question as data. A `status` request receives the operation alone in addition to the binding. Authorize the read before returning any result. Both steps return `operation` and `state` (accepted, running, blocked, failed, cancelled or completed). Completion requires `base_sha256`, `diff` and `verification`. Optional `artifact` and `message` are safe display strings. Never project secrets, arbitrary paths, raw logs or executable markup. The adapter exposes no project commit operation.

Keep worker code outside the Notebook account. Application checks at preview and readback supplement the owner's admission. They cannot make two systems transactional. Do not enable a route whose owner cannot enforce these conditions. Rule-aware controls do not establish that the worker used a premise or that Main accepted a finding.
