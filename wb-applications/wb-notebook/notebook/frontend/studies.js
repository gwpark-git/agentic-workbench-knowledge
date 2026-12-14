import {copyCells, historyCells} from './cellReturns';
import {WorkingCopy} from './workingCopy';
import {answerEvidence, continuity, intake} from './continuity';
import {hasActiveRules, rows, ruleRefusal, savedOrigin, setRuleConnection} from './rules';
import {VisitingAgents} from './visits';
import {button, choice, disclosure, element, labelled, sha256, source} from './view';

// The server authorizes each operation. Browser storage holds lookup keys only.
const reviewProtocol = 'wb.notebook.review.v1';
const answerReview = 'wb.notebook.answer-review.v1';
export const projectProtocol = 'wb.notebook.project.v1';
const jobActions = ['project-list','project-read','project-cancel-submit'];

// The receiver authorizes the final submit and every result page against
// the current saved Rule edition. Uploading a block cannot start an Agent.
async function reviewedRequest(call, body, transport, current) {
  const {epoch, action, notebook_view} = body;
  const {notebook, ...data} = body.data;
  const wire = action === 'cell-instructions' ? 'notebook-instructions' :
    action.endsWith('submit') ? 'submit' : 'result';
  const content = JSON.stringify({action, data});
  const encoded = new TextEncoder().encode(content);
  const bytes = transport.block_bytes;
  let review = {action, data};
  if (encoded.length > bytes) {
    try {
      if (encoded.length > transport.cell_capacity.http_body_bytes)
        throw Error('The encoded Notebook request exceeds the authenticated transfer budget. No turn submitted.');
      const id = crypto.randomUUID();
      const upload = {id, size:encoded.length, sha256:await sha256(content)};
      for (let offset=0; offset<encoded.length; offset+=bytes) {
        current();
        const slice = encoded.subarray(offset, offset+bytes);
        let binary = '';
        for (let i=0; i<slice.length; i+=8192)
          binary += String.fromCharCode(...slice.subarray(i,i+8192));
        const ack = await call('study', {epoch, action:'notebook-block', data:{id, offset, content:btoa(binary)}});
        if (ack.id !== id || ack.offset !== offset+slice.length)
          throw Error('The Notebook upload did not match. No turn submitted.');
      }
      review = {upload};
    } catch (error) {
      error.beforeStudyDispatch = true;
      throw error;
    }
  }
  const read = offset => {
    current();
    return call('study', {epoch, action:wire, data:{review, ...(notebook && {notebook}), ...(offset && {offset})},
      ...(notebook_view && {notebook_view})});
  };
  let reply = await read(0);
  if (reply.protocol !== reviewProtocol) return reply;
  const {size, sha256:digest} = reply;
  if (wire === 'submit' || !Number.isSafeInteger(size) || size <= 0 || size > transport.cell_capacity.http_body_bytes)
    throw Error('Unexpected Notebook result size. Check the original response in history.');
  const raw = new Uint8Array(size);
  let offset = 0;
  while (offset < size) {
    if (reply.protocol !== reviewProtocol || reply.offset !== offset || reply.size !== size || reply.sha256 !== digest)
      throw Error('The Notebook result changed. Read the original request in history.');
    const piece = atob(reply.content);
    if (!piece.length || piece.length > size-offset) throw Error('Incomplete Notebook result.');
    for (let i=0; i<piece.length; i++) raw[offset++] = piece.charCodeAt(i);
    if (offset < size) reply = await read(offset);
  }
  const text = new TextDecoder('utf-8', {fatal:true}).decode(raw);
  if (await sha256(text) !== digest) throw Error('Notebook result digest mismatch. Check the original receipt.');
  return JSON.parse(text);
}

