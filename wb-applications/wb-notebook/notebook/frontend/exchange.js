import {choice, disclosure, element, labelled, sha256, source} from './view';
import {rows} from './rules';

// Cache lookup references only. Every new use resolves the recorded operation
// again, including after a lost reply. No client-supplied answer is forwarded.
export class Exchange {
  constructor(visitors, act) {
    this.visitors = visitors;
    this.list = choice([]);
    this.list.multiple = true;
    this.list.size = 5;
    this.preview = source('');
    this.hint = element('p');
    this.list.onchange = () => this.resetPreview();
    this.node = disclosure('Peer exchange and transcript',
      element('p', 'Select replies in the list. Review shows the exact text. Use Ask for your challenge and select one other open visit as recipient. Each send releases one complete reply.'),
      labelled('Available replies', this.list),
      act('Review selected replies', () => this.review()),
      this.preview,
      act('Send reviewed reply with Ask', () => this.challenge()),
      act('Save reviewed replies below selected cell', () => this.record()),
      this.hint);
  }

  resetPreview() {
    this.preview.textContent = this.hint.textContent = '';
    this.reviewed = null;
  }

  render() {
    const v = this.visitors, s = v.studies;
    this.node.hidden = !(s.exchangeEnabled && s.rulePath && v.scope());
    const key = this.node.hidden ? null : v.operationKey() + ':replies:' + s.initialRuleRevision;
    if (this.key === key) return;
    this.key = key;
    this.resetPreview();
    this.list.replaceChildren();
    if (key) for (const ref of JSON.parse(sessionStorage.getItem(key) || '[]')) this.append(ref);
  }

  append(ref) {
    if ([...this.list.options].some(o => o.value === ref.operation)) return;
    const label = [this.list.length + 1, ref.individual, ref.source, ref.operation.slice(0,8)].join(' · ');
    const option = new Option(label, ref.operation);
    option.ref = ref;
    this.list.add(option);
  }

  async capture(value) {
    this.render();
    const key = this.key;
    if (!key) return;
    for (let row of value.visits || [value]) {
      const operation = row.run?.operation;
      if (!operation || row.run.state !== 'completed') continue;
      if (!row.individual) row = await this.visitors.request('status', {visit:row.visit, operation});
      const answer = row.run?.result?.answer;
      if (!row.group || !row.individual || !answer || row.run.operation !== operation ||
          row.run.state !== 'completed') continue;
      const hash = await sha256(answer);
      if (key !== this.key || !this.visitors.scope()) throw Error('Reconnect to the original visit.');
      this.append({visit:row.visit, operation, group:row.group, source:row.source,
        individual:row.individual, sha256:hash});
    }
    sessionStorage.setItem(key, JSON.stringify([...this.list.options].map(o => o.ref)));
  }

  async resolve(refs) {
    const resolved = [];
    for (const ref of refs) {
      const row = await this.visitors.request('status', {visit:ref.visit, operation:ref.operation});
      const text = row.run?.result?.answer;
      if (row.run?.state !== 'completed' || !text || row.run.operation !== ref.operation ||
          ['individual','source','group','visit'].some(k => row[k] !== ref[k]) ||
          await sha256(text) !== ref.sha256) throw Error('The original reply is unavailable or has changed.');
      resolved.push(text);
    }
    return resolved;
  }

  selection() {
    return [...this.list.selectedOptions].map(o => o.ref);
  }

  async review() {
    this.resetPreview();
    const refs = this.selection(), key = this.key, s = this.visitors.studies;
    if (!refs.length) throw Error('Choose at least one reply.');
    const anchor = s.panel.content.activeCell?.model.sharedModel;
    if (!anchor) throw Error('Select the intended insertion cell.');
    const layout = snapshot(s.panel);
    const answers = await this.resolve(refs);
    if (key !== this.key || JSON.stringify(refs) !== JSON.stringify(this.selection()))
      throw Error('Selection changed during review.');
    this.preview.textContent = refs.map((r,i) =>
      r.individual + ' · ' + r.source + ' · ' + r.operation + '\n' + answers[i]).join('\n\n');
    this.reviewed = {refs, key, answers, anchor, layout, revision:s.initialRuleRevision,
      scope:this.visitors.scope()};
    this.hint.textContent = refs.length + ' of ' + this.list.length +
      ' available replies selected. Recording saves the notebook, including pending edits.';
  }

  async validated() {
    const r = this.reviewed, s = this.visitors.studies;
    if (!r || r.key !== this.key || r.scope !== this.visitors.scope() ||
        JSON.stringify(r.refs) !== JSON.stringify(this.selection()) ||
        r.revision !== await sha256(JSON.stringify(rows(s.panel))))
      throw Error('Review the selection under the current Notebook rules first.');
    return r;
  }

