import {showDialog} from '@jupyterlab/apputils';
import {sha256} from './view';

// Presentation only. The receiver checks the exact saved revision and audience.
const connections = new WeakMap();
const refreshers = new WeakMap();

export function setRuleConnection(panel, paths) {
  const path = panel.context.path;
  const listed = (Array.isArray(paths) ? paths : [paths]).filter(p => typeof p === 'string' && p);
  const match = listed.find(p => p === path);
  connections.set(panel, {path, match, configured:listed.length > 0});
  refreshers.get(panel)?.();
  return match;
}

export function ruleStatus(panel) {
  const {path} = panel.context, connection = connections.get(panel);
  if (!path) return ['save first', 'Save the Notebook before connecting its Rules.'];
  if (!connection) return ['open Workbench to check', 'Open Workbench to check whether this connection lists the saved path.'];
  if (path !== connection.path)
    return ['path changed', 'Reopen this Notebook to check the new path before sending.'];
  if (connection?.match === path)
    return ['checked on send', 'The connection lists this path. Sending checks the saved Rule revision and any required adoption.'];
  if (connection?.configured)
    return ['path not enabled', 'This connection does not list this Notebook for Rules. Ask the operator to enable the exact saved path and reopen the Notebook.'];
  return ['connection needed', 'Open a managed connection with Rule Cells enabled for this saved path.'];
}

export function ruleRefusal(panel) {
  const [status, reason] = ruleStatus(panel);
  const path = panel.context.path || 'unsaved Notebook';
  return 'Rule Cells are marked active in ' + path + '. ' +
    (status === 'checked on send' ? 'Refresh this connection and check the Notebook path.' : reason) +
    ' No request was sent.';
}

export function rows(panel) {
  const cells = panel.content.model.cells, result = [];
  for (let i = 0; i < cells.length; i++) {
    const cell = cells.get(i);
    const rule = cell.getMetadata('wb')?.rule;
    if (rule === undefined) continue;
    if (rule?.version !== 1 || !['active','inactive'].includes(rule.state))
      throw Error('Unsupported Rule Cell marker. Inspect the marked cell before sending.');
    result.push([cell.id, rule.state, cell.sharedModel.getSource()]);
  }
  return result;
}

export function hasActiveRules(panel) {
  return rows(panel).some(row => row[1] === 'active');
}

export async function savedOrigin(panel) {
  const path = panel.context.path;
  if (!path) throw Error('Save this notebook before sending a rule-aware request.');
  const revision = await sha256(JSON.stringify(rows(panel)));
  if (panel.context.model.dirty) await panel.context.save();
  if (path !== panel.context.path || revision !== await sha256(JSON.stringify(rows(panel))))
    throw Error('The notebook changed during Save. Review the current cells and send again.');
  return {path, revision};
}

export function registerRuleCommands(app, tracker, palette) {
  const target = (args) => {
    if (args?.active) return tracker.currentWidget?.content.activeCell;
    const node = app.contextMenuHitTest(n => n.classList.contains('jp-Cell'));
    if (!node) return tracker.currentWidget?.content.activeCell;
    const owner = tracker.find(p => p.content.node.contains(node));
    return owner?.content.widgets.find(cell => cell.node === node);
  };
  for (const [action, label, state] of [['set','Set as Rule Cell','active'],
       ['deactivate','Deactivate Rule Cell','inactive'], ['remove','Remove Rule designation',null]]) {
    const command = 'wb-notebook:rule-' + action;
    app.commands.addCommand(command, {label, isVisible: args => {
      const current = target(args)?.model.getMetadata('wb')?.rule;
      return action === 'set' ? current?.state !== 'active' :
        (action === 'remove' ? current !== undefined : current?.state === 'active');
    }, execute: args => {
      const model = target(args)?.model;
      if (!model) return;
      const wb = {...model.getMetadata('wb')};
      if (state) wb.rule = {version:1, state};
      else delete wb.rule;
      if (Object.keys(wb).length) model.setMetadata('wb', wb);
      else model.deleteMetadata('wb');
    }});
    palette?.addItem({command, category:'Workbench'});
    app.contextMenu.addItem({selector:'.jp-Notebook .jp-Cell', rank:9.6, command});
  }
  const inspect = 'wb-notebook:inspect-rules';
  app.commands.addCommand(inspect, {
    label: 'Inspect active Notebook Rules and references',
    isEnabled: () => Boolean(tracker.currentWidget),
    execute: async () => {
      const panel = tracker.currentWidget;
      const active = rows(panel).filter(row => row[1] === 'active');
      const body = active.map(([id, , source]) => 'Cell ' + id + '\n' + source).join('\n\n');
      const status = ruleStatus(panel)[1];
      await showDialog({title: 'Active Notebook Rules', body: active.length ?
        'Marked in ' + panel.context.path + '\n' + status + '\n\n' + body : 'No active Rule Cells.'});
    }
  });
  palette?.addItem({command:inspect, category:'Workbench'});
  const decorate = panel => {
    const refresh = () => {
      for (const cell of panel.content.widgets) {
        const rule = cell.model.getMetadata('wb')?.rule;
        let badge = cell.node.querySelector(':scope > .wb-rule-badge');
        if (!rule) { badge?.remove(); continue; }
        if (!badge) {
          badge = document.createElement('span');
          badge.className = 'wb-rule-badge';
          cell.node.prepend(badge);
        }
        const [label, detail] = ruleStatus(panel);
        const active = rule.state === 'active';
        badge.textContent = active ? 'Rule Cell · active · ' + label : 'Rule Cell · inactive';
        badge.title = active ? detail : 'This Rule is inactive.';
      }
    };
    void panel.context.ready.then(() => {
      if (panel.isDisposed) return;
      refreshers.set(panel, refresh);
      panel.context.pathChanged?.connect(refresh);
      refresh();
      panel.content.model.contentChanged.connect(refresh);
      panel.content.activeCellChanged.connect(refresh);
      panel.disposed.connect(() => {
        panel.context.pathChanged?.disconnect(refresh);
        refreshers.delete(panel);
        connections.delete(panel);
        panel.content.model?.contentChanged.disconnect(refresh);
        panel.content.activeCellChanged.disconnect(refresh);
      });
    });
  };
  tracker.forEach(decorate);
  tracker.widgetAdded.connect((_, panel) => decorate(panel));
}
