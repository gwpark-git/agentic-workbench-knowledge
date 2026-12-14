"""Render a synthetic sine wave with the selected Workbench personal plot style."""

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from wb_plot_styles import style_context


SINE_COLOR = "#185562"
COSINE_COLOR = "#e19752"
SAMPLE_INTERVALS = 360


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New PNG file in an existing output directory")
    parser.add_argument("--with-cosine", action="store_true", help="Add the comparison curve")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("The output must be a PNG file.")

    x_values = [math.tau * index / SAMPLE_INTERVALS for index in range(SAMPLE_INTERVALS + 1)]
    sine = [math.sin(value) for value in x_values]
    with style_context(color_mode="color") as style:
        defaults = style["defaults"]
        figure, axes = plt.subplots(figsize=defaults["figsize"])
        try:
            axes.plot(x_values, sine, color=SINE_COLOR, label=r"$\sin(x)$")
            if args.with_cosine:
                cosine = [math.cos(value) for value in x_values]
                axes.plot(x_values, cosine, color=COSINE_COLOR, linestyle="--", label=r"$\cos(x)$")
            axes.set(xlim=(0, math.tau), ylim=(-1.12, 1.12), xlabel=r"$x$ (rad)", ylabel=r"$y$")
            axes.set_xticks(
                [0, math.pi / 2, math.pi, 3 * math.pi / 2, math.tau],
                [r"$0$", r"$\pi/2$", r"$\pi$", r"$3\pi/2$", r"$2\pi$"],
            )
            axes.legend()
            with args.output.open("xb") as target:
                figure.savefig(target, format="png", dpi=defaults["dpi"], bbox_inches=defaults["bbox_inches"])
        finally:
            plt.close(figure)
    print(json.dumps({
        "output": str(args.output),
        "data_origin": "synthetic",
        "style": style["canonical_name"],
        "color_mode": style["color_mode"],
        "sine_hex": SINE_COLOR,
        "cosine_hex": COSINE_COLOR if args.with_cosine else None,
        "sine_quarter_turns": [round(sine[index], 12) for index in (0, 90, 180, 270, 360)],
    }))


if __name__ == "__main__":
    main()
