import {linkedWork} from './linked';
import {sandboxJobs} from './sandboxJobs';
import {returnsFor, showParts, copyCells} from './cellReturns';
import {hasActiveRules, registerRuleCommands} from './rules';
import {registerDocumentation} from './documentation';
import {editorialOnly, promptSource} from './conventions';
import {answerEvidence} from './continuity';
import {Studies} from './studies';
import {ProfileActions} from './profileActions';
import {ContextComposer} from './contextComposer';
import {captureScope, captureError, trackEvaluationOutput} from './selection';
import {activityPanel} from './activity';
import {parseCSV, csvExcerpt} from './csv';
import styleReferences from '../wb_jupyter/style_references.json';
import { registerStarter } from './starter';
import { IDefaultFileBrowser } from '@jupyterlab/filebrowser';
import { ICommandPalette } from '@jupyterlab/apputils';
import { Widget } from '@lumino/widgets';
import { INotebookTracker } from '@jupyterlab/notebook';
import { ServerConnection } from '@jupyterlab/services';
import { element, button, labelled, choice, disclosure, source, explanation, diff, sha256, bytes, installStyle } from './view';

const labels = { ask: 'Ask a question', edit: 'Edit cell', explain: 'Explain this cell', preset: 'Run preset',
  workspace: 'Run Workbench task' };
const styles = styleReferences.map(ref => ({...ref, match: new RegExp(ref.pattern, 'i')}));
const starters = {
  code: ['Improve numerical stability while preserving the variables and units.', 'Improve the scientific visualization using my style.', 'Create an interactive numerical demonstration.', 'Improve readability without changing the calculation.'],
  markdown: ['Expand this explanation for a student seeing the concept for the first time.', 'Improve the mathematical explanation and retain the notation.'],
  explain: ['Explain this cell step by step.', 'Review the scientific and mathematical assumptions.']
};
const editsSource = kind => kind === 'edit' || kind === 'generate';
const generationLabels = {quick:'wb-Q · Quick', deep:'wb-D · Deep', full:'wb-F · Full Context'};
const legacyLimits = {message_bytes:32768, fragment_count:8, fragment_bytes:16384, attachment_bytes:16384, logical_request_bytes:65536};
const legacyStudyLimits = {...legacyLimits, message_bytes:16384, logical_request_bytes:16384, http_body_bytes:100000};
const settings = ServerConnection.makeSettings();
async function api(op, body) {
  const url = settings.baseUrl.replace(/\/$/, '') + '/wb-jupyter/' + op;
  const response = await ServerConnection.makeRequest(url, { method: 'POST',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }, settings);
  if (!response.ok) {
    if (response.status === 404) throw Error('The Notebook server extension is not loaded. Open the configured Workbench server.');
    const detail = await response.json().catch(() => ({}));
    throw Error(detail.message || 'Request failed. Check authentication and the server connection.');
  }
  return response.json();
}

function anchor(panel, cell) {
  if (!cell || !['markdown', 'code'].includes(cell.model.type)) throw Error('Select a Code or Markdown cell first.');
  const model = cell.model, shared = model.sharedModel;
  const a = { panel, cell, model, shared, id: model.id, type: model.type, original: shared.getSource(),
    changed: false, generation: 0, removed: false };
  const onChange = (_sender, delta) => { if (delta.sourceChange) { a.changed = true; a.generation++; a.onEdited?.(); } };
  // Indexed model lookup also works when cell widgets are virtualized.
  const list = panel.content.model.cells;
  const trackList = () => {
    for (let i = 0; i < list.length; i++) if (list.get(i) === model) return;
    a.removed = true;
  };
  list.changed.connect(trackList);
  shared.changed.connect(onChange);
  a.release = () => { shared.changed.disconnect(onChange); list.changed.disconnect(trackList); };
  return a;
}

function locate(a) {
  if (!a || a.panel.isDisposed || a.removed) return null;
  const list = a.panel.content.model?.cells;
  if (!list) return null;
  let match, count = 0;
  for (let i = 0; i < list.length; i++) {
    const model = list.get(i);
    if (model.id === a.id) { match = model; count++; }
  }
  return count === 1 && match === a.model && match.type === a.type ? match : null;
}

function writable(a) {
  return locate(a) && a.panel.context.contentsModel?.writable === true &&
    !a.model.readOnly && !a.cell.readOnly && a.model.getMetadata('editable') !== false;
}

class NotebookWorkbench {
  constructor(app, panel) {
    this.app = app; this.panel = panel; this.notebookRef = crypto.randomUUID();
    this.cards = new Map(); this.pending = new Set(); this.choices = new Map(); this.revision = 0; this.connection = null; this.destinations = [];
    this.connectionChange = 0; this.nextOrder = 0; this.groups = new WeakMap(); this.limits = legacyLimits;
    this.studyCellLimits = legacyStudyLimits;
    this.evaluation = trackEvaluationOutput(panel, () => this.dataLimits());
    this.widget = new Widget({ node: element('div', undefined, 'wb-pane') });
    this.widget.id = 'wb-' + this.notebookRef;
    this.widget.title.label = 'Workbench';
    this.widget.title.caption = 'Research and teaching tools';
    app.shell.add(this.widget, 'right', { rank: 650 });
    const tb = new Widget({node: element('div', undefined, 'wb-toolbar')});
    this.toggle = button('Workbench', () => this.open());
    tb.node.append(this.toggle);
    panel.toolbar.insertItem(0, 'wb-notebook', tb);
    this.interaction = 0;
    const scroller = panel.content.outerNode;
    this.interactionChanged = () => { this.interaction++; };
    this.manualScroll = () => { this.interactionChanged(); this.lastScroll = performance.now(); };
    scroller?.addEventListener('wheel', this.manualScroll, {capture:true, passive:true});
    scroller?.addEventListener('touchmove', this.manualScroll, {capture:true, passive:true});
    for (const type of ['pointerdown','keydown','compositionstart'])
      panel.node.addEventListener(type, this.interactionChanged, true);
    this.build();
    this.cacheKey = 'wb-notebook-tickets:' + settings.baseUrl + ':' + panel.context.path;
    panel.disposed.connect(() => {
      scroller?.removeEventListener('wheel', this.manualScroll, true);
      scroller?.removeEventListener('touchmove', this.manualScroll, true);
      for (const type of ['pointerdown','keydown','compositionstart'])
        panel.node.removeEventListener(type, this.interactionChanged, true);
      this.interactionChanged();
      for (const card of this.cards.values()) {
        this.releaseCard(card);
      }
      for (const dismiss of this.choices.values()) dismiss();
      this.evaluation.dispose();
      this.context.bind(null, false); this.draftAnchor?.release(); this.widget.dispose(); tb.dispose();
    });
  }

  async open(kind, cell) {
    // Notebook 7 toggles an already-open right sidebar tab on activation.
    if (!this.widget.isVisible || !this.widget.node.getClientRects().length) {
      this.app.shell.activateById(this.widget.id);
    }
    if (!this.epoch) await this.load();
    if (kind) {
      this.setMode(kind, cell);
      if (this.cellRoute === 'study') this.managedCellTools.open = true;
    }
  }

  notice(message) { this.noticeNode.textContent = message; }

  async load() {
    if (this.loading) return this.loading;
    this.loading = (async () => {
      try {
        const opt = await api('options', {});
        const accountId = opt.account?.user_id || '';
        const accountChanged = this.accountId !== accountId;
        if (this.epoch && (this.epoch !== opt.epoch || accountChanged)) {
          this.disconnect(false);
          if (this.cellRoute === 'study') this.cellDestinationChanged();
        }
        this.accountId = accountId;
        this.epoch = opt.epoch;
        this.linked.configure(opt.linked_notebook);
        this.generation = opt.generation === true;
        this.studyInstructions = opt.study_cell_instructions === true;
        this.studyCellLimits = opt.study_cell_capacity || legacyStudyLimits;
        const mixed = opt.managed_studies === true && opt.destinations.length > 0;
        let route = opt.managed_studies === true ? 'study' : 'conversation';
        if (mixed) {
          route = !accountChanged && !this.routeChoice.hidden ? this.cellRoute : '';
          try { route = sessionStorage.getItem(this.routeKey()) ?? route; }
          catch { /* Keep the active connection choice in memory. */ }
          if (!['study', 'conversation'].includes(route)) route = '';
        }
        this.routeChoice.hidden = !mixed;
        this.setCellRoute(route);
        this.updateBudget();
        this.profileActions.configure(opt);
        await this.studies.configure(opt);
        this.receiptRecovery = opt.receipt_recovery === true;
        this.destinationRegistration.hidden = opt.destination_registration !== true;
        const accountRole = this.effectiveStudyLimits().role || opt.account?.role;
        this.accountNote.textContent = opt.account ? opt.account.user_id + ' · ' + accountRole : '';
        this.updateBudget();
        this.accountNote.hidden = !opt.account;
        const workspaceOption = this.mode.querySelector('option[value="workspace"]');
        if (opt.native_tasks && !workspaceOption) this.mode.add(new Option(labels.workspace, 'workspace'));
        if (!opt.native_tasks && workspaceOption) {
          if (this.mode.value === 'workspace') this.setMode('ask');
          workspaceOption.remove();
        }
        if (!this.connection) this.installTemplates(opt.templates);
        this.routeNote.textContent = opt.routing || 'Session-default model';
        this.roleNote.textContent = this.boundRole || opt.role || 'Agent role unavailable';
        this.combine.disabled = !opt.single_writer || this.panel.content.model.collaborative;
        if (this.combine.disabled) this.combine.checked = false;
        const remembered = this.rememberedDestination();
        const previous = this.destinations[Number(this.dest.value)] || remembered;
        this.destinations = opt.destinations;
        this.dest.replaceChildren();
        for (const [i, row] of opt.destinations.entries()) {
          this.dest.add(new Option(row.profile + ' · ' + row.thread.slice(0, 8), String(i)));
        }
        let destinationRemoved = false;
        if (previous) {
          const selected = opt.destinations.findIndex(row => row.profile === previous.profile && row.thread === previous.thread);
          if (selected >= 0) this.dest.value = String(selected);
          else { destinationRemoved = true; this.disconnect(); }
        }
        this.linkButton.disabled = !opt.destinations.length;
        this.linkNote.textContent = destinationRemoved ? 'Previous destination is no longer admitted. Choose a current conversation.' :
          this.connection ? this.destinationLabel : opt.agent_note;
        this.presets = opt.presets;
        this.preset.replaceChildren();
        for (const p of this.presets) this.preset.add(new Option(p.label, p.operation));
        this.runnerNote.textContent = opt.runner_note;
        this.presetForm();
        if (!this.restored && (mixed || opt.managed_studies !== true)) { this.restore(); this.restored = true; }
        this.notice('');
        const selected = this.destinations[Number(this.dest.value)];
        if (selected && this.cellRoute === 'conversation' &&
            (this.connection || (remembered?.profile === selected.profile && remembered.thread === selected.thread))) {
          await this.connect(true);
        }
      } catch (err) { if (this.connection) this.disconnect(false); this.notice(err.message); }
      finally { this.loading = null; }
    })();
    return this.loading;
  }

  routeKey() { return this.cacheKey + ':route:' + this.accountId; }

  setCellRoute(route) {
    const changed = this.cellRoute !== route;
    this.cellRoute = route;
    this.routeSelector.value = route;
    this.legacyPanel.hidden = route !== 'conversation';
    this.studies.node.hidden = route !== 'study';
    this.managedCellTools.hidden = route !== 'study';
    const composerHome = route === 'study' ? this.managedCellTools : this.legacyPanel;
    if (this.cellForm.parentNode !== composerHome) composerHome.append(this.cellForm);
    this.templateControl.hidden = route === 'study';
    this.cellForm.hidden = route === 'study' && !this.draftAnchor;
    if (changed) this.cellDestinationChanged();
    this.updateRemovalControls();
  }

  studyDestinationChanged() {
    this.jobs?.project?.sync();
    if (this.cellRoute !== 'study' || this.studies.changing) return;
    const study = this.studies.bound;
    const key = study ? JSON.stringify([study.profile, study.activation, study.thread, study.session]) : '';
    if (this.cellStudyKey === key) return;
    this.cellStudyKey = key;
    this.cellDestinationChanged();
  }

  cellDestinationChanged() {
    this.connectionChange++;
    this.context.bind(this.draftAnchor, this.supportsCellContext());
    this.invalidate();
    this.refreshReceiveLabels();
  }

  invalidate() {
    this.revision++;
    this.included = null; this.branchShareApproval = null;
    this.includeNote.textContent = 'No extra data will be sent.';
    this.context?.invalidate(); this.updateBudget(); this.previewStyles();
  }

