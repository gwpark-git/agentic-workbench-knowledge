// Delayed returns never target the current selection. Each insertion is an
// explicit, single native Notebook transaction after checking the original.
import {Clipboard} from '@jupyterlab/apputils';
import {element, source, button, disclosure} from './view';

const opener = /^ {0,3}(`{3,}|~{3,})(.*)$/;
const fenced = /^ {0,3}(?:`{3,}|~{3,})/m;
const recoveryMessage = 'Review the complete original. No cell was changed.';

// Only promote a closed, top-level, explicitly Python fence. Keep everything
// else as Markdown. Do not guess a language from prose or an unlabeled fence.
export function splitPython(text) {
  if (!fenced.test(text)) return null;
  let start = 0, offset = 0, block = null;
  const parts = [];
  const add = (kind, raw) => {
    if (raw.trim()) parts.push({kind, source:raw});
  };
  for (const raw of text.match(/[^\n]*\n|[^\n]+$/g) || []) {
    const line = raw.replace(/\r?\n$/, '');
    if (block) {
      const match = line.match(opener);
      if (match && !match[2].trim() && match[1][0] === block.marker[0] &&
          match[1].length >= block.marker.length) {
        if (block.python) {
          const code = text.slice(block.content, offset);
          if (!code.trim() || fenced.test(code)) return null;
          add('markdown', text.slice(start,block.at));
          add('code', code);
          start = offset + raw.length;
        }
        block = null;
      }
    } else {
      const match = line.match(opener);
      if (match) block = {marker:match[1], at:offset, content:offset+raw.length,
        python:match[1].length + match[2].length === line.length &&
          /^(python|python3|py)$/i.test(match[2].trim())};
    }
    if (parts.length > 16) return null;
    offset += raw.length;
  }
  if (block || !parts.length) return null;
  add('markdown', text.slice(start));
  return parts.length <= 16 ? parts : null;
}

function checkParts(parts) {
  // A verified, explicitly typed sequence may exceed the 16-part fence heuristic.
  return Array.isArray(parts) && parts.length > 0 && parts.length <= 64 &&
    parts.every(p => p && ['markdown','code'].includes(p.kind) &&
      typeof p.source === 'string' && p.source.trim() && (p.kind !== 'code' || !fenced.test(p.source)));
}

// Use the application's own cell clipboard. Never write to the OS clipboard,
// the running kernel or the user's notebook. Paste remains a separate command.
export function copyCells(parts, status) {
  if (!checkParts(parts)) throw Error('Review the original answer before copying.');
  const cells = parts.map(({kind,source}) => ({
    cell_type:kind, source, metadata:{},
    ...(kind === 'code' ? {outputs:[], execution_count:null} : {})
  }));
  const clipboard = Clipboard.getInstance();
  clipboard.clear();
  clipboard.setData('application/vnd.jupyter.cells', cells);
  status('Copied to this Jupyter tab. Select the destination cell, press Esc, then V to paste below. No code ran.');
}

// History never becomes a live edit. Offer copying only when both the
// server-validated preview and the literal stored typed response agree.
export function historyCells(text, preview, operation) {
  let doc;
  try { doc = JSON.parse(text); } catch { return null; }
  if (doc?.schema !== 'wb.jupyter.cell-response.v2' || doc.edit_id !== operation) return null;
  const r = doc.result;
  if (r?.kind === 'cells' && checkParts(r.cells)) {
    const expected = r.cells.map(p => (p.kind === 'code' ? 'Code' : 'Markdown') + '\n' + p.source).join('\n\n');
    return expected === preview ? r.cells : null;
  }
  if (['code','markdown'].includes(r?.kind) && r.source === preview && checkParts([r])) return [r];
  return null;
}

export function previewParts(parts) {
  const box = element('div', undefined, 'wb-return-preview');
  for (const [i,p] of parts.entries()) {
    box.append(element('strong', (i+1) + ' · ' + (p.kind === 'code' ? 'Code · not run' : 'Markdown')), source(p.source));
  }
  return box;
}

