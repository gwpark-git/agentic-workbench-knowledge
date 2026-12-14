"""Verify standalone operator settings using synthetic catalogs and policies."""
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from uuid import uuid4

from traitlets.config import Config
from wb_client import ClientError
from wb_jupyter.authority import DedicatedTokenIdentityProvider
from wb_jupyter.bridge import Workbench, sandbox_workbench
from wb_jupyter.capacity import ADMIN_HTTP_LIMIT, LEGACY
from wb_jupyter.context import CatalogSection, ContextGrants, catalog_guides, template_routes
from wb_jupyter.editing import InterfaceError, digest


EXAMPLE = Path(__file__).resolve().parents[2] / "notebook" / "examples" / "jupyter_server_config.py"
PROFILE = "synthetic"
THREAD = "018f0000-0000-7000-8000-000000000001"
SESSION = "018f0000-0000-7000-8000-000000000002"


class OperatorConfig(unittest.TestCase):
    def setUp(self):
        fixture = TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.base = Path(fixture.name).resolve()
        self.workspace = self.base / "sandbox"
        self.checkout = self.workspace / "reviewed" / "separate-templates"
        self.catalog_path = "metadata/catalog.json"
        self.catalog = self.checkout / self.catalog_path
        self.catalog.parent.mkdir(parents=True)
        self.rows = [
            {"id": "sample", "path": "sample", "entry": "README.md", "version": "1.0"},
            {"id": "unselected", "path": "sample/unselected", "entry": "README.md"},
        ]
        self.write_catalog()
        source = self.checkout / "sample" / "guide.org"
        source.parent.mkdir()
        text = "* Method\nReview the synthetic example.\n* Other\nPrivate annotation.\n"
        source.write_text(text, encoding="utf-8")
        self.section = CatalogSection("sample/guide.org", "Method", digest(text))
        self.selection = {"allowed_ids": ("sample",), "catalog_path": self.catalog_path}

    def write_catalog(self):
        body = json.dumps({"schema": "wb.templates.catalog.v1", "name": "Synthetic catalog",
                           "version": "1.0", "templates": self.rows})
        self.catalog.write_text(body, encoding="utf-8")
        self.catalog_pin = digest(body)

    def routes(self, **overrides):
        selection = {**self.selection, "workspace_root": self.workspace, **overrides}
        return template_routes(self.checkout, self.catalog_pin, **selection)

    def test_selects_lookup_paths_relative_to_actual_workspace(self):
        self.assertEqual(self.routes(), ("reviewed/separate-templates/sample/README.md",))
        self.assertEqual(self.routes(workspace_root=self.checkout), ("sample/README.md",))
        self.assertFalse((self.checkout / "sample" / "README.md").exists())
        self.assertEqual(self.routes(allowed_ids=(), catalog_path="unused.json"), ())
        for selection in (("missing",), ("sample", "sample"), ("/sample",)):
            with self.subTest(selection=selection), self.assertRaises(InterfaceError):
                self.routes(allowed_ids=selection)
        with self.assertRaisesRegex(InterfaceError, "inside the connected workspace"):
            self.routes(workspace_root=self.base / "other-workspace")

    def test_rejects_unsafe_paths_and_catalog_changes(self):
        for entry in ("../private", "/absolute/README", "line\nbreak", "line\u0085break", "back\\slash",
                      "external_references/README", "./alias", "~/private", "C:/outside"):
            with self.subTest(entry=entry):
                self.rows[0]["entry"] = entry
                self.write_catalog()
                with self.assertRaises(InterfaceError):
                    self.routes()
        with self.assertRaises(InterfaceError):
            self.routes(catalog_path="../catalog.json")
        symlink = self.checkout / "alias.json"
        symlink.symlink_to(self.catalog)
        with self.assertRaisesRegex(InterfaceError, "unavailable"):
            self.routes(catalog_path="alias.json")
        self.catalog.write_text("stale", encoding="utf-8")
        with self.assertRaisesRegex(InterfaceError, "edition changed"):
            self.routes()

    def test_sections_are_pinned_to_the_most_specific_admitted_owner(self):
        guide, = catalog_guides(self.checkout, "templates", self.catalog_pin, (self.section,), **self.selection)
        self.assertEqual(guide.read(), "* Method\nReview the synthetic example.\n")
        nested = CatalogSection("sample/unselected/guide.org", "Method", self.section.sha256)
        with self.assertRaisesRegex(InterfaceError, "outside the admitted template IDs"):
            catalog_guides(self.checkout, "templates", self.catalog_pin, (nested,), **self.selection)
        guide.path.write_text("* Method\nChanged scope.\n", encoding="utf-8")
        with self.assertRaisesRegex(InterfaceError, "edition changed"):
            guide.read()

    def test_bridge_rechecks_catalog_pin_between_preparation_and_sending(self):
        class ConnectedSession:
            profile, thread_id, session_id = PROFILE, THREAD, SESSION

            def submit(self, message, *, context, resume):
                sent.append((message, context))
                return SimpleNamespace(handle="test-handle")

        calls = 0
        sent = []
        change_on_call = None

        def context_for(session):
            nonlocal calls
            calls += 1
            if calls == change_on_call:
                self.catalog.write_text("stale", encoding="utf-8")
            return ContextGrants((session.profile, session.thread_id, session.session_id), template_routes=self.routes())

        workbench = Workbench(SimpleNamespace(attach=lambda profile, thread: ConnectedSession()), context_for=context_for)
        connection = workbench.dispatch("connect", {"epoch": workbench.epoch, "profile": PROFILE, "thread": THREAD})
        expected, = self.routes()
        self.assertEqual(connection["resources"]["template_routes"], [expected])

        def send():
            return workbench.dispatch("send", {"epoch": workbench.epoch, "action": str(uuid4()), "issued": time.time(),
                                               "payload": {"kind": "ask", "connection": connection["connection"],
                                                           "instruction": "Explain the example.", "template": "auto"}})

        self.assertEqual(send()["state"], "queued")
        self.assertIn(expected, sent[0][1][0])
        self.assertNotIn(str(self.workspace), sent[0][1][0])
        self.assertNotIn("unselected", sent[0][1][0])
        # Insert a change on the final grant refresh of a new request.
        change_on_call = calls + 2
        refused = send()
        self.assertEqual(refused["state"], "refused")
        self.assertIn("edition changed", refused["message"])
        self.assertEqual(len(sent), 1)

    def make_policy(self, role=None):
        path = self.base / "endpoint.json"
        value = {"schema": "wb.python.endpoint-policy.v1", "principal": "synthetic-operator",
                 "operations": ["session.attach"], "profiles": [PROFILE], "threads": {},
                 "workspace": str(self.workspace), "caller_thread": THREAD,
                 "profile_helper": {"path": str(self.base / "helper"), "sha256": "0" * 64},
                 "native_socket": str(self.base / "socket"), "receipt_root": str(self.base / "receipts")}
        if role:
            value["schema"] = "wb.python.endpoint-policy.v2"
            value["capacity"] = {"role": role}
        path.write_text(json.dumps(value), encoding="utf-8")
        path.chmod(0o600)
        return path

    def test_example_stays_disconnected_and_local_policy_fails_closed(self):
        self.assertNotIn("workbench_for_user", runpy.run_path(str(EXAMPLE)))
        path = self.make_policy()
        config = Config({"ServerApp": {"tornado_settings": {"existing_key": "existing_setting"}}})
        example = EXAMPLE.read_text(encoding="utf-8").replace("POLICY_PATH = None", f"POLICY_PATH = {str(path)!r}")
        example = example.replace("JUPYTER_USER = None", 'JUPYTER_USER = "user-synthetic"')
        example = example.replace("WORKBENCH_PRINCIPAL = None", 'WORKBENCH_PRINCIPAL = "synthetic-operator"')
        exec(compile(example, str(EXAMPLE), "exec"), {"get_config": lambda: config})
        self.assertIs(config.ServerApp.identity_provider_class, DedicatedTokenIdentityProvider)
        self.assertEqual(config.DedicatedTokenIdentityProvider.user_id, "user-synthetic")
        self.assertEqual(config.ServerApp.tornado_settings["existing_key"], "existing_setting")
        factory = config.ServerApp.tornado_settings["wb_jupyter_factory"]
        self.assertIsNone(factory("other-principal").client)
        workbench = factory("user-synthetic")
        self.assertFalse(workbench.native_tasks)
        self.assertIsNone(workbench.account)
        with self.assertRaisesRegex(InterfaceError, "different principal"):
            sandbox_workbench(path, expected_principal="wrong-operator")
        with self.assertRaises(ClientError) as denied:
            workbench.client.attach(PROFILE, THREAD)
        self.assertEqual(denied.exception.code, "thread_not_authorized")
        original_policy = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**original_policy, "principal": "other-operator"}), encoding="utf-8")
        with self.assertRaisesRegex(InterfaceError, "different principal"):
            workbench.options()
        path.unlink()
        with self.assertRaisesRegex(InterfaceError, "policy is unavailable"):
            workbench.dispatch("options", {})
        with self.assertRaises(ClientError) as revoked:
            workbench.client.attach(PROFILE, THREAD)
        self.assertEqual(revoked.exception.code, "policy_unavailable")

    def test_expanded_capacity_maps_the_policy_role_without_workspace_access(self):
        for role, http_limit in (("Ordinary", LEGACY.http_body_bytes), ("Admin", ADMIN_HTTP_LIMIT)):
            with self.subTest(role=role):
                path = self.make_policy(role)
                self.assertIsNone(sandbox_workbench(path).account)
                with self.assertRaises(InterfaceError):
                    sandbox_workbench(path, authenticated_user="user-synthetic")
                workbench = sandbox_workbench(path, expected_principal="synthetic-operator",
                                              authenticated_user="user-synthetic")
                self.assertEqual(workbench.account, {"user_id": "user-synthetic", "role": role})
                self.assertEqual(workbench.body_limit, http_limit)
                self.assertFalse(workbench.native_tasks)
                self.assertFalse(workbench.can_register_destination)
                quote = {key: 1 for key in ("message_bytes", "fragment_bytes", "fragment_count",
                                           "logical_request_bytes", "attachment_bytes", "logical_result_bytes",
                                           "returned_source_bytes")}
                quote["role"] = role
                session = SimpleNamespace(profile=PROFILE, thread_id=THREAD, session_id=SESSION,
                                          capacity=lambda: quote)
                workbench.client = SimpleNamespace(attach=lambda profile, thread: session)
                data = {"epoch": workbench.epoch, "profile": PROFILE, "thread": THREAD}
                result = workbench.dispatch("connect", data)
                self.assertTrue(result["capacity"]["expanded"])
                self.assertEqual(result["capacity"]["role"], role)
                quote["role"] = "Ordinary" if role == "Admin" else "Admin"
                with self.assertRaisesRegex(InterfaceError, "policy identities differ"):
                    workbench.dispatch("connect", data)
                self.make_policy(quote["role"])
                with self.assertRaisesRegex(InterfaceError, "capacity role changed"):
                    workbench.options()