  updateBudget() {
    if (!this.budgetNote) return;
    const refs = this.context?.sources?.manifest.cells || [];
    const size = bytes(this.draftAnchor?.original || '') + refs.reduce((n,r) => n + bytes(r.source), 0);
    const errorBytes = this.context?.approvedError ? bytes(JSON.stringify(this.context.approvedError)) : 0;
    const attachment = bytes(this.included || '') + errorBytes;
    const lim = this.limits;
    if (this.cellRoute === 'study') {
      const {fragment_count, fragment_bytes, logical_request_bytes, returned_source_bytes, role} = this.effectiveStudyLimits();
      this.budgetNote.textContent = bytes(this.prompt.value).toLocaleString() + ' B of instruction, ' +
        size.toLocaleString() + ' B of source (' + ((this.draftAnchor ? 1 : 0) + refs.length) + ' cells) and ' +
        attachment.toLocaleString() + ' B of attachments selected.';
      this.routeLimits.textContent = 'Up to ' + fragment_count + ' source cells, ' +
        (fragment_bytes / 1024) + ' KiB per cell, and ' + (logical_request_bytes / 1024) +
        ' KiB of encoded cell context including attachments and request metadata.' +
        (role && returned_source_bytes ? ' ' + role + ' · returned source up to ' +
          returned_source_bytes.toLocaleString() + ' bytes. Model input remaining unknown.' : '');
      return;
    }
    this.budgetNote.textContent = 'Reviewed source (' + ((this.draftAnchor ? 1 : 0) + refs.length) + ' cells) ' + size.toLocaleString() + ' B · data ' + attachment.toLocaleString() +
      ' B · instruction ' + bytes(this.prompt.value).toLocaleString() + ' B. ' +
      (lim.expanded ? 'Expanded route' : 'Legacy route') + ' · logical request limit ' +
      lim.logical_request_bytes.toLocaleString() + ' B. Remaining model input: ' +
      (Number.isFinite(lim.remaining_input_tokens) ? lim.remaining_input_tokens.toLocaleString() + ' tokens.' : 'unknown.') +
      (Number.isFinite(lim.model_context_tokens) ? ' Model window ' + lim.model_context_tokens.toLocaleString() + ' tokens.' : '') +
      ' Rough local estimate for these draft fields only: ' + Math.ceil((size + attachment + bytes(this.prompt.value))/3).toLocaleString() +
      ' tokens (UTF-8 bytes / 3, sensitive to language and encoding; excludes conversation, role, tools, templates and answer).';
    this.routeLimits.textContent = [
      ['Message bytes', lim.message_bytes], ['Context bytes per fragment', lim.fragment_bytes],
      ['Fragment count', lim.fragment_count], ['Attachment bytes', lim.attachment_bytes],
      ['HTTP body bytes', lim.http_body_bytes], ['Returned source bytes', lim.returned_source_bytes]
    ].filter(([,n]) => Number.isFinite(n)).map(([label,n]) => label + ' ' + n.toLocaleString()).join(' · ');
  }

  dataLimits() {
    return this.cellRoute === 'study' ? this.effectiveStudyLimits() : this.limits;
  }

  effectiveStudyLimits() {
    return this.studies?.capabilities?.transport?.cell_capacity || this.studyCellLimits;
  }

  studySourceIssue(scope, target) {
    if (this.cellRoute !== 'study') return '';
    const limit = this.effectiveStudyLimits(), refs = scope?.cells || [];
    if (refs.length + 1 > limit.fragment_count)
      return 'This selection has ' + (refs.length + 1) + ' source cells. The study can send up to ' +
        limit.fragment_count + '. Choose a narrower source selection.';
    if ([target, ...refs.map(row => row.source)].some(text => bytes(text) > limit.fragment_bytes))
      return 'A selected cell exceeds ' + (limit.fragment_bytes / 1024) +
        ' KiB. Choose a narrower source selection or divide the long cell.';
    const size = bytes(target) + refs.reduce((sum, row) => sum + bytes(row.source), 0);
    if (size > limit.logical_request_bytes)
      return 'The selected source alone exceeds ' + (limit.logical_request_bytes / 1024) +
        ' KiB. Choose a narrower source selection.';
    return '';
  }

  installTemplates(rows = []) {
    const old = this.template.value;
    const additional = Array.from(this.extraTemplates?.selectedOptions || [], row => row.value);
    const allowed = new Set((rows || []).map(r => r.id));
    const removed = (old && old !== 'auto' && old !== 'none' && !allowed.has(old)) || additional.some(id => !allowed.has(id));
    if (this.extraTemplates) {
      this.extraTemplates.replaceChildren(...(rows || []).map(r => new Option(r.label || r.id, r.id)));
      for (const option of this.extraTemplates.options) option.selected = !removed && additional.includes(option.value);
      this.extraTemplateBox.hidden = !this.limits.expanded || !rows?.length;
    }
    this.template.replaceChildren(new Option('Automatic', 'auto'), new Option('No templates', 'none'));
    for (const row of rows || []) this.template.add(new Option(row.label || row.id, row.id));
    if (removed) this.template.value = 'none';
    else if ([...this.template.options].some(option => option.value === old)) this.template.value = old;
    this.template.disabled = !this.generation;
    this.previewStyles();
    return removed;
  }

  previewStyles() {
    const text = this.prompt.value + '\n' + (this.draftAnchor?.original || '');
    const selection = this.template?.value || 'auto';
    const excluded = /(?:do not use|do not apply|without|exclude|skip|omit)\s+(?:the\s+)?(?:wb[-_]|plot[-_])|(?:no|without)\s+templates?/i.test(text);
    const matches = styles.filter(ref => selection !== 'none' && !excluded &&
      (selection === 'auto' ? ref.match.test(text) : ref.name === selection));
    this.styleNote.hidden = !matches.length;
    this.styleNote.firstChild.textContent = 'Template reference · ' + matches.map(ref => ref.name).join(', ');
    this.styleText.textContent = matches.map(ref => ref.text).join('\n\n');
    return this.styleText.textContent;
  }

  rememberedDestination(update) {
    if (!this.accountId) return null;
    const key = this.cacheKey + ':destination:' + this.accountId;
    try {
      if (update === null) sessionStorage.removeItem(key);
      else if (update) sessionStorage.setItem(key, JSON.stringify({profile:update.profile, thread:update.thread}));
      else return JSON.parse(sessionStorage.getItem(key));
    } catch { /* The connection can still be selected manually. */ }
    return null;
  }

  showConfiguration(resources, limits) {
    this.configuration.hidden = !limits;
    this.configText.replaceChildren();
    if (!limits) return;
    const line = text => this.configText.append(element('p', text));
    const model = limits.model_settings || {};
    const sources = {native_thread:'connected Thread', operator_preference:'operator policy', role_default:'account role default',
      effective_window:'effective model window', operator_model_context:'operator model profile', unavailable:'unknown'};
    const origin = key => sources[model.sources?.[key]] || 'unknown';
    line('Model · ' + (model.model || 'unknown') + ' · reasoning effort ' + (model.reasoning_effort || 'unknown') +
      ' · source ' + (sources[model.source] || 'unknown'));
    line('Endpoint policy · ' + (limits.role || 'legacy') + ' · request ' + limits.logical_request_bytes.toLocaleString() +
      ' bytes · ' + limits.fragment_count.toLocaleString() + ' context items');
    const labels = {model_window_tokens:'Model window', max_input_tokens:'Input ceiling', reserve_output_tokens:'Output reserve'};
    for (const [key,label] of Object.entries(labels)) {
      const requested = model.requested?.[key], effective = model.effective?.[key] ?? limits[key];
      if (Number.isFinite(requested) || Number.isFinite(effective))
        line(label + ' · ' + (effective?.toLocaleString() || 'unknown') + ' tokens · ' + origin(key) +
          (Number.isFinite(requested) ? ' · policy preference ' + requested.toLocaleString() : ''));
    }
    line('Model limit source · ' + (sources[model.capability_source] || 'unknown') + ' · remaining input ' +
      (Number.isFinite(limits.remaining_input_tokens) ? limits.remaining_input_tokens.toLocaleString() + ' tokens' : 'unknown'));
    if (model.adjustments?.length) line('Adjusted for this model · ' + model.adjustments.map(key => labels[key] || key).join(', '));
    const bounds = {message_bytes:'Message bytes', fragment_bytes:'Context bytes per item', fragment_count:'Context item count',
      logical_request_bytes:'Complete request bytes', attachment_bytes:'Attachment bytes', logical_result_bytes:'Complete result bytes',
      returned_source_bytes:'Returned source bytes', http_body_bytes:'Notebook HTTP body bytes', frame_bytes:'Transport frame bytes'};
    const rows = Object.entries(bounds).filter(([key]) => Number.isFinite(limits[key])).map(([key,label]) =>
      element('div', label + ' · ' + limits[key].toLocaleString() + ' · ' +
        (key === 'http_body_bytes' ? 'Notebook server' : key === 'frame_bytes' ? 'transport protocol' : origin(key))));
    this.configText.append(disclosure('Effective request and result limits', ...rows));
    if (resources) {
      line('Resource scope · ' + resources.scope + ' · ' + resources.status);
      for (const [field,label] of [['project_documents','Project documents'],['template_routes','Template entries'],['destination_guides','Destination-specific guides']]) {
        const entries = resources[field] || [];
        if (entries.length) this.configText.append(disclosure(label + ' (' + entries.length + ')', ...entries.map(value => element('div', value))));
      }
    }
    line('Notebook data and execution errors require approval for each request.');
  }

  disconnect(forget = true) {
    if (forget) this.rememberedDestination(null);
    this.branchBox.hidden = true; this.branchRefs.replaceChildren();
    this.protocol = 1; this.limits = legacyLimits;
    this.connection = null; this.boundTemplates = null; this.boundRole = null; this.roleNote.textContent = 'Agent role unavailable'; this.installTemplates(); this.destinationLabel = ''; this.combine.checked = false; this.resume.checked = false;
    this.refreshReceiveLabels();
    this.showConfiguration(null, null);
    this.toggle.textContent = 'Workbench';
    if (this.cellRoute !== 'study') this.cellDestinationChanged();
    this.linkNote.textContent = 'Disconnected. Choose a conversation.';
  }

  async connect(refresh = false) {
    const row = this.destinations[Number(this.dest.value)];
    if (!row || this.cellRoute !== 'conversation') return;
    const generation = refresh && this.connection ? this.connectionChange : ++this.connectionChange;
    const attempt = this.connectionAttempt = (this.connectionAttempt || 0) + 1;
    this.linkButton.disabled = true; this.linkNote.textContent = 'Connecting…';
    try {
      const result = await api('connect', { epoch: this.epoch, profile: row.profile, thread: row.thread });
      if (generation !== this.connectionChange || attempt !== this.connectionAttempt) return;
      const selected = this.destinations[Number(this.dest.value)];
      if (selected?.thread !== row.thread || selected?.profile !== row.profile) return;
      const same = refresh && this.connection === result.connection;
      if (refresh && this.connection && !same) this.connectionChange++;
      const signature = JSON.stringify([result.capacity, result.resources, result.templates, result.role]);
      const changed = this.configSignature !== signature;
      this.configSignature = signature;
      this.connection = result.connection;
      const earlier = same ? new Set(Array.from(this.branchRefs.selectedOptions, o => o.value)) : null;
      this.branchBox.hidden = !Array.isArray(result.branch_selectors);
      this.branchRefs.replaceChildren(...(result.branch_selectors || []).map(id => new Option(id, id, false, earlier ? earlier.has(id) : true)));
      this.rememberedDestination(row);
      this.protocol = result.notebook_protocol || 1;
      this.limits = {...legacyLimits, ...result.capacity};
      if (!same) this.context.bind(this.draftAnchor, this.protocol >= 2);
      this.boundTemplates = result.templates || [];
      this.boundRole = result.role || 'Agent role unavailable';
      const removed = this.generation && this.installTemplates(this.boundTemplates);
      this.showConfiguration(result.resources, this.limits);
      this.roleNote.textContent = this.boundRole;
      this.routeNote.textContent = result.routing || 'Session-default model';
      this.destinationLabel = row.profile + ' · ' + row.thread.slice(0, 8);
      this.toggle.textContent = 'Workbench · ' + row.profile;
      this.linkNote.textContent = 'Connected to ' + this.destinationLabel;
      if (!same || changed) this.invalidate();
      this.updateBudget();
      this.notice(removed ? 'A selected guide is no longer available. Review Template references before sending.' :
        same && changed ? 'Connection configuration changed. Review the current limits and resources.' : 'Connected. Choose an action below.');
    } catch (err) {
      if (generation === this.connectionChange && attempt === this.connectionAttempt) { this.disconnect(); this.linkNote.textContent = 'Connection failed · ' + err.message; }
    } finally { this.linkButton.disabled = !this.destinations.length; }
  }

  buildDestinationRegistration() {
    const profile = element('input');
    profile.required = true;
    profile.maxLength = 80;
    const thread = element('input');
    thread.required = true;
    thread.maxLength = 64;
    thread.spellcheck = profile.spellcheck = false;
    thread.autocomplete = profile.autocomplete = 'off';
    const register = element('button', 'Register destination');
    register.type = 'submit';
    const status = element('p');
    status.setAttribute('role', 'status');
    const form = element('form');
    form.append(element('p', 'Register an existing Codex conversation that is already bound to this Session Profile.'),
      labelled('Session Profile name', profile), labelled('Codex Thread ID or link', thread), register, status);
    form.addEventListener('submit', async event => {
      event.preventDefault();
      if (register.disabled || !this.epoch) return;
      register.disabled = true;
      profile.readOnly = thread.readOnly = true;
      status.textContent = 'Checking the Profile and Thread…';
      try {
        const result = await api('register-destination', {epoch: this.epoch, profile: profile.value, thread: thread.value});
        if (this.panel.isDisposed) return;
        await this.load();
        const index = this.destinations.findIndex(row => row.profile === result.profile && row.thread === result.thread);
        const prefix = result.changed ? 'Destination registered.' : 'Destination already registered.';
        if (index >= 0) {
          if (!this.connection) this.dest.value = String(index);
          status.textContent = prefix + ' Choose it under Agent conversation and select Connect.';
        } else {
          status.textContent = prefix + ' Select Refresh destinations to update the list.';
        }
        profile.value = thread.value = '';
      } catch (error) {
        status.textContent = error.message;
      } finally {
        register.disabled = false;
        profile.readOnly = thread.readOnly = false;
      }
    });
    const registration = disclosure('Add destination', form);
    registration.hidden = true;
    return registration;
  }

