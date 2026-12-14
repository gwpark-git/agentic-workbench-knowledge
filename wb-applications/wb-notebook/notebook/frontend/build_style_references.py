"""Refresh the portable style references from an explicitly selected wb-templates checkout."""
import argparse
import ast
import json
import re
import tomllib
from pathlib import Path

from wb_python.templates import TemplateCatalog


ALIASES = {
    "plot-styles": ("wb-plot-style", "wb-plot-styles", "wb_plot_style", "wb_plot_styles", "plot-styles"),
    "wb-style": ("wb-style", "wb_style"),
}
DEST = Path(__file__).resolve().parents[1] / "wb_jupyter" / "style_references.json"


def build(root):
    catalog = TemplateCatalog(root / "templates.json", allowed_ids=list(ALIASES))
    notebook = tomllib.loads((DEST.parent.parent / "pyproject.toml").read_text())["project"]
    selected = notebook["optional-dependencies"]["plot-styles"]
    references = []
    for row in catalog.list():
        name = row["id"]
        child = root / row["path"]
        metadata = tomllib.loads((child / "pyproject.toml").read_text())
        project = metadata["project"]
        module, = metadata["tool"]["setuptools"]["packages"]
        if project["version"] != row["version"]:
            raise ValueError(f"{name} package and catalog versions differ")
        if f"{project['name']}=={project['version']}" not in selected:
            raise ValueError(f"{name} edition differs from the Notebook plot-styles extra")
        readme = (child / row["entry"]).read_text()
        examples = [code.strip() for code in re.findall(r"^`{3}python\n(.*?)^`{3}$", readme, re.M | re.S)]
        example, = [code for code in examples if f"from {module} import " in code and "with style_context(" in code]
        tree = ast.parse((child / module / "__init__.py").read_text())
        func, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "style_context"]
        # Include the owner's actual defaults, even when its example chooses another mode.
        signature = f"style_context({ast.unparse(func.args)})"
        api = f"wb-templates/{name} · {project['name']} {row['version']}\nAPI: {module}.{signature}"
        if name == "plot-styles":
            modes, = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "COLOR_MODES" for t in node.targets)]
            api += "\nColor modes: " + ", ".join(modes)
            settings = json.loads((child / module / "presets.json").read_text())["personal"]
            defaults, rc = settings["defaults"], settings["rc"]
            api += f"\nFont: {settings['font']}. Color uses the batlow palette; monochrome cycles black line styles."
        else:
            settings = json.loads((child / module / "style.json").read_text())
            defaults, rc = settings["plot_defaults"], settings["rc_params"]
            api += (f"\nFont: {settings['original_font']} (fallback {settings['portable_fallback_font']}). "
                    'Pass the appearance values from configuration()["plot_defaults"] when constructing artists.')
        api += "\nPlot defaults: " + ", ".join(f"{key}={value}" for key, value in defaults.items())
        api += "\nAxes and ticks: " + ", ".join(f"{key}={value}" for key, value in rc.items())
        api += ("\nWhen applying the style, create the figure and artists inside the context. "
                "Use the API defaults unless the user asks for an override. Preserve the existing "
                "calculation, data and output destination. The following owner example illustrates the API.\n"
                + example)
        # Bound English identifiers explicitly so that Korean particles can immediately follow a name.
        pattern = r"(?:^|[^A-Za-z0-9_-])(?:" + "|".join(ALIASES[name]) + r")(?![A-Za-z0-9_-])"
        references.append({"name": name, "pattern": pattern, "text": api})
    return json.dumps(references, ensure_ascii=False, indent=2) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("templates", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = build(args.templates.resolve(strict=True))
    if args.check:
        if DEST.read_text() != result:
            parser.exit(1, "The style references differ from the selected templates.\n")
    else:
        DEST.write_text(result)
