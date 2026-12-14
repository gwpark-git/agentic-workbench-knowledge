// Reviewed, local selections from the open Notebook. No filesystem or kernel requests.
import {sha256, bytes} from './view';
import {withoutReference} from './conventions';

function rowsFor(panel, target, kind, ids) {
  const list = panel.content.model?.cells;
  if (panel.isDisposed || !list) throw Error('This notebook is no longer open.');
  const rows = [];
  const found = new Set();
  let targetOrder = -1;
  for (let order = 0; order < list.length; order++) {
    const model = list.get(order);
    if (model === target) targetOrder = order;
    if (model !== target && (kind === 'current' || (kind === 'selected' && !ids.has(model.id)))) continue;
    if (kind === 'preceding' && targetOrder >= 0 && order > targetOrder) continue;
    if (!model.id || found.has(model.id) || !['code', 'markdown', 'raw'].includes(model.type))
      throw Error('The selected source contains an unsupported type or ambiguous cell identity.');
    found.add(model.id);
    rows.push({order, model});
  }
  if (targetOrder < 0 || (kind === 'selected' && [...ids].some(id => !found.has(id))))
    throw Error('A selected cell is no longer in this notebook. Review the selection.');
  return {rows, targetOrder};
}

export async function captureScope(panel, target, kind, selectedCellIds = []) {
  if (!['current', 'preceding', 'selected', 'entire'].includes(kind)) throw Error('Unknown source scope.');
  const ids = new Set(selectedCellIds);
  const {rows, targetOrder} = rowsFor(panel, target, kind, ids);
  let changed = false;
  const onChange = (_, delta) => { if (delta.sourceChange) changed = true; };
  const snapshots = rows.map(({model, order}) => ({
    model, order, shared: model.sharedModel, text: model.sharedModel.getSource()
  }));
  function release() {
    for (const {shared} of snapshots) shared.changed.disconnect(onChange);
  }
  function valid(verifyAbsoluteOrder = false) {
    if (changed) return false;
    try {
      const now = rowsFor(panel, target, kind, ids).rows;
      return now.length === snapshots.length && snapshots.every(({model, shared, text, order}, i) =>
        now[i].model === model && model.sharedModel === shared && shared.getSource() === text &&
        (!verifyAbsoluteOrder || now[i].order === order));
    } catch { return false; }
  }
  for (const {shared} of snapshots) shared.changed.connect(onChange);
  try {
    const cells = await Promise.all(snapshots.filter(s => s.model !== target).map(async s => ({
      cell_id: s.model.id, cell_type: s.model.type, order: s.order, source: withoutReference(s.text), sha256: await sha256(withoutReference(s.text))
    })));
    if (!valid(true)) throw Error('Cell sources changed while preparing the preview. Review the selection again.');
    return {manifest: {kind, target_order: targetOrder, cells, consent: 'this-request'}, valid, release};
  } catch (error) { release(); throw error; }
}

