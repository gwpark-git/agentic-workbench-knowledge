// Results stay in the study until a user explicitly chooses a file and its original cell.
import {button, disclosure, element, sha256, source} from './view';
import {projectProtocol} from './studies';
import {rows} from './rules';
import {insertReviewed} from './cellReturns';

const jobId = /^p-[0-9a-f]{32}$/;
const digest = /^[0-9a-f]{64}$/;
const filename = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,112}\.(json|csv|tsv|txt|png|npz|npy|dat|md|log|py|c|h|cpp|hpp|sh)$/;
const pending = job => ['queued','running','cancelling'].includes(job.state);
const fields = ['id','operation','request'];

function checkJob(job, expected) {
  if (!jobId.test(job?.id) || !digest.test(job?.request) || !Array.isArray(job.artifacts) ||
      (expected && (fields.some(k => job[k] !== expected[k]) ||
        ['cell','type','sha256','rules'].some(k => job.origin?.[k] !== expected.origin?.[k]))))
    throw Error('The saved project receipt changed. Refresh the original study.');
}

async function verifiedFile(job, expected, reply) {
  checkJob(reply.job, job);
  const a = reply.artifact;
  if (reply.job.state !== 'succeeded' || !a || !filename.test(a.name) || !digest.test(a.sha256) ||
      typeof a.data !== 'string' || a.data.length > 5592408 ||
      !['name','bytes','sha256'].every(k => a[k] === expected[k]))
    throw Error('This is not the selected result file.');
  const raw = Uint8Array.from(atob(a.data), c => c.charCodeAt(0));
  const sum = await crypto.subtle.digest('SHA-256', raw);
  const hash = Array.from(new Uint8Array(sum), v => v.toString(16).padStart(2,'0')).join('');
  if (hash !== a.sha256 || raw.length !== a.bytes || a.bytes > 4194304)
    throw Error('The saved bytes do not match the result receipt. No data loaded.');
  return raw;
}

// Never interpolate result text into source or treat it as Markdown, HTML or a program.
function loader(job, file) {
  const name = 'wb_' + job.id.slice(2,10) + '_' + file.sha256.slice(0,6);
  const format = file.name.split('.').at(-1);
  const decoder = format === 'json' ?
    ['import json', name + ' = json.loads(_wb_bytes)'] :
    ['import csv, io', name + ' = list(csv.reader(io.StringIO(_wb_bytes.decode("utf-8-sig"), newline=""), delimiter=' +
       (format === 'tsv' ? '"\\t"' : '","') + '))'];
  const chunks = file.data.match(/.{1,120}/g) || [''];
  const code = [
    '# Saved sandbox data · ' + job.id + ' · ' + file.name,
    'import base64, hashlib',
    '_wb_bytes = base64.b64decode(',
    ...chunks.map(s => '    b"' + s + '"'),
    ', validate=True)',
    'if hashlib.sha256(_wb_bytes).hexdigest() != "' + file.sha256 + '":',
    '    raise ValueError("The saved data have changed")',
    ...decoder, 'del _wb_bytes',
    name + '[:4]' + ' if isinstance(' + name + ', list) else type(' + name + ').__name__'
  ].join('\n');
  return [{kind:'code',source:code}];
}

