// Run with Node 24. Use an optional argument to select the frontend under test.
import {registerHooks} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {test} from 'node:test';
const base = process.argv[2] ? pathToFileURL(resolve(process.argv[2]) + '/') :
  new URL('../../notebook/frontend/', import.meta.url);
const hooks = registerHooks({resolve(id, context, next) {
  if (id === '@jupyterlab/apputils')
    return {shortCircuit:true, url:'data:text/javascript,export const Clipboard={getInstance:()=>globalThis.clipboard}'};
  return next(id.startsWith('./') && !id.endsWith('.js') ? id + '.js' : id, context);
}});
const {copyCells,historyCells,insertReviewed,showParts} = await import(new URL('cellReturns.js', base));
hooks.deregister();
const parts = [{kind:'markdown',source:'First\n\n$$x^2$$'}, {kind:'code',source:'value = 1'}];
const doc = {schema:'wb.jupyter.cell-response.v2',edit_id:'known',result:{kind:'cells',cells:parts}};
const preview = 'Markdown\nFirst\n\n$$x^2$$\n\nCode\nvalue = 1';
test('copy history only for an exact, verified typed preview of the selected operation',()=>{
  const text = JSON.stringify(doc);
  assert.deepEqual(historyCells(text, preview, 'known'),parts);
  assert.equal(historyCells(text, preview, 'other'),null);
  assert.equal(historyCells(text, preview+'!', 'known'),null);
  assert.equal(historyCells(text.slice(1), preview,'known'),null);
  assert.equal(historyCells(JSON.stringify({...doc,result:{kind:'code',source:'~~~'}}),'~~~','known'),null);
});
test('copy preserves separate cells and has no notebook or system clipboard dependency',()=>{
  let cells, status;
  globalThis.clipboard = {clear(){cells=null},setData(type,entries){
    assert.equal(type,'application/vnd.jupyter.cells');cells=entries;
  }};
  copyCells(parts,text=>{status=text});
  assert.match(status,/Esc.*V/);
  assert.deepEqual(cells,[{cell_type:'markdown',metadata:{},source:parts[0].source},
    {cell_type:'code',metadata:{},source:parts[1].source,outputs:[],execution_count:null}]);
  assert.throws(()=>copyCells([{kind:'code',source:'~~~'}],()=>{}));
  assert.equal(cells.length,2);
});
test('an edited source still offers review controls and never gains direct placement',()=>{
  globalThis.document={createElement:()=>({append(){},addEventListener(){}})};
  const anchor={changed:true};
  const card={anchor,id:'known',value:{edit_id:'known',text:preview},sequence:{parts,kind:'typed'}};
  let offer,message;
  const wb={canContinue:()=>false,offerPlacement(c,p,insert){offer={c,p,insert}},state(c,m){message=m}};
  showParts(wb,card,{append(){}});
  assert.equal(offer.c,card);
  assert.equal(offer.p,parts);
  offer.insert();
  assert.match(message,/unchanged/);
  assert(!card.applied && !card.insertionClaimed);
});
test('one reviewed insert is one transaction, duplicate receipts prevent replay',()=>{
  const before={id:'a',getMetadata:()=>null};
  let writes=0,claims=0;
  const sharedModel={cells:[before],insertCells(where,rows){
    writes++;
    this.cells.splice(where,0,...rows.map(row=>({...row,getSource:()=>row.source,getMetadata:k=>row.metadata[k]})));
  }};
  const panel={context:{contentsModel:{writable:true}},content:{model:{sharedModel},widgets:[]}};
  const insert=()=>insertReviewed(panel,before,parts,{id:'known'},()=>claims++);
  insert();
  assert.throws(insert,/already/);
  assert.equal(writes,1);
  assert.equal(claims,1);
  assert.deepEqual(sharedModel.cells.slice(1).map(c=>c.source),parts.map(p=>p.source));
  assert.equal(sharedModel.cells[2].execution_count,null);
});
