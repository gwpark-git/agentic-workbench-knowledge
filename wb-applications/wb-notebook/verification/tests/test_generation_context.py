"""Cross the real Client wire with fixed scientific context and a controlled peer."""
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from test_magics import THREAD
from test_notebook import NotebookPeer
from wb_client import Client, ClientError
from wb_client.contract import request_sha256
from wb_jupyter import bridge
from wb_jupyter.context import CatalogSection, ContextGrants, OwnerGuide, RoleDisclosure, catalog_guides
from wb_jupyter.editing import InterfaceError, digest


class GenerationContext(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        source = Path(self.temp.name) / "guide.org"
        content = "* Preliminaries\nUNSHARED-SECTION\n* Sampling frequency\nUse the calibrated interval.\n* End\nPRIVATE-ANNOTATION\n"
        source.write_text(content)
        self.guide = OwnerGuide("probe", "Probe sampling", "2.0", "Sampling frequency",
                                source, digest(content), ("calibrated interval", "sampling frequency"))
        self.role = RoleDisclosure("Timing reviewer", "instance 7", "Review measured clocks.", "Preserve time units.")
        self.peer = NotebookPeer()
        self.calls = 0

        def lookup(session):
            self.calls += 1
            return ContextGrants((session.profile, session.thread_id, session.session_id), (self.guide,), self.role)

        self.wb = bridge.Workbench(Client(self.peer), context_for=lookup)
        result = self.call("connect", profile="selected", thread=THREAD)
        self.connection = result["connection"]
        self.assertIn({"id": "probe", "label": "Probe sampling"}, result["templates"])
        self.assertNotIn({"id": "probe", "label": "Probe sampling"}, self.wb.options()["templates"])

    def call(self, operation, **kwargs):
        return self.wb.dispatch(operation, {"epoch": self.wb.epoch, **kwargs})

    def action(self, mode="deep", text="Use the calibrated interval for this histogram.", **kwargs):
        source = "# Synthetic plotting request\n"
        return dict(action=str(uuid4()), issued=time.time(), payload={
            "kind": "generate", "connection": self.connection, "mode": mode, "instruction": text,
            "cell": {"source": source, "base_sha256": digest(source), "notebook_ref": str(uuid4()),
                     "cell_id": "sample", "cell_type": "code"}, **kwargs})

    def test_sandbox_catalog_routing_and_scientific_quick_precedence(self):
        from wb_jupyter.context import template_routes
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = json.dumps({"schema": "wb.templates.catalog.v1", "templates": [
                {"id": "probe", "path": "probe", "entry": "README.md"}]})
            (root / "templates.json").write_text(catalog)
            routes = template_routes(root, digest(catalog))
            with self.assertRaises(InterfaceError):
                template_routes(root, "0" * 64)
        self.wb.context_for = lambda session: ContextGrants(
            (session.profile, session.thread_id, session.session_id), (self.guide,), template_routes=routes)
        ack = self.call("send", **self.action(mode="quick"))
        self.assertEqual([r["id"] for r in ack["references"]], ["probe"])
        self.assertIn("wb-templates/probe/README.md", self.peer.last["context"][-1])
        self.assertNotIn(str(root), str(self.peer.last))
        ack = self.call("send", **self.action(template="none"))
        self.assertEqual(ack["preparation"]["template_route_count"], 0)
        self.assertNotIn("probe/README.md", str(self.peer.last))

    def test_project_lookup_is_exact_and_is_withheld_on_opt_out(self):
        from wb_jupyter.context import prepare
        from wb_jupyter.editing import cell_access_instruction
        route = "guides/Method.org"
        grants = ContextGrants(("selected", THREAD, THREAD), guides=(self.guide,), project_routes=(route,))
        self.assertEqual(grants.resources()["project_documents"], [route])
        payload = {"instruction": "Explain the calibrated interval."}
        fragments, receipts, metrics = prepare(grants, payload)
        self.assertEqual(metrics["project_route_count"], 1)
        self.assertEqual(metrics["template_route_count"], 0)
        self.assertEqual([r["id"] for r in receipts], ["probe"])
        self.assertIn(route, fragments[-1])
        self.assertNotIn(str(self.guide.path), str(fragments))
        instruction = cell_access_instruction(0, metrics["project_route_count"])
        self.assertIn("exact server-admitted project documents", instruction)
        self.assertNotIn("wb-templates", instruction)
        for choice in (dict(payload, template="none"), {"instruction": "No templates please."}):
            fragments, _, metrics = prepare(grants, choice)
            self.assertEqual(metrics["project_route_count"], 0)
            self.assertNotIn(route, str(fragments))

    def test_scientific_evidence_precedence_and_negative_method(self):
        from wb_jupyter.context import prepare
        unrelated = replace(self.guide, id="channel", terms=("inlet velocity",),
                            keywords=("and", "the", "pressure", "discretization"))
        method = replace(self.guide, id="particle-method", terms=("monte carlo", "brownian dynamics"))
        measured = replace(self.guide, id="dest-table", terms=("measured curve",))
        grants = ContextGrants(("profile", THREAD, THREAD), (unrelated, method, measured),
                               destination_guides=("dest-table",))

        def ids(instruction, **kwargs):
            payload = {"instruction": instruction, "mode": "quick", **kwargs}
            return [r["id"] for r in prepare(grants, payload)[1]]

        self.assertEqual(ids("Review pressure discretization for Monte Carlo samples."), ["particle-method"])
        self.assertEqual(ids("Choose the pressure and the labels."), [])
        self.assertEqual(ids("Show the inlet velocity without using Brownian dynamics."), ["channel"])
        self.assertEqual(ids("Avoid Monte Carlo. Explain Brownian dynamics."), ["particle-method"])
        self.assertEqual(ids("Omit Monte Carlo.", cell={"source": "Brownian dynamics"}), [])
        self.assertEqual(ids("Plot a measured curve from Monte Carlo."), ["dest-table"])
        self.assertEqual(ids("Use the Monte Carlo sampler.", template="none"), [])

    def test_scoped_owner_and_role_provenance_match_wire(self):
        action = self.action(template="probe")
        ack = self.call("send", **action)
        self.assertEqual(ack["request_sha256"], request_sha256(self.peer.last))
        self.assertEqual(ack["references"][0]["id"], "probe")
        self.assertEqual(ack["references"][0]["sha256"], digest("* Sampling frequency\nUse the calibrated interval.\n"))
        self.assertEqual(ack["reference_delivery"], "supplied")
        self.assertIn("Same session model", ack["routing"])
        self.assertEqual(set(self.peer.last), {"context", "message"})
        wire = json.dumps(self.peer.last)
        for allowed in ("Review measured clocks.", "Use the calibrated interval.", "Preserve time units."):
            self.assertIn(allowed, wire)
        for forbidden in ("UNSHARED-SECTION", "PRIVATE-ANNOTATION", str(self.guide.path)):
            self.assertNotIn(forbidden, wire)
        self.assertEqual(self.call("send", **action), ack)
        action["payload"]["mode"] = "quick"
        with self.assertRaises(InterfaceError):
            self.call("send", **action)
        self.assertEqual(self.peer.count, 1)

    def test_automatic_quick_deep_none_and_exclusion(self):
        for mode, expected in (("quick", 1), ("deep", 2)):
            with self.subTest(mode=mode):
                ack = self.call("send", **self.action(mode=mode))
                self.assertEqual(len(ack["references"]), expected)
                self.assertEqual(ack["preparation"]["reference_reads"], expected)
        ack = self.call("send", **self.action(template="none"))
        self.assertFalse(ack["references"])
        self.assertIn("do not apply optional", " ".join(self.peer.last["context"]))
        self.assertIn("Preserve time units.", " ".join(self.peer.last["context"]))
        a = self.action(text="Do not use wb-plot-style; draw a histogram.")
        self.assertFalse(self.call("send", **a)["references"])
        a["action"] = str(uuid4())
        a["payload"]["template"] = "plot-styles"
        self.assertEqual(self.call("send", **a)["state"], "refused")
        self.assertEqual(self.peer.count, 4)

    def test_principal_style_override_and_source_only_generation(self):
        lookup = self.wb.context_for
        self.wb.context_for = lambda s: replace(lookup(s), preferred_style="wb-style")
        ack = self.call("send", **self.action(text="Make a histogram based on Y.", mode="quick"))
        self.assertEqual([x["id"] for x in ack["references"]], ["wb-style"])
        action = self.action(text="Use my usual plotting style.", template="none")
        ack = self.call("send", **action)
        self.assertEqual(ack["references"], [])
        edit = json.loads(self.peer.last["context"][0])
        self.assertEqual(edit["source"], action["payload"]["cell"]["source"])
        self.assertFalse(any("Owner guide:" in fragment for fragment in self.peer.last["context"]))
        self.assertNotIn("wb-style", self.peer.last["context"][0])
        self.assertNotIn("mode", edit)

    def test_wrong_grant_and_stale_required_edition_are_refused_pre_submit(self):
        self.guide.path.write_text("* Sampling frequency\nPrivate changed text\n")
        response = self.call("send", **self.action(template="probe"))
        self.assertEqual(response["state"], "refused")
        self.assertIn("edition changed", response["message"])
        original = self.wb.context_for
        self.wb.context_for = lambda s: replace(original(s), destination=("Another", "Thread", "Session"))
        self.assertEqual(self.call("send", **self.action())["state"], "refused")
        self.assertNotIn("Private changed text", str(self.peer.calls))
        self.assertEqual(self.peer.count, 0)

    def test_new_catalog_sibling_discovered_from_purpose_and_filtered_by_section_grant(self):
        root = Path(self.temp.name)
        child = root / "experimental-probe"
        child.mkdir()
        (child / "manual.org").write_text("* Alignment\nCheck the silicon Raman peak.\n")
        catalog = {"schema": "wb.applications.catalog.v1", "applications": [
            {"id": "probe-lab", "name": "Probe laboratory", "role": "Silicon Raman calibration",
             "path": child.name},
            {"id": "unshared", "path": "unshared", "role": "Hidden sibling metadata"}]}
        catalog_text = json.dumps(catalog)
        (root / "applications.json").write_text(catalog_text)
        grant = CatalogSection("experimental-probe/manual.org", "Alignment",
                               digest((child / "manual.org").read_text()))
        guides = catalog_guides(root, "applications", digest(catalog_text), (grant,))
        self.wb.context_for = lambda s: ContextGrants((s.profile, s.thread_id, s.session_id), guides)
        a = self.action(text="Explain silicon Raman calibration.")
        a["payload"].pop("mode")
        a["payload"].pop("cell")
        a["payload"].update(kind="ask", template="auto")
        ack = self.call("send", **a)
        self.assertEqual([x["id"] for x in ack["references"]], ["probe-lab"])
        self.assertIn("Check the silicon Raman peak.", self.peer.last["context"][0])
        self.assertNotIn("Hidden sibling metadata", str(self.peer.calls))
        self.wb.context_for = None
        a["action"] = str(uuid4())
        ack = self.call("send", **a)
        self.assertFalse(ack["references"])
        self.assertEqual(self.peer.last["context"], [])
        self.assertEqual(ack["role"], "Agent role unavailable")
        with self.assertRaises(InterfaceError):
            catalog_guides(root, "applications", "0" * 64, (grant,))

    def test_reservation_replay_concurrent_status_and_revocation(self):
        previous = self.call("send", **self.action(template="none"))
        a = self.action(template="probe")
        entered, release = Event(), Event()
        original = bridge.prepare

        def slow(grants, payload):
            result = original(grants, payload)
            entered.set()
            if not release.wait(5):
                raise RuntimeError("Test did not release discovery.")
            return result

        with patch.object(bridge, "prepare", slow), ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.call, "send", **a)
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.call("send", **a)["state"], "preparing")
                self.assertEqual(self.call("status", ticket=previous["ticket"])["state"], "completed")
                self.role = None
            finally:
                release.set()
            rejected = future.result(5)
        self.assertEqual(rejected["state"], "refused")
        self.assertIn("grant changed", rejected["message"])
        self.assertEqual(rejected["role"], "Agent role unavailable")
        retry = self.call("send", **self.action(template="none"))
        self.assertEqual(retry["role"], "Agent role unavailable")
        self.assertNotIn("Timing reviewer", str(self.peer.last))
        self.assertEqual(self.peer.count, 2)

    def test_uncertain_ack_retains_reference_and_never_resubmits(self):
        a = self.action(template="probe")
        session = self.wb.connections[self.connection]
        error = ClientError("transport_error", "No receipt.", acceptance_unknown=True,
                            request_handle="a" * 64)
        with patch.object(session, "submit", side_effect=error) as submit:
            ack = self.call("send", **a)
            self.assertEqual(ack["state"], "unresolved")
            self.assertEqual(ack["reference"], "a" * 64)
            self.assertEqual(ack["reference_delivery"], "delivery unconfirmed")
            self.assertEqual(ack, self.call("send", **a))
            submit.assert_called_once()
        self.assertEqual(self.call("status", ticket=a["action"])["state"], "unresolved")
