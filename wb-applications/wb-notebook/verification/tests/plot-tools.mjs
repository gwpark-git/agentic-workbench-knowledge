// Node 24. Optional argument points at a second build's frontend.
import {registerHooks} from 'node:module';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {test} from 'node:test';
import {readFileSync} from 'node:fs';

const base=process.argv[2] ? pathToFileURL(resolve(process.argv[2])+'/') :
  new URL('../../notebook/frontend/',import.meta.url);
const hooks=registerHooks({resolve(id,context,next){
  return next(id.startsWith('./')&&!id.endsWith('.js')?id+'.js':id,context);
}});
const {recipes,parseRows,asText,pythonCell,lineFit,decayAt}=await import(new URL('plotRecipes.js',base));
const {insertion}=await import(new URL('plotTools.js',base));
hooks.deregister();

test('The two menu groups enumerate exactly the templates and interactive tools',()=>{
  const schema=JSON.parse(readFileSync(new URL('schema/interaction.json',base)));
  const items=schema['jupyter.lab.menus'].main[0].items;
  for(const [name,live] of [['wb-menu-tools',true],['wb-menu-plots',false]]){
    const commands=items.find(r=>r.submenu?.id===name).submenu.items.map(r=>r.command);
    assert.deepEqual(commands,Object.keys(recipes).filter(k=>!!recipes[k].interactive===live)
      .map(k=>'wb-notebook:plot-'+k));
  }
  assert(items.some(r=>r.submenu?.id==='wb-menu-reading'));
});
test('Plain numeric rows, precise boundaries and no raw text in the emitted source',()=>{
  const values=parseRows('errors',' -2.0e-1, +1., 0.1\r\n2\t.5\t0.04 ');
  assert.deepEqual(values,[[-0.2,1,0.1],[2,0.5,0.04]]);
  for(const v of ['','00,','NaN','INF','0x2a','1+1','+ .5','"text"','[3]','1e-400','1e400','x()',
    '0\n','7e71','4 # comment','$$','$\u0000','abc','x = 0','<a>','1,2']){
    assert.throws(()=>parseRows('fit','0,'+v+'\n1,2'));
  }
  assert.throws(()=>parseRows('errors','0,1,-1\n1,0,1'));
  assert.throws(()=>parseRows('fit','2 1\n1 2'));
  assert.throws(()=>parseRows('fit','1 1\n1 2'));
  assert.throws(()=>parseRows('matrix','1 2 3\n1 2'));
  assert.throws(()=>parseRows('fit','0 0\n\n1 2'));
  const wide=Array.from({length:48},()=>1).join(' ');
  assert.equal(parseRows('matrix',Array(48).fill(wide).join('\n')).length,48);
  assert.throws(()=>parseRows('matrix',Array(49).fill(wide).join('\n')));
  const many=Array.from({length:1001},(_,x)=>x+' 0');
  assert.equal(parseRows('fit',many.slice(0,1000).join('\n')).length,1000);
  assert.throws(()=>parseRows('fit',many.join('\n')));
  assert.throws(()=>parseRows('fit','0 0\n1 2'+' '.repeat(65530)));
  assert.throws(()=>pythonCell('errors',{mode:'color',rows:[[0,1,1],[1,1,'bad()']]}));
  assert.throws(()=>pythonCell('decay',{mode:'color',tau:'1',beta:1}));
  assert.throws(()=>pythonCell('decay',{mode:'color',tau:1,beta:1},false,'!'));
  assert.throws(()=>pythonCell('compare',{mode:'dark',rows:values}));
});
test('Numerical controls have independent analytical references, including constant y',()=>{
  for(const beta of [.2,1,1.35,2]){
    assert.equal(decayAt(0,2,beta),1);assert.equal(decayAt(2,2,beta),1/Math.E);
  }
  assert(Math.abs(decayAt(4,2,2)-.01831563888873418)<1e-14);
  const x=1e12;
  assert.deepEqual(lineFit([[0,42],[x,1],[x+1,3],[x+2,5],[x+3,88]],2,4),
      {m:2,b:1-2*x,r2:1,line:[[x,1],[x+2,5]]});
  assert.equal(lineFit([[1,4],[2,4]],1,2).r2,null);
  assert.throws(()=>lineFit([[1,4],[2,4]],1,1));
  assert.throws(()=>lineFit([[1,4],[2,4]],0,2));
  assert.throws(()=>lineFit([[1,4],[2,4]],1,3));
  assert.equal(lineFit([[1,1],[2,2],[3,1]],1,3).r2,0);
});
test('Code contains only the requested data and recipe, with live controls opt-in',()=>{
  for(const [kind,r] of Object.entries(recipes)){
    for(const mode of ['color','monochrome']){
      const state={mode,rows:r.sample,sample:true,first:2,last:5,tau:1.9,beta:1.05};
      if(r.sample)assert.deepEqual(parseRows(kind,asText(r.sample)),r.sample);
      const plain=pythonCell(kind,state);
      assert(plain.includes('from wb_plot_styles import style_context'));
      assert(!/ipywidgets|\.observe\(|\bexec\(|\beval\(|\bopen\(|savefig|requests\.|subprocess/.test(plain));
      if(r.interactive){
        const code=pythonCell(kind,state,true);
        assert(code.includes('display_id=True')&&code.includes('picture.update(')&&code.includes('continuous_update=False'));
      }else assert.throws(()=>pythonCell(kind,state,true));
    }
  }
});
function fixture(){
  const origin={getSource:()=> 'before'}, next={};
  const cells=[origin,next], writes=[], events=[];
  const shared={cells,undoManager:{stopCapturing(){events.push('stop');}},
    insertCell(pos,entry){
      writes.push(entry);
      cells.splice(pos,0,{...entry,getSource:()=>entry.source});
      events.push('insert');
    }};
  const metadata={};
  const model={type:'markdown',sharedModel:origin,getMetadata:k=>metadata[k]};
  const cell={model};
  const book={activeCell:cell,model:{defaultKernelLanguage:'python',sharedModel:shared}};
  const panel={content:book,context:{path:'one.ipynb',contentsModel:{writable:true}}};
  const wb={panel,pending:new Set(),groups:new WeakMap(),cards:new Map()};
  const state={wb,panel,book,model,origin,shared,cells,metadata,writes,events,current:panel};
  state.target=insertion(wb,cell,()=>state.current);return state;
}
test('A single unexecuted cell is added and isolated from adjacent undo groups',()=>{
  const s=fixture();
  s.target.insert('x = 3');
  assert.deepEqual(s.events,['stop','insert','stop']);
  assert.equal(s.cells[0].getSource(),'before');assert.equal(s.book.activeCellIndex,1);
  assert.equal(s.cells[1].getSource(),'x = 3');assert.equal(s.cells[1].execution_count,null);
  assert.deepEqual(s.cells[1].outputs,[]);assert.throws(()=>s.target.insert('duplicate'));
  assert.equal(s.writes.length,1);
});
test('No write when a selection, rule, language, pending action, path or adjacent slot changes',()=>{
  for(const edit of [
    s=>s.current={},s=>s.panel.context.path='two.ipynb',s=>s.book.activeCell={},
    s=>s.cells.splice(1,0,{}),s=>s.cells.shift(),s=>s.origin.getSource=()=>'after',
    s=>s.model.readOnly=true,s=>s.metadata.editable=false,s=>s.metadata.wb={rule:'active'},
    s=>s.panel.context.contentsModel.writable=false,s=>s.book.model.defaultKernelLanguage='julia',
    s=>s.wb.pending.add(s.model),s=>s.wb.groups.set(s.model,[{pending:true}]),
    s=>s.wb.cards.set(1,{anchor:{model:s.model}})
  ]){
    const s=fixture();edit(s);
    assert.throws(()=>s.target.insert('not allowed'));assert.equal(s.writes.length,0);
  }
});
test('A listener failure before or after a native commit cannot double-insert',()=>{
  for(const after of [false,true]){
    const s=fixture(), original=s.shared.insertCell;
    let calls=0;
    s.shared.insertCell=(...args)=>{calls++;if(after)original(...args);throw Error('listener failure');};
    if(after)s.target.insert('once');else assert.throws(()=>s.target.insert('once'),/uncertain/);
    assert.throws(()=>s.target.insert('twice'));assert.equal(calls,1);
    assert.equal(s.writes.length,Number(after));
  }
});
