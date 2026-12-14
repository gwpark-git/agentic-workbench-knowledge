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
hooks.deregister();
const {parseCSV, csvExcerpt} = await import(new URL('csv.js', base));
const protocol = 'wb.notebook.review.v1';
const transport = {protocol, principal:'operator', block_bytes:131072, cell_capacity:{http_body_bytes:16777216}};
function panel(call, active=transport) {
  return Object.assign(Object.create(Studies.prototype), {call, epoch:()=>1, version:0,
    principal:'operator', capabilities:{transport:active}, rulePath:null,
    checkRuleConnection:()=>{}, panel:{context:{path:'demo.ipynb'}}});
}
test('large multi-byte Ask uses one submit after verified transfer',async()=>{
  const text='관찰Δ'.repeat(80000);
  const fragments=[];
  let offset=0, submits=0;
  const study=panel(async(op,{action,data})=>{
    if(action==='notebook-block'){
      assert.equal(offset,data.offset);
      const next=Buffer.from(data.content,'base64');
      offset+=next.length;
      fragments.push(next);
      return {id:data.id,offset};
    }
    assert.equal(action,'submit');
    submits++;
    const raw=Buffer.concat(fragments);
    assert.equal(raw.length,data.review.upload.size);
    assert.equal(JSON.parse(raw.toString()).data.message,text);
    return {state:'ACCEPTED'};
  });
  const result=await study.request('submit',{message:text});
  assert.equal(submits,1);
  assert.equal(result.state,'ACCEPTED');
});
test('bad acknowledgement prevents a turn',async()=>{
  const actions=[];
  const study=panel(async(op,{action})=>{actions.push(action);return {id:'mismatched'};});
  await assert.rejects(study.request('cell-submit',{instruction:'q'.repeat(140000)}),error=>error.beforeStudyDispatch);
  assert.deepEqual(actions,['notebook-block']);
});
test('large result pages preserve the caller and UTF-8 across a byte boundary',async()=>{
  const text='경계'.repeat(480000), raw=Buffer.from(JSON.stringify({text}));
  const sum=Buffer.from(await crypto.subtle.digest('SHA-256',raw)).toString('hex');
  let reads=0;
  const study=panel(async(op,{action,data})=>{
    assert.equal(action,'result');
    assert.equal(data.review.action,'cell-result');
    assert.equal(data.review.data.operation,'original');
    const start=data.offset||0;
    assert.equal(start,reads++*2097152);
    return {protocol,size:raw.length,sha256:sum,offset:start,content:raw.subarray(start,start+2097152).toString('base64')};
  });
  assert.equal((await study.request('cell-result',{operation:'original'})).text,text);
  assert.equal(reads,2);
});
test('mismatched result digest prevents presentation',async()=>{
  const study=panel(async()=>({protocol,offset:0,size:2,sha256:'bad',content:'e30='}));
  await assert.rejects(study.request('result',{}),/digest/);
});
test('unmatched principal and legacy routes cannot negotiate review',async()=>{
  for (const active of [{}, {...transport,principal:'other'}]){
    const study=panel(async(op,body)=>body,active);
    const packet=await study.request('cell-result',{operation:'original'});
    assert.equal(packet.action,'cell-result');
    assert.deepEqual(packet.data,{operation:'original'});
  }
});
test('wide CSV input with a large quoted field survives preview',()=>{
  const fields=Array.from({length:145},(_,i)=>'c'+i);
  const rows=parseCSV(fields.join(',')+'\n'+[...fields.slice(0,-1),'"'+'a'.repeat(80000)+',b"'].join(','),4194304);
  assert.equal(csvExcerpt(rows,[0,144],1,1),'c0,c144\nc0,"'+'a'.repeat(80000)+',b"');
});
