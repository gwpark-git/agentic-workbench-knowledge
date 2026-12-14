"""Fixed scientific task adapters, separate from Agent request transport."""
import argparse
import math
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .editing import InterfaceError, bounded, encode, fields, strict_json, uuid_text
from .science import PLOT, SPHERE, PressurePlotScript, required_resource, resource_id, result_view, validate_special_result


@dataclass(frozen=True)
class Preset:
    """Operator-owned mapping from a reviewed task to a form and measured quantities."""
    operation: str
    label: str
    help: str
    parameters: tuple
    specification: Callable[[dict], dict]
    measurements: Callable[[dict], list[dict]] | None
    resource_parameter: str | None = None
    intent_groups: tuple = ()
    examples: tuple = ()


def decay_spec(parameters):
    fields(parameters, ["rate", "upper", "steps"])
    return {"operation": "integrate_decay", "parameters": parameters,
            "policy": {"execution": "sandbox", "data_access": "synthetic"}}


def decay_result(result):
    return [{"label": label, "value": result[key], "unit": "synthetic units"}
            for label, key in (("Integral", "integral"), ("Analytical reference", "analytic_integral"),
                               ("Absolute difference", "absolute_error"))]


DECAY = Preset("integrate_decay", "Synthetic decay integral",
               "Composite trapezoid integration of exp(−rate × x) from zero to the upper limit. No physical units are assigned.",
               ({"name": "rate", "label": "Decay rate", "default": 1.25, "min": 0, "max": 1000},
                {"name": "upper", "label": "Upper limit (> 0)", "default": 4, "max": 1000},
                {"name": "steps", "label": "Intervals", "default": 10000, "min": 2, "max": 10000000, "integer": True}),
               decay_spec, decay_result,
               intent_groups=(("decay", "감쇠"), ("integral", "integrat", "적분")),
               examples=("Integrate the synthetic decay.", "합성 감쇠 함수를 적분해 주세요."))


def registered_spec(operation, resource, parameter):
    def build(parameters):
        fields(parameters, [resource, parameter])
        return {"operation": operation, "parameters": {parameter: parameters[parameter]},
                "inputs": {"resources": {resource: resource_id(parameters[resource])}},
                "policy": {"execution": "sandbox", "data_access": "registered-read-only"}}
    return build


SPHERE_PRESET = Preset(
    SPHERE, "Compare retained FEM and FVM drag",
    "Compare dimensionless drag with the same-boundary Stokes reference for each retained case and method. "
    "Field stride affects preview sampling only. This inspection does not run a solver.",
    ({"name": "field_stride", "label": "Field preview stride", "default": 4, "min": 4, "max": 32, "integer": True},),
    registered_spec(SPHERE, "baseline", "field_stride"), None, "baseline",
    intent_groups=(("FEM", "finite element", "유한요소", "유한 요소"),
                   ("FVM", "finite volume", "유한체적", "유한 체적"),
                   ("drag", "항력", "저항력")),
    examples=("Compare the FEM and FVM drag.", "FEM과 FVM의 항력을 비교해 주세요."))
PLOT_PRESET = Preset(
    PLOT, "Prepare a pressure-versus-time plot script",
    "Generate a Python script using the personal plotting style and the time and pressure columns of one "
    "registered CSV. The sandbox validates the data and returns source for review. No figure is rendered.",
    ({"name": "color_mode", "label": "Personal plotting style", "default": "color", "values": ["color", "monochrome"]},),
    registered_spec(PLOT, "dataset", "color_mode"), None, "dataset",
    intent_groups=(("pressure", "압력"), ("time", "시간"), ("plot", "graph", "그래프", "그림", "도표", "시각화")),
    examples=("Prepare the pressure-versus-time plot script in my style.", "시간에 따른 압력 그래프 코드를 작성해 주세요."))


def task_id(value):
    if type(value) is not str or not re.fullmatch(r"t-[0-9a-f]{32}", value):
        raise InterfaceError("Invalid scientific run reference.")
    return value


