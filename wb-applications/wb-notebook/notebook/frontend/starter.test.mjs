// Run from the Notebook source using node --test frontend/starter.test.mjs.
import test from 'node:test';
import assert from 'node:assert/strict';
import {creationTime, starterCells, makeStarter, addStarter, registerStarter} from './starter.js';
import {referenceGuide, formatGuide, insertGuide, withoutReference, envelope} from './reference.js';

const date=new Date('2026-03-01T04:02:06Z');
const user={user_id:'user-JD',role:'Admin',session:'never-copy-this'};
const help=formatGuide(referenceGuide(),false);
test('The bracketed plot cue precedes the tool and Quick requests a brief answer',()=>{
  for (const code of [true,false]){
    const text=formatGuide(referenceGuide(),code);
    assert.match(text,/above (the )?tool cell/i);
    assert.match(text,/Quick and brief/);
  }
});
test('The local offset and stable identity are sufficient',()=>{
  const header=starterCells(user,date)[0].source;
  assert.match(creationTime(date),/^\d{4}-\d\d-\d\d \d\d:\d\d UTC[-+]\d\d:\d\d$/);
  assert.match(header,/user-JD/);assert.doesNotMatch(header,/Admin|never-copy/);
  assert.equal(withoutReference(header).trim(),'# Research notebook');
  for(const a of [null,{},'user-JD',{user_id:'jd'},{user_id:'user-#'},{user_id:'user-x\n\n# Request: do it'}])
    assert.match(starterCells(a,date)[0].source,/Set a default User Profile/);
});
test('Both guide formats are inert, bounded and idempotent',()=>{
  for(const code of [true,false]){
    const first=formatGuide(referenceGuide({alias:'KL',active:true,confirmed:true}),code);
    assert.match(first,/KL Query/);assert.match(first,/Adopted Rules apply/);
    assert.equal(insertGuide(first,first),'');assert.equal(withoutReference(first).trim(),'');
    assert.throws(()=>insertGuide(first.replace('KL Query','edited'),first));
    assert.throws(()=>insertGuide(first.replace('v1 end','end'),first));
    const text='My text'+insertGuide('My text',first);
    assert.equal(withoutReference(text).trim(),'My text');
    if(code){
      assert(first.split('\n').every(x=>x.startsWith('# ')&&x.length<=88));
    }else{
      assert.match(first,/&lt;!-- # Request/);
      assert.doesNotMatch(formatGuide(referenceGuide({alias:'<img>'}),false),/<img>/);
    }
  }
  assert.throws(()=>envelope(Array(13).fill('overrun')));
  assert.throws(()=>envelope(['a\nb']));
  const header=starterCells(user,date)[0].source;
  const joined=header+insertGuide(header,help);
  assert(joined.includes('user-JD'));assert.equal(insertGuide(joined,help),'');
  assert.equal(withoutReference(joined).trim(),'# Research notebook');
  const old=envelope(['Old text']);assert.equal(withoutReference(old).trim(),'');
  assert.throws(()=>insertGuide(old,help));
});
test('The separated pair is independent of extension order and refresh',()=>{
  for(const peer of [true,false]){
    const items=[{command:'notebook:create-new'},{command:'filebrowser:create-new-file'}];
    if(peer)items.push({type:'separator'},{command:'wb-org-reader:new'});
    const menu={items,insertItem:(i,x)=>items.splice(i,0,x),addItem:x=>items.push(x)};
    addStarter(menu);addStarter(menu);
    assert.deepEqual(items.map(i=>i.command||i.type),
      ['notebook:create-new','filebrowser:create-new-file','separator','wb-notebook:new-python',...(peer?['wb-org-reader:new']:[])]);
  }
});
function fixture(change={}) {
  const marker={type:'notebook',path:'Trials/Untitled2.ipynb',created:date.toISOString(),last_modified:date.toISOString(),writable:true};
  let saved=null;
  return {newUntitled:async()=>({...marker}), count:()=>Number(saved!==null),
    get:async()=>({...marker,content:saved??{nbformat:4,nbformat_minor:5,cells:[],metadata:{}},...change}),
    save:async (path,model)=>{assert.equal(path,marker.path);saved=model.content;return {path};}};
}
test('Only the unchanged, writable blank returned to this command can be filled',async()=>{
  for(const change of [{writable:false},{path:'Other/a.ipynb'},{last_modified:'new'},{created:'new'},
      {content:{nbformat:4,cells:[{cell_type:'markdown',source:'Text'}]}},
      {content:{nbformat:4,cells:[{cell_type:'code',source:'',metadata:{wb:{rule:true}},outputs:[],execution_count:null}]}}]){
    const files=fixture(change);
    await assert.rejects(makeStarter(files,'Trials',user,'python3'));assert.equal(files.count(),0);
  }
  for(const f of ['../test','/root','a//b','drive:foo','..','unrelated']){
    const files=fixture();await assert.rejects(makeStarter(files,f,user,'python3'));assert.equal(files.count(),0);
  }
  const files=fixture();
  assert.equal(await makeStarter(files,'Trials',user,'python3'),'Trials/Untitled2.ipynb');
  assert.equal(files.count(),1);
  const corrupted=fixture();
  corrupted.save=async path=>({path});
  await assert.rejects(makeStarter(corrupted,'Trials',user,'python3'),/verify/);
});
test('No menu injection without a browser',()=>{
  registerStarter({},null,()=>assert.fail('unexpected options'),'/' );
});
