# wb\-client practical verification worksheet

Dry worksheet. Rendering only displays planned actions and reference material. Every outcome below is blank.

## Verify the reviewed Host installation

`OFFLINE-IMPORT`  
**Mode** `offline` · Work with local reference material or fixtures without a live runtime.  
**Planned evidence kind** `user_report`

### Prerequisites

~~~text
The exact reviewed wb-client wheel is on the Host outside Sandbox-writable mounts.

Create or select the Host-only Python 3.11+ virtual environment described in the full manual.
~~~

### Action

~~~text
From the Host-only directory, run the import check below. Record the Python edition, package edition and status.
~~~

### Reference input or prompt

~~~text
.venv/bin/python -I -B -c 'import wb_client; print(wb_client.__version__); print(wb_client.__file__)'
~~~

### Expected observation and pass criterion

~~~text
The version is 0.2.3, the module path is inside the chosen venv, and no live endpoint is involved.
~~~

### Refusal or recovery

~~~text
Stop on a wrong version or import path. Reconcile the reviewed wheel and interpreter before connecting.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________

## Check the deployed one\-shot endpoint

`SANDBOX-READ`  
**Mode** `sandbox-local` · Carry out the action inside the selected Sandbox within its stated scope.  
**Planned evidence kind** `native`

### Prerequisites

~~~text
Run inside the intended Sandbox with its approved endpoint launcher and trusted read-only policy.

The test operator has selected which Profile may be listed.
~~~

### Action

~~~text
Run command -v wb-python-endpoint. Send the reference JSON below to that exact command on stdin, then close stdin.
~~~

### Reference input or prompt

~~~text
{"schema":"wb.python.remote.v1","id":"worksheet-local-read","operation":"profile.list","arguments":{}}
~~~

### Expected observation and pass criterion

~~~text
The launcher resolves, exits 0 and returns one v1 JSON response with the same id and exactly the Profile names admitted for the selected test account.
~~~

### Refusal or recovery

~~~text
A missing command calls for the Sandbox installation check in the manual. A correlated policy denial calls for operator review. Keep the read policy unchanged.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________

## Connect from the Host and record the Profile selected

`HOST-READ`  
**Mode** `host-read` · Use the named read-only Host path within its stated access scope.  
**Planned evidence kind** `native`

### Prerequisites

~~~text
Complete the offline import and Sandbox checks. Verify the actual restricted SSH account, fixed command and read-only policy.

Use reviewed connection.py from your Host-only directory and the operator-approved SSH or SandboxSSHTransport values.
~~~

### Action

~~~text
Run .venv/bin/python -B connection.py. Choose one returned Profile name and record the selection locally.
~~~

### Reference input or prompt

~~~text
client.profiles() / profile.list only. For host_probe.py use read without --profile under a list-only policy.
~~~

### Expected observation and pass criterion

~~~text
The admitted Profile list is visible. Record the date, path, transport and selected Profile. A local Profile reference can be created with client.profile(name).
~~~

### Refusal or recovery

~~~text
If the expected Profile is absent, record NOT_RUN and ask the operator about scope. Do not guess a Thread or replace the endpoint policy.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________

## Render the personal\-style sine and comparison

`LOCAL-PLOT`  
**Mode** `offline` · Work with local reference material or fixtures without a live runtime.  
**Planned evidence kind** `fixture`

### Prerequisites

~~~text
Use a separate reviewed plotting Python with Matplotlib, NumPy, wb-plot-styles and its cmcrameri data.

Use the reviewed examples/personal_sine.py and an existing output directory with two unused filenames.
~~~

### Action

~~~text
From the Client source root run the script twice, first with --output sine.png, then with --with-cosine --output sine-cosine.png. Review the two PNG files.
~~~

### Reference input or prompt

~~~text
Synthetic x in [0, 2π] radians. Sine is #185562 and the optional dashed cosine is #e19752. The codes are batlow at 0.2 and 0.7.
~~~

### Expected observation and pass criterion

~~~text
The sine samples at quarter turns are 0, 1, 0, -1, 0 within floating-point tolerance. The second image has both curves. The script reports the exact HEX colors and creates only the selected PNG.
~~~

### Refusal or recovery

~~~text
Use a fresh PNG path on each run. A dependency or style error stops the render. No private data or Agent output is needed.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________

## Ask for analysis and review in your selected Thread

`LIVE-SCALAR`  
**Mode** `live-approved` · Confirm the stated scope and applicable approval before the live action.  
**Planned evidence kind** `model`

### Prerequisites

