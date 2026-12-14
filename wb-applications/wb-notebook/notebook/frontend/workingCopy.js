import {disclosure, element, source, sha256} from './view';
import {rows} from './rules';

export class WorkingCopy {
  constructor(studies, control) {
    this.studies = studies;
    this.output = source('');
    this.node = disclosure('Working copy',
      element('p', 'Only the Ask text and current Notebook rule scope accompany this request. Review the owner’s inputs, tools and check before starting. The original workspace remains separate.'),
      control('Preview working copy', () => this.preview()),
      control('Start reviewed task', () => this.start()),
      control('Check task result', () => this.status()), this.output);
  }

  scope() {
    const s = this.studies;
    if (!s.workingCopyEnabled || !s.bound || !s.rulePath || s.rulePath !== s.panel.context.path) return null;
    return s.key() + ':working-copy:' + JSON.stringify(s.bound);
  }

  render() {
    const key = this.scope();
    if (key !== this.key) {
      this.key = key;
      this.plan = null;
      this.output.textContent = '';
    }
    this.node.hidden = !key;
  }

  async send(step, args) {
    const s = this.studies, key = this.key;
    if (!key || key !== this.scope()) throw Error('Reconnect the original Notebook Sub.');
    const reply = await s.request('workspace', {...s.bound, step, ...args});
    if (key !== this.scope()) throw Error('Check the task on its original connection.');
    return reply;
  }

  async preview() {
    const question = this.studies.question.value.trim();
    if (!question) throw Error('Describe the task under Ask.');
    this.plan = null;
    const value = await this.send('preview', {question});
    this.plan = {question, plan_sha256:value.plan_sha256, revision:this.studies.initialRuleRevision,
      missing:value.plan.missing.trim(), base:value.plan.base_sha256};
    this.output.textContent = Object.entries(value.plan).map(([k,v])=> k + ' · ' + (v || 'none')).join('\n');
  }

  result(receipt, value) {
    if (value.operation !== receipt.operation ||
        (value.state === 'completed' && receipt.base !== value.base_sha256))
      throw Error('Task or base changed. Reconcile with the original owner.');
    receipt.pending = !['completed','cancelled','failed'].includes(value.state);
    sessionStorage.setItem(this.key, JSON.stringify(receipt));
    this.output.textContent = Object.entries(value).map(([k,v]) => k + ' · ' + v).join('\n');
  }

  async start() {
    const plan = this.plan, s = this.studies;
    if (JSON.parse(sessionStorage.getItem(this.key) || '{}').pending)
      throw Error('Check the existing task before starting another.');
    if (!plan || plan.missing || plan.question !== s.question.value.trim() ||
        plan.revision !== await sha256(JSON.stringify(rows(s.panel))) || plan !== this.plan)
      throw Error('Resolve missing evidence and preview the current task before starting.');
    const receipt = {operation:crypto.randomUUID(), pending:true, base:plan.base, revision:plan.revision};
    const key = this.key;
    sessionStorage.setItem(key, JSON.stringify(receipt));
    this.plan = null;
    try {
      this.result(receipt, await this.send('start', {operation:receipt.operation,
        question:plan.question, plan_sha256:plan.plan_sha256}));
    } catch (error) {
      if (error.beforeStudyDispatch || error.message.startsWith('Notebook preflight refused:'))
        sessionStorage.setItem(key, JSON.stringify({...receipt, pending:false}));
      throw error;
    }
  }

  async status() {
    const receipt = JSON.parse(sessionStorage.getItem(this.key) || '{}');
    if (!receipt.operation) throw Error('This tab has no original task for the connected Sub.');
    if (receipt.revision !== await sha256(JSON.stringify(rows(this.studies.panel))))
      throw Error('The rules changed. Reconcile this task with the original owner.');
    this.result(receipt, await this.send('status', {operation:receipt.operation}));
  }
}
