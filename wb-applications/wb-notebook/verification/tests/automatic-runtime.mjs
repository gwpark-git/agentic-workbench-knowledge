// Run with Node 24. An optional argument selects a separate frontend source tree.
import {registerHooks} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {test} from 'node:test';

const base = process.argv[2] ? pathToFileURL(resolve(process.argv[2]) + '/') :
  new URL('../../notebook/frontend/', import.meta.url);
const hooks = registerHooks({resolve(id, context, next) {
  if (id === '@jupyterlab/apputils')
    return {shortCircuit:true, url:'data:text/javascript,export const Clipboard={};export function showDialog(){throw Error("unexpected dialog")}'};
  return next(id.startsWith('./') && !id.endsWith('.js') ? id + '.js' : id, context);
}});
const {Studies} = await import(new URL('studies.js', base));
const {ruleStatus,setRuleConnection} = await import(new URL('rules.js',base));
hooks.deregister();
const target = {model:'current', provider:'local', effort:'high'};
const capability = {profile:'research', activation:2, phase:'OPEN', main_context_inheritance:true,
  settings:{source:'command_runtime_config', mutable:[], ...target}};
function setup(previous, {bound=false, pending=false, cap=capability, state='ACTIVE'}={}) {
  const panel = {context:{path:'study.ipynb'}, content:{model:{cells:[]}}};
  const item = (id, observed) => ({thread:id, session:id, activation:2, state:'ACTIVE',
    settings:{observed_at_start:observed},main_context:{parent:'parent'}});
  const old = {...item('earlier', previous), state};
  const current = item('current', target);
  let saved = {pending};
  const calls = [];
  const s = Object.assign(Object.create(Studies.prototype), {version:1, profile:{value:'research'}, panel,
    details:{main:'parent', phase:'OPEN', activation:2, valid_main:true, activities:[old,current]},
    capabilities:cap, bound:bound?old:null, key:()=> 'notebook-key', history:()=>saved, remember:r=>{saved=r},
    refresh:async()=>{s.bound=s.details.activities.find(x=>x.thread===saved.thread)},
    request:async(action,data)=>{
      if(action==='capabilities')return cap;
      assert.equal(action,'open');
      calls.push(data);
      assert(calls.length<=2);
      return {...(calls.length===1?old:current),operation:data.operation};
    }});
  return {s,calls,old,current};
}
for(const key of ['model','provider','effort']){
  test('stale '+key+' selects the same successor from fresh and restored tabs',async()=>{
    const seen=[];
    for(const bound of [true,false]){
      const {s,calls}=setup({...target,[key]:'prior'},{bound});
      await s.ensureInheritedStudy();
      assert.equal(s.bound.thread,'current');
      await s.ensureInheritedStudy();
      assert.equal(calls.length,2);
      assert.notEqual(calls[0].operation,calls[1].operation);
      assert.deepEqual(calls[1].settings,{model:'current',effort:'high'});
      seen.push(calls.map(c=>c.operation));
    }
    assert.deepEqual(seen[0],seen[1]);
  });
}
test('matching pin reuses the Sub and original operation',async()=>{
  const {s,calls}=setup(target);
  await Promise.all([s.ensureInheritedStudy(),s.ensureInheritedStudy()]);
  await s.ensureInheritedStudy();
  assert.equal(s.bound.thread,'earlier');assert.equal(calls.length,1);
});
test('retired predecessors still advance',async()=>{
  const {s,calls}=setup(target,{state:'RETIRED'});
  await s.ensureInheritedStudy();assert.equal(s.bound.thread,'current');assert.equal(calls.length,2);
});
test('a mutable route preserves its chosen model',async()=>{
  const cap={...capability,settings:{...capability.settings,mutable:['new_study']}};
  const {s,calls}=setup({...target,model:'chosen'},{bound:true,cap});
  await s.ensureInheritedStudy();assert.equal(calls.length,0);assert.equal(s.bound.thread,'earlier');
});
test('settings updated during an open tab are rechecked',async()=>{
  const {s}=setup({...target,model:'old'},{bound:true});
  s.capabilities={...capability,settings:{...capability.settings,model:'old'}};
  await s.ensureInheritedStudy();assert.equal(s.bound.thread,'current');
});
test('pending question stays on its original Sub',async()=>{
  const {s,calls}=setup({...target,model:'old'},{bound:true,pending:true});
  await assert.rejects(s.ensureInheritedStudy(),/outstanding/);assert.equal(calls.length,0);
});
test('missing confirmation or wrong parent prevents a send',async()=>{
  const {s}=setup(undefined);
  await assert.rejects(s.ensureInheritedStudy(),/confirm its settings/);
  const x=setup(target);x.old.main_context.parent='different';
  await assert.rejects(x.s.ensureInheritedStudy(),/inherited this Main/);
});
test('rule revision stays in the operation identity',async()=>{
  const a=setup(target),b=setup(target);b.s.rulePath=b.s.panel.context.path;
  await a.s.ensureInheritedStudy();await b.s.ensureInheritedStudy();
  assert.notEqual(a.calls[0].operation,b.calls[0].operation);
});

test('marked Rules need the connected saved path before a Sub can open',async()=>{
  const {s,calls}=setup(target);
  let state='active';
  s.panel.content.model.cells={length:1,get:()=>({id:'r',getMetadata:()=>({rule:{state,version:1}}),
    sharedModel:{getSource:()=> 'Return units.'}})};
  assert.equal(ruleStatus(s.panel)[0],'open Workbench to check');
  s.panel.context.path='';
  s.rulePath=setRuleConnection(s.panel,undefined);
  assert.equal(ruleStatus(s.panel)[0],'save first');
  await assert.rejects(s.ensureInheritedStudy(),/Save the Notebook/);
  s.panel.context.path='study.ipynb';
  s.rulePath=setRuleConnection(s.panel,[]);
  assert.equal(ruleStatus(s.panel)[0],'connection needed');
  await assert.rejects(s.ensureInheritedStudy(),/Open a managed connection/);
  s.rulePath=setRuleConnection(s.panel,['folder/study.ipynb','Study.ipynb']);
  assert.equal(ruleStatus(s.panel)[0],'path not enabled');
  await assert.rejects(s.ensureInheritedStudy(),/study.ipynb.*exact saved path/);
  assert.equal(calls.length,0);
  s.rulePath=setRuleConnection(s.panel,['study.ipynb']);
  assert.equal(ruleStatus(s.panel)[0],'checked on send');
  await s.ensureInheritedStudy();assert.equal(calls.length,1);
  s.panel.context.path='renamed.ipynb';
  assert.equal(ruleStatus(s.panel)[0],'path changed');
  await assert.rejects(s.ensureInheritedStudy(),/Reopen/);
  assert.equal(calls.length,1);
  s.rulePath=setRuleConnection(s.panel,'study.ipynb');
  state='inactive';
  await s.ensureInheritedStudy();assert.equal(calls.length,1);
});