  build() {
    const root = this.widget.node;
    this.dest = choice([]); this.dest.onchange = () => this.disconnect();
    this.linkNote = element('p', 'Disconnected'); this.linkNote.setAttribute('role','status');
    this.accountNote = element('p'); this.accountNote.hidden = true;
    this.routeNote = element('p', 'Session-default model'); this.roleNote = element('p', 'Agent role unavailable');
    this.linkButton = button('Connect', () => this.connect()); this.linkButton.disabled = true;
    this.resume = element('input'); this.resume.type = 'checkbox';
    this.resume.onchange = () => this.invalidate();
    this.combine = element('input'); this.combine.type = 'checkbox'; this.combine.disabled = true;
    this.combine.onchange = () => this.refreshReceiveLabels();
    this.combine.title = 'Use only for a single writer. Conflicts always open for review.';
    const option = (input, text) => { const l = element('label'); l.append(input, document.createTextNode(text)); return l; };
    this.destinationRegistration = this.buildDestinationRegistration();
    this.studies = new Studies(api, this.panel, () => this.epoch, () => this.studyDestinationChanged());
    this.studies.contents = this.app.serviceManager.contents;
    this.profileActions = new ProfileActions(api, () => this.epoch);
    const newThreadGuide = element('p'); newThreadGuide.hidden = true;
    const newThread = button('New Thread in this Profile', () => {
      const profile = this.destinations[Number(this.dest.value)]?.profile || this.profileActions.row()?.profile;
      newThreadGuide.textContent = `Start a fresh native Thread with the operator for ${profile || 'the intended Session Profile'}. Confirm its binding, register that existing pair where permitted, then refresh destinations and connect.`;
      newThreadGuide.hidden = false;
    });
    this.branchRefs = choice([]); this.branchRefs.multiple = true;
    this.branchRefs.onchange = () => this.invalidate();
    this.branchBox = labelled('Parent references for this Agent request', this.branchRefs); this.branchBox.hidden = true;
    this.configText = element('div');
    this.configuration = disclosure('Connection configuration', this.configText);
    this.configuration.hidden = true;
    const conn = disclosure('Connection and preferences', labelled('Agent conversation', this.dest),
      this.linkButton, button('Reconnect', () => this.connect(true)), newThread, newThreadGuide, button('Refresh destinations', () => this.load()), button('Disconnect', () => this.disconnect()),
      this.destinationRegistration, this.profileActions.node, this.branchBox, this.configuration,
      this.routeNote, this.roleNote, option(this.resume, ' Resume this conversation when sending'), element('br'),
      option(this.combine, ' Apply unchanged edits on explicit Receive (single writer only)'));
    conn.open = true;
    this.mode = choice(Object.entries(labels).filter(([kind]) => kind !== 'workspace'));
    this.mode.onchange = () => this.setMode(this.mode.value);
    this.targetLabel = element('p');
    this.useCell = button('Use selected cell', () => this.setMode(this.mode.value, this.panel.content.activeCell));
    this.preview = source('');
    this.sourceView = disclosure('Source to send', this.preview); this.sourceView.className = 'wb-inline';
    this.template = choice([['auto','Automatic'],['none','No templates']]); this.template.onchange = () => {
      if (this.template.value === 'none') this.extraTemplates.selectedIndex = -1;
      this.invalidate();
    };
    this.extraTemplates = element('select'); this.extraTemplates.multiple = true;
    this.extraTemplates.onchange = () => this.invalidate();
    this.extraTemplateBox = disclosure('Additional template sections', labelled('Admitted references', this.extraTemplates));
    this.extraTemplateBox.hidden = true;
    this.placement = choice([['insert','New cell below'],['replace','Replace original']]);
    this.placementBox = labelled('Edit destination', this.placement);
    this.budgetNote = element('p', '', 'wb-budget'); this.routeLimits = element('p');
    this.context = new ContextComposer(this);
    this.placement.onchange = () => this.invalidate();
    this.starter = choice([]); this.starterBox = labelled('Request starter', this.starter);
    this.starter.onchange = () => {
      const seed = this.starter.value;
      if (seed === 'fix-error') { this.errorAction(true, this.draftAnchor?.cell); return; }
      if (seed) this.prompt.value = this.prompt.value.trim() ? this.prompt.value.trimEnd() + '\n' + seed : seed;
      this.starter.value = ''; this.invalidate(); this.prompt.focus();
    };
    this.prompt = element('textarea'); this.prompt.rows = 3;
    this.prompt.placeholder = 'What would you like to do?'; this.prompt.oninput = () => this.invalidate();
    this.shareText = element('textarea'); this.shareText.placeholder = 'Paste only the text or CSV rows and columns to share.';
    this.shareText.oninput = () => this.invalidate();
    this.shareFile = element('input'); this.shareFile.type = 'file'; this.shareFile.accept = '.csv,.tsv,.txt,text/plain,text/csv';
    this.shareFile.onchange = async () => {
      this.invalidate();
      const f = this.shareFile.files[0];
      if (!f) return;
      this.shareText.value = '';
      const maxFile = this.dataLimits().expanded ? this.dataLimits().logical_request_bytes : 65536;
      if (f.size > maxFile) { this.notice('The selected file exceeds the local preview limit of ' + maxFile.toLocaleString() + ' bytes.'); return; }
      try {
        const revision = this.revision;
        const text = new TextDecoder('utf-8', { fatal: true }).decode(await f.arrayBuffer());
        if (revision !== this.revision || this.shareFile.files[0] !== f) return;
        if (text.includes('\0')) throw Error('Binary selection');
        this.shareText.value = text; this.invalidate();
      } catch { this.notice('Choose a UTF-8 text file.'); }
    };
    this.includeNote = element('p', 'No extra data will be sent.');
    this.csvBox = element('div');
    this.includeButton = button('Include once', async () => {
      const text = this.shareText.value;
      if (this.csvBox.childElementCount) { this.notice('Preview the selected excerpt first.'); return; }
      if (!this.hasCellDestination() || !text.trim() || text.includes('\0') || bytes(text) > this.dataLimits().attachment_bytes) {
        this.notice('Connect and select nonblank UTF-8 text up to ' + this.dataLimits().attachment_bytes.toLocaleString() + ' bytes before including data.'); return;
      }
      const revision = ++this.revision;
      if (this.cellRoute === 'conversation' && !this.branchBox.hidden) {
        try {
          const grant = await api('share-once', {epoch:this.epoch, connection:this.connection, sha256:await sha256(text)});
          if (revision !== this.revision || this.shareText.value !== text) return;
          this.branchShareApproval = grant.approval;
        } catch (error) { this.notice(error.message); return; }
      }
      this.included = text; this.updateBudget();
      this.includeNote.textContent = bytes(text) + ' bytes will be sent to ' + this.cellDestinationLabel() + ' with this request.';
    });
    this.share = disclosure('Share data for this request', labelled('Choose local text or CSV', this.shareFile),
      labelled('Exact excerpt · remove any unwanted rows or columns here', this.shareText),
      button('Select CSV rows and columns', () => this.selectCSV()), this.csvBox, this.includeButton,
      button('Remove data', () => this.clearShare()), this.includeNote);
    const submit = event => { if (event.detail < 2) this.send(); };
    this.sendButton = button('Send', submit); this.sendButton.className = 'wb-primary';
    this.preset = choice([]); this.preset.onchange = () => this.presetForm();
    this.runText = element('input'); this.runText.type = 'text';
    this.runText.placeholder = 'Describe an available operation';
    const runByName = event => { if (event.detail < 2) this.runRequest(); };
    const runRequestButton = button('Run request', runByName);
    this.runText.onkeydown = event => {
      if (event.key === 'Enter' && !event.repeat) { event.preventDefault(); this.runRequest(); }
    };
    this.runExamples = element('p');
    this.parameters = element('div'); this.runnerNote = element('p'); this.presetHelp = element('p');
    this.runButton = button('Run preset', submit); this.runButton.className = 'wb-primary';
    this.runBox = element('section'); this.runBox.append(this.runnerNote, labelled('Run request', this.runText),
      this.runExamples, runRequestButton, labelled('Preset', this.preset),
      this.presetHelp, this.parameters, this.runButton);
    this.styleText = source('');
    this.styleNote = disclosure('Template reference', this.styleText);
    this.templateControl = labelled('Template references', this.template);
    this.askBox = element('section'); this.askBox.append(this.useCell, this.starterBox, this.placementBox, this.templateControl, this.extraTemplateBox,
      labelled('Question or editing instruction', this.prompt), this.styleNote, this.context.node, this.share,
      disclosure('Request size and processing', this.budgetNote, this.routeLimits, element('p', 'Included content goes to the connected conversation and may be processed by its external model provider. Sent content may be retained by the destination and provider. Removing a card clears the Notebook view.')), this.sendButton);
    this.noticeNode = element('p'); this.noticeNode.setAttribute('role', 'status');
    this.results = element('section'); this.results.setAttribute('aria-label', 'Requests and results');
    this.requestTools = element('div', undefined, 'wb-action'); this.requestTools.hidden = true;
    this.selectAll = element('input'); this.selectAll.type = 'checkbox';
    this.selectAll.onchange = () => {
      for (const card of this.cards.values()) if (!card.study) card.select.checked = this.selectAll.checked;
      this.updateRemovalControls();
    };
    const removeMatching = predicate => this.discardCards([...this.cards.values()].filter(c => !c.study && predicate(c)));
    this.removeSelected = button('Remove selected', () => removeMatching(c => c.select.checked));
    this.clearFinished = button('Clear finished', () => removeMatching(c => c.finished));
    this.clearFinished.title = 'Clear received answers, applied edits and failed requests. Keep pending reviews.';
    this.requestTools.append(option(this.selectAll, ' Select all requests'), this.removeSelected, this.clearFinished);
    const handle = element('input'); handle.placeholder = 'Original Agent request handle';
    const recovery = disclosure('Recover an earlier Agent request', labelled('Request handle', handle),
      button('Recover read-only', async () => {
        try {
          const ack = await api('recover', { epoch: this.epoch, connection: this.connection, handle: handle.value.trim() });
          this.card(ack.ticket, 'recover', null, ack.reference); handle.value = '';
        } catch (err) { this.notice(err.message); }
      }));
    const help = disclosure('Explain these controls', explanation(
      'Edit cell and Explain this cell send one selected source. Ask sends your question with no cell. Run preset starts an admitted calculation in the sandbox.\n\nSend starts one request. Ready to receive means it has finished. Receive shows the result. Insert below keeps the original. Choose Replace original before Send for an in-place edit. wb-Q and wb-D generate an unexecuted cell below in one click. wb-F uses Deep with all source cells in this notebook. Run cell remains your decision.\n\nShare data is off for every new request. Include once selects exactly the text you see. Remove clears the request card from this notebook. An accepted task continues at its destination. Waiting for operator means open the original conversation for input or approval.'));
    const cellActions = element('div', undefined, 'wb-action');
    const active = () => this.panel.content.activeCell;
    cellActions.append(button('wb-Q', () => this.generate('quick', active())), button('wb-D', () => this.generate('deep', active())),
      button('wb: Edit cell', () => this.open('edit', active())), button('wb: Explain this cell', () => this.open('explain', active())),
      button('wb: Ask cell + return', () => this.errorAction(false, active())),
      button('wb: Fix execution error', () => this.errorAction(true, active())),
      button('wb: Request based on comments', () => this.fromComments(active())));
    this.legacyPanel = element('div');
    this.cellForm = element('div');
    this.cellForm.append(this.targetLabel, this.askBox);
    this.legacyPanel.append(this.linkNote, this.accountNote, conn, cellActions, labelled('Action', this.mode),
      this.cellForm, this.runBox, help, recovery);
    this.managedCellTools = disclosure('Cell tools',
      element('p', 'Select a cell and choose an action. For an explanation that uses the whole notebook, select Entire notebook under Sources to consult.'),
      button('Edit cell', () => this.open('edit', active())),
      button('Explain this cell', () => this.open('explain', active())),
      button('Explain execution error', () => this.errorAction(false, active())),
      button('Fix execution error', () => this.errorAction(true, active())),
      button('Request based on comments', () => this.fromComments(active())));
    this.managedCellTools.hidden = true;
    this.routeSelector = choice([['', 'Choose a connection'], ['study', 'Session Profile'], ['conversation', 'Agent conversation']]);
    this.routeSelector.onchange = () => {
      const route = this.routeSelector.value;
      this.setCellRoute(route);
      this.notice('');
      try { sessionStorage.setItem(this.routeKey(), route); }
      catch { /* The active route still works for this view. */ }
      if (route === 'conversation' && !this.connection && this.rememberedDestination()) this.connect(true);
    };
    this.routeChoice = labelled('Active connection', this.routeSelector);
    this.routeChoice.hidden = true;
    this.linked = linkedWork(this.panel, api, () => this.epoch);
    this.jobs = sandboxJobs(this, api, settings.baseUrl);
    root.append(element('h2', 'Workbench'), this.jobs.box, this.linked.box, this.routeChoice, this.studies.node, this.managedCellTools, this.legacyPanel,
      this.noticeNode, this.requestTools, this.results);
    this.setMode('ask');
  }

  async errorAction(fix, cell) {
    await this.open(fix ? 'edit' : 'explain', cell);
    if (!this.hasCellDestination() || !this.supportsCellContext()) {
      this.notice('Connect to a destination with execution error support.'); return;
    }
    if (!this.draftAnchor || this.draftAnchor.type !== 'code') { this.notice('Select a Code cell with an execution error.'); return; }
    this.prompt.value = fix ? 'Fix this execution error in the selected code.' : 'Explain this execution error.';
    this.errorRequired = true;
    this.invalidate(); await this.context.previewError();
  }

