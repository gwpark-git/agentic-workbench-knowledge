import {projectJobs} from './projectJobs';
// Optional authenticated job channel. No agent turn, model, kernel or terminal
// is used by this panel. An account may expose only the conversation channel.
import {button, choice, disclosure, element, labelled, sha256, source, bytes} from './view';
import {rows} from './rules';
import {insertReviewed, previewParts} from './cellReturns';

const terminal = new Set(['succeeded','failed','cancelled']);
const schema = 'wb.notebook.jobs.v1';
const jobId = /^t-[a-f0-9]{32}$/;
const hex = /^[a-f0-9]{64}$/;
const mark = /^[ \t]*(?:#+[ \t]*)?\[JOB\][ \t]+(.+?)\s*$/im;

export function proposalOf(text) {
  const match = text.match(mark);
  if (!match) return;
  let recipe;
  try { recipe = JSON.parse(match[1]); }
  catch { throw Error('Use [JOB] followed by one line of JSON, or choose parameters in Sandbox Jobs.'); }
  if (!recipe || typeof recipe.operation !== 'string' || !recipe.parameters ||
      Object.keys(recipe).sort().join() !== 'operation,parameters' ||
      (text.match(/^[ \t]*(?:#+[ \t]*)?\[JOB\]/gim) || []).length !== 1)
    throw Error('Expected one [JOB] request with operation and parameters only.');
  return recipe;
}

function originAt(panel, model) {
  if (panel.isDisposed || !model || !['code','markdown'].includes(model.type) ||
      model.getMetadata('wb')?.rule !== undefined || !panel.context.path)
    throw Error('Choose a Code or Markdown cell without a Rule designation in a named notebook.');
  return {cell:model.id, type:model.type, text:model.sharedModel.getSource(),
    path:panel.context.path, rules:JSON.stringify(rows(panel))};
}

function sameOrigin(panel, model, snapshot) {
  const list = panel.content.model?.cells;
  if (!list || panel.isDisposed || panel.content.activeCell?.model !== model) return false;
  const item = originAt(panel, model);
  return item.cell === snapshot.cell && item.type === snapshot.type &&
    item.text === snapshot.text && item.path === snapshot.path && item.rules === snapshot.rules;
}

async function originKey(origin) {
  return {cell:origin.cell, type:origin.type, sha256:await sha256(origin.text), rules:await sha256(origin.rules)};
}

function checkRecipe(recipe, catalog) {
  const selected = catalog.find(r => r.operation === recipe.operation);
  if (!selected || Object.keys(recipe.parameters).sort().join() !== Object.keys(selected.parameters).sort().join())
    throw Error('This calculation or parameter set is not registered. No job started.');
  for (const [k,d] of Object.entries(selected.parameters)) {
    const n = recipe.parameters[k];
    if (!Number.isFinite(n) || (d.type === 'integer' && !Number.isSafeInteger(n)) || n < d.minimum || n > d.maximum)
      throw Error(k + ' must be ' + (d.type === 'integer' ? 'an integer ' : '') + 'from ' + d.minimum + ' to ' + d.maximum + '.');
  }
  return selected;
}

function panelsFor(job, artifact, numbers) {
  const kind = job.recipe.operation;
  const free = kind === 'free_diffusion';
  const last = free && numbers.rows.at(-1);
  const decimal = x => Number(x.toPrecision(6));
  const stats = free ?
    ('At ' + decimal(last[0]) + ' s the mean squared displacement is ' + decimal(last[1]) +
      ' ± ' + decimal(last[2]) + ' µm² (sample SE, independent paths). The analytic value is ' +
      decimal(last[3]) + ' µm². The self correlation is ' + decimal(last[4]) + ' ± ' + decimal(last[5]) +
      ' (analytic ' + decimal(last[6]) + '). Unbounded 3D diffusion with no interactions. Times share paths.') :
    ('The integral is ' + decimal(numbers.integral) + ' (analytic ' + decimal(numbers.analytic_integral) +
      ', absolute error ' + decimal(numbers.absolute_error) + ').');
  const short = job.id.slice(2,10);
  const name = 'wb_data_' + short;
  // JSON is always a quoted inert literal. A deliberate later Run loads
  // this snapshot, checks its bytes and never repeats the simulation.
  const code = [
    '# Sandbox job ' + job.id + ' · saved data only',
    'import hashlib, json',
    '_wb_json = ' + JSON.stringify(artifact.data),
    'if hashlib.sha256(_wb_json.encode("ascii")).hexdigest() != ' + JSON.stringify(artifact.sha256) + ':',
    '    raise ValueError("The saved data have changed")',
    name + ' = json.loads(_wb_json)',
    free ? name + '["columns"], ' + name + '["rows"][-1]' : name + '["integral"]'
  ].join('\n');
  return [{kind:'markdown',source:'**' + (free ? 'Free diffusion' : 'Exponential decay') + '** · sandbox result\n\n' +
    stats + '\n\nParameters · `' + JSON.stringify(job.recipe.parameters) + '`\n\nJob `' + job.id +
    '` · SHA-256 `' + artifact.sha256 + '`\n\nThe next cell loads the saved data into `' + name + '`.'},
    {kind:'code',source:code}];
}

function curve(numbers, free) {
  const box = element('figure');
  box.style.margin = '10px 0';
  const canvas = element('canvas');
  canvas.width = 708; canvas.height = 300;
  canvas.style.cssText = 'width:100%;height:auto;background:#faf9f5;border-radius:4px';
  const ctx = canvas.getContext('2d');
  const points = free ? numbers.rows : numbers.series.x.map((x,i) => [x,numbers.series.y[i]]);
  const maxY = Math.max(...points.map(r => free ? Math.max(r[1], r[3]) : r[1])) || 1;
  const maxX = points.at(-1)[0] || 1;
  ctx.lineWidth = 2; ctx.strokeStyle = '#b7c8c7';
  ctx.beginPath(); ctx.moveTo(98,18); ctx.lineTo(98,248); ctx.lineTo(676,248); ctx.stroke();
  ctx.fillStyle = '#182e36'; ctx.font = '20px sans-serif'; ctx.textAlign = 'right';
  ctx.fillText(String(Number(maxY.toPrecision(3))),90,31);
  ctx.fillText('0',90,253); ctx.fillText('0',105,277);
  ctx.fillText(String(Number(maxX.toPrecision(4))),682,277);
  ctx.textAlign = 'center'; ctx.fillText(free ? 'Time (s)' : 'x',388,284);
  for (const k of free ? [1,3] : [1]) {
    ctx.beginPath(); ctx.lineWidth = 4;
    ctx.strokeStyle = k===1 ? '#155d62' : '#bc5416'; ctx.setLineDash(k===1?[]:[12,8]);
    points.forEach((v,i) => ctx[i?'lineTo':'moveTo'](98+v[0]*578/maxX,248-226*v[k]/maxY));
    ctx.stroke();
  }
  const label = free ? 'MSD (µm²) · simulated (solid) and 6Dt (dashed)' : 'Exponential integrand';
  canvas.setAttribute('role','img'); canvas.setAttribute('aria-label',label);
  box.append(canvas, element('figcaption', label));
  return box;
}

function download(job, artifact) {
  const a = element('a'), url = URL.createObjectURL(new Blob([artifact.data],{type:'application/json'}));
  a.href = url; a.download = job.id + '.json'; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}

export function sandboxJobs(wb, api, baseUrl) {
  const panel = wb.panel, book = panel.content;
  const box = disclosure('Sandbox Jobs');
  box.className = 'wb-jobs';
  const msg = element('p'), list = element('div'), fields = element('div'), action = element('div');
  const jobs = element('div'), usage = element('div'), hint = element('p');
  const review = element('section'), log = element('section');
  msg.setAttribute('role','status');
  const controls = disclosure('New calculation', usage, fields, action, review);
  const tell = text => {msg.textContent=text;};
  let timer, counter=0, context, busy=false, loading=null, view=0, picker, generation=0, requestPending=null;
  const origins = new Map(), applied = new Set();
  const valid = c => c && c === context && panel.context.path===c.path && c.epoch===wb.epoch && !panel.isDisposed;
  const check = c => { if (!valid(c)) throw Error('The notebook or connection changed. Reopen Sandbox Jobs.'); };
  const safe = fn => async () => {
    try { await fn(); } catch(error) { tell(error.message); }
  };
  async function rpc(c, body) {
    check(c);
    const answer = await api('study',{epoch:c.epoch, action:'sandbox-job',data:{book:c.book,...body}});
    check(c);
    if (answer.schema !== schema || answer.book !== c.book)
      throw Error('The response belongs to another job service or notebook.');
    return answer;
  }
  function release() {
    clearTimeout(timer);
    counter++; view++; generation++; context=null; loading=null;
    requestPending=null; origins.clear();
    for (const node of [usage,fields,action,review,jobs,log]) node.replaceChildren();
    tell('');
  }
  panel.context.pathChanged?.connect(release);
  panel.disposed.connect(release);

  async function preview(c, item) {
    const turn = ++view;
    log.replaceChildren(element('p','Verifying saved data…'));
    const {job,artifact} = await rpc(c,{verb:'read', id:item.id});
    if (turn !== view) return;
    if (job.id!==item.id || job.state!=='succeeded' || job.operation!==item.operation ||
        job.request!==item.request || !hex.test(job.request) ||
        JSON.stringify(job.origin)!==JSON.stringify(item.origin) ||
        JSON.stringify(job.recipe)!==JSON.stringify(item.recipe) ||
        !artifact || typeof artifact.data!=='string' || bytes(artifact.data)!==artifact.bytes ||
        artifact.bytes>98304 || !hex.test(artifact.sha256) || await sha256(artifact.data)!==artifact.sha256)
      throw Error('The saved data or job binding changed. No cells were added.');
    check(c);
    if (turn!==view) return;
    checkRecipe(job.recipe,c.catalog);
    const numbers = JSON.parse(artifact.data);
    const parts = panelsFor(job,artifact,numbers);
    const model = book.activeCell?.model;
    const insert = button('Insert result below original', safe(async () => {
      if (insert.disabled) return;
      insert.disabled=true;
      try {
        check(c);
        const snapshot=originAt(panel,model);
        const key=await originKey(snapshot);
        check(c);
        if (turn!==view || !panel.isVisible || !sameOrigin(panel,model,snapshot) ||
            !Object.keys(key).every(k=>key[k]===job.origin[k]) ||
            (origins.has(job.id) && origins.get(job.id)!==model) || model.readOnly ||
            model.getMetadata('editable')===false || book.activeCell.readOnly ||
            [...wb.cards.values()].some(x=>x.anchor?.model===model && !x.closed && !x.finished && !x.received) ||
            applied.has(job.id)) throw Error('Select the unchanged request cell and review this job again.');
        insertReviewed(panel,model.sharedModel,parts,
          {id:job.id,origin:key.cell,type:'sandbox',sha256:artifact.sha256},()=>applied.add(job.id));
        tell('Added below the original. No code ran. Notebook Undo reverts both cells.');
      } finally {insert.disabled=applied.has(job.id);}
    }));
    const current = model && job.origin.cell===model.id;
    insert.disabled=!current || applied.has(job.id);
    log.replaceChildren(element('h3','Saved result · '+job.id.slice(2,10)),curve(numbers,job.recipe.operation==='free_diffusion'),
      previewParts([parts[0]]),disclosure('Review data cell · no computation',source(parts[1].source)),
      button('Download JSON',()=>download(job,artifact)),insert,
      element('p', current ? 'Inserts the summary and an unexecuted data cell. The next Run loads only saved numbers.' :
        'Select original cell '+job.origin.cell+' and review again to insert.'),
      disclosure('Receipt',source(JSON.stringify({...job,artifact:{...artifact,data:undefined}},null,2))),
      button('Close preview',()=>{view++;log.replaceChildren();}));
    log.scrollIntoView({block:'nearest'});
  }

  function render(c, result) {
    const fragment = document.createDocumentFragment();
    let live=0;
    for (const job of result.jobs) {
      if (!jobId.test(job.id)) throw Error('Invalid job receipt.');
      const item=element('article',undefined,'wb-card');
      item.dataset.job=job.id;
      const title=c.catalog.find(o=>o.operation===job.recipe.operation)?.title || job.recipe.operation;
      item.append(element('strong',title),element('p',job.id.slice(2,10)+' · '+job.state+
        (terminal.has(job.state)?'':' · '+Math.floor(job.progress*100)+'%')));
      const detail=disclosure('Request · '+job.origin.cell,source(job.id+'\n'+job.created_at+'\n'+JSON.stringify(job.recipe.parameters)));
      detail.open=!!jobs.querySelector('[data-job="'+job.id+'"] details[open]');
      item.append(detail);
      if (job.state==='succeeded') item.append(button('Review result',safe(()=>preview(c,job))));
      if (!terminal.has(job.state)) {
        live++;
        const progress = element('progress'); progress.max=1; progress.value=job.progress;
        item.append(progress,button('Cancel job',safe(async()=>{
          if (!window.confirm('Cancel sandbox job '+job.id.slice(2,10)+'? Completed work is retained.')) return;
          const answer=await rpc(c,{verb:'cancel',id:job.id});
          tell('Job '+job.id.slice(2,10)+' · '+answer.job.state);
          await refresh(c);
        })));
      }
      fragment.append(item);
    }
    jobs.replaceChildren(fragment);
    hint.textContent=result.pause?'Queue held. Check the original worker or Profile with the operator.':
      live?'Your study remains available. Results stay here until you review them.':
      result.jobs.length?'Saved preset calculations for this Notebook. Select a result to inspect it.':'No preset calculations in this notebook yet.';
    if (live && !result.pause && box.open) timer=setTimeout(()=>safe(()=>refresh(c))(),1500);
  }

  async function refresh(c) {
    clearTimeout(timer);
    const sequence=++counter;
    const result=await rpc(c,{verb:'list'});
    if (sequence!==counter) return;
    if (result.pause && !result.catalog) throw Error('The job service needs operator attention.');
    c.catalog=result.catalog;
    render(c,result);
    if (!picker || !usage.contains(picker) || !c.edit) build(c);
    return result;
  }

  function build(c) {
    picker=choice(c.catalog.map(o=>[o.operation,o.title]));
    const header=element('p');
    const inputs=new Map();
    const invalidate = () => {generation++;review.replaceChildren();};
    function edit(recipe) {
      invalidate();
      const entry=recipe ? checkRecipe(recipe,c.catalog) : c.catalog.find(o=>o.operation===picker.value);
      picker.value=entry.operation;
      header.textContent=entry.scientific_scope;
      fields.replaceChildren(); inputs.clear();
      for (const [name,rule] of Object.entries(entry.parameters)) {
        const input=element('input');
        input.type='number'; input.min=rule.minimum; input.max=rule.maximum;
        input.step=rule.type==='integer'?'1':'any'; input.required=true;
        input.value=recipe ? recipe.parameters[name] : rule.default;
        input.oninput=invalidate;
        fields.append(labelled(name+(rule.unit?' ('+rule.unit+')':''),input));
        inputs.set(name,input);
      }
    }
    const current=()=>({operation:picker.value,parameters:Object.fromEntries([...inputs].map(([k,input])=>[k,input.valueAsNumber]))});
    function readCell(){
      const text=book.activeCell?.model?.sharedModel.getSource()||'';
      const recipe=proposalOf(text);
      if (!recipe) throw Error('Use # [JOB] followed by the JSON recipe on one line, or set parameters here.');
      edit(recipe);
      tell('Read the marked recipe. Review it before starting.');
    }
    c.edit=edit;
    picker.onchange=()=>edit();
    usage.replaceChildren(labelled('Calculation',picker),header,button('Read [JOB] from cell',safe(readCell)));
    edit();

    async function prepare(){
      invalidate();
      const model=book.activeCell?.model, origin=originAt(panel,model);
      const recipe=current(), serial=++generation;
      checkRecipe(recipe,c.catalog);
      const marked=proposalOf(origin.text);
      if (marked) {
        checkRecipe(marked,c.catalog);
        if (marked.operation!==recipe.operation ||
          Object.keys(recipe.parameters).some(k=>recipe.parameters[k]!==marked.parameters[k]))
          throw Error('The marked parameters differ. Use Read [JOB] from cell or select another origin.');
      }
      const key=await originKey(origin);
      const storage='wb-job:'+baseUrl+':'+c.book+':'+await sha256(JSON.stringify([key,recipe]));
      check(c);
      if (!sameOrigin(panel,model,origin) || serial!==generation) throw Error('The selection changed. Review again.');
      let pending=requestPending?.storage===storage && requestPending?.operation;
      try { pending=pending || sessionStorage.getItem(storage); } catch { /* list and in-memory key remain */ }
      const operation=pending || crypto.randomUUID();
      const specification={verb:'submit',operation,origin:key,recipe};
      const submit=button(pending?'Recover same submission':'Queue calculation',safe(async()=>{
        if (busy) return;
        check(c);
        if (serial!==generation || !panel.isVisible || !sameOrigin(panel,model,origin) ||
            JSON.stringify(current())!==JSON.stringify(recipe))
          throw Error('The original cell, parameters or rules changed. Review again.');
        busy=submit.disabled=true;
        requestPending={storage,operation};
        try { sessionStorage.setItem(storage,operation); } catch { /* never store input or data */ }
        try {
          const answer=await rpc(c,specification);
          if (!jobId.test(answer.job?.id) || answer.job.operation!==operation ||
              !Object.keys(key).every(k=>key[k]===answer.job.origin[k]) ||
              answer.job.recipe.operation!==recipe.operation ||
              !Object.keys(recipe.parameters).every(k=>recipe.parameters[k]===answer.job.recipe.parameters[k]))
            throw Error('Wrong job receipt.');
          try { sessionStorage.removeItem(storage); } catch { /* server list is authoritative */ }
          requestPending=null;
          origins.set(answer.job.id,model);
          tell((answer.receipt==='replayed'?'Recovered ':'Queued ')+answer.job.id+'. You can keep using the same study.');
          if (serial===generation) {invalidate();controls.open=false;}
          try { await refresh(c); }
          catch { tell('Submission acknowledged. Use Refresh jobs to reconnect.'); }
        } catch(error) {
          submit.textContent='Recover same submission';
          throw Error(error.message+' Refresh jobs first. Recovery uses the same operation ID.');
        } finally {busy=submit.disabled=false;}
      }));
      submit.className='wb-primary';
      const scale=recipe.operation==='free_diffusion' ?
        (recipe.parameters.walkers*recipe.parameters.steps).toLocaleString()+' independent-path steps' :
        recipe.parameters.steps.toLocaleString()+' integration intervals';
      review.replaceChildren(element('strong','Original cell · '+key.cell),
        element('p',scale+'. One sandbox worker. Only bounded parameters and identity digests are sent. No model or kernel call.'),
        source('# [JOB] '+JSON.stringify(recipe)),submit,button('Back',invalidate));
    }
    action.replaceChildren(button('Review calculation',safe(prepare)));
  }

  async function load() {
    if (valid(context) && context.catalog) {await refresh(context);return context;}
    if (context && !valid(context)) release();
    if (!loading) loading=(async()=>{
      await panel.context.ready;
      if (!wb.epoch) await wb.load();
      const path=panel.context.path;
      if (!path || !wb.epoch) throw Error('Open a named notebook on an admitted Workbench server.');
      const c={path,epoch:wb.epoch,book:await sha256('wb.job.v1\n'+baseUrl+'\n'+path)};
      if (panel.isDisposed || panel.context.path!==path) throw Error('Open the original notebook again.');
      context=c;
      try {await refresh(c);}
      catch(error) {throw Error('Sandbox Jobs unavailable on this connection. '+error.message);}
      return c;
    })().finally(()=>{loading=null;});
    return loading;
  }
  async function open(cell) {
    await wb.open();
    if (!box.open) box.open=true;
    box.scrollIntoView({block:'start'});
    try {
      const c=await load();
      if (cell && !cell.isDisposed && book.activeCell===cell) {
        const proposal=proposalOf(cell.model.sharedModel.getSource());
        if (proposal) {c.edit(proposal);controls.open=true;tell('Review the marked parameters. No job started.');}
        else if (!jobs.childElementCount && project.section.hidden) controls.open=true;
      }
    } catch (error) { tell(error.message); }
  }
  box.ontoggle=()=>{
    if (!box.open) {clearTimeout(timer);return;}
    if (!loading) safe(async()=>{await load();if (!jobs.childElementCount && project.section.hidden) controls.open=true;})();
  };
  list.append(button('Refresh jobs',safe(load)),hint,jobs);
  const project = projectJobs(wb,box,{originAt,originKey,sameOrigin});
  box.append(project.section,msg,controls,log,list);
  return {box,open,project};
}
