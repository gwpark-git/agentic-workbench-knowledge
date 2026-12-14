"""Owner-facing negative checks. No external gateway, Jupyter process or model is involved."""
import json
import unittest
from uuid import uuid4

from wb_jupyter.editing import InterfaceError, digest
from wb_jupyter.studies import LocalStudies
from scratch_owner import ScratchOwner


def key():
    return str(uuid4())


class ResearchApplication(unittest.TestCase):
    def setUp(self):
        self.target = dict(profile="host", thread=key(), session=key(), activation=3)
        self.origin = dict(path="visits.ipynb", revision=digest("[]"))
        self.sender = dict(visit=key(), source="source", individual="A", group=key())
        self.reader = dict(self.sender, visit=key(), individual="B")
        self.answer = "Claim α\n\n```\n> evidence\n"
        self.ref = dict(self.sender, sha256=digest(self.answer), operation=key())
        self.reviewed = []
        self.sent = []
        self.permission = {"peer", "record"}
        self.worker = ScratchOwner()
        self.route = LocalStudies("user-test", lambda a,d:dict(self.target, role="Sub", state="ACTIVE"), visit_origin=self.target,
                                  visit_request=self.visit, notebook_path=self.origin["path"],
                                  visit_release=self.authorize, workspace_request=self.worker)
        self.question = dict(visit=self.reader["visit"], operation=key(), question="Challenge", quote=self.ref,
                             revision=self.origin["revision"])

    def authorize(self, review):
        self.reviewed.append(review)
        return review["purpose"] in self.permission

    def visit(self, action, packet):
        self.assertEqual(action, "visit")
        self.assertEqual(packet["data"]["notebook"], self.origin)
        if packet["action"] == "ask":
            self.sent.append(packet)
            return {"state":"sent"}
        self.assertEqual(packet["action"], "status")
        if "operation" in packet["data"]:
            return dict(self.sender, host="host", state="open", run=dict(operation=self.ref["operation"],
                        state="completed", result={"answer":self.answer}))
        return dict(self.reader, host="host", state="open")

    def send(self, data, action="ask", **overrides):
        body = dict(self.target, action=action, data=data, notebook=self.origin)
        body.update(overrides)
        return self.route.run("user-test", "visit", body)

    def test_wrong_or_inactive_sub_never_sends_or_runs(self):
        for state in (dict(role="Main",state="ACTIVE"), dict(role="Sub",state="RETIRED"), {},
                      dict(role="Sub",state="ACTIVE",profile="other")):
            self.route.request = lambda a,d:dict(self.target, **state)
            with self.assertRaises(InterfaceError):
                self.send(self.question)
            with self.assertRaises(InterfaceError):
                self.work("preview",question="Check the sample mean")
        self.assertEqual(self.reviewed, [])
        self.assertEqual(self.worker.starts, 0)
        self.assertFalse(self.sent)

    def test_unverified_working_copy_receipt(self):
        question = "Check the sample mean"
        pin = self.work("preview",question=question)["plan_sha256"]
        for base, diff in ((digest("other"),"changed"), (digest(self.worker.text)," ")):
            def owner(step, **args):
                if step == "preview":
                    return self.worker(step, **args)
                return dict(operation=args["operation"], state="completed", diff=diff,
                            verification="ok", base_sha256=base)
            self.route.workspace_request = owner
            with self.assertRaises(InterfaceError):
                self.work("start", question=question, operation=key(), plan_sha256=pin)

    def test_exact_quote_and_separate_record_permission(self):
        self.send(self.question)
        evidence = json.loads(self.sent[0]["data"]["context"])
        self.assertEqual(evidence["reply"], dict(self.ref, answer=self.answer))
        self.assertEqual(self.reviewed[0]["recipient"], self.reader)
        self.assertEqual(self.reviewed[0]["target"], self.target)
        self.permission.remove("record")
        transcript = dict(items=[self.ref], revision=self.origin["revision"])
        with self.assertRaises(InterfaceError):
            self.send(transcript, "transcript")
        self.permission.add("record")
        self.assertEqual(self.send(transcript, "transcript")["items"][0]["answer"], self.answer)
        with self.assertRaises(InterfaceError):
            self.send(dict(transcript, items=[self.ref,self.ref]), "transcript")
        self.assertEqual(len(self.sent),1)

    def test_modified_answer_never_reaches_recipient(self):
        self.answer += 'unauthorized correction'
        with self.assertRaises(InterfaceError):
            self.send(self.question)
        self.assertEqual(self.sent, [])

    def test_mixed_groups_and_self_quotation_never_send(self):
        first = self.reader
        for change in (dict(group=key()), dict(source="other"), dict(individual="A")):
            self.reader = dict(first, **change)
            with self.assertRaises(InterfaceError):
                self.send(self.question)
        self.assertFalse(self.sent)

    def test_wrong_rule_origin_reader_and_operation(self):
        for req, scope in [(dict(self.question,revision=digest("old")),{}),
                           (dict(self.question,visit=key()),{}),
                           (dict(self.question,quote=dict(self.ref,operation=key())),{}),
                           (dict(self.question,quote=dict(self.ref,answer="forged")),{}),
                           (self.question,{"activation":4}),
                           (self.question,{"notebook":{"path":"other.ipynb"}})]:
            with self.assertRaises(InterfaceError):
                self.send(req, **scope)
        self.permission.clear()
        with self.assertRaises(InterfaceError):
            self.send(self.question)
        self.assertFalse(self.sent)

    def work(self, step, **data):
        return self.route.run("user-test", "workspace", dict(self.target, step=step, notebook=self.origin, **data))

    def test_no_owner_no_grant_and_no_free_form_commands(self):
        plain = LocalStudies("user-test", lambda a,d:self.target)
        with self.assertRaises(InterfaceError):
            plain.run("user-test", "workspace", dict(self.target, step="preview", question="run"))
        with self.assertRaises(InterfaceError):
            self.work("preview", question="mean", command="extra")
        self.assertEqual(self.worker.starts, 0)

    def test_changed_source_and_missing_evidence_block_start(self):
        def plan(text):
            return self.work("preview",question=text)["plan_sha256"]
        question = "Check the sample mean"
        pin = plan(question)
        self.worker.text += "# changed"
        with self.assertRaises(InterfaceError):
            self.work("start", question=question, operation=key(), plan_sha256=pin)
        with self.assertRaises(InterfaceError):
            self.work("start", question="withheld", operation=key(), plan_sha256=plan("withheld"))
        self.assertEqual(self.worker.starts, 0)
