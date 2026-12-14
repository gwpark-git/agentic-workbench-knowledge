"""Disposable registered inputs exercise the fixed worker and the Notebook result contract."""
import ast
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from wb_jupyter.bridge import Workbench
from wb_jupyter.editing import InterfaceError
from wb_jupyter.presets import RemotePresets, configured_presets, endpoint
from wb_jupyter.science import CSV_KIND, PLOT, SPHERE, validate_special_result


class ResearchPresets(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.root = Path(private.name)
        self.tasks = self.root / "tasks"

    def runner(self, op, resources):
        try:
            if op == PLOT:
                from wb_scientific_plotting import generate_code
                from wb_plot_styles import style_context
                from wb_scientific_io.csv_table import read_csv
            else:
                from wb_scientific_adapters import PorousSphereReferenceAdapter
        except ImportError:
            self.skipTest("The optional sandbox scientific owner is unavailable")
        local = configured_presets(self.tasks, {"operations": [op], "resources": resources})
        self.assertTrue(local.capabilities()[0]["available"])
        self.addCleanup(self.reap_workers, local)
        return local

    def reap_workers(self, local):
        for worker in list(local.client._processes.values()):
            worker.wait(timeout=10)

    def remote(self, runner):
        class Pipe:
            def exchange(self, raw):
                return endpoint(raw, runner)
        return RemotePresets(Pipe())

    def finish(self, runner, reference):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            state = runner.status(reference)
            if state not in ("queued", "running"):
                self.assertEqual(state, "succeeded")
                return runner.receive(reference)
            time.sleep(.025)
        self.fail("Scientific worker did not report a terminal result")

    def csv_resource(self):
        path = self.root / "data.csv"
        path.write_text("time,pressure,lab_note\n0,5,unshared-marker\n1,6,unshared-marker\n")
        return {"kind": CSV_KIND, "root": str(self.root), "files": ["data.csv"],
                "sha256": {"data.csv": hashlib.sha256(path.read_bytes()).hexdigest()}}

    def test_registered_csv_remote_run_and_inert_script(self):
        local = self.runner(PLOT, {"sample": self.csv_resource()})
        runner = self.remote(local)
        form = runner.capabilities()[0]
        self.assertEqual(form["parameters"][0]["default"], "sample")
        reference = runner.run(PLOT, {"dataset": "sample", "color_mode": "monochrome"})
        view = self.finish(runner, reference)
        self.assertEqual(set(local.client.result(reference)["provenance"]["resource_sha256"]), {"sample:data.csv"})
        self.assertEqual((view["kind"], view["reference"], view["dataset"], view["x"], view["y"]),
                         ("plot_script", reference, "sample", "time", "pressure"))
        self.assertFalse(view["executed"])
        ast.parse(view["source"])
        self.assertIn("color_mode='monochrome'", view["source"])
        self.assertIn("columns=['time', 'pressure']", view["source"])
        self.assertNotIn(str(self.root), json.dumps(view))
        self.assertNotIn("unshared-marker", json.dumps(view))
        self.assertEqual(list(self.root.rglob("*.png")), [])
        self.assertEqual(list(self.root.rglob("plot.py")), [])
        self.assertEqual(len(list(self.tasks.glob("t-*"))), 1)

    def test_exact_generation_entry_point_and_no_execution(self):
        try:
            import wb_scientific_plotting as owner
            from wb_scientific_io.csv_table import read_csv
        except ImportError:
            self.skipTest("The plotting owner is unavailable")
        from wb_jupyter.science import PressurePlotScript
        from wb_interactive.adapters import AdapterContext, normalize_resources
        context = AdapterContext({"dataset": "sample"}, normalize_resources({"sample": self.csv_resource()}), lambda _: None)
        with patch.object(owner, "generate_code", wraps=owner.generate_code) as generate, \
                patch.object(owner, "write_code", side_effect=AssertionError), \
                patch.object(owner, "execute_script", side_effect=AssertionError):
            _, artifacts = PressurePlotScript().execute({"color_mode": "color"}, context)
        generate.assert_called_once()
        self.assertFalse(generate.call_args.args[1].exists())
        self.assertEqual(set(context.reads), {"sample:data.csv"})
        self.assertEqual(artifacts[0][0:2], ("plot_script", "text/x-python"))

    def test_select_one_resource_and_recheck_grants(self):
        resource = self.csv_resource()
        local = self.runner(PLOT, {"first": resource, "second": resource})
        choice = local.capabilities()[0]["parameters"][0]
        self.assertEqual(choice["values"], ["first", "second"])
        self.assertNotIn("default", choice)
        remote = self.remote(local)
        for invalid in ({}, {"dataset": "/host/data.csv"}, {"dataset": "absent"},
                        {"dataset": "first", "path": str(self.root)}):
            with self.subTest(invalid=invalid), self.assertRaises(InterfaceError):
                remote.run(PLOT, {"color_mode": "color", **invalid})
        del local.client.resources["first"]
        with self.assertRaises(InterfaceError):
            remote.run(PLOT, {"color_mode": "color", "dataset": "first"})
        disabled = configured_presets(self.tasks, {"operations": [], "resources": {"second": resource}})
        self.assertEqual(disabled.capabilities(), [])
        with self.assertRaises(InterfaceError):
            disabled.run(PLOT, {"color_mode": "color", "dataset": "second"})
        self.assertEqual(list(self.tasks.glob("t-*")), [])

    def test_operator_config_only_reaches_cli_and_unbound_owner_admits_no_task(self):
        config = {"operations": [PLOT], "resources": {"sample": self.csv_resource()}}
        path = self.root / "private-config.json"
        path.write_text(json.dumps(config))
        wire = {"schema": "wb.jupyter.preset.v1", "id": str(uuid4()), "operation": "presets", "arguments": {}}
        result = subprocess.run([sys.executable, "-B", "-c", "from wb_jupyter.presets import main; main()",
                                 "--root", str(self.tasks), "--config", str(path)], input=json.dumps(wire),
                                capture_output=True, text=True, check=True, timeout=10)
        value = json.loads(result.stdout)
        self.assertEqual(value["id"], wire["id"])
        option, = value["result"]
        self.assertEqual(option["operation"], PLOT)
        for example in option["examples"]:
            self.assertTrue(all(any(alias.lower() in example.lower() for alias in group)
                                for group in option["intent_groups"]))
        self.assertNotIn(str(self.root), result.stdout)
        with patch.dict(sys.modules, {"wb_scientific_plotting": None}):
            runner = configured_presets(self.tasks, config)
            self.assertFalse(runner.capabilities()[0]["available"])
            with self.assertRaises(InterfaceError):
                self.remote(runner).run(PLOT, {"dataset": "sample", "color_mode": "color"})
        self.assertEqual(list(self.tasks.glob("t-*")), [])

    def sphere_fixture(self):
        try:
            import numpy as np
            from wb_scientific_adapters import porous
        except ImportError:
            self.skipTest("The sphere owner is unavailable")
        members = porous.POROUS_MEMBERS
        for member in members:
            (self.root / member).parent.mkdir(parents=True, exist_ok=True)
        fem = {"case": "finite uniform sphere", "method": "FEM", "xi": .2, "R_over_a": 10, "omega": .92,
               "same_BC_Stokes_reference": .92012, "relative_discrepancy_percent": -.013, "mesh_cells": 8,
               "interface_h_over_a": .05, "Re_D": 0, "raw_U": 1, "automatic_solver_converged": None,
               "actual_final_iteration": None}
        fvm = {**fem, "method": "FVM", "Re_D": .0002, "omega": .922, "relative_discrepancy_percent": .204,
               "automatic_solver_converged": False, "actual_final_iteration": 14000}
        (self.root / "comparison.json").write_text(json.dumps({"cases": [fem, fvm]}))
        points = np.ones((4, 4))
        np.savez(self.root / porous.FEM_FIELD, r=points, z=points, ur=points, uz=points)
        (self.root / porous.FEM_META).write_text(json.dumps({"model": "uniform_brinkman_sphere",
            "outer_velocity": "uniform e_z", "xi": .2, "R": 10, "Re": 0}))
        np.savez(self.root / porous.FVM_MESH, centers=np.ones((4, 3)), volumes=np.ones(4))
        (self.root / porous.FVM_META).write_text(json.dumps({"xi": .2, "R": 10, "Re_D": .0002, "U": .0001}))
        (self.root / porous.FVM_VELOCITY).write_text("internalField nonuniform List<vector> 4 (" + "(0 0 0.0001) " * 4 + ");")
        fem_cols = "case model outer_velocity xi R h_interface cells Re drag_over_6pi finite_domain_reference relative_discrepancy_from_finite_reference traction_force_relative_mismatch linear_residual_norm"
        fvm_cols = "name case_class xi R h cells U Re_D final_iteration omega finite_domain_reference relative_error_finite_reference solver_converged max_Uphi_over_U"
        for member, cols in ((porous.FEM_TABLE, fem_cols), (porous.FVM_TABLE, fvm_cols)):
            with (self.root / member).open("w", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=cols.split())
                writer.writeheader()
                writer.writerow({key: "false" if key == "solver_converged" else "1" for key in writer.fieldnames})
        return {"kind": "porous-fixed-sphere-reference", "root": str(self.root), "files": members}, [fem, fvm]

    def test_retained_drag_through_workbench_without_agent(self):
        resource, expected_rows = self.sphere_fixture()
        local = self.runner(SPHERE, {"retained": resource})
        remote = self.remote(local)
        wb = Workbench(runner=remote)
        args = {"kind": "preset", "operation": SPHERE, "parameters": {"baseline": "retained", "field_stride": 4}}
        action = {"epoch": wb.epoch, "action": str(uuid4()), "issued": time.time(), "payload": args}
        ack = wb.dispatch("send", action)
        self.assertEqual(wb.dispatch("send", action)["reference"], ack["reference"])
        self.finish(remote, ack["reference"])
        view = wb.dispatch("receive", {"epoch": wb.epoch, "ticket": ack["ticket"]})
        self.assertEqual(view["kind"], "comparison")
        self.assertEqual(view["scalar_comparison"], expected_rows)
        self.assertIs(view["inspection_only"], True)
        self.assertIs(view["new_solver_run"], False)
        self.assertIn("nonmonotone", " ".join(view["limitations"]))
        self.assertEqual(view["baseline"], "retained")
        self.assertEqual(len(list(self.tasks.glob("t-*"))), 1)
        self.assertNotIn(str(self.root), json.dumps(view))
        self.assertEqual(len(local.client.result(ack["reference"])["artifacts"]), 2)
        self.assertNotIn("artifacts", view)
        with self.assertRaises(InterfaceError):
            validate_special_result({**view, "inspection_only": False})
        del local.client.resources["retained"]
        with self.assertRaises(InterfaceError):
            remote.receive(ack["reference"])
