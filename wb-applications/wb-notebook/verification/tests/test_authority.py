"""Behavior of a dedicated Jupyter identity and an operator-granted native task."""
import asyncio
from importlib.util import find_spec
import secrets
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from wb_client import Client
if find_spec("jupyter_server") is None:
    raise unittest.SkipTest("The optional Jupyter server is needed for identity tests.")
from wb_jupyter.authority import DedicatedTokenIdentityProvider, principal_workbenches
from wb_jupyter.bridge import Workbench
from wb_jupyter.context import ContextGrants
from wb_jupyter.editing import InterfaceError, digest

from jupyter_server.auth import IdentityProvider, User
from test_magics import THREAD
from test_notebook import NotebookPeer


class NativeWorkbenchTasks(unittest.TestCase):
    def setUp(self):
        self.peer = NotebookPeer()
        self.make_admin = Mock(side_effect=lambda principal: Workbench(Client(self.peer)))
        factory = principal_workbenches("user-fixture-admin", self.make_admin)
        self.admin = factory("user-fixture-admin")
        self.guest = factory("user-A")
        self.connection = self.call(self.admin, "connect", profile="selected", thread=THREAD)["connection"]

    @staticmethod
    def call(wb, operation, **body):
        return wb.dispatch(operation, {"epoch": wb.epoch, **body})

    def action(self, kind="workspace", **overrides):
        payload = {"kind": kind, "instruction": "Compile the requested sandbox solver.", "connection": self.connection}
        return {"action": str(uuid4()), "issued": time.time(), "payload": dict(payload, **overrides)}

    def test_native_task_preserves_exact_message_and_existing_client_result(self):
        op = self.action()
        ack = self.call(self.admin, "send", **op)
        self.assertTrue(self.admin.options()["native_tasks"])
        self.assertEqual(self.admin.options()["account"], {"user_id": "user-fixture-admin", "role": "Admin"})
        self.assertEqual(ack["state"], "queued")
        self.assertEqual(self.call(self.admin, "send", **op), ack)
        self.assertEqual(self.peer.count, 1)
        self.assertEqual(self.peer.last["message"], op["payload"]["instruction"])
        self.assertEqual(self.peer.last["context"], [])
        self.peer.reply = '{"compile": "success"}'
        self.assertEqual(self.call(self.admin, "receive", ticket=ack["ticket"]),
                         {"kind": "answer", "text": self.peer.reply})

    def test_guest_cannot_use_any_admin_client_path(self):
        options = self.guest.options()
        self.assertFalse(options["native_tasks"])
        self.assertEqual(options["account"], {"user_id": "user-A", "role": "Restricted"})
        self.assertEqual(options["destinations"], [])
        self.assertEqual(options["presets"], [])
        ack = self.call(self.admin, "send", **self.action())
        ops = [
            ("connect", {"profile": "selected", "thread": THREAD}),
            ("send", self.action()),
            ("send", self.action(kind="ask")),
            ("send", self.action(account="user-fixture-admin", role="Admin")),
            ("recover", {"connection": self.connection, "handle": ack["reference"]}),
            ("status", {"ticket": ack["ticket"]}),
            ("receive", {"ticket": ack["ticket"]}),
            ("discard", {"ticket": ack["ticket"]}),
        ]
        for operation, data in ops:
            with self.subTest(operation=operation), self.assertRaises(InterfaceError):
                self.call(self.guest, operation, **data)
        self.assertEqual(self.peer.count, 1)
        self.make_admin.assert_called_once_with("user-fixture-admin")

    def test_destination_registration_requires_server_bound_admin_and_valid_fields(self):
        registration = Mock()
        registration.list_destinations.return_value = []
        registration.register.return_value = {"profile": "Study", "thread": THREAD, "changed": True}
        self.admin.destination_admin = registration
        self.guest.destination_admin = registration
        self.assertTrue(self.admin.options()["destination_registration"])
        self.assertFalse(self.guest.options()["destination_registration"])
        with self.assertRaisesRegex(InterfaceError, "cannot register"):
            self.call(self.guest, "register-destination", profile="Study", thread=THREAD)
        for data in ({"epoch": "stale", "profile": "Study", "thread": THREAD},
                     {"profile": "Study", "thread": THREAD, "role": "Admin"},
                     {"profile": "../Study", "thread": THREAD},
                     {"profile": "Study", "thread": "https://example.test/threads/" + THREAD}):
            with self.subTest(data=data), self.assertRaises(InterfaceError):
                self.call(self.admin, "register-destination", **data)
        registration.register.assert_not_called()
        self.assertEqual(self.call(self.admin, "register-destination", profile="Study",
                                   thread="codex://threads/" + THREAD), registration.register.return_value)
        registration.register.assert_called_once_with("user-fixture-admin", "Study", THREAD)

    def test_native_action_rejects_notebook_objects_and_unbound_client(self):
        for extra in ({"cell": {}}, {"share": {}}, {"mode": "deep"}, {"role": "Admin"}):
            with self.subTest(extra=extra), self.assertRaises(InterfaceError):
                self.call(self.admin, "send", **self.action(**extra))
        legacy = Workbench(Client(self.peer))
        with self.assertRaises(InterfaceError):
            self.call(legacy, "send", **self.action())
        self.assertEqual(self.peer.count, 0)

    def test_scoped_template_lookup_changes_only_the_authorized_cell_prompt(self):
        source = "x = 1"
        cell = dict(notebook_ref=str(uuid4()), cell_id="example", cell_type="code",
                    source=source, base_sha256=digest(source))
        route = "wb-templates/example/README.md"
        self.admin.context_for = lambda s: ContextGrants(
            (s.profile, s.thread_id, s.session_id), template_routes=(route,))
        for kind, options in [("edit", {}), ("generate", {"mode": "quick"}), ("generate", {"mode": "deep"})]:
            with self.subTest(kind=kind, options=options):
                ack = self.call(self.admin, "send", **self.action(kind=kind, cell=cell, template="auto", **options))
                self.assertEqual(ack["preparation"]["template_route_count"], 1)
                self.assertIn("may use read-only tools", self.peer.last["message"])
                self.assertIn("Do not execute code or write files.", self.peer.last["message"])
                self.assertIn(route, "\n".join(self.peer.last["context"]))
        for settings in [{"template": "none"}, {"template": "auto", "instruction": "No templates please."}]:
            self.call(self.admin, "send", **self.action(kind="edit", cell=cell, **settings))
            self.assertIn("Do not use tools", self.peer.last["message"])
            self.assertNotIn(route, "\n".join(self.peer.last["context"]))
        self.admin.context_for = None
        self.call(self.admin, "send", **self.action(kind="edit", cell=cell, template="auto"))
        self.assertIn("Do not use tools", self.peer.last["message"])

    def test_two_credentials_and_signed_cookie_identity(self):
        admin = DedicatedTokenIdentityProvider(user_id="user-fixture-admin", token=secrets.token_urlsafe())
        guest = DedicatedTokenIdentityProvider(user_id="user-A", token=secrets.token_urlsafe())
        for provider, other in [(admin, guest), (guest, admin)]:
            handler = Mock()
            handler.request.headers = {}
            handler.get_argument.return_value = other.token
            self.assertIsNone(asyncio.run(provider.get_user_token(handler)))
            self.assertIsNone(provider.process_login_form(handler))
            handler.get_argument.return_value = provider.token
            self.assertEqual(asyncio.run(provider.get_user_token(handler)).username, provider.user_id)
            self.assertEqual(provider.process_login_form(handler).username, provider.user_id)
            with patch.object(IdentityProvider, "get_user_cookie", return_value=User(username=other.user_id)):
                self.assertIsNone(provider.get_user_cookie(handler))
            with patch.object(IdentityProvider, "get_user_cookie", return_value=User(username=provider.user_id)):
                self.assertEqual(provider.get_user_cookie(handler).username, provider.user_id)
