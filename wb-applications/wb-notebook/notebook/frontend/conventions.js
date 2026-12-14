// Local reading conventions. No model or kernel call. A tag never grants authority.
import {rows} from './rules';
import {sha256} from './view';

import {referenceGuide, formatGuide, insertGuide, withoutReference} from './reference';
export {withoutReference};
const reserved = /^(doc|sec|eq|request|query|note|todo|fixme|title|page|section|plot|figure|code|end|warning|example|help|summary|rule|ai|api|url|html|pdf|csv)$/i;
export const validAlias = value => !value ||
  (/^\p{L}[\p{L}\p{N}_.-]{0,23}$/u.test(value) && !reserved.test(value));

export function preferences(wb) {
  const panel = wb.panel;
  const base = 'wb.reading.v1:' + JSON.stringify([location.pathname.split('/notebooks/')[0], wb.accountId || 'local']);
  const local = base+':book:'+panel.context.path;
  const read = key => {
    try {const v = localStorage.getItem(key) || ''; return validAlias(v) ? v : '';} catch {return '';}
  };
  return {user:read(base), notebook:read(local), alias:read(local)||read(base),
    save: (user, book) => {
      if (!validAlias(user) || !validAlias(book)) throw Error('Use up to 24 letters, numbers, underscores, dots or hyphens, beginning with a letter. Keep reserved markers free.');
      for (const [key,value] of [[base,user],[local,book]]) {
        if (value) localStorage.setItem(key,value); else localStorage.removeItem(key);
      }
    }};
}

export function conventionText(wb) {
  const active = rows(wb.panel).some(r => r[1] === 'active');
  const pref = preferences(wb);
  const known = wb.readingStatus;
  const confirmed = active && known && known.path === wb.panel.context.path &&
    !wb.panel.context.model.dirty && known.rows===JSON.stringify(rows(wb.panel)) && known.rules.state==='adopted';
  const alias = confirmed ? known.alias : pref.alias;
  return referenceGuide({alias:validAlias(alias)?alias:'',active,confirmed});
}

export function reference(wb, cell) {
  const model=cell.model, shared=model.sharedModel, code=model.type==='code';
  if (!['code','markdown'].includes(model.type) || cell.isDisposed || wb.panel.isDisposed ||
      !wb.panel.context.contentsModel?.writable || model.readOnly || cell.readOnly ||
      model.getMetadata('editable')===false || model.getMetadata('wb')?.rule!==undefined ||
      wb.pending?.has(model)) throw Error('Choose an editable Code or Markdown cell without a Rule designation or pending request.');
  const source=shared.getSource(), language=(wb.panel.content.model.defaultKernelLanguage||'python').toLowerCase();
  if (code && (!['python','python3','bash','sh','shell','zsh','r','julia'].includes(language) || /^\s*%%/m.test(source)))
    throw Error('Insert the reference in a Markdown cell for this language or cell magic.');
  const addition=insertGuide(source,formatGuide(conventionText(wb),code));
  if(addition)shared.updateSource(source.length,source.length,addition);
  if (!code && cell.rendered===false) cell.rendered=true;
}

