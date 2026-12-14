// Local plot workbench. Reuse Notebook commands, dialogs and shared-model undo.
import {element, button, choice, labelled, disclosure, source} from './view';
import {recipes, parseRows, asText, pythonCell} from './plotRecipes';
import {preview} from './plotPreview';

const css=`
.wb-reading.wb-plots{width:min(900px,92vw);box-sizing:border-box}
.wb-plots .wb-plot-body{display:grid;grid-template-columns:minmax(0,1.8fr) minmax(232px,1fr);gap:20px;align-items:start}
.wb-plots .wb-plot-example,.wb-plots .wb-plot-editor{min-width:0}
.wb-plots .wb-plot-editor .wb-field:first-child{margin-top:0}
.wb-plots .wb-plot-editor .wb-field>span{font-size:13px;font-weight:550}
.wb-plots .wb-plot-editor textarea{margin:0;white-space:pre;resize:vertical;min-height:84px;max-height:27vh}
.wb-plots input[type=range]{accent-color:#087769;cursor:pointer;margin:0;padding:4px 0}
.wb-plots canvas{display:block;width:100%;height:auto;background:white;border:1px solid #d5e0e2;border-radius:6px;box-sizing:border-box}
.wb-plots .wb-plot-stats{font-variant-numeric:tabular-nums;line-height:1.55;font-size:14px;font-weight:550;margin-top:8px;white-space:pre-wrap;overflow-wrap:anywhere}
.wb-plots .wb-bad{color:var(--jp-error-color1,#a52b17)}
.wb-plots .wb-plot-actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px}
.wb-plots .wb-plot-actions .wb-muted{flex:1 1 190px}
.wb-plots .wb-plot-editor .wb-shelf{justify-content:space-between;margin:5px 0;align-items:center}
.wb-plots .wb-plot-editor .wb-shelf button{padding:4px 7px;font-size:12px}
.wb-plots details[open] pre{overflow:auto;white-space:pre;width:auto;background:var(--jp-layout-color1);padding:12px}
@media(max-width:720px){.wb-plots .wb-plot-body{grid-template-columns:minmax(0,1fr);gap:12px}
.wb-plots .wb-actions{position:static}}
`;

// Never redirect insertion to a different cell or a newly occupied slot.
export function insertion(wb,cell,current) {
  const panel=wb.panel, book=panel.content, path=panel.context.path;
  const model=cell?.model, shared=book.model?.sharedModel, origin=model?.sharedModel;
  const index=shared?.cells.indexOf(origin)??-1, next=shared?.cells[index+1], text=origin?.getSource();
  const id=crypto.randomUUID();
  let used=false;
  function reason(){
    if (used) return 'This insertion was already attempted. Inspect the Notebook before trying again.';
    if (!model || !['code','markdown'].includes(model.type) || index<0 || cell.isDisposed ||
        panel.isDisposed || current()!==panel || book.activeCell!==cell || panel.context.path!==path ||
        book.model?.sharedModel!==shared || shared.cells[index]!==origin || shared.cells[index+1]!==next ||
        origin.getSource()!==text || shared.cells.some(x=>x.id===id))
      return 'The insertion point changed. Select a Code or Markdown cell and reopen this tool.';
    const meta=book.model.getMetadata?.('kernelspec');
    const language=meta?.language || book.model.getMetadata?.('language_info')?.name || book.model.defaultKernelLanguage;
    if ((language && !/^python3?$/i.test(language)) || meta?.name==='python2')
      return 'Choose a Python 3 Notebook for code insertion.';
    if (panel.context.contentsModel?.writable!==true || model.readOnly || cell.readOnly ||
        model.getMetadata('editable')===false || model.getMetadata('wb')?.rule!==undefined ||
        wb.pending.has(model) || wb.groups.get(model)?.some(s=>s.pending) ||
        [...wb.cards.values()].some(c=>!c.closed&&!c.applied&&!c.finished&&c.anchor?.model===model))
      return 'Choose an editable cell with no Rule designation or pending request.';
    return '';
  }
  function insert(code){
    const why=reason();
    if (why) throw Error(why);
    used=true;
    const dest=index+1;
    shared.undoManager?.stopCapturing();
    try {
      shared.insertCell(dest,{id,cell_type:'code',source:code,outputs:[],execution_count:null,metadata:{scrolled:false}});
    } catch {
      // A listener can throw after commit. Verify membership and never retry.
    } finally {shared.undoManager?.stopCapturing();}
    const added=shared.cells[dest];
    if (added?.id!==id || added.cell_type!=='code' || added.getSource()!==code ||
        shared.cells.filter(x=>x.id===id).length!==1 || shared.cells[index]!==origin || shared.cells[dest+1]!==next)
      throw Error('Insertion uncertain. Inspect the Notebook before inserting again.');
    book.activeCellIndex=dest;
    book.scrollToItem?.(dest)?.catch(()=>{});
  }
  return {reason,insert,suffix:id.slice(0,8)};
}

function range(parent,label,min,max,step,value) {
  const input=element('input');
  input.type='range';input.min=min;input.max=max;input.step=step;input.value=value;
  const group=labelled(label,input);
  const refresh=()=>{group.firstChild.textContent=label+' · '+input.value;};
  refresh();parent.append(group);
  return {input,refresh};
}