export class Studies {
  constructor(call, panel, epoch, destinationChanged) {
    this.call = call;
    this.panel = panel;
    this.epoch = epoch;
    this.destinationChanged = destinationChanged;
    this.version = 0;
    this.drafts = new Map();
    this.profile = choice([]);
    this.activity = choice([]);
    this.record = choice([]);
    this.recordText = source('');
    this.recordActions = element('div', undefined, 'wb-action');
    this.recordEvidence = source('');
    this.proof = source('');
    this.proofBox = disclosure('Evidence for this answer', this.proof);
    this.selection = element('p');
    this.partners = choice([['', 'Ordinary study']]);
    this.question = element('textarea');
    this.excerpt = element('textarea');
    this.excerpt.readOnly = true;
    this.purpose = element('input');
    this.purpose.placeholder = 'Notebook investigation';
    this.summary = element('textarea');
    this.connectionStatus = element('p');
    this.connectionStatus.setAttribute('role', 'status');
    this.settingsStatus = element('p');
    this.model = choice([]);
    this.effort = choice([]);
    this.settingsChoices = element('div');
    this.settingsChoices.append(labelled('Model for new study', this.model), labelled('Reasoning for new study', this.effort));
    this.settingsChoices.hidden = true;
    this.model.onchange = () => this.updateEfforts();
    this.affiliationList = choice([]);
    this.individual = element('input');
    this.edgeRevision = element('input'); this.edgeRevision.type = 'number'; this.edgeRevision.min = '0';
    this.foundation = element('input');
    this.foundationVersion = element('input'); this.foundationVersion.type = 'number'; this.foundationVersion.min = '1';
    this.affiliationTopic = element('input');
    this.affiliationDescription = element('textarea');
    this.affiliationDecision = element('input');
    this.affiliationLabel = element('input');
    this.affiliationList.onchange = () => {
      const selected = this.affiliationList.selectedOptions[0];
      this.individual.value = selected?.value || '';
      this.edgeRevision.value = selected?.dataset.revision || '';
      this.affiliationLabel.value = this.affiliationPreferences?.labels?.[selected?.value] || '';
    };
    this.hint = element('p');
    this.hint.setAttribute('role', 'status');
    this.answer = source('');
    const control = (label, fn, changesTarget = false) => button(label, () => this.run(fn, changesTarget));
    this.affiliationControls = disclosure('Profile affiliations',
      control('List current affiliations', () => this.listAffiliations()), labelled('Current affiliation', this.affiliationList),
      labelled('Individual', this.individual), labelled('Expected membership revision', this.edgeRevision),
      labelled('Decision', this.affiliationDecision), control('Enroll individual', () => this.changeMembership(true)),
      control('Withdraw affiliation', () => this.changeMembership(false)),
      disclosure('Profile labels and default', labelled('Local label', this.affiliationLabel),
        control('Save local label', () => this.changeAffiliationPreferences('label')),
        control('Use individual as default', () => this.changeAffiliationPreferences('default')),
        control('Clear default', () => this.changeAffiliationPreferences('clear'))),
      disclosure('Register a new individual', labelled('Approved foundation ID', this.foundation),
        labelled('Foundation version', this.foundationVersion), labelled('Topic', this.affiliationTopic),
        labelled('Description', this.affiliationDescription), control('Register and enroll', () => this.registerAffiliated())));
    this.affiliationControls.hidden = true;
    this.start = control('Start investigation', () => this.open(), true);
    this.send = control('Send', () => this.submit());
    this.send.className = 'wb-primary';
    this.close = control('Save notebook and close Sub', () => this.park());
    this.continueStudy = control('Reconnect to selected Sub', () => this.attach(), true);
    this.listRecords = control('List requests', () => this.records());
    this.readRecord = control('Read selected record', () => this.read());
    this.checkAnswer = control('Check for answer', () => this.result());
    this.checkAnswer.hidden = true;
    this.checkAnswer.title = 'Read the original request without sending it again.';
    this.profilePicker = labelled('Session Profile', this.profile);
    this.startControls = element('div');
    this.startControls.append(labelled('Study purpose', this.purpose), labelled('Study partner', this.partners),
      this.settingsChoices, this.start, control('Refresh study partners', () => this.roster()));
    this.contextEvidence = source('');
    this.returnEvidence = element('p');
    this.returnEvidence.setAttribute('role','status');
    this.connection = disclosure('Connection options', this.startControls,
      control('Refresh Profile status', () => this.refresh()));
    const recent = disclosure('Notebook Sub history',
      labelled('Notebook Sub', this.activity), this.continueStudy,
      this.listRecords, labelled('Request record', this.record), this.readRecord, this.recordActions, this.recordText,
      this.recordEvidence,
      disclosure('Troubleshooting',
        control('Inspect selected runtime', () => this.observe()),
        control('Inspect original operation', () => this.inspect())),
      disclosure('Close current Notebook Sub',
        element('p', 'Only include material cleared for the receiving Main. Review decisions, evidence, dissent and open work. Closing submits this summary to the owner.'),
        control('Draft from viewed answer', () => this.draftReturn()),
        labelled('Handoff summary', this.summary), this.close));
    const excerpt = disclosure('Include a cell excerpt',
      element('p', 'Select a notebook cell and choose Preview selected cell. The preview is sent with your next question. Remove cell excerpt clears it.'),
      control('Preview selected cell', () => {
        this.excerpt.value = this.panel.content.activeCell?.model.sharedModel.getSource() || '';
      }), labelled('Cell excerpt to send', this.excerpt),
      control('Remove cell excerpt', () => { this.excerpt.value = ''; }));
    this.excerptNote = element('p', 'The previewed cell source will accompany your question.');
    this.composer = element('section');
    this.composer.append(labelled('Ask', this.question), this.excerptNote, this.send, this.checkAnswer, this.answer, this.proofBox);
    this.cellHelp = element('p', 'On a cell toolbar, wb-Q asks for a quick, brief answer and wb-D asks for an assumption check. Review the new cell below, then run it when ready.');
    this.excerptOptions = excerpt;
    this.visiting = new VisitingAgents(this);
    this.work = new WorkingCopy(this, control);
    this.node = element('section');
    this.node.append(this.profilePicker, this.connectionStatus, this.selection, this.settingsStatus, this.hint,
      disclosure('Research context and return', this.contextEvidence,
        control('Refresh context evidence', () => this.refresh(), true),
        control('Check Main return', () => this.checkReturn()), this.returnEvidence),
      this.composer, this.visiting.node, this.work.node, this.connection, this.affiliationControls, excerpt, recent, this.cellHelp);
    this.node.hidden = true;
    this.selection.setAttribute('role', 'status');
    this.activity.onchange = () => { this.clearRecords(); this.render(); };
    this.record.onchange = () => this.clearViewed();
    this.partners.onchange = () => { this.partnerChanged = null; this.partnerChosen = true; this.render(); };
    this.profile.onchange = () => {
      this.storeDraft();
      this.version++;
      this.bound = null;
      this.details = null;
      this.capabilities = null;
      this.partnerChanged = null;
      this.partnerChosen = false;
      this.affiliationPreferences = null;
      this.configureSettings(null);
      this.settingsStatus.textContent = '';
      this.affiliationList.replaceChildren();
      for (const field of [this.individual, this.edgeRevision, this.foundation, this.foundationVersion,
        this.affiliationTopic, this.affiliationDescription, this.affiliationDecision, this.affiliationLabel]) field.value = '';
      this.retrieveDraft(null);
      this.answer.textContent = '';
      this.partners.replaceChildren(new Option('Ordinary study', ''));
      this.render();
      this.run(() => this.refresh(), true);
    };
  }

  async configure(options) {
    const principal = options.account?.user_id || '';
    const enabled = options.managed_studies === true;
    this.workingCopyEnabled = enabled && options.working_copy === true;
    this.exchangeEnabled = enabled && options.visit_release === true;
    this.visitOrigin = enabled && options.agent_visit_origin;
    if (this.principal !== principal || this.currentEpoch !== options.epoch || !enabled) {
      this.version++;
      this.drafts.clear();
      this.draftKey = null;
      this.bound = this.details = null;
      this.capabilities = null;
      this.partnerChanged = null;
      this.partnerChosen = false;
      this.affiliationPreferences = null;
      this.settingsStatus.textContent = '';
      this.configureSettings(null);
      this.profile.replaceChildren();
      this.activity.replaceChildren();
      this.clearRecords();
      this.partners.replaceChildren(new Option('Ordinary study', ''));
      this.question.value = this.summary.value = this.excerpt.value = this.answer.textContent = '';
    }
    const path = setRuleConnection(this.panel, enabled ? options.notebook_rule_path : []);
    if (this.principal !== principal || this.currentEpoch !== options.epoch || this.rulePath !== path)
      this.initialRuleRevision = undefined;
    this.principal = principal;
    this.currentEpoch = options.epoch;
    this.rulePath = path;
    if (this.rulePath && this.initialRuleRevision === undefined) {
      this.initialRuleRevision = await sha256(JSON.stringify(rows(this.panel)));
    }
    if (enabled) {
      await this.run(() => this.refresh(), true);
      const current = this.history();
      if (this.bound && current.pending) this.pollAnswer(current.last);
    }
  }

