"""Notebook bindings for two fixed, operator-configured scientific operations."""
import math
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from .editing import InterfaceError, bounded, fields


SPHERE = "porous_sphere_reference"
PLOT = "scientific_plot_script"
CSV_KIND = "pressure-time-csv"
CSV_MEMBER = "data.csv"


class PressurePlotScript:
    """Generate an inert script for one declared CSV series, using the plotting owner."""

    manifest = {
        "operation": PLOT,
        "parameters": {"color_mode": {"type": "enum", "values": ["color", "monochrome"]}},
        "resources": {"dataset": {"kind": CSV_KIND, "files": [CSV_MEMBER]}},
        "result_kind": "wb.jupyter.pressure-time-script.v1",
        "scientific_scope": {
            "operation_type": "code-only",
            "columns": "time and pressure, as labelled in the registered CSV; units unspecified",
        },
    }

    def execute(self, parameters, context):
        from wb_scientific_plotting import Dataset, Panel, PlotSpec, __version__, generate_code

        # The owner validates a path. Give it only the bytes read through the
        # task's authorized resource, under a fixed portable name.
        data = context.read_bytes("dataset", CSV_MEMBER)
        with TemporaryDirectory(prefix="wb-plot-input-") as directory:
            root = Path(directory)
            (root / CSV_MEMBER).write_bytes(data)
            spec = PlotSpec(datasets=[Dataset(CSV_MEMBER, "time", "pressure")],
                            panels=[Panel(xlabel="time", ylabel="pressure")],
                            output="pressure.png", mode="code-only",
                            color_mode=parameters["color_mode"])
            source = generate_code(spec, root)
        result = {"generator_version": __version__, "x": "time", "y": "pressure",
                  "color_mode": parameters["color_mode"], "executed": False}
        return result, [("plot_script", "text/x-python", source.encode("utf-8"))]


def resource_id(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", value):
        raise InterfaceError("Select one of the registered resources.")
    return value


def required_resource(record):
    reads = record["provenance"]["resource_sha256"]
    resources = {name.partition(":")[0] for name in reads}
    if len(resources) != 1:
        raise InterfaceError("The scientific run has no unique registered input.")
    return resource_id(resources.pop())


def result_view(client, record, selection):
    value = record["result"]
    op = record["provenance"]["operation"]
    if op == SPHERE:
        return {"kind": "comparison", "baseline": selection,
                "scalar_comparison": value["scalar_comparison"], "limitations": value["limitations"],
                "inspection_only": value["inspection_only"], "new_solver_run": value["new_solver_run"]}
    if op == PLOT:
        source = client.artifact(record["task_id"], "plot_script").decode("utf-8")
        return {"kind": "plot_script", "dataset": selection, "source": source,
                "generator_version": value["generator_version"], "x": value["x"], "y": value["y"],
                "color_mode": value["color_mode"], "executed": value["executed"]}
    raise InterfaceError("This result format is unavailable.")


def validate_special_result(value):
    common = ("kind", "reference", "operation", "label", "adapter_sha256")
    if not isinstance(value.get("adapter_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", value["adapter_sha256"]):
        raise InterfaceError("The scientific result does not identify its adapter edition.")
    if value.get("kind") == "plot_script":
        fields(value, (*common, "dataset", "source", "generator_version", "x", "y", "color_mode", "executed"))
        resource_id(value["dataset"])
        if (value["operation"] != PLOT or value["executed"] is not False
                or (value["x"], value["y"]) != ("time", "pressure")
                or value["color_mode"] not in ("color", "monochrome")):
            raise InterfaceError("The runner returned an invalid plot script description.")
        bounded(value["generator_version"], 80)
        bounded(value["source"], 32768)
        return
    fields(value, (*common, "baseline", "scalar_comparison", "limitations", "inspection_only", "new_solver_run"))
    resource_id(value["baseline"])
    rows = value["scalar_comparison"]
    if (value["kind"] != "comparison" or value["operation"] != SPHERE or value["inspection_only"] is not True
            or value["new_solver_run"] is not False or type(rows) is not list or not 1 <= len(rows) <= 100):
        raise InterfaceError("The result is not a retained fixed-sphere comparison.")
    numbers = ("xi", "R_over_a", "omega", "same_BC_Stokes_reference", "relative_discrepancy_percent",
               "mesh_cells", "interface_h_over_a", "Re_D", "raw_U", "actual_final_iteration")
    for row in rows:
        fields(row, ("case", "method", "automatic_solver_converged", *numbers))
        for key in ("case", "method"):
            label = bounded(row[key], 256)
            if re.search(r"(?:^|[\s=(:])(?:/|[A-Za-z]:[\\/]|~[/\\])|\\", label):
                raise InterfaceError("The comparison contains an unsupported case or method label.")
        if row["automatic_solver_converged"] is not None and type(row["automatic_solver_converged"]) is not bool:
            raise InterfaceError("Invalid recorded convergence status.")
        for key in numbers:
            number = row[key]
            if number is not None and (type(number) not in (int, float) or not math.isfinite(number)):
                raise InterfaceError("The comparison contains an invalid scientific quantity.")
    if type(value["limitations"]) is not list or not 1 <= len(value["limitations"]) <= 16:
        raise InterfaceError("Missing comparison qualifications.")
    for line in value["limitations"]:
        bounded(line, 1024)