const cue=/^[ \t]*(?:<!--\s*)?(?:#\s*DOC\s*:\s*|(?:#\s*)?\[(?:SEC|DOC|PAGE|PLOT)\](?:\s*:\s*|\s+|$))(.*?)\s*(?:-->)?\s*$/i;
export function promptSource(text,kind="code") {
  const lines=withoutReference(text).split('\n');
  for(let i=0;i<lines.length;i++){
    const m=cue.exec(lines[i]);
    if(!m)continue;
    lines[i]='';
    if(m[1])continue;
    for(let j=i+1;j<lines.length && j<i+33;j++){
      const extra=lines[j].trim();
      if(!extra || cue.test(extra) || /^(?:<!--\s*)?#\s*[\p{L}\d_.-]+\s*:/u.test(extra) ||
         /^(?:##|<|\$\$|\||>|~~~|```)/.test(extra)) break;
      if(kind==='code' ? (!extra.startsWith('#') || !extra.slice(1).trim()) : extra.startsWith('#'))break;
      lines[j]='';
    }
  }
  return lines.join('\n');
}
export function editorialOnly(text,kind) {
  if(!/\bwb-reference:v1\b/.test(text) && !text.split('\n').some(x=>cue.test(x)))return false;
  const content=promptSource(text,kind).trim();
  return !content || (kind==='markdown' && content==='# Research notebook' && text.includes('> wb | **Created**'));
}

// Offer a source change only for dedicated display lines. Other AST displays
// still have anchors during export. Ignore fenced examples, HTML and literals.
const eqComment=/^<!--\s*(?:\[EQ\]\s*:?\s*([A-Za-z][A-Za-z0-9._:-]{0,79})(?:\s*\|\s*[^<>|]{1,140})?|\\label\{([A-Za-z][A-Za-z0-9._:-]{0,79})\})\s*-->$/i;
function displays(source){
  const lines=source.split(/\r?\n/), found=[];
  let fence='', until='', close='', body=[];
  for(let i=0;i<lines.length;i++) {
    const raw=lines[i], line=raw.trim();
    if(until){if(line.toLowerCase().includes(until))until='';continue;}
    if(fence){if(/^ {0,3}\S/.test(raw) && line.length>=fence.length && [...line].every(x=>x===fence[0])) fence=''; continue;}
    if(!close){
      if(!/^ {0,3}\S/.test(raw))continue;
      const start=/^(`{3,}|~{3,})/.exec(line);
      if(start){fence=start[1];continue;}
      const tag=/^<([a-z][\w:-]*)\b/i.exec(line);
      if(tag||line.startsWith('<!--')){
        const end=tag?'</'+tag[1].toLowerCase()+'>':'-->';
        if(!line.toLowerCase().includes(end)&&!line.endsWith('/>'))until=end;
        continue;
      }
      if(!(line.startsWith('$$') || line.startsWith('\\['))) continue;
      close=line.startsWith('$$')?'$$':'\\]'; body=[line.slice(2)];
    }else body.push(raw.trimEnd());
    const last=body[body.length-1];
    if(!last.includes(close))continue;
    if(last.endsWith(close)&&last.indexOf(close)===last.length-2){
      const tex=body.join('\n').slice(0,-2).trim();
      const names=Array.from(tex.matchAll(/(?<!\\)\\label\s*\{([^{}]*)\}/g),m=>m[1]);
      let j=i+1;
      while(j<lines.length&&!lines[j].trim())j++;
      const after=(lines[j]||'').trim();
      const mark=eqComment.exec(after);
      const label=mark && (mark[1]||mark[2]);
      if(names.length>1 || (names.length && label && label!==names[0]) ||
          (names.length && !/^[A-Za-z][A-Za-z0-9._:-]{0,79}$/.test(names[0])) ||
          (!mark && /^<!--\s*(?:\[EQ\]|\\label\{)/i.test(after)))
        throw Error('Check the existing display labels. Use one unique label per display.');
      if(tex)found.push({line:i,tex,label:names[0]||label});
    }
    close='';
  }
  return {found,lines};
}
export async function labelEquations(wb,cell){
  const panel=wb.panel, model=cell.model, shared=model.sharedModel, cells=panel.content.model.cells;
  const writable=()=>model.type==='markdown' && !panel.isDisposed && !cell.isDisposed &&
    panel.context.contentsModel?.writable && !model.readOnly && !cell.readOnly &&
    model.getMetadata('editable')!==false && model.getMetadata('wb')?.rule===undefined && !wb.pending?.has(model);
  if(!writable())throw Error('Choose an editable Markdown cell without a Rule designation or pending request.');
  const used=new Set(),counts=new Map(), text=shared.getSource(), snapshot=new Map();
  let active;
  for(let i=0;i<cells.length;i++){
    const c=cells.get(i);
    if(c.type!=='markdown'||c.getMetadata('wb')?.rule!==undefined)continue;
    snapshot.set(c,c.sharedModel.getSource());
    const scan=displays(snapshot.get(c));
    if(c===model)active=scan;
    for(const v of scan.found)if(v.label){
      if(used.has(v.label))throw Error('Duplicate equation label '+v.label+'. Check the Markdown cells.');
      used.add(v.label);
    }
  }
  if(!active?.found.length)throw Error('Use a display on its own lines between $$ … $$ or \\[ … \\]. Other math is left unchanged.');
  const additions=[];
  for(const entry of active.found) {
    const count=(counts.get(entry.tex)||0)+1;counts.set(entry.tex,count);
    if(entry.label)continue;
    const label='eq-'+(await sha256(model.id+'\n'+entry.tex+'\n'+count)).slice(0,16);
    if(used.has(label))throw Error('This label is already used. Add a unique [EQ] name manually.');
    used.add(label);additions.push([entry.line,label]);
  }
  if(!writable() || panel.content.activeCell!==cell || shared.getSource()!==text ||
     Array.from(snapshot).some(([c,s])=>c.isDisposed||c.sharedModel.getSource()!==s))
    throw Error('A Markdown cell changed. Review it and try again.');
  if(!additions.length)return 'Each supported display in this cell already has a label. Nothing changed.';
  const chunks=text.split('\n');
  for(const [at,id] of additions.reverse())chunks.splice(at+1,0,'<!-- [EQ] '+id+' -->');
  shared.updateSource(0,text.length,chunks.join('\n'));
  cell.rendered=false;
  return 'Inserted '+additions.length+' equation label(s) in this Markdown cell. Review or undo the edit, then save.';
}
