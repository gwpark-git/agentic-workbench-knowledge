# Project calculations for a managed Notebook

**Project direction by Gunwoo Park** · [Example and screenshot](../interface-guide/en/report.html#project-jobs) · [Editorial assistance](../interface-guide/en/report.html#provenance)

A study can calculate on reviewed project copies while a researcher continues the discussion. This optional peer accepts programs. The [preset peer](README.md#scope-of-the-service) accepts only registered recipes. Neither an installed wheel nor a browser setting authorizes programs. Leave project jobs disabled without an authenticated, single-account service and an operator responsible for the following checks.

## Test the boundary without an account

Use a fresh POSIX environment with the matched Notebook, SDK, task library and example adapter from [the queue exercise](README.md). From this directory run

```sh
PYTHONPATH="$TEMPLATES/agent-interface/examples" python -B -m unittest discover -s . -p 'test_project_jobs.py' -v
```

The tests use disposable stores, invented identities and a test double. They exercise restart and replay, changed input, permission loss, damaged output and the separation between a native request and a browser read. After inspecting [the worker mounts](wb_jobs/compute.py) on an isolated Linux machine, set `WB_TEST_PROJECT_WORKER=1` for that invocation to include a real sum. It copies the value 5, adds 37 and checks the saved text against 42. A test callback must never become an account policy.

## Connect an existing owner

The application supplies the [codec and relay](wb_jobs/project_bridge.py), [native functions](wb_jobs/project_tool.py), [receipt store](wb_jobs/projects.py) and [disposable worker](wb_jobs/guest.py). The site supplies authentication, the source grant and the live study and operation records. Keep them outside a distributable application.

1. Run one broker per trusted principal with a non-root service account. Provide an absolute, private, owner-only store with advisory locking and SQLite. Use a protected parent without symbolic links. Keep command files read-only. Instantiate `ProjectBridge(store, turn, verify, sources, reader)` once. It owns a private Unix socket on Linux. A matching UID by itself cannot authorize a turn.
2. Use `ProjectCells(principal, profile, verify_principal, bridge)` in place of the ordinary managed cell codec only on that admitted peer. The principal callback retains the existing no-argument check. The capability is `transport.project_jobs = "wb.notebook.project.v1"`. The browser continues to use the authenticated submit and paged result paths. Retain the preset route if configured.
3. Within the synchronous submit handler capture `BINDING.get()` with the original operation. A missing marker or a nongeneration operation must give no job grant. Retain the book and Rule fingerprints and any original cell ID, type and source hash. Validate the actual saved Rule packet independently. Use `project_text` only on the owner's generated instructions for an admitted generation. Keep the author's request and replay identity unchanged.
4. Bind the native study to its own route on creation **and** resume. Supply `NATIVE_GUIDE` and a required, private `wb_project` stdio tool using the trusted Python interpreter, `-IB`, the absolute path to `project_tool.py`, `bridge.socket` and that route. Reconcile the owner's instructions first. The tool exposes `run`, `jobs` and `result`. Keep ordinary terminal, live kernel and unrelated tools outside this permission. Whether the researcher requested a calculation still requires a semantic decision.
5. The callbacks below must fail closed on missing, stale or ambiguous evidence. Use the existing owner records under their lock. Do not retain that lock while waiting for a worker or for a job result.

| Callback | Required behavior |
|---|---|
| `turn(route, request)` | Resolve a unique current authorized operation in the bound study. Check the authenticated account, live Main, matching activation, request UUID, enrolled route, permission and Rule revision. Return the admitted context. |
| `reader(target, notebook, mark)` | Check access to the named study and the saved Rule revision, including any recipient restriction. Return the same scope for a browser list, read or cancellation. The browser cannot submit a script. |
| `verify(context, pending)` | Recheck the live scope and its grant. For native calls require the matching pending generation. A worker can outlive a foreground reply. Recheck its recorded operation, grant and origin without requiring the turn to remain pending. Raise on denial. A false return alone is insufficient. |
| `sources(context, names)` | Return a fresh mapping of approved relative paths to checked bytes. Check policy, size, type and digest against a trusted catalogue for every selection. Resolve no arbitrary paths. Reject stale or missing files. The queue checks the same bytes again at launch. |

The JSON context shared by these checks has `principal`, `profile`, `main`, `activation`, `thread`, `session`, `book`, `rule_id`, `revision` and `grant`. Use null for absent Rule fields. Bind the original `operation` and `origin` to a native job. Retain any owner-specific routing identity internally. The study label, job ID, book hash and a statement in a cell are never access credentials.

## Running and recovering work

A program starts in a copy of the selected inputs. Reused files appear at `prior/<job-id>/<name>`. Save compact, ordinary files in `results/`. Choose names supported by [the artifact validator](wb_jobs/compute.py). Record units, model settings and statistical limitations in the results. A fresh request and step name identify a new calculation. Replaying the same step and exact submission retrieves the existing receipt. Check the original ID after any lost answer.

The tested worker uses Linux namespaces, bubblewrap 0.12.0, util-linux `prlimit`, Bash and system Python. Inspect the read-only system mounts and supported toolchain first. Exclude credentials, live project directories, network, sockets and private homes. There is no fallback to the broker shell. A writable 512 MiB work area and 128 MiB scratch space are temporary. The script limit is 64 KiB, selected inputs 16 MiB and results 16 ordinary files totalling at most 4 MiB. The default time limit is one hour with a maximum of twelve. These are per-job limits. Review resource sharing separately.

Keep the store private. The program, log and result can contain sensitive data. The queue accepts eight outstanding jobs, keeps up to 256 records and needs a free space reserve. It has no automatic history rotation. Inspect uncertain and interrupted jobs before any replacement. Drain both queues and active generations before closing the bridge with `close()`. Preserve the store and compatible reader across service changes. Changing a grant or Rule can make earlier results inaccessible.

The [wb MIT license](LICENSE) covers the peer code. The optional Linux tools are external. Keep their notices if redistributing them, including bubblewrap (LGPL-2.1-or-later), Bash (GPL-3.0-or-later), util-linux (file-specific terms) and Python (PSF terms).