~~~text
Complete HOST-READ. Choose an existing Profile and exact test Thread admitted by the operator.

The operator has configured only the necessary session.attach, request.submit, request.status and request.result admissions. The manual's result script also uses request.events. Confirm whether start or resume is needed and separately authorized.

Use the manual's submit and reconnect scripts and replace the submitted message with the reference prompt.
~~~

### Approval required for this action

~~~text
An approved test Thread in the chosen Profile, the synthetic prompt and this single submission. Separate authorization for any needed start or resume.
~~~

### Action

~~~text
Attach the selected Profile and Thread. Submit the prompt once, retain the handle, and read the terminal result in a new process.
~~~

### Reference input or prompt

~~~text
If authorized and available, ask an analysis Agent to find the median and count strictly positive values in [-2, 0, 4]. Ask a reviewer to check the arithmetic if one is available. State who actually contributed and say when a role was unavailable. Use only these synthetic values.
~~~

### Expected observation and pass criterion

~~~text
Median 0 and positive count 1. The recorded Thread matches the selection. Agent role use is verified only by the native evidence you are authorized to inspect.
~~~

### Refusal or recovery

~~~text
If the policy only permits listing or otherwise disallows submission, record NOT_RUN and the missing prerequisite. Reconcile an uncertain acknowledgement by handle or existing operator records before any further submission.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________

## Request personal\-style plotting source from available roles

`LIVE-SINE`  
**Mode** `live-approved` · Confirm the stated scope and applicable approval before the live action.  
**Planned evidence kind** `model`

### Prerequisites

~~~text
Select an admitted Profile and exact test Thread. Use the same explicit attach, submit and reconnect sequence as LIVE-SCALAR.

Use the selected synthetic prompt only. Review returned source before any separate local execution.
~~~

### Approval required for this action

~~~text
The specific existing test Thread, synthetic plotting prompt and required operations. No approval to execute generated code is implied.
~~~

### Action

~~~text
Submit the reference prompt once. Save the handle. At terminal completion read request.generated() and compare the returned source with the oracle and local reference.
~~~

### Reference input or prompt

~~~text
Use an authorized plotting specialist if available, and a reviewer if permitted. Generate Python for sin(x) on 0 to 2π radians in the wb personal color style. Use explicit curve color #185562, inward ticks and x/y labels. Show the selected HEX code in the explanation. Return one wb.generated-result.v1 JSON object with explanation, code items (id, language='python', source), dependencies and validation (status, evidence). Do not use private data, install packages or run the generated code for me. State which roles actually helped, if any.
~~~

### Expected observation and pass criterion

~~~text
The validated Result is attached to the original handle and selected Thread. It contains inert Python source with #185562, the selected limits and correct sine calculation. Compare with examples/personal_sine.py. An Agent's validation report is not independent execution evidence.
~~~

### Refusal or recovery

~~~text
If the result is plain text or invalid structured JSON, record the outcome and inspect request.result() as inert text. Do not auto-execute it or replay a request after a lost acknowledgement.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________

## Follow up in the same Thread with a second color

`LIVE-FOLLOWUP`  
**Mode** `live-approved` · Confirm the stated scope and applicable approval before the live action.  
**Planned evidence kind** `model`

### Prerequisites

~~~text
LIVE-SINE has a terminal result and saved handle. Reuse its authorized Profile and Thread. Use resume only if it is necessary and explicitly allowed.
~~~

### Approval required for this action

~~~text
An explicit follow-up in the previously approved Thread plus the operations needed for this new request.
~~~

### Action

~~~text
Open a new Host process. Attach to the same Thread, submit one follow-up, keep the new handle and inspect the terminal result.
~~~

### Reference input or prompt

~~~text
Keep the sine plot and its #185562 curve. Add a dashed cos(x) comparison in #e19752 on the same axes. Preserve the previous x interval and labels. Return wb.generated-result.v1 as before. Keep returned code inert.
~~~

### Expected observation and pass criterion

~~~text
The same Thread produces a new Request handle and a separate Turn when observed. Check both colors, the dashed comparison and the retained interval and labels.
~~~

### Refusal or recovery

~~~text
Keep the prior and follow-up records separate. On identity mismatch or uncertain acknowledgement stop and reconcile via the operator. Never substitute a different Thread.
~~~

### Record after a run or review

- Status (PASS, FAIL, ERROR, TIMEOUT, INCOMPLETE, NOT_RUN or SKIP) ____________________
- Tester and time ____________________
- Runtime and source edition ____________________
- Observed result ____________________
- Evidence location ____________________