export function projectJobs(wb, box, {originAt, originKey, sameOrigin}) {
  const panel = wb.panel, studies = wb.studies;
  const section = element('section',undefined,'wb-project-jobs');
  const notice = element('p'), list = element('div'), detail = element('div');
  const tell = text => {notice.textContent = text;};
  notice.setAttribute('role','status');
  let session, timer, request = 0, selected = 0;
  const inserted = new Set();
  const supported = () => studies.capabilities?.transport?.project_jobs === projectProtocol;
  function identity() {
    return JSON.stringify([wb.epoch,panel.context.path,studies.version,studies.bound]);
  }
  function valid(c) {
    return c && c === session && !panel.isDisposed && supported() && box.open &&
      c.key === identity() && c.rules === JSON.stringify(rows(panel));
  }
  function check(c) {
    if (!valid(c)) throw Error('The study, Notebook or Rules changed. Refresh project jobs.');
  }
  function release() {
    clearTimeout(timer);
    session = null; request++; selected++;
    list.replaceChildren(); detail.replaceChildren(); tell('');
  }
  function safe(f) {
    return async () => {
      const was = session;
      try { await f(); }
      catch (error) {
        if (was === session || !was) tell(error.message || 'Check the original project request.');
      }
    };
  }
  async function rpc(c, command, query) {
    check(c);
    const reply = await studies.request('project-' + command, {...c.bound, query});
    check(c);
    if (reply.schema !== projectProtocol || reply.book !== c.book || reply.thread !== c.bound.thread)
      throw Error('The job belongs to another study or Notebook.');
    return reply;
  }
  async function viewFile(c, job, file) {
    const turn = ++selected;
    const model = panel.content.activeCell?.model;
    detail.replaceChildren(element('p','Verifying saved file…'));
    const reply = await rpc(c,'read',{id:job.id,name:file.name});
    const raw = await verifiedFile(job,file,reply);
    check(c);
    if (turn !== selected) return;
    const a = reply.artifact;
    const download = button('Download file',safe(() => {
      check(c);
      if (turn !== selected) return;
      const anchor = element('a'), url = URL.createObjectURL(new Blob([raw],{type:'application/octet-stream'}));
      anchor.href = url; anchor.download = job.id + '-' + a.name; anchor.click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    }));
    detail.replaceChildren(element('strong',a.name + ' · ' + a.bytes.toLocaleString() + ' bytes'),
      source(job.id + '\nSHA-256 ' + a.sha256),download);
    if (/\.(json|csv|tsv|txt|log|md)$/.test(a.name))
      detail.append(disclosure('Plain text preview · first 4 KiB', source(new TextDecoder().decode(raw.slice(0,4096)))));
    if (job.origin && /\.(json|csv|tsv)$/.test(a.name)) {
      const parts = loader(job,a);
      const id = job.id + '/' + a.name;
      const current = job.origin.cell === model?.id;
      const insert = button('Insert data below original',safe(async () => {
        if (insert.disabled) return;
        insert.disabled = true;
        try {
          check(c);
          const origin = originAt(panel,model);
          const key = await originKey(origin);
          check(c);
          if (turn !== selected || inserted.has(id) || !panel.isVisible || !sameOrigin(panel,model,origin) ||
              !Object.keys(key).every(k => key[k] === job.origin[k]) || model.readOnly ||
              model.getMetadata('editable') === false || panel.content.activeCell.readOnly ||
              [...wb.cards.values()].some(x => x.anchor?.model === model && !x.closed && !x.finished && !x.received))
            throw Error('Select the unchanged request cell and review the original file again.');
          insertReviewed(panel,model.sharedModel,parts,
            {id,origin:key.cell,type:'project-data',sha256:a.sha256},() => inserted.add(id));
          tell('Saved data added below the request. Run the new cell to load the table. Undo reverts insertion.');
        } finally { insert.disabled = inserted.has(id); }
      }));
      insert.disabled = !current || inserted.has(id);
      detail.append(element('p',current ? 'Adds one unexecuted Python cell. Run loads saved data only. CSV and TSV retain text fields.' :
        'Select original cell ' + job.origin.cell + ' and reopen this file to insert it.'),
        disclosure('Review data loader',source(parts[0].source)),insert);
    } else detail.append(element('p','Download only. Direct insertion requires a cell request and a JSON, CSV or TSV result.'));
    detail.append(button('Close file',() => {selected++;detail.replaceChildren();}));
    detail.scrollIntoView({block:'nearest'});
  }
  async function inspect(c, job) {
    const turn = ++selected;
    const reply = await rpc(c,'read',{id:job.id});
    checkJob(reply.job,job);
    if (turn !== selected) return;
    const {program,inputs,stdout,...receipt} = reply.job;
    detail.replaceChildren(element('strong',job.step + ' · ' + receipt.state),
      disclosure('Command · text only',source(program.script)),
      disclosure('Selected inputs and receipt',source(JSON.stringify({...receipt,inputs},null,2))),
      element('p',receipt.note || 'Log tail · data only'),source(stdout || 'No saved log.'),
      button('Close receipt',() => {selected++;detail.replaceChildren();}));
    detail.scrollIntoView({block:'nearest'});
  }
  function render(c, jobs) {
    const fragment = document.createDocumentFragment();
    for (const job of jobs) {
      checkJob(job);
      const row = element('article',undefined,'wb-card');
      row.dataset.project = job.id;
      row.append(element('strong',job.step + ' · ' + job.state),source(job.id),
        element('p',job.origin ? 'Request cell ' + job.origin.cell : 'Ask · study request'),
        button('Inspect job',safe(() => inspect(c,job))));
      if (job.state === 'succeeded')
        for (const file of job.artifacts) row.append(button('Review ' + file.name,safe(() => viewFile(c,job,file))));
      if (job.note) row.append(element('p',job.note));
      if (pending(job) && job.state !== 'cancelling')
        row.append(button('Cancel calculation',safe(async () => {
          check(c);
          if (!window.confirm('Stop this project calculation?\n\n' + job.id)) return;
          const answer = await rpc(c,'cancel-submit',{id:job.id});
          checkJob(answer.job,job);
          await refresh();
        })));
      fragment.append(row);
    }
    list.replaceChildren(fragment);
  }
  async function refresh() {
    clearTimeout(timer);
    section.hidden = !supported();
    if (section.hidden || panel.isDisposed || !box.open) return release();
    if (!valid(session)) {
      release();
      if (!studies.bound || studies.changing) return tell('Connect to your study and refresh to see its project jobs.');
      const c = {key:identity(),bound:{...studies.bound},rules:JSON.stringify(rows(panel))};
      session = c;
      c.ready = sha256('wb.project.v1\n' + panel.context.path);
    }
    const c = session, seq = ++request;
    try {
      c.book = await c.ready;
      const {jobs} = await rpc(c,'list',{});
      if (seq !== request) return;
      render(c,jobs);
      tell(jobs.length ? 'Completion never inserts a cell. Choose a saved file to review.' :
        'No project jobs in this study. Ask for a calculation in a cell or in Ask.');
      if (jobs.some(pending)) timer = setTimeout(safe(refresh),3500);
    } catch (error) {
      if (seq === request) {
        list.replaceChildren();detail.replaceChildren();selected++;
        tell(error.message || 'Check the original project request.');
      }
    }
  }
  function sync() {
    section.hidden = !supported();
    if (panel.isDisposed || !box.open || section.hidden) { release(); return; }
    if (session?.key !== identity() && !studies.changing) safe(refresh)();
  }
  studies.jobUpdate = () => { if (box.open) safe(refresh)(); };
  section.hidden = true;
  section.append(element('h3','Project calculations'),
    element('p','For requested Python or C++ work in a private sandbox copy. No direct source edits or Notebook execution. You can continue in this study.'),
    button('Refresh project jobs',safe(refresh)),notice,detail,list);
  panel.context.pathChanged?.connect(release);
  panel.disposed.connect(release);
  box.addEventListener('toggle',() => box.open ? safe(refresh)() : release());
  return {section,sync,refresh:safe(refresh)};
}
