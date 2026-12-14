// One local reference for the creation template, cell toolbar and reading dialog.
// Preserve v1 boundaries so deployed context and publishing readers can omit it.
const start='wb-reference:v1 begin', end='wb-reference:v1 end';
const block=/^(?:# wb-reference:v1 begin|<!-- wb-reference:v1 begin -->)\n(?:(?:#|>) wb \| [^\n]*\n){1,12}(?:# wb-reference:v1 end|<!-- wb-reference:v1 end -->)$/m;
const escape=text=>text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
export function referenceGuide({alias='',active=false,confirmed=false}={}) {
  const hint=confirmed ? 'Adopted Rules apply. Check Documentation for the effective settings.' :
    active ? 'Active Rules may override defaults. Check adoption in Documentation.' :
    'Adopted Notebook Rules can override these defaults.';
  return {hint, rows:[
    ['Ask', 'wb-Q / wb-D / wb-F', 'Quick and brief, deep, or full source. Choose one to send.', 'Quick and brief, deep, full source'],
    ['Code', '# Request: Explain the slope.', 'Write your question on its own line.', 'Question in Code'],
    ['Markdown', '<!-- # Request: Explain. -->', 'Hide the question in rendered Markdown.', 'Question in Markdown'],
    ['Notes', '# xxx: Check units.', 'Use your personal tag for comments.', 'Personal comment'],
    ['Questions', alias ? '# '+alias+' Query' : '# JD Query', alias ?
      'Your heading. Check Settings to change it.' : 'Optional heading. Choose initials in Workbench Settings.', 'Optional question heading'],
    ['Document', '[DOC] Title: My note', 'Near the top. Add [DOC] Layout: multiple for pages.', 'Near the top'],
    ['Sections', '[SEC] Methods / [PAGE] Results', 'Above the target cell. Use one cue per line.', 'Above a cell, one per line'],
    ['Equations', '<!-- [EQ] eq-rate -->', 'Put a unique label below the display.', 'Below a display'],
    ['Plots', '[PLOT] 2/3', 'Place above the tool cell for tool 2, saved case 3.', 'Above tool cell, case 3 for tool 2'],
    ['Jobs', '[JOB] + JSON', 'Open Sandbox Jobs to review before running.', 'Review in Sandbox Jobs'],
    ['Export', 'Documentation', 'Save first, then export HTML or PDF.', 'Save, then export HTML or PDF']
  ]};
}
export function envelope(lines,code=false) {
  if(!lines.length || lines.length>12 || lines.some(s=>/[\r\n]/.test(s)))throw Error('Invalid quick reference.');
  const mark=s=>code?'# '+s:'<!-- '+s+' -->';
  return [mark(start),...lines.map(s=>(code?'#':'>')+' wb | '+s),mark(end)].join('\n');
}
export function formatGuide(guide,code) {
  const {rows,hint}=guide;
  if(code) {
    // Aligned comments remain inert even when the cell is executed.
    return envelope([...rows.map(([name,example,,short])=>name.padEnd(11)+example.padEnd(32)+short),hint],true);
  }
  // An inline Markdown table in one v1 row keeps the existing omission
  // contract. Only fixed elements and escaped examples can enter the markup.
  const table='<table class="wb-quick-guide"><thead><tr><th>Task</th><th>Example</th><th>How to use it</th></tr></thead><tbody>'+
    rows.map(([name,example,use])=>'<tr><th>'+escape(name)+'</th><td><code>'+escape(example)+
      '</code></td><td>'+escape(use)+'</td></tr>').join('')+'</tbody></table>';
  return envelope(['**Quick reference** · Use `wb-?` in a cell. In Code, start cues with `#`.'+table+
    '<small>'+escape(hint)+' Help only. Nothing is sent.</small>']);
}
export function insertGuide(source,help) {
  const hits=source.match(new RegExp(block.source,'gm'))||[];
  if (source.split(start).length!==hits.length+1 || source.split(end).length!==hits.length+1)
    throw Error('An edited reference is already present. Check its boundaries before inserting again.');
  if (hits.includes(help)) return '';
  if (hits.some(row=>!row.startsWith('<!-- '+start+' -->\n> wb | **Created** '))) throw Error('This cell already has a different reference. Remove it first to preserve your edits.');
  return (source ? source.endsWith('\n')?'\n':'\n\n' : '')+help;
}
export function withoutReference(text) {
  return text.replace(new RegExp(block.source,'gm'), v=>v.replace(/[^\n]/g,''));
}