  async request(action, data, inspectAnswer = false) {
    const version = this.version;
    const generating = ['submit','cell-submit','visit-cell'].includes(action) ||
      (action === 'workspace' && data.step !== 'status') ||
      (action === 'visit' && ['invite','ask'].includes(data.action));
    let notebookView;
    const scoped = !['profiles','overview','capabilities','partners','status','attach','open','observe',
      'lookup','retire','cell-instructions'].includes(action);
    try {
      if (generating) this.checkRuleConnection();
      if (this.rulePath && scoped) {
        if (this.panel.context.path !== this.rulePath)
          throw Error('The saved Notebook path changed. Reopen the Notebook before retrying.');
        notebookView = {path:this.panel.context.path};
      }
      // Cancellation must use the already adopted saved revision. Never save or adopt on cancellation.
      if (notebookView && action === 'project-cancel-submit') {
        notebookView = {...notebookView,revision:await sha256(JSON.stringify(rows(this.panel)))};
        const status = await this.call('rule-review',notebookView);
        if (status.previous !== status.revision || status.revision !== notebookView.revision)
          throw Error('Review the original saved Rules before cancelling this calculation.');
        data = {...data,notebook:notebookView};
      }
      if (notebookView && generating) {
        notebookView = await savedOrigin(this.panel);
        const review = await this.call('rule-review', notebookView);
        if (review.revision !== review.previous) {
          const locallyEdited = this.initialRuleRevision === review.previous;
          if (review.active.length && !locallyEdited && !window.confirm(
            'Adopt the active rules and document declarations in ' + notebookView.path + '?\n\n' +
            rows(this.panel).filter(row => row[1] === 'active').map(row => row[2]).join('\n\n')))
            throw Error('Review the marked cells before sending.');
          await this.call('rule-adopt', {...notebookView, previous:review.previous});
        }
        this.initialRuleRevision = review.revision;
        data = {...data, notebook:notebookView};
        if (version !== this.version) throw Error('The active study changed during Save.');
      }
    } catch (error) {
      error.beforeStudyDispatch = true;
      throw error;
    }
    const transport = this.capabilities?.transport;
    const authenticated = transport?.protocol === reviewProtocol && transport.principal === this.principal;
    const project = authenticated && transport.project_jobs === projectProtocol;
    if (authenticated && transport.answer_review === answerReview &&
        (action === 'cell-result' || (action === 'result' && inspectAnswer)))
      data = {...data, answer_review:answerReview,
        ...(action === 'cell-result' && inspectAnswer && {answer_inspect:true})};
    const query = jobActions.includes(action);
    if (query && !project) throw Error('This connection has no project calculation service.');
    const packet = {epoch:this.epoch(), action, data, ...(notebookView && {notebook_view:notebookView})};
    let checkOrigin = () => true;
    if (project && (query || action === 'submit' || (action === 'cell-submit' && data.kind === 'generate'))) {
      try {
        this.checkRuleConnection();
        const path = this.panel.context.path, snapshot = JSON.stringify(rows(this.panel));
        const digest = await sha256(snapshot);
        const book = await sha256('wb.project.v1\n' + path);
        checkOrigin = () => path && !this.panel.isDisposed && this.panel.context.path === path &&
          snapshot === JSON.stringify(rows(this.panel)) && (!notebookView?.revision || notebookView.revision === digest);
        if (!checkOrigin() || this.epoch() !== packet.epoch || version !== this.version)
          throw Error('The Notebook or its Rules changed. Check this request again.');
        packet.data = {...data, project:{book, rules:digest}};
      } catch (error) {
        error.beforeStudyDispatch = true;
        throw error;
      }
    }
    const current = () => {
      if (!checkOrigin() || this.version !== version || this.epoch() !== packet.epoch ||
          (notebookView && this.panel.context.path !== notebookView.path))
        throw Error('The Notebook connection changed. Review the original operation.');
    };
    const managed = authenticated && (query ||
      ['cell-instructions', 'cell-submit', 'cell-result', 'submit', 'result'].includes(action));
    const value = managed ? await reviewedRequest(this.call, packet, transport, current) : await this.call('study', packet);
    if (query) current();
    if (project && (action === 'cell-result' || action === 'result') &&
        ['completed','failed','interrupted','cancelled','refused'].includes(value.state))
      this.jobUpdate?.();
    if (this.version !== version) throw Error('The active user or study changed. Refresh its status.');
    return value;
  }

  async run(fn, changesTarget = false) {
    if (this.busy) return;
    this.busy = true;
    this.changing = changesTarget;
    this.render();
    try { await fn(); }
    catch (err) { this.hint.textContent = err.message; }
    finally { this.busy = this.changing = false; this.render(); }
  }

  key() {
    return JSON.stringify(['wb-study-v1', location.origin, this.panel.context.path, this.panel.context.contentsModel?.type,
      this.principal, this.profile.value]);
  }

  storeDraft() {
    if (!this.draftKey) return;
    const values = [this.question.value, this.excerpt.value, this.summary.value];
    if (values.some(Boolean)) this.drafts.set(this.draftKey, values);
    else this.drafts.delete(this.draftKey);
  }

  retrieveDraft(thread) {
    this.draftKey = this.key() + ':' + (thread || 'new');
    const values = this.drafts.get(this.draftKey) || ['', '', ''];
    [this.question.value, this.excerpt.value, this.summary.value] = values;
  }

  history() {
    const raw = sessionStorage.getItem(this.key());
    return raw ? JSON.parse(raw) : {};
  }

  // The command broker pins all three values at Start. Other routes may allow
  // a deliberate per-study choice, so their defaults do not supersede a Sub.
  fixedRuntime() {
    const settings = this.capabilities?.settings;
    return this.capabilities?.main_context_inheritance && settings?.source === 'command_runtime_config' &&
      settings.mutable?.length === 0 ? settings : null;
  }

