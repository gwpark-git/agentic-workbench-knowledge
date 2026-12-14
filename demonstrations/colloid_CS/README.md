# Colloid CS · From osmotic pressure to collective diffusion

[AI-generated text](#ai-generation-details) · **Gunwoo Park** · 14 December 2026 · [All demonstrations](../README.md)

How much of collective diffusion follows from an equilibrium pressure curve? Compare soft and hard spheres, derive the thermodynamic factor and see where a hydrodynamic model enters. This four-question Notebook follows a new discussion of the [earlier study](../interactive-colloidal-physics/README.md). The first plot reuses [measured pressures](https://github.com/gwpark-git/wb-templates/blob/1c4fb2a42372d628a60795642d3874c73a6debaa/examples/bdmc-eos/README.md). The second illustrates a model calculation. The first code example now looks for the [same CSV](https://github.com/gwpark-git/wb-templates/blob/1c4fb2a42372d628a60795642d3874c73a6debaa/examples/bdmc-eos/equation_of_state.csv) from the distribution root and retains the original numerical fallback. Keep the [source notices](https://github.com/gwpark-git/wb-templates/blob/1c4fb2a42372d628a60795642d3874c73a6debaa/LICENSE_SCOPE.md) with the benchmark.

[Osmotic pressure](#osmotic-pressure) · [Carnahan and Starling](#carnahan-and-starling) · [Collective diffusion](#collective-diffusion) · [Hydrodynamic function](#hydrodynamic-function)

> GWP marks the researcher’s questions. Their placement follows the saved cells. The code is shown for inspection. This export ran no cells. Particle count and periodic box size limit the simulation results to the systems studied. Extrapolation to bulk behavior requires convergence checks for each observable.

## Osmotic pressure

Cell 4 / Code

**Question from the saved cell**

```text
# GWP: 
# Q1. Provide me with an osmotic pressure curve with respect to the volume fraction of particles. Use BD and MC simulation results with soft and hard spheres. Convert the plot to a more wb-plot-style
```

Cell 5 / Markdown

### Q1. Osmotic pressure of soft and hard spheres

We compare three sets of equilibrium simulation measurements from the **25 November 2026 EOS benchmark**.

Table 1 · Q1. Osmotic pressure of soft and hard spheres

| Interaction | Simulation method | Pressure estimator |
|----|----|----|
| Soft spheres, $`A/k_BT=10`$ | Brownian dynamics (BD) | Ideal contribution and pair virial |
| Soft spheres, $`A/k_BT=100`$ | Brownian dynamics (BD) | Ideal contribution and pair virial |
| Hard spheres | Monte Carlo (MC) | Virtual volume compression |

The nominal particle volume fraction and reduced osmotic pressure are

```math

\phi=\frac{\pi}{6}\rho\sigma^3,\qquad
\Pi^*=\frac{\Pi\sigma^3}{k_BT}=\frac{6\phi}{\pi}Z,
\qquad Z=\frac{\Pi}{\rho k_BT}.
```

Here $`\rho=N/V`$ is the particle number density. The diameter $`\sigma`$ denotes the interaction cutoff for soft spheres and the exclusion diameter for hard spheres.

The continuous reference curve is the Carnahan–Starling (CS) hard-sphere equation of state,

```math

\boxed{\Pi^*_{\mathrm{CS}}(\phi)=\frac{6\phi}{\pi}\frac{1+\phi+\phi^2-\phi^3}{(1-\phi)^3}}.
```

The open symbols represent simulation measurements. The lower panel resolves their deviations from the hard-sphere reference, particularly where the pressure curves nearly coincide.

Cell 6 / Code / Saved execution 1

<details>
<summary>Show Python source</summary>

```python
# Q1 | Equilibrium osmotic pressure — retained simulation measurements
# Edit the appearance settings below to customize the figure.

from pathlib import Path
import csv
import hashlib
import io
import numpy as np
import matplotlib.pyplot as plt

# ── Figure settings ────────────────────────────────────────────
FIGSIZE = (7.2, 6.4)
MARKER_SIZE = 8.0
MARKER_EDGE = 1.7
CURVE_WIDTH = 2.6
BATLOW_POSITIONS = [0.15, 0.48, 0.76]
SHOW_DEVIATION = True

# ── Verified 25 November EOS table ────────────────────────────
EOS_FILE = Path('wb-templates/examples/bdmc-eos/equation_of_state.csv')
EOS_SHA256 = '1b8f14c5a6b1ae3fa2f2492b6f870db1576e57e2ac96240215b6464cdd82f721'

# Portable copy of the nine inspected 'new' rows.
# Columns: phi, Z, Z_SE. These are measurements, not fitted values.
retained_eos = {
    'Soft BD A=10': np.array([
        [0.05, 1.1432731690123041, 0.002576169629523651],
        [0.15, 1.5182961159146740, 0.0057594071296128225],
        [0.30, 2.3818621647080036, 0.0038622268022108952],
    ]),
    'Soft BD A=100': np.array([
        [0.05, 1.1968911451436262, 0.0030462732497379837],
        [0.15, 1.7561479763880146, 0.003915978969910714],
        [0.30, 3.3142924009930270, 0.006381890899147133],
    ]),
    'Hard-sphere MC': np.array([
        [0.05, 1.2255999357363545, 0.004098897288704054],
        [0.15, 1.9016790681996083, 0.009249405277869561],
        [0.30, 4.0210221877453340, 0.016423318174749808],
    ]),
}

# Prefer the registered table when it is available in this kernel.
# Never silently combine the new and archived editions.
if EOS_FILE.is_file():
    raw_eos = EOS_FILE.read_bytes()
    if hashlib.sha256(raw_eos).hexdigest() != EOS_SHA256:
        raise ValueError('EOS table revision changed. Verify the measurement edition before plotting.')
    rows = [r for r in csv.DictReader(io.StringIO(raw_eos.decode('utf-8-sig')))
            if r['edition'] == 'new']
    if len(rows) != 9:
        raise ValueError('Expected nine benchmark measurements.')
    eos = {}
    for model, original in retained_eos.items():
        points = sorted((r for r in rows if r['model'] == model),
                        key=lambda r: float(r['phi']))
        values = np.array([[float(r[k]) for k in ('phi', 'Z', 'Z_SE')]
                           for r in points])
        np.testing.assert_allclose(values, original, rtol=1e-13, atol=1e-15)
        eos[model] = values
else:
    eos = retained_eos

# ── Thermodynamic relations ───────────────────────────────────
def Z_CS(phi):
    phi = np.asarray(phi, dtype=float)
    if np.any(~np.isfinite(phi)) or np.any((phi < 0) | (phi >= 1)):
        raise ValueError('Require finite 0 <= phi < 1.')
    return (1 + phi + phi**2 - phi**3) / (1 - phi)**3


def reduced_pressure(phi, Z):
    return (6.0 / np.pi) * phi * Z


# ── wb personal plotting style ────────────────────────────────
try:
    from wb_plot_styles.notebook import notebook_style
    from wb_plot_styles import batlow_colors
    colors = batlow_colors(BATLOW_POSITIONS)
    appearance = notebook_style(overrides={'figsize': list(FIGSIZE)})
except (ImportError, FileNotFoundError):
    # Portable fallback when the wb style or its palette is unavailable.
    print('Using Matplotlib fallback styling. The wb Batlow preset is unavailable.')
    colors = ['#22577A', '#16816F', '#C25B35']
    appearance = plt.rc_context({
        'figure.figsize': FIGSIZE, 'figure.dpi': 100, 'savefig.dpi': 300,
        'font.size': 12, 'axes.labelsize': 15, 'axes.linewidth': 1.2,
        'xtick.direction': 'in', 'ytick.direction': 'in',
        'xtick.top': True, 'ytick.right': True, 'legend.frameon': False,
    })

series = [
    ('Soft BD A=10',  r'Soft BD, $A/k_BT=10$',  'o'),
    ('Soft BD A=100', r'Soft BD, $A/k_BT=100$', 's'),
    ('Hard-sphere MC', 'Hard-sphere MC', '^'),
]

with appearance:
    if SHOW_DEVIATION:
        fig, (ax, residual) = plt.subplots(
            2, 1, sharex=True, figsize=FIGSIZE, constrained_layout=True,
            gridspec_kw={'height_ratios': [2.4, 1], 'hspace': 0.035},
        )
        axes = [ax, residual]
    else:
        fig, ax = plt.subplots(figsize=(FIGSIZE[0], 4.7), constrained_layout=True)
        axes = [ax]

    phi_curve = np.linspace(0, 0.32, 500)
    ax.plot(phi_curve, reduced_pressure(phi_curve, Z_CS(phi_curve)),
            color='0.15', lw=CURVE_WIDTH, label='Carnahan–Starling', zorder=1)

    if SHOW_DEVIATION:
        residual.axhline(0, color='0.35', lw=1.2, ls='--', zorder=1)

    for (model, label, marker), color in zip(series, colors):
        phi, Z, Z_SE = eos[model].T
        pressure = reduced_pressure(phi, Z)
        pressure_SE = reduced_pressure(phi, Z_SE)
        Z_ref = Z_CS(phi)

        symbol = dict(
            marker=marker, linestyle='none', color=color,
            markerfacecolor='white', markeredgecolor=color,
            markeredgewidth=MARKER_EDGE, markersize=MARKER_SIZE,
            ecolor=color, elinewidth=1.2, capsize=3.0,
            capthick=1.1, barsabove=True, zorder=3,
        )
        ax.errorbar(phi, pressure, yerr=pressure_SE, label=label, **symbol)

        if SHOW_DEVIATION:
            residual.errorbar(phi, 100 * (Z / Z_ref - 1),
                              yerr=100 * Z_SE / Z_ref, **symbol)

    ax.set_ylabel(r'Osmotic pressure, $\Pi\sigma^3/k_BT$')
    ax.set_xlim(0, 0.325)
    ax.set_ylim(0, 2.8)
    ax.set_yticks(np.arange(0, 2.6, 0.5))
    ax.legend(loc='upper left', frameon=False, fontsize=11,
              handlelength=2.4, labelspacing=0.55, borderaxespad=0.7)

    if SHOW_DEVIATION:
        residual.set_ylabel('Deviation\nfrom CS (%)', fontsize=13)
        residual.set_ylim(-45, 6)
        residual.set_yticks([-40, -30, -20, -10, 0])

    axes[-1].set_xlabel(r'Nominal particle volume fraction, $\phi$')
    axes[-1].set_xticks(np.arange(0, 0.301, 0.05))
    for axis in axes:
        axis.minorticks_on()
        axis.tick_params(which='both', direction='in', top=True, right=True)
        axis.tick_params(which='major', length=6, width=1.1)
        axis.tick_params(which='minor', length=3, width=0.9)

    plt.show()
```

</details>

**Saved output 1**

![Osmotic pressure of soft and hard spheres and deviations from the Carnahan–Starling prediction.](assets/figure-01.png)

*Figure 1. Osmotic pressure of soft and hard spheres and deviations from the Carnahan–Starling prediction.*


Cell 7 / Markdown

#### What does the pressure comparison tell us?

At $`\phi=0.30`$, the measured reduced pressures are

Table 2 · What does the pressure comparison tell us?

| Model                   | $`\Pi\sigma^3/k_BT`$ | Deviation from CS |
|-------------------------|---------------------:|------------------:|
| Soft BD, $`A/k_BT=10`$  |  $`1.3647\pm0.0022`$ |      $`-40.06\%`$ |
| Soft BD, $`A/k_BT=100`$ |  $`1.8989\pm0.0037`$ |      $`-16.60\%`$ |
| Hard-sphere MC          |  $`2.3039\pm0.0094`$ |       $`+1.19\%`$ |

The soft-sphere interaction is

```math

U(r)=\begin{cases}
A[1+\cos(\pi r/\sigma)],&r<\sigma,\\
0,&r\geq\sigma.
\end{cases}
```

At finite $`A/k_BT`$, particles can penetrate the nominal exclusion region. Increasing the repulsion suppresses penetration and raises the osmotic pressure toward the hard-sphere reference at the sampled concentrations. The difference becomes more pronounced as concentration increases.

**The distinction between interaction models matters here.** BD and MC can both sample equilibrium properties. This comparison changes the interaction potential as well as the sampling method, so the pressure difference cannot be attributed to the choice of BD versus MC alone.

#### Measurement and uncertainty

All nine points use $`N=216`$ particles in periodic cubic cells. The corresponding cell sides are given by $`L/\sigma=(\pi N/6\phi)^{1/3}`$. Independent variation of $`N`$ and the associated box length at fixed $`\phi`$ would be required to establish finite-size convergence of the pressure.

- **BD.** Three replicas per condition. The pressure contains the ideal term and the configurational virial, $`\Pi=\rho k_BT+\langle\sum_{i<j}\mathbf r_{ij}\cdot\mathbf F_{ij}\rangle/(3V)`$. The reported descriptive SE is the largest of the replica-mean SE and the pooled block-mean SEs at block durations $`0.5`$, $`1`$ and $`2`$ in units of $`\sigma^2/D_0`$.
- **MC.** Four replicas per condition. The virtual-compression estimator is $`Z_x=1-\ln(p)/x`$, with $`x=N\ln(V/V')=0.25`$ and $`p`$ the probability that a configuration remains overlap-free under compression. The reported SE is the largest of the replica-estimate SE and the survival-probability block SEs divided by $`x\bar p`$, using blocks of 500, 1000 and 2000 sweeps.
- **Error bars.** One descriptive SE, with each underlying sample SE computed as $`s/\sqrt{n}`$. At fixed $`\phi`$, $`\mathrm{SE}(\Pi^*)=(6\phi/\pi)\mathrm{SE}(Z)`$. The lower panel shows $`100(Z/Z_{\mathrm{CS}}-1)`$ and its propagated SE. Some bars are smaller than the symbols. These uncertainties exclude systematic effects from finite size, BD time discretization and finite virtual compression.

#### Sources and reproducibility

Carnahan, N. F. and Starling, K. E. (1969), *Equation of State for Nonattracting Rigid Spheres*, Journal of Chemical Physics **51**, 635–636, [DOI 10.1063/1.1672048](https://doi.org/10.1063/1.1672048). The equation and bibliographic locator were checked through the retained EOS documentation and implementation. The original paper was not independently inspected here.

Table 3 · Sources and reproducibility

| Material | Citation or notice to retain |
|----|----|
| Simulation measurements | Gunwoo Park's 25 November 2026 EOS benchmark, `wb-templates/examples/bdmc-eos/equation_of_state.csv`, inspected `new` edition, rows 2–10. SHA-256 begins `1b8f14c5a6b1ae3f`. The archived edition is excluded. Dataset redistribution terms were not verified. |
| Models and estimators | Inspected `bd-mc/docs/EQUILIBRIUM_EOS.org` and `wb-bd-mc/examples/compare_equilibrium_eos.py`, particularly lines 75–114. LAMMPS 22 Jul 2025 Update 4 supplied the soft BD measurements. The native C11 hard-sphere MC sampler uses PCG32 under Apache-2.0. No simulation was rerun for this figure. |
| Plotting style | Gunwoo Park's `wb-plot-styles` 0.2.1 source API, MIT. The proposed cell uses `notebook_style()` and open measurement symbols. Retain the package copyright and permission notice when redistributing its code. |
| Colour palette | F. Crameri (2023), *Scientific colour maps*, v8.0, [DOI 10.5281/zenodo.8035877](https://doi.org/10.5281/zenodo.8035877), Batlow via Callum Rollo's `cmcrameri`. The inspected style references identify v1.10 and its MIT notices. |
| Figure execution | NumPy and Matplotlib are proposed runtime dependencies, under their respective BSD-3-Clause and Matplotlib licenses. Installed kernel versions and rendering have not been independently checked. The cell includes a Matplotlib fallback and the nine verified measurements for portability. |

## Carnahan and Starling

Cell 8 / Code

**Question from the saved cell**

```text
# GWP. Q2. Provide me with text regarding the Carnahan-Starling equation. This aims to compare with MC and BD simulations. It would also be helpful to know what x means in the MC simulation.
```

Cell 9 / Markdown

### Q2. The Carnahan–Starling equation of state and its comparison with simulations

#### 1. From ideal osmotic pressure to excluded-volume interactions

Consider a homogeneous equilibrium suspension of $`N`$ monodisperse spherical particles of diameter $`\sigma`$ in a volume $`V`$ at temperature $`T`$. The particle number density and volume fraction are defined as

```math

\rho=\frac{N}{V},\qquad
\phi=\frac{\pi}{6}\rho\sigma^3.
```

In the dilute limit, where interactions between particles become negligible, the osmotic pressure obeys the van 't Hoff equation,

```math

\Pi=\rho k_BT.
```

As the concentration increases, each particle restricts the configurational space available to the other particles. Even when the particles have no attractive interactions, this excluded-volume effect increases the osmotic pressure.

It is convenient to introduce the dimensionless **compressibility factor**

```math

Z(\phi)=\frac{\Pi}{\rho k_BT},
```

which measures the osmotic pressure relative to its ideal value at the same number density.

For hard spheres, the pair interaction potential is

```math

U_{\mathrm{HS}}(r)=
\begin{cases}
\infty,&r<\sigma,\\
0,&r\geq\sigma.
\end{cases}
```

Every physically accessible configuration has the same potential energy. Nevertheless, the number of accessible configurations depends strongly on the particle concentration. Consequently, the excess osmotic pressure of hard spheres has an **entropic origin**.

#### 2. The Carnahan–Starling equation

The equation of state can be expressed through a virial expansion,

```math

Z(\phi)=1+4\phi+10\phi^2+18.3648\ldots\,\phi^3+\cdots.
```

The successive terms describe increasingly complex contributions from the simultaneous exclusion constraints among particles.

Carnahan and Starling (1969) proposed an accurate analytic approximation to the equilibrium equation of state of a three-dimensional hard-sphere fluid,

```math

\boxed{
Z_{\mathrm{CS}}(\phi)=
\frac{1+\phi+\phi^2-\phi^3}{(1-\phi)^3}
}.
```

Expanding this expression gives

```math

Z_{\mathrm{CS}}(\phi)
=1+4\phi+10\phi^2+18\phi^3+28\phi^4+\cdots.
```

The first two nonideal coefficients agree exactly with the hard-sphere virial expansion. The higher-order coefficients are approximations that collectively provide an accurate representation of the fluid equation of state.

The corresponding reduced osmotic pressure, as plotted in Q1, is

```math

\boxed{
\Pi^*_{\mathrm{CS}}(\phi)
\equiv\frac{\Pi_{\mathrm{CS}}\sigma^3}{k_BT}
=\frac{6\phi}{\pi}
\frac{1+\phi+\phi^2-\phi^3}{(1-\phi)^3}
}.
```

A useful microscopic interpretation follows from the hard-sphere virial equation,

```math

Z=1+4\phi\,g(\sigma^+),
```

where $`g(\sigma^+)`$ is the radial distribution function immediately outside particle contact. The Carnahan–Starling equation therefore implies the approximate contact value

```math

g_{\mathrm{CS}}(\sigma^+)=
\frac{1-\phi/2}{(1-\phi)^3}.
```

This relationship connects a macroscopic thermodynamic quantity, the osmotic pressure, to the microscopic arrangement of neighboring particles.

#### 3. How is osmotic pressure measured in Brownian dynamics?

The soft-sphere BD simulations in Q1 employ a finite repulsive cosine potential,

```math

U(r)=
\begin{cases}
A\left[1+\cos\left(\dfrac{\pi r}{\sigma}\right)\right],&r<\sigma,\\
0,&r\geq\sigma.
\end{cases}
```

The resulting radial force is finite and can be evaluated directly at each sampled configuration. The equilibrium osmotic pressure follows from the mechanical virial expression,

```math

\boxed{
\Pi=\rho k_BT+
\frac{1}{3V}
\left\langle
\sum_{i<j}\mathbf r_{ij}\cdot\mathbf F_{ij}
\right\rangle
}.
```

The first term represents the ideal Brownian contribution. The second term accounts for the interparticle forces, with each unordered pair counted once.

For the two soft-sphere simulations, $`A/k_BT=10`$ and $`100`$. Because the repulsion is finite, particle centers can approach one another more closely than the nominal diameter $`\sigma`$. Increasing $`A/k_BT`$ suppresses this penetration, bringing the equilibrium behavior closer to that of hard spheres.

The nominal volume fraction remains fixed by the same $`\sigma`$ in both simulations. An effective hard-sphere diameter would require a separately defined mapping.

#### 4. How is osmotic pressure measured in hard-sphere Monte Carlo?

For hard spheres, the discontinuous interaction potential prevents an ordinary evaluation of the pair force at each sampled configuration. We can instead exploit the thermodynamic definition of pressure,

```math

\Pi=k_BT\left(\frac{\partial\ln Q}{\partial V}\right)_{N,T},
```

where $`Q(N,V,T)`$ is the configurational integral.

The MC simulation used in Q1 estimates this derivative through a **virtual volume compression**.

Suppose that an equilibrium configuration has been generated in a cubic periodic box of volume $`V=L^3`$. We introduce a slightly smaller test volume $`V'=L'^3<V`$ and scale all particle coordinates affinely,

```math

\mathbf r_i'=\left(\frac{V'}{V}\right)^{1/3}\mathbf r_i.
```

The particle diameters remain unchanged. After this virtual compression, one of two outcomes occurs.

- **Survival.** All particle pairs remain nonoverlapping.
- **Failure.** At least one particle pair overlaps.

Let $`p`$ denote the probability that the *entire configuration* survives the compression.

The ratio of configurational integrals can then be written exactly as

```math

\frac{Q(N,V',T)}{Q(N,V,T)}
=\underbrace{\left(\frac{V'}{V}\right)^N}_{\text{coordinate transformation}}
\underbrace{p}_{\text{survival probability}}.
```

The first factor accounts for the reduction of the integration volume in the $`3N`$-dimensional configurational space. The second accounts for the additional loss of configurations caused by hard-sphere exclusion.

#### 5. What does $`x`$ mean in the MC simulation?

The dimensionless compression parameter used in the benchmark is defined by

```math

\boxed{x=N\ln\left(\frac{V}{V'}\right)}.
```

Equivalently,

```math

\frac{V'}{V}=e^{-x/N},\qquad
\frac{L'}{L}=e^{-x/(3N)}.
```

For a sufficiently small compression,

```math

x\simeq N\frac{V-V'}{V}.
```

Thus, $`x`$ measures the magnitude of the virtual compression multiplied by the number of particles.

Taking the logarithm of the configurational-integral ratio gives

```math

\ln\frac{Q(V')}{Q(V)}=-x+\ln p.
```

Since

```math

Z=\frac{1}{N}\frac{\partial\ln Q}{\partial\ln V},
```

the finite logarithmic difference yields

```math

\boxed{
Z_x=-\frac{1}{x}\ln\frac{Q(V')}{Q(V)}
=1-\frac{\ln p}{x}
}.
```

This expression has a particularly simple physical interpretation.

- The term $`1`$ is the ideal osmotic contribution.
- The term $`-\ln p/x`$ is the excess contribution associated with excluded volume.

For an ideal gas, every virtual compression survives, giving $`p=1`$ and $`Z_x=1`$. For hard spheres, the survival probability decreases as crowding increases, producing a larger osmotic pressure.

**Example from the benchmark settings.** With $`N=216`$ and $`x=0.25`$,

```math

\frac{V'}{V}=e^{-0.25/216}\simeq0.998843,
\qquad
\frac{L'}{L}\simeq0.999614.
```

The test reduces the volume by approximately $`0.116\%`$ and the box length by only $`0.0386\%`$.

For illustration, at $`\phi=0.15`$, the Carnahan–Starling equation predicts $`Z_{\mathrm{CS}}\simeq1.9037`$. Using the small-compression approximation gives

```math

p\simeq\exp[-x(Z_{\mathrm{CS}}-1)]\simeq0.798.
```

Consequently, a very small change in box dimensions can cause approximately one fifth of the configurations to develop an overlap. This is a theoretical illustration of the estimator, independent of the measured MC survival probability.

##### Why include $`N`$ in the definition of $`x`$?

The probability of finding at least one overlapping pair after compression depends on the number of particles. At a fixed fractional volume reduction, increasing $`N`$ generally makes survival increasingly unlikely.

For small compressions,

```math

p\simeq\exp\left[-N(Z-1)\frac{V-V'}{V}\right].
```

Holding $`x`$ fixed therefore provides a useful way to maintain a comparable survival probability when changing system size at the same thermodynamic state.

##### How should $`x`$ be selected?

The finite-compression estimator satisfies

```math

Z_x(\phi)=\frac{1}{u}\int_0^u Z(\phi e^s)\,ds,
\qquad u=\frac{x}{N},
```

so that $`Z_x\rightarrow Z(\phi)`$ as $`u\rightarrow0^+`$. A finite compression averages the equation of state over a small density interval.

Table 4 · How should x be selected?

| Compression | Consequence |
|----|----|
| Very small $`x`$ | Almost every configuration survives. Rare overlap events limit statistical precision. |
| Intermediate $`x`$ | Both surviving and failing configurations can be sampled with useful precision. |
| Large $`x`$ | Survival becomes rare and finite-compression bias increases. Zero observed survival prevents a finite pressure estimate. |

The retained study selected $`x=0.25`$ as its primary estimator and examined additional compression magnitudes to assess sensitivity.

Importantly, the virtual compression is only a measurement operation. The equilibrium MC chain continues to sample the original volume $`V`$.

Table 5 · How should x be selected?

| Parameter | Physical or numerical meaning |
|----|----|
| $`\phi`$ | Nominal particle volume fraction of the sampled system |
| $`d`$ | Maximum displacement component proposed during an MC trial |
| $`x`$ | Dimensionless virtual compression used to estimate pressure |
| $`p`$ | Probability that the entire configuration survives the compression |
| MC sweep | $`N`$ displacement trials on the sampling clock, without an assigned physical Brownian time |

#### 6. Interpreting the comparison between CS, MC and BD

The three approaches address the same equilibrium observable through different routes.

Table 6 · 6. Interpreting the comparison between CS, MC and BD

| Approach | Interaction model | Origin of the pressure |
|----|----|----|
| Carnahan–Starling | Hard spheres | Approximate analytical equation of state |
| Equilibrium MC | Hard spheres | Loss of accessible configurational space under virtual compression |
| Overdamped BD | Finite soft repulsion | Ideal contribution and ensemble-averaged pair virial |

The hard-sphere MC results should approach the hard-sphere equation of state subject to statistical uncertainty, finite-size effects, finite-compression bias and the intrinsic approximation of CS. The soft-sphere BD results can exhibit systematically lower pressures at the same nominal volume fraction because of particle penetration.

**The central distinction is between the equilibrium interaction model and the algorithm used to sample it.** If BD and MC sample the same equilibrium distribution under the same interaction potential, their equilibrium pressure estimates should agree within their respective numerical and statistical uncertainties. Their dynamical interpretations can remain entirely different.

The benchmark uses a single particle count of $`N=216`$. Establishing bulk convergence requires repeating the pressure comparison at increasing $`N`$ and correspondingly increasing periodic box length $`L`$ at fixed $`\phi`$, together with independent sampling and sensitivity checks for the BD timestep and MC compression parameter.

#### References and provenance

1.  N. F. Carnahan and K. E. Starling (1969), *Equation of State for Nonattracting Rigid Spheres*, Journal of Chemical Physics **51**, 635–636. [DOI 10.1063/1.1672048](https://doi.org/10.1063/1.1672048). Original CS equation of state. The equation and bibliographic locator are supported by the retained project documentation. The original paper was not independently inspected here.
2.  M. P. Allen and D. J. Tildesley (2017), *Computer Simulation of Liquids*, 2nd edition, Oxford University Press. [Companion hard-sphere NVT MC example](https://github.com/Allen-Tildesley/examples/blob/master/python_examples/mc_nvt_hs.py). The project documentation identifies its small-compression overlap-count method as a methodological precedent. The survival-probability estimator derived above uses the entire configuration.

Table 7 · References and provenance

| Material | Citation or notice to retain |
|----|----|
| Equilibrium simulation methodology | Gunwoo Park's 25 November 2026 EOS investigation. `wb-templates/bd-mc/docs/EQUILIBRIUM_EOS.org`, especially the sections on Brownian time and virtual compression. The derivation above develops the recorded estimator. |
| BD and MC implementations | LAMMPS soft-potential BD and the standalone native C11 hard-sphere MC sampler. The retained documentation identifies LAMMPS 22 Jul 2025 Update 4 and PCG32 under Apache-2.0. No software or simulation data are redistributed in this explanation. |
| Numerical illustration | Calculated from the stated compression definition and CS equation. No new simulation or independent measurement is claimed. |

## Collective diffusion

Cell 11 / Code

**Question from the saved cell**

```text
# GWP: 
# Q3. Then, can you convert the CS and integral theory into the collective diffusion coefficient?
```

Cell 12 / Markdown

### Q3. From the equation of state and integral equation theory to collective diffusion

The osmotic pressure obtained in Q1 and Q2 provides a direct connection between equilibrium thermodynamics and collective particle diffusion.

The central idea is that a spatial variation in particle concentration produces an osmotic pressure gradient. This gradient drives particle transport toward a more uniform concentration distribution.

Two physical contributions determine the resulting collective diffusion coefficient:

1.  **Thermodynamic contribution.** How strongly does the suspension respond to a local variation in concentration?
2.  **Hydrodynamic contribution.** How easily can the particles move collectively in response to the resulting driving force?

The Carnahan–Starling (CS) equation and equilibrium integral equation theories provide the first contribution. To obtain a diffusion coefficient, we must additionally specify the particle mobility.

#### 1. Osmotic pressure gradient as a driving force

Consider a suspension with a weakly nonuniform particle number density $`\rho(\mathbf r,t)`$ at constant temperature. We assume local thermodynamic equilibrium and a stationary solvent reference frame.

Let $`\mu`$ denote the particle chemical potential. The osmotic Gibbs–Duhem relation at fixed temperature and solvent chemical potential is

```math

d\Pi=\rho\,d\mu.
```

Consequently,

```math

\nabla\Pi=\rho\nabla\mu.
```

The thermodynamic driving force per particle is therefore

```math

\mathbf F_{\mathrm{th}}=-\nabla\mu
=-\frac{1}{\rho}\nabla\Pi.
```

Let $`\mathcal M_c(\phi)`$ denote the collective mobility appropriate to the transport regime under consideration. Its units are $`\mathrm{m\,N^{-1}\,s^{-1}}`$. The mean particle velocity relative to the reference frame is

```math

\mathbf v=\mathcal M_c\mathbf F_{\mathrm{th}}.
```

The corresponding particle number flux becomes

```math

\begin{aligned}
\mathbf J
&=\rho\mathbf v\\
&=-\mathcal M_c\nabla\Pi\\
&=-\mathcal M_c
\left(\frac{\partial\Pi}{\partial\rho}\right)_T
\nabla\rho.
\end{aligned}
```

Comparing this expression with Fick's first law,

```math

\mathbf J=-D_c(\phi)\nabla\rho,
```

we obtain

```math

\boxed{
D_c(\phi)=\mathcal M_c(\phi)
\left(\frac{\partial\Pi}{\partial\rho}\right)_T
}.
```

This relationship separates the contribution of the equilibrium equation of state from that of the collective mobility.

#### 2. The thermodynamic factor

For an isolated spherical particle of radius $`a=\sigma/2`$ in a Newtonian solvent of viscosity $`\eta_s`$, assuming a no-slip boundary condition, the Stokes mobility and Stokes–Einstein diffusion coefficient are

```math

\mathcal M_0=\frac{1}{6\pi\eta_s a},
\qquad
D_0=k_BT\mathcal M_0.
```

Introducing the normalized collective mobility

```math

K(\phi)=\frac{\mathcal M_c(\phi)}{\mathcal M_0},
```

we obtain

```math

\frac{D_c(\phi)}{D_0}
=K(\phi)\frac{1}{k_BT}
\left(\frac{\partial\Pi}{\partial\rho}\right)_T.
```

Recall from Q2 that

```math

\Pi=\rho k_BT Z(\phi),
\qquad
\phi=\frac{\pi\sigma^3}{6}\rho.
```

Since $`\phi`$ is proportional to $`\rho`$ at fixed particle diameter,

```math

\begin{aligned}
\frac{1}{k_BT}\frac{\partial\Pi}{\partial\rho}
&=Z(\phi)+\rho\frac{dZ}{d\phi}\frac{d\phi}{d\rho}\\
&=Z(\phi)+\phi\frac{dZ}{d\phi}\\
&=\frac{d[\phi Z(\phi)]}{d\phi}.
\end{aligned}
```

We define the dimensionless **thermodynamic factor**, or osmotic factor, as

```math

\boxed{
B(\phi)=\frac{d[\phi Z(\phi)]}{d\phi}
=Z(\phi)+\phi Z'(\phi)
}.
```

The collective diffusion coefficient can now be expressed as

```math

\boxed{
\frac{D_c(\phi)}{D_0}=K(\phi)B(\phi)
}.
```

This is the fundamental conversion required to connect the osmotic pressure curves in Q1 to collective diffusion.

In particular, when using the reduced pressure $`\Pi^*=\Pi\sigma^3/(k_BT)`$ plotted in Q1,

```math

\boxed{
B(\phi)=\frac{\pi}{6}\frac{d\Pi^*}{d\phi}
}.
```

It is therefore the **slope of the osmotic pressure curve** that determines the thermodynamic contribution to collective diffusion.

#### 3. Collective diffusion from the Carnahan–Starling equation

For the hard-sphere fluid, the CS equation gives

```math

Z_{\mathrm{CS}}(\phi)
=\frac{1+\phi+\phi^2-\phi^3}{(1-\phi)^3}.
```

Differentiating,

```math

\frac{dZ_{\mathrm{CS}}}{d\phi}
=\frac{4+4\phi-2\phi^2}{(1-\phi)^4}.
```

Consequently,

```math

\begin{aligned}
B_{\mathrm{CS}}(\phi)
&=Z_{\mathrm{CS}}+\phi\frac{dZ_{\mathrm{CS}}}{d\phi}\\[4pt]
&=\frac{1+4\phi+4\phi^2-4\phi^3+\phi^4}
{(1-\phi)^4}.
\end{aligned}
```

If we neglect hydrodynamic interactions (HI) and assume a constant single-particle mobility, as in free-draining overdamped Brownian dynamics, the short-time collective mobility factor is unity. The resulting long-wavelength, short-time collective diffusion coefficient is

```math

\boxed{
\frac{D_{c,\mathrm{CS}}^{s}(0)}{D_0}
=\frac{1+4\phi+4\phi^2-4\phi^3+\phi^4}{(1-\phi)^4}
}.
```

Here the superscript $`s`$ denotes short-time collective diffusion, and the argument $`0`$ denotes the long-wavelength limit $`q\rightarrow0`$.

Its low-concentration expansion is

```math

\frac{D_{c,\mathrm{CS}}^{s}(0)}{D_0}
=1+8\phi+30\phi^2+72\phi^3+\mathcal O(\phi^4).
```

The leading interaction correction is positive. Repulsive interactions increase the osmotic restoring force associated with a concentration fluctuation.

#### 4. Collective diffusion from integral equation theory

The same thermodynamic factor can be obtained from the equilibrium microstructure of the suspension.

Consider the radial distribution function $`g(r)`$ and the total correlation function

```math

h(r)=g(r)-1.
```

The static structure factor is defined by

```math

S(q)=1+\rho\widetilde h(q),
```

where, for an isotropic three-dimensional suspension,

```math

\widetilde h(q)=4\pi\int_0^\infty r^2h(r)
\frac{\sin(qr)}{qr}\,dr.
```

The Ornstein–Zernike (OZ) integral equation relates the total correlation function to the direct correlation function $`c(r)`$,

```math

h(\mathbf r)=c(\mathbf r)
+\rho\int c(\mathbf r-\mathbf r')h(\mathbf r')\,d\mathbf r'.
```

In Fourier space,

```math

\widetilde h(q)=\frac{\widetilde c(q)}{1-\rho\widetilde c(q)},
```

which gives

```math

\boxed{S(q)=\frac{1}{1-\rho\widetilde c(q)}}.
```

The equilibrium compressibility relation establishes the connection to osmotic pressure,

```math

S(0)=k_BT\left(\frac{\partial\rho}{\partial\Pi}\right)_T.
```

Thus,

```math

\boxed{
B(\phi)=\frac{1}{S(0)}
=1-\rho\widetilde c(0)
}.
```

Here $`S(0)`$ means the bulk limit $`\lim_{q\to0}S(q)`$. A fixed-$`N`$ simulation cannot obtain this compressibility by directly evaluating the conserved zero-wavevector density fluctuation.

We have therefore established two routes to the same equilibrium thermodynamic quantity,

```math

\underbrace{\frac{d[\phi Z(\phi)]}{d\phi}}_{\text{equation-of-state route}}
=\underbrace{\frac{1}{S(0)}}_{\text{structural route}}.
```

For exact equilibrium statistical mechanics, these routes are consistent. Approximate integral equation closures can yield different results depending on the thermodynamic route employed.

#### 5. The Percus–Yevick approximation for hard spheres

For hard spheres, the Percus–Yevick (PY) closure can be expressed together with the hard-core condition as

```math

\begin{cases}
g(r)=0,&r<\sigma,\\
c(r)=0,&r>\sigma.
\end{cases}
```

The analytical solution of the OZ equation with this closure provides the structure factor and the contact value of the radial distribution function.

##### 5.1. Compressibility route — PY-C

The zero-wavevector structure factor from the PY solution is

```math

S_{\mathrm{PY}}(0)=\frac{(1-\phi)^4}{(1+2\phi)^2}.
```

Consequently,

```math

\boxed{
B_{\mathrm{PY-C}}(\phi)
=\frac{(1+2\phi)^2}{(1-\phi)^4}
}.
```

Integration of the compressibility relation gives the corresponding equation of state,

```math

Z_{\mathrm{PY-C}}(\phi)
=\frac{1+\phi+\phi^2}{(1-\phi)^3}.
```

Under the free-draining assumption,

```math

\frac{D_{c,\mathrm{PY-C}}^{s}(0)}{D_0}
=\frac{(1+2\phi)^2}{(1-\phi)^4}.
```

##### 5.2. Virial route — PY-V

The PY contact value is

```math

g_{\mathrm{PY}}(\sigma^+)
=\frac{1+\phi/2}{(1-\phi)^2}.
```

Using the hard-sphere virial equation from Q2,

```math

Z_{\mathrm{PY-V}}=1+4\phi g_{\mathrm{PY}}(\sigma^+)
=\frac{1+2\phi+3\phi^2}{(1-\phi)^2}.
```

Differentiating the resulting osmotic pressure gives

```math

\boxed{
B_{\mathrm{PY-V}}(\phi)
=\frac{1+5\phi+9\phi^2-3\phi^3}{(1-\phi)^3}
}.
```

The corresponding free-draining prediction is

```math

\frac{D_{c,\mathrm{PY-V}}^{s}(0)}{D_0}
=\frac{1+5\phi+9\phi^2-3\phi^3}{(1-\phi)^3}.
```

The difference between PY-C and PY-V is a consequence of the thermodynamic inconsistency of the approximate PY closure. PY-C follows directly from the calculated $`S_{\mathrm{PY}}(0)`$, whereas PY-V follows from the derivative of the contact-based pressure.

##### 5.3. Relationship between CS and PY

An interesting algebraic relationship connects these three equations of state,

```math

Z_{\mathrm{CS}}
=\frac{2}{3}Z_{\mathrm{PY-C}}
+\frac{1}{3}Z_{\mathrm{PY-V}}.
```

Since the operation $`Z\mapsto d(\phi Z)/d\phi`$ is linear, the same relationship holds for the thermodynamic factors,

```math

\boxed{
B_{\mathrm{CS}}
=\frac{2}{3}B_{\mathrm{PY-C}}
+\frac{1}{3}B_{\mathrm{PY-V}}
}.
```

This also provides a useful consistency check for implementing the three analytical expressions.

#### 6. Quantitative comparison

The following values are analytical evaluations of the three thermodynamic models at the nominal concentrations considered in Q1. They give $`D_c^s(0)/D_0`$ under the free-draining assumption $`K^s=1`$.

Table 8 · 6. Quantitative comparison

| $`\phi`$ | Carnahan–Starling | PY compressibility | PY virial |
|---------:|------------------:|-------------------:|----------:|
|     0.00 |            1.0000 |             1.0000 |    1.0000 |
|     0.05 |            1.4850 |             1.4856 |    1.4837 |
|     0.15 |            3.2126 |             3.2375 |    3.1628 |
|     0.30 |           10.2461 |            10.6622 |    9.4140 |

For example, at $`\phi=0.15`$, the CS equation predicts

```math

Z_{\mathrm{CS}}\simeq1.9037,
\qquad B_{\mathrm{CS}}\simeq3.2126,
\qquad S_{\mathrm{CS}}(0)\simeq0.3113.
```

Consequently,

```math

\boxed{D_{c,\mathrm{CS}}^{s}(0)\simeq3.2126D_0}
\qquad\text{(without HI)}.
```

The distinction between $`Z`$ and $`B`$ is important. At this concentration, the osmotic pressure is approximately 1.90 times its ideal value, while its response to a small concentration variation is approximately 3.21 times the ideal response.

These values are deterministic predictions of the respective approximations. Their differences reflect model dependence and do not constitute statistical uncertainty estimates.

#### 7. How can we compare these predictions with BD and MC simulations?

There are three complementary approaches.

##### A. Thermodynamic route from the simulation pressure

Given sufficiently resolved measurements of $`\Pi^*(\phi)`$, evaluate

```math

B_{\mathrm{sim}}(\phi)
=\frac{\pi}{6}\frac{d\Pi^*_{\mathrm{sim}}}{d\phi}.
```

With only the three concentrations available in Q1, a reproducible estimate is the interval-averaged thermodynamic factor,

```math

\overline B_{ij}
=\frac{\pi}{6}
\frac{\Pi^*(\phi_j)-\Pi^*(\phi_i)}{\phi_j-\phi_i}.
```

For statistically independent pressure estimates at the two concentrations, its propagated standard error is

```math

\mathrm{SE}(\overline B_{ij})=
\frac{\pi}{6|\phi_j-\phi_i|}
\sqrt{\mathrm{SE}(\Pi_i^*)^2+\mathrm{SE}(\Pi_j^*)^2}.
```

Correlated estimates require the corresponding covariance term. The interval average should be compared with the analytical secant over the same concentration interval. Accurate local derivatives require additional concentration points and a sensitivity analysis of the differentiation procedure.

##### B. Structural route from equilibrium configurations

Both MC and BD can provide the equilibrium static structure factor at nonzero wavevectors,

```math

S(q)=\frac{1}{N}
\left\langle\left|
\sum_{j=1}^{N}e^{i\mathbf q\cdot\mathbf r_j}
\right|^2\right\rangle,
\qquad q>0.
```

Obtain the long-wavelength limit from measurements at sufficiently small $`q`$ and evaluate $`B=1/S(0)`$.

For a cubic periodic simulation box,

```math

q_{\min}=\frac{2\pi}{L},
\qquad
\frac{L}{\sigma}=\left(\frac{\pi N}{6\phi}\right)^{1/3}.
```

At $`N=216`$ and $`\phi=0.15`$, for example, $`L/\sigma\simeq9.10`$ and $`q_{\min}\sigma\simeq0.69`$. This single system size cannot establish the $`q\rightarrow0`$ limit. Increasing both the particle number and the physical periodic cell size at fixed concentration is essential, with convergence assessed directly for $`S(q)`$ and the inferred thermodynamic factor.

##### C. Dynamical route from Brownian trajectories

A direct dynamical measurement requires the coherent intermediate scattering function,

```math

F(q,t)=\frac{1}{N}
\left\langle\rho_{\mathbf q}(t)\rho_{-\mathbf q}(0)\right\rangle,
\qquad
\rho_{\mathbf q}(t)=\sum_{j=1}^{N}e^{i\mathbf q\cdot\mathbf r_j(t)}.
```

Since $`F(q,0)=S(q)`$, the short-time collective diffusion coefficient is obtained from the initial logarithmic decay,

```math

\boxed{
D_c^s(q)=-\frac{1}{q^2}
\left.\frac{\partial}{\partial t}
\ln\frac{F(q,t)}{S(q)}\right|_{t=0^+}
}.
```

For overdamped BD without HI,

```math

\frac{D_c^s(q)}{D_0}=\frac{1}{S(q)}.
```

The equilibrium MC sampler supplies structural configurations and osmotic pressures. Its displacement trials do not define a physical Brownian time scale, so this dynamical measurement requires BD or another physically specified dynamics.

A long-time collective diffusion measurement additionally requires analysis of the relaxation regime, fitting-window dependence, small-wavevector convergence, periodic-box size dependence and independent replicas. The tagged-particle mean-square displacement instead measures self diffusion.

#### 8. What changes when hydrodynamic interactions are included?

The general short-time expression for an overdamped colloidal suspension is

```math

\boxed{
\frac{D_c^s(q)}{D_0}=\frac{H(q)}{S(q)}
},
```

where $`H(q)`$ is the dimensionless hydrodynamic function. Its long-wavelength limit gives

```math

\boxed{
\frac{D_c^s(0)}{D_0}
=H(0)B(\phi)
}.
```

For example, combining a separately determined short-time collective mobility with the CS thermodynamic factor gives

```math

\frac{D_{c,\mathrm{CS}}^s(0)}{D_0}
=H(0)
\frac{1+4\phi+4\phi^2-4\phi^3+\phi^4}{(1-\phi)^4}.
```

This reveals the competition between two physical mechanisms. Excluded-volume interactions enhance the osmotic restoring force, while hydrodynamic interactions modify the collective mobility through solvent-mediated motion and backflow.

The equilibrium integral equation supplies the structural correlations required to evaluate $`S(q)`$. Determining $`H(q)`$ requires additional information about the hydrodynamic mobility tensors or an independently justified mobility approximation.

**The pressure equation of state alone therefore determines the thermodynamic factor.** The conversion into a physical collective diffusion coefficient is completed by specifying the mobility and the time regime of interest.

#### References and provenance

1.  N. F. Carnahan and K. E. Starling (1969), *Equation of State for Nonattracting Rigid Spheres*, Journal of Chemical Physics **51**, 635–636. [DOI 10.1063/1.1672048](https://doi.org/10.1063/1.1672048). Hard-sphere equation of state used in the differentiation above.
2.  J. K. Percus and G. J. Yevick (1958), *Analysis of Classical Statistical Mechanics by Means of Collective Coordinates*, Physical Review **110**, 1–13. [DOI 10.1103/PhysRev.110.1](https://doi.org/10.1103/PhysRev.110.1). Integral equation approximation underlying the PY closure.
3.  M. S. Wertheim (1963), *Exact Solution of the Percus–Yevick Integral Equation for Hard Spheres*, Physical Review Letters **10**, 321–323. [DOI 10.1103/PhysRevLett.10.321](https://doi.org/10.1103/PhysRevLett.10.321). Analytical hard-sphere solution of the PY equation.
4.  G. Nägele (1996), *On the dynamics and structure of charge-stabilized suspensions*, Physics Reports **272**, 215–372. Reference for the relationship between static structure, hydrodynamic functions and short-time colloidal diffusion.

The approved research context supplies the thermodynamic and short-time diffusion identities. The analytical differentiations and numerical illustrations above are developed here. The original journal articles were not independently inspected for this response. The literature entries provide bibliographic references rather than verified quotations.

Table 9 · References and provenance

| Material | Citation or notice to retain |
|----|----|
| Research context | Gunwoo Park's five-question hard-sphere investigation, 30 November 2026, and the approved Interactive Learning research context. |
| Simulation methodology | The retained `wb-templates/bd-mc/docs/EQUILIBRIUM_EOS.org` and `docs/DIFFUSION.org` are the designated project references for equilibrium estimators and diffusion definitions. |
| Numerical comparison | Analytical CS, PY-C and PY-V evaluations under the free-draining assumption. No simulation measurements were reused and no new simulations were executed. |

## Hydrodynamic function

Cell 14 / Code

**Question from the saved cell**

```text
# GWP:
# Q4. The theory is fine. Then, how do you calculate it using integral theory? In principle, the hydrodynamic function H(q) is not known a priori.
```

Cell 15 / Markdown

### Q4. Calculating the hydrodynamic function using integral equation theory

Indeed, the hydrodynamic function $`H(q)`$ is generally unknown a priori. Consequently, obtaining the equilibrium structure factor from the Ornstein–Zernike equation alone does not complete the calculation of collective diffusion.

The expression introduced in Q3,

```math

\boxed{\frac{D_c^s(q)}{D_0}=\frac{H(q)}{S(q)}},
```

contains two quantities that originate from different physical problems.

Table 10 · Q4. Calculating the hydrodynamic function using integral equation t…

| Quantity | Governing physical problem | Required theoretical input |
|----|----|----|
| $`S(q)`$ | Equilibrium particle distribution | Interparticle potential and statistical-mechanical closure |
| $`H(q)`$ | Solvent-mediated particle motion | Hydrodynamic mobility tensors and their configurational average |

We can nevertheless construct a calculation using integral equation theory by combining an equilibrium structural approximation with a hydrodynamic approximation.

Here we develop a concrete example using the **Percus–Yevick (PY) solution for hard spheres and the Rotne–Prager–Yamakawa (RPY) mobility tensor**. This provides a calculable first approximation in which $`H(q)`$ emerges from the calculation.

#### 1. Microscopic origin of the hydrodynamic function

Consider $`N`$ identical spherical particles of radius $`a=\sigma/2`$ suspended in an incompressible Newtonian solvent of viscosity $`\eta_s`$, in the overdamped, low-Reynolds-number regime.

The instantaneous velocity response to applied forces is described by the configuration-dependent mobility tensors,

```math

\mathbf U_i=\sum_{j=1}^{N}\boldsymbol\mu_{ij}(\mathbf R^N)\cdot\mathbf F_j,
```

where $`\mathbf R^N=(\mathbf r_1,\ldots,\mathbf r_N)`$ denotes the particle configuration. The corresponding diffusion tensors satisfy the fluctuation–dissipation relation,

```math

\mathbf D_{ij}(\mathbf R^N)=k_BT\boldsymbol\mu_{ij}(\mathbf R^N).
```

For an isolated particle,

```math

\mu_0=\frac{1}{6\pi\eta_s a},\qquad D_0=k_BT\mu_0.
```

The equilibrium hydrodynamic function is defined by the longitudinal projection of the mobility matrix,

```math

\boxed{
H(q)=\frac{1}{N\mu_0}
\left\langle
\sum_{i,j=1}^{N}
\hat{\mathbf q}\cdot\boldsymbol\mu_{ij}(\mathbf R^N)\cdot\hat{\mathbf q}
\,e^{i\mathbf q\cdot(\mathbf r_i-\mathbf r_j)}
\right\rangle
}.
```

The angular brackets represent an equilibrium configurational average. Separating the diagonal and off-diagonal contributions gives

```math

H(q)=\underbrace{\frac{D_s^s}{D_0}}_{\text{self contribution}}
+\underbrace{H_d(q)}_{\text{distinct contribution}},
```

where $`D_s^s`$ is the short-time self-diffusion coefficient.

This expression reveals the central difficulty. Even if the equilibrium pair distribution $`g(r)`$ is known exactly, the mobility tensors generally depend on the positions of all surrounding particles. An additional approximation is required to express their average using pair correlations alone.

#### 2. First closure — equilibrium microstructure

We introduce the dimensionless separation and wave number

```math

s=\frac{r}{\sigma},\qquad k=q\sigma,
\qquad \rho\sigma^3=\frac{6\phi}{\pi}.
```

The Ornstein–Zernike equation gives

```math

S(q)=\frac{1}{1-\rho\widetilde c(q)},
```

where $`c(r)`$ is the direct correlation function.

For hard spheres, the analytical PY solution gives

```math

c(s)=
\begin{cases}
-\lambda_1+\lambda_2s-\dfrac{\phi\lambda_1}{2}s^3,&0\leq s<1,\\
0,&s>1,
\end{cases}
```

with

```math

\lambda_1=\frac{(1+2\phi)^2}{(1-\phi)^4},
\qquad
\lambda_2=\frac{6\phi(1+\phi/2)^2}{(1-\phi)^4}.
```

The structural calculation therefore reduces to a one-dimensional integral,

```math

\boxed{
S(k)=\left[1-24\phi\int_0^1s^2c(s)j_0(ks)\,ds\right]^{-1}
},
```

where $`j_0(z)=\sin(z)/z`$ and $`j_0(0)=1`$.

At zero wave number, we recover the PY compressibility result from Q3,

```math

S(0)=\frac{(1-\phi)^4}{(1+2\phi)^2}.
```

The same structural solution determines the total correlation function $`h(r)=g(r)-1`$ through the inverse Fourier transform of $`S(q)-1`$.

#### 3. Second closure — hydrodynamic interactions

To obtain an explicit hydrodynamic approximation, consider the flow generated by a force acting on a particle in a viscous solvent. In the Stokes regime, the governing equations are

```math

-\nabla p_s+\eta_s\nabla^2\mathbf u+\mathbf f=0,
\qquad \nabla\cdot\mathbf u=0.
```

The Green's function of these equations in an unbounded fluid is the Oseen tensor,

```math

\mathbf G(\mathbf r)=\frac{1}{8\pi\eta_s r}
\left(\mathbf I+\hat{\mathbf r}\hat{\mathbf r}\right).
```

The RPY approximation incorporates finite particle size into the pair mobility. For two nonoverlapping particles, $`r\geq2a`$,

```math

\frac{\boldsymbol\mu_{12}^{\mathrm{RPY}}(\mathbf r)}{\mu_0}
=\frac{3a}{4r}
\left[
\left(1+\frac{2a^2}{3r^2}\right)\mathbf I
+\left(1-\frac{2a^2}{r^2}\right)
\hat{\mathbf r}\hat{\mathbf r}
\right].
```

We approximate the diagonal mobility by $`\boldsymbol\mu_{ii}=\mu_0\mathbf I`$ and the off-diagonal mobility by the pairwise RPY tensor. Accordingly, $`D_s^s/D_0=1`$ within this particular approximation.

This closure retains solvent-mediated pair motion. It omits concentration-dependent self-mobility corrections, multiple hydrodynamic scattering and accurate near-contact lubrication.

#### 4. Combining equilibrium structure and hydrodynamics

Define the dimensionless pair mobility

```math

\mathbf M(\mathbf r)=\frac{\boldsymbol\mu_{12}^{\mathrm{RPY}}(\mathbf r)}{\mu_0}.
```

Under the pairwise approximation, the configurational average becomes a spatial integral over the pair distribution.

There is an important mathematical issue here. The hydrodynamic interaction decays as $`1/r`$, while $`g(r)\rightarrow1`$ at large separations. Directly integrating $`g(r)\mathbf M(\mathbf r)`$ at $`q=0`$ would produce a divergent contribution from the uniform suspension.

For an incompressible bulk solvent, the Fourier-space mobility is transverse. The uniform-fluid contribution has zero longitudinal projection at nonzero $`q`$. We therefore subtract the uniform background before taking the long-wavelength limit.

Using the regularized RPY tensor over the full integration domain gives

```math

\boxed{
H(q)=1+\rho\int_{\mathbb R^3}
 h(r)\,\hat{\mathbf q}\cdot\mathbf M(\mathbf r)\cdot\hat{\mathbf q}
\,e^{i\mathbf q\cdot\mathbf r}\,d\mathbf r
}.
```

Here $`h(r)=g(r)-1`$. Within the excluded core, $`g(r)=0`$ and hence $`h(r)=-1`$. The regularized mobility inside that core is required for the background subtraction. Physical hard-sphere configurations still exclude overlaps.

##### 4.1. Real-space formulation

Writing the mobility tensor as

```math

\mathbf M(s)=A(s)\mathbf I+B(s)\hat{\mathbf r}\hat{\mathbf r},
```

the regularized RPY coefficients are

```math

A(s)=\begin{cases}
1-9s/16,&s<1,\\
3/(8s)+1/(16s^3),&s\geq1,
\end{cases}
\qquad
B(s)=\begin{cases}
3s/16,&s<1,\\
3/(8s)-3/(16s^3),&s\geq1.
\end{cases}
```

The angular integration yields

```math

\boxed{
H(k)=1+24\phi\int_0^\infty s^2h(s)
\left[
\left(A+\frac{B}{3}\right)j_0(ks)
-\frac{2B}{3}j_2(ks)
\right]ds
},
```

where $`j_2`$ is the spherical Bessel function of order two.

This equation explicitly shows how the equilibrium pair correlations enter the calculation of the hydrodynamic function once the mobility approximation has been specified.

##### 4.2. Fourier-space formulation

For numerical implementation, we can avoid reconstructing $`g(r)`$ by directly using the structure factor obtained from PY theory.

The regularized RPY mobility has the Fourier representation

```math

\widetilde{\boldsymbol\mu}^{\mathrm{RPY}}(\mathbf p)
=\frac{j_0^2(pa)}{\eta_s p^2}
\left(\mathbf I-\hat{\mathbf p}\hat{\mathbf p}\right).
```

The tensor in parentheses projects onto the incompressible velocity field. Introducing $`u=p\sigma`$ and $`t=\hat{\mathbf p}\cdot\hat{\mathbf q}`$, the convolution with the structural correlations becomes

```math

\boxed{
\begin{aligned}
H(k)=1+\frac{3}{4\pi}\int_0^\infty &j_0^2\left(\frac{u}{2}\right)\,du\\
&\times\int_{-1}^{1}(1-t^2)
\left[S\!\left(\sqrt{k^2+u^2-2kut}\right)-1\right]dt.
\end{aligned}
}
```

The inner integral depends on $`u`$ and is evaluated at each outer quadrature point.

We now have a complete sequence of numerical operations:

```math

\boxed{
\phi\;\longrightarrow\;c_{\mathrm{PY}}(r)
\;\longrightarrow\;S_{\mathrm{PY}}(q)
\;\xrightarrow{\mathrm{RPY\ mobility}}\;H(q)
\;\longrightarrow\;\frac{D_c^s(q)}{D_0}
}.
```

No measured or prescribed values of $`H(q)`$ are needed within this model.

#### 5. Analytical evaluation at $`\phi=0.15`$

Before implementing the full wavevector-dependent calculation, we can derive a useful analytical check in the long-wavelength limit.

Since $`j_0(0)=1`$ and $`j_2(0)=0`$, the real-space formulation gives

```math

\begin{aligned}
H(0)
&=1-24\phi\int_0^1 s^2\left(1-\frac{s}{2}\right)ds
+12\phi\int_1^\infty s[g(s)-1]ds\\
&=1-5\phi+12\phi\int_1^\infty s[g(s)-1]ds.
\end{aligned}
```

The first radial moment of the analytical PY solution gives

```math

\int_1^\infty s[g_{\mathrm{PY}}(s)-1]ds
=\frac{\phi(22-\phi)}{20(1+2\phi)}.
```

Substituting this moment into the RPY expression yields the following closed-form result for the combined approximation,

```math

\boxed{
H_{\mathrm{PY-RPY}}(0)
=1-5\phi+\frac{3\phi^2(22-\phi)}{5(1+2\phi)}
}.
```

At $`\phi=0.15`$,

```math

\begin{aligned}
S_{\mathrm{PY}}(0)&=0.3088794,\\
H_{\mathrm{PY-RPY}}(0)&=0.4769038,\\
\frac{D_c^s(0)}{D_0}
&=\frac{0.4769038}{0.3088794}
=\boxed{1.54398}.
\end{aligned}
```

The corresponding free-draining PY prediction from Q3 was $`D_c^s(0)/D_0=3.23751`$. Incorporating pairwise hydrodynamic interactions therefore substantially changes the prediction even though the equilibrium structure remains identical.

The following implementation evaluates the Fourier-space integrals and compares their long-wavelength limit with the analytical result. It also checks the sensitivity to quadrature resolution and integration cutoff.

Cell 16 / Code / Saved execution 2

<details>
<summary>Show Python source</summary>

```python
# Q4 | PY structure + regularized RPY hydrodynamics
# Deterministic integral-equation calculation. No particle simulation required.
# Dimensionless wave number k = q*sigma.

import numpy as np
import matplotlib.pyplot as plt
from numpy.polynomial.legendre import leggauss
from functools import lru_cache

# ── Physical and numerical settings ────────────────────────────
PHI = 0.15
K_MAX = 18.0
N_K = 121
U_MAX = 80.0
N_STRUCTURE = 80
N_RADIAL = 160
N_ANGULAR = 32
FIGSIZE = (7.4, 8.0)


@lru_cache(maxsize=None)
def gauss_interval(n, lower, upper):
    z, w = leggauss(n)
    return (0.5 * (upper - lower) * z + 0.5 * (upper + lower),
            0.5 * (upper - lower) * w)


def j0(z):
    # NumPy defines sinc(x) = sin(pi*x)/(pi*x).
    return np.sinc(np.asarray(z) / np.pi)


def structure_PY(k, phi, n_structure=N_STRUCTURE):
    """Hard-sphere PY structure factor, k = q*sigma."""
    if not np.isfinite(phi) or not 0 <= phi < 1:
        raise ValueError('Require 0 <= phi < 1. Use the fluid regime for interpretation.')
    k = np.asarray(k, dtype=float)
    if np.any(~np.isfinite(k)) or np.any(k < 0):
        raise ValueError('Wave numbers must be finite and nonnegative.')

    s, ws = gauss_interval(n_structure, 0.0, 1.0)
    lam1 = (1 + 2*phi)**2 / (1 - phi)**4
    lam2 = 6*phi * (1 + phi/2)**2 / (1 - phi)**4
    c = -lam1 + lam2*s - 0.5*phi*lam1*s**3
    weights = 24*phi * ws * s**2 * c
    denominator = 1.0 - j0(k[..., None] * s) @ weights
    if np.any(denominator <= 0):
        raise ArithmeticError('Nonpositive PY denominator. Check resolution and state.')
    return 1.0 / denominator


def hydrodynamic_RPY(k, phi, u_max=U_MAX, n_radial=N_RADIAL,
                      n_angular=N_ANGULAR, n_structure=N_STRUCTURE):
    """Pairwise RPY hydrodynamic function with uniform background removed."""
    k = np.asarray(k, dtype=float)
    if np.any(~np.isfinite(k)) or np.any(k < 0) or u_max <= 0:
        raise ValueError('Invalid wave number or quadrature cutoff.')

    u, wu = gauss_interval(n_radial, 0.0, float(u_max))
    t, wt = gauss_interval(n_angular, -1.0, 1.0)
    radial_weight = wu * j0(u / 2)**2
    angular_weight = wt * (1 - t**2)
    result = np.empty(k.size)

    for i, ki in enumerate(k.ravel()):
        if ki == 0.0:
            # Exact angular integration in the long-wavelength limit.
            integrand = structure_PY(u, phi, n_structure) - 1.0
            result[i] = 1.0 + np.dot(radial_weight, integrand) / np.pi
        else:
            # Stable form of sqrt(k^2 + u^2 - 2*k*u*t).
            v = np.sqrt((u[:, None] - ki)**2
                        + 2*ki*u[:, None]*(1 - t[None, :]))
            angular_integral = (structure_PY(v, phi, n_structure) - 1.0) @ angular_weight
            result[i] = 1.0 + (3 / (4*np.pi)) * np.dot(radial_weight, angular_integral)

    return result.reshape(k.shape)


def analytical_limit(phi):
    S0 = (1 - phi)**4 / (1 + 2*phi)**2
    H0 = 1 - 5*phi + 3*phi**2*(22 - phi) / (5*(1 + 2*phi))
    return S0, H0, H0/S0


# ── Verification and numerical sensitivity ───────────────────
S0_ref, H0_ref, Dc0_ref = analytical_limit(PHI)
np.testing.assert_allclose(structure_PY(0.0, PHI), S0_ref, rtol=1e-10)
np.testing.assert_allclose(structure_PY([0, 1, 5], 0.0), 1.0)
np.testing.assert_allclose(hydrodynamic_RPY([0, 1, 5], 0.0), 1.0)

print(f'Volume fraction phi = {PHI:.3f}')
print(f'Analytical PY S(0)              = {S0_ref:.8f}')
print(f'Analytical PY-RPY H(0)          = {H0_ref:.8f}')
print(f'Free-draining Dc(0)/D0          = {1/S0_ref:.8f}')
print(f'Analytical PY-RPY Dc(0)/D0      = {Dc0_ref:.8f}')
print('\nQuadrature sensitivity')
print(' Umax    Nu   Nt   Ns       H(0)       |error|       H(3)       H(7)')

for cutoff, nu, nt, ns in [(40., 96, 20, 64),
                           (80., 160, 32, 80),
                           (80., 240, 48, 112),
                           (120., 280, 56, 144)]:
    hp = hydrodynamic_RPY([0., 3., 7.], PHI, cutoff, nu, nt, ns)
    print(f'{cutoff:5.0f} {nu:5d} {nt:4d} {ns:4d}  '
          f'{hp[0]:10.7f}  {abs(hp[0]-H0_ref):10.2e}  '
          f'{hp[1]:9.6f}  {hp[2]:9.6f}')

# ── Wavevector-dependent predictions ──────────────────────────
k = np.linspace(0.0, K_MAX, N_K)
S_q = structure_PY(k, PHI)
H_q = hydrodynamic_RPY(k, PHI)
Dc_free = 1.0 / S_q
Dc_RPY = H_q / S_q

# ── wb personal plotting style ────────────────────────────────
try:
    from wb_plot_styles.notebook import notebook_style
    from wb_plot_styles import batlow_colors
    colors = batlow_colors([0.16, 0.48, 0.73])
    appearance = notebook_style(overrides={'figsize': list(FIGSIZE)})
except (ImportError, FileNotFoundError):
    print('\nUsing Matplotlib fallback styling. The wb Batlow preset is unavailable.')
    colors = ['#22577A', '#16816F', '#C25B35']
    appearance = plt.rc_context({
        'figure.figsize': FIGSIZE, 'figure.dpi': 100, 'savefig.dpi': 300,
        'font.size': 12, 'axes.labelsize': 15, 'axes.linewidth': 1.2,
        'xtick.direction': 'in', 'ytick.direction': 'in',
        'legend.frameon': False,
    })

with appearance:
    fig, axes = plt.subplots(3, 1, sharex=True, figsize=FIGSIZE,
                             constrained_layout=True,
                             gridspec_kw={'height_ratios': [1, 1, 1.35]})
    ax_s, ax_h, ax_d = axes

    for ax in axes:
        ax.axhline(1, color='0.65', lw=1.0, ls='--', zorder=0)
        ax.set_xlim(0, K_MAX)
        ax.minorticks_on()
        ax.tick_params(which='both', direction='in', top=True, right=True)
        ax.tick_params(which='major', length=6, width=1.1)
        ax.tick_params(which='minor', length=3, width=0.9)

    ax_s.plot(k, S_q, color=colors[0], lw=2.5, label='Percus–Yevick')
    ax_s.set_ylabel(r'$S(q)$')
    ax_s.legend(loc='lower right', frameon=False, fontsize=11)
    ax_s.set_title(rf'Hard spheres, $\phi={PHI:g}$', fontsize=13)

    ax_h.plot(k, H_q, color=colors[1], lw=2.5, label='PY + RPY')
    ax_h.set_ylabel(r'$H(q)$')
    ax_h.legend(loc='lower right', frameon=False, fontsize=11)

    ax_d.plot(k, Dc_free, color=colors[0], lw=2.3, ls='--',
              label=r'Free draining: $1/S(q)$')
    ax_d.plot(k, Dc_RPY, color=colors[2], lw=2.7,
              label=r'With RPY: $H(q)/S(q)$')
    ax_d.set_ylabel(r'$D_c^s(q)/D_0$')
    ax_d.set_xlabel(r'Wave number, $q\sigma$')
    ax_d.legend(loc='best', frameon=False, fontsize=11)
    plt.show()
```

</details>

**Saved output 1**

```text
Volume fraction phi = 0.150
Analytical PY S(0)              = 0.30887944
Analytical PY-RPY H(0)          = 0.47690385
Free-draining Dc(0)/D0          = 3.23750913
Analytical PY-RPY Dc(0)/D0      = 1.54398056

Quadrature sensitivity
 Umax    Nu   Nt   Ns       H(0)       |error|       H(3)       H(7)
   40    96   20   64   0.4769141    1.03e-05   0.697349   1.051468
   80   160   32   80   0.4769049    1.02e-06   0.697346   1.051469
   80   240   48  112   0.4769049    1.02e-06   0.697346   1.051469
  120   280   56  144   0.4769042    3.34e-07   0.697346   1.051469
```

**Saved output 2**

![Structure, hydrodynamic response and diffusion in the PY and regularized RPY model.](assets/figure-02.png)

*Figure 2. Structure, hydrodynamic response and diffusion in the PY and regularized RPY model.*


Cell 17 / Markdown

#### 6. Numerical accuracy and physical interpretation

The numerical calculation above has two independent checks within the specified model.

- The structural integral must reproduce the analytical PY compressibility limit.
- The hydrodynamic integral must reproduce the independently reduced first-moment expression for $`H(0)`$.

At $`\phi=0.15`$, the integration cutoff sensitivity at $`k=0`$ can also be bounded analytically. The Fourier-space expression reduces to

```math

H(0)=1+\frac{1}{\pi}\int_0^\infty
j_0^2(u/2)[S(u)-1]du.
```

For the stated PY polynomial at this concentration, integration by parts gives $`|\rho\widetilde c(u)|\leq C/u^2`$, with $`C\simeq10.713`$. Using $`j_0^2(u/2)\leq4/u^2`$, the omitted tail beyond $`U`$ is bounded by

```math

|\delta H(0)|\leq
\frac{4C}{3\pi U^3(1-C/U^2)},\qquad U>\sqrt C.
```

Table 11 · 6. Numerical accuracy and physical interpretation

| Dimensionless cutoff $`U`$ | Upper bound on the omitted contribution to $`H(0)`$ |
|---:|---:|
| 40 | $`7.2\times10^{-5}`$ |
| 80 | $`9.0\times10^{-6}`$ |
| 120 | $`2.7\times10^{-6}`$ |

These are analytical truncation bounds. They exclude quadrature discretization errors and physical model errors. The code separately evaluates numerical sensitivity at $`k=0,3,7`$ when executed.

##### 6.1. What do the three calculated functions represent?

**Static structure factor $`S(q)`$.** The small-$`q`$ suppression describes the reduced amplitude of long-wavelength concentration fluctuations in a repulsive suspension. Its principal peak describes correlations associated with neighboring particles.

**Hydrodynamic function $`H(q)`$.** The small-$`q`$ value describes the collective mobility under the specified solvent-flow convention. At large $`q`$, the distinct contribution vanishes and $`H(q)`$ approaches $`D_s^s/D_0`$. In the present RPY closure this limiting value is unity because the diagonal mobility was left uncorrected.

**Collective diffusion coefficient $`D_c^s(q)`$.** The ratio $`H(q)/S(q)`$ describes the initial relaxation rate of a density mode. Around the structural peak, enhanced equilibrium density correlations can slow the relaxation of that mode, a phenomenon associated with de Gennes narrowing.

##### 6.2. How accurate is the RPY approximation?

A useful diagnostic is the dilute expansion of the result derived above,

```math

H_{\mathrm{PY-RPY}}(0)=1-5\phi+\mathcal O(\phi^2).
```

Combining this with $`1/S(0)=1+8\phi+\mathcal O(\phi^2)`$ gives

```math

\frac{D_c^s(0)}{D_0}=1+3\phi+\mathcal O(\phi^2).
```

The classical dilute hard-sphere sedimentation calculation including more complete two-sphere hydrodynamics gives approximately $`H(0)=1-6.55\phi+\mathcal O(\phi^2)`$ under the corresponding bulk backflow convention. This would give a collective diffusion coefficient of approximately $`1+1.45\phi+\mathcal O(\phi^2)`$ in units of $`D_0`$.

The discrepancy already appears at first order in concentration. Consequently, convergence of the numerical quadrature cannot establish the physical accuracy of the pairwise RPY approximation. The value $`1.54398`$ calculated above is a prediction of the specified PY–RPY model at $`\phi=0.15`$.

A systematic improvement would proceed through the following levels.

Table 12 · 6.2. How accurate is the RPY approximation?

| Hydrodynamic approximation | Additional physical information |
|----|----|
| Free draining | Isolated-particle mobility only |
| Pairwise RPY | Finite-size, far-field solvent-mediated pair mobility |
| Two-sphere mobility functions | More complete pair hydrodynamics, including near-contact effects and self-mobility corrections |
| Many-body hydrodynamic theory | Multiple scattering and collective solvent-flow constraints |
| Hydrodynamically resolved simulation | Independent numerical evaluation of the configuration-dependent mobility or dynamical response |

#### 7. How can the prediction be tested independently?

A direct simulation measurement of the short-time hydrodynamic function can be obtained from the equilibrium structure factor and the initial decay of the coherent intermediate scattering function,

```math

H(q)=-\frac{1}{D_0q^2}
\left.\frac{\partial F(q,t)}{\partial t}\right|_{t=0^+},
\qquad F(q,0)=S(q).
```

Alternatively, in a simulation with access to the full mobility matrix, the microscopic definition in Section 1 can be averaged directly over equilibrium configurations.

For either approach, the validation must include increasing particle number and periodic cell length at matched $`\phi`$, convergence at the actual nonzero wave numbers, sensitivity to the periodic hydrodynamic treatment, independent configurations or replicas, and uncertainty estimates for the measured $`H(q)`$ and $`D_c^s(q)`$. The free-draining BD simulations of Q1 cannot independently validate solvent-mediated hydrodynamic interactions.

The present calculation concerns **short-time collective diffusion**. A long-time collective diffusion coefficient requires additional dynamical information about structural relaxation and the appropriate time-dependent transport regime.

#### References and provenance

1.  J. K. Percus and G. J. Yevick (1958), *Analysis of Classical Statistical Mechanics by Means of Collective Coordinates*, Physical Review **110**, 1–13. [DOI 10.1103/PhysRev.110.1](https://doi.org/10.1103/PhysRev.110.1). Structural integral equation closure.
2.  M. S. Wertheim (1963), *Exact Solution of the Percus–Yevick Integral Equation for Hard Spheres*, Physical Review Letters **10**, 321–323. [DOI 10.1103/PhysRevLett.10.321](https://doi.org/10.1103/PhysRevLett.10.321). Analytical hard-sphere structural solution.
3.  J. Rotne and S. Prager (1969), *Variational Treatment of Hydrodynamic Interaction in Polymers*, Journal of Chemical Physics **50**, 4831–4837. [DOI 10.1063/1.1670977](https://doi.org/10.1063/1.1670977). Finite-size pair mobility approximation.
4.  H. Yamakawa (1970), *Transport Properties of Polymer Chains in Dilute Solution: Hydrodynamic Interaction*, Journal of Chemical Physics **53**, 436–443. Development of the regularized hydrodynamic interaction tensor.
5.  G. K. Batchelor (1972), *Sedimentation in a dilute dispersion of spheres*, Journal of Fluid Mechanics **52**, 245–268. [DOI 10.1017/S0022112072001399](https://doi.org/10.1017/S0022112072001399). Dilute sedimentation coefficient and reference-frame considerations.
6.  G. Nägele (1996), *On the dynamics and structure of charge-stabilized suspensions*, Physics Reports **272**, 215–372. Background on short-time diffusion, static correlations and hydrodynamic functions.

The approved research context supplies the intended PY/OZ and regularized RPY calculation and the distinction between static and dynamic contributions. The integral reduction, analytical evaluation and cutoff bound are developed here. The journal references are bibliographic pointers whose original passages and DOI records were not independently checked during this response.

Table 13 · References and provenance

| Material | Citation or notice to retain |
|----|----|
| Research formulation | Gunwoo Park's five-question colloidal investigation and the approved Interactive Learning research context. |
| Numerical implementation | The proposed Python cell implements the stated PY–RPY approximation. NumPy supplies Gauss–Legendre quadrature and array operations under its BSD-3-Clause license. Matplotlib supplies rendering under its own license. Kernel versions are unverified. |
| Figure style | Gunwoo Park's `wb_plot_styles` Notebook API and discrete Batlow palette. Project style under MIT terms. Retain the applicable package copyright and permission notices. |
| Colour reference | F. Crameri (2023), *Scientific colour maps*, v8.0, [DOI 10.5281/zenodo.8035877](https://doi.org/10.5281/zenodo.8035877). Batlow through Callum Rollo's `cmcrameri` when available. |
| Execution status | The finite-density values and cutoff bounds are analytical evaluations. The supplied numerical quadrature and plotting cell has not been executed. No measured hydrodynamic data or new particle simulations are claimed. |

## Author and project information

Source authors retain their work and judgments. Gunwoo Park is the author and Project Director of [Agentic Workbench](https://github.com/gwpark-git/agentic-workbench-knowledge) (wb).

### AI generation details

Gunwoo Park directed the scientific inquiry. The saved Notebook includes AI responses. OpenAI Codex helped prepare this reading from the saved cells. Section titles, source references and typesetting were edited for GitHub. See the [edition record](../PROVENANCE.json).

### Software citations and license records

| Material | Citation or notice to retain |
|----|----|
| wb scientific publishing | Gunwoo Park directed the publishing template 0.4.0. Retain its MIT license and NOTICE.md when copying the template. |
| Quarto and Pandoc | Quarto 1.8.26 and Pandoc 3.6.3 generated the HTML and MathML. Retain the MIT notice for this Quarto edition, GPL-2.0-or-later for Pandoc and notices for bundled components if redistributing the tools. |
| Python | CPython 3.13.5 read and checked the inputs. PSF license and bundled notices apply. |

MIT license for the reader scripts and styles

    MIT License

    Copyright (c) 2026 Gunwoo Park

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

[Back to the demonstrations](../README.md)
