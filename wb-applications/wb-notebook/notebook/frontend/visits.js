import {Exchange} from './exchange';
import {button, choice, disclosure, element, labelled, sha256, source} from './view';

// One connected study owns its visiting agent controls and original operation keys.
export class VisitingAgents {
  constructor(studies) {
    this.studies = studies;
    const act = (label, fn) => button(label, () => studies.run(fn));
    this.sources = choice([]);
    this.agents = choice([]);
    this.agents.multiple = true;
    this.visits = choice([]);
    this.visits.multiple = true;
    this.settings = choice([]);
    this.cellTarget = element('input');
    this.cellTarget.type = 'checkbox';
    this.accounts = element('div');
    this.context = element('textarea');
    this.readers = element('input');
    this.output = source('');
    this.discussion = new Map();
    this.discussionNote = element('p');
    this.sources.onchange = () => this.showAgents();
    this.visits.onchange = () => this.showAccounts();
    this.cancel = act('Cancel latest run of selected visit', () => this.cancelLatest());
    this.cancel.hidden = true;
    this.exchange = new Exchange(this, act);
    this.node = disclosure('Visiting agents',
      act('Find visiting agents', () => this.discover()),
      labelled('Source Session Profile', this.sources), labelled('Agents to invite', this.agents),
      labelled('Visit model and reasoning', this.settings),
      disclosure('Include earlier study discussion',
        act('Include viewed study answer', () => this.includeDiscussion()), this.discussionNote,
        act('Clear selected discussion', () => this.clearDiscussion())),
      act('Ask selected agents', () => this.invite()),
      labelled('Send cell actions to selected agents for independent answers', this.cellTarget),
      labelled('Visits in this study', this.visits),
      act('Continue selected visit', () => this.ask()),
      act('Read latest answer for selected visit', () => this.readLatest()), this.cancel,
      act('Check original visit request', () => this.check()),
      this.exchange.node,
      disclosure('Return selected agents', this.accounts, labelled('Context to record at source', this.context),
        disclosure('Additional experience readers',
          labelled('Approved host Profiles, separated by commas', this.readers)),
        act('Return to source', () => this.returnSelected())),
      act('Read this Profile’s returned context', async () => this.show(await this.request('recall', {}))),
      this.output);
    this.node.hidden = true;
  }

  scope() {
    const s = this.studies;
    return s.visitOrigin && s.bound && Object.entries(s.visitOrigin).every(([k,v]) => s.bound[k] === v) ? JSON.stringify([s.key(), s.currentEpoch, s.bound]) : null;
  }

  render() {
    const scope = this.scope();
    if (scope !== this.scopeKey) {
      this.scopeKey = scope;
      this.node.open = this.cellTarget.checked = false;
      this.directory = null;
      this.cancel.hidden = true;
      this.clearDiscussion();
      this.sources.replaceChildren(); this.agents.replaceChildren(); this.settings.replaceChildren();
      this.visits.replaceChildren(); this.accounts.replaceChildren();
      this.readers.value = this.context.value = this.output.textContent = '';
    }
    this.node.hidden = !scope;
    this.exchange.render();
  }

  clearDiscussion() {
    this.discussion.clear();
    this.discussionNote.textContent = '';
  }

  includeDiscussion() {
    const s = this.studies;
    if (s.selected()?.thread !== s.bound?.thread || s.record.selectedOptions[0]?.dataset.kind !== 'submit' ||
        !s.record.value || !s.recordText.textContent.trim())
      throw Error('Read an answer from this study under Recent requests, then include it.');
    this.discussion.set(s.record.value, s.recordText.textContent);
    this.discussionNote.textContent = [...this.discussion.values()].join('\n\n');
  }

  async send(action, data) {
    const scope = this.scope();
    if (!scope) throw Error('Connect to an active study.');
    const result = await this.studies.request(action, {...this.studies.bound, ...data});
    if (this.scope() !== scope) throw Error('Reconnect the original study to read the visit result.');
    return result;
  }

  request(action, data) { return this.send('visit', {action, data}); }