  outdated(row) {
    const expected = this.fixedRuntime();
    const observed = row?.settings?.observed_at_start;
    return Boolean(expected && observed &&
      ['model', 'provider', 'effort'].some(k => observed[k] !== expected[k]));
  }

  needsInheritedStudy() {
    if (this.capabilities?.main_context_inheritance !== true) return false;
    const current = this.details?.activities?.find(row => row.thread === this.bound?.thread);
    return current?.main_context?.parent !== this.details?.main || this.outdated(current);
  }

  checkRuleConnection() {
    if ((!this.rulePath || this.rulePath !== this.panel.context.path) && hasActiveRules(this.panel))
      throw Error(ruleRefusal(this.panel));
  }

  async ensureInheritedStudy() {
    this.checkRuleConnection();
    if (this.capabilities?.main_context_inheritance !== true) return;
    if (this.fixedRuntime()) {
      // A kernel restart does not refresh an open tab's cached capabilities.
      const profile = this.profile.value;
      const live = await this.request('capabilities', {profile});
      if (profile !== this.profile.value || live.profile !== profile ||
          live.activation !== this.details?.activation || live.phase !== 'OPEN' ||
          !live.main_context_inheritance || live.settings?.source !== 'command_runtime_config' ||
          live.settings.mutable?.length !== 0 || !live.settings.model || !live.settings.provider || !live.settings.effort)
        throw Error('The active Profile or runtime changed. Refresh Profile status before sending.');
      this.capabilities = live;
      if (this.history().pending && this.needsInheritedStudy())
        throw Error('Check the outstanding answer before switching Notebook Subs.');
    }
    const revision = this.rulePath ? await sha256(JSON.stringify(rows(this.panel))) : null;
    if (!this.needsInheritedStudy() && (!revision || this.history().ruleRevision === revision)) return;
    if (this.inheritedStart) return this.inheritedStart;
    this.inheritedStart = this.openInheritedStudy(revision);
    try { await this.inheritedStart; }
    finally { this.inheritedStart = null; }
  }

  async openInheritedStudy(revision) {
    const parent = this.details?.main;
    const activation = this.details?.activation;
    const profile = this.profile.value;
    const version = this.version;
    const key = this.key();
    if (!profile || !parent || this.details?.phase !== 'OPEN' || this.details.valid_main !== true)
      throw Error('Choose a Session Profile with an open Main to continue.');
    const runtime = this.fixedRuntime();
    const settings = runtime ? {model:runtime.model, effort:runtime.effort} : null;
    let predecessor = '';
    for (;;) {
      const identity = [key, parent, activation, predecessor];
      if (revision) identity.push(revision);
      const digest = await sha256(JSON.stringify(identity));
      if (version !== this.version || key !== this.key()) throw Error('The active Notebook connection changed.');
      const operation = digest.slice(0,8) + '-' + digest.slice(8,12) + '-5' + digest.slice(13,16) +
        '-8' + digest.slice(17,20) + '-' + digest.slice(20,32);
      const result = await this.request('open', {profile, activation, operation, purpose:'Notebook continuation',
        ...(settings && {settings})});
      if (result.operation !== operation || result.activation !== activation)
        throw Error('The Notebook continuation receipt differs from its original request.');
      if (['AWAITING_PARENT', 'RETIRED'].includes(result.state)) {
        predecessor = operation;
        continue;
      }
      if (result.state !== 'ACTIVE' || result.main_context?.parent !== parent || !result.thread || !result.session)
        throw Error('The runtime did not confirm a Sub that inherited this Main.');
      if (runtime && !result.settings?.observed_at_start)
        throw Error('The Notebook runtime did not confirm its settings. No question was sent.');
      if (this.outdated(result)) {
        // Follow the same deterministic successor as retirement. Never close
        // the earlier Sub, copy its requests or replay a generation.
        if (!this.details.activities?.some(row => row.thread === result.thread && this.outdated(row)))
          throw Error('Notebook settings changed while connecting. Refresh Profile status before sending.');
        predecessor = operation;
        continue;
      }
      const saved = this.history();
      this.remember({...((saved.thread === result.thread) ? saved : {}), open:operation,
        thread:result.thread, session:result.session, activation, ...(revision && {ruleRevision:revision})});
      await this.refresh();
      if (version !== this.version || this.bound?.thread !== result.thread || this.needsInheritedStudy())
        throw Error('The inherited Notebook Sub could not be reattached.');
      return;
    }
  }

  remember(record) {
    const encoded = JSON.stringify(record);
    sessionStorage.setItem(this.key(), encoded);
    if (record.thread) sessionStorage.setItem(this.key() + ':' + record.thread, encoded);
  }

  render() {
    if (!this.answer.textContent || this.proofKey !== this.key() + ':' + this.bound?.thread)
      this.proof.textContent = '';
    this.proofBox.hidden = !this.proof.textContent;
    this.visiting.render();
    this.work.render();
    const row = this.details?.activities?.find(r => r.thread === this.bound?.thread) || this.selected();
    this.contextEvidence.textContent = continuity(this.details, row, this.capabilities,
      this.rulePath && this.initialRuleRevision, row && row.thread === this.bound?.thread && this.visiting.scope());
    if (this.returnKey !== this.key()) {
      this.returnKey = this.key();
      this.returnEvidence.textContent = '';
    }
    const open = this.details?.phase === 'OPEN' && this.details.valid_main === true;
    const inherits = this.capabilities?.main_context_inheritance === true;
    const roles = this.capabilities?.roles;
    this.profilePicker.hidden = this.profile.options.length <= 1;
    this.startControls.hidden = inherits &&
      !(roles?.affiliated || roles?.global_guest || roles?.profile_default || !this.settingsChoices.hidden);
    this.composer.hidden = this.excerptOptions.hidden = this.cellHelp.hidden = !this.bound && !(open && inherits);
    for (const control of this.node.querySelectorAll('button')) control.disabled = Boolean(this.busy);
    this.start.disabled = this.busy || !open || this.capabilities?.can_start === false || this.partnerChanged;
    this.send.disabled = this.busy || !open || (!this.bound && !this.needsInheritedStudy()) ||
      Boolean(this.bound && this.history().pending);
    this.checkAnswer.hidden = !this.bound || !this.history().pending;
    this.excerptNote.hidden = !this.excerpt.value;
    this.close.disabled = this.busy || !this.bound;
    const selected = this.selected();
    this.continueStudy.disabled = this.busy || !open || selected?.state !== 'ACTIVE';
    this.listRecords.disabled = this.busy || !selected;
    this.readRecord.disabled = this.busy || !this.record.value;
    this.activity.disabled = this.record.disabled = Boolean(this.busy);
    this.profile.disabled = Boolean(this.busy);
    this.model.disabled = this.effort.disabled = Boolean(this.busy);
    this.affiliationControls.hidden = !this.capabilities?.roles?.manage_affiliations;
    this.question.readOnly = this.summary.readOnly = Boolean(this.changing);
    this.destinationChanged();
  }

