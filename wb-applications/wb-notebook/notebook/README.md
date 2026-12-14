# wb-notebook

[AI-generated text](#ai-generation-details)

`wb-notebook` brings Agent-assisted writing and code review into Jupyter Notebook 7. Ask a question, explain a Code or Markdown cell, or review an editable proposal beside the cell that prompted it. You decide when to run code in your kernel. This application is part of Agentic Workbench (wb).

Try the [offline research notebook](examples/research.ipynb) in a Python kernel with NumPy and Matplotlib installed. The `notebook` extra alone does not supply these libraries. Use a writable copy of the source example or the installed file under `share/wb-notebook/examples/`. The translating-spot experiment gives sample ranks 4 and 3. For the pressure plot place the original `wb-templates/examples/bdmc-eos/equation_of_state.csv` in the kernel working directory for that copy. The selected later edition has nine rows. Its hard-sphere point at 0.30 gives reduced pressure 2.303876 ± 0.009410. The CSV remains with wb-templates. Only the connected discussion and working-copy controls require a configured owner.

## Keep the answer when the request changes

Review the proposed cells first. **Insert below** stays beside **Collapse answer** on the request card. The longer review also keeps **Insert reviewed cells below original** at the end. Both insert once at the unchanged request. A single ordinary reply can still be inserted automatically. Code remains unexecuted.

If the original request changed, **Insert below** is disabled. Choose **Copy cells**, select the destination cell in the same Jupyter tab, press **Esc**, then **V**. This uses the Jupyter cell clipboard and replaces its previous contents. Check the destination first. The paste is a new, manual edit and can be repeated.

After a reload, open **Workbench → Notebook Sub history**, choose the study, **List requests**, select the request and **Read selected record**. **Copy cells** appears when the stored typed source agrees with the verified preview. History never edits the notebook. A malformed original or a preview requiring a JSON repair may be readable only. Do not resend a calculation to retrieve an answer.


## Work while a calculation runs

### Request new project work

On a connection that offers **Project calculations**, select a Code or Markdown cell and ask for an actual sandbox calculation with **wb-D** or **wb-Q**. For example, “Run Python in the sandbox. Save a CSV with the columns x and square for integers 1 through 5. Report the job ID.” A request for an explanation alone should leave the queue untouched. The service can write and run a program in a temporary working copy. A user who wants only a proposal should say so.

Use **Workbench (wb) → Sandbox Jobs → Refresh project jobs**. Inspect the receipt, log and returned files in the original study. You can continue asking questions when the foreground answer finishes. A long job can keep running. A completed answer and a completed calculation have separate receipts. Download a file or select the unchanged request cell and review a saved CSV, TSV or JSON file. **Insert data below original** adds one unexecuted Python loader. Run it deliberately to load the checked bytes. CSV and TSV retain text fields. Ask has no cell origin. Keep the saved notebook private until you review the embedded data.

A connection without the project capability can still offer the two presets. The browser and the wheel alone cannot execute a project request. See [the security boundary](SECURITY.md#project-calculations).

### Use a preset

On a managed server with a job broker, open **Workbench (wb) → Sandbox Jobs**. Select the cell to keep as the origin. Choose a registered calculation, review the parameters, then select **Queue calculation**. A marked one-line cell also opens the review when you use a cell action.

```python
# [JOB] {"operation":"integrate_decay","parameters":{"rate":0,"upper":2,"steps":10000}}
```

With the example adapter the integral is 2. Keep asking questions on the same study. Each AI turn still takes its turn. Use **Refresh jobs** after a connection loss and **Recover same submission** if an acknowledgement is missing. **Review result** opens the saved data. You can download JSON or select the unchanged request cell and review again to **Insert result below original**. A deliberate Run of the new Python cell loads the data. A single Notebook Undo reverses the insertion. Keep the original file path for recovery.

For an answer with both explanation and Python, review the separate cells in order. **Insert reviewed cells below original** preserves the request. The answer preview starts open. Use **Collapse answer** to keep just its status and **Show answer** to review it again. Neither button resends the request, runs code or changes inserted cells. **Remove** dismisses the card and leaves those cells in place. Unclassified fences stay in the original preview. A delayed response stays with its original request when you move to another cell.

### Check a saved answer

On a managed study, choose **Check answer** on a cell that could not read its reply. The check uses the same operation. It can recover a lost read or show an invalid response as text. It never resubmits the question, launches a calculation or inserts code. A reader can also recover certain missing JSON escapes in Markdown math on arrival. Review every repaired proposal before inserting. In an older open tab, choose **Open in Workbench → Check status** first. For questions sent through **Ask**, choose **Check for answer**. If the card is gone, choose the original Sub in **Notebook Sub history → List requests**, select the request and use **Read selected record**. Check any calculation separately under **Sandbox Jobs**.

The job service and the optional **Org Viewer** companion require separate operator installation. This wheel includes the menu integration for jobs. It cannot grant worker access. A standard remote Client connection supports its own reviewed actions. See [integration boundaries](SECURITY.md#optional-sandbox-jobs).

## Make a reading copy

Save the Notebook, open **Workbench (wb) → Documentation → Review Section Tree** and edit a heading. **Preview** opens a private reading inside the Notebook. **Export HTML** downloads a single file by default. Choose multiple pages to download a ZIP and open `chapter-001.html` after extraction. **Export PDF** is also available directly from the Documentation menu. It prints a checked static copy with local Chromium. Existing widgets need saved results or a reviewed display adapter. Neither the kernel nor Jupyter's usual PDF exporter participates in export.

- In the Notebook file browser, **New → Python 3 (ipykernel)** creates an ordinary blank notebook. The label follows your local kernel. Choose **wb-python 3** at the bottom for a heading, the creation time in your browser’s time zone, a Markdown guide and an empty Code cell. Both use the existing `python3` kernel. Without that Python spec, the starter stays hidden. The separate Org extension contributes **wb-Org (Emacs)**.
- The starter can show the User ID from the authenticated Workbench account. If it is unavailable, the heading explains how to set a default User Profile. To identify your own comments you might choose `user-JD`, personal identifier `JD` and write `# JD: Check units.` A note alone sends nothing. A User Profile is independent of the Session Profile used to route a question.
- Choose **Insert Quick Reference** or click **wb-?** on an editable Code or Markdown cell. It inserts local text in that cell. Undo the edit as usual. **Workbench Conventions** only displays the help. Rule cells are protected.
- Automatic recognition works without setup. With the optional abbreviation `JD`, `# JD Query` identifies a Markdown question heading. A short name followed by a colon can be a personal annotation. The heading and tag cannot prove submission. Use `# Request: Why does the slope change?` for an explicit Python comment. The composer sends only after you invoke a send action.
- **Workbench Settings** stores an optional default and a Notebook override in this browser. An adopted Rule Cell may contain `wb: alias = JD` or `wb: sectioning = outline`. The latter also accepts `original` or `query`. The document dialog shows the effective rule state. The exporter cannot adopt an unreviewed Rule.
- Put `[DOC] Title: My study`, `[DOC] Layout: single` and `[DOC] View: static` on separate lines in a first Markdown cell. Optional alternatives include `multiple` and `interactive`. A separate `[SEC] Observations` or `[PAGE] Limits` cell points to the following cell. Prefix cues with `#` in Python. Use `[SEC] @12 A longer window` for another cell, preferably with its stable ID instead of a number. Check tentative and unresolved links in the tree. The earlier `# DOC: Section: Observations` still works. Write `[PLOT] 2/3` directly above a reviewed display or `# DOC: Plot: 2/3` below it for tool two, case three. Free descriptions await review.
- Select an editable Markdown cell and choose **Documentation → Label Display Equations**. Review and save the local edit. The command adds hidden comments beneath standalone displays. Use `<!-- [EQ] eq-rate | Speed -->` for a named jump or keep a TeX `\label{eq:rate}`. Link with `[speed](#eq-rate)` for the first example. During export each unlabelled display gets a deterministic anchor. The source stays unchanged.
- Use **Save tree** to keep an editable plan. Paste it under **Edit grouping or import a saved tree** for the same saved edition. After a change, refresh the outline and reconcile the earlier edits.
- **Prepare PDF with AI** uses the connected Notebook study. Review the exact headings and cues before choosing **Send to Notebook Sub**. **Check AI answer** reads the same operation. Inspect the proposal and select **Use checked tree**, then **Export PDF**. If the study is unavailable, the ordinary export still works.

A trusted operator can enable the optional [local publishing adapter](SECURITY.md#saved-reading-copies). A Notebook, its interaction history and a private reading have separate disclosure requirements. Controls for hiding code or requests do not approve a public release.

## Return to a saved request in Studio

On a separately configured local site, select a saved Code or Markdown cell and open **Workbench → Review linked request**. Read the destination, exact cell text and source passage. **Send linked request** sends those texts to that destination. It leaves the kernel untouched. Every fresh review starts a distinct intention. Use the short ID in **Linked work** on the corresponding Studio document to inspect the outcome. Studio retains access to the submitted text under the site's access and retention rules. Acknowledgement alone does not establish completion.

If the tab closes or the reply is lost, check Studio before sending again. Compare the submitted passage with the current document and review any edition warning. This path requires the separately supplied ApplicationLink source and operator configuration. [Commissioning limits](SECURITY.md#saved-request-link) apply. The regular managed connection remains the route for Rule Cells.

## Persistent Rule Cells

On a rule-aware managed connection, right-click a Markdown cell and choose **Set as Rule Cell**. An active mark records your intent. Open **Workbench** to check the connection without submitting a question. **Checked on send** means that the connection lists this path. The receiver still verifies the saved revision and any required adoption. **Path not enabled** means this path is absent from the connection. Ask the operator to enable the exact saved path and reopen the Notebook. A kernel restart cannot register a path. Unavailable Rules stop the request before submission. A copied or renamed file needs its own check. Admitted instructions apply to later panel and wb-Q/D/F calls and only to authorized visiting agents. Add a line such as `wb-ref "methods/Paired measurements.org"` to make an authorized document available. Use **Deactivate Rule Cell** to suspend it, **Set as Rule Cell** to reactivate it, or **Remove Rule designation** to keep just the ordinary cell. The badge and cell designation survive a normal save and reopen. A send saves pending edits and checks the chosen edition. The first use of imported active cells shows their source for adoption. See the wb-python 0.8.0 operator guide, `docs/NOTEBOOK_RULES.org`, for the managed and visiting broker mappings.

## Install and connect

Use Python 3.11 or newer and a fresh virtual environment. From the `wb-notebook` source directory, run the following after making the independently supplied, reviewed `wb-client` 0.2.5 artifact available to pip.

This working candidate uses a locally supplied Client wheel. For a sandbox-local endpoint, also supply a reviewed `wb-python` 0.6.0 through 0.10.0 wheel. The earlier 0.4.4rc1 candidate used endpoint 0.3.2. Independent online availability of the matching packages remains unverified.

```sh
python -m pip install ".[notebook]"
jupyter server extension list
jupyter notebook
```

The `notebook` extra selects Jupyter Notebook 7.4.7. Confirm that `wb_jupyter` is enabled in the server extension list. The frontend is bundled. Use a fresh environment if you already use `wb-jupyter`. The two Python distributions install the same import and Jupyter extension names.

If you received the `wb-notebook` 0.8.0rc8 candidate wheel, run `python -m pip install "./wb_notebook-0.8.0rc8-py3-none-any.whl[notebook]"` from the directory containing it, then use the same Jupyter commands.

Open a notebook from localhost or HTTPS and select **Workbench** on its toolbar. Jupyter works as usual before an operator configures a Workbench backend. Once a backend is configured, select an admitted **Agent conversation** and click **Connect**. A Session Profile identifies a persistent set of work. The Thread is the conversation that will receive the request. If your conversation is missing, use **Refresh destinations** and check its admission with your operator.

For a sandbox-local connection, the operator supplies an authenticated Jupyter configuration and an admitted Workbench endpoint. This revision's `local` extra accepts `wb-python` 0.6.0 through 0.10.0. For peer exchange use a matching rule-aware gateway. Host tools also need their verified code-mode companion. A Host-side SSH deployment requires separate qualification of the actual Client, endpoint and Host environment. See the [security and connection requirements](SECURITY.md).

## Work in an active Session Profile

Open **Workbench** on the Notebook toolbar. If the server offers both routes, choose **Session Profile** or **Agent conversation** under **Active connection**. When more than one Session Profile is available, choose the intended Profile. On a connection that inherits Main context, your first cell request or question automatically opens or reuses the Notebook Sub. If you change the destination, review what will be sent again. Earlier proposals stay readable in their original request cards.

If the operator changes a fixed model, provider or reasoning setting, the next request automatically selects a compatible Sub. Finish checking any pending answer first. The new Sub inherits the Main conversation. Earlier Sub-only exchanges remain in **Notebook Sub history**. Restarting a Python kernel does not change the model. After a frontend update, reopen the saved Notebook to load the new interface.

On a managed connection with **Admin** text capacity, **Ask**, shared text, diagnostics and cell requests use the commissioned policy. The default allows 4 MiB of encoded cell context and 4 MiB for a complete typed response, with up to 8,192 source cells. Count UTF-8 bytes including metadata and JSON escaping. A source at the full limit leaves no room for its envelope. The model may have less room after conversation history and other instructions. The application cannot measure the remaining tokens on this route.

Large selections travel in verified blocks. Only the final submission starts a turn. After a connection failure, check **Notebook Sub history** before repeating a question. Select the original request and read its text. For a verified cell response, expand **Original messages** to inspect the raw response. History never runs code or edits the notebook. Reload an older tab after saving to adopt a changed connection. Restarting the kernel does not update the interface.

Admin text capacity is independent of permission to run commands, read files, contact other agents or access the network. The operator commissions these capabilities separately. Rule Cell adoption and one-request sharing remain in effect.

While the Notebook is open, a pending Session Profile cell request or **Ask** question continues checking the same operation. Checks become less frequent during a long wait. If you lose the connection, use **Check status**, **Check for answer** or **Notebook Sub history** to inspect the original request before sending another one. An **interrupted** result is terminal. Rerunning the cell starts a new request.

On a connection that offers explicit investigations, use **Connection options** to enter a purpose and choose an eligible **Study partner** and model settings, then select **Start investigation**. Available partners and settings depend on the Session Profile's grants. Worker settings appear when the selected owner reports them.

Enter a question under **Ask** and choose **Send**. **Check for answer** retrieves the original result. Open **Notebook Sub history** to reconnect to a selected active Sub or read an earlier result. Choose the Sub, select **List requests**, then use **Read selected record**. Before closing, settle pending work, return open visitors, preserve and clear any Ask draft, then enter a handoff summary and choose **Save notebook and close Sub**.

Right-click a Code cell after a failing run and choose **wb: Investigate execution error**. When the Notebook can match the live run to the current source, the request includes its exception, traceback and bounded standard output. Review historical or changed errors in the composer. The explanation appears on the request card. **wb: Propose execution fix** returns code for review. A Profile with the applicable management grants also shows **Profile affiliations**, where you can enroll or withdraw an individual and set a local label or default.

For a dedicated study server, install the matching operator-provided wheels with the `[notebook,local]` extras. The operator starts `python -m wb_python.managed_broker --policy /path/to/operator-policy.json --principal NAME --client-uid UID --socket /path/to/studies.sock` under the broker account. The socket directory must permit traversal by the dedicated Notebook account and prevent it from replacing the socket. The operator supplies the broker socket, its numeric owner UID and the stable Notebook principal through `WB_STUDY_SOCKET`, `WB_STUDY_BROKER_UID` and `WB_STUDY_PRINCIPAL`. Use the separate Notebook user's private Jupyter token and cookie secret. Run the installed `jupyter-notebook --no-browser --config=/path/to/prefix/share/wb-notebook/examples/managed_study_config.py --ServerApp.root_dir=/path/to/notebooks`. Replace the prefix with the Notebook installation prefix. The Profile broker, Notebook account and native worker have separate identities. The local broker policy selects the eligible Profiles. [Configuration example](examples/managed_study_config.py)

For expanded cell selections, add `--notebook-cells` to the dedicated Notebook broker command and set `WB_STUDY_NOTEBOOK_CELLS=1` for the Notebook configuration above. The Notebook reports its technical input bounds in **Request size and processing**. The operator qualifies the policy and native worker for the selected deployment.

### Research context and return

Use **Refresh context evidence** to inspect the designated Main, connected Sub, reported inheritance method and cutoff, last locally observed rule edition and worker settings. Refresh reads Profile status. The rule hash comes from initial loading or the last send preparation. It does not check for subsequent edits on disk. “Unreported” means that this owner did not supply the evidence. A snapshot can miss a later correction. Ask the next question against that correction and check whether it affected the answer. A queued return still needs a receiving Main turn. After closing, **Check Main return** re-reads this tab's most recent close operation for this notebook and Profile. Local retirement alone supplies no proof of receipt or scientific acceptance.

For a panel reply, open **Evidence for this answer**. For cell actions, open the card’s **Request details**. An original receipt can show a Main dialogue cutoff, native input digest and the kind, byte count and hash of each input. A missing cutoff leaves the original dialogue boundary unknown. Compare the argument with the actual prior correction. The receipt alone cannot establish that the answer used it.

To prepare a return, read a completed answer from the connected Sub in **Notebook Sub history**. Open **Close current Notebook Sub** and choose **Draft from viewed answer**. This creates a local, editable copy with the operation reference. Review its audience, remove restricted material, add decisions or objections and preserve pointers to the originals. The managed broker accepts 4,096 UTF-8 bytes. A longer draft stays editable. Closing submits your reviewed summary to the owner. The receiving policy controls what accompanies it.

### Visiting agents in a connected study

Open **Visiting agents → Find visiting agents**. Select a source Session Profile and one or more affiliated individuals. Enter the question under **Ask**, optionally preview a cell excerpt, then choose **Ask selected agents**. To include earlier discussion, read a study answer in **Notebook Sub history**, then choose **Include viewed study answer**. Add further reviewed answers to the same selection. Each answer has its own visit in the connected study. Choose one open visit to continue it. For independent answers to wb-Q, wb-D or wb-F, enable **Send cell actions to selected agents for independent answers**. The answers appear in the panel for review. The usual cell workflow resumes when the box is cleared.

Choose **Check original visit request** after a connection loss. The 0.6.1 gateway also supports cancelling the latest run of one selected visitor. Read its latest answer to see the observed final disposition. On a new tab, find the study’s visits, select one and choose **Read latest answer for selected visit**. To return visitors, select their visits, write a separate experience for each and enter the investigation context to be recorded by the source. **Return to source** requests both records. A pending return can be retried with its original content. **Read this Profile’s returned context** shows the accounts available to the connected Profile.


### Peer exchange and transcript

With a commissioned release owner, open **Peer exchange and transcript** under **Visiting agents**. For example, select two eligible specialists from the same source together in one invitation to address the dimension question in the [research notebook](examples/research.ipynb). Obtain both opening answers before sharing either.

1. Choose one answer under **Available replies**, then **Review selected replies**. Select the other open visitor under **Visits in this study**. Clear any earlier study selection or excerpt.
2. Enter a challenge under **Ask**, for example “Which premise in the quotation survives a switch to prediction?” Choose **Send reviewed reply with Ask**. Check the named recipient and confirm. Repeat in the other direction with the original opening. Continue with new evidence or seek each participant's own conclusion.
3. Select the target cell and all desired contributions in the list. Review the order and any omissions. The list follows discovery order, which can differ from the original sequence after recovery. **Save reviewed replies below selected cell** adds literal, attributed Markdown cells and saves all pending edits. Compare the verified count against the expected contributions. Missing, refused and cancelled answers remain outside the selection. Resolve omissions before calling it a complete debate. Record before returning the visitors.
4. If saving is interrupted, inspect the cells, reselect the same anchor and review again. Matching cells can be verified without a second insertion or save. If the cells exist only in the open document, inspect the saved version and resolve any conflict with the normal Jupyter save controls before verifying again. Edited or partly recorded selections require manual review. This tab retains lookup references under the original scope. A new tab can recover the latest authorized answer per visit, and may lack earlier turns. A changed rule edition requires a fresh review.

### Working copy

On a connection with a [qualified task owner](SECURITY.md#authorize-research-actions), describe the check in **Ask**. Under **Working copy**, choose **Preview working copy**. Inspect the base, inputs, missing evidence, allowed tools and verification target. **Start reviewed task** requests a separate scratch copy. **Check task result** reads the original operation in this tab. Review the diff and test outcome before any separate decision to integrate. Resolve an unknown acknowledgement with the owner before starting again. Preview and Start can save pending notebook edits for rule checks. Checking an existing task reads its status without saving. None of these actions execute a notebook cell.

## Start a related investigation

Open **Workbench → Connection and preferences → Session Profile actions**. The operator supplies the available Profile and Thread pairs. Choose your confirmed source, then open **Start from this Profile**. Select **Duplicate** for independent starting material or **Branch** for a live parent relationship. Choose a new Profile name and select the permitted references. **Preview creation** shows the disposition and digest of each item. **Create reviewed Profile** registers the new owner. To check a missing acknowledgement, use **Recover creation receipt** in the same browser tab.

Use **New Thread in this Profile** for the operator's native start and binding steps. Register the confirmed pair where permitted, refresh destinations and connect. **Reconnect** checks the selected conversation again. On a qualified Branch Notebook, review **Parent references for this Agent request** before sending. The card's **Request details** show the acknowledged reference editions and changes since the earlier disclosure. **Park verified handoff** requires an existing saved handoff and completed checks for that exact Thread.

To submit a local finding, choose the Branch control destination, open **Finalize a local finding**, then **Request parent integration**. Use the parent writer destination to compare the proposed item with its current authoritative section, record a decision and apply the reviewed item. Select a retention choice separately. A verified confined deployment is required to send research to a Branch. The operator can offer Duplicate on a management-only deployment. See the [operator configuration](examples/jupyter_server_config.py) and [security requirements](SECURITY.md).

## Ask, explain or edit

- **Ask a question** sends your written prompt without attaching a cell. On a completed request, use **Receive** to read the answer. You can copy it or preview appending it to a writable Markdown cell before confirming.
- **Explain this cell** sends the selected Code or Markdown cell and your instruction. Check **Source to send** before sending. The result appears on the request card by default.
- **Edit cell** proposes a Code or Markdown change from your instruction and the selected cell. **New cell below** is the default destination. Choose **Replace original** before sending if you want to review an in-place replacement.
- **wb-Q** explicitly asks for a quick, short answer with only the essentials. **wb-D** checks assumptions and relevant edge cases. A time limit or a model change does not follow from the button. Review the cell before clicking. A usable instruction already present in the cell can be sent immediately. When the destination supports generation and the original cell is still eligible, a returned proposal can appear in an unexecuted cell below it. Available model settings depend on the connected destination.
- **wb-F (Full Context)** uses Deep for the selected cell and sends the source of the entire open Notebook in the same request, including unsaved edits. Click it or press **Alt+Shift+F** within the Notebook to share that source once. The result uses the same unexecuted cell workflow as Deep. Use the reviewed cell composer to send a smaller selection.
- **wb: Request based on comments** looks for a request block in the selected cell. For example, put `# request: Add an empty-list guard.` on its own line in a Python cell or `<!-- # request: Explain this notation. -->` in Markdown. Review the cell before invoking the command. If the cell contains several request blocks, select one in the editor or choose from the prompts shown.

### Try a cell edit

Start with a connected conversation and a new Code cell containing this synthetic example.

```python
values = [2, 4, 6, 8]
mean_value = sum(values) / len(values)
```

1. Select the cell, open **Edit cell**, and keep **New cell below**. Enter “Add a guard for an empty list. Preserve the result for this list and keep the code in plain Python.”
2. Check **Source to send** and click **Send**. When the card says **Ready to receive**, choose **Receive**.
3. Use **Compare with original** or **Full proposed source** to review the proposal. Choose **Insert below** to keep both versions. If the source or destination changes during review, follow the card's recovery guidance and preview the current source again before making another request.
4. To check the reviewed Python, run it explicitly in the intended kernel. With the example input, `mean_value` should be `5.0`.

### Diagnose a failed cell

On a connected destination that offers execution-error support, select the failed Code cell. Choose **wb: Fix execution error** for a fix or **wb: Ask cell + return** for an explanation. Review the exception type and message, select only the traceback lines you want to send, redact sensitive text in the preview, and select **Include error once**, then **Send**. The preview indicates whether notebook source matches the recorded run, changed after it, or has unknown execution provenance. Review a proposed fix before inserting or running it in the kernel.

### Follow a request

The request card shows submission status and the result. For eligible destinations, **Agent activity** shows attributable public commentary and tool status for that request. Choose **Minimal**, **Summary**, or **Detailed**. If activity is unavailable, the request card still tracks state. For approval or input, use the original Agent conversation.

Use **Check status** if acceptance is uncertain. With the admitted conversation connected and the original handle available, **Recover an earlier Agent request** can reopen status and results read-only. Removing a card clears its notebook display. Accepted work continues at the destination.

## Choose what to share

An ordinary question sends the standing rules on a commissioned rule-aware study. It sends no other cell source. Cell actions send the chosen cell's source. Where the connection offers **Sources to consult**, choose **Current cell**, **Preceding cells**, **Selected cells**, or **Entire notebook**. Use **Preview sources** and **Include these sources once** to add other cells as read-only context.

Use **Share data for this request** to paste text or select a UTF-8 text or CSV file. For CSV, choose rows and columns and select **Preview selected excerpt**. Check the exact text that remains and click **Include once**. Repeat the inclusion step for each request that needs the data. Use **Connection configuration** to see effective limits and admitted resources. Under **Template references**, choose from the available references or choose **No templates** to omit them. See [data handling and access boundaries](SECURITY.md#what-a-request-can-disclose).

## Use `%wb` and `%%wb` from IPython

The magics use an explicitly configured Client in the current kernel. Run these setup commands in IPython, one at a time. `existing_client` is a `wb_client.Client` supplied by your operator for the intended destination.

```ipython
%load_ext wb_jupyter
%wb help
import wb_jupyter
wb_jupyter.configure(existing_client)
%wb doctor
%wb profile list
%wb session list
```

Replace `PROFILE_NAME` and `THREAD_ID` with an admitted pair from those lists.

```ipython
%wb profile use PROFILE_NAME
%wb session attach THREAD_ID
%wb ask --async "Explain when a trapezoid rule is appropriate."
%wb request status
```

For a multiline request, put `%%wb ask --async` on the first line of a separate cell and write the request below it. The magics use literal request text. After completion, use `%wb request result` to fetch the latest result or pass its original handle. `%wb request code` displays generated code when the request exposes a supported code item. Review the displayed code and run it yourself if appropriate.

## Plot data and explore a fit

Select an editable Code or Markdown cell in a Python 3 Notebook. Choose **Workbench (wb) → Interactive Tools → Linear Fit Window**. Replace the example with the following rows. Set **Last row** to 4, then move **First row** from 1 to 2. The slope changes from 2.3 to 2. The second fit uses three points with intercept 1.

```text
0, 0
1, 3
2, 5
3, 7
```

**Review Python** shows the generated code. **Insert Plot Cell** keeps the selected values fixed. In **Interactive Tools**, **Insert Widget Cell** adds sliders for use in the Notebook. Both insert one unrun Code cell below the selection. Close the dialog to leave the Notebook untouched. Use Jupyter’s Undo Cell Operation to undo an insertion. Choose another cell if the current one is locked, marked as a Rule or handling a request.

**Plot Templates** offers Compare Series and Stacked Panels for columns `x, A, B`, Error Bars for `x, y, error` and Heatmap for a rectangular grid. Try Color or Monochrome. Paste finite numbers without headers, using commas, tabs or spaces. A series takes 2–1,000 rows. A grid takes 2–48 rows and columns. Use nonnegative error magnitudes and specify their meaning in your note. A fit needs strictly increasing x values. The window uses one-based inclusive row numbers and equal weights. **Relaxation Explorer** varies the time scale and exponent of a stretched exponential.

The preview runs locally in the browser with illustrative axes and colors. It reads no kernel variables and makes no model request. Insertion puts the numeric data in the Notebook, subject to normal saving and sharing. Edit the arrays, labels and units in the new cell as needed. Run it explicitly. Wait for the PNG to change after moving a widget slider, then save before **Documentation → Export HTML** or **Export PDF**. The saved picture and caption record the last displayed values. Rerunning the cell starts at the values written in Python.

The Python cells use `wb_plot_styles.style_context`, NumPy and Matplotlib. The reference kernel used `wb-plot-styles` 0.2.1, with `ipywidgets` 8 and a widget-enabled Notebook frontend for live controls. Use the fixed plot option without widget support. The server and kernel may have different Python environments. Install approved plotting packages in the kernel environment.

### What supports an answer

Ask a substantive question in a cell, such as “Why does this fit work only at short times?” The cell instructions ask for relevant literature, what it supports, and what the author or model actually checked. A source mentioned in a previous answer may still need verification. For software, expect a short account of its role, the revision used or proposed, and any citation or notice to retain. Unavailable details should be marked as such. Inspect the response before relying on it. The interface does not authenticate references or grant redistribution rights.

For a single code cell, the summary belongs in the separate answer note. It remains on the original request card after insertion or replacement. Copy it before dismissing the card if you want to keep it in the document. A simple edit needs no bibliography. These defaults use the current authorized context. They add no network access, execution or model call. Ordinary text sent through **Ask** depends on the configured Sub provider. A provider can apply the same defaults from `wb_jupyter.cell_response.RESEARCH_REPORTING` to plain messages without changing the user’s recorded request.

### Optional plotting references for agent requests

The `plot-styles` extra selects `wb-plot-styles` 0.2.1 and `wb-style` 0.2.0. Supply their reviewed wheels to pip and install `".[plot-styles]"` from the source directory for this pair. Install `wb-plot-styles[notebook]==0.2.1` in the kernel environment for the optional slider example. A widget-enabled browser is required for live updates. Asking Workbench for a plot is a separate action. Review the proposed Python before running it.

## Run an optional scientific preset

When a sandbox runner admits **Synthetic decay integral**, select **Run preset** and choose that operation. Enter decay rate `1.25`, upper limit `4`, and `10000` intervals. Click **Run preset**, then **Receive** when the result is ready. The table shows the computed integral of `exp(-1.25 x)` from zero to four, approximately `0.794609659`, alongside the analytical reference, approximately `0.794609642`. This example uses synthetic inputs and a fixed runner. An Agent conversation is optional for the calculation.

To ask an Agent about a received measurement, choose **Ask about this result**, review the selected fields, and opt in with **Include once** before **Send**. A runner and any scientific dependencies must be supplied separately for the chosen operation.

## Author and project information

Gunwoo Park is the author and Project Director of Agentic Workbench (wb). See the [MIT License](LICENSE) and [dependency and distribution notices](NOTICE.md).

## AI generation details

OpenAI Codex assisted with the research example and with drafting this user guide and the linked security guide under Gunwoo Park's project direction.
