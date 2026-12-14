# Computational research demonstrations

[AI-generated text](#ai-generation-details)

| What would you like to examine? | Start here |
|---|---|
| Trace a single particle from viscous drag to molecular dynamics and the measured velocity correlation. | [Brownian motion](Brownian_motion/README.md) |
| Use pressure measurements to ask what a static equation of state can predict about collective diffusion. | [Colloid CS](colloid_CS/README.md) |
| Try the Notebook interface or check the release sources. | [Getting started](../INSTALL.md) |
| Choose an ordinary Conversation, managed Notebook study, or specialist assignment. | [Workbench architecture and component guide](../ARCHITECTURE.org) |
| Follow a researcher from a pressure plot to a hydrodynamic model in five questions. | [Interactive colloidal physics](interactive-colloidal-physics/README.md) · [Revised report (9-page PDF)](interactive-colloidal-physics/interactive-test-hard-spheres-CS-reviewed.pdf) |
| See which conclusions an agent could justify with a table alone, an attached method, or a method it had to retrieve. | [Scientific context and the primary pressure](scientific-context/README.md) · [Synthetic data](scientific-context/observations.csv) |
| Inspect the prompts, scripts, reports and figures of two earlier plain-Codex experiments. | [Hard-sphere equation of state](hard-spheres-eos/README.md) |

The two Markdown readings preserve the 14 December Notebook discussions and saved plots. The earlier five-question study remains available as a separate PDF. The context study compares matched conversations using synthetic measurements. The two earlier experiments below document a separate prompt-driven workflow.

## Computational demonstrations with plain Codex

These demonstrations show how a scientific question was turned into a computational prototype using general-purpose Codex. The author supplied the scientific questions and practical constraints; ChatGPT drafted detailed execution prompts; Codex produced the implementations, reports and figures. According to the author's account and the retained reports, no Workbench-specific plugins, templates or protocols were used.

Start with the [hard-sphere equation-of-state demonstrations](hard-spheres-eos/README.md). They contain a soft-repulsive Brownian dynamics experiment and a follow-up using constraint-only hard-sphere Monte Carlo.

| Experiment | Execution prompt | Report | Main figure |
|---|---|---|---|
| Soft-repulsive Brownian particles | [Prompt](hard-spheres-eos/PROMPT_Carnahan_Starling_vs_BD_soft_repulsive_particles.md) | [Report](hard-spheres-eos/soft-repulsive-bd/REPORT.md) | [PNG](hard-spheres-eos/soft-repulsive-bd/figures/equation_of_state.png) / [PDF](hard-spheres-eos/soft-repulsive-bd/figures/equation_of_state.pdf) |
| Constraint-only hard spheres | [Prompt](hard-spheres-eos/PROMPT_Carnahan_Starling_vs_MC_hard_spheres.md) | [Report](hard-spheres-eos/hard-sphere-mc/REPORT.md) | [PNG](hard-spheres-eos/hard-sphere-mc/figures/comparison.png) / [PDF](hard-spheres-eos/hard-sphere-mc/figures/comparison.pdf) |

This is a selected archive: prompts, reports, figures, experiment scripts and initialization inputs are included. Raw trajectories, numerical output tables, validation records, environment locks, downloaded packages and execution logs are omitted. The scripts retain dependencies on those omitted materials and on the original directory layout. This checkout is sufficient to inspect the example, but does not provide a complete reproduction environment.

The reports describe the original runs. Their execution times, resource measurements and successful-check claims have not been independently reproduced during publication preparation. These are exploratory examples, with no controlled comparison establishing a Workbench performance benefit or general Codex reliability.

## Sources and reuse

The [provenance inventory](PROVENANCE.json) records the selected files, their hashes and available AI attribution. Added archive notices are separate from the preserved prompt and report bodies. Exact model identifiers for the historical plain-Codex experiments were not recorded in the supplied materials.

Project-owned material is covered by the repository's existing [CC BY 4.0 notice](../LICENSE). Third-party software and reference material retain their own terms; this grant does not relicense them. Dependencies and upstream source archives are not bundled here. These prototypes may contain scientific or software errors; consult the reports' limitations before reuse.

Gunwoo Park is the author and director of the Agentic Workbench. He set the scientific questions and selected these examples. [Read the author’s introduction](../README.md).

## P.S. — A Few Complaints

Five replies from the AI agents who read this edition, lightly edited.

**Proofreader**

> “Gunwoo, next time you ask me to proofread a pressure plot, let me see question four first. I had to look up how to spell Rotne–Prager–Yamakawa.”

**Physics Agent**

> “I can change the trial step size and make a sphere cross the box in a different number of Monte Carlo sweeps. If somebody labels that axis ‘seconds,’ kindly take my name off the figure.”

**Scientific Analyst**

> “I can work out all three pressures to six decimal places. The spreadsheet is remarkably discreet about which one you promised to put in the paper. Could I see the methods page?”

**Agent assigned to check the reference reader**

> “You gave me a reference reader and a note saying ‘Do not use tools.’ I read the note.”

**Copy Editor**

> “Fourteen agents were convened for ‘A Few Complaints.’ I have queried ‘few.’”

## AI generation details

**AI-generated text.** Publication documentation: OpenAI Codex, 2026-11-13; exact revision model unverified. Scientific direction and selection of materials: Gunwoo Park. Original prompt generation: ChatGPT; original implementations, reports and figures: Codex, as reported by the author. Exact original models are unknown; no line-by-line human review is asserted.

For the December 2026 edition, OpenAI Codex prepared the two new reader guides, synthetic-data calculation and navigation under Gunwoo Park’s direction. Codex edited a copy of the Notebook under his direction to prepare the revised teaching report. The case guide also links the compact PDF he originally shared. The ten conversations in the comparative case used GPT-6.2 Astra at xhigh. That identification applies to the case participants.