  async refresh() {
    const previous = this.profile.value;
    const previousThread = this.activity.value;
    this.clearRecords();
    this.details = this.bound = this.capabilities = null;
    const {profiles} = await this.request('profiles', {});
    this.profile.replaceChildren(...(profiles.length > 1 ? [new Option('Choose a Session Profile', '')] : []),
      ...profiles.map(p => new Option(p, p)));
    if (profiles.includes(previous)) this.profile.value = previous;
    this.details = this.profile.value ? await this.request('status', {profile:this.profile.value}) : null;
    this.bound = null;
    this.selection.textContent = '';
    this.activity.replaceChildren();
    if (!this.details) {
      this.connectionStatus.textContent = profiles.length ? 'Choose the active Session Profile.' :
        'No Session Profile is available to this account.';
      this.settingsStatus.textContent = '';
      return;
    }
    const p = this.details;
    const saved = this.history();
    const capability = await this.request('capabilities', {profile:this.profile.value});
    if (capability.schema === 'wb.managed-study-capabilities.v1' && capability.reported !== false) {
      if (capability.profile !== p.profile || capability.activation !== p.activation || capability.phase !== p.phase)
        throw Error('The active Profile changed during discovery. Refresh before connecting.');
      this.capabilities = capability;
    }
    const settings = this.capabilities?.settings;
    const remembered = previous === p.profile ? {model:this.model.value, effort:this.effort.value} : {};
    this.configureSettings(settings, saved.open && !saved.thread ? saved.settings : remembered);
    this.settingsStatus.textContent = settings?.model
      ? 'Study configuration · ' + settings.model + ' · reasoning ' + (settings.effort || 'unknown') +
        ' · policy selection for new studies'
      : 'Study configuration is unavailable on this route.';
    this.activity.add(new Option('Choose a Notebook Sub', ''));
    let restored;
    for (const row of p.activities || []) {
      const label = [row.role, row.task || row.purpose, row.origin, row.state, 'runtime: ' + (row.native_state || 'unknown'), row.assignment?.ordinal].filter(Boolean).join(' · ');
      if (row.role === 'Sub' && row.thread && row.session) {
        this.activity.add(new Option(label, row.thread));
        const commissioned = !saved.open && !saved.thread && this.visitOrigin?.profile === p.profile &&
          this.visitOrigin.activation === p.activation && this.visitOrigin.thread === row.thread &&
          this.visitOrigin.session === row.session;
        if (row.state === 'ACTIVE' && (commissioned ||
            (row.thread === saved.thread && row.session === saved.session && p.activation === saved.activation))) {
          restored = row;
          this.activity.value = row.thread;
          if (row.assignment) {
            const partner = row.assignment;
            this.selection.textContent = ['Study partner', partner.guest || partner.individual,
              partner.ordinal || partner.assignment, partner.state].filter(Boolean).join(' · ');
          }
        }
      }
    }
    if (previous === p.profile && Array.from(this.activity.options).some(option => option.value === previousThread)) {
      this.activity.value = previousThread;
    }
    if (restored && this.outdated(restored) && !saved.pending) {
      this.settingsStatus.textContent = 'Study configuration · ' + settings.model +
        ' · reasoning ' + settings.effort + ' · next request reconnects automatically. Earlier answers remain in Notebook Sub history.';
      restored = null;
    }
    if (restored && p.phase === 'OPEN' && p.valid_main === true) {
      const target = this.target(restored);
      const confirmed = await this.request('attach', target);
      if (confirmed.thread !== target.thread || confirmed.session !== target.session ||
          confirmed.activation !== target.activation)
        throw Error('The attached study differs from its original identity.');
      this.bound = target;
      if (confirmed.settings) restored.settings = confirmed.settings;
      if (!saved.thread) this.remember({...saved, ...target});
      const observed = confirmed.settings?.observed_at_start;
      if (observed) this.settingsStatus.textContent = 'Study configuration · ' + observed.model +
        ' · reasoning ' + (observed.effort || 'unknown') + ' · confirmed at Start';
    }
    if (p.phase === 'OPEN' && p.valid_main === true && !this.bound && this.capabilities?.roles &&
        (this.capabilities.roles.affiliated || this.capabilities.roles.global_guest || this.capabilities.roles.profile_default))
      await this.roster();
    const draftThread = this.bound?.thread || saved.thread;
    if (this.draftKey !== this.key() + ':' + (draftThread || 'new')) {
      this.storeDraft();
      this.retrieveDraft(draftThread);
    }
    const boundRow = (p.activities || []).find(row => row.thread === this.bound?.thread);
    if (this.bound || this.capabilities?.main_context_inheritance !== true) this.connection.open = !this.bound;
    if (boundRow) {
      this.connectionStatus.textContent =
        p.profile + ' · ' + (boundRow.task || boundRow.purpose || 'Notebook Sub') + ' · ' + boundRow.thread.slice(0, 8);
    } else {
      this.connectionStatus.textContent = p.profile + ' · ' + p.phase;
      if (p.phase === 'OPEN' && p.valid_main === true) {
        this.connectionStatus.textContent += this.capabilities?.main_context_inheritance === true
          ? ' · Your first request opens a Notebook Sub.' : ' · Start or reconnect to a Notebook Sub.';
      }
    }
    if (saved.open && !saved.thread) this.connectionStatus.textContent += ' Previous start awaiting confirmation.';
  }