  async challenge() {
    const v = this.visitors, r = await this.validated();
    const targets = [...v.visits.selectedOptions], question = v.studies.question.value.trim();
    if (!question || r.refs.length !== 1 || targets.length !== 1 || targets[0].dataset.state !== 'open' ||
        targets[0].value === r.refs[0].visit || v.discussion.size || v.studies.excerpt.value)
      throw Error('Use one reply, one other open visit and an Ask question. Clear additional excerpts.');
    const target = targets[0], ref = r.refs[0];
    if (!window.confirm('Send the reviewed reply by ' + ref.individual + ' to ' + target.text +
                        ' with this question?\n\n' + question)) return;
    await v.mutate('ask', {visit:target.value, question, quote:ref, revision:r.revision});
    this.hint.textContent = 'Review the response in the list or inspect its status under Visiting agents.';
  }

  async record() {
    const r = await this.validated(), v = this.visitors, s = v.studies;
    const panel = s.panel, path = panel.context.path, shared = panel.content.model.sharedModel;
    const data = await v.request('transcript', {items:r.refs, revision:r.revision});
    if (data.revision !== r.revision || data.items?.length !== r.refs.length)
      throw Error('The release did not match all selected replies.');
    const cells = [];
    for (const [i, ref] of r.refs.entries()) {
      const item = data.items[i];
      if (!item || Object.keys(ref).some(k => item[k] !== ref[k]) || item.answer !== r.answers[i] ||
          await sha256(item.answer) !== ref.sha256) throw Error('Reply differs from the preview.');
      cells.push(transcriptCell(ref, item.answer));
    }
    if (r !== await this.validated()) throw Error('Review placement again.');
    const index = shared.cells.indexOf(r.anchor);
    if (index < 0 || panel.content.activeCell?.model.sharedModel !== r.anchor ||
        path !== panel.context.path || r.layout !== snapshot(panel) || panel.context.isDisposed ||
        r.scope !== v.scope() || s.panel.context.model.readOnly)
      throw Error('Notebook changed. Review placement again.');
    const matches = saved => cells.every((cell, i) => {
      const actual = saved[index + 1 + i];
      return actual?.id === cell.id && actual.cell_type === 'markdown' &&
        Object.entries(cell.metadata.wb_visit).every(([k,v]) => actual.metadata?.wb_visit?.[k] === v) &&
        (Array.isArray(actual.source) ? actual.source.join('') : actual.source) === cell.source;
    });
    const present = shared.cells.some(c => cells.some(cell => c.id === cell.id));
    if (present && (!matches(shared.cells.map(c => c.toJSON())) ||
        cells.some(cell => shared.cells.filter(c => c.id === cell.id).length !== 1)))
      throw Error('A selected reply is already recorded or edited. Check existing cells.');
    if (!present) {
      shared.undoManager?.stopCapturing();
      try { shared.insertCells(index + 1, cells); }
      finally { shared.undoManager?.stopCapturing(); }
    }
    if (!matches(shared.cells.map(c => c.toJSON()))) throw Error('Inspect the insertion before retrying.');
    this.hint.textContent = 'Save not yet verified. Check existing cells before repeating.';
    // A previous save may have succeeded even when its reply was lost.
    // Reconcile those IDs from Contents before asking Jupyter for a second write.
    if (!present) await panel.context.save();
    const saved = await s.contents.get(path, {content:true, type:'notebook'});
    if (panel.context.path !== path || r.scope !== v.scope() ||
        !matches(shared.cells.map(c => c.toJSON())) ||
        saved.content?.cells?.[index]?.id !== r.anchor.id || !matches(saved.content.cells) ||
        cells.some(cell => saved.content.cells.filter(c => c.id === cell.id).length !== 1))
      throw Error('The saved transcript could not be verified. Inspect existing cells.');
    this.hint.textContent = 'Verified ' + cells.length + ' saved replies against the reviewed originals.';
    if (panel.context.model.dirty)
      this.hint.textContent += ' The document still has unsaved state. Inspect it before saving again.';
    this.reviewed = null;
  }
}

function snapshot(panel) {
  return JSON.stringify(panel.content.model.sharedModel.cells.map(c => [c.id, c.cell_type, c.getSource()]));
}

// Literal Markdown preserves all supplied bytes without rendering HTML, external
// images, or a code block closed by a fence from a visitor.
export function transcriptCell(ref, answer) {
  const title = [ref.individual, ref.source].map(x => x.replace(/[^\p{L}\p{N}_. -]/gu,' ')).join(' · ');
  let length = 3;
  for (const match of answer.matchAll(/`+/g)) length = Math.max(length, match[0].length + 1);
  const fence = '`'.repeat(length);
  return {id:'wb-' + ref.operation, cell_type:'markdown', metadata:{wb_visit:{...ref}},
    source:'### ' + title + '\n\n' + fence + 'text\n' + answer + '\n' + fence};
}
