import json
import unittest
from uuid import uuid4

from wb_jupyter.editing import InterfaceError, digest
from wb_jupyter.studies import LocalStudies
from wb_python.errors import WorkbenchError
from wb_python.visit_gateway import NotebookVisitGateway


class VisitConnection(unittest.TestCase):
    def setUp(self):
        self.target = dict(profile="host", activation=2, thread=str(uuid4()), session=str(uuid4()))
        self.calls = []
        self.attached = self.target.copy()
        self.gateway = NotebookVisitGateway(self, principal="researcher", endpoint="commissioned", origin=self.target)
        self.route = LocalStudies("researcher", self.study, visit_request=self.visit, visit_origin=self.target)
        self.operation = str(uuid4())

    def study(self, action, data):
        self.assertEqual((action, data), ("attach", self.target))
        return self.attached

    def execute(self, action, data, *, binding, principal):
        self.assertEqual(binding, {**self.target, "endpoint": "commissioned"})
        self.assertEqual(principal, "researcher")
        self.calls.append((action, data))
        return {"visits": [dict(visit=name, individual=name, run={"state": "completed", "worker": {"cwd":"private"},
                "result":{"worker":"private", "answer": name}}) for name in data["individuals"]]}

    def visit(self, action, data):
        self.assertEqual(action, "visit")
        return self.gateway.handle(data)

    def test_allowed_group_uses_origin_and_separate_answers(self):
        invitation = dict(source="source", operation=self.operation, individuals=["P1", "P2"], question="Compare")
        response = self.route.run("researcher", "visit", {**self.target, "action":"invite", "data":invitation})
        self.assertEqual(self.calls, [("invite", invitation)])
        self.assertEqual([row["run"]["result"]["answer"] for row in response["visits"]], ["P1","P2"])
        self.assertNotIn("private", json.dumps(response))

    def test_reject_stale_wrong_principal_unconfigured_and_caller_authority(self):
        req = {**self.target, "action":"discover", "data":{}}
        for principal, route, request in [
            ("other",self.route,req), ("researcher",LocalStudies("researcher",self.study),req),
            ("researcher",self.route,dict(req, endpoint="spoofed"))]:
            with self.assertRaises(InterfaceError):
                route.run(principal,"visit",request)
        for override in (dict(profile="unlisted"), dict(principal="other"), dict(activation=True),
                         dict(thread=str(uuid4())), dict(session=str(uuid4())), dict(activation=3),
                         dict(thread="not-a-native-thread"), dict(action="shell")):
            with self.assertRaises(WorkbenchError):
                self.gateway.handle({**req, **override})
        self.attached["session"] = str(uuid4())
        with self.assertRaises(InterfaceError):
            self.route.run("researcher","visit",req)
        self.assertEqual(self.calls, [])

    def test_selected_prior_discussion_uses_only_original_sub_result(self):
        old = str(uuid4())
        def study(action, req):
            if action == "result":
                self.assertEqual(req, dict(self.target,operation=old))
                return dict(operation=old,state="completed",messages=[dict(text="The parent rejected interpolation.")])
            return self.study(action,req)
        route = LocalStudies("researcher", study, visit_request=self.visit, visit_origin=self.target)
        req = {**self.target, "action":"invite", "data":dict(source="source",operation=self.operation,
               individuals=["P1","P2"],question="Compare",context="Current cell evidence."), "discussion":[old]}
        route.run("researcher", "visit", req)
        context = self.calls[0][1]["context"]
        self.assertIn("Current cell evidence.",context)
        self.assertIn("The parent rejected interpolation.",context)
        self.assertIn(old,context)

    def test_cell_source_context_and_diagnostic_validation(self):
        source = "alpha = 2"
        body = dict(kind="generate", mode="deep", connection=self.target["thread"], instruction="Check alpha",
                    response_format="auto", placement="below", cell=dict(notebook_ref=str(uuid4()), cell_id="alpha",
                    cell_type="code", source=source, base_sha256=digest(source)))
        req = {**self.target, "invitation":dict(source="source", operation=self.operation, individuals=["P1","P2"]),
               "cell_request":body}
        self.route.run("researcher", "visit-cell", req)
        (_, payload), = self.calls
        self.assertIn("assumptions", payload["question"])
        self.assertNotIn("Quick request (wb-Q)", payload["question"])
        self.calls.clear()
        body["mode"] = "quick"
        req["invitation"]["operation"] = str(uuid4())
        self.route.run("researcher", "visit-cell", req)
        (_, payload), = self.calls
        self.assertEqual(payload["question"].count("Quick request (wb-Q)"), 1)
        self.assertEqual(json.loads(payload["context"])["instruction"], "Check alpha")
        self.assertEqual(json.loads(payload["context"])["source"], source)
        body["cell"]["source"] += " changed"
        with self.assertRaises(InterfaceError):
            self.route.run("researcher", "visit-cell", req)
        self.assertEqual(len(self.calls), 1)