  configureSettings(settings, selection) {
    const choices = settings?.mutable?.includes('new_study') ? Object.keys(settings.choices || {}) : [];
    this.settingsChoices.hidden = choices.length === 0;
    this.model.replaceChildren(new Option('Profile default', ''), ...choices.map(model => new Option(model, model)));
    this.model.value = choices.includes(selection?.model) ? selection.model : '';
    this.updateEfforts(selection?.effort);
  }

  updateEfforts(selected = '') {
    const settings = this.capabilities?.settings;
    const model = this.model.value || settings?.model;
    const choices = settings?.choices?.[model] || [];
    const defaultEffort = (model === settings?.model ? settings?.effort : null) || (choices.length === 1 ? choices[0] : null);
    this.requiresEffort = choices.length > 0 && !defaultEffort;
    const label = defaultEffort ? 'Study default · ' + defaultEffort : choices.length ? 'Choose reasoning' : 'No reasoning setting';
    this.effort.replaceChildren(new Option(label, ''), ...choices.map(effort => new Option(effort, effort)));
    this.effort.value = choices.includes(selected) ? selected : '';
  }

  async listAffiliations() {
    const {affiliations, preferences} = await this.request('affiliations', {profile:this.profile.value, activation:this.details.activation});
    this.affiliationPreferences = preferences || null;
    this.affiliationList.replaceChildren(new Option('Select an affiliation', ''), ...affiliations.map(row => {
      const option = new Option([row.individual, row.local_label || row.topic].filter(Boolean).join(' · '), row.individual);
      option.dataset.revision = String(row.revision);
      return option;
    }));
  }

  async affiliationChange(action, payload) {
    if (!this.capabilities?.roles?.manage_affiliations) throw Error('This Profile does not admit affiliation changes.');
    const data = {profile:this.profile.value, activation:this.details.activation, ...payload};
    const key = this.key() + ':affiliation:' + data.activation;
    const digest = await sha256(JSON.stringify([action, data]));
    const prior = JSON.parse(sessionStorage.getItem(key) || '{}');
    if (prior.operation && prior.digest !== digest)
      throw Error('Resolve the earlier affiliation request with its original values before changing the request.');
    const operation = prior.operation || crypto.randomUUID();
    sessionStorage.setItem(key, JSON.stringify({operation, digest}));
    const result = await this.request(action, {...data, operation});
    if (result.operation !== operation) throw Error('The affiliation receipt does not match the request.');
    if (result.state === 'REFUSED') {
      sessionStorage.removeItem(key);
      throw Error('Correct the affiliation fields before sending the request.');
    }
    if (result.state === 'INDIVIDUAL_CREATED') {
      this.hint.textContent = result.individual + ' was registered. Enrollment can be retried with the same request.';
      return;
    }
    sessionStorage.removeItem(key);
    await this.listAffiliations();
    this.capabilities = await this.request('capabilities', {profile:this.profile.value});
    await this.roster();
    this.hint.textContent = result.individual ? 'Affiliation saved · ' + result.individual : 'Profile preferences saved.';
  }

  registerAffiliated() {
    return this.affiliationChange('register-affiliated', {
      foundation:this.foundation.value.trim(), foundation_version:Number(this.foundationVersion.value),
      topic:this.affiliationTopic.value.trim(), description:this.affiliationDescription.value.trim(),
      decision:this.affiliationDecision.value.trim()
    });
  }

  changeMembership(active) {
    return this.affiliationChange('set-membership', {
      individual:this.individual.value.trim(), active, expected:this.edgeRevision.value === '' ? -1 : Number(this.edgeRevision.value),
      decision:this.affiliationDecision.value.trim()
    });
  }

  changeAffiliationPreferences(change) {
    const current = this.affiliationPreferences;
    if (!current) throw Error('List the current affiliations before editing Profile preferences.');
    if (change === 'label' && current.default_unavailable)
      throw Error('Choose a new default or clear the unavailable default first.');
    const individual = this.individual.value.trim();
    if (change !== 'clear' && !individual) throw Error('Select the affiliation to change.');
    const labels = {...current.labels};
    if (change === 'label') {
      const label = this.affiliationLabel.value.trim();
      if (label) labels[individual] = label;
      else delete labels[individual];
    }
    return this.affiliationChange('set-affiliation-preferences', {
      expected:current.revision, labels, decision:this.affiliationDecision.value.trim(),
      default:change === 'default' ? individual : change === 'clear' ? null : current.default
    });
  }

  target(row) {
    return {profile:this.profile.value, activation:row.activation, thread:row.thread, session:row.session};
  }

  selected() {
    return this.details?.activities?.find(row => row.role === 'Sub' && row.thread && row.thread === this.activity.value);
  }

  clearViewed() {
    this.readToken = null;
    this.recordActions.replaceChildren();
    this.viewed = null;
    this.recordEvidence.textContent = this.recordText.textContent = '';
  }

  clearRecords() {
    this.record.replaceChildren();
    this.clearViewed();
  }

  draftReturn() {
    const row = this.viewed;
    if (!row || row.operation !== this.record.value || row.thread !== this.bound?.thread ||
        this.selected()?.thread !== row.thread || this.history().park)
      throw Error('Read a completed answer from the current Sub before preparing a handoff.');
    if (this.summary.value.trim()) throw Error('Preserve the current draft before preparing a different one.');
    this.summary.value = 'Sub report · ' + row.operation + '\n' + row.answer;
    this.summary.focus();
    this.hint.textContent = 'Local draft only. Check the release scope and edit before closing.';
  }

  async records() {
    this.clearRecords();
    const row = this.selected();
    if (!row) throw Error('Choose a Notebook Sub.');
    const {records} = await this.request('records', this.target(row));
    for (const receipt of records) {
      const label = receipt.kind === 'submit' ? 'Research request' : 'Study handoff';
      const option = new Option([label, receipt.state, receipt.operation].join(' · '), receipt.operation);
      option.dataset.kind = receipt.kind;
      this.record.add(option);
    }
    this.hint.textContent = records.length ? 'Select a record to read.' : 'No requests for this Notebook Sub.';
  }

