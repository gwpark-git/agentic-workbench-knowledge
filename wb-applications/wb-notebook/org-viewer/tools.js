// Paths are Jupyter Contents paths. Never pass a source link to a browser
// navigation or a filesystem API as a URL.
export function relativePath(base,value){
  let raw;
  try {raw=decodeURIComponent(value.trim());}catch{throw Error('Check the path encoding.');}
  if(!raw||/^(?:[/~]|[a-z][a-z0-9+.-]*:)/i.test(raw)||/[\0-\x1f\\%?#:\x7f]/.test(raw))
    throw Error('Use a relative Jupyter file path.');
  const result=base?base.split('/').slice(0,-1):[];
  for(const name of raw.split('/')){
    if(name==='.')continue;
    if(name==='..'){
      if(!result.length)throw Error('This link points outside the Jupyter root.');
      result.pop();continue;
    }
    if(!name||name.startsWith('.')||name==='external_references'||name.length>255)
      throw Error('Use an ordinary file within this Jupyter root.');
    result.push(name);
  }
  if(!result.length||result.join('/').length>1024)throw Error('Choose a file in Jupyter.');
  return result.join('/');
}
export function orgPath(path){
  if(typeof path!=='string'||relativePath('',path)!==path||!/^.+\.org$/i.test(path))throw Error('Use a .org file path relative to the Jupyter root.');
  return path;
}
export function targetFor(path,target){
  const s=target.trim();
  if(!s||s.length>1500)throw Error('Empty or oversized link.');
  if(/^(?:#|\*|id:)/i.test(s))return {path,anchor:s};
  const match=s.replace(/^file:/i,'').match(/^(.+?)(?:::(.+)|(#.+))?$/);
  if(!match)throw Error('Check the link format.');
  if(!/^file:/i.test(s)&&!/[/.]/.test(match[1]))return {path,anchor:s};
  return {path:relativePath(path,match[1]),anchor:match[2]||match[3]||''};
}
