# The Jupyter interface

[AI-generated text](en/report.html#provenance) · Project direction by **Gunwoo Park** · Edition 1.4 · 14 December 2026

**Open [the field guide](en/report.html)** or try the [finished graph](examples/reading.html#fig-1) first. Compare the last point with the prediction at two seconds. Use the [slide tour](en/slides.html) for a short demonstration. The [guide PDF](en/report.pdf) and [example PDF](examples/reading.pdf) are distinct documents.

## Use the examples

Start with [the New menu](en/report.html#new-notebook). Choose an empty Notebook, a dated research starter or an Org file. Read the [Markdown guide](en/figures/starter.png) or see [how the same help looks in Code](en/figures/help-code.png).

If a reply fails to open, [check the saved answer](en/report.html#check-answer) on the original card before sending again.

To ask a study to [run a new calculation](en/report.html#project-jobs), use a connection with **Project calculations**. The [preset form](en/report.html#jobs) works separately.

Extract the entire folder first. The HTML, figures and data are local. Keep the sibling folders together for links between documents. The browser may display text files instead of downloading them. Use the original filenames when saving a copy.

- [With_plot.ipynb](examples/With_plot.ipynb) contains the saved graph. Open the Notebook or the [rendered note](examples/reading.html) without executing it. [tree.json](examples/tree.json) is bound to the exact bytes of that Notebook.
- [Saved_diffusion.ipynb](examples/Saved_diffusion.ipynb) starts unexecuted. Inspect its single Python cell before running. Put [diffusion.json](examples/diffusion.json) beside it. Python and Matplotlib suffice for the redraw. The optional local plotting style is used when available.
- [Diffusion.ipynb](examples/Diffusion.ipynb) contains a question, a job recipe and a separate example sentence for a Rule. These need the corresponding configured service for their actions.
- [Walk.org](examples/Walk.org), [calibration.png](examples/calibration.png) and [Checks.org](examples/Checks.org) form an Org exercise. Keep them beside Motion.org. First [register files](en/report.html#org-files). Try [Org Capture](en/report.html#org-capture), [save or paste an entry](en/report.html#org-save) and compare the [local HTML](examples/Walk.html) with the [printed result](examples/Walk.pdf). These examples need no model. Install the optional Org companion for the Jupyter menus. The two Org exports show exactly what the browser produced. Keep this folder and its [provenance](en/report.html#provenance) together when sharing examples.
- [Motion.org](examples/Motion.org) illustrates an Org selection and reading notes. It is also readable as plain text.

No model, database, binary wheel, credentials or private deployment information is included. Use copies of these examples for editing. A managed agent or job service needs separate configuration. Check [where the answer cites its sources](en/report.html#evidence) before you use it.

## Rebuild the reading views

In a fresh working copy use Quarto 1.8.26 with the files in [en](en/). From that directory run `quarto render --no-execute`. The project configuration selects [report.qmd](en/report.qmd) and [slides.qmd](en/slides.qmd). Keep the [style](en/field.css), both [deck](en/deck.html) and [cover](en/title-slide.html) templates, figures and notices. This render does not execute the example notebooks.

The included print guide was printed from the continuous HTML in Chromium with A4, print backgrounds, CSS margins and a numbered footer. For a personal copy use Print to PDF. Browser editions can change line and page breaks. For editable navigation and companion downloads return to the HTML. The example note comes from Jupyter’s own Workbench export.

## Author, project and software notices

Gunwoo Park is the author and Project Director of [Agentic Workbench](https://github.com/gwpark-git/agentic-workbench-knowledge). See the [example method and production record](en/report.html#about), [software citations](en/report.html#software), [example digests](en/report.html#identities), [project license](en/LICENSE) and [third-party notices](en/THIRD_PARTY_NOTICES.md). Keep them with the guide.