  async discover() {
    this.directory = await this.request('discover', {});
    this.cancel.hidden = this.directory.cancel_supported !== true;
    const sources = [...new Set(this.directory.agents.map(item => item.source))];
    const previous = this.sources.value;
    this.sources.replaceChildren(...sources.map(name => new Option(name, name)));
    if (sources.includes(previous)) this.sources.value = previous;
    this.showAgents();
    const settings = this.directory.allowed_settings || [];
    this.settings.replaceChildren(new Option('Host default', ''), ...settings.map((setting, index) =>
      new Option([setting.provider, setting.model, setting.effort].join(' · '), String(index))));
    this.showVisits(this.directory.visits);
  }

  showAgents() {
    const selected = this.directory.agents.filter(agent => agent.source === this.sources.value);
    this.agents.replaceChildren(...selected.map(agent =>
      new Option([agent.individual, agent.topic || agent.foundation].filter(Boolean).join(' · '), agent.individual)));
  }

  showVisits(rows) {
    const prior = new Set([...this.visits.selectedOptions].map(item => item.value));
    this.visits.replaceChildren(...rows.filter(row => row.visit).map(row => {
      const option = new Option([row.individual, row.source, row.state, row.visit.slice(0,8)].join(' · '), row.visit);
      option.dataset.individual = row.individual;
      option.dataset.state = row.state;
      option.selected = prior.has(row.visit);
      return option;
    }));
    this.showAccounts();
  }

  showAccounts() {
    const previous = new Map([...this.accounts.querySelectorAll('textarea')].map(field => [field.dataset.visit, field.value]));
    this.accounts.replaceChildren(...[...this.visits.selectedOptions].map(option => {
      const field = element('textarea');
      field.dataset.visit = option.value;
      field.value = previous.get(option.value) || '';
      return labelled('Experience for ' + option.dataset.individual + ' · ' + option.value.slice(0,8), field);
    }));
  }

  show(value) {
    const rows = value.visits || (value.visit ? [value] : null);
    this.output.textContent = rows ? rows.map(row =>
      [row.individual || row.visit, row.source, row.run?.state || row.state,
        row.run?.result?.answer, ...(row.run?.result?.notebook_reads || []).map(r =>
          'Reference read · ' + r.id.slice(0, 10) + ' · edition ' + r.edition.slice(0, 10) +
          ' · lines ' + r.first_line + '–' + (r.first_line + r.lines - 1)),
        row.error && (row.error.message || row.error.code || row.error)].filter(Boolean).join('\n')
    ).join('\n\n') : JSON.stringify(value, null, 2);
    this.node.open = true;
  }

  operationKey() {
    if (!this.scope()) throw Error('Connect to an active study.');
    return this.studies.key() + ':visit:' + JSON.stringify(this.studies.bound);
  }

  async mutate(action, data, cell) {
    const key = this.operationKey();
    const discussion = ['invite','ask'].includes(action) ? [...this.discussion.keys()] : [];
    const digest = await sha256(JSON.stringify([action, data, cell, discussion]));
    if (key !== this.operationKey()) throw Error('The active study changed.');
    const saved = JSON.parse(sessionStorage.getItem(key) || '{}');
    if (saved.pending && digest !== saved.digest)
      throw Error('Check the original visit request before sending a different request.');
    const operation = saved.pending ? saved.operation : crypto.randomUUID();
    const receipt = {action, operation, digest, pending:true, visit:data.visit, visits:data.visits};
    sessionStorage.setItem(key, JSON.stringify(receipt));
    let value;
    try {
      const selected = discussion.length ? {discussion} : {};
      value = cell ? await this.send('visit-cell', {invitation:{...data, operation}, cell_request:cell, ...selected}) :
        await this.send('visit', {action, data:{...data, operation}, ...selected});
    } catch (error) {
      if (!saved.pending && (error.beforeStudyDispatch || error.message.startsWith('Notebook preflight refused:') || /\((unsupported_setting|invalid_contract|visit_unavailable)\)/.test(error.message)))
        sessionStorage.setItem(key, JSON.stringify({...receipt, pending:false}));
      throw error;
    }
    if (action === 'ask' && !value.individual && value.run?.operation)
      value = await this.request('status', {visit:data.visit, operation:value.run.operation});
    this.show(value);
    this.clearDiscussion();
    const rows = value.visits || [value];
    const pending = action === 'return' ? rows.some(row => row.state !== 'returned') :
      rows.some(row => ['prepared','dispatching'].includes(row.run?.state));
    sessionStorage.setItem(key, JSON.stringify({...receipt, pending}));
    if (action !== 'return') await this.exchange.capture(value);
    const current = await this.request('status', {});
    this.showVisits(current.visits);
    if (!pending && action === 'return') {
      this.readers.value = this.context.value = '';
      this.accounts.replaceChildren();
      this.visits.selectedIndex = -1;
    }
  }

