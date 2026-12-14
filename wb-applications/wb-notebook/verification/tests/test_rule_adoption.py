"""Authenticated saved revisions and separate adoption by notebook and editor."""
import hashlib
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from wb_jupyter.editing import InterfaceError
from wb_jupyter.rule_cells import authorize_rules
from wb_python.contracts import encoded
from wb_python.notebook_rules import rule_rows


class RuleAdoption(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cells = [{"id": "method", "source": "Report matched pairs.",
                       "metadata": {"wb": {"rule": {"version": 1, "state": "active"}}}}]
        self.rights = {"read", "write"}
        self.handler = SimpleNamespace(
            current_user=SimpleNamespace(username="editor"),
            authorizer=SimpleNamespace(is_authorized=lambda h, u, action, resource: action in self.rights),
            contents_manager=SimpleNamespace(root_dir=temp.name, get=lambda *a, **k: {"content": {"cells": self.cells}}),
            settings={"wb_rule_state": str(Path(temp.name) / "rules.sqlite")})
        self.app = SimpleNamespace(studies=SimpleNamespace(notebook_path="one.ipynb", rule_paths=["one.ipynb", "two.ipynb"]))

    def origin(self, path="one.ipynb"):
        return dict(path=path, revision=hashlib.sha256(encoded(rule_rows(self.cells))).hexdigest())

    async def call(self, operation, body):
        return await authorize_rules(self.handler, self.app, operation, body)

    async def send(self, origin):
        return await self.call("study", dict(action="submit", notebook_view=origin, data={"notebook": origin}))

    async def test_copied_rules_and_new_editor_require_separate_adoption(self):
        origin = self.origin()
        with self.assertRaisesRegex(InterfaceError, "adopt"):
            await self.send(origin)
        await self.call("rule-adopt", dict(origin, previous=None))
        await self.send(origin)
        with self.assertRaisesRegex(InterfaceError, "adopt"):
            await self.send(self.origin("two.ipynb"))
        self.handler.current_user.username = "reader"
        self.rights.remove("write")
        with self.assertRaisesRegex(InterfaceError, "cannot adopt"):
            await self.call("rule-adopt", dict(origin, previous=None))
        with self.assertRaisesRegex(InterfaceError, "adopt"):
            await self.send(origin)

    async def test_stale_tab_and_changed_or_inaccessible_saved_edition(self):
        old = self.origin()
        await self.call("rule-adopt", dict(old, previous=None))
        self.cells[0]["source"] = "Report paired differences."
        new = self.origin()
        with self.assertRaisesRegex(InterfaceError, "changed"):
            await self.send(old)
        with self.assertRaisesRegex(InterfaceError, "Another tab"):
            await self.call("rule-adopt", dict(new, previous=None))
        await self.call("rule-adopt", dict(new, previous=old["revision"]))
        await self.send(new)
        self.rights.remove("read")
        with self.assertRaisesRegex(InterfaceError, "cannot read"):
            await self.send(new)

    async def test_mixed_connection_forwards_only_adopted_saved_rule_rows(self):
        self.app.studies.require_notebook_origin = False
        self.app.studies.forward_saved_rule_rows = True
        plain = dict(action="submit", data={})
        await self.call("study", plain)
        self.assertEqual(plain["data"], {})
        origin = self.origin()
        await self.call("rule-adopt", dict(origin, previous=None))
        request = dict(action="cell-submit", notebook_view=origin, data={"notebook": origin})
        await self.call("study", request)
        self.assertEqual(request["data"]["notebook"], dict(origin, saved_rule_rows=rule_rows(self.cells)))
        self.assertNotIn("notebook_view", request)