  async investigateError(fix, cell) {
    if (!this.epoch) await this.load();
    if (this.cellRoute === 'study' && !await this.prepareInheritedContext()) return;
    const study = this.studies.bound;
    if (this.cellRoute !== 'study' || !this.studies.capabilities || !this.hasCellDestination() || cell?.model?.type !== 'code')
      return this.errorAction(fix, cell);
    const connectionChange = this.connectionChange;
    if (this.pending.has(cell.model)) return;
    this.pending.add(cell.model);
    let captured, bound, retained = false;
    try {
      bound = anchor(this.panel, cell);
      captured = await captureError(this.panel, cell, this.evaluation);
      if (connectionChange !== this.connectionChange || !this.hasCellDestination()) {
        this.notice('Connection changed. Invoke the error action again for the intended study.');
        return;
      }
      if (captured.sourceNeedsReview || captured.error.provenance !== 'matched' || !captured.outputObserved || captured.outputOmitted) {
        await this.errorAction(fix, cell);
        this.notice(captured.sourceNeedsReview ? 'The source may contain credentials. Remove them before sharing the cell.' :
          captured.outputOmitted ? 'This run exceeded the automatic output limit. Review the error details before sending.' :
          'The run or study could not be verified for immediate submission. Review the error details before sending.');
        return;
      }
      const kind = fix ? 'edit' : 'explain';
      const original = [...this.cards.values()].find(card => card.study?.thread === study.thread &&
        card.executionRef === captured.error.execution_ref && card.kind === kind);
      if (original) {
        if (!original.finished && !original.received) this.poll(original);
        this.notice('Open the existing request for this run to review its result.');
        return;
      }
      const typed = fix ? 'Propose a fix for this execution failure. Preserve the existing calculation and leave the proposal unexecuted.' :
        'Investigate this execution failure using the supplied error and current cell. Explain the cause and any uncertainty.';
      retained = await this.send({study, bound, kind, typed, connectionChange, errorCapture:captured});
    } catch (error) {
      if (connectionChange !== this.connectionChange) return;
      await this.errorAction(fix, cell);
      this.notice(error.message + ' You can review details or ask about the cell source.');
    } finally {
      captured?.release();
      this.pending.delete(cell.model);
      if (!retained) bound?.release();
    }
  }

  selectCSV() {
    const original = this.shareText.value;
    try {
      const rows = parseCSV(original, this.dataLimits().expanded ? this.dataLimits().logical_request_bytes : 65536);
      this.invalidate(); this.csvBox.replaceChildren(); this.includeButton.disabled = true;
      // Large column counts use a range to avoid thousands of live checkboxes.
      const wide = rows[0].length > 128;
      const selected = wide ? [] : rows[0].map((header, i) => {
        const check = element('input'); check.type = 'checkbox'; check.checked = true;
        const l = element('label'); l.append(check, document.createTextNode(header || 'Column ' + (i+1)));
        this.csvBox.append(l, element('br')); return check;
      });
      const number = value => { const n = element('input'); n.type='number'; n.min=1; n.max=rows.length-1; n.value=value; return n; };
      const first = number(1), last = number(rows.length-1);
      const left = number(1), right = number(rows[0].length);
      if (wide) {
        left.max = right.max = rows[0].length;
        this.csvBox.append(labelled('First column', left), labelled('Last column', right));
      }
      this.csvBox.append(labelled('First data row', first), labelled('Last data row', last),
        button('Preview selected excerpt', () => {
          try {
            if (this.shareText.value !== original) throw Error('The source changed. Select rows and columns again.');
            const lo = left.valueAsNumber, hi = right.valueAsNumber;
            if (wide && (!Number.isInteger(lo) || !Number.isInteger(hi) || lo < 1 || hi < lo || hi > rows[0].length))
              throw Error('Choose a valid inclusive column range.');
            const cols = wide ? Array.from({length:hi-lo+1}, (_,i) => lo-1+i) : selected.flatMap((x,i)=>x.checked ? [i] : []);
            this.shareText.value = csvExcerpt(rows, cols, first.valueAsNumber, last.valueAsNumber);
            this.invalidate(); this.csvBox.replaceChildren(); this.includeButton.disabled = false;
          } catch (err) { this.notice(err.message); }
        }));
    } catch (err) { this.notice(err.message); }
  }

  clearShare() {
    this.csvBox.replaceChildren(); this.includeButton.disabled = false;
    this.shareText.value = ''; this.shareFile.value = ''; this.invalidate();
  }

  setMode(kind, cell) {
    this.sourceView.remove(); this.draftAnchor?.release(); this.draftAnchor = null; this.followUp = null;
    this.mode.value = kind; this.errorRequired = false; this.clearShare(); this.preview.textContent = '';
    const targeted = kind === 'edit' || kind === 'explain';
    this.cellForm.hidden = this.cellRoute === 'study' && !targeted;
    this.askBox.hidden = kind === 'preset'; this.runBox.hidden = kind !== 'preset';
    const workspace = kind === 'workspace';
    this.share.hidden = workspace;
    this.useCell.hidden = !targeted;
    this.placement.replaceChildren(new Option('New cell below', 'insert'));
    if (kind === 'explain') this.placement.add(new Option('Answer on request card', 'card'));
    else this.placement.add(new Option('Replace original', 'replace'));
    this.placementBox.hidden = kind !== 'edit' && !(kind === 'explain' && this.supportsCellContext());
    this.placement.value = kind === 'explain' ? 'card' : 'insert';
    this.starterBox.hidden = !targeted; this.setStarters([], kind);
    this.targetLabel.textContent = kind === 'preset' ? 'No cell needed · sandbox calculation' : 'No cell needed';
    if (workspace) this.targetLabel.textContent = 'Your connected Codex agent can read, edit, compile and run in its Workbench workspace. Send the task without a notebook cell.';
    this.sendButton.textContent = workspace ? 'Send workspace task' : 'Send';
    this.sendButton.disabled = false;
    if (targeted) {
      try {
        this.draftAnchor = anchor(this.panel, cell || this.panel.content.activeCell);
        if (kind === 'edit' && !writable(this.draftAnchor)) throw Error('Select a writable cell.');
        this.targetLabel.textContent = 'Selected ' + this.draftAnchor.type + ' cell · ' + this.draftAnchor.original.slice(0, 50);
        this.preview.textContent = this.draftAnchor.original; this.sourceView.open = false;
        this.sourceView.firstChild.textContent = 'Source to send · ' + bytes(this.draftAnchor.original) + ' bytes';
        this.draftAnchor.cell.node.append(this.sourceView);
        this.setStarters(starters[this.draftAnchor.type], kind);
      } catch (err) {
        this.targetLabel.textContent = err.message; this.sendButton.disabled = true;
      }
    }
    this.context.bind(this.draftAnchor, this.supportsCellContext());
    this.updateBudget(); this.previewStyles();
  }

  setStarters(entries, kind) {
    this.starter.replaceChildren(new Option('Choose a starting point…', ''));
    for (const seed of kind === 'explain' ? starters.explain : entries) this.starter.add(new Option(seed, seed));
    if (kind === 'edit' && this.draftAnchor?.type === 'code' && this.supportsCellContext())
      this.starter.add(new Option('Fix execution error', 'fix-error'));
  }

  runRequest() {
    if (this.sending) return;
    const text = this.runText.value.trim().toLowerCase();
    if (!text) { this.notice('Enter a request or use Run preset below.'); return; }
    const matches = (this.presets || []).filter(p => p.intent_groups?.length &&
      p.intent_groups.every(group => group.some(term => text.includes(term.toLowerCase()))));
    if (!matches.length) { this.notice('No advertised operation matches. Choose a preset or ask the Agent a question.'); return; }
    if (matches.length > 1) {
      this.notice('Several operations match. Choose a preset below: ' + matches.map(p => p.label).join(', ')); return;
    }
    const [p] = matches;
    if (this.preset.value !== p.operation) { this.preset.value = p.operation; this.presetForm(); }
    if (!p.available) { this.notice(p.help); return; }
    this.send();
  }

  presetForm() {
    const p = this.presets?.find(x => x.operation === this.preset.value);
    this.parameters.replaceChildren(); this.paramFields = [];
    this.runButton.disabled = !p?.available;
    this.runExamples.textContent = p?.examples?.[0] ? 'Example: ' + p.examples[0] + ' Use the fields below for parameter values.' : '';
    this.presetHelp.textContent = p?.help || 'No admitted preset. Ask and cell editing are independent of the runner.';
    for (const param of p?.parameters || []) {
      if (Array.isArray(param.values)) {
        const field = choice(param.values.map((v,i) => [String(i), String(v)]));
        if (param.required && (param.default === undefined || param.default === null)) {
          field.insertBefore(new Option('Choose…', ''), field.firstChild); field.value = '';
        } else field.value = String(Math.max(0, param.values.indexOf(param.default)));
        this.parameters.append(labelled(param.label, field)); this.paramFields.push([param.name, field, param.values]);
        continue;
      }
      const field = element('input'); field.type = 'number'; field.step = param.integer ? '1' : 'any';
      if (param.min !== undefined) field.min = param.min;
      if (param.max !== undefined) field.max = param.max;
      field.value = param.default;
      this.parameters.append(labelled(param.label, field)); this.paramFields.push([param.name, field]);
    }
  }

  generate(mode, cell) { return this.cellRequest(cell, mode === 'full' ? 'deep' : mode, mode === 'full'); }

  hasCellDestination() {
    if (this.cellRoute === 'study')
      return Boolean(this.studies.bound && !this.studies.changing && this.studies.details?.phase === 'OPEN');
    return this.cellRoute === 'conversation' && Boolean(this.connection);
  }

  supportsCellContext() { return this.cellRoute === 'study' || (this.cellRoute === 'conversation' && this.protocol >= 2); }

  cellDestinationLabel() {
    return this.cellRoute === 'study' && this.studies.bound ? this.studies.bound.profile + ' · ' +
      this.studies.bound.thread.slice(0, 8) : this.destinationLabel;
  }

  fromComments(cell) { return this.cellRequest(cell, null); }

  async sendCellInstruction(direct, typed) {
    let sourceCapture;
    try {
      if (direct.fullContext) sourceCapture = await captureScope(this.panel, direct.bound.model, 'entire');
      const sent = await this.send({...direct, typed, sourceCapture});
      if (sent) sourceCapture = null;
      return sent;
    } catch (error) {
      if (!this.panel.isDisposed) this.notice(error.message);
      return false;
    } finally { sourceCapture?.release(); }
  }

