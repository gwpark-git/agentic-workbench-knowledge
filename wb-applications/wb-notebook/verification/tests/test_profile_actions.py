"""Exercise the local Profile controller with the selected canonical CLI in a disposable workspace."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from wb_jupyter.bridge import Workbench
from wb_jupyter.editing import InterfaceError
from wb_jupyter.profile_actions import LocalProfileActions, ProfileRoute

PARENT = 'Parent'
THREAD = '00000000-0000-4000-8000-000000000010'
CHILD_THREAD = '00000000-0000-4000-8000-000000000011'
USER = 'user-fixture'


def make_controller(workspace, helper):
    return LocalProfileActions(workspace, helper, principal=USER,
        scripts_sha256={helper.name:hashlib.sha256(helper.read_bytes()).hexdigest()},
        routes={(PARENT, THREAD): ProfileRoute(actions=('status','preview','create','lookup'),
                  children={'Independent':('duplicate',), 'Trial':('branch',)}, selectors=('method','withheld')),
                ('Trial', CHILD_THREAD): ProfileRoute(actions=('status','context','finalize'), kind='branch')})


def write_fixture(base, helper):
    workspace = base / 'workspace'
    (workspace / '.codex').mkdir(parents=True)
    config = {'schema':'agent-plugins.session-protocols.config.v1','registry':'profiles/registry.json',
              'bindings':'profiles/bindings.json','profiles_root':'profiles','state_root':'control',
              'derived_policy':'control/authority.json','excluded_paths':[]}
    (workspace / '.codex/session-protocols.json').write_text(json.dumps(config))
    subprocess.run([sys.executable,'-I','-S','-B',str(helper),'--workspace',str(workspace),'new','--thread',THREAD,
                   '--profile',PARENT,'--confirmation','New disposable test parent'], check=True, capture_output=True)
    method = 'profiles/Parent/research/method.org'
    (workspace / method).parent.mkdir()
    (workspace / method).write_text('* Method\nCompare the synthetic reference.\n* Private\nPRIVATE FIXTURE NOTE\n')
    source = {'principal':USER,'source':PARENT}
    data = {'schema':'wb.derived-policy.v1','workspace_id':'notebook-test', 'principals':{USER:[THREAD, CHILD_THREAD]},
            'destinations':[{**source,'child':'Independent','kind':'duplicate'},{**source,'child':'Trial','kind':'branch'}],
            'sources':{'method':{'owner':PARENT,'path':method,'section':'Method'}},
            'grants':[{**source,'child':'Independent','selector':'method','action':'copy'}]}
    (workspace / 'control').mkdir(exist_ok=True)
    (workspace / 'control/authority.json').write_text(json.dumps(data))
    return workspace


@unittest.skipUnless(os.environ.get('WB_NOTEBOOK_TEST_HELPER'), 'Set WB_NOTEBOOK_TEST_HELPER to the selected canonical helper.')
class ProfileActionsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.helper = Path(os.environ['WB_NOTEBOOK_TEST_HELPER']).resolve()
        self.workspace = write_fixture(Path(temp.name), self.helper)
        self.actions = make_controller(self.workspace, self.helper)
        self.wb = Workbench(profile_actions=self.actions)

    def run_action(self, action, data, principal=USER, **kwargs):
        target = {'profile':PARENT, 'thread':THREAD, **kwargs}
        return self.wb.dispatch('profile-action', {'epoch':self.wb.epoch, **target, 'action':action, 'data':data}, principal=principal)

    def test_exact_creation_lookup_and_no_implicit_switch(self):
        self.assertEqual(self.wb.dispatch('options', {}, principal='other')['profile_actions'], [])
        self.assertIn('preview', self.wb.dispatch('options', {}, principal=USER)['profile_actions'][0]['actions'])
        inputs = {'kind':'duplicate','child':'Independent','selectors':['method','withheld']}
        result = self.run_action('preview', inputs)
        self.assertEqual(['copy','omit'], [i['action'] for i in result['items']])
        receipt = {'operation':str(uuid4()), 'fingerprint':result['fingerprint']}
        committed = self.run_action('create', {**inputs, **receipt})
        self.assertEqual('COMMITTED', committed['state'])
        self.assertEqual(committed, self.run_action('lookup', {'child':'Independent', **receipt}))
        self.assertEqual('Parent',self.run_action('status', {})['profile'])
        self.assertNotIn('PRIVATE FIXTURE NOTE',(self.workspace/'profiles/Independent/seed/method.org').read_text())
        with self.assertRaises(InterfaceError):
            self.run_action('lookup', {'child':'Trial', **receipt})

    def test_refusals(self):
        inputs = {'kind':'duplicate','child':'Independent','selectors':[]}
        for args in [(inputs,'other',{}),({**inputs,'child':'Other'},USER,{}),
                     ({**inputs,'selectors':['private']},USER,{}),({**inputs,'principal':USER},USER,{}),
                     (inputs,USER,{'thread':CHILD_THREAD})]:
            with self.subTest(args=args), self.assertRaises(InterfaceError):
                self.run_action('preview', args[0], args[1], **args[2])
        self.assertFalse(self.actions.native_visible('Trial', CHILD_THREAD, USER))
        with self.assertRaisesRegex(InterfaceError, 'confined'):
            self.run_action('context', {'request':str(uuid4()), 'selectors':[]}, profile='Trial', thread=CHILD_THREAD)
        self.assertFalse((self.workspace/'profiles/Independent').exists())

    def test_stale_preview_and_binding(self):
        inputs = {'kind':'duplicate','child':'Independent','selectors':['method']}
        receipt = self.run_action('preview', inputs)
        (self.workspace/'profiles/Parent/research/method.org').write_text('* Method\nChanged\n')
        with self.assertRaises(InterfaceError):
            self.run_action('create', {**inputs, 'fingerprint':receipt['fingerprint'], 'operation':str(uuid4())})
        (self.workspace/'profiles/bindings.json').write_text(json.dumps({'bindings':{}}))
        with self.assertRaises(InterfaceError):
            self.run_action('preview', inputs)


class BranchDispatchChecks(unittest.TestCase):
    """Bridge-only checks. The injected resolver and native peer are deterministic doubles."""
    def test_scoped_delivery_and_live_revocation(self):
        import time
        from test_notebook import NotebookPeer, THREAD as peer_thread
        from wb_client import Client

        route = ProfileRoute(kind='branch',actions=(),selectors=('method',))
        class Admission:
            enabled = True
            complete = True

            def admit_native(self, principal, client, profile, thread, session_id=None):
                if not self.enabled or principal != USER or (profile,thread) != ('selected',peer_thread):
                    raise InterfaceError('Revoked')
                return route

            def context(self, profile, thread, request, selectors, budget):
                assert selectors == ['method'] and budget == route.context_budget
                return {'complete':self.complete, 'receipt':'test-branch-receipt', 'items':[
                    {'selector':'method','status':'delivered','sha256':'0'*64,'bytes':8,'section':'Method','text':'Use rule'}]}

        admit = Admission(); peer = NotebookPeer(); bench = Workbench(Client(peer), profile_actions=admit)
        def call(action, data):
            return bench.dispatch(action, {'epoch':bench.epoch, **data}, principal=USER)
        attached = call('connect',{'profile':'selected','thread':peer_thread})
        self.assertEqual(attached['branch_selectors'],['method'])
        send = {'action':str(uuid4()), 'issued':time.time(), 'payload':{'kind':'ask','connection':attached['connection'],
                'instruction':'Please apply the rule.', 'resume':True, 'branch_selectors':['method']}}
        result = call('send',send)
        self.assertEqual(result['state'],'queued'); self.assertEqual(peer.last['context'],['Use rule'])
        self.assertEqual(result['preparation']['branch_receipt'],'test-branch-receipt')
        table = 'phi,value'
        digest = hashlib.sha256(table.encode()).hexdigest()
        approval = call('share-once',{'connection':attached['connection'],'sha256':digest})['approval']
        shared = {**send, 'action':str(uuid4()), 'payload':{**send['payload'], 'share_approval':approval,
                  'share':{'text':table,'consent':'this-request','sha256':digest}}}
        self.assertEqual(call('send',shared)['state'],'queued')
        self.assertEqual(peer.last['context'],[table,'Use rule'])
        self.assertEqual(call('send',shared)['state'],'queued')
        with self.assertRaisesRegex(InterfaceError,'Include once'):
            call('send',{**shared,'action':str(uuid4())})
        admit.complete = False
        self.assertEqual(call('send',{**send,'action':str(uuid4())})['state'],'refused')
        admit.enabled = False
        for op, data in [('send',send), ('status',{'ticket':result['ticket']}), ('receive',{'ticket':result['ticket']}),
                         ('recover',{'connection':attached['connection'],'handle':result['reference']})]:
            with self.subTest(op=op), self.assertRaisesRegex(InterfaceError,'Revoked'):
                call(op,data)
        self.assertEqual(peer.count,2)