  async check() {
    const key = this.operationKey();
    const saved = JSON.parse(sessionStorage.getItem(key) || '{}');
    if (!saved.operation) throw Error('This tab has no original visit request for the connected study.');
    const data = saved.action === 'invite' ? {operation:saved.operation} :
      saved.action === 'ask' ? {visit:saved.visit, operation:saved.operation} : {};
    const value = await this.request('status', data);
    this.show(value);
    if (saved.action !== 'return') await this.exchange.capture(value);
    const states = saved.action === 'return' ? saved.visits.map(id => value.visits.find(v => v.visit === id)?.state) :
      (value.visits || [value]).map(row => row.run?.state || row.state);
    const done = states.length && states.every(state => ['returned','completed','failed','refused'].includes(state));
    if (done) sessionStorage.setItem(key, JSON.stringify({...saved, pending:false}));
  }

  invitation() {
    const individuals = [...this.agents.selectedOptions].map(option => option.value);
    if (!individuals.length) throw Error('Select one or more affiliated agents to invite.');
    const settings = this.settings.value === '' ? null : this.directory.allowed_settings[Number(this.settings.value)];
    return {source:this.sources.value, individuals, ...(settings ? {settings} : {})};
  }

  question() {
    const question = this.studies.question.value.trim();
    if (!question) throw Error('Enter a question under Ask.');
    return {question, ...(this.studies.excerpt.value ? {context:this.studies.excerpt.value} : {})};
  }

  invite(cell) {
    return this.mutate('invite', {...this.invitation(), ...(!cell && this.question())}, cell);
  }

  async readLatest() {
    const targets = [...this.visits.selectedOptions];
    if (targets.length !== 1) throw Error('Select one visit to read its latest answer.');
    const visit = targets[0].value;
    const row = await this.request('status', {visit});
    const result = row.latest_operation ?
      await this.request('status', {visit, operation:row.latest_operation}) : row;
    this.show(result);
    await this.exchange.capture(result);
  }

  async cancelLatest() {
    const targets = [...this.visits.selectedOptions];
    if (targets.length !== 1) throw Error('Select one visit to cancel its current run.');
    const visit = targets[0].value;
    const row = await this.request('status', {visit});
    if (!row.latest_operation) throw Error('No recorded run for this visit.');
    const operation = row.latest_operation;
    const status = await this.request('status', {visit, operation});
    if (!['prepared','dispatching'].includes(status.run?.state)) {
      this.show(status);
      return;
    }
    const result = await this.request('cancel', {visit, operation});
    this.show(result);
  }

  ask() {
    const targets = [...this.visits.selectedOptions];
    if (targets.length !== 1 || targets[0].dataset.state !== 'open') throw Error('Select one open visit to continue.');
    return this.mutate('ask', {visit:targets[0].value, ...this.question()});
  }

  returnSelected() {
    const fields = [...this.accounts.querySelectorAll('textarea')];
    const context = this.context.value.trim();
    if (!fields.length || !context || fields.some(field => !field.value.trim()))
      throw Error('Enter a separate experience for each selected agent and the context to record at source.');
    const hosts = [...new Set(this.readers.value.split(',').map(name => name.trim()).filter(Boolean))];
    const accounts = Object.fromEntries(fields.map(field => [field.dataset.visit, {
      experience:field.value.trim(), context, ...(hosts.length ? {experience_hosts:hosts} : {})
    }]));
    return this.mutate('return', {visits:Object.keys(accounts), accounts});
  }
}