function cleanDiagnostic(text) {
  // Remove terminal control sequences before presenting plain text. Review still applies to every line.
  return redactDiagnostic(text.replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)/g, '')
    .replace(/\x1b\[[0-?]*[ -/]*[@-~]/g, '').replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f]/g, '')
    .replace(/(?:[A-Za-z]:[\\/]|\/)(?:[^\s"'<>:()]+[\\/])*[^\s"'<>:()]+/g, '[path]'));
}

function redactDiagnostic(text) {
  return text.replace(/\bBearer\s+[^\s,;"']+/gi, 'Bearer [redacted]')
    .replace(/\b((?:api[_-]?key|token|password|secret|authorization)\s*[:=]\s*)(?:["'][^"'\n]*["']|[^\s,;]+)/gi, '$1[redacted]')
    .replace(/\b(?:sk-[\w-]{12,}|gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})\b/g, '[redacted]');
}

function visibleError(model) {
  const outputs = model.outputs;
  for (let i = outputs.length - 1; i >= 0; i--) {
    const row = outputs.get(i);
    if (row.type === 'error') return row;
  }
  return null;
}

export function trackEvaluationOutput(panel, limits = () => null) {
  const context = panel.sessionContext;
  const runs = new Map();
  let kernel;
  const onMessage = (_, event) => {
    const msg = event.msg;
    if (event.direction === 'send' && msg.header.msg_type === 'execute_request') {
      const cellId = msg.metadata?.cellId;
      const models = panel.content.model?.cells;
      if (!cellId || !models || msg.header.session !== kernel.clientId || typeof msg.content.code !== 'string') return;
      for (let i = 0; i < models.length; i++) {
        if (models.get(i).id !== cellId) continue;
        while (runs.size >= 24) runs.delete(runs.keys().next().value);
        runs.set(msg.header.msg_id, {cellId, reference:crypto.randomUUID(),
          sourceHash:sha256(msg.content.code), stdout:'', stdoutBytes:0, omitted:false});
        break;
      }
    } else if (event.direction === 'recv') {
      const run = runs.get(msg.parent_header?.msg_id);
      if (!run || msg.parent_header.session !== kernel.clientId) return;
      const cap = limits();
      const expanded = cap?.expanded && cap.attachment_bytes;
      if (msg.header.msg_type === 'stream' && msg.content.name === 'stdout' && typeof msg.content.text === 'string' && !run.omitted) {
        run.stdoutBytes += bytes(msg.content.text);
        if (run.stdoutBytes > (expanded || 8192)) { run.omitted = true; run.stdout = ''; }
        else run.stdout += msg.content.text;
      }
      if (msg.header.msg_type === 'execute_reply' && msg.content.status === 'error') {
        const reply = msg.content;
        if (typeof reply.ename === 'string' && typeof reply.evalue === 'string' && Array.isArray(reply.traceback) &&
            reply.traceback.every(line => typeof line === 'string') &&
            bytes(reply.ename) + bytes(reply.evalue) + reply.traceback.reduce((n, line) => n + bytes(line), 0) <= (expanded || 16384))
          run.reply = reply;
      }
    }
  };
  const clear = () => runs.clear();
  const change = () => {
    kernel?.anyMessage?.disconnect(onMessage);
    clear();
    kernel = context?.session?.kernel;
    kernel?.anyMessage?.connect(onMessage);
  };
  const status = (_, value) => { if (['restarting', 'autorestarting', 'dead'].includes(value)) clear(); };
  context?.kernelChanged.connect(change);
  context?.statusChanged.connect(status);
  change();
  return {
    output(id, cellId) {
      const run = runs.get(id);
      return run?.cellId === cellId ? {...run} : null;
    },
    latest(cellId) {
      return [...runs.values()].reverse().find(run => run.cellId === cellId);
    },
    dispose() {
      context?.kernelChanged.disconnect(change);
      context?.statusChanged.disconnect(status);
      kernel?.anyMessage?.disconnect(onMessage);
      clear();
    }
  };
}

export async function captureError(panel, cell, evaluation = null) {
  if (panel.isDisposed || cell?.model?.type !== 'code') throw Error('Select a Code cell with an execution error.');
  const model = cell.model;
  const visible = visibleError(model);
  if (!visible) throw Error('This cell has no visible execution error. You can still ask about its source.');
  const outputs = model.outputs;
  const shared = model.sharedModel;
  const currentSource = shared.getSource();
  const sessionContext = panel.sessionContext;
  const kernel = sessionContext?.session?.kernel;
  const future = cell.outputArea?.future;
  const request = future?.msg;
  let changed = false;
  const mark = () => { changed = true; };
  const onSource = (_, delta) => { if (delta.sourceChange) mark(); };
  const onStatus = (_, status) => { if (['restarting', 'autorestarting', 'dead'].includes(status)) mark(); };
  shared.changed.connect(onSource);
  outputs.changed.connect(mark);
  sessionContext?.kernelChanged.connect(mark);
  sessionContext?.statusChanged.connect(onStatus);
  const release = () => {
    shared.changed.disconnect(onSource);
    outputs.changed.disconnect(mark);
    sessionContext?.kernelChanged.disconnect(mark);
    sessionContext?.statusChanged.disconnect(onStatus);
  };
  function stillPresent() {
    const list = panel.content.model?.cells;
    if (!list) return false;
    for (let i = 0; i < list.length; i++) if (list.get(i) === model) return true;
    return false;
  }
  const valid = () => !changed && !panel.isDisposed && !cell.isDisposed && stillPresent() &&
    model.sharedModel === shared && shared.getSource() === currentSource && visibleError(model) === visible &&
    cell.outputArea?.future === future && sessionContext?.session?.kernel === kernel;
  try {
    let source = visible.toJSON();
    const observed = evaluation?.latest(model.id);
    const current_source_sha256 = await sha256(currentSource);
    const observedHash = observed?.sourceHash ? await observed.sourceHash : null;
    let proven = false;
    let matched = false;
    let output = null;
    if (kernel && future && !future.isDisposed && request?.header?.msg_type === 'execute_request' &&
        request.metadata?.cellId === model.id && request.header.session === kernel.clientId &&
        typeof request.content?.code === 'string') {
      // Only a settled future can be current. Never wait for a long-running kernel from the preview.
      const reply = await Promise.race([future.done, Promise.resolve(null)]).catch(() => null);
      if (reply?.header?.msg_type === 'execute_reply' && reply.content?.status === 'error' &&
          reply.parent_header?.msg_id === request.header.msg_id && reply.parent_header.session === request.header.session &&
          !future.isDisposed) {
        source = reply.content;
        proven = true;
        matched = request.content.code === currentSource;
        if (matched) output = evaluation?.output(request.header.msg_id, model.id) || null;
      }
    }
    if (!proven && observed?.reply && observedHash === current_source_sha256 &&
        observed.reply.ename === source.ename && observed.reply.evalue === source.evalue &&
        observed.reply.execution_count === model.executionCount) {
      source = observed.reply;
      matched = proven = true;
      output = observed;
    }
    if (typeof source.ename !== 'string' || typeof source.evalue !== 'string' ||
        !Array.isArray(source.traceback) || !source.traceback.every(line => typeof line === 'string'))
      throw Error('This kernel did not provide a readable exception. Review its output locally.');
    if (bytes(source.ename) + bytes(source.evalue) + source.traceback.reduce((n, line) => n + bytes(line), 0) > 4 * 1024 * 1024)
      throw Error('This diagnostic exceeds the local preview memory limit (4 MiB). No diagnostic was attached.');
    const error = {
      schema: 'wb.jupyter.execution-error.v1', cell_id: model.id, origin: proven ? 'kernel_reply' : 'saved_error',
      provenance: proven ? (matched ? 'matched' : 'stale') : 'unknown',
      ename: cleanDiagnostic(source.ename), evalue: cleanDiagnostic(source.evalue),
      traceback: source.traceback.flatMap(line => cleanDiagnostic(line).split('\n'))
    };
    if (proven) error.execution_ref = output?.reference || crypto.randomUUID();
    if (output && !output.omitted && output.stdout) {
      const outputText = cleanDiagnostic(output.stdout);
      if (outputText.trim()) error.execution_output = outputText;
    }
    if (matched) {
      error.current_source_sha256 = current_source_sha256;
      error.executed_source_sha256 = current_source_sha256;
    }
    const current = () => valid() && (!observed || evaluation.latest(model.id) === observed);
    if (!current()) throw Error('The cell or its execution changed. Open the error preview again.');
    return {error, current_source_sha256, outputObserved: Boolean(output),
      sourceNeedsReview: redactDiagnostic(currentSource) !== currentSource,
      outputOmitted: Boolean(output?.omitted), valid:current, release};
  } catch (failure) { release(); throw failure; }
}
