export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function button(label, action) {
  const b = element('button', label);
  b.type = 'button';
  b.addEventListener('click', action);
  return b;
}

export function labelled(label, field) {
  const wrap = element('label', undefined, 'wb-field');
  field.setAttribute('aria-label', label);
  wrap.append(element('span', label), field);
  return wrap;
}

export function choice(entries) {
  const select = element('select');
  for (const [value, text] of entries) select.add(new Option(text, value));
  return select;
}

export function disclosure(title, ...nodes) {
  const details = element('details');
  details.append(element('summary', title), ...nodes);
  return details;
}

export function source(text) {
  return element('pre', text, 'wb-source');
}

export function explanation(text) {
  const wrapper = element('div', undefined, 'wb-answer');
  // Only fenced literal code and plain paragraphs. No Markdown/HTML renderer.
  for (const [i, part] of text.split(/^\s*```[^\n]*$/m).entries()) {
    if (!part.trim()) continue;
    if (i % 2) wrapper.append(source(part.replace(/^\n/, '')));
    else for (const paragraph of part.trim().split(/\n\s*\n/)) wrapper.append(element('p', paragraph));
  }
  return wrapper;
}

export function diff(before, after) {
  const a = before.split('\n'), b = after.split('\n');
  let start = 0, end = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  while (end < a.length - start && end < b.length - start &&
         a[a.length - end - 1] === b[b.length - end - 1]) end++;
  const box = element('div', undefined, 'wb-diff');
  if (start === a.length && start === b.length) return element('p', 'No source changes.');
  box.append(element('small', 'Removed / added lines'), source([
    ...a.slice(start, a.length - end).map(t => '− ' + t),
    ...b.slice(start, b.length - end).map(t => '+ ' + t)
  ].join('\n')));
  return box;
}

export async function sha256(text) {
  const raw = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
  return Array.from(new Uint8Array(raw), v => v.toString(16).padStart(2, '0')).join('');
}

export const bytes = s => new TextEncoder().encode(s).length;

export function installStyle() {
  if (document.querySelector('#wb-notebook-style')) return;
  const style = element('style');
  style.id = 'wb-notebook-style';
  style.textContent = `
    .wb-pane {padding:12px; overflow:auto; box-sizing:border-box; color:var(--jp-ui-font-color1); background:var(--jp-layout-color1); font:var(--jp-ui-font-size1) var(--jp-ui-font-family);}
    .wb-pane h2,.wb-pane h3{margin:.45em 0}.wb-pane h2{font-size:1.3em}.wb-pane h3{font-size:1.1em}
    .wb-pane button,.wb-inline button,.wb-toolbar button{cursor:pointer;color:var(--jp-ui-font-color1);background:var(--jp-layout-color1);border:1px solid var(--jp-border-color1);border-radius:3px;padding:.35em .65em;margin:2px}
    .wb-pane button:disabled{opacity:.5;cursor:default}.wb-pane .wb-primary{background:var(--jp-brand-color1);color:white}
    .wb-field{display:grid;gap:3px;margin:.45em 0}.wb-pane textarea,.wb-pane select,.wb-pane input:not([type=checkbox]){box-sizing:border-box;width:100%;color:inherit;background:var(--jp-layout-color0);border:1px solid var(--jp-border-color1);padding:5px}
    .wb-pane textarea{min-height:4em;resize:vertical}.wb-pane details,.wb-pane section{margin:.65em 0}.wb-pane summary{cursor:pointer}
    .wb-source{font:var(--jp-code-font-size) var(--jp-code-font-family);white-space:pre-wrap;overflow-wrap:anywhere;max-height:25em;overflow:auto;margin:.4em 0}
    .wb-card,.wb-inline{border-left:3px solid var(--jp-brand-color1);padding:5px 8px;margin:.6em 0;background:var(--jp-layout-color2)}
    .wb-inline{margin-left:var(--jp-cell-prompt-width);font-family:var(--jp-ui-font-family)}.wb-pane [hidden],.wb-inline [hidden]{display:none!important}
    .wb-answer p,.wb-pane [role=status],.wb-inline [role=status]{white-space:pre-wrap;overflow-wrap:anywhere}.wb-pane table{border-collapse:collapse}.wb-pane th,.wb-pane td{padding:3px 6px;text-align:left}
    .wb-check{display:block}.wb-trace{display:grid;grid-template-columns:auto 1fr;gap:4px;align-items:center}.wb-budget{overflow-wrap:anywhere}
    .wb-cell-generate.jp-ToolbarButtonComponent{color:var(--jp-ui-font-color1);font:500 10px/1 var(--jp-ui-font-family);letter-spacing:-.03em;padding:0 3px;min-width:24px;height:var(--jp-cell-toolbar-height,24px);background:transparent;border:0;border-radius:var(--jp-border-radius)}
    .wb-cell-generate:hover{background:var(--jp-layout-color2)}.wb-cell-generate:focus-visible{outline:2px solid var(--jp-brand-color1)}
    .wb-inline button[aria-controls^="wb-answer-"],.wb-card button[aria-controls^="wb-answer-"]{
      font-weight:500;border-color:var(--jp-border-color1);color:var(--jp-ui-font-color1)}
    .wb-inline button[aria-controls^="wb-answer-"]::before,.wb-card button[aria-controls^="wb-answer-"]::before{
      content:"▾";display:inline-block;margin-inline-end:.4em;font-size:.95em}
    .wb-inline button[aria-controls^="wb-answer-"][aria-expanded=false]::before,
    .wb-card button[aria-controls^="wb-answer-"][aria-expanded=false]::before{content:"▸"}
    .wb-rule-badge{display:inline-block;color:var(--jp-ui-font-color1);background:var(--jp-layout-color2);
      border-left:3px solid var(--jp-brand-color1);padding:3px 7px;font:500 var(--jp-ui-font-size1) var(--jp-ui-font-family)}
    .wb-action{display:flex;flex-wrap:wrap;align-items:center;gap:3px}.wb-pane :focus-visible,.wb-inline :focus-visible{outline:2px solid var(--jp-brand-color1)}
  `;
  document.head.append(style);
}
