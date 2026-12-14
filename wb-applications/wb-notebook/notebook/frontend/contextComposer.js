import {captureScope, captureError} from './selection';
import {element, button, labelled, choice, source, disclosure, bytes} from './view';

// The live model and the reviewed draft belong to this panel. Every disclosure
// is opt-in. The bridge independently validates the encoded parts and identity.
export class ContextComposer {
  constructor(owner) {
    this.owner = owner;
    this.scope = choice([['current', 'Current cell'], ['preceding', 'Preceding cells'],
      ['selected', 'Selected cells'], ['entire', 'Entire notebook']]);
    this.selected = element('div');
    this.sourceNote = element('p');
    this.sourcePreview = element('div');
    this.includeSources = button('Include these sources once', () => {
      if (!this.checkReady(this.sources, true)) return;
      this.owner.revision++; this.sourcesApproved = true;
      this.sourceNote.textContent = 'Source selection approved for ' + this.owner.cellDestinationLabel() + '.';
      this.owner.updateBudget();
    });
    this.includeSources.hidden = true;
    this.reviewSources = button('Preview sources', () => this.previewSources());
    this.sourceControls = element('div');
    this.sourceControls.append(labelled('Sources to consult', this.scope), this.selected,
      this.reviewSources, this.sourcePreview, this.includeSources, this.sourceNote);
    this.scope.onchange = () => {
      this.resetSources(); this.listSelections(); this.owner.invalidate();
    };
    this.errorCell = choice([]);
    this.errorCell.onchange = () => { this.resetError(); this.owner.invalidate(); };
    this.errorPreview = element('div');
    this.errorNote = element('p');
    this.errorBox = disclosure('Execution error', labelled('Error from cell', this.errorCell),
      button('Preview execution error', () => this.previewError()), this.errorPreview, this.errorNote);
    this.node = element('div');
    this.node.append(this.sourceControls, this.errorBox);
  }

  checkReady(capture, strict = false) {
    if (!this.owner.hasCellDestination() || !capture?.valid(strict)) {
      this.owner.notice('Connect to the intended destination and preview the current selection again.');
      return false;
    }
    return true;
  }

  invalidate() {
    this.sourcesApproved = false;
    this.approvedError = null;
    if (this.sources) this.sourceNote.textContent = 'Review the sources and include them for this request.';
    if (this.diagnostic) this.errorNote.textContent = 'Review the diagnostic and include it for this request.';
  }

  resetSources() {
    this.scopeEdit = (this.scopeEdit || 0) + 1;
    this.sources?.release(); this.sources = null; this.sourcesApproved = false;
    this.sourcePreview.replaceChildren(); this.includeSources.hidden = true;
    this.sourceNote.textContent = '';
  }

  resetError() {
    this.errorEdit = (this.errorEdit || 0) + 1;
    this.diagnostic?.release(); this.diagnostic = null; this.approvedError = null;
    this.errorPreview.replaceChildren(); this.errorNote.textContent = '';
  }

  bind(anchor, enabled) {
    this.resetSources(); this.resetError(); this.anchor = anchor;
    this.node.hidden = !enabled || !anchor;
    this.scope.value = 'current';
    this.listSelections();
    this.errorBox.open = false;
    this.errorCell.replaceChildren();
    if (this.node.hidden) return;
    const models = this.owner.panel.content.model.cells;
    for (let i = 0; i < models.length; i++) {
      const m = models.get(i);
      if (m.type === 'code') this.errorCell.add(new Option('Cell ' + (i + 1) + ' · ' + m.id, m.id));
    }
    if (anchor.type === 'code') this.errorCell.value = anchor.id;
    this.errorBox.hidden = !this.errorCell.options.length;
  }

  listSelections() {
    this.selected.replaceChildren();
    this.reviewSources.hidden = this.scope.value === 'current';
    if (!this.anchor || this.scope.value !== 'selected') return;
    const models = this.owner.panel.content.model.cells;
    for (let i = 0; i < models.length; i++) {
      const m = models.get(i);
      if (m === this.anchor.model) continue;
      const check = element('input');
      check.type = 'checkbox'; check.value = m.id;
      check.onchange = () => { this.resetSources(); this.owner.invalidate(); };
      const label = element('label', undefined, 'wb-check');
      label.append(check, document.createTextNode('Cell ' + (i + 1) + ' · ' + m.type + ' · ' + m.id));
      this.selected.append(label);
    }
  }

