# Org in the Jupyter editor · 0.3.1

[AI-generated text](../interface-guide/en/report.html#provenance) · Project direction by **Gunwoo Park**

Copy [Walk.org](../interface-guide/examples/Walk.org) and [calibration.png](../interface-guide/examples/calibration.png) into the same Jupyter folder. Open the Org copy in the text editor of Notebook 7.4.7. Choose **wb-org → Side by side**. Switch to **Viewer only**, **Editor only** or **Stacked** from the same menu. Start a new file from **New → wb-Org (Emacs)** in the file browser. Look below the standard actions, next to **wb-python 3** when available. The Org command also works on its own. The starter includes a local date. Jupyter owns Save, Undo, autosave and any checkpoint on open. Markdown uses Jupyter’s editor and preview.

- Use **Auto refresh** for short edits. Updates wait for a pause of 350 ms, or one second beyond 8,000 UTF-16 units. Large or equation-heavy files switch to manual refresh. **Refresh view** pulls the current editor text. Inspect an unfinished comment before replacing its snapshot.
- [Edit and fold](../interface-guide/en/report.html#org-edit) with Tab on a heading and Shift+Tab for the whole outline. Ctrl+K and Ctrl+Y cut and restore text. Ctrl+Space marks a region. Use the menu if the browser or input method takes a key. This is a scoped set of editing actions.
- **Insert** prepares a [file link, figure, Python listing or formula](../interface-guide/en/report.html#org-links). Inspect the generated Org before inserting. Named links and custom IDs jump to checked source locations. Opening an outside web link can leave the service.
- Choose **Agenda files** to register an existing file or create an inbox. A list belongs to a Session Profile or this Jupyter account. Global combines available registrations in this browser and account. It cannot grant access or enumerate unregistered files. Other tabs contribute saved text.
- From the editor or the Notebook Workbench menu, [capture an entry](../interface-guide/en/report.html#org-capture). **Now** resets local scheduling. **Review and save… → Append and save** appends to a clean target and checks the saved file. Look for **Saved entry in …**. **Add to editor** shows **Added to …** and changes the buffer. Save deliberately. Autosave can apply. **Paste entry** restores copied fields in Capture or inserts at the cursor from the editor menu. Check the destination after pasting. Inspect the file before retrying a failed save.
- [Export HTML or PDF](../interface-guide/en/report.html#org-export) uses the editor text. The browser requests selected local images through Jupyter and includes them in the reading copy. Review content, figures and author before sharing. Print through the browser. The [example](../interface-guide/examples/Walk.html) needs no kernel.

- Choose **Use selected text**, confirm the exact passage and select **Copy for Notebook** to get a literal Markdown quotation. Paste it into the Markdown cell you choose. Equation copies use the original TeX. No prompt or kernel runs.
- Choose **Comment here**, then **Keep in this tab**. **Download notes** before closing the editor or browser. Notes contain the quoted words. Use the same Jupyter path and editor text to **Load notes** again. Preserve any matching unsaved text first. Keep the original file if a mixed download reports skipped editions.
- This companion keeps no central comment database. Any delivery of a quote to a person, agent or service is a separate action. The [illustrated procedure](../interface-guide/en/report.html#org) explains the display modes and passage checks.

## Responsibility and limits

The optional companion uses **@wb/research-ui 0.2.0** from wb-templates. The [field guide](../interface-guide/en/report.html#org) pictures the previous 0.2.2 controls. In 0.3.1 the template owns reading, passage checks, refresh decisions, folding plans, dated entries, agenda rows, insertion forms, export and the print preview. The visible workflow and the passage file format stay the same.

| Local unit | Application responsibility |
|---|---|
| [index.js](index.js) and [menu schema](schema/preview.json) | Activate in Notebook 7, register commands, mount the reader on an Org editor and manage layouts |
| [editing.js](editing.js) and [style.css](style.css) | Apply scoped CodeMirror keys, folds, selection, undo and pane sizes |
| [workspace.js](workspace.js) and [tools.js](tools.js) | Check paths, bind account and Profile registrations, read selected files, recheck a target, handle one-time tab transfers and verify saves |
| [reader.tsx](reader.tsx) | Attach the shared reader and print view, using explicit clipboard and note transfer callbacks |
| [workspace.test.ts](workspace.test.ts) | Check the Jupyter path policy with shared link, insertion and print tools |
| [build.cjs](build.cjs), [package.json](package.json) and [pyproject.toml](pyproject.toml) | Check matching versions, keep rendering out of the text commands, retain notices and package the browser extension |

The Org wheel can run with Jupyter Notebook alone. Its Workbench menu also offers Agenda and Capture. Without a configured Profile, use the account list. There is no dependency on a Studio server. Source blocks, includes and embeds never run in the reader.



The reader accepts at most 600,000 UTF-16 code units and 14,000 lines after line-ending normalization. A reference records a path fingerprint, SHA-256 of the UTF-8 editor text after LF normalization, line positions and an exact quote. Selected character positions use Unicode code points with a zero-based, exclusive end. The file fingerprint distinguishes versions and cannot establish authorship. Restore checks the location, quote and identity and refuses conflicting versions of the same note. Limits are 16 KiB per quote, 4,096 UTF-16 units per comment and 64 notes within 1 MiB. Use the source editor for larger documents or unsupported Org syntax. Use an authenticated secure browser context with Web Crypto.

## Build a separate wheel

Use reviewed source copies of this directory, the `frontend` directory from wb-notebook 0.8.0rc8, and `research-ui` from wb-templates. Keep the sibling interface guide beside this directory. Check the two sample files before copying them. Start here with Node 24, npm 11 and Python 3.11 or later. Set `NOTEBOOK` and `RESEARCH_UI` to the absolute paths of the two source roots. The frontend lock supplies Webpack 5.110.3. The companion lock selects React 19.2.6, MathJax 3.2.2, TypeScript 5.9.3 and esbuild 0.28.2. The build uses the local template. No npm package publication is required.

```sh
set -eu
: "${NOTEBOOK:?set NOTEBOOK to the wb-notebook source}"
: "${RESEARCH_UI:?set RESEARCH_UI to research-ui 0.2.0}"
build="$(mktemp -d)"
guide="$(cd ../interface-guide/examples && pwd)"
mkdir "$build/reader" "$build/frontend" "$build/reader/research-ui"
cp -R LICENSE *.js *.cjs *.ts *.tsx *.css *.json pyproject.toml schema "$build/reader/"
cp "$NOTEBOOK"/frontend/package*.json "$build/frontend/"
(cd "$RESEARCH_UI" && cp -R src package.json math-config.json paper-and-ink.tokens.json LICENSE NOTICE.md "$build/reader/research-ui/")
cd "$build/frontend"
npm ci --ignore-scripts --no-audit --no-fund
export NODE_PATH="$build/frontend/node_modules"
cd "$build/reader"
npm ci --ignore-scripts --no-audit --no-fund
npm run typecheck
npm run build
npm test
python3 -m pip wheel --no-deps . --wheel-dir "$build/wheels"
python3 -m venv "$build/server"
"$build/server/bin/python" -m pip install "$build"/wheels/wb_org_reader-0.3.1-*.whl
"$build/server/bin/python" -m pip check
mkdir "$build/notes"
cp "$guide/Walk.org" "$guide/calibration.png" "$build/notes/"
"$build/server/bin/jupyter" notebook --no-browser --ServerApp.root_dir="$build/notes"
```

For a disconnected build, add `--offline` to both npm installs with a populated cache. Before both pip calls set `export PIP_NO_INDEX=1` and `export PIP_FIND_LINKS=/absolute/wheelhouse`. Supply setuptools 84.2.1, Notebook 7.4.7 and their platform dependencies there. Open the private local URL shown by Jupyter. Try **New → wb-Org (Emacs)**, insert an equation and undo it. Save the document, register it in **Agenda files**, capture one task and check it in the saved file. Try a reading copy with code hidden. Use **Close** after a preview. Open the copied Walk.org in the same folder to see the illustrated case.

Keep `labextension/NOTICES.txt` with the compiled extension. For an existing service, review the target environment and preserve a restorable copy first. A browser refresh loads a new frontend only after installation and service discovery. Distribute the project code under [MIT](LICENSE) and retain the bundled third-party terms.