def measurement_rows(rows):
    if type(rows) is not list or not 1 <= len(rows) <= 64:
        raise InterfaceError("The preset returned no supported measurement table.")
    for row in rows:
        fields(row, ["label", "value", "unit"])
        bounded(row["label"], 256)
        bounded(row["unit"], 128, blank=True)
        if type(row["value"]) not in (int, float) or not math.isfinite(row["value"]):
            raise InterfaceError("The preset returned an invalid measurement.")
    return rows


class LocalPresets:
    def __init__(self, client, presets=(DECAY,)):
        self.client = client
        self.presets = {preset.operation: preset for preset in presets}

    def _resources(self, preset):
        entry = self.client.registrations.get(preset.operation)
        if not entry or preset.operation not in self.client.allowed_operations:
            return []
        required = entry["manifest"]["resources"][preset.resource_parameter]
        return sorted(key for key, value in self.client.resources.items()
                      if value["kind"] == required["kind"] and set(required["files"]) <= set(value["files"]))

    def capabilities(self):
        available = {c["operation"]: c["status"] for c in self.client.capabilities()}
        result = []
        for p in self.presets.values():
            parameters = list(p.parameters)
            if p.resource_parameter:
                options = self._resources(p)
                field = {"name": p.resource_parameter, "label": "Registered " + p.resource_parameter,
                         "required": True, "values": options}
                if len(options) == 1:
                    field["default"] = options[0]
                parameters.insert(0, field)
            option = {"operation": p.operation, "label": p.label, "help": p.help, "parameters": parameters,
                      "available": available.get(p.operation) == "available"}
            if p.resource_parameter and not option["available"]:
                option["help"] += (" The runner has no registered input for this operation."
                                   if available.get(p.operation) == "unconfigured"
                                   else " This runner has no enabled adapter for this operation.")
            if p.intent_groups:
                option.update(intent_groups=[list(group) for group in p.intent_groups], examples=list(p.examples))
            result.append(option)
        return result

    def run(self, operation, parameters):
        preset = self.presets.get(operation)
        if preset is None:
            raise InterfaceError("This preset is unavailable on the selected runner.")
        return self.client.submit(preset.specification(parameters))

    def status(self, reference):
        return self.client.status(task_id(reference))["state"]

    def receive(self, reference):
        result = self.client.result(task_id(reference))
        if result["state"] != "succeeded" or result["task_id"] != reference:
            raise InterfaceError("There is no successful scientific result for this run.")
        operation = result["provenance"]["operation"]
        preset = self.presets.get(operation)
        if preset is None:
            raise InterfaceError("The preset used by this run is no longer configured.")
        if preset.resource_parameter:
            selection = required_resource(result)
            if selection not in self._resources(preset):
                raise InterfaceError("The input for this run is no longer available to this principal.")
            view = {"label": preset.label, "reference": reference, "operation": operation,
                    "adapter_sha256": result["provenance"]["adapter_source_sha256"],
                    **result_view(self.client, result, selection)}
            validate_special_result(view)
            return view
        return {"kind": "measurement", "label": preset.label, "reference": reference, "operation": operation,
                "parameters": result["provenance"]["parameters"], "rows": measurement_rows(preset.measurements(result["result"]))}


def local_decay(root):
    from wb_interactive import LocalClient
    return LocalPresets(LocalClient(root, allowed_operations=("integrate_decay",)))


def configured_presets(root, config):
    """Bind explicitly selected operations and resource IDs from private operator configuration."""
    from wb_interactive import LocalClient

    fields(config, ["operations", "resources"])
    choices = {"integrate_decay": DECAY, SPHERE: SPHERE_PRESET, PLOT: PLOT_PRESET}
    operations = config["operations"]
    if (type(operations) is not list or any(type(op) is not str or op not in choices for op in operations)
            or len(set(operations)) != len(operations)):
        raise InterfaceError("The science configuration must select from the supported operations.")
    adapters = []
    admitted = list(operations)
    if SPHERE in operations:
        try:
            from wb_scientific_adapters import PorousSphereReferenceAdapter
        except ImportError:
            admitted.remove(SPHERE)
        else:
            adapters.append(PorousSphereReferenceAdapter)
    if PLOT in operations:
        try:
            from wb_scientific_plotting import generate_code
            from wb_scientific_io.csv_table import read_csv
            from wb_plot_styles import style_context
        except ImportError:
            admitted.remove(PLOT)
        else:
            adapters.append(PressurePlotScript)
    client = LocalClient(root, allowed_operations=admitted, adapters=adapters, resources=config["resources"])
    return LocalPresets(client, [choices[op] for op in operations])


