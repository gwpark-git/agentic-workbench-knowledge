// Only the display-level preference persists. Each ticket keeps an independent,
// bounded set of public rows in memory; no cell model or output is written.
import {element, choice} from './view';

const modes = [['minimal', 'Minimal'], ['summary', 'Summary'], ['detailed', 'Detailed']];
const preference = 'wb-notebook-activity-level';
const reasons = {
  unsupported: 'Status only for this destination.',
  ambiguous_turn: 'Activity cannot be attributed to this request.',
  unattributed_input: 'No matching input was observed.',
  source_limit: 'Public activity exceeds the native read window.',
  source_changed: 'Earlier activity changed. Showing the available public record.',
  window_expired: 'Earlier activity is outside the replay window.'
};
let reading = 0;

export function activityPanel(api, epoch, ticket, captureViewport) {
  let level = 'summary';
  try {
    const saved = window.localStorage.getItem(preference);
    if (modes.some(([mode]) => mode === saved)) level = saved;
  } catch { /* Storage is optional. */ }
  let after = null, rows = [], gap = '', note = 'Waiting for public activity.';
  let busy = false, disposed = false, stopped = false, ending = false, wake = null;
  let deadline = 0, failures = 0, callsAfterTerminal = 0;
  const views = [];

  function paint(view) {
    view.select.value = level;
    let displayed = [];
    if (level === 'detailed') displayed = rows;
    if (level === 'summary') {
      const byCategory = new Map();
      for (const row of rows) {
        const category = row.kind === 'commentary' ? 'commentary' : row.label;
        byCategory.set(category, row);
      }
      displayed = Array.from(byCategory.values()).sort((a, b) => a.seq - b.seq).slice(-3);
    }
    const children = [];
    if (gap) children.push(element('p', gap));
    if (note) children.push(element('p', note));
    for (const row of displayed) {
      const body = row.kind === 'commentary' ? row.text : row.label + (row.revision === 2 ? ' · ' + row.state : '');
      const text = level === 'summary' && body.length > 200 ? body.slice(0, 199) + '…' : body;
      children.push(element('div', (row.kind === 'commentary' ? 'Agent · ' : 'Observed · ') + text));
    }
    view.content.replaceChildren(...children);
  }
  function draw() { for (const view of views) paint(view); }
  function drawBackground() {
    const settle = captureViewport?.();
    try { draw(); } finally { settle?.(); }
  }
  function mirror() {
    const node = element('details', undefined, 'wb-activity');
    node.open = true;
    const select = choice(modes), content = element('div');
    select.setAttribute('aria-label', 'Activity display level');
    select.onchange = () => {
      level = select.value;
      try { window.localStorage.setItem(preference, level); } catch { /* Volatile setting. */ }
      draw();
    };
    node.append(element('summary', 'Agent activity'), select, content);
    const view = {node, select, content};
    views.push(view);
    paint(view);
    return node;
  }
  function schedule(ms) {
    if (wake !== null || disposed || stopped) return;
    wake = setTimeout(() => { wake = null; void refresh(); }, ms);
  }
  function accept(page) {
    if (page?.epoch !== epoch || page.ticket !== ticket || !Array.isArray(page.items) ||
        page.items.length > 16 || !['pending_turn','live','gap','unavailable'].includes(page.coverage)) {
      throw Error('Invalid activity page');
    }
    if (page.coverage === 'gap') {
      rows = [];
      gap = reasons[page.reason] || 'Earlier activity is unavailable.';
    }
    if (page.coverage === 'unavailable') {
      if (page.reason === 'ambiguous_turn' || page.reason === 'unattributed_input') rows = [];
      note = reasons[page.reason] || 'Public activity is unavailable.';
      stopped = true;
    } else {
      let last = rows.length ? rows[rows.length - 1].seq : 0;
      for (const row of page.items) {
        if (!Number.isInteger(row.seq) || (last && row.seq !== last + 1) ||
            !['commentary','tool'].includes(row.kind) ||
            typeof (row.kind === 'commentary' ? row.text : row.label) !== 'string') {
          throw Error('Invalid activity sequence');
        }
        last = row.seq;
      }
      rows.push(...page.items);
      if (rows.length > 256) {
        rows = rows.slice(-256); gap = 'Earlier activity is outside the display window.';
      }
      note = page.coverage === 'pending_turn' ? 'Waiting for an attributable turn.' :
        rows.length ? '' : (page.sealed ? 'No public activity was observed.' : 'Waiting for public activity.');
      if (page.sealed && !page.more) stopped = true;
    }
    after = page.next;
    drawBackground();
  }
  async function refresh(terminal = false) {
    if (disposed || stopped) return;
    if (terminal && !ending) { ending = true; deadline = Date.now() + 15000; }
    if (busy) return;
    if (ending && (Date.now() >= deadline || callsAfterTerminal >= 20)) {
      stopped = true; note = 'Final activity coverage is incomplete.'; drawBackground(); return;
    }
    if (reading >= 3 || (!ending && document.hidden)) { schedule(1200); return; }
    if (wake !== null) { clearTimeout(wake); wake = null; }
    busy = true; reading++;
    if (ending) callsAfterTerminal++;
    try {
      const page = await api('activity', {epoch, ticket, after, limit:16});
      if (disposed) return;
      accept(page); failures = 0;
      if (page.more || ending) schedule(page.more ? 60 : 800);
    } catch {
      if (disposed) return;
      // Do not display stale information after authorization or identity loss.
      rows = []; after = null; gap = '';
      note = 'Activity unavailable. The request card still tracks the result.';
      failures++; drawBackground();
      if (ending && failures < 3) schedule(1200);
      if (ending && failures >= 3) stopped = true;
    } finally { reading--; busy = false; }
  }
  return {node:mirror(), mirror, refresh, dispose() {
    disposed = true; if (wake !== null) clearTimeout(wake);
    rows = [];
    for (const view of views) { view.select.onchange = null; view.node.remove(); }
    views.length = 0;
  }};
}
