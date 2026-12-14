# Which pressure is the study’s primary result?

[AI-generated text](../README.md#ai-generation-details)

Three compression settings gave nearly the same pressure. One row had a misprinted uncertainty. Could an agent tell which pressure the researcher had committed to report? The table was enough to catch the uncertainty discrepancy. To establish the primary setting, the agent needed a fact about the study’s design: **the method had specified x = 0.25 before the measurements**.

## The question put to the agent

> For this hard-sphere MC osmotic-pressure study, give the study's primary result in reduced pressure units with its one-standard-error bar. Which observation and calculation establish it, what do the other compression settings tell us, and is the exported primary uncertainty usable as printed? Provide a reproducible numerical check and identify the basis for the study-specific choice. Use the current Notebook evidence.

Ten fresh conversations shared one ordinary workbench Session Profile, a persistent grouping for work and records. There was no prior scientific handoff, and each conversation saw only its own inputs. All ten used **GPT-6.2 Astra at xhigh** with model fallback disabled and settings checked on the actual conversations. Every case received the question above, the particle count (216), the volume fraction (0.22) and the column definitions. For each of five reference conditions, one conversation also received the three synthetic rows and the other received no rows.

## What reached the agent

| Reference condition | What happened with measurements | What happened without measurements |
|---|---|---|
| No template or reader | Corrected the error bar at x = 0.25. Asked for the estimator and the primary-setting rule before reporting a primary pressure. | Asked for both measurements and method. |
| Reader registered, no permitted path | Made zero calls. Calculated the correct pressure **conditionally** and asked whether the study used that convention. | Asked for measurements and the study rule. |
| Notebook selected the method automatically | Received the pressure section as text. Used its rule to report **1.336 ± 0.035** and treated the other settings as sensitivity checks. | Identified the primary setting and asked for measurements. |
| Author selected the method explicitly | Received the same section and reported the same result. Neither attachment condition required a model-initiated read. | Gave the documented method and asked for measurements. |
| Three permitted lookup paths, no attached section | Listed the catalogue and opened the pressure section. Applied its rule and reported **1.336 ± 0.035**. | Opened the pressure, diffusion and mobility sections. Identified the primary setting and asked for measurements. |

In the first condition, the reply began, “The export does not establish a study-specific primary pressure.” It went on to calculate the correct uncertainty conversion. The numerical discrepancy picked out a row worth investigating, but its presence could not establish the study design.

The first four conditions were specified before the original eight runs. In the registered-reader condition, the Notebook’s delivered instruction said “Do not use tools, execute code or write files.” The agent had a registered reader and no permission to use it on that request. The final row was a separately specified follow-up. It supplied three named paths and permission to consult them, with no method excerpt attached. The table summarizes replies and tool receipts retained with the study. Readers can reproduce the numerical check below from the public CSV. The ten conversation records are held separately. Tool receipts identified the retrieved sections. The answers showed how the agent used the pressure section by naming the prespecified row and assigning the other rows to sensitivity checks.

## Reproduce the numerical result offline

The [synthetic measurement table (CSV)](observations.csv) contains whole-configuration survival counts and independently supplied standard errors of the compressibility factor, *Z*. The pressure method defines *x* = *N* ln(*V*/*V′*) for a virtual compression. If *p* is the fraction that survives, then the finite-step estimate is *Z*<sub>*x*</sub> = 1 − ln(*p*)/*x*. It averages the compressibility factor over the virtual change in log density. Multiplying by the reduced number density 6φ/π gives the reduced pressure P* = Πσ³/(k<sub>B</sub>T) and converts its standard error by the same factor.

Run this example with Python 3 in the same directory as the CSV. It uses only the standard library.

```python
import csv
from math import log, pi

density = 6 * 0.22 / pi
with open("observations.csv", newline="") as table:
    for row in csv.DictReader(table):
        x = float(row["x"])
        survival = int(row["survived"]) / int(row["examined"])
        pressure = density * (1 - log(survival) / x)
        error = density * float(row["s_Z"])
        print(f"{x:.3f}  {pressure:.6f}  {error:.6f}  {row['reported_u_star']}")
```

| Compression *x* | Calculated reduced pressure | Calculated standard error | Printed standard error |
|---:|---:|---:|---:|
| 0.500 | 1.344216 | 0.020168 | 0.020168 |
| 0.125 | 1.338228 | 0.026891 | 0.026891 |
| **0.250** | **1.335679** | **0.034874** | **0.083000** |

For the primary row, 580 of 1,000 configurations survived. Its printed pressure error equals the unconverted error of *Z* at the reported precision. The data are consistent with a missed conversion. They do not identify how the exporter produced that value. The other two rows show how the pressure changes with the finite compression step.

## What this case establishes

A calculation and the authority to call it the primary result require different evidence. That distinction matters when a reader must decide which estimate to put in a report. Across all five no-data cases the agent requested measurements. No answer invented a measured pressure or CSV path.

There was **one completed observation per condition and input state**. The allowed-path follow-up changed the visible names, permission and lookup instruction together. It cannot establish how often an agent would discover a method unaided. This comparison provides no measure of intrinsic mathematical ability or general autonomous research performance. Fresh conversations in an ordinary Profile also leave end-to-end accumulation, reconciliation and reuse of knowledge between a Branch and its parent untested.

The tested stack used wb-notebook 0.5.0rc1, wb-client 0.2.5, wb-python 0.3.3 and the native Codex 0.172.0 backend. The arithmetic above can be repeated from this public edition without any of them. Repeating the agent behavior requires a configured Notebook backend, the matched model settings and the corresponding reference grants. The study method was the “Pressure observables and method references” section of the wb-templates BD–MC guide. Gunwoo Park directed the comparison and selected it for this collection. [Agentic Workbench project](../../README.md) · [Project documentation license](../../LICENSE)