function plots(wb,cell,kind,box,current) {
  const {content,tell,node}=box, recipe=recipes[kind];
  const target=insertion(wb,cell,current);
  node.classList.add('wb-plots');
  const body=element('div',undefined,'wb-plot-body');
  const figure=element('div',undefined,'wb-plot-example'), editor=element('div',undefined,'wb-plot-editor');
  const canvas=element('canvas');canvas.width=1120;canvas.height=720;canvas.setAttribute('role','img');
  const stats=element('div',undefined,'wb-plot-stats');stats.setAttribute('role','status');
  const hint=msg=>element('div',msg,'wb-muted');
  figure.append(canvas,stats,hint('Local preview · Python renders the final axes and colors with wb-plot-styles.'));
  const mode=choice([['color','Color · batlow'],['monochrome','Monochrome']]);
  editor.append(labelled('Personal style',mode));
  const data=element('textarea'),tag=hint('Example data');
  let sample=true;
  const resetData=()=>{
    sample=true;
    data.value=asText(recipe.sample);
  };
  if(recipe.sample){
    resetData();
    data.rows=kind==='fit'?5:8;
    data.spellcheck=false;data.autocomplete='off';data.wrap='off';
    data.setAttribute('autocorrect','off');data.setAttribute('autocapitalize','off');
    data.oninput=()=>{sample=false;};
    const actions=element('div',undefined,'wb-shelf');
    actions.append(tag,button('Use example',()=>{resetData();redraw(true);}));
    editor.append(labelled(recipe.columns,data),actions,
      hint('Paste numbers only. Separate with commas, tabs or spaces. Omit headers.'));
  }
  const sliders={};
  if(kind==='decay'){
    sliders.tau=range(editor,'Relaxation time τ',0.2,8,0.1,2);
    sliders.beta=range(editor,'Exponent β',0.2,2,0.05,1);
    editor.append(button('Reset parameters',()=>{
      sliders.tau.input.value=2;sliders.beta.input.value=1;redraw();
    }));
  }
  if(kind==='fit'){
    sliders.first=range(editor,'First row',1,recipe.sample.length,1,1);
    sliders.last=range(editor,'Last row',1,recipe.sample.length,1,6);
  }
  body.append(figure,editor);
  const fixed=source(''),dynamic=source(''), code=disclosure('Review Python',fixed);
  if(recipe.interactive){
    const which=choice([['fixed','Fixed plot'],['widget','Live controls']]);
    which.onchange=()=>{fixed.hidden=which.value!=='fixed';dynamic.hidden=!fixed.hidden;};
    dynamic.hidden=true;code.insertBefore(labelled('Code to inspect',which),fixed);code.append(dynamic);
  }
  const insertPlot=button('Insert Plot Cell',()=>add(false)),insertLive=button('Insert Widget Cell',()=>add(true));
  (recipe.interactive?insertLive:insertPlot).className='primary';
  const actions=element('div',undefined,'wb-actions wb-plot-actions');
  const placement=hint('Inserts an unrun Python cell below the selection.');
  actions.append(placement,insertPlot);
  if(recipe.interactive)actions.append(insertLive);
  content.append(element('p',recipe.description),body,code,
    hint('Insert adds the data and code to this Notebook. Run with Python 3, wb-plot-styles, NumPy and Matplotlib.'+
      (recipe.interactive?' Widgets use ipywidgets. Wait for the plot to update, then save for HTML or PDF. Rerunning starts at the values in the code.':'')+
      ' No AI request.'),actions);
  const warning=target.reason();
  if(warning)tell(warning,true);
  function redraw(changed=false){
    try {
      const state={mode:mode.value,sample};
      if(recipe.sample){
        tag.textContent=sample?'Example data':'Your input';
        state.rows=parseRows(kind,data.value);
        if(kind==='fit'&&changed){
          const n=state.rows.length;
          sliders.first.input.max=n;sliders.last.input.max=n;
          sliders.first.input.value=1;sliders.last.input.value=sample?6:n;
        }
      }
      for(const [name,r] of Object.entries(sliders)){
        r.refresh();state[name]=r.input.valueAsNumber;
      }
      const note=preview(canvas,kind,state);
      fixed.textContent=pythonCell(kind,state,false,target.suffix);
      if(recipe.interactive)dynamic.textContent=pythonCell(kind,state,true,target.suffix);
      canvas.setAttribute('aria-label',recipe.title+'. '+note);
      canvas.hidden=false;
      stats.classList.remove('wb-bad');
      stats.textContent=note;
      insertPlot.disabled=insertLive.disabled=!!target.reason();
      return true;
    } catch(e) {
      fixed.textContent=dynamic.textContent='';
      canvas.hidden=true;stats.classList.add('wb-bad');
      stats.textContent=e.message;
      insertPlot.disabled=insertLive.disabled=true;
      return false;
    }
  }
  function add(widget){
    if(!node.open)return;
    const problem=target.reason();
    if(problem){tell(problem,true);insertPlot.disabled=insertLive.disabled=true;return;}
    if(!redraw())return;
    try {
      target.insert(widget?dynamic.textContent:fixed.textContent);
      box.close();
    } catch(e) {
      insertPlot.disabled=insertLive.disabled=true;
      tell(e.message,true);
    }
  }
  editor.addEventListener('input',event=>redraw(event.target===data));
  mode.onchange=()=>redraw();
  redraw();
}

export function registerPlots(command,dialog,current){
  document.head.append(element('style',css));
  for (const [kind,recipe] of Object.entries(recipes))
    command('plot-'+kind,recipe.title,(wb,cell)=>plots(wb,cell,kind,dialog(wb,recipe.title),current));
}