// Commit once, without an await after the last check. Never set activeCellIndex,
// focus, save or call the kernel. A thrown observer can follow a committed write.
export function insertReviewed(panel, original, parts, receipt, claimed) {
  const model = panel.content.model, shared = model?.sharedModel;
  const where = shared?.cells.indexOf(original) ?? -1;
  if (where < 0 || !checkParts(parts) || model.collaborative || panel.isDisposed ||
      !panel.context.contentsModel?.writable || typeof shared.insertCells !== 'function' ||
      shared.cells.filter(c => c.id === original.id).length !== 1)
    throw Error('Review requires the original writable, non-collaborative notebook.');
  if (shared.cells.some(c => c.getMetadata('wb_return')?.id === receipt.id))
    throw Error('This return is already in the notebook.');
  const meta = model.getMetadata?.('kernelspec');
  const language = meta?.language || model.getMetadata?.('language_info')?.name || model.defaultKernelLanguage;
  if (parts.some(p=>p.kind==='code') && ((language && !/^python3?$/i.test(language)) || meta?.name==='python2'))
    throw Error('Use a Python 3 notebook to insert Python cells. You can still review the source.');
  const cells = parts.map((p,index) => ({
    id:crypto.randomUUID(), cell_type:p.kind, source:p.source,
    metadata:{wb_return:{...receipt,index}, ...(p.kind === 'code' ? {scrolled:false} : {})},
    ...(p.kind === 'code' ? {execution_count:null, outputs:[]} : {})
  }));
  claimed();
  shared.undoManager?.stopCapturing();
  try { shared.insertCells(where+1,cells); }
  catch { /* Inspect below. Never repeat an uncertain structural write. */ }
  finally { shared.undoManager?.stopCapturing(); }
  for (const [i,entry] of cells.entries()) {
    const actual = shared.cells[where+i+1];
    if (actual?.id !== entry.id || actual.cell_type !== entry.cell_type ||
        actual.getSource() !== entry.source || actual.getMetadata('wb_return')?.id !== receipt.id)
      throw Error('Application uncertain. Inspect the notebook and use Undo if necessary.');
    const widget = panel.content.widgets.find(w => w.model.sharedModel === actual);
    if (widget && entry.cell_type === 'markdown') widget.rendered = false;
  }
}

export function returnsFor(value) {
  if (value.parts) return {parts:value.parts, kind:'typed'};
  const text = value.source ?? value.text;
  if (typeof text !== 'string' || value.kind === 'clarification' || !fenced.test(text)) return null;
  const parts = splitPython(text);
  // A response marked Code with embedded prose or unclassified fences must
  // never go through the ordinary one-cell automatic edit path.
  return parts ? {parts, kind:'fences'} : {parts:null,kind:'ambiguous'};
}

export function showParts(wb, card, box) {
  const proposal = card.sequence, anchor = card.anchor;
  const original = card.value.source ?? card.value.text;
  if (typeof card.value.review_notice === 'string') {
    box.append(element('p', card.value.review_notice));
    box.append(disclosure('Reviewed answer', source(original)));
  } else {
    box.append(disclosure('Original answer', source(original)));
  }
  if (!checkParts(proposal.parts)) {
    box.append(element('p', 'Unclassified code fences. ' + recoveryMessage));
    return;
  }
  box.append(element('p', proposal.kind === 'typed' ? 'Separate cells · review in order' :
    'Python fences detected · check the proposed split'), previewParts(proposal.parts));
  if (!anchor || card.submittedPlacement === 'card' || card.placement === 'card' ||
      card.value.edit_id !== card.id) {
    box.append(element('p', recoveryMessage));
    return;
  }
  const insert = () => {
    try {
      if (card.insertionClaimed || !wb.canContinue(card) || anchor.model.getMetadata('wb')?.rule ||
          wb.panel.context.path !== card.returnPath ||
          !wb.panel.isVisible || wb.panel.content.activeCell?.model !== anchor.model ||
          [...wb.cards.values()].some(other => other !== card && !other.closed && !other.finished &&
            !other.received && other.anchor?.model === anchor.model))
        throw Error('Select the unchanged original request cell to add these cells.');
      insertReviewed(wb.panel, anchor.shared, proposal.parts, {id:card.id, origin:anchor.id, type:'response'},
        () => { card.insertionClaimed = true; wb.syncPlacement(card); });
      card.applied = true;
      wb.markFinished(card);
      wb.state(card, 'Inserted below original · no code ran. Use Notebook Undo to revert.');
    } catch (error) { wb.state(card, error.message); }
  };
  // Keep the familiar end-of-review shortcut alongside the persistent toolbar.
  card.footerInsert = button('Insert reviewed cells below original', insert);
  box.append(card.footerInsert, element('small','Leaves the request intact. Code stays unexecuted.'));
  wb.offerPlacement(card, proposal.parts, insert);
}