  async read() {
    this.clearViewed();
    const row = this.selected();
    const option = this.record.selectedOptions[0];
    if (!row || !option) throw Error('Select a request record.');
    const operation = option.value;
    const token = this.readToken = {};
    const version = this.version, path = this.panel.context.path;
    const current = () => token === this.readToken && version === this.version &&
      !this.panel.isDisposed && this.panel.context.path === path &&
      this.selected()?.thread === row.thread && this.record.value === operation;
    if (option.dataset.kind === 'submit') {
      const res = await this.request('result', {...this.target(row), operation}, true);
      if (!current()) return;
      if (res.operation && res.operation !== operation) throw Error('Check the original request identity.');
      this.recordEvidence.textContent = answerEvidence(operation, res);
      if (res.state === 'completed' && res.messages?.length && res.operation === operation)
        this.viewed = {operation, thread:row.thread, answer:res.messages.map(m => m.text).join('\n\n')};
      const messages = (res.messages || []).map(message => message.text);
      this.recordText.textContent = messages.join('\n\n') || res.state;
      // Historic responses are read-only. Keep the unmodified envelope available.
      if (res.operation === operation && res.state === 'completed' &&
          res.input_evidence?.state === 'native_input_verified' && messages.length) {
        if (this.capabilities?.transport?.answer_review === answerReview) {
          if (res.input_evidence.operation === operation && typeof res.history_preview === 'string') {
            const raw = disclosure('Original messages', source(this.recordText.textContent));
            const parts = historyCells(messages.at(-1), res.history_preview, operation);
            if (parts) {
              const status = element('span', 'History is read only. Review before copying.');
              status.setAttribute('role','status');
              this.recordActions.append(button('Copy cells', () => {
                if (!current()) { this.clearReading(); return; }
                try { copyCells(parts, text => { status.textContent = text; }); }
                catch (error) { status.textContent = error.message; }
              }), status);
            }
            this.recordText.textContent = res.history_preview;
            this.recordText.append(raw);
          }
          return;
        }
        let typed;
        try { typed = JSON.parse(messages.at(-1)); } catch { return; }
        if (typed?.schema === 'wb.jupyter.cell-response.v2' && typed.edit_id === operation) {
          const content = typed.result?.source ?? typed.result?.text;
          if (typeof content === 'string') {
            const raw = disclosure('Original messages', source(this.recordText.textContent));
            this.recordText.textContent = content;
            this.recordText.append(raw);
          }
        }
      }
    } else {
      const res = await this.request('lookup', {profile:this.profile.value, operation});
      if (current()) this.recordText.textContent = res.summary || res.state;
    }
  }

  async open() {
    if (this.partnerChanged) throw Error('Select an available partner or choose Ordinary study.');
    if (this.requiresEffort && !this.effort.value) throw Error('Choose an approved reasoning setting for this model.');
    const record = this.history();
    const purpose = this.purpose.value.trim() || 'Notebook investigation';
    const partner = this.partners.value;
    const settings = !this.settingsChoices.hidden && (this.model.value || this.effort.value) ? {
      ...(this.model.value ? {model:this.model.value} : {}),
      ...(this.effort.value ? {effort:this.effort.value} : {})
    } : null;
    this.selection.textContent = '';
    const digest = await sha256(JSON.stringify([purpose, partner, this.details.activation, ...(settings ? [settings] : [])]));
    let operation = crypto.randomUUID();
    if (record.open && !record.thread) {
      if (record.digest !== digest) throw Error('Inspect the pending start before changing its purpose or partner.');
      operation = record.open;
    }
    // A deliberate new investigation has a fresh key. A refresh never calls open.
    const next = {open:operation, activation:this.details.activation, digest, ...(settings ? {settings} : {})};
    this.remember(next);
    const result = await this.request('open', {profile:this.profile.value, activation:this.details.activation,
      operation, purpose, ...(partner ? {partner} : {}), ...(settings ? {settings} : {})});
    if (result.thread && result.session) {
      this.remember({...next, thread:result.thread, session:result.session});
      this.answer.textContent = '';
    }
    await this.refresh();
  }

  async attach() {
    const row = (this.details?.activities || []).find(item => item.thread === this.activity.value);
    if (!row) throw Error('Choose a Notebook Sub.');
    const target = this.target(row);
    await this.request('attach', target);
    const record = JSON.parse(sessionStorage.getItem(this.key() + ':' + row.thread) || '{}');
    this.remember({...record, ...target});
    this.answer.textContent = '';
    await this.refresh();
  }

  async observe() {
    const row = (this.details?.activities || []).find(item => item.thread === this.activity.value);
    if (!row) throw Error('Choose a Notebook Sub.');
    const observed = await this.request('observe', this.target(row));
    this.hint.textContent = 'Native runtime · ' + (observed.state || 'unknown') + ' · ' + observed.observed_at;
  }

  async roster() {
    const roles = this.capabilities?.roles;
    const previous = this.partnerChanged || this.partners.value ||
      (!this.partnerChosen && roles?.profile_default ? 'profile-default' : '');
    const {partners} = await this.request('partners', {profile:this.profile.value});
    this.partners.replaceChildren(new Option('Ordinary study', ''),
      ...partners.map(p => p.kind === 'global' ? new Option('Global guest · ' + p.guest, p.guest) :
        new Option([p.individual, p.local_label || p.topic].filter(Boolean).join(' · '), p.individual)));
    if (roles?.profile_default && roles.default_available)
      this.partners.insertBefore(new Option('Profile default', 'profile-default'), this.partners.firstChild);
    this.partnerChanged = previous && ![...this.partners.options].some(option => option.value === previous) ? previous : null;
    if (this.partnerChanged) {
      const missing = new Option('Previous partner is unavailable. Select a partner.', '');
      missing.disabled = true;
      this.partners.add(missing);
      this.partners.selectedIndex = this.partners.options.length - 1;
    } else this.partners.value = previous;
    this.hint.textContent = partners.length ? 'Select a partner before starting a new study.' : 'No eligible study partners.';
  }

