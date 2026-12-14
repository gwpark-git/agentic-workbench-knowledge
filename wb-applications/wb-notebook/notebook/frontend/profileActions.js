import {button, choice, disclosure, element, labelled, source} from './view';

// Keep creation receipts across a page reload in this tab. The capability is
// supplied again by the authenticated server before any lookup or mutation.
const entries = values => values.map(value => [value, value]);
const textInput = (multiline = false) => element(multiline ? 'textarea' : 'input');

export class ProfileActions {
  constructor(call, epoch) {
    this.call = call;
    this.epoch = epoch;
    this.destination = choice([]);
    this.destination.onchange = () => this.render();
    this.form = element('div');
    this.note = element('p'); this.note.setAttribute('role','status');
    this.result = source('');
    this.node = disclosure('Session Profile actions', labelled('Profile action destination', this.destination),
      this.form, this.note, this.result);
    this.routes = [];
  }
  configure(options) {
    this.account = options.account?.user_id || '';
    const old = this.row();
    this.routes = options.profile_actions || [];
    this.destination.replaceChildren(...this.routes.map((r,i) => new Option(`${r.profile} · ${r.thread}`, String(i))));
    const index = this.routes.findIndex(row => row.thread === old?.thread && row.profile === old?.profile);
    if (index >= 0) this.destination.value = String(index);
    this.render();
    if (!this.routes.length) this.note.textContent = options.profile_actions_note ||
      'Duplicate and Branch are unavailable. This server has no local Profile controller for this account.';
  }
  row() { return this.routes[Number(this.destination.value)]; }
  render() {
    this.generation = (this.generation || 0) + 1;
    this.note.textContent = this.result.textContent = '';
    this.form.replaceChildren();
    this.destination.disabled = !this.routes.length;
    const row = this.row();
    if (!row) return;
    const run = async (action, data, message) => {
      const generation = this.generation;
      this.note.textContent = message || 'Checking the selected Profile…';
      const result = await this.call('profile-action', {epoch:this.epoch(), profile:row.profile, thread:row.thread, action, data});
      if (this.generation !== generation) return null;
      this.note.textContent = result.state || 'Receipt received';
      this.result.textContent = JSON.stringify(result, null, 2);
      return result;
    };
    const actionButton = (label, fn) => {
      const generation = this.generation;
      const b = button(label, async () => {
        if (b.disabled) return;
        b.disabled = true;
        try { await fn(); }
        catch (err) { if (this.generation === generation) this.note.textContent = err.message; }
        finally { b.disabled = false; }
      });
      return b;
    };
    if (row.actions.includes('status')) this.form.append(actionButton('Check Profile status', () => run('status', {})));
    if (row.actions.includes('preview')) this.creation(row, run, actionButton);
    if (row.actions.includes('context')) {
      const selectors = choice(entries(row.selectors)); selectors.multiple = true;
      this.form.append(disclosure('Consult current references', labelled('References to disclose to this Notebook', selectors),
        actionButton('Read selected sections', () => run('context', {request:crypto.randomUUID(),
          selectors:[...selectors.selectedOptions].map(o => o.value)}))));
    }
    if (row.actions.includes('park')) this.form.append(actionButton('Park verified handoff', () => run('park', {})));
    this.reconciliation(row, run, actionButton);
  }
  creation(row, run, actionButton) {
    const names = Object.keys(row.children);
    const kind = choice([['duplicate','Duplicate'], ['branch','Branch']].filter(([k]) => names.some(name => row.children[name].includes(k))));
    const child = choice([]), selectors = choice(entries(row.selectors)); selectors.multiple = true;
    const updateNames = () => child.replaceChildren(...names.filter(name => row.children[name].includes(kind.value)).map(name => new Option(name,name)));
    updateNames();
    const readSelection = () => ({kind:kind.value, child:child.value, selectors:[...selectors.selectedOptions].map(o => o.value)});
    const allowed = action => row.actions.includes(action);
    const lastCreationKey = ['wb-notebook-profile-creation-v1', location.pathname, this.account, row.profile, row.thread].join(':');
    let pending = null;
    try {
      const saved = JSON.parse(sessionStorage.getItem(lastCreationKey));
      if (saved?.profile === row.profile && saved.thread === row.thread && row.children[saved.child]?.includes(saved.kind)) pending = saved;
    } catch { /* The current preview also works without tab storage. */ }
    const save = p => { pending = p; try { sessionStorage.setItem(lastCreationKey, JSON.stringify(p)); } catch {} };
    const preview = actionButton('Preview creation', async () => {
      const selection = readSelection();
      const r = await run('preview', selection);
      if (r?.state === 'PREVIEW') save({...selection, profile:row.profile, thread:row.thread, operation:crypto.randomUUID(), fingerprint:r.fingerprint});
    });
    const commit = actionButton('Create reviewed Profile', async () => {
      const selected = readSelection();
      if (!pending || Object.keys(selected).some(k => JSON.stringify(selected[k]) !== JSON.stringify(pending[k]))) {
        throw Error('Preview the current Profile name, operation and reference selection first.');
      }
      await run('create', {...selected, operation:pending.operation, fingerprint:pending.fingerprint}, 'Creating the reviewed Profile…');
    });
    const lookup = actionButton('Recover creation receipt', () => {
      if (!pending) throw Error('No creation preview is recorded for this Profile in this tab.');
      return run('lookup', {child:pending.child, operation:pending.operation, fingerprint:pending.fingerprint});
    });
    kind.onchange = updateNames;
    const box = disclosure('Start from this Profile', labelled('Creation type', kind), labelled('New Profile name', child),
      labelled('In-scope reference selection', selectors), preview);
    if (allowed('create')) box.append(commit);
    if (allowed('lookup')) box.append(lookup);
    this.form.append(box);
  }
  reconciliation(row, run, actionButton) {
    const itemId = textInput(), id = textInput(true), cut = textInput(), proposal = textInput(), review = textInput(true);
    const labels = fields => fields.map(([name,field]) => labelled(name,field));
    const child = row.kind === 'branch' ? row.profile : '';
    if (row.actions.includes('finalize')) {
      const path = textInput(), sha = textInput(), evidence = textInput(), base = textInput(true), author = textInput();
      const target = choice(entries(row.targets)), classification = choice(entries(['addition','correction','redundant','contradiction']));
      const assumptions = textInput(), applicability = textInput();
      this.form.append(disclosure('Finalize a local finding', ...labels([['Finding ID',itemId],['Local Org file under work/',path],
        ['Local file SHA-256',sha],['Evidence SHA-256',evidence],['Parent section',target],['Change',classification],
        ['Exact consulted section body',base],['Author',author],['Assumptions',assumptions],['Applicability',applicability]]),
        actionButton('Finalize', async () => {
          const result = await run('finalize', {branch: child, items:[{id:itemId.value, local_file:path.value,
            local_sha256:sha.value, evidence_sha256:evidence.value, target:target.value, classification:classification.value,
            base:base.value, author:author.value, assumptions:assumptions.value, applicability:applicability.value}]});
          if (result?.cut) { cut.value = result.cut; id.value = itemId.value; }
        })));
    }
    if (row.actions.includes('propose')) {
      const statusId = textInput();
      this.form.append(disclosure('Request parent integration', ...labels([['Finalized cut',cut],['Item IDs (one per line)',id]]),
        actionButton('Request integration', async () => {
          const result = await run('propose',{branch:child, cut:cut.value, items:id.value.split(/\s+/).filter(Boolean)});
          if (result?.proposal) { statusId.value = result.proposal; this.note.textContent = 'Proposed. Open the parent writer destination to review this proposal.'; }
        }), labelled('Proposal to check',statusId), actionButton('Check item outcomes', () => run('propose',{branch:child, proposal:statusId.value}))));
    }
    if (row.review_branches.length) {
      const branch = choice(entries(row.review_branches));
      const box = disclosure('Parent writer', labelled('Branch under review', branch));
      if (row.actions.includes('status')) box.append(actionButton('Check Branch disposition', () => run('status', {branch:branch.value})));
      if (row.actions.includes('review')) {
        const reason = textInput(), name = textInput(), decision = choice(entries(['approve','defer','decline']));
        const changed = element('input'); changed.type = 'checkbox';
        let preview = null;
        box.append(...labels([['Proposal receipt',proposal],['Proposed item ID',name]]), actionButton('Compare with current parent', async () => {
          preview = await run('review', {branch:branch.value, proposal:proposal.value, item:name.value}); changed.checked = false;
        }), ...labels([['Decision',decision],['Decision reason',reason],['I rechecked the changed parent section',changed]]),
        actionButton('Record decision', async () => {
          if (!preview?.fingerprint) throw Error('Compare the exact item with the parent before recording a decision.');
          const r = await run('review',{branch:branch.value, proposal:proposal.value, item:name.value, decision:decision.value,
            reason:reason.value, fingerprint:preview.fingerprint, acknowledge_changed_base:changed.checked});
          if (r?.review) review.value = r.review;
        }));
      }
      if (row.actions.includes('integrate')) {
        const operation = textInput(); operation.value = crypto.randomUUID();
        box.append(...labels([['Review receipts (one per line)',review], ['Integration operation ID',operation]]),
          actionButton('Apply reviewed items', () => run('integrate',{branch:branch.value, operation:operation.value,
            reviews:review.value.split(/\s+/).filter(Boolean)})));
      }
      if (row.actions.includes('disposition')) {
        const choiceField = choice(entries(['retain','integrate-retain','integrate-archive','preview-remove','integrate-remove']));
        const reason = textInput(), operation = textInput();
        box.append(...labels([['Retention choice',choiceField],['Retention reason',reason],['Integration / removal operation ID',operation]]),
          actionButton('Record disposition', () => run('disposition',{branch:branch.value, choice:choiceField.value,
            reason:reason.value,...(operation.value ? {operation:operation.value} : {})})));
      }
      this.form.append(box);
    }
  }
}