  async cellRequest(cell, mode, fullContext = false) {
    if (!cell) { await this.open(); this.notice('Choose a Code or Markdown cell.'); return; }
    if (/^[ \t]*(?:#+[ \t]*)?\[JOB\][ \t]+/im.test(cell.model.sharedModel.getSource())) {
      return this.jobs.open(cell);
    }
    if (editorialOnly(cell.model.sharedModel.getSource(),cell.model.type)) {
      this.notice('This cell contains documentation or quick reference text only. No question was sent.');
      this.app.shell.activateById(this.widget.id);
      return;
    }
    if (!this.epoch) await this.load();
    if (this.cellRoute === 'study' && !await this.prepareInheritedContext()) return;
    if (this.cellRoute === 'study' && !this.hasCellDestination()) {
      await this.open();
      this.notice('Choose an active Session Profile, start an investigation in Connection options, or reconnect in Notebook Sub history.');
      return;
    }
    if (this.cellRoute !== 'study' && (!this.hasCellDestination() || !this.generation)) {
      await this.open();
      this.notice(this.hasCellDestination() ? 'Cell generation requires the updated Notebook bridge.' : 'Choose and connect the intended destination first.');
      return;
    }
    if (fullContext && !this.supportsCellContext()) {
      await this.open();
      this.notice('Full Context requires a connection that accepts Notebook source context.');
      return;
    }
    const model = cell.model;
    if (this.pending.has(model)) return;
    this.choices.get(model)?.();
    let bound;
    try {
      bound = anchor(this.panel, cell);
      this.checkTarget(bound, true);
    } catch (error) { bound?.release(); await this.open(); this.notice(error.message); return; }
    const connectionChange = this.connectionChange, template = this.template.value;
    const selection = cell.editor?.getSelection();
    const direct = {kind: mode ? 'generate' : 'edit', mode, bound, template, connectionChange, fullContext,
      study: this.cellRoute === 'study' ? this.studies.bound : null};
    this.pending.add(model);
    let retained = false;
    try {
      const language = this.panel.content.model.defaultKernelLanguage || 'python';
      const requestCell = {cell_type:bound.type, language, source:promptSource(bound.original,bound.type)};
      const parsed = direct.study && this.studyInstructions
        ? await this.studies.request('cell-instructions', {cell:requestCell})
        : await api('instructions', {epoch:this.epoch,
          ...(!direct.study && this.protocol >= 2 ? {connection:this.connection} : {}), cell:requestCell});
      this.checkTarget(bound, true);
      if (connectionChange !== this.connectionChange) throw Error('Destination changed. Start a new request.');
      let blocks = parsed.blocks;
      if (blocks.length > 1 && selection && (selection.start.line !== selection.end.line || selection.start.column !== selection.end.column)) {
        const picked = blocks.filter(b => b.start <= selection.start.line && selection.end.line <= b.end);
        if (picked.length === 1) blocks = picked;
      }
      const defaultInstruction = fullContext ? 'Explain the selected cell using the entire Notebook source. Identify the relevant definitions, dependencies and assumptions.' : '';
      const text = blocks.length === 1 ? blocks[0].instruction : (!blocks.length && mode ? parsed.ordinary || defaultInstruction : '');
      if (text) {
        retained = await this.sendCellInstruction(direct, text);
      } else {
        const box = element('aside', undefined, 'wb-inline');
        const title = blocks.length > 1 ? 'Choose a request block.' : 'Enter an instruction for this cell.';
        const draft = element('textarea'); draft.setAttribute('aria-label','Cell instruction');
        const clear = () => { box.remove(); this.choices.delete(model); };
        const dismiss = () => { clear(); bound.release(); };
        const submit = async instruction => {
          if (!instruction.trim() || this.pending.has(model)) return;
          clear(); this.pending.add(model);
          try { if (!await this.sendCellInstruction(direct, instruction)) bound.release(); }
          finally { this.pending.delete(model); }
        };
        box.append(element('p', title));
        for (const block of blocks) {
          if (block.instruction) box.append(button(block.instruction, () => submit(block.instruction)));
        }
        box.append(draft, button('Send cell instruction', () => submit(draft.value)), button('Dismiss', dismiss));
        cell.node.append(box); this.choices.set(model, dismiss); retained = true; draft.focus();
      }
    } catch (error) {
      if (!this.panel.isDisposed) this.notice(error.message);
    } finally { this.pending.delete(model); if (!retained) bound.release(); }
  }

  checkTarget(a, writing, placement = 'insert') {
    if (!a || !locate(a) || a.changed || a.shared.getSource() !== a.original)
      throw Error('The cell changed. Choose the cell again before sending.');
    if (writing && !writable(a)) throw Error('Choose a writable source cell.');
    if (writing && [...this.cards.values()].some(c => !c.closed && !c.applied && !c.finished && editsSource(c.kind) &&
        c.anchor?.model === a.model && (c.placement === 'replace' || placement === 'replace')))
      throw Error('A request is already open for this cell.');
  }

  async send(direct = null) {
    if (direct && direct.connectionChange !== this.connectionChange) {
      this.notice('Connection changed. Start a new request.');
      return false;
    }
    if (this.cellRoute === 'study') return this.sendManagedCell(direct);
    if (this.cellRoute !== 'conversation') {
      this.notice('Choose an active connection before sending.');
      return false;
    }
    if (!direct && this.sending) return false;
    if (!direct) this.sending = true;
    let record;
    try {
      const revision = this.revision, actionMode = direct?.kind || this.mode.value;
      const placement = direct ? 'insert' : this.placement.value;
      const authoredExplanation = !direct && actionMode === 'explain' && this.protocol >= 2 && placement === 'insert';
      const kind = authoredExplanation ? 'edit' : actionMode;
      if (kind !== 'preset' && hasActiveRules(this.panel))
        throw Error('Connect a rule-aware study before sending from this notebook.');
      const ordinal = ++this.nextOrder;
      const destinationId = placement === 'insert' && editsSource(kind) ? crypto.randomUUID() : null;
      const typed = direct ? direct.typed : this.prompt.value;
      const generation = direct?.connectionChange ?? this.connectionChange;
      const epoch = this.epoch;
      if (!direct && kind !== 'preset' && this.csvBox.childElementCount) throw Error('Preview the selected CSV excerpt or remove the data before sending.');
      const action = crypto.randomUUID();
      let payload, bound;
      if (kind === 'preset') {
        if (!this.epoch || this.runButton.disabled) throw Error('No sandbox runner is available.');
        const parameters = {};
        for (const [key, field, values] of this.paramFields) {
          if (values) {
            if (field.value === '') throw Error('Choose ' + key + ' before starting the task.');
            parameters[key] = values[Number(field.value)]; continue;
          }
          if (!field.checkValidity() || !Number.isFinite(field.valueAsNumber)) throw Error('Check the preset parameter values.');
          parameters[key] = field.valueAsNumber;
        }
        payload = {kind, operation: this.preset.value, parameters};
      } else {
        if (!this.connection || generation !== this.connectionChange) throw Error('Connect to the intended conversation first.');
        if (!typed.trim()) throw Error('Enter a question or editing instruction.');
        const refs = this.generation ? '' : this.previewStyles();
        const instruction = refs ? typed + '\n\nWorkbench template reference:\n' + refs : typed;
        if (bytes(instruction) > this.limits.message_bytes || instruction.includes('\0'))
          throw Error('The instruction must be valid UTF-8 text within the ' + this.limits.message_bytes.toLocaleString() + '-byte message limit.');
        payload = {kind, connection: this.connection, instruction, resume: this.resume.checked};
        if (!this.branchBox.hidden) payload.branch_selectors = Array.from(this.branchRefs.selectedOptions, o => o.value);
        if (this.generation) {
          payload.template = direct?.template || this.template.value;
          const additional = !direct && this.limits.expanded && payload.template !== 'none'
            ? Array.from(this.extraTemplates.selectedOptions, opt => opt.value) : [];
          if (additional.length)
            payload.template = [...new Set([...(payload.template === 'auto' ? [] : [payload.template]), ...additional])];
        }
        if (kind === 'generate') payload.mode = direct.mode;
        if (kind !== 'ask' && kind !== 'workspace') {
          const a = direct?.bound || this.draftAnchor;
          this.checkTarget(a, editsSource(kind), placement);
          payload.cell = {notebook_ref: this.notebookRef, cell_id: a.id, cell_type: a.type,
            source: a.original, base_sha256: await sha256(a.original)};
          const fragment = editsSource(kind) ? {schema:'wb.jupyter.cell-edit.request.v1', edit_id:action,
            ...payload.cell, instruction} : {cell_type:a.type, source:a.original};
          if (this.protocol >= 2) {
            payload.response_format = authoredExplanation ? 'markdown' : kind === 'explain' ? 'commentary' :
              !direct && this.errorRequired ? 'code' : 'auto';
            payload.placement = kind === 'explain' ? 'card' : placement === 'replace' ? 'replace' : 'below';
            const selected = direct ? {scope:direct.sourceCapture?.manifest} : this.context.selection();
            if (!direct && this.errorRequired && !selected.error) throw Error('Preview and include the execution error for this request.');
            if (selected.scope) payload.scope = selected.scope;
            if (selected.error) {
              const text = JSON.stringify(selected.error);
              payload.diagnostic = {consent:'this-request',text,sha256:await sha256(text)};
            }
          } else if (bytes(JSON.stringify(fragment)) > this.limits.fragment_bytes) {
            throw Error('The complete cell context exceeds the legacy 16 KiB limit.');
          }
          this.checkTarget(a, editsSource(kind), placement);
          bound = a;
        }
        if (!direct && this.included !== null) {
          const text = this.included;
          if (!this.branchBox.hidden) payload.share_approval = this.branchShareApproval;
          payload.share = {text, sha256: await sha256(text), consent: 'this-request'};
        }
        if (!direct && bound && this.protocol >= 2) this.context.selection();
        if ((!direct && revision !== this.revision) || generation !== this.connectionChange || epoch !== this.epoch)
          throw Error('The selection or destination changed. Review and send again.');
      }
      if (bound) this.checkTarget(bound, editsSource(kind), placement);
      if (direct?.sourceCapture && !direct.sourceCapture.valid(true))
        throw Error('Notebook sources changed. Use wb-F again to send the current notebook.');
      const sendBody = {epoch, action, issued: Date.now()/1000, payload};
      if (this.limits.http_body_bytes && bytes(JSON.stringify(sendBody)) > this.limits.http_body_bytes)
        throw Error('The complete Notebook request exceeds the HTTP body limit of ' + this.limits.http_body_bytes.toLocaleString() + ' bytes. Review your selection.');
      // The card owns its own anchor. A refused send leaves the complete draft
      // available in the composer, with one-use sharing approvals consumed.
      const cardAnchor = bound && !direct ? anchor(this.panel, bound.cell) : bound;
      record = this.card(action, kind, cardAnchor, null, false, direct?.sourceCapture ? 'full' : direct?.mode);
      record.placement = kind === 'explain' ? 'card' : placement;
      record.autoAnswer = kind === 'explain' && Boolean(payload.diagnostic); record.hadShare = Boolean(payload.share);
      record.inputSummary = {
        source_cells: payload.cell ? 1 + (payload.scope?.cells.length || 0) : 0,
        diagnostic: Boolean(payload.diagnostic), attachment_bytes: payload.share ? bytes(payload.share.text) : 0
      };
      record.ordinal = ordinal; record.destinationId = destinationId;
      record.diagnosticState = this.context.approvedError && !direct ? this.context.approvedError.provenance : null;
      record.guards = direct?.sourceCapture ? [direct.sourceCapture] : bound && !direct ? this.context.detach() : [];
      if (bound && destinationId) this.reserve(record);
      if (bound) this.state(record, editsSource(kind) ? (placement === 'replace' ? 'Sending · original cell' : 'Sending · reserved below origin') : 'Sending · card answer');
      record.combine = this.combine.checked && record.placement === 'replace' && kind === 'edit';
      record.connectionChange = generation; record.instruction = typed; record.mode = direct?.mode; record.template = payload.template;
      record.epoch = epoch;
      const description = kind === 'preset' ? this.preset.selectedOptions[0]?.textContent : typed;
      if (description) record.box.querySelector('h3').after(element('p', description.trim().slice(0, 100)));

      if (!direct) {
        if (this.followUp && kind === 'ask') {
          record.box.querySelector('h3').textContent = 'Answer about ' + this.followUp.label;
          record.relatedLink = button('Show related answer', () => { this.open(); record.box.scrollIntoView({block:'nearest'}); });
          this.followUp.box.append(record.relatedLink);
          this.followUp = null;
        }
        this.included = null; this.context.invalidate(); this.includeNote.textContent = 'One-request approval consumed.';
      }
      this.remember();
      record.submission = api('send', sendBody);
      let ack;
      try {
        ack = await record.submission;
      } catch (error) {
        if (this.receiptRecovery && !record.closed && !this.panel.isDisposed) this.poll(record);
        throw error;
      }
      if (record.closed || this.panel.isDisposed) return true;
      this.showReceipt(record, ack);
      if (ack.message) {
        if (ack.state === 'refused') this.markFinished(record);
        this.state(record, ack.message);
        if (ack.state === 'unresolved' && this.receiptRecovery) this.poll(record);
      } else this.poll(record);
      if (!direct && !ack.message && revision === this.revision && this.mode.value === actionMode &&
          (!bound || this.draftAnchor === bound) && generation === this.connectionChange) {
        this.prompt.value = '';
        this.setMode(actionMode, bound?.cell);
      }
      this.notice('');
      return true;
    } catch (err) {
      if (record?.closed) return true;
      this.notice(err.message);
      if (record) this.state(record, err.message + ' Check status before submitting another request.');
      return Boolean(record);
    } finally { if (!direct) this.sending = false; }
  }

  async sendManagedCell(direct) {
    if (this.managedSending) return false;
    this.managedSending = true;
    let card;
    try {
      if (!direct && !await this.prepareInheritedContext()) return false;
      const study = direct?.study || this.studies.bound, epoch = this.epoch, revision = this.revision;
      if (!study || !this.sameStudy(study) || !this.hasCellDestination())
        throw Error('Connect to the intended open study before sending a cell request.');
      if ([...this.cards.values()].some(c => c.study?.thread === study.thread && !c.finished && !c.received))
        throw Error('This study is answering another question. Check that turn first. Sandbox Jobs can run separately.');
      const generation = direct?.connectionChange ?? this.connectionChange;
      const action = direct?.kind || this.mode.value;
      const authoredExplanation = !direct && action === 'explain' && this.placement.value === 'insert';
      const kind = authoredExplanation ? 'edit' : action;
      if (!['edit', 'explain', 'generate'].includes(kind)) throw Error('Choose an action under Cell tools.');
      const mode = direct?.mode;
      const bound = direct?.bound || this.draftAnchor;
      const typed = direct?.typed || this.prompt.value;
      if (!typed.trim()) throw Error('Enter a question or editing instruction.');
      const picked = direct ? {scope:direct.sourceCapture?.manifest, error:direct.errorCapture?.error} : this.context.selection();
      if (!direct && this.errorRequired && !picked.error)
        throw Error('Preview the execution error and choose Include error once before sending.');
      if (!direct && this.csvBox.childElementCount)
        throw Error('Preview the selected CSV excerpt or remove the data before sending.');
      const response_format = authoredExplanation ? 'markdown' : kind === 'explain' ? 'commentary' :
        (!direct && this.errorRequired) || direct?.errorCapture ? 'code' : 'auto';
      const placement = kind === 'explain' ? 'card' : !direct && this.placement.value === 'replace' &&
        (!picked.error || picked.error.provenance === 'matched') ? 'replace' : 'below';
      this.checkTarget(bound, editsSource(kind), placement);
      const sourceIssue = this.studySourceIssue(picked.scope, bound.original);
      if (sourceIssue) throw Error(sourceIssue);
      const target = {notebook_ref:this.notebookRef, cell_id:bound.id, cell_type:bound.type,
        base_sha256:await sha256(bound.original)};
      const data = {...study, operation:crypto.randomUUID(), kind, ...(mode ? {mode} : {}),
        response_format, placement, instruction:typed, cell:{...target, source:bound.original}};
      if (picked.scope) data.scope = picked.scope;
      if (picked.error) {
        const text = JSON.stringify(picked.error);
        data.diagnostic = {consent:'this-request',text,sha256:await sha256(text)};
      }
      if (!direct && this.included !== null) {
        const text = this.included;
        data.share = {consent:'this-request',text,sha256:await sha256(text)};
      }
      if (epoch !== this.epoch || generation !== this.connectionChange || !this.hasCellDestination() ||
          !this.sameStudy(study) || (!direct && this.revision !== revision))
        throw Error('The selection or study changed. Review it before sending again.');
      this.checkTarget(bound, editsSource(kind), placement);
      if (!direct) this.context.selection();
      if (direct?.sourceCapture && !direct.sourceCapture.valid(true))
        throw Error('Notebook sources changed. Use wb-F again to send the current notebook.');
      if (direct?.errorCapture && !direct.errorCapture.valid())
        throw Error('The cell or its execution changed. Invoke the error action again.');
      if (this.studies.visiting.cellTarget.checked && this.studies.visiting.scope()) {
        const {instruction, cell, kind, placement, response_format, mode, scope, diagnostic, share} = data;
        const body = {instruction, cell, kind, placement, response_format, connection:study.thread,
          ...(mode && {mode}), ...(scope && {scope}), ...(diagnostic && {diagnostic}), ...(share && {share})};
        const dispatch = this.studies.visiting.invite(body);
        if (!direct) {
          this.included = null;
          this.includeNote.textContent = 'One-request approval consumed.';
          this.context.detach();
        }
        await dispatch;
        this.notice('Independent answers are available under Visiting agents.');
        return true;
      }
      const tracked = direct ? bound : anchor(this.panel, bound.cell);
      card = this.card(data.operation, kind, tracked, null, false, direct?.sourceCapture ? 'full' : mode);
      Object.assign(card, {study, mode, instruction:typed, placement:placement === 'below' ? 'insert' : placement,
        target, responseFormat:response_format, submittedPlacement:placement, ordinal:++this.nextOrder,
        destinationId:placement === 'below' ? crypto.randomUUID() : null, connectionChange:generation,
        diagnosticState:picked.error?.provenance, hadShare:Boolean(data.share),
        executionRef:direct?.errorCapture?.error.execution_ref,
        guards:direct?.sourceCapture ? [direct.sourceCapture] : direct ? [] : this.context.detach()});
      card.select.hidden = card.receive.hidden = card.inlineReceive.hidden = true;
      const destinationLabel = study.profile + ' · ' + study.thread.slice(0, 8);
      card.references.textContent = destinationLabel;
      if (card.destinationId) this.reserve(card);
      this.state(card, 'Sending the reviewed selection to this study…');
      if (!direct) {
        this.included = null;
        this.includeNote.textContent = 'One-request approval consumed.';
      }
      card.submission = this.studies.request('cell-submit', data);
      const receipt = await card.submission;
      if (receipt.operation !== card.id || receipt.thread !== study.thread)
        throw Error('The receipt belongs to a different study request.');
      card.refNode.textContent = destinationLabel + '\nStudy request ' + card.id;
      if (picked.scope?.kind === 'entire')
        card.references.textContent += ' · Entire notebook · ' + (picked.scope.cells.length + 1) + ' source cells sent';
      if (direct?.errorCapture) {
        const output = direct.errorCapture.outputObserved
          ? (picked.error.execution_output ? ' · output from this run' : ' · no preceding standard output')
          : ' · output provenance unavailable';
        card.references.textContent += ' · Sent · ' + picked.error.ename + ' · ' +
          picked.error.traceback.length + ' traceback lines' + output;
      }
      this.state(card, 'Working on the selected cell…');
      this.poll(card);
      this.notice('');
      if (!direct && this.revision === revision) {
        this.prompt.value = '';
        this.setMode(action, bound.cell);
      }
    } catch (error) {
      this.notice(error.message);
      if (card && error.beforeStudyDispatch) await this.discardCards([card]);
      else if (card) this.studyReadError(card, error.message + ' Check the original request before sending again.');
    } finally { this.managedSending = false; }
    return Boolean(card);
  }

  sameStudy(study) {
    const active = this.studies.bound;
    return Boolean(active && Object.keys(study).every(key => active[key] === study[key]));
  }

  async prepareInheritedContext() {
    try {
      await this.studies.ensureInheritedStudy();
      if (this.cellRoute !== 'study') throw Error('The active connection changed. Send from the intended study.');
      return true;
    } catch (error) {
      if (!this.panel.isDisposed) {
        await this.open();
        this.notice(error.message);
      }
      return false;
    }
  }

  showReceipt(card, ack) {
    if (ack.ticket !== card.id || (card.reference && ack.reference !== card.reference))
      throw Error('The server acknowledgement identifies a different request.');
    card.reference = ack.reference;
    card.confirmed = ack.state === 'queued' && Boolean(ack.reference);
    const delivery = ack.reference_delivery === 'supplied' ? 'Reference supplied' : 'Reference · delivery unconfirmed';
    const references = (ack.references || []).map(r => delivery + ' · ' + (r.label || r.id) +
      ' · ' + (r.edition || '') + ' · ' + (r.section || ''));
    const changes = (ack.preparation?.changed_editions || []).map(r => `Recheck ${r.selector} · ${r.previous_sha256} → ${r.current_sha256}`);
    card.refNode.textContent = [ack.routing, ack.role, ...references, ...changes, ack.preparation?.branch_receipt, ack.reference || 'No backend reference yet.']
      .filter(Boolean).join('\n');
    const prep = {...card.inputSummary, ...ack.preparation};
    const inputs = card.confirmed ? [
      prep.source_cells ? prep.source_cells + ' source cell(s)' : '',
      prep.diagnostic ? 'selected execution error' : '',
      prep.attachment_bytes ? 'approved text (' + prep.attachment_bytes + ' B)' : prep.text_attachment ? 'approved text' : ''
    ].filter(Boolean) : [];
    card.references.textContent = [...inputs, ...references].join(' · ');
    if (card.confirmed && card.kind !== 'preset') this.startActivity(card);
    this.remember();
  }

  remember() {
    try {
      const records = [...this.cards.values()].filter(c => !c.study).map(c => ({
        id: c.id, kind: c.kind, reference: c.reference, epoch: c.epoch, finished: Boolean(c.finished)
      }));
      sessionStorage.setItem(this.cacheKey, JSON.stringify({epoch: this.epoch, records}));
    } catch { /* Tracking still works in this tab when session storage is unavailable. */ }
  }

  restore() {
    try {
      const cached = JSON.parse(sessionStorage.getItem(this.cacheKey));
      if (!cached) return;
      for (const r of cached.records) {
        const c = this.card(r.id, r.kind, null, r.reference, false);
        c.epoch = r.epoch || cached.epoch;
        c.finished = r.finished === true;
        if (c.epoch === this.epoch) {
          if (c.reference && !this.receiptRecovery && c.kind !== 'preset') this.startActivity(c);
          this.poll(c);
        }
        else this.state(c, 'Server restarted. Use the original Agent handle for read-only recovery.');
      }
      this.updateRemovalControls();
    } catch { /* Stale browser hints cannot grant access or identify a live cell. */ }
  }

  state(c, message) {
    c.status.textContent = message;
    if (c.inlineStatus) c.inlineStatus.textContent = message;
  }

  card(id, kind, bound, reference, poll = true, mode = null) {
    const name = kind === 'generate' ? generationLabels[mode] || 'Generated cell' : labels[kind] || 'Recovered request';
    const c = {id, kind, anchor: bound, returnPath: this.panel.context.path, reference, epoch: this.epoch, polls: 0, closed: false, applied: false};
    c.box = element('article', undefined, 'wb-card'); c.box.dataset.ticket = id;
    c.status = element('p', 'Sending…'); c.status.setAttribute('role', 'status');
    c.references = element('small'); c.output = element('div'); c.refNode = source(reference || 'Waiting for acknowledgement.');
    c.receive = button('Receive', () => this.receive(c)); c.receive.disabled = true;
    c.refresh = button('Check status', () => this.poll(c, true));
    const controls = element('div', undefined, 'wb-action');
    c.select = element('input'); c.select.type = 'checkbox';
    c.select.setAttribute('aria-label', 'Select request'); c.select.onchange = () => this.updateRemovalControls();
    const remove = () => {
      const b = button('Remove', () => this.discardCards([c]));
      b.title = 'Remove this request from the panel and cell. Accepted work continues.';
      return b;
    };
    // Keep the actual answer nodes, pending edits and insertion guards intact.
    // The toolbar belongs to the individual ticket, outside the collapsible area.
    c.answerViews = [];
    c.placementViews = [];
    const placementBar = () => {
      const bar = element('span', undefined, 'wb-placement');
      bar.hidden = true;
      c.placementViews.push(bar);
      return bar;
    };
    const answerControl = (region, where) => {
      region.id = 'wb-answer-' + where + '-' + crypto.randomUUID();
      const toggle = button('Collapse answer', () => {
        if (c.closed || !c.received) return;
        c.answerFolded = !c.answerFolded;
        this.syncAnswer(c);
      });
      toggle.hidden = true;
      toggle.setAttribute('aria-controls', region.id);
      c.answerViews.push({region, toggle});
      return toggle;
    };
    controls.append(c.select, c.receive, c.refresh, placementBar(), answerControl(c.output, 'panel'), remove());
    c.box.append(element('h3', name), c.status, controls, c.output, disclosure('Request details', c.refNode));
    this.results.prepend(c.box); this.cards.set(id, c); this.updateRemovalControls();
    c.box.append(c.references);
    if (bound) {
      c.box.append(button('Go to cell', () => {
        if (locate(bound)) bound.cell.node.scrollIntoView({block:'center'});
        else if (c.value) this.showResult(c);
      }));
      c.inline = element('aside', undefined, 'wb-inline');
      c.inlineStatus = element('span', 'Sending…');
      c.inlineReceive = button('Receive', () => this.receive(c)); c.inlineReceive.disabled = true;
      c.inlineStatus.setAttribute('role', 'status');
      c.inlineCheck = button('Check answer', () => this.poll(c, true));
      c.inlineCheck.title = 'Recheck the saved answer to this request. No new question or calculation.';
      c.inlineCheck.hidden = true;
      c.inlineOutput = element('div');
      c.inline.append(element('strong', name + ' · '), c.inlineStatus, c.inlineReceive, c.inlineCheck, placementBar(), answerControl(c.inlineOutput, 'cell'), remove(),
        button('Open in Workbench', () => { this.open(); c.box.scrollIntoView({block:'nearest'}); }), c.inlineOutput);
      bound.cell.node.append(c.inline);
    }
    if (poll) this.poll(c);
    return c;
  }

  preserveViewport() {
    const book = this.panel.content, scroll = book.outerNode, active = book.activeCell;
    if (!active || !scroll?.isConnected || !this.panel.isVisible || !active.node.isConnected ||
        !active.node.contains(document.activeElement) || performance.now() - (this.lastScroll ?? -Infinity) < 160)
      return () => {};
    const viewport = scroll.getBoundingClientRect(), rect = active.node.getBoundingClientRect();
    if (rect.bottom <= viewport.top || rect.top >= viewport.bottom) return () => {};
    // Two completions can interleave while the windowed list is still measuring
    // the first mutation. Keep the first visible editor anchor for this burst.
    let anchor = this.viewportAnchor;
    if (!anchor || anchor.active !== active || anchor.interaction !== this.interaction) {
      anchor = {active, top:rect.top, interaction:this.interaction, frame:0, deadline:0};
      this.viewportAnchor = anchor;
    }
    const valid = () => this.viewportAnchor === anchor && this.interaction === anchor.interaction &&
      !this.panel.isDisposed && book.activeCell === active && active.node.isConnected &&
      active.node.contains(document.activeElement);
    const adjust = () => {
      const delta = active.node.getBoundingClientRect().top - anchor.top;
      if (Math.abs(delta) >= 1) scroll.scrollTop += delta;
    };
    const settle = () => {
      anchor.frame = 0;
      if (valid()) {
        adjust();
        if (performance.now() < anchor.deadline) {
          anchor.frame = requestAnimationFrame(settle);
          return;
        }
      }
      if (this.viewportAnchor === anchor) this.viewportAnchor = null;
    };
    return () => {
      if (!valid()) return;
      adjust();
      // Native estimates of the document height may initially clamp scrollTop
      // before measured cell heights arrive. Stop the short layout watch on input.
      anchor.deadline = performance.now() + 120;
      if (!anchor.frame) anchor.frame = requestAnimationFrame(settle);
    };
  }

  startActivity(c) {
    if (c.activity || !c.reference || (this.protocol < 2 && !this.receiptRecovery)) return;
    c.activity = activityPanel(api, c.epoch, c.id, () => this.preserveViewport());
    c.box.append(c.activity.node);
    if (c.inline) c.inline.insertBefore(c.activity.mirror(), c.inlineOutput);
    c.activity.refresh();
  }

  reserve(c) {
    let group = this.groups.get(c.anchor.model);
    if (!group || !group.some(slot => slot.pending)) {
      group = []; this.groups.set(c.anchor.model, group);
    }
    c.group = group;
    c.slot = {id:c.destinationId, ordinal:c.ordinal, pending:true};
    group.push(c.slot);
  }

  settleSlot(c) {
    if (!c.slot) return;
    c.slot.pending = false;
    if (!c.group.some(slot => slot.pending)) {
      for (const slot of c.group) slot.release?.();
      if (this.groups.get(c.anchor.model) === c.group) this.groups.delete(c.anchor.model);
    }
  }

  releaseCard(c) {
    clearTimeout(c.timer); c.activity?.dispose();
    c.anchor?.release(); for (const guard of c.guards || []) guard.release();
    c.guards = []; this.settleSlot(c); c.dismissPreview?.();
  }

  markFinished(c) {
    if (c.finished) return;
    this.settleSlot(c);
    c.finished = true; this.remember(); this.updateRemovalControls();
  }

  updateRemovalControls() {
    const cards = [...this.cards.values()].filter(c => !c.study);
    const count = cards.filter(c => c.select.checked).length;
    this.requestTools.hidden = this.cellRoute === 'study' || !cards.length;
    this.selectAll.checked = cards.length > 0 && count === cards.length;
    this.selectAll.indeterminate = count > 0 && count < cards.length;
    this.removeSelected.disabled = count === 0;
    this.removeSelected.textContent = count ? 'Remove selected (' + count + ')' : 'Remove selected';
    this.clearFinished.disabled = !cards.some(c => c.finished);
  }

  async discardCards(cards) {
    for (const c of cards) {
      c.closed = true; this.releaseCard(c);
      if (this.followUp?.box === c.box) this.followUp = null;
      c.relatedLink?.remove(); c.inline?.remove(); c.box.remove(); this.cards.delete(c.id);
    }
    this.remember(); this.updateRemovalControls();
    for (const c of cards) {
      if (c.study || c.epoch !== this.epoch) continue;
      try {
        // A click can remove a card before the server has registered its ticket.
        await c.submission?.catch(() => {});
        await api('discard', {epoch: c.epoch, ticket: c.id});
      } catch {
        this.notice('Removed from this notebook. Server cleanup could not be confirmed.');
      }
    }
  }

  async poll(c, reset = false) {
    if (c.study) return this.pollStudyCell(c, reset);
    if (c.closed || c.checking || c.received || this.panel.isDisposed) return;
    clearTimeout(c.timer); c.checking = true;
    if (reset) c.polls = 0;
    try {
      const needReceipt = this.receiptRecovery && !c.confirmed && c.kind !== 'preset';
      const s = await api('status', {epoch: this.epoch, ticket: c.id, ...(needReceipt ? {include_receipt:true} : {})});
      if (c.closed || c.received || this.panel.isDisposed) return;
      if (s.receipt) this.showReceipt(c, s.receipt);
      const ready = ['succeeded','completed'].includes(s.state);
      const terminal = ready || ['failed','interrupted','cancelled','refused'].includes(s.state);
      if (c.reference && !c.activity && c.kind !== 'preset' && (!this.receiptRecovery || c.confirmed)) this.startActivity(c);
      c.activity?.refresh(terminal);
      if (['failed','interrupted','cancelled','refused'].includes(s.state)) this.markFinished(c);
      c.receive.disabled = !ready;
      if (c.inlineReceive) c.inlineReceive.disabled = !ready;
      this.receiveLabel(c);
      const messages = {preparing:'Preparing request', queued:'Queued', inProgress:'Running', running:'Running', unresolved:'Awaiting confirmation',
        failed:'Failed. Inspect the original operation.', interrupted:'Interrupted', cancelled:'Cancelled'};
      const text = ready ? 'Ready to receive' : s.flags?.length ? 'Waiting for operator input or approval in the Agent conversation.' :
        s.message || messages[s.state] || s.state;
      this.state(c, text);
      if (ready && (c.kind === 'generate' || c.autoAnswer) && c.anchor) await this.receive(c);
      if (!terminal && (!s.message || (s.state === 'unresolved' && needReceipt))) {
        if (++c.polls < 90) c.timer = setTimeout(() => this.poll(c), Math.min(1000 + 150*c.polls, 6000));
        else this.state(c, text + ' · Choose Check status for another update.');
      }
    } catch (err) { if (!c.closed) this.state(c, err.message); }
    finally { c.checking = false; }
  }

  studyReadError(c, message) {
    if (c.closed || this.panel.isDisposed) return;
    this.state(c, message);
    if (c.inlineCheck && !c.received) c.inlineCheck.hidden = false;
  }

  async pollStudyCell(c, reset) {
    if (c.closed || c.checking || c.received || this.panel.isDisposed) return;
    clearTimeout(c.timer);
    if (reset) {
      c.polls = 0;
      // A manual check is a read. Even a single valid cell needs an explicit
      // insertion after recovery, including after any intermediate pending reads.
      c.reviewAfterCheck = true;
      this.state(c, 'Checking this answer… No new request or calculation.');
    }
    c.checking = true;
    if (c.inlineCheck) c.inlineCheck.disabled = true;
    try {
      const result = await this.studies.request('cell-result', {
        ...c.study, operation:c.id, kind:c.kind, ...(c.mode ? {mode:c.mode} : {}),
        response_format:c.responseFormat, placement:c.submittedPlacement, cell:c.target
      }, Boolean(c.reviewAfterCheck));
      if (c.closed || this.panel.isDisposed) return;
      if (c.inlineCheck) c.inlineCheck.hidden = true;
      if (result.state === 'completed' && typeof result.answer_issue === 'string') {
        if (result.operation !== c.id) throw Error('This answer belongs to another request.');
        this.markFinished(c);
        this.studyReadError(c, result.answer_issue);
        if (c.reviewAfterCheck && typeof result.original_text === 'string' && c.inlineOutput &&
            c.returnPath === this.panel.context.path && c.epoch === this.epoch && this.sameStudy(c.study)) {
          // A malformed reply is text only. Never feed it to a Markdown renderer,
          // a code-fence classifier, the clipboard or an insertion path.
          c.inlineOutput.replaceChildren(element('small', 'Checked · no safe correction. Nothing inserted or run.'),
            disclosure('Original reply · read only', source(result.original_text)));
        }
        return;
      }
      if (result.state === 'completed') {
        c.readOnly = result.connectable !== true;
        c.refNode.textContent += '\n' + answerEvidence(c.id, result);
        await this.receive(c, result.value);
      }
      else if (['failed','interrupted','cancelled','refused'].includes(result.state)) {
        this.markFinished(c);
        this.state(c, 'Cell request ' + result.state + '. Read the original in Notebook Sub history.');
      } else {
        this.state(c, 'Working on the selected cell…');
        // Slow the refresh rate for long turns. Keep reading the original operation.
        c.timer = setTimeout(() => this.poll(c), ++c.polls < 90 ? 2500 : 5000);
      }
    } catch (error) {
      this.studyReadError(c, error.message);
    } finally {
      c.checking = false;
      if (c.inlineCheck) c.inlineCheck.disabled = false;
    }
  }

  async receive(c, studyValue = null) {
    if (c.receiving || c.closed || c.received) return;
    let settle; c.receiving = true;
    try {
      const v = studyValue || await api('receive', {epoch:this.epoch, ticket:c.id});
      if (c.closed || this.panel.isDisposed) return;
      if ((editsSource(v.kind) || v.kind === 'clarification' || v.parts || (v.kind === 'answer' && v.edit_id)) && c.anchor) {
        const a = c.anchor;
        if (v.edit_id !== c.id || v.notebook_ref !== this.notebookRef || v.cell_id !== a.id ||
            v.cell_type !== a.type || v.base_sha256 !== await sha256(a.original)) throw Error('The returned edit does not match this cell.');
        if (c.closed || this.panel.isDisposed) return;
      }
      settle = this.preserveViewport();
      c.sequence = c.anchor && returnsFor(v);
      c.value = v; c.received = true; clearTimeout(c.timer);
      if (!editsSource(v.kind) || c.sequence) this.markFinished(c);
      c.receive.disabled = true; if (c.inlineReceive) c.inlineReceive.disabled = true;
      c.refresh.disabled = true;
      this.showResult(c);
      if (c.reviewAfterCheck || c.sequence || (c.anchor && (c.returnPath !== this.panel.context.path ||
          this.panel.content.activeCell?.model !== c.anchor.model || !this.panel.isVisible))) return;
      if (v.kind === 'generate' && !this.panel.content.model.collaborative && this.canInsert(c) &&
          this.safeBackgroundInsert(c))
        this.insert(c);
      if (v.kind === 'edit' && this.canCombine(c) && c.receive.textContent.startsWith('Receive and apply') &&
          writable(c.anchor) &&
          v.source.trim() && this.uncontended(c)) this.apply(c, c.anchor.original);
    } catch (err) {
      if (c.study && !c.received) this.studyReadError(c, err.message);
      else this.state(c, err.message);
    } finally { settle?.(); c.receiving = false; }
  }

  canCombine(c) {
    return c.combine && c.connectionChange === this.connectionChange && this.combine.checked &&
      !this.combine.disabled && c.anchor && !c.anchor.changed && !this.panel.content.model.collaborative;
  }

  receiveLabel(c) {
    const label = this.canCombine(c) ? 'Receive and apply if unchanged' : 'Receive';
    c.receive.textContent = label;
    if (c.inlineReceive) c.inlineReceive.textContent = label;
  }

  refreshReceiveLabels() {
    for (const c of this.cards.values()) this.receiveLabel(c);
  }

  guardsValid(c) { return (c.guards || []).every(guard => guard.valid()); }

  uncontended(c) {
    return ![...this.cards.values()].some(other => other !== c && !other.closed && !other.finished && !other.applied &&
      editsSource(other.kind) && other.anchor?.model === c.anchor.model &&
      (c.placement === 'replace' || other.placement === 'replace'));
  }

  // Keep the provider's plain-text note on the originating request. It
  // is never a source edit, an automatic attachment or a kernel output.
  responseNote(c, box) {
    const text = c.value?.commentary;
    if (!box || typeof text !== 'string' || !text.trim()) return;
    const note = element('section', undefined, 'wb-response-note');
    note.append(element('strong', 'Response note'), explanation(text),
      button('Copy note', async () => {
        try { await navigator.clipboard.writeText(text); }
        catch { this.notice('Select the note text to copy it.'); }
      }));
    box.append(note);
  }

  // Placement stays on the request, independent of preview length and folding.
  offerPlacement(c, parts, insert) {
    c.place = insert;
    if (c.inlineStatus) c.inlineStatus.style.display = 'block';
    for (const bar of c.placementViews) {
      const add = button('Insert below', () => {
        this.syncPlacement(c);
        if (!add.disabled) insert();
      });
      add.title = 'Insert below the original request once. Review code before running it.';
      const copy = button('Copy cells', () => {
        if (c.closed || c.applied || c.insertionClaimed) return;
        try { copyCells(parts, text => this.state(c, text)); }
        catch (error) { this.state(c, error.message); }
      });
      copy.title = 'Copy the reviewed cells to this Jupyter tab. Paste separately with Esc, then V.';
      bar.replaceChildren(add, copy);
    }
    c.anchor.onEdited = () => this.syncPlacement(c);
    this.syncPlacement(c);
  }

  syncPlacement(c) {
    if (!c.place || c.closed) return;
    const done = c.applied || c.insertionClaimed;
    const changed = c.anchor.changed || c.anchor.shared.getSource() !== c.anchor.original;
    const unavailable = !done && (c.anchor.model.getMetadata('wb')?.rule ||
      this.panel.content.model?.collaborative || !this.canContinue(c));
    for (const bar of c.placementViews) {
      bar.hidden = Boolean(done);
      bar.firstElementChild.disabled = Boolean(done || unavailable);
      bar.firstElementChild.style.opacity = unavailable ? '0.55' : '';
      bar.firstElementChild.style.cursor = unavailable ? 'not-allowed' : '';
    }
    if (c.footerInsert) c.footerInsert.disabled = Boolean(done || unavailable);
    if (unavailable) this.state(c, changed ?
      'Request edited · Review, then use Copy cells and paste with Esc, V.' :
      'Insert below unavailable · check the original cell, study and write access. Copy cells keeps the answer separate.');
  }

  syncAnswer(c) {
    this.syncPlacement(c);
    for (const {region, toggle} of c.answerViews) {
      // A jump link on its own stays visible after a single-cell insertion.
      const available = c.received && region.childElementCount > 0 &&
        !(region.childElementCount === 1 && region.firstElementChild.tagName === 'BUTTON');
      const folded = available && c.answerFolded === true;
      region.hidden = Boolean(folded);
      toggle.hidden = !available;
      toggle.textContent = folded ? 'Show answer' : 'Collapse answer';
      toggle.title = folded ? 'Show this answer without sending another request.' :
        'Hide only this preview. Keep the status and any inserted cells.';
      toggle.setAttribute('aria-label', toggle.textContent);
      toggle.setAttribute('aria-expanded', String(!folded));
    }
  }

  showResult(c) {
    try { this.drawResult(c); }
    finally { this.syncAnswer(c); }
  }

  drawResult(c) {
    const v = c.value, a = c.anchor;
    c.output.replaceChildren(); c.inlineOutput?.replaceChildren();
    c.place = c.footerInsert = null;
    for (const bar of c.placementViews) bar.hidden = true;
    this.state(c, a?.changed ? 'Received · original cell changed' :
      !this.guardsValid(c) ? 'Received · consulted sources or execution changed' : 'Received');
    const box = a && locate(a) && c.inlineOutput ? c.inlineOutput : c.output;
    if (c.sequence) { showParts(this, c, box); this.responseNote(c, box); return; }
    if (editsSource(v.kind)) {
      const type = v.result_kind || v.cell_type;
      box.append(element('small', (type === 'markdown' ? 'Markdown' : 'Code') + ' proposal'));
      if (a) box.append(disclosure('Compare with original', diff(a.original, v.source)));
      box.append(disclosure('Full proposed source', source(v.source)));
      this.responseNote(c, box);
      if (a && c.placement !== 'replace' && v.source.trim() && !c.applied && !c.insertionClaimed) {
        this.offerPlacement(c, [{kind:type, source:v.source}], () => this.insert(c));
        return;
      }
      if (c.readOnly || !a || !writable(a) || !this.guardsValid(c) || !this.uncontended(c) || c.connectionChange !== this.connectionChange) {
        box.append(element('p', 'Read-only proposal. Copy the source to keep it.')); return;
      }
      const current = a.shared.getSource(), generation = a.generation;
      if (c.placement !== 'replace') {
        box.append(element('p', 'Source or destination changed, or proposal is empty. Review before starting another request.'));
      } else if (type !== a.type || (c.diagnosticState && c.diagnosticState !== 'matched')) {
        box.append(element('p', type !== a.type ? 'This proposal has a different native cell type.' :
          'This diagnostic is historical. Review the proposed code in a new cell.'));
        if (!a.changed && v.source.trim()) box.append(button('Add as new cell', () => {
          if (c.closed || c.applied || c.insertionClaimed) return;
          c.placement = 'insert'; c.destinationId = crypto.randomUUID(); this.reserve(c); this.insert(c);
        }));
      } else if (a.changed || current !== a.original) {
        box.append(element('p', 'This cell was edited. Compare all versions before applying.'),
          disclosure('Sent source', source(a.original)), disclosure('Current source', source(current)));
        const merged = element('textarea'); merged.value = v.source;
        box.append(labelled('Reviewed replacement', merged),
          button('Apply reviewed replacement', () => this.apply(c, current, merged.value, generation)));
      } else box.append(button(v.source.trim() ? 'Apply to original cell' : 'Clear original cell', () => this.apply(c, current)));
    } else if (v.kind === 'clarification') {
      this.state(c, 'Clarification needed');
      box.append(explanation(v.text || v.commentary || 'Please clarify the request.'));
      if (a && writable(a)) {
        const input = element('textarea');
        box.append(labelled('Clarification', input), button('Send clarification', async () => {
          if (!input.value.trim() || c.closed) return;
          const original = c.instruction, mode = c.mode, cell = a.cell, change = c.connectionChange;
          if (!this.canContinue(c)) { this.notice('Cell or destination changed. Start a new request.'); return; }
          if (c.guards?.length || c.hadShare || c.kind !== 'generate') {
            await this.open('edit', cell); this.prompt.value = original + '\n' + input.value.trim();
            this.invalidate(); this.notice('Review the source scope and include any required data again.'); return;
          }
          const next = anchor(this.panel, cell);
          const typed = original + '\n' + input.value.trim();
          await this.discardCards([c]);
          if (!await this.send({kind:'generate', mode, bound:next, template:c.template, connectionChange:change, typed, study:c.study})) next.release();
        }));
      }
    } else if (v.kind === 'comparison') {
      const table = element('table'), heading = element('tr');
      const columns = [['case','Case'],['method','Method'],['xi','ξ'],['R_over_a','R/a'],['omega','Ω'],
        ['same_BC_Stokes_reference','Reference Ω'],['relative_discrepancy_percent','Difference (%)'],
        ['Re_D','Re (diameter)'],['automatic_solver_converged','Solver converged']];
      for (const [,label] of columns) heading.append(element('th',label));
      table.append(heading);
      for (const row of v.scalar_comparison) {
        const tr = element('tr');
        for (const [key] of columns) tr.append(element('td', String(row[key] ?? '—')));
        table.append(tr);
      }
      box.append(element('p', 'Retained FEM/FVM results · ' + v.baseline), table);
      for (const item of v.limitations) box.append(element('p',item));
    } else if (v.kind === 'plot_script') {
      box.append(element('p', 'Generated script · unexecuted · ' + v.dataset), source(v.source));
    } else if (v.kind === 'measurement') {
      const table = element('table');
      for (const row of v.rows) {
        const tr = element('tr'); tr.append(element('th', row.label), element('td', String(row.value)), element('td', row.unit)); table.append(tr);
      }
      const params = Object.entries(v.parameters).map(([k,x]) => k + ' = ' + x).join(', ');
      const help = this.presets?.find(p => p.operation === v.operation)?.help || 'These quantities came from the selected scientific run.';
      c.output.append(element('p', 'Computed in this run · ' + v.label), table, element('p', params),
        disclosure('Explain this result', explanation(help)),
        button('Ask about this result', () => {
          this.setMode('ask'); this.share.open = true;
          this.followUp = {label: v.label, box: c.box};
          this.shareText.value = ['Computed in this run: ' + v.label, 'Run: ' + v.reference, params,
            ...v.rows.map(r => r.label + ': ' + r.value + ' ' + r.unit)].join('\n');
          this.prompt.value = 'Explain this measurement and its numerical limits.';
          this.invalidate(); this.notice('Choose the fields to share, then Include once and Send.'); this.prompt.focus();
        }));
    } else {
      box.append(explanation(v.text), button('Copy answer', async () => {
        try { await navigator.clipboard.writeText(v.text); } catch { this.notice('Select and copy the answer text.'); }
      }));
      if (c.study && (c.readOnly || c.connectionChange !== this.connectionChange)) return;
      c.output.append(button('Append answer to selected Markdown cell', () => {
        if (c.study && c.connectionChange !== this.connectionChange) return;
        const widget = this.panel.content.activeCell;
        if (widget?.model.type !== 'markdown') { this.notice('Select a writable Markdown cell first.'); return; }
        c.dismissPreview?.();
        const target = anchor(this.panel, widget);
        const modified = target.original + (target.original ? '\n\n' : '') + v.text;
        const preview = disclosure('Review insertion into the selected Markdown cell', diff(target.original, modified));
        preview.open = true;
        const dismiss = () => { target.release(); preview.remove(); c.dismissPreview = null; };
        c.dismissPreview = dismiss;
        const confirm = button('Confirm insertion', () => {
          if (c.study && c.connectionChange !== this.connectionChange) { dismiss(); return; }
          if (!writable(target) || target.changed || target.shared.getSource() !== target.original) {
            this.notice('The target changed. Select it again to review a fresh insertion.');
          } else {
            this.write(target, modified); this.notice('Answer appended to the reviewed Markdown cell.');
          }
          dismiss();
        });
        preview.append(confirm, button('Cancel insertion', dismiss));
        c.output.append(preview);
      }));
    }
  }

  canContinue(c) {
    const a = c.anchor;
    return !c.readOnly && !c.closed && !c.applied && c.returnPath === this.panel.context.path && c.epoch === this.epoch && c.connectionChange === this.connectionChange &&
      (!c.study || (this.cellRoute === 'study' && this.hasCellDestination() && this.sameStudy(c.study))) &&
      a && writable(a) && this.guardsValid(c) && !a.changed && a.generation === 0 && a.shared.getSource() === a.original && this.uncontended(c);
  }

  canInsert(c) {
    return c.placement !== 'replace' && this.canContinue(c) && editsSource(c.value?.kind) && Boolean(c.value.source.trim()) && !c.insertionClaimed;
  }

  safeBackgroundInsert(c) {
    // When the originating panel has lost its live view, keep the result for an
    // explicit Insert. Moving the active editor to recreate a widget steals focus.
    const book = this.panel.content;
    if (!this.panel.isVisible || !book.node.isConnected) return false;
    const activeEditor = book.activeCell?.editor;
    if (book.mode === 'edit' && !activeEditor?.hasFocus?.() && !c.anchor.cell.node.contains(document.activeElement))
      return false;
    if ((c.value.result_kind || c.value.cell_type) === 'markdown' && !c.anchor.cell.node.isConnected) return false;
    return true;
  }

  insertionIndex(c, shared) {
    const origin = shared.cells.indexOf(c.anchor.shared);
    if (origin < 0 || !c.slot || c.slot.id !== c.destinationId) return -1;
    const applied = c.group.filter(slot => slot.model).sort((a,b) => a.ordinal - b.ordinal);
    // Materialized siblings must still be the same adjacent models in reservation
    // order. If a reader moved/deleted/edited one, keep the proposal for review.
    for (let i = 0; i < applied.length; i++) {
      const slot = applied[i];
      if (shared.cells[origin + i + 1] !== slot.model || slot.changed ||
          slot.model.getSource() !== slot.source) return -1;
    }
    return origin + 1 + applied.filter(slot => slot.ordinal < c.ordinal).length;
  }

  insert(c) {
    if (!this.canInsert(c)) { this.state(c, 'Insertion unavailable · review the proposal'); return; }
    const notebook = this.panel.content, shared = notebook.model.sharedModel;
    const index = this.insertionIndex(c, shared);
    const id = c.destinationId, type = c.value.result_kind || c.value.cell_type;
    if (index < 0 || shared.cells.some(entry => entry.id === id)) {
      this.state(c, 'Placement conflict · origin or reserved siblings changed'); return;
    }
    // Consume this action before synchronous notifications. Undo never re-arms a claim.
    c.insertionClaimed = true;
    const cell = {id, cell_type:type, source:c.value.source, metadata:{}};
    if (type === 'code') Object.assign(cell, {metadata:{scrolled:false}, outputs:[], execution_count:null});
    try {
      shared.undoManager?.stopCapturing();
      shared.insertCell(index, cell);
    } catch {
      // A listener can throw after the native transaction committed. Inspect the
      // preallocated destination below; never repeat an uncertain structural write.
    } finally { shared.undoManager?.stopCapturing(); }
    const matches = shared.cells.filter(model => model.id === id);
    if (matches.length !== 1 || matches[0].cell_type !== type || matches[0].getSource() !== c.value.source) {
      this.state(c, 'Application uncertain · inspect the notebook before another request.');
      return;
    }
    const model = matches[0];
    const widget = notebook.widgets.find(w => w.model.sharedModel === model);
    if (widget && type === 'markdown') widget.rendered = false;
    const changed = (_sender, delta) => { if (delta.sourceChange) c.slot.changed = true; };
    model.changed.connect(changed);
    Object.assign(c.slot, {model, source:c.value.source, release:() => model.changed.disconnect(changed)});
    c.applied = true; this.markFinished(c); c.anchor.release();
    const jump = () => {
      const position = shared.cells.indexOf(model);
      if (position >= 0) { notebook.activeCellIndex = position; notebook.scrollToItem(position).catch(() => {}); }
      else this.notice('The generated cell is no longer in this notebook.');
    };
    c.inlineOutput?.replaceChildren(button('Go to generated cell', jump));
    c.output.replaceChildren(button('Go to generated cell', jump));
    this.responseNote(c, c.inlineOutput?.isConnected ? c.inlineOutput : c.output);
    this.syncAnswer(c);
    this.state(c, type === 'markdown' ? 'Added below · Markdown' : 'Added below · unexecuted');
  }

  write(a, text) {
    if (a.type === 'markdown') a.cell.rendered = false;
    const manager = a.shared.undoManager;
    manager?.stopCapturing();
    a.shared.setSource(text);
    manager?.stopCapturing();
  }

  apply(c, reviewed, value = c.value.source, generation = 0) {
    const a = c.anchor;
    if (c.readOnly || c.closed || c.applied || c.placement !== 'replace' || (c.value.result_kind || c.value.cell_type) !== a.type ||
        !this.guardsValid(c) || (c.diagnosticState && c.diagnosticState !== 'matched') ||
        (c.study && (this.cellRoute !== 'study' || !this.hasCellDestination() || !this.sameStudy(c.study)))) return;
    if (c.connectionChange !== this.connectionChange || !writable(a) || !this.uncontended(c) || a.generation !== generation || a.shared.getSource() !== reviewed) {
      this.notice('Cell changed while reviewing. Compare the current version again.'); this.showResult(c); return;
    }
    if (reviewed === a.original && a.changed && arguments.length < 3) {
      this.notice('This cell was edited after Send. Review the versions before applying.'); this.showResult(c); return;
    }
    if (a.shared.getSource() !== value) this.write(a, value);
    c.applied = true; this.markFinished(c); a.release();
    c.output.replaceChildren(); c.inlineOutput?.replaceChildren();
    this.responseNote(c, c.inlineOutput?.isConnected ? c.inlineOutput : c.output);
    this.syncAnswer(c);
    this.state(c, 'Applied · use Notebook Undo to revert. Earlier output is from the previous execution.');
  }
}

import { IToolbarWidgetRegistry } from '@jupyterlab/apputils';

export default {
  id: 'wb-notebook:interaction', autoStart: true, requires: [INotebookTracker, IToolbarWidgetRegistry], optional: [ICommandPalette, IDefaultFileBrowser],
  activate(app, tracker, toolbar, palette, browser) {
    registerStarter(app,browser,()=>api('options',{}),settings.baseUrl);
    installStyle();
    if (!globalThis.crypto?.randomUUID || !globalThis.crypto?.subtle) {
      function explain(panel) {
        const item = new Widget({node:element('div', 'Workbench requires localhost or HTTPS.', 'wb-toolbar')});
        panel.toolbar.insertItem(0, 'wb-notebook', item);
      }
      tracker.widgetAdded.connect((_sender, panel) => explain(panel)); tracker.forEach(explain);
      return;
    }
    const panels = new WeakMap();
    function install(panel) {
      if (!panels.has(panel)) panels.set(panel, new NotebookWorkbench(app, panel));
      return panels.get(panel);
    }
    tracker.widgetAdded.connect((_sender, panel) => install(panel));
    tracker.forEach(install);
    // Widget factories receive the actual toolbar owner. A focus change must
    // never substitute another panel or cell for that object.
    function withCell(cell, action) {
      const owner = cell && tracker.find(panel => panel.content.widgets.includes(cell));
      if (owner && !owner.isDisposed && !cell.isDisposed && ['code', 'markdown'].includes(cell.model.type)) {
        return action(install(owner), cell);
      }
      const panel = tracker.currentWidget;
      if (panel && !panel.isDisposed) {
        const wb = install(panel);
        wb.open();
        wb.notice('Choose a Code or Markdown cell and try again.');
      }
    }

    function cellAt(node) {
      if (!node) return null;
      const panel = tracker.find(p => p.content.node.contains(node));
      return panel?.content.widgets.find(cell => cell.node === node);
    }

    for (const [mode, label] of [['quick', 'wb-Q'], ['deep', 'wb-D'], ['full', 'wb-F']]) {
      const itemName = 'wb-generate-' + mode;
      const caption = generationLabels[mode] + (mode === 'full' ?
        ' — use all notebook source to generate a cell below' :
        mode === 'quick' ? ' — request a brief answer with only the essentials' : ' — generate a cell below');
      const generate = (wb, cell) => wb.generate(mode, cell);
      toolbar.addFactory('Cell', itemName, cell => {
        const control = button(label, event => {
          if (event.detail < 2) withCell(cell, generate);
        });
        control.title = caption;
        control.setAttribute('aria-label', caption);
        control.className = 'jp-ToolbarButtonComponent jp-mod-minimal wb-cell-generate';
        control.disabled = !['code', 'markdown'].includes(cell.model.type);
        return new Widget({node: control});
      });
      app.commands.addCommand('wb-notebook:generate-' + mode, {
        label: caption,
        execute: () => {
          const focused = document.activeElement;
          const notebook = tracker.find(p => p.content.node.contains(focused));
          const node = focused?.closest('.jp-Cell');
          return withCell(node ? cellAt(node) : notebook?.content.activeCell, generate);
        }
      });
    }

    registerRuleCommands(app, tracker, palette);
    registerDocumentation({app, tracker, toolbar, palette, install, api, withCell});
    const selector = '.jp-Notebook .jp-Cell:not(.jp-RawCell)';
    // Equal ranks preserve registration order inside Lumino's ranked menu.
    const group = {selector, rank: 9.5};
    app.contextMenu.addItem({...group, type:'separator'});
    app.commands.addCommand('wb-notebook:group-title', {
      label: 'Agentic-Workbench (wb)', isEnabled: () => false, execute: () => {}
    });
    app.contextMenu.addItem({...group, command: 'wb-notebook:group-title'});
    for (const [kind, label] of [['edit', 'wb: Edit cell'], ['explain', 'wb: Explain this cell'],
                                 ['ask-error', 'wb: Investigate execution error'], ['fix-error', 'wb: Propose execution fix'],
                                 ['comments', 'wb: Request based on comments']]) {
      const command = 'wb-notebook:' + kind;
      app.commands.addCommand(command, {
        label,
        execute: () => {
          const node = app.contextMenuHitTest(n => n.classList.contains('jp-Cell'));
          return withCell(cellAt(node), (wb, cell) => {
            if (kind === 'comments') return wb.fromComments(cell);
            if (kind === 'ask-error' || kind === 'fix-error') return wb.investigateError(kind === 'fix-error', cell);
            return wb.open(kind, cell);
          });
        }
      });
      app.contextMenu.addItem({...group, command});
    }
    app.contextMenu.addItem({...group, type:'separator'});
  }
};
