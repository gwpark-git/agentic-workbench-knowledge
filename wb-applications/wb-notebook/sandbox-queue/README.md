# Sandbox Jobs for a managed Notebook

[AI-generated text](../interface-guide/en/report.html#provenance) · Project direction by **Gunwoo Park**

[Try a calculation](../interface-guide/en/report.html#jobs) · [See the returned graph](../interface-guide/examples/reading.html#fig-1)

## Project calculations

On an enabled study, ask **wb-D** to run a sandbox calculation and return a file. After the answer, check **Sandbox Jobs → Project calculations** in that same study. [Inspect the receipt and load a CSV](../interface-guide/en/report.html#project-jobs). The [operator contract and test](PROJECT.md) cover the optional program worker. It is disabled without a separately admitted peer. This worker has its own output store and can reuse data in the same authorized study.

## Registered recipes

Select a Code or Markdown cell, open **Workbench (wb) → Sandbox Jobs**, choose an operation and review its inputs. To use the example below, place it on one line in a Code cell, then choose **Read [JOB] from cell**.

```python
# [JOB] {"operation":"integrate_decay","parameters":{"rate":0,"upper":2,"steps":10000}}
```

Review, select **Queue calculation** once and keep the ID. The integral should be 2. A marked shortcut opens review. Continue the conversation while the worker runs. Refresh the list, open the result and download JSON or explicitly insert below the unchanged request. Insertion creates a Markdown receipt and an unexecuted data cell. Review that cell before loading the data. A result stays out of the conversation until you deliberately share it.

## Scope of the service

The optional preset module supports a single commissioned, authenticated Notebook principal. It wraps the existing study dispatcher. All non-job actions continue to its original owner. The frontend alone provides no execution capability. The preset module does not expose a Host API, shell, dependency installer, arbitrary file reader or user script runner. The catalogue contains a bounded exponential integral and free diffusion in an unbounded medium. The source of that adapter is the separate wb-templates file `agent-interface/examples/wb_diffusion_demo/solver.py`. A colloid simulation with interactions requires its own scientific and operational review.

- Use the existing authenticated managed receiver, its peer and the admitted Profile generation. Access and identity checks remain with the operator. Bind one local private directory to one principal. The directory must already exist, belong to the broker UID, have mode `0700`, support advisory locks and have no symlink components. Keep the code read-only to the service. The book fingerprint only groups work by Notebook path. It cannot isolate users.
- This module imports the `wb_diffusion_demo` adapter at startup. Supply the reviewed example directory from `agent-interface` along with `wb_interactive`, `wb_python` and this directory. The standard SDK provides no default job service. An operator wraps the existing authenticated dispatch object with [JobPeer](wb_jobs/peer.py) and closes it on shutdown. See [the disposable integration test](test_jobs.py) for the call sequence. Its test identity and permissive checks are synthetic.
- The action `sandbox-job` uses `list`, `submit`, `read` and `cancel`. The reply schema is `wb.notebook.jobs.v1`. A submit contains the operation UUID, book fingerprint, source cell ID, type, text and Rule fingerprints, and a fixed recipe with numeric parameters. The request sends fingerprints of source and Rules, never their contents. An identical retry of the same UUID returns its original ID. A changed retry fails. Resolve an uncertain response from the existing receipt and list before considering new work.
- The queue runs one task at a time in submission order, up to eight outstanding tasks and 256 retained records. New work requires 256 MiB free. A full history requires operator review and preservation. Nothing rotates it automatically. The 4 KiB command and 96 KiB result limits apply to these operations. The broker checks admission again at launch. A changed scope or a worker of uncertain status can hold the queue. Resolve the original task before restarting work. Never relaunch by deleting its files.
- Drain jobs and study requests before a broker change. Keep the job store, prior unit and frontend assets for recovery. A terminal receipt, a data download, insertion into the document and execution in the kernel are distinct events.


## Try the queue without a server

Run from this directory in a fresh POSIX environment. Use the reviewed wb-templates 0.8.0 checkout. Install its Python SDK and task library from copies or reviewed wheels. Keep the example adapter from the same checkout.

```sh
: "${TEMPLATES:?set TEMPLATES to the absolute collection path}"
PYTHONPATH="$TEMPLATES/agent-interface/examples" python -B -m unittest discover -s . -p 'test_jobs.py' -v
```

The tests run actual registered workers against temporary, synthetic inputs. They exercise restart, duplicate submission, changed parameters, cancellation and retention. They do not configure a service. The [worker boundary](wb_jobs/__init__.py) accepts only the registered operations. Code returned by a model remains text.

## Integrate with a managed site

An existing operator supplies `base`, `private_store` and `current_generation` below. The class checks the authenticated principal again before handling a job. Bind the book and its permissions in the surrounding receiver. Keep this object alive for the lifetime of that single-account dispatcher.

```python
from wb_jobs.peer import JobPeer

peer = JobPeer(base, private_store, current_generation)
# Pass peer to the authenticated study service as its dispatch callback.
# During an orderly shutdown after the queue has drained, call peer.close().
```

`base.principal` is the account selected by the operator. `base.verify()` must check its current binding. `current_generation()` returns the live, stable generation for this Main or `None` when unavailable. The [example tests](test_jobs.py) demonstrate lifetime and retrieval. A new generation cannot silently resume old work. Reconcile any uncertain launch with the original owner. Preserve the store and receipts. See the [security guide](../notebook/SECURITY.md) for private data and account requirements.

The free diffusion example uses independent trajectories in an unbounded medium. It illustrates the handoff of coordinates and estimates. Interacting particles, periodic cells and model selection require separate scientific justification. Keep the [MIT license](LICENSE) and the separate task library's notices with their respective sources.