  async submit() {
    const message = this.question.value, excerpt = this.excerpt.value;
    if (!message.trim()) throw Error('Enter a question.');
    await this.ensureInheritedStudy();
    if (!this.bound) throw Error('Connect the intended study.');
    const previous = this.history();
    const originKey = this.key();
    const questionDigest = await sha256(JSON.stringify([message, excerpt]));
    if (previous.pending && previous.questionDigest !== questionDigest) {
      throw Error('Read the original result before sending a different question.');
    }
    const operation = previous.pending ? previous.last : crypto.randomUUID();
    const payload = {...this.bound, operation, message};
    if (excerpt) payload.excerpt = excerpt;
    this.remember({...previous, last:operation, pending:true, questionDigest});
    try {
      await this.request('submit', payload);
    } catch (error) {
      if (!previous.pending && originKey === this.key() && this.history().last === operation &&
          (error.beforeStudyDispatch || error.message.startsWith('Notebook preflight refused:')))
        this.remember(previous);
      throw error;
    }
    this.question.value = this.excerpt.value = this.answer.textContent = '';
    this.hint.textContent = 'Question sent. Check for answer refreshes this request.';
    this.pollAnswer(operation);
  }

  async result() {
    const original = this.history();
    if (!original.last || !original.thread) throw Error('No recorded study request for this Notebook and Profile.');
    const result = await this.request('result', {profile:this.profile.value, activation:original.activation,
      thread:original.thread, session:original.session, operation:original.last});
    if (result.operation && result.operation !== original.last)
      throw Error('Check the original question identity before continuing.');
    this.proofKey = this.key() + ':' + original.thread;
    this.proof.textContent = answerEvidence(original.last, result);
    this.answer.textContent = (result.messages || []).map(m => m.text).join('\n\n');
    const state = String(result.state).toUpperCase();
    this.hint.textContent = ['COMPLETED','SUCCEEDED','DONE'].includes(state) ? 'Answer ready below.' :
      ['FAILED', 'CANCELLED', 'REFUSED', 'INTERRUPTED'].includes(state)
        ? 'Question ' + state.toLowerCase() + '. Read the original request in Notebook Sub history.'
        : 'Waiting for the study’s answer. Check for answer refreshes this request.';
    if (['COMPLETED','SUCCEEDED','FAILED','CANCELLED','REFUSED','INTERRUPTED','DONE'].includes(state)) {
      this.remember({...original, pending:false});
    }
  }

  pollAnswer(operation, attempts = 0) {
    clearTimeout(this.answerTimer);
    this.answerTimer = setTimeout(async () => {
      if (!this.node.isConnected || !this.bound) return;
      const current = this.history();
      if (!current.pending || current.last !== operation) return;
      if (!this.busy) await this.run(() => this.result());
      const latest = this.history();
      if (latest.pending && latest.last === operation) this.pollAnswer(operation, attempts + 1);
    }, attempts < 90 ? 2500 : 5000);
  }

  async inspect() {
    const previous = this.history();
    const operation = previous.park || previous.last || previous.open;
    if (!operation) throw Error('No original study operation is available in this tab.');
    const result = await this.request('lookup', {profile:this.profile.value, operation});
    this.proof.textContent = '';
    this.answer.textContent = JSON.stringify(result, null, 2);
    if (operation === previous.open && !previous.thread && result.thread && result.session) {
      this.remember({...previous, thread:result.thread, session:result.session});
      await this.refresh();
    }
  }

  async checkReturn() {
    const key = this.key() + ':last-return';
    const record = JSON.parse(sessionStorage.getItem(key) || 'null');
    if (!record) throw Error('This tab has no close request for this Notebook and Profile.');
    const receipt = await this.request('lookup', {profile:this.profile.value, operation:record.operation});
    if (key !== this.key() + ':last-return' || receipt.operation !== record.operation ||
        ['thread','activation','session'].some(k => receipt[k] != null && receipt[k] !== record[k]))
      throw Error('The receiving owner returned a different operation.');
    if (receipt.state === 'AWAITING_PARENT') {
      record.queued = true;
      sessionStorage.setItem(key, JSON.stringify(record));
    }
    this.returnEvidence.textContent = record.thread + ' · ' + record.operation + ' · ' + intake(receipt, record.queued);
  }

  async park() {
    const record = this.history();
    if (this.work.key && JSON.parse(sessionStorage.getItem(this.work.key) || '{}').pending)
      throw Error('Check the pending working-copy task before closing its Sub.');
    if (this.visiting.scope()) {
      const current = await this.visiting.request('status', {});
      if (!Array.isArray(current.visits) || current.visits.some(v => v.state !== 'returned'))
        throw Error('Resolve open visits before closing their only access path.');
    }
    if (record.pending) throw Error('Check the outstanding study request before Parking.');
    if (this.question.value.trim()) throw Error('Send or preserve your unsent question before Parking.');
    if (!this.summary.value.trim()) throw Error('Enter a handoff for this study.');
    if (new TextEncoder().encode(this.summary.value).length > 4096)
      throw Error('The managed handoff accepts 4,096 UTF-8 bytes. Edit the draft and retain the original reference.');
    await this.panel.context.save();
    if (this.panel.context.model.dirty) throw Error('Resolve the Notebook save before Parking.');
    const operation = record.park || crypto.randomUUID();
    const closeKey = this.key() + ':last-return';
    const close = {...this.bound, operation};
    sessionStorage.setItem(closeKey, JSON.stringify(close));
    this.remember({...record, park:operation});
    const retired = await this.request('retire', {...this.bound, operation, summary:this.summary.value});
    if (retired.operation !== operation || closeKey !== this.key() + ':last-return')
      throw Error('Check the original close operation for this Notebook.');
    const queued = retired.state === 'AWAITING_PARENT';
    sessionStorage.setItem(closeKey, JSON.stringify({...close, queued}));
    this.returnEvidence.textContent = close.thread + ' · ' + operation + ' · ' + intake(retired, queued);
    if (queued) {
      this.summary.value = '';
      await this.refresh();
      this.hint.textContent = 'Waiting for Main. See Research context and return.';
      this.returnEvidence.closest('details').open = true;
      return;
    }
    if (String(retired.state).toUpperCase() !== 'RETIRED') {
      this.hint.textContent = 'Parking pending · ' + retired.state + '. Inspect the original operation.';
      return;
    }
    this.summary.value = this.answer.textContent = '';
    await this.refresh();
    if (retired.resource_scope === 'native-only') this.hint.textContent = 'Study retired. Notebook saved. Its kernel remains independent.';
  }
}