  async previewSources() {
    this.resetSources(); this.owner.invalidate();
    const version = this.scopeEdit;
    try {
      const selected = [...this.selected.querySelectorAll('input:checked')].map(input => input.value);
      const capture = await captureScope(this.owner.panel, this.anchor.model, this.scope.value, selected);
      if (version !== this.scopeEdit) { capture.release(); return; }
      const issue = this.owner.studySourceIssue(capture.manifest, this.anchor.original);
      if (issue) { capture.release(); this.sourceNote.textContent = issue; return; }
      this.sources = capture;
      for (const row of capture.manifest.cells)
        this.sourcePreview.append(disclosure('Cell ' + (row.order + 1) + ' · ' + row.cell_type + ' · ' +
          bytes(row.source) + ' bytes', source(row.source)));
      this.sourceNote.textContent = 'Includes the current target plus ' + capture.manifest.cells.length + ' read-only reference cells.';
      this.includeSources.hidden = false; this.owner.updateBudget();
    } catch (error) { if (version === this.scopeEdit) this.owner.notice(error.message); }
  }

  async previewError() {
    this.errorBox.open = true; this.resetError(); this.owner.invalidate();
    const version = this.errorEdit;
    try {
      const widget = this.owner.panel.content.widgets.find(w => w.model.id === this.errorCell.value);
      if (!widget) throw Error('This Code cell is no longer available.');
      const capture = await captureError(this.owner.panel, widget);
      if (version !== this.errorEdit) { capture.release(); return; }
      this.diagnostic = capture;
      const e = capture.error;
      const provenance = {matched: 'Current run · source matches', stale: 'Source changed since this run',
        unknown: 'Historical error · executed source unknown'};
      const type = element('input'); type.value = e.ename;
      const message = element('textarea'); message.value = e.evalue;
      type.oninput = message.oninput = () => this.owner.invalidate();
      this.errorPreview.append(element('p', provenance[e.provenance]), labelled('Exception type', type),
        labelled('Error message', message));
      const trace = disclosure('Select traceback lines'); const lines = [];
      for (const line of e.traceback) {
        const check = element('input'); check.type = 'checkbox';
        check.setAttribute('aria-label', 'Include traceback line ' + (lines.length + 1));
        const edit = element('textarea'); edit.rows = 1; edit.value = line;
        edit.setAttribute('aria-label', 'Traceback line ' + (lines.length + 1));
        edit.oninput = check.onchange = () => this.owner.invalidate();
        const row = element('div', undefined, 'wb-trace'); row.append(check, edit); trace.append(row);
        lines.push([check, edit]);
      }
      if (lines.length) this.errorPreview.append(trace);
      this.errorPreview.append(button('Include error once', () => {
        if (!this.checkReady(capture)) return;
        if (!type.value.trim()) { this.owner.notice('Enter the reviewed exception type.'); return; }
        this.owner.revision++; this.approvedError = {...e, ename:type.value, evalue:message.value,
          traceback:lines.filter(([check]) => check.checked).map(([,edit]) => edit.value)};
        this.errorNote.textContent = 'Included for ' + this.owner.cellDestinationLabel() + ' · ' +
          this.approvedError.traceback.length + ' traceback lines.';
        this.owner.updateBudget();
      }), button('Remove error', () => { this.resetError(); this.owner.invalidate(); }));
      this.errorNote.textContent = 'Review the diagnostic before including it.';
    } catch (error) { if (version === this.errorEdit) this.errorNote.textContent = error.message; }
  }

  selection() {
    if (this.scope.value !== 'current' && (!this.sourcesApproved || !this.sources?.valid(true)))
      throw Error('Preview and include the current source selection before sending.');
    if ((this.diagnostic || this.errorPreview.childElementCount) && (!this.approvedError || !this.diagnostic?.valid()))
      throw Error('Preview and include this execution error, or remove it before sending.');
    let error = this.approvedError;
    if (error && (this.anchor.id === error.cell_id || this.sources?.manifest.cells.some(c => c.cell_id === error.cell_id))) {
      const sha = this.diagnostic.current_source_sha256;
      if (sha) error = {...error, current_source_sha256: sha,
        ...(error.provenance === 'matched' ? {executed_source_sha256:sha} : {})};
    }
    return {scope:this.sources?.manifest, error};
  }

  detach() {
    const guards = [this.sources, this.diagnostic].filter(Boolean);
    this.sources = null; this.diagnostic = null;
    this.sourcesApproved = false; this.approvedError = null;
    if (guards.length) {
      this.sourceNote.textContent = this.scope.value === 'current' ? '' : 'Preview again to include sources in another request.';
      this.errorNote.textContent = this.errorPreview.childElementCount ? 'Preview again to include the error in another request.' : '';
    }
    return guards;
  }
}
