# The Jupyter interface for Agentic Workbench

**Project direction by Gunwoo Park** · [Illustrated guide](interface-guide/en/report.html) · [Short tour](interface-guide/en/slides.html) · [Guide PDF](interface-guide/en/report.pdf) · [Editorial assistance](interface-guide/en/report.html#provenance)

**What mean square displacement do we expect after two seconds of free diffusion?** Open the [worked note](interface-guide/examples/reading.html#fig-1) and compare the last point with the prediction. The saved observation and its uncertainty have different meanings. See the [question and job](interface-guide/examples/Diffusion.ipynb), inspect the [saved plot and code](interface-guide/examples/With_plot.ipynb) or follow [the example with screenshots](interface-guide/README.md).

[![The exported note compares saved displacement estimates with the prediction 6Dt.](interface-guide/en/figures/read.png)](interface-guide/examples/reading.html#fig-1)

## Keep the answer when the request changes

Review the proposed cells first. **Insert below** stays beside **Collapse answer** on the request card. The longer review also keeps **Insert reviewed cells below original** at the end. Both insert once at the unchanged request. A single ordinary reply can still be inserted automatically. Code remains unexecuted.

If the original request changed, **Insert below** is disabled. Choose **Copy cells**, select the destination cell in the same Jupyter tab, press **Esc**, then **V**. This uses the Jupyter cell clipboard and replaces its previous contents. Check the destination first. The paste is a new, manual edit and can be repeated.

After a reload, open **Workbench → Notebook Sub history**, choose the study, **List requests**, select the request and **Read selected record**. **Copy cells** appears when the stored typed source agrees with the verified preview. History never edits the notebook. A malformed original or a preview requiring a JSON repair may be readable only. Do not resend a calculation to retrieve an answer.

## Choose a way to try it

| Goal | Start here | What you need |
|---|---|---|
| Read the study | [Finished reading](interface-guide/examples/reading.html) and [print copy](interface-guide/examples/reading.pdf) | Extract the whole folder and open locally. No installation or service. |
| Edit an Org note | [Find an equation, add a comment and export](examples/README.md#start-with-org-alone) | The included `wb-org-reader` 0.3.1 source with prebuilt assets, Notebook 7.4.7. No Client or Agent. |
| Turn a saved Notebook into a document | [Local setup](examples/README.md) and [the sectioning controls](notebook/README.md#make-a-reading-copy) | `wb-notebook` 0.8.0rc8, separately supplied `wb-client` 0.2.5, `wb-scientific-publishing` 0.4.0 and Quarto. PDF also needs Chromium. No inference provider. |
| Ask an Agent about a selected cell | [Connection and authority](notebook/SECURITY.md) and [Notebook controls](notebook/README.md) | A commissioned endpoint, stable identity, the appropriate grants and an admitted Session. |
| Check a reply that failed to display | [Check answer on the original cell](interface-guide/en/report.html#check-answer) | Use the original managed study. Inspect any calculation separately before sending again. |
| Run a program on approved project inputs | [Ask for a calculation](interface-guide/en/report.html#project-jobs) and [test the optional worker](sandbox-queue/PROJECT.md) | An authenticated Linux operator must admit project work separately. The application ships no account or access policy. |
| Keep working while a job runs | [Run a queue exercise](sandbox-queue/README.md#try-the-queue-without-a-server) | The first integral gives 2. Use the public task library, sample adapter and SDK. A real Notebook submission also requires a managed broker. |

## Before installing

From this directory, verify the extracted copy against the [application inventory](DISTRIBUTION_MANIFEST.json).

```sh
python3 -IB verify.py
```

Compare the printed digest with the one supplied by the maintainer. The check covers hidden files, both browser modules, the guide and the nested Notebook manifest. Do it before building or editing. Work from copies and put build directories outside this folder. [Installation, examples and troubleshooting](examples/README.md) include a first run for researchers without an Agent connection. [Verification recipes](verification/README.md) distinguish the synthetic tests from a commissioned service.

## Which versions travel together?

Use the [collection setup](examples/README.md#choose-a-workbench-scope) if you also want Plugins and Templates. This is a portable application candidate. The original source candidate was 0.8.0rc2. This edition uses the public **wb-templates 0.8.0** collection. The optional style references pair `wb-plot-styles` 0.2.1 with the plotting-only `wb-style` 0.2.0. The optional local extra accepts `wb-python` through 0.10.0, which supplies the reviewed-passage link. The task library is `wb-agent-interface` 0.2.0. The Org companion consumes `@wb/research-ui` 0.2.0 at build time. Its compiled assets and [third-party notices](org-viewer/labextension/NOTICES.txt) are included. The [new Notebook examples](interface-guide/en/report.html#new-notebook) in guide 1.4 show the starter and the optional Org entry. Earlier Org panels retain their original 0.2.2 display. See [the adapter changes](org-viewer/README.md) for what moved into the Template.

Keep the Client separate. A source tree or wheel marked 0.2.3 does not satisfy this application's 0.2.5 requirement. No Client wheel, credential, policy, account, user Notebook, model, cluster, live tool permission or application server is included. Host-to-sandbox transport and multiuser service isolation require verification at the destination.

## Moving the demonstration

Transfer this whole directory, including `notebook/.gitignore`, both `labextension` directories, licenses, the guide and the [verification utility](verify.py). Keep the directory layout intact. The browser assets in each application are built from the corresponding source. Rebuild only in a copy. The guide links to its local data, figures and examples. A catalog checkout alone may omit independent application directories. This package has no Git history inside it.

The [MIT license](LICENSE) covers the project-owned application material. Retain the [Notebook notice](notebook/NOTICE.md), [webpack license](notebook/labextension/LICENSE-webpack.txt), [Org bundle notices](org-viewer/labextension/NOTICES.txt), [guide license](interface-guide/en/LICENSE) and [renderer notices](interface-guide/en/THIRD_PARTY_NOTICES.md). The [software table](interface-guide/en/report.html#software) describes the tools used for that guide. Your data, code and optional external software retain their own terms. See the [security notes](notebook/SECURITY.md) before connecting any real account.
