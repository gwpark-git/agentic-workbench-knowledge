# Verify a copy of the interface

[Overview](../README.md) · [Local example](../examples/README.md) · [Documentation and credits](../interface-guide/en/report.html#provenance)

## Start with the files you received

Run `python3 -IB verify.py` from the application root. Compare the digest against the expected application edition. That verifies local contents only. Work on a copy. Keep the separately supplied Client and any existing Jupyter installation outside the checkout.

The candidate pairs `wb-notebook` 0.8.0rc8 with `wb-org-reader` 0.3.1. The optional local check uses the public Python SDK 0.10.0, Client 0.2.5 and wb-templates 0.8.0. The Jupyter browser assets are included. Building a wheel from these assets needs Python and setuptools 84.2.1. Rebuilding the assets themselves uses Node 24 and npm 11 with the two lockfiles and the matching Template. Use an ordinary POSIX account in an isolated environment.

## Test the selected public sources

Start at the application root in an empty virtual environment. Set `CLIENT_WHEEL`, `TEMPLATES` and `PLUGINS` to absolute paths for reviewed inputs. Use copies from the same editions. The scripts use temporary test identities, local workers and synthetic data. No live agent endpoint or SSH account is needed.

```sh
set -eu
: "${CLIENT_WHEEL:?select the wb-client 0.2.5 wheel}"
: "${TEMPLATES:?select wb-templates 0.8.0}"
: "${PLUGINS:?select the matching wb-plugins edition}"
export PLUGINS
app="$PWD"
build="$(mktemp -d)"
python -IB verify.py
cp -R notebook org-viewer "$build/"
for part in wb-python agent-interface plot-styles wb-style scientific-io scientific-publishing
do
  python -IB "$TEMPLATES/tools/export_template.py" --template "$part" --destination "$build/$part"
done
cd "$build"
python -m pip install "$CLIENT_WHEEL" ./wb-python ./agent-interface './plot-styles[notebook]' \
  ./wb-style ./scientific-io ./scientific-publishing ./org-viewer \
  './notebook[notebook,local,science,plot-styles,documentation,lab]'
python -IB -m pip check
python -IB notebook/frontend/build_style_references.py "$TEMPLATES" --check
export WB_NOTEBOOK_TEST_HELPER="$PLUGINS/wb-session-protocols/scripts/session_protocols.py"
python -B -m unittest discover -s "$app/verification/tests" -v
for check in "$app"/verification/tests/*.mjs
do
  node "$check"
done
PYTHONPATH="$build/agent-interface/examples" python -B -m unittest discover -s "$app/sandbox-queue" -p 'test*jobs.py' -v
```

Python tests cover IPython input, saved-cell identity, selected context, mixed responses, review, recovery, permissions, visits and stale operations. Browser-module tests cover plot recipes, follow-up continuity and paged results. Node can report a module detection warning while loading frontend source in these tests. The queue checks launch the fixed synthetic workers. These profile fixtures were checked with Session Protocols 0.12.3. A missing optional owner can cause a skip. Read the actual reason.

### Optional CSV-to-script test

The public Scientific Plotting Plugin supplies a Python module. It needs `wb-scientific-io` and the plotting packages above. The worker starts Python in isolated mode, so a temporary `PYTHONPATH` in the parent cannot supply this module to the worker. Use this extra step only with a reviewed copy of the Plugin and the fresh test environment. It refuses to overwrite an existing module.

```sh
python -IB - <<'PY'
from pathlib import Path
import os, shutil, sys, sysconfig
if sys.prefix == sys.base_prefix:
    raise SystemExit("Use the disposable virtual environment")
source = Path(os.environ["PLUGINS"]) / "wb-scientific-plotting"
dest = Path(sysconfig.get_path("purelib")) / "wb_scientific_plotting"
if dest.exists() or dest.is_symlink() or not dest.resolve().is_relative_to(Path(sys.prefix).resolve()):
    raise SystemExit("Choose an empty environment")
shutil.copytree(source / dest.name, dest)
shutil.copyfile(source / "LICENSE", dest / "LICENSE")
PY
python -B -m unittest discover -s "$app/verification/tests" -p test_research_presets.py -v
```

Expect the CSV task to produce a reviewable script without executing the returned text. A separate porous-sphere reference adapter is outside this distribution. Its optional test is expected to skip. The other release checks do not establish that solver's availability.

## Rebuild or remove

In the temporary `notebook/frontend` copy, run `npm ci --ignore-scripts --no-audit --no-fund` followed by `npm run build`. Compare the entry and chunk against the distributed `labextension`. Follow [the Org instructions](../org-viewer/README.md#build-a-separate-wheel) to rebuild the second extension from `research-ui`. The 0.3.1 wheel assembles independently from the prebuilt assets as well. Keep the matching notices.

For a real browser check, follow [the local example](../examples/README.md#open-the-reading-example). Review the generated tree, locate the equation and compare the saved graph with the HTML and PDF. Check that the selected file on disk is unchanged. For Org, edit a temporary note, refresh, open a reference, save an entry and verify the saved file after reopening it.

To leave the exercise, close the temporary server and remove the test environment only after saving any work you need. Preserve real account settings, source editions and job receipts under their original owner. No service is provisioned by these tests.

## Check the optional starter

Run `node --test notebook/frontend/starter.test.mjs` from the application root. In a disposable directory compare **New → Python 3 (ipykernel)** with **wb-python 3**. The first opens a blank Notebook. The second adds two Markdown cells and an empty Code cell. Confirm the local time zone and the connected User ID or the setup hint. Use **wb-?** in Code and Markdown. Repeating it should leave one reference. The buttons should send no question and execute no cell. With the optional companion, **wb-Org (Emacs)** creates an ordinary Org file. [Illustrated check](../interface-guide/en/report.html#new-notebook).

### Check a request and its return

Use a disposable connection and an invented example. Mark a Rule in a saved, permitted Notebook. Open **Workbench** to check the badge. On a copied file with no matching path a marked Rule must prevent sending. On the allowed file, confirm the first saved adoption. Editing the Rule should select a successor on an inherited study. Keep the two replies separate.

Ask for an explanation with Python via **wb-D**. When the test provider returns a sequence, use **Collapse answer** and **Show answer** before and after **Insert reviewed cells below original**. The first view starts open. Pressing Enter or Space on the toggle must never resend or insert. Removing the card must keep the Markdown and the unexecuted Code. Compare the saved cells. **wb-Q** should request a short answer once per submission. See [the illustrated steps](../interface-guide/en/report.html#cells) and the shape and mode checks in the study tests.

### Recover a reply on its original cell

Run [the isolated parser and transport cases](tests/test_long_answers.py) in the same test environment. Include a lost result read, a long typed sequence, a repeated field and a missing escape in Markdown math. In an authenticated disposable study, choose [Check answer](../interface-guide/en/report.html#check-answer) after the lost read. Confirm one submission and the same operation on each read. A recovered proposal needs review. Edit the original or select a different cell before attempting insertion. Verify that neither receives a change. A repeated field should produce a plain text disclosure without insert or run controls. Read the original again after reload using Notebook Sub history.

### Check a new project calculation

Follow [the store tests](../sandbox-queue/PROJECT.md#test-the-boundary-without-an-account) with the same example adapter. For a live exercise use a disposable, authenticated peer, synthetic data and a reviewed Linux worker. Installing the application alone leaves this route unavailable.

1. Give the first study a calculation that saves 42 to a CSV and takes long enough for a second question. Check that the first reply carries a real job ID. Ask a short question in the same study while the receipt shows the calculation is pending. A proposal alone should have no job.
2. Check the [project panel](../interface-guide/en/report.html#project-jobs) after refresh. A different selected cell must remain untouched. Edit the original and confirm that insertion is unavailable. Restore its exact contents and review the saved file. Reloading the browser should recover the original job, with no second submission.
3. Insert only at the original cell, confirm that the loader has no output and then run it once. Compare the loaded value, file size and digest. Request cancellation of a different pending job. Repeat in an admitted, saved Rule scope. Check refusal from another study. Keep study, job and kernel receipts separate.

The illustrated project exercise used a scripted provider with a native tool and real computation. It verifies the transport. A service still needs its own review of natural-language behavior and permitted inputs.