def load_configured_presets(root, config_path):
    """Read the sandbox operator's file; this path is never a Notebook input."""
    from wb_interactive.storage import no_links, read_regular
    data = read_regular(no_links(Path(config_path).absolute()), 128 * 1024, unavailable="configuration_unavailable")
    return configured_presets(root, strict_json(data.decode("utf-8")))


class RemotePresets:
    """Use a separate, operator-configured forced-command SSH account for science."""
    def __init__(self, transport):
        self.transport = transport

    def _call(self, operation, args):
        identity = str(uuid4())
        wire = encode({"schema": "wb.jupyter.preset.v1", "id": identity, "operation": operation, "arguments": args})
        bounded(wire, 16384)
        raw = self.transport.exchange(wire.encode())
        if not isinstance(raw, bytes) or len(raw) > 65536:
            raise InterfaceError("The scientific endpoint returned an invalid response.")
        value = strict_json(raw.decode("utf-8"))
        if type(value) is not dict or value.get("id") != identity or value.get("schema") != "wb.jupyter.preset.v1":
            raise InterfaceError("The scientific endpoint did not acknowledge this request.")
        if "error" in value:
            raise InterfaceError("The scientific endpoint refused this operation. Check parameters and availability.")
        fields(value, ["schema", "id", "result"])
        return value["result"]

    def capabilities(self):
        return self._call("presets", {})

    def run(self, operation, parameters):
        return task_id(self._call("run", {"operation": operation, "parameters": parameters}))

    def status(self, reference):
        value = self._call("status", {"reference": task_id(reference)})
        if value not in ("queued", "running", "succeeded", "cancelled", "failed"):
            raise InterfaceError("The scientific endpoint returned an unknown state.")
        return value

    def receive(self, reference):
        v = self._call("result", {"reference": task_id(reference)})
        if type(v) is not dict or v.get("reference") != reference:
            raise InterfaceError("The scientific result belongs to a different run.")
        bounded(v.get("label"), 256)
        if v.get("kind") == "measurement":
            fields(v, ["kind", "label", "reference", "operation", "parameters", "rows"])
            measurement_rows(v["rows"])
        else:
            validate_special_result(v)
        return v


def endpoint(raw, runner):
    reply = {"schema": "wb.jupyter.preset.v1", "id": None}
    try:
        if len(raw) > 16384:
            raise InterfaceError("Too large.")
        v = strict_json(raw.decode())
        fields(v, ["schema", "id", "operation", "arguments"])
        reply["id"] = uuid_text(v["id"])
        if v["schema"] != reply["schema"]:
            raise InterfaceError("Invalid protocol.")
        op, args = v["operation"], v["arguments"]
        if op == "presets":
            fields(args, [])
            result = runner.capabilities()
        elif op == "run":
            fields(args, ["operation", "parameters"])
            result = runner.run(args["operation"], args["parameters"])
        elif op in ("status", "result"):
            fields(args, ["reference"])
            method = runner.status if op == "status" else runner.receive
            result = method(task_id(args["reference"]))
        else:
            raise InterfaceError("Unknown operation.")
        reply["result"] = result
    except Exception:
        reply["error"] = "operation_refused"
    return encode(reply).encode()


def main():
    parser = argparse.ArgumentParser(description="Restricted single-principal sandbox science endpoint")
    parser.add_argument("--root", required=True, help="Private task store fixed by the operator")
    parser.add_argument("--config", help="Private sandbox science operation/resource configuration")
    args = parser.parse_args()
    runner = load_configured_presets(args.root, args.config) if args.config else local_decay(args.root)
    sys.stdout.buffer.write(endpoint(sys.stdin.buffer.read(16385), runner))
