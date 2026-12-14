# Run the local examples

[Start page](../README.md) · [Screenshots](../interface-guide/en/report.html) · [Security](../notebook/SECURITY.md) · [Credits](../interface-guide/en/report.html#provenance)

Use a fresh POSIX environment. The commands below start at the application root, beside `verify.py`. They assume Python 3.11 or later and the normal build dependencies in each package. The checked environment used Python 3.13 on Linux. On another host, verify the local interpreter, browser and networking before using real work.

## Start with Org alone

The prebuilt Org companion uses a file editor. It needs no agent backend, Notebook application wheel, template checkout or Node at runtime. Start in an extracted copy and use a temporary working directory.

```sh
python3 -IB verify.py
app="$PWD"
work="$(mktemp -d)"
python3 -m venv "$work/venv"
. "$work/venv/bin/activate"
mkdir "$work/books" "$work/config" "$work/data" "$work/runtime"
export JUPYTER_CONFIG_DIR="$work/config" JUPYTER_DATA_DIR="$work/data"
export JUPYTER_RUNTIME_DIR="$work/runtime"
cp -R "$app/org-viewer" "$work/org-viewer"
cp "$app/interface-guide/examples/Walk.org" "$app/interface-guide/examples/calibration.png" "$work/books/"
cd "$work"
python -m pip install ./org-viewer
python -m pip check
jupyter labextension list
jupyter notebook --no-browser --ServerApp.ip=127.0.0.1 --ServerApp.root_dir="$work/books"
```

Open the local address printed by Jupyter. Protect the login URL. Open `Walk.org` in the editor and select **wb-org**. Follow the equation, switch between the editor and the reading pane, then try **Org Capture**. The [Org instructions](../org-viewer/README.md) explain what stays in the tab and how to save. Keep personal notes outside this example. Stop the example server before changing its environment. Keep the same shell and working directory for the next steps.

## Add Notebook and Quarto

Use a reviewed, independently obtained `wb-client` **0.2.5** wheel and a local **wb-templates 0.8.0** collection. Set `CLIENT_WHEEL` to the absolute wheel path and `TEMPLATES` to the absolute collection path. Each command below uses a working copy. A fresh pip environment may need access to its configured index for third-party packages. For an offline install first supply the complete compatible Python wheel set, including setuptools 84.2.1, then export `PIP_NO_INDEX=1` and `PIP_FIND_LINKS` pointing to that directory.

```sh
: "${CLIENT_WHEEL:?select the reviewed wb-client 0.2.5 wheel}"
: "${TEMPLATES:?select wb-templates 0.8.0}"
python -IB "$TEMPLATES/tools/verify_manifest.py"
cp -R "$app/notebook" "$work/notebook"
python -IB "$TEMPLATES/tools/export_template.py" --template scientific-publishing --destination "$work/publishing"
python -m pip install "$CLIENT_WHEEL" "$work/publishing" "$work/notebook[notebook,documentation]"
python -m pip check
jupyter server extension list
jupyter labextension list
cp "$app/interface-guide/examples/With_plot.ipynb" "$work/books/"
```

Check for `wb_jupyter` in the server extension list and for `wb-notebook` 0.8.0-rc.8 and `wb-org-reader` 0.3.1 in the frontend list. The legacy `wb-jupyter` distribution has overlapping files. Use its own environment if you need that package.

### Open the reading example

Use [the supplied configuration](reading_config.py) only on a fresh, trusted, single-user Jupyter server. It binds Jupyter to loopback and uses a dedicated token identity. It adds a local exporter with no model or job connection. Jupyter kernels still have the permissions of your operating system account. Run under an ordinary isolated account, review the files first and protect that account and its mount permissions.

Choose the trusted Quarto executable. For PDF install Chromium with its usual sandbox enabled. Set `WB_CHROMIUM` explicitly if necessary. The example uses Chromium from the server path when available.

```sh
export WB_QUARTO="$(command -v quarto)"
"$WB_QUARTO" --version
export JUPYTER_TOKEN_FILE="$work/reader-token"
python -IB - <<'PY'
import os, secrets
fd = os.open(os.environ["JUPYTER_TOKEN_FILE"], os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
with os.fdopen(fd, "w", encoding="ascii") as output:
    output.write(secrets.token_hex(32))
PY
python -IB -m notebook --no-browser --config="$app/examples/reading_config.py" --ServerApp.root_dir="$work/books"
```

Keep the printed Jupyter URL private. If the login form asks for a token, use the contents of the new `reader-token` file on the same machine. Reuse that protected file only for this example. For a fresh run choose a new work directory.

1. Open `With_plot.ipynb`. Its figure is already saved. Leave the cells unexecuted.
2. Choose **Workbench (wb) → Documentation → Review Section Tree**. If Jupyter shows unsaved changes, **Use last saved copy** reads the file on disk. Save your own edits first if you want to include them.
3. Choose **Preview**. Look under **Predict the displacement** for the equation and **Compare the saved estimates** for the graph. At 2 s the saved mean square displacement is 5.917 ± 0.053 µm² (sample standard error). The free-diffusion prediction is 6 µm².
4. Save the tree or export HTML. **Single page** keeps the note together. For **Multiple pages**, extract the ZIP and open `chapter-001.html`. The graph is in the second chapter of this example. **Export PDF** uses local Chromium. The separate AI-assisted preparation route needs a connected study.
5. For a changed source, refresh the outline and reconcile your earlier choices. The [sample tree](../interface-guide/examples/tree.json) is bound to the exact saved example.

If the renderer is unavailable, check the selected Python environment, the absolute Quarto path and whether Chromium can print under the server account. Use the HTML copy while repairing PDF support. Never switch off the browser sandbox to make this example work.

## What requires another installation?

| Action | Required input |
|---|---|
| Run the saved-data plotting cell | [Unexecuted example](../interface-guide/examples/Saved_diffusion.ipynb), [synthetic data](../interface-guide/examples/diffusion.json) in the same folder and Matplotlib in the chosen kernel. Review the cell before running. |
| Use Notebook styles | In a working copy of the selected Templates, install `./plot-styles[notebook]` and `./wb-style` in the chosen kernel environment. These provide `wb-plot-styles[notebook]==0.2.1` with ipywidgets and `wb-style==0.2.0`. For the Jupyter menu use [the plot controls](../notebook/README.md). |
| Review one request with an Agent | A separately configured [endpoint](../notebook/examples/jupyter_server_config.py) or [managed study](../notebook/examples/managed_study_config.py) and a trusted operator. Configure it separately from this demonstration. |
| Follow a job after changing cells | The [queue example](../sandbox-queue/README.md) includes a temporary local test. An authenticated site owns the live dispatch and authorization. |

Run these commands where the browser and the server can reach the same loopback interface. A container boundary can change that assumption. This demonstration does not expose a server on another interface or configure a Host connection. See [the field guide](../interface-guide/en/report.html#about) for the scope of the screenshots and examples.

## Choose a Workbench scope

For the full Workbench, give the reviewed wb-plugin-installer 0.4.0 helper the local **wb-applications** catalog directory containing the application folders. Put wb-plugins and wb-templates beside it, or supply their paths. Ask for **minimum** to start with a Session Profile, a Template exercise and the [finished reading](../interface-guide/examples/reading.html), or **normal** to prepare the regular collection and check the application sources and matching Client. Finish with the Installer’s `doctor` in the receiving workspace. A source check cannot show that a service is running. For this application alone, the independent setup above still applies.
