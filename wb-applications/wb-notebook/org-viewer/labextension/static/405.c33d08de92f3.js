"use strict";
(self["webpackChunkwb_org_reader"] = self["webpackChunkwb_org_reader"] || []).push([[405],{

/***/ 405
(__unused_webpack_module, __webpack_exports__, __webpack_require__) {

// ESM COMPAT FLAG
__webpack_require__.r(__webpack_exports__);

// EXPORTS
__webpack_require__.d(__webpack_exports__, {
  "default": () => (/* binding */ index)
});

// EXTERNAL MODULE: consume shared module (default) @jupyterlab/apputils@* (singleton)
var apputils_singleton_ = __webpack_require__(711);
// EXTERNAL MODULE: consume shared module (default) @jupyterlab/mainmenu@* (singleton)
var mainmenu_singleton_ = __webpack_require__(761);
// EXTERNAL MODULE: consume shared module (default) @jupyterlab/filebrowser@* (singleton)
var filebrowser_singleton_ = __webpack_require__(449);
// EXTERNAL MODULE: consume shared module (default) @lumino/widgets@* (singleton)
var widgets_singleton_ = __webpack_require__(356);
// EXTERNAL MODULE: consume shared module (default) @codemirror/language@* (singleton)
var language_singleton_ = __webpack_require__(467);
// EXTERNAL MODULE: consume shared module (default) @codemirror/state@* (singleton)
var state_singleton_ = __webpack_require__(280);
;// ./outline.mjs
function Ae(e){if(!e)return[];let t=e.split(/\r\n|\n|\r/);return/(?:\r\n|\n|\r)$/.test(e)&&t.pop(),t}var ze=new Set(["equation","equation*","align","align*","alignat","alignat*","gather","gather*","multline","multline*","eqnarray","eqnarray*","displaymath"]);function pe(e,t){let r=0;for(let i=t-1;i>=0&&e[i]==="\\";i--)r++;return r%2===1}function We(e){let t=2166136261;for(let r of new TextEncoder().encode(e))t=Math.imul(t^r,16777619)>>>0;return t.toString(16).padStart(8,"0")}function Ne(e,t){return(e.slice(0,t).match(/\r\n|\r|\n/g)?.length??0)+1}function Be(e,t){let r=[],i=0,c=null;for(let o of e.match(/[^\r\n]*(?:\r\n|\r|\n|$)/g)??[]){if(!o)continue;let p=o.replace(/[\r\n]+$/,"");if(c)c.endMarker.test(p)&&(r.push([c.start,i+o.length]),c=null);else if(t==="org"){let l=p.match(/^\s*#\+begin_(src|example|export|comment)\b/i);l?c={start:i,endMarker:new RegExp(`^\\s*#\\+end_${l[1]}\\s*$`,"i")}:/^\s*:[A-Za-z0-9_-]+:\s*$/.test(p)&&!/^\s*:END:\s*$/i.test(p)?c={start:i,endMarker:/^\s*:END:\s*$/i}:/^\s*#(?:\s|\+)/.test(p)&&r.push([i,i+o.length])}else if(/^\s*(```|~~~)/.test(p)){let l=p.trim().slice(0,3);c={start:i,endMarker:new RegExp(`^\\s*${l}\\s*$`)}}i+=o.length}return c&&r.push([c.start,e.length]),r}function Ze(e){return e.split(/\r\n|\n|\r/).map(t=>{for(let r=0;r<t.length;r++)if(t[r]==="%"&&!pe(t,r))return t.slice(0,r);return t}).join(`
`)}function Re(e,t={}){let r=Be(e,t.format??"org"),i=[],c=g=>r.find(([d,n])=>g>=d&&g<n),o=0;for(;o<e.length;){let g=c(o);if(g){o=g[1];continue}if(pe(e,o)){o++;continue}let d="",n="",m=!1,s,u=e.slice(o).match(/^\\begin\{([^{}]+)\}/);if(u&&ze.has(u[1])?(d=u[0],n=`\\end{${u[1]}}`,m=!0,s=u[1]):e.startsWith("\\[",o)?(d="\\[",n="\\]",m=!0):e.startsWith("\\(",o)?(d="\\(",n="\\)"):e.startsWith("$$",o)?(d="$$",n="$$",m=!0):e[o]==="$"&&e[o+1]!=="$"&&e[o-1]!=="$"&&!/\s/.test(e[o+1]??" ")&&(d="$",n="$"),!d){o++;continue}let a=o+d.length;for(;a<e.length&&!(!m&&/[\r\n]/.test(e[a])||!c(a)&&e.startsWith(n,a)&&!pe(e,a)&&(n!=="$"||!/\s/.test(e[a-1]??" ")&&e[a+1]!=="$"));)a++;if(a>=e.length||!e.startsWith(n,a)){o+=d.length;continue}let E=a+n.length,v=e.slice(o,E),T=s?v:e.slice(o+d.length,a);if(!T.trim()){o=E;continue}let b=[...Ze(T).matchAll(/\\label\s*\{([^{}]+)\}/g)].map(f=>f[1]),w=b.find(f=>/^[A-Za-z0-9_:.-]{1,128}$/.test(f));i.push({id:"",latex:T,source:v,startOffset:o,endOffset:E,lineStart:Ne(e,o),lineEnd:Ne(e,E-1),display:m,...s?{environment:s}:{},...w?{label:w}:{},diagnostics:b.some(f=>!/^[A-Za-z0-9_:.-]{1,128}$/.test(f))?["Unsupported equation label; source preserved."]:[]}),o=E}let p=new Map,l=new Map;for(let g of i)g.label&&p.set(g.label,(p.get(g.label)??0)+1);for(let g of i){let d=(l.get(g.latex)??0)+1;l.set(g.latex,d),g.id=g.label&&p.get(g.label)===1?`label:${g.label}`:`tex:${We(g.latex)}:${d}`,g.label&&p.get(g.label)>1&&g.diagnostics.push("Duplicate equation label; exact TeX identity used.")}return i}var Ge=["TODO","NEXT","WAIT","WAITING","HOLD","DONE","CANCELLED","CANCELED","IN_PROGRESS"],se=/^(\*+)\s+(.+)$/,Le=/^\s*:([A-Za-z0-9_-]+):\s*$/,Ie=/^\s*#\+begin_([A-Za-z0-9_-]+)(?:\s+(.*))?$/i;function Je(e,t){let r=t;for(;r<e.length&&(!e[r].trim()||/^\s*(?:SCHEDULED|DEADLINE|CLOSED):/.test(e[r]));)r++;if(!/^\s*:PROPERTIES:\s*$/i.test(e[r]??""))return;let i,c;for(r++;r<e.length&&!/^\s*:END:\s*$/i.test(e[r])&&!se.test(e[r]);r++){let o=e[r].match(/^\s*:(CUSTOM_ID|ID):\s*(.+?)\s*$/i);o?.[1].toUpperCase()==="CUSTOM_ID"?i=o[2]:o&&(c=o[2])}return i??c}function le(e){let t=Ae(e),r=[0];for(let s of e.matchAll(/\r\n|\n|\r/g))s.index+s[0].length<e.length&&r.push(s.index+s[0].length);let i=new Map(Re(e).filter(s=>s.display).map(s=>[s.lineStart,s])),c={lines:t,preamble:[],sections:[],headings:[],warnings:[]},o=new Set(Ge),p=[],l,g=s=>(l?l.blocks:c.preamble).push(s),d=(s,u,a,E={})=>{let v=r[u],T=r[a]+t[a].length;g({kind:s,lineStart:u+1,lineEnd:a+1,raw:e.slice(v,T),startOffset:v,endOffset:T,...E})},n=0;for(;n<t.length;){let s=t[n];if(!s.trim()){n++;continue}let u=i.get(n+1);if(u){d("math",n,u.lineEnd-1,{equation:u}),n=u.lineEnd;continue}let a=s.match(se);if(a){let w=a[2],f,C=w.split(/\s/,1)[0];o.has(C)&&(f=C,w=w.slice(C.length).trimStart());let D=w.match(/\s+(:[^\s:]+(?::[^\s:]+)*:)\s*$/),Q=D?D[1].slice(1,-1).split(":"):[];D&&(w=w.slice(0,D.index).trimEnd());let j=a[1].length;for(;p.length&&p.at(-1).level>=j;)p.pop().lineEnd=n;let L=Je(t,n+1),M={id:L??`heading-l${n+1}`,...L?{explicitId:L,referenceHeadingId:L}:{},level:j,title:w,...f?{todo:f}:{},tags:Q,lineStart:n+1,lineEnd:t.length,blocks:[],children:[]};p.length?p.at(-1).children.push(M):c.sections.push(M),p.push(M),l=M,c.headings.push(M),n++;continue}let E=s.match(Ie);if(E){let w=n++,f=E[1].toLowerCase(),C=new RegExp(`^\\s*#\\+end_${f}\\s*$`,"i");for(;n<t.length&&!C.test(t[n]);)n++;let D=n<t.length;d(f==="comment"?"comment":f==="quote"?"quote":"source",w,D?n:t.length-1,{language:f==="src"?E[2]?.split(/\s+/)[0]||"text":`org-${f}`,body:e.slice(r[w+1]??e.length,r[n]??e.length).replace(/(?:\r\n|\r|\n)$/,"")}),D||c.warnings.push(`Unclosed ${f} block at line ${w+1}; displayed as source.`),D&&n++;continue}if(/^\s*#(?:\s|$)/.test(s)){let w=n++;for(;n<t.length&&/^\s*#(?:\s|$)/.test(t[n]);)n++;d("comment",w,n-1,{body:t.slice(w,n).map(f=>f.replace(/^\s*#\s?/,"")).join(`
`)});continue}let v=s.match(Le);if(v&&v[1].toUpperCase()!=="END"){let w=n++;for(;n<t.length&&!/^\s*:END:\s*$/i.test(t[n])&&!se.test(t[n]);)n++;let f=/^\s*:END:\s*$/i.test(t[n]??"");d("drawer",w,f?n:Math.max(w,n-1),{drawerName:v[1]}),f||c.warnings.push(`Unclosed drawer at line ${w+1}.`),f&&n++;continue}if(/^\s*\|/.test(s)){let w=n,f=[];for(;n<t.length&&/^\s*\|/.test(t[n]);){let C=t[n].indexOf("|"),D=t[n].lastIndexOf("|"),Q=t[n].slice(C+1,D>C&&!t[n].slice(D+1).trim()?D:void 0),j=C+1,L=Q.split("|"),M=L.map(H=>{let ee=r[n]+j+(H.match(/^\s*/)?.[0].length??0);return j+=H.length+1,ee});f.push({line:n+1,cells:L.map(H=>H.trim()),cellOffsets:M,separator:/^[\s|:+-]+$/.test(Q)}),n++}d("table",w,n-1,{rows:f});continue}if(/^\s*#\+[A-Za-z0-9_-]+:/.test(s)){let w=s.match(/^\s*#\+title:\s*(.*)$/i);w&&(c.title=w[1]);let f=s.match(/^\s*#\+(?:seq_)?todo:\s*(.*)$/i);if(f)for(let C of f[1].split(/\s+/))C&&C!=="|"&&o.add(C.replace(/\(.*\)$/,""));d("keyword",n,n),n++;continue}if(/^\s*-{5,}\s*$/.test(s)){d("rule",n,n),n++;continue}let T=n,b=/^\s*(?:[-+]|\d+[.)])\s+/.test(s);for(n++;n<t.length&&t[n].trim()&&!se.test(t[n])&&!Ie.test(t[n])&&!i.has(n+1)&&!Le.test(t[n])&&!/^\s*(?:\||#(?:\s|$)|#\+[A-Za-z0-9_-]+:|-{5,}\s*$)/.test(t[n])&&(b?/^\s*(?:[-+]|\d+[.)])\s+/.test(t[n])||/^\s+\S/.test(t[n]):!/^\s*(?:[-+]|\d+[.)])\s+/.test(t[n]));)n++;d(b?"list":"paragraph",T,n-1)}let m=new Map;for(let s of c.headings)s.explicitId&&m.set(s.explicitId,(m.get(s.explicitId)??0)+1);for(let s of c.headings)s.explicitId&&m.get(s.explicitId)>1&&(c.warnings.push(`Duplicate heading ID at line ${s.lineStart}; line reference used.`),s.id=`heading-l${s.lineStart}`,delete s.referenceHeadingId);return c}function _e(e){if(!/^\d{4}-\d\d-\d\d$/.test(e))return!1;let t=new Date(e+"T00:00:00Z");return Number.isFinite(t.getTime())&&t.toISOString().slice(0,10)===e}var Xe=e=>e.tags.some(t=>t.toUpperCase()==="ARCHIVE")||/^COMMENT(?:\s|$)/.test(e.title),Ye=/^\s*(?:CLOSED|SCHEDULED|DEADLINE):/,Ke=/<(\d{4}-\d\d-\d\d)(?:\s+[^<>\s\d.+\-:]{1,14})?(?:\s+((?:[01]?\d|2[0-3]):[0-5]\d)(?:-(?:[01]?\d|2[0-3]):[0-5]\d)?)?(?:\s+([.+-]{1,2}\d+[hdwmy](?:\/\d+[hdwmy])?))?(?:\s+--?\d+[hdwmy])?>/g;function ue(e){let t=le(e),r=new Set(["DONE","CANCELLED","CANCELED"]),i=[...t.warnings];for(let l of t.preamble.filter(g=>g.kind==="keyword")){let g=l.raw.match(/^\s*#\+(?:SEQ_)?TODO:\s*(.+)$/i);if(!g)continue;let d=g[1].includes("|")?g[1].split("|").pop():g[1].trim().split(/\s+/).pop();for(let n of d.trim().split(/\s+/))n&&r.add(n.replace(/\(.*\)$/,""))}let c=[],o=1/0;for(let l of t.headings){let m=function(s,u){let a=u===l.lineStart+1&&Ye.test(s),E=s.replace(/(?:^|\s)([~=])[^~=\n]*?\1(?=\s|$)/g," ").replace(/\[\[[^\n]*?\]\]/g,"");for(let v of E.matchAll(Ke)){if(!_e(v[1])){i.push("Check the date on line "+u+".");continue}let T=a?E.slice(0,v.index).match(/(?:^|\s)(SCHEDULED|DEADLINE|CLOSED):\s*$/)?.[1]:"";if(T==="CLOSED")continue;let b=T==="DEADLINE"?"Due":T==="SCHEDULED"?"Start":"Event",w=v[2]?.replace(/^(\d):/,"0$1:")||"",f=JSON.stringify([b,v[1],w]);n.has(f)||(n.add(f),c.push({...g,day:v[1],time:w,kind:b,repeat:v[3]}))}a&&/(SCHEDULED|DEADLINE):/.test(s)&&c.length===d&&i.push("No supported planning date on line "+u+".")};var p=m;if(l.level<=o&&(o=1/0),o===1/0&&Xe(l)&&(o=l.level),l.level>=o||r.has(l.todo||""))continue;let g={title:l.title||"(Untitled)",state:l.todo||"",line:l.lineStart,tags:l.tags},d=c.length,n=new Set;m(l.title,l.lineStart);for(let s of l.blocks)if(s.kind==="paragraph"||s.kind==="list"){let u=s.raw.split(`
`);for(let a=0;a<u.length;a++)m(u[a],s.lineStart+a)}l.todo&&c.length===d&&c.push({...g,day:"",time:"",kind:"Task"})}return c.some(l=>l.repeat)&&i.push("Repeating dates show only the written occurrence."),{rows:c.sort(ce),warnings:i}}function ce(e,t){return(e.day||"Z").localeCompare(t.day||"Z")||e.time.localeCompare(t.time)||e.line-t.line}function fe(e,t,r){if(t==="all")return!0;if(t==="tasks")return!!e.state;if(!e.day)return!1;if(e.day<r)return e.kind!=="Event";let i=new Date(r+"T12:00:00Z");return i.setUTCDate(i.getUTCDate()+(t==="week"?6:0)),e.day<=i.toISOString().slice(0,10)}function J(e=new Date){return[String(e.getFullYear()).padStart(4,"0"),String(e.getMonth()+1).padStart(2,"0"),String(e.getDate()).padStart(2,"0")].join("-")}function he(e,t){let r=e.kind==="Due"&&e.day<t?"Overdue":e.kind==="Start"&&e.day<t?"Carry forward":e.kind;return[e.day||"Undated",e.time,r,e.repeat].filter(Boolean).join(" \xB7 ")}function ct(e){return e.length>8e4||e.split(`
`,2002).length>2e3||(e.match(/\$|\\\(|\\\[|\\begin\{/g)||[]).length>240?-1:e.length>8e3?1e3:350}function dt(e,t,r,i){if(e.length>6e5||e.includes("\r")||e.split(`
`,14001).length>14e3)throw Error("Use bounded LF text for outline folding.");let c=le(e),o=0,p=c.lines.map(v=>{let T=o,b=T+v.length;return o=b+1,{from:T,to:b}}),l=c.headings.find(v=>v.lineStart===t);if(!r&&!l)throw Error("Put the cursor on an Org heading.");if(!c.headings.length)throw Error("No Org headings in this file.");let g=r?0:p[t-1].from,d=r?e.length:p[l.lineEnd-1].to,n=i.filter(v=>r||v.from>=g&&v.to<=d),m=(v,T=!1)=>v.flatMap(b=>{let w=p[b.lineStart-1].to,f=T&&b.children.length?b.children[0].lineStart-1:b.lineEnd,C=p[f-1].to;return C>w?[{from:w,to:C}]:[]}),s=m(r?c.sections:[l]),u=r?m(c.headings,!0):[...m([l],!0),...m(l.children)],a=(v,T)=>v.length===T.length&&v.every((b,w)=>b.from===T[w].from&&b.to===T[w].to);if(!s.length&&!n.length)throw Error("There is no body under this heading.");let E=s;return a(n,s)?E=a(s,u)?[]:u:a(n,u)&&(E=[]),{before:n,next:E,label:E.length?E===s?"Outline folded":"Headings visible":"Full text"}}function gt(e,t){if(!t)return e.headings[0]?.lineStart||1;let r;try{r=decodeURIComponent(t)}catch{throw Error("Invalid heading link.")}let i=[];if(/^(?:L)?[1-9]\d*$/.test(r)&&Number(r.replace(/^L/,""))<=e.lines.length)return Number(r.replace(/^L/,""));if(/^(?:#|id:)/i.test(r)){let c=r.replace(/^(?:#|id:)/i,"");for(let o of e.headings){let p=o.blocks.find(l=>l.kind==="drawer"&&l.drawerName.toUpperCase()==="PROPERTIES");(o.explicitId===c||p?.raw.split(`
`).some(l=>l.match(/^\s*:(?:ID|CUSTOM_ID):\s*(.*?)\s*$/i)?.[1]===c))&&i.push(o.lineStart)}}else{let c=r.replace(/^\*+\s*/,"").trim();if(i=e.headings.filter(o=>o.title===c).map(o=>o.lineStart),!i.length)for(let o of[e.preamble,...e.headings.map(p=>p.blocks)].flat())o.kind==="keyword"&&o.raw.match(/^\s*#\+name:\s*(.+?)\s*$/i)?.[1]===c&&i.push(o.lineStart),["paragraph","list"].includes(o.kind)&&o.raw.includes("<<"+c+">>")&&i.push(o.lineStart)}if(i.length!==1)throw Error(i.length?"Several headings match. Use a unique CUSTOM_ID.":"No matching heading, ID or target in this document.");return i[0]}function qe(e,t=""){if(!/^\d{4}-\d\d-\d\d$/.test(e)||!Number.isFinite(Date.parse(e))||new Date(e).toISOString().slice(0,10)!==e||t&&!/^([01]\d|2[0-3]):[0-5]\d$/.test(t))throw Error("Choose a valid date and time.");let r=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][new Date(e+"T12:00Z").getUTCDay()];return e+" "+r+(t?" "+t:"")}function de(e=new Date){return String(e.getHours()).padStart(2,"0")+":"+String(e.getMinutes()).padStart(2,"0")}function pt(e,t=new Date){return"#+title: "+(e.replace(/[\x00-\x1f]/g," ").slice(0,140).trim()||"Research notes")+`
#+date: `+J(t)+`
#+language: en
#+options: toc:2 ^:nil
#+startup: showall
#+todo: TODO NEXT WAIT | DONE CANCELLED

* Notes

* Tasks

* References
`}var me=Object.freeze({task:"Task",deadline:"Deadline",event:"Meeting",note:"Note",reading:"Reading note"});function be({kind:e,title:t,body:r,date:i,time:c,tags:o},p=new Date){if(t=t.trim(),!Object.hasOwn(me,e)||!t||t.length>200||/[\r\n\x00]/.test(t)||/^(?:COMMENT|DONE|CANCELLED|TODO|NEXT|WAIT)\b/.test(t))throw Error("Enter a single title without an initial Org status.");if(r.length>8e3||r.includes("\0"))throw Error("Keep the note within 8,000 characters.");let l=o.trim().split(/[ ,:]+/).filter(Boolean);if(l.some(m=>!/^[\p{L}\p{N}_@-]{1,32}$/u.test(m))||l.length>10)throw Error("Enter short tags separated by spaces.");let g=e==="task"||e==="deadline",d=e==="event",n="* "+(g?"TODO ":e==="reading"?"TODO Read \xB7 ":"")+t+(l.length?"  :"+l.join(":")+":":"")+`
`;return(i||c||d||e==="deadline")&&(n+=(e==="deadline"?"DEADLINE: ":d?"":"SCHEDULED: ")+"<"+qe(i,c)+`>
`),n+=`:PROPERTIES:
:CREATED: [`+qe(J(p),de(p))+`]
:END:
`,r.trim()&&(n+=r.replace(/\r\n?/g,`
`).split(`
`).map(m=>": "+m).join(`
`)+`
`),n}function Pe(e,{path:t,title:r,body:i},c,o,p){let l=r.trim();if(/[\r\n\0\[\]]/.test(l)||l.length>160)throw Error("Enter a single short label without brackets.");let g=d=>{let n=l.toLowerCase().replace(/[^a-z0-9\uAC00-\uD7A3]+/g,"-").replace(/^-|-$/g,"").slice(0,60)||d,m=d+"-"+n,s=1;for(;c.includes(m);)m=d+"-"+n+"-"+ ++s;return m};if(e==="file"||e==="figure"){let d=t.trim();if(/[\[\]]/.test(d))throw Error("Use an ordinary file name without brackets.");if(!p||!p(o,d))throw Error("An approved relative path is required.");if(e==="file")return"[[file:"+d+"]["+(l||d.split("/").pop())+"]]";if(!/\.(png|jpe?g|webp)$/i.test(d))throw Error("Use a PNG, JPEG or WebP figure.");return"#+name: "+g("fig")+`
#+caption: `+(l||"Figure")+`
[[file:`+d+`]]
`}if(e==="python"){if(/^\s*(?:#\+end_src\b|\*+\s)/im.test(i))throw Error("Use a single source block without Org boundaries.");return"#+name: "+g("py")+`
#+begin_src python :eval never
`+(i||"# Write Python here.")+`
#+end_src
`}if(e==="equation"){if(/\\(?:begin|end)\{equation\*?\}|\\label\s*\{|\\[\[\]]|\$\$|^(\s*#\+|\*+\s)/im.test(i))throw Error("Use the math body only. The label is added for you.");return"#+name: "+g("eq")+`
`+(l?"#+caption: "+l+`
`:"")+`\\[
`+(i.trim()||"y = a x + b")+`
\\]
`}throw Error("Choose an insertion type.")}function we(e){let t=()=>{throw Error("Use Copy entry for one Org Capture entry. For other text, paste manually into the editor.")};(typeof e!="string"||e.length>24e3||e.includes("\0"))&&t();let r=e.replace(/\r\n?/g,`
`).replace(/\n?$/,`
`),i=r.slice(0,-1).split(`
`),c=i.shift();(!c.startsWith("* ")||c.length>600)&&t();let o=i[0]?.match(/^(?:(DEADLINE|SCHEDULED): )?<(\d{4}-\d\d-\d\d) [A-Z][a-z]{2}(?: (\d\d:\d\d))?>$/);o&&i.shift(),i.shift()!==":PROPERTIES:"&&t();let p=i.shift()?.match(/^:CREATED: \[(\d{4}-\d\d-\d\d) [A-Z][a-z]{2} (\d\d:\d\d)\]$/);(!p||i.shift()!==":END:"||i.some(E=>!E.startsWith(": ")))&&t();let l=i.map(E=>E.slice(2)).join(`
`),g=c.match(/  :((?:[\p{L}\p{N}_@-]{1,32}:){1,10})$/u),d=c.slice(2,g?.index),n=d.startsWith("TODO "),m=o&&o[1]==="DEADLINE"?"deadline":o&&!o[1]?"event":n?d.startsWith("TODO Read \xB7 ")?"reading":"task":"note",s=o?.[2]||"",u=o?.[3]||"",a={kind:m,title:d.slice(m==="reading"?12:n?5:0),tags:g?g[1].slice(0,-1).split(":").join(" "):"",date:s,time:u,scheduled:!!o,body:l,created:new Date(p[1]+"T"+p[2]+":00")};return be(a,a.created)!==r&&t(),{entry:a,raw:r}}var re=e=>e instanceof Error?e.message:"Action unavailable.";function h(e,t="",r=""){let i=document.createElement(e);return i.textContent=t,r&&(i.className=r),i}function ie(e,t,r=""){let i=h("button",e,r);return i.type="button",i.onclick=t,i}function X(...e){let t=h("div","","wb-row");return t.append(...e),t}function K(e="",t="",r=192){let i=h("input");return i.value=e,i.maxLength=r,i.placeholder=t,i}function I(e,t){let r=h("label");return r.append(h("span",e),t),t.setAttribute("aria-label",e),r}function ne(e){let t=h("select");for(let[r,i]of e)t.add(new Option(i,r));return t}function Qe(e,t=!1){let r=h("input");return r.type="checkbox",r.checked=t,[r,I(e,r)]}function Me(){let e=h("pre");return e.tabIndex=0,e}var Ue;function mt(e){let t=document.getElementById("wb-org-notice");t||(t=h("div"),t.id="wb-org-notice",t.setAttribute("role","status"),t.style.cssText="position:fixed;bottom:22px;right:24px;z-index:100001;background:#182e36;color:#fff;box-shadow:0 6px 22px #192e3630;font:14px/1.5 system-ui;padding:12px 18px;max-width:min(410px,82vw);white-space:pre-wrap;border-radius:6px;overflow-wrap:anywhere",document.body.append(t)),t.textContent=e,window.clearTimeout(Ue),Ue=setTimeout(()=>t.remove(),6200)}function ye(e,t="",r=""){let i=h("dialog","","wb-org-dialog");if(r&&i.classList.add(r),!document.getElementById("wb-org-dialog-skin")){let u=h("style",Ve);u.id="wb-org-dialog-skin",document.head.append(u)}i.setAttribute("aria-label",e);let c=()=>i.querySelector("[data-filled]")&&!window.confirm("Discard this unfinished capture?"),o=u=>{i.querySelector("[data-filled]")&&(u.preventDefault(),u.returnValue="")};window.addEventListener("beforeunload",o),i.addEventListener("cancel",u=>{c()&&u.preventDefault()});let p=X(h("h2",e),ie("Close",()=>{c()||i.close()}));p.classList.add("wb-head");let l=h("div","","wb-org-body"),g=h("div","","wb-org-msg");g.setAttribute("role","status"),i.append(p),t&&i.append(h("p",t)),i.append(l,g),document.body.append(i),i.showModal();let d=[()=>window.removeEventListener("beforeunload",o)];i.addEventListener("close",()=>{for(let u of d)u();i.remove()},{once:!0});let n=(u,a=!1)=>{g.textContent=u,g.classList.toggle("wb-error",a)},m=!1;async function s(u){if(!(m||!i.open))try{m=!0,i.setAttribute("aria-busy","true"),await u()}catch(a){n(re(a),!0)}finally{m=!1,i.removeAttribute("aria-busy")}}return{root:i,body:l,say:n,run:s,cleanup:d,close:()=>i.close(),action:(u,a,E=!1)=>ie(u,()=>s(a),E?"wb-primary":"")}}async function bt(e,{read:t,dialog:r=ye}){let i;try{i=await t()}catch{let c=r("Paste entry","Paste the text from Copy entry here with Ctrl+V or Command+V."),o=h("textarea");o.rows=9;let p=c.action("Use this entry",()=>{let l=we(o.value);e(l)!==!1&&c.close()},!0);c.body.append(I("Copied Org entry",o),p),o.focus();return}e(we(i))}function wt(e,{expected:t,resolvePath:r,insert:i,afterInsert:c,dialog:o=ye}){let l=o("Insert "+{file:"File link",figure:"Figure",equation:"Equation",python:"Python source"}[e],"The preview is Org text. No code runs and no link is opened."),g=K("",e==="figure"?"figures/curve.png":"notes.org",512),d=K("",e==="file"?"Optional link text":"Short descriptive name",160),n=h("textarea");n.maxLength=8e3,n.rows=5;let m=["file","figure"].includes(e),s=Me();m&&l.body.append(I("Relative file path",g)),l.body.append(I(e==="file"?"Link text":e==="figure"?"Caption":"Name",d)),m||(n.placeholder=e==="python"?"# Python source":"y = a x + b",l.body.append(I(e==="python"?"Source":"TeX body",n)));let u=()=>Pe(e,{path:g.value,title:d.value,body:n.value},t.text,t.path,r),a=l.action("Insert at cursor",()=>{i(u()),l.close(),c?.()},!0),E=()=>{try{s.textContent=u(),a.disabled=!1}catch(v){s.textContent=re(v),a.disabled=!0}};l.body.append(s,a),l.body.oninput=E,E(),(m?g:d).focus()}async function yt(e,t){let{path:r,local:i,registry:c,orgPath:o,get:p,create:l,readOrg:g,visit:d,paste:n,dialog:m=ye}=t,s={account:"this account",path:"Document path",editor:"editor",origin:"No text is taken from other sources.",other:"Other views contribute their saved edition.",...t.labels},u={agenda:"Org Agenda",capture:"Org Capture",manage:"Agenda files"}[e],a=m(u,"");a.say("Checking "+s.account+"\u2026");try{let xe=function(){let y=K(ee?.group||"Research","Agenda name",80),k=K(r||"","folder/notes.org",1024),q=()=>{let O=y.value.trim();if(!O||/[\0-\x1f]/.test(O))throw Error("Name this agenda.");return O},z=async O=>{let _=q(),A=f.value,S=o(O),N={profile:A,group:_,path:S};if(b.data.some(R=>L(R)===L(N)||M(R)===M(N)))throw Error("This file is already registered here.");if(await p(S),a.root.open){await b.save([...b.data,N]),W=L(N);let R=a.body.hasAttribute("data-filled");te(R?"capture":"manage",!0),a.say("Registered "+M(N)+(R?" \xB7 Check the destination, then save the entry.":""))}};a.body.hasAttribute("data-filled")&&C.append(h("p","Draft kept here. Register a file to return to Capture, or choose Capture above.")),C.append(h("p","Register one existing .org file at a time. Paths and list names stay in this browser for this account. No file is moved or shared."),X(I("Session Profile",f),I("Agenda name",y)),I(s.path,k),X(a.action("Register file",()=>z(k.value.trim()),!0),a.action("New inbox in root",async()=>{if(q(),b.data.length>=32)throw Error("Remove a registration first.");let O=await l("");k.value=O,await z(O)}))),D.append(h("h3","Registered files")),b.data.length||D.append(h("p","Choose the current Org file or create a new inbox."));for(let O of b.data){let _=h("div",M(O)+(b.available(O)?"":" \xB7 unavailable"));D.append(X(_,a.action("Unregister",async()=>{await b.save(b.data.filter(A=>A!==O)),W===L(O)&&(W=""),te("manage",!0),a.say("Registration removed. The file is unchanged.")})))}},ve=function(){let y=H();r&&!y.some($=>$.path===r)&&y.unshift({profile:i,group:"Active editor",path:r});let k=ne(y.map($=>[L($),M($)])),q=y.find($=>$.path===r);W===void 0&&(W=q?L(q):y.length===1?L(y[0]):"");let z=y.filter($=>L($)===W);if(z.length!==1&&(W=""),W||k.add(new Option("Choose an agenda file",""),0),k.value=W?L(z[0]):"",!F){let $=new Date;F={created:$,kind:"task",title:"",body:"",tags:"",date:J($),time:de($),scheduled:!0}}let O=ne(Object.entries(me)),_=K(F.title,"What needs attention?",200),A=K(F.date),S=K(F.time),N=K(F.tags,"Optional tags",120),R=h("textarea");R.maxLength=8e3,R.rows=3,R.value=F.body,A.type="date",S.type="time",O.value=F.kind;let Z=Me(),[P,ge]=Qe("Schedule",F.scheduled),G=()=>["deadline","event"].includes(O.value),x=()=>be({kind:O.value,title:_.value,date:P.checked?A.value:"",time:P.checked?S.value:"",tags:N.value,body:R.value},F.created),B=a.action("Review and save\u2026",async()=>{let $=k.value,ae=x(),Ce=y.find(Fe=>L(Fe)===$);if(!Ce)throw Error("Choose a destination first.");let Te=await g(Ce.path),$e=()=>a.root.open&&k.isConnected&&k.value===$&&Z.textContent===ae;if(!$e())throw Error("The capture changed. Review it again.");B.disabled=!0;try{await d({path:Te.path,version:Te.version,addition:ae},a,$e)}finally{Y()}},!0),U=a.action("Copy entry",async()=>{await t.copy(x()),a.say("Copied. Paste into your chosen Org file.")}),oe=a.action("Paste entry",()=>n(({entry:$,raw:ae})=>{if(!a.root.open||!_.isConnected)throw Error("Open the capture form again.");if(a.body.hasAttribute("data-filled")&&Z.textContent!==ae&&!window.confirm("Replace this unfinished draft with the copied entry?"))return!1;F=$,te("capture",!0),a.say("Pasted into this draft. Check the destination before saving.")})),V=h("div","","wb-draft-status"),Y=()=>{W=k.value,G()&&(P.checked=!0),P.disabled=G(),A.disabled=S.disabled=!P.checked,Object.assign(F,{kind:O.value,title:_.value,date:A.value,time:S.value,tags:N.value,body:R.value,scheduled:P.checked}),a.body.toggleAttribute("data-filled",!!_.value||!!R.value||!!N.value);try{Z.textContent=x(),B.disabled=!k.value,U.disabled=!1}catch($){Z.textContent=_.value.trim()?re($):"Enter a title to preview the Org entry.",B.disabled=U.disabled=!0}V.textContent=k.value?"Draft \xB7 Check the entry, then choose Review and save\u2026":"Choose a file. Your draft stays here while you use Files."};O.onchange=()=>{P.checked=!["note","reading"].includes(O.value),P.checked&&!A.value&&(A.value=J()),Y()},A.onchange=()=>{!A.value&&!G()&&(S.value="",P.checked=!1),Y()},P.onchange=()=>{P.checked&&!A.value&&(A.value=J()),Y()};let He=ie("Now",()=>{let $=new Date;A.value=J($),S.value=de($),P.checked=!0,Y()}),je=ie(y.length?"Change files":"Choose or create a file",()=>te("manage"));C.append(h("p","Only this entry goes to the chosen "+s.editor+". "+s.origin));let De=h("div","","wb-capture-when"),ke=h("div","","wb-clock-action");ke.append(I("Time",S),He),De.append(ge,I("Date",A),ke,I("Tags",N));let Oe=X(...y.length?[I("Destination",k)]:[],je);Oe.classList.add("wb-capture-destination"),D.append(Oe,X(I("Template",O),I("Title",_)),De,I("Details",R),Z);let Se=h("div","","wb-capture-actions");Se.append(V,X(B,U,oe)),D.append(Se),D.oninput=Y,k.onchange=Y,Y(),_.focus()},Ee=function(){let k=ne([...b.names.map(S=>[S,S]),["","Global \xB7 "+"All registered Profiles"]]);k.value=!ee&&b.names.length>2&&f.value===i&&!H().some(S=>S.profile===i)?"":f.value;let q=ne([]),z=ne([["week","Next 7 days"],["day","Today"],["tasks","Open tasks"],["all","All entries"]]),O=()=>{let S=H().filter(N=>N.profile===k.value).map(N=>N.group);q.replaceChildren(new Option("All agendas",""),...Array.from(new Set(S)).map(N=>new Option(N,N))),q.disabled=!k.value},_=async()=>{let S=++j,N=z.value;D.replaceChildren();let R=new Map,Z=[];for(let x of H())k.value&&(k.value!==x.profile||q.value&&q.value!==x.group)||(R.has(x.path)||R.set(x.path,[]),R.get(x.path).push(x.profile+" / "+x.group));if(!R.size){D.append(h("p","No registered files here. Choose Files to add a list."));return}if(D.append(h("p","Reading the selected Org files\u2026")),!a.root.open||S!==j)return;let P=J(),ge=0,G=[];for(let[x,B]of R){if(!a.root.open||S!==j)return;try{let U=await g(x);if((ge+=U.text.length)>24e5)throw Error("Choose a smaller group.");let oe=ue(U.text);for(let V of oe.warnings.slice(0,2))Z.push(x+" \xB7 "+V);for(let V of oe.rows)fe(V,N,P)&&G.push({...V,path:x,version:U.version,names:B,dirty:U.dirty})}catch(U){Z.push(x+" \xB7 "+re(U))}}if(!(!a.root.open||S!==j)){D.replaceChildren(),G.sort(ce);for(let x of Z)D.append(h("p",x,"wb-error"));G.length||D.append(h("p","No matching entries in the files read."));for(let x of G.slice(0,300)){let B=a.action("",async()=>{let U=await g(x.path);if(x.version!==U.version)throw Error("File changed. Refresh the agenda before navigating.");a.root.open&&S===j&&await d({path:x.path,line:x.line,version:x.version},a)});B.className="wb-ag-entry",B.append(h("strong",x.title),h("span",[he(x,P),x.state,...x.tags.map(U=>"#"+U)].filter(Boolean).join(" \xB7 ")),h("small",x.names.join(", ")+" / "+x.path+" \xB7 L"+x.line+(x.dirty?" \xB7 unsaved":""))),D.append(B)}G.length>300&&D.append(h("p","Showing the first 300. Narrow the date range or agenda."))}},A=()=>_().catch(S=>a.say(re(S),!0));O(),k.onchange=()=>{k.value&&(f.value=k.value),O(),A()},z.onchange=q.onchange=A,C.append(h("p","Global combines registered files available to this account. "+s.other),X(I("Session Profile",k),I("Agenda",q),I("Show",z)),ie("Refresh agenda",A)),A()};var E=xe,v=ve,T=Ee;let b=await c();if(!a.root.open)return;a.say("");let w=X(),f=ne(b.names.map(y=>[y,y])),C=h("div"),D=h("div"),Q=e,j=0,L=y=>JSON.stringify([y.profile,y.group,y.path]),M=y=>y.profile+" / "+y.group+" / "+y.path,H=()=>b.data.filter(b.available),ee=H().find(y=>y.path===r);ee?f.value=ee.profile:b.names.length>2?f.value=i:H().length&&!H().some(y=>y.profile===f.value)&&(f.value=H()[0].profile);let F,W,te=(y,k=!1)=>{if(!k&&a.root.hasAttribute("aria-busy"))return;j++,Q=y,a.say("");let q={agenda:"Org Agenda",capture:"Org Capture",manage:"Agenda files"}[y];a.root.querySelector("h2").textContent=q,a.root.setAttribute("aria-label",q),D.oninput=null,C.replaceChildren(),D.replaceChildren(),w.replaceChildren(...[["agenda","Agenda"],["capture","Capture"],["manage","Files"]].map(([z,O])=>{let _=ie(O,()=>te(z));return _.setAttribute("aria-pressed",String(z===Q)),_})),y==="agenda"?Ee():y==="manage"?xe():ve()};a.body.append(w),b.failed&&a.body.append(h("p","Profile discovery is unavailable. Only "+s.account+"\u2019s local group is eligible.")),a.body.append(C,D),te(e)}catch(b){a.say(re(b),!0)}return a}var Ve=String.raw`
.wb-org-dialog{width:min(730px,93vw);max-height:85dvh;overflow-y:auto;box-sizing:border-box;font:14px/1.5 system-ui;color:#182e36;background:#faf9f5;padding:0 22px 18px;border:1px solid #d6dcd7;border-radius:12px;box-shadow:0 16px 70px #16263342;overflow-wrap:anywhere}
.wb-org-dialog::backdrop{background:#112d3759}
.wb-org-dialog :is(h2,h3){font-family:Georgia,serif;color:#182e36;font-weight:600;line-height:1.25}
.wb-org-dialog h2{margin:0;font-size:23px}
.wb-org-dialog .wb-head{padding:14px 0;border-bottom:1px solid #d6dcd7;justify-content:space-between;position:sticky;top:0;background:#faf9f5;z-index:1}
.wb-org-dialog .wb-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0}
.wb-org-dialog label{display:flex;align-items:flex-start;gap:3px;flex-direction:column;flex:auto;min-width:100px;margin:6px 0;font-weight:500;max-width:100%}
.wb-org-dialog label:has(input[type=checkbox]){flex-direction:row-reverse;align-items:center;justify-content:flex-end;flex:0 0 auto;min-width:0}
.wb-org-dialog :is(input,textarea,select,button){border:1px solid #acbfbc;min-width:0;border-radius:5px;color:#182e36;background:white;box-sizing:border-box;padding:8px;font:inherit;width:100%}
.wb-org-dialog :is(input[type=checkbox],button){width:auto;cursor:pointer}
.wb-org-dialog button:enabled:hover{border-color:#28656a;background:#e6f2ee;color:#182e36}
.wb-org-dialog :is(.wb-primary,button[aria-pressed=true]){background:#28656a;color:white}
.wb-org-dialog :is(button,input,select,textarea):focus-visible{outline:2px solid #28656a;outline-offset:2px}
.wb-org-dialog button:disabled{opacity:.55;cursor:default}
.wb-org-dialog pre{max-height:30vh;overflow:auto;white-space:pre-wrap;background:#eff3ef;border-radius:6px;color:#182e36;font:13px/1.6 monospace;padding:12px}
.wb-org-dialog .wb-capture-destination{align-items:flex-end}
.wb-org-dialog .wb-capture-destination button{margin-bottom:6px;height:40px}
.wb-org-dialog .wb-capture-destination select{height:40px}
.wb-org-dialog .wb-capture-when{display:grid;grid-template-columns:auto minmax(142px,1fr) minmax(190px,1.3fr) minmax(115px,1fr);column-gap:10px;align-items:end;margin:8px 0}
.wb-org-dialog .wb-capture-when label{margin:0;min-width:0}
.wb-org-dialog .wb-capture-when label:has(input[type=checkbox]){min-height:40px}
.wb-org-dialog .wb-capture-when input:not([type=checkbox]),.wb-org-dialog .wb-clock-action button{height:40px;margin:0}
.wb-org-dialog .wb-clock-action{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:end;gap:6px;min-width:0}
.wb-org-dialog .wb-clock-action button{padding-inline:11px}
@media(max-width:680px){
  .wb-org-dialog .wb-capture-when{grid-template-columns:minmax(0,1fr) minmax(0,1fr);row-gap:8px}
  .wb-org-dialog .wb-capture-when .wb-clock-action{grid-column:1 / -1}
  .wb-org-dialog .wb-capture-when label:last-child{grid-column:1 / -1}
}
@media(max-width:400px){
  .wb-org-dialog{padding:0 12px 12px}
  .wb-org-dialog .wb-capture-when{grid-template-columns:auto minmax(140px,1fr)}
  .wb-org-dialog .wb-capture-actions button{padding:6px 8px}
}
.wb-org-dialog .wb-capture-actions{position:sticky;bottom:0;background:#faf9f5;padding:8px 0 4px;border-top:1px solid #d6dcd7}
@media(max-width:680px),(max-height:680px){.wb-org-dialog .wb-capture-actions{position:static}}
.wb-org-dialog .wb-draft-status{color:#405c63;font-size:13px}
.wb-org-dialog .wb-org-msg:empty{display:none}
.wb-org-dialog img{display:block;max-width:100%;margin:auto}
.wb-org-dialog .wb-org-msg{position:sticky;bottom:0;background:#faf9f5;color:#28656a;padding:6px 0}
.wb-org-dialog .wb-error{color:#953d29}
.wb-org-dialog button.wb-ag-entry{width:100%;text-align:left;display:grid;grid-template-columns:1fr auto;align-items:baseline;padding:12px 14px;gap:3px 16px;margin:7px 0}
.wb-org-dialog .wb-ag-entry small{grid-column:1/-1}
@media(max-width:670px){.wb-org-dialog button.wb-ag-entry{grid-template-columns:minmax(0,1fr)}}
.wb-org-dialog .wb-ag-entry strong{font:600 17px Georgia,serif}
.wb-org-dialog .wb-ag-entry span{color:#28656a}
.wb-org-dialog .wb-ag-entry small{color:#4e6267;font-size:12px}
`;

;// ./editing.js
// This adapter is for the host CodeMirror 6 instance. No global bindings.




const editNames={
  kill:'Kill line', yank:'Yank', mark:'Set or cancel mark', cut:'Kill region',
  copy:'Copy region to kill buffer', local:'Cycle heading', global:'Cycle whole outline'
};
function mountedView(panel){
  const view=panel.content.editor?.editor;
  if(!view?.state?.doc || !view.dispatch)throw Error('This command needs a CodeMirror 6 text editor.');
  return view;
}
function writable(panel){
  const cm=mountedView(panel);
  if(panel.isDisposed||panel.context.isDisposed||panel.context.contentsModel?.writable!==true||
     !/\.org$/i.test(panel.context.path)||cm.state.readOnly||!cm.contentDOM.isContentEditable)
    throw Error('Open a writable Org file in the Jupyter editor.');
  if(cm.state.selection.ranges.length!==1)throw Error('Use one cursor for this action.');
  return cm;
}
function insertText(panel,expected,offset,text){
  const view=writable(panel);
  if(panel.context.path!==expected.path||view.state.doc.toString()!==expected.text||
    panel.context.model.sharedModel.getSource().replace(/\r\n?/g,'\n')!==expected.text)
    throw Error('The target changed. Review it again before inserting.');
  const undo=panel.context.model.sharedModel.undoManager;
  undo?.stopCapturing();
  try{
    view.dispatch({changes:{from:offset,insert:text},selection:{anchor:offset+text.length},
      scrollIntoView:true,userEvent:'input.wb-org'});
  }finally{undo?.stopCapturing();}
  view.focus();
}

function fold(view,whole){
  const doc=view.state.doc;
  if(doc.length>600000||doc.lines>14000)throw Error('Document too large for outline folding.');
  const at=doc.lineAt(view.state.selection.main.head);
  const folds=[];
  (0,language_singleton_.foldedRanges)(view.state).between(0,doc.length,(from,to)=>{folds.push({from,to});});
  const {before,next,label}=dt(doc.toString(),at.number,whole,folds);
  const effects=before.map(r=>language_singleton_.unfoldEffect.of(r));
  if(!view.state.field(language_singleton_.foldState,false))effects.unshift(state_singleton_.StateEffect.appendConfig.of((0,language_singleton_.codeFolding)()));
  effects.push(...next.map(r=>language_singleton_.foldEffect.of(r)));
  const head=view.state.selection.main.head;
  const covered=next.find(r=>head>r.from&&head<=r.to);
  view.dispatch({effects,...(covered?{selection:{anchor:covered.from}}:{})});
  return label;
}

function orgKeys(panel,isOrg,notify){
  const root=panel.content.node;
  let mark=null,markDoc=null,killed='',continuation=null,enabled=true;
  const clear=()=>{mark=null;markDoc=null;continuation=null;};
  const reset=()=>{clear();killed='';};
  panel.context.pathChanged.connect(reset);
  function action(name) {
    if(!isOrg())return;
    const view=mountedView(panel),{doc,selection}=view.state;
    const {head,from,to}=selection.main;
    if(selection.ranges.length!==1)throw Error('Use one cursor for this action.');
    if(markDoc!==doc)mark=null;
    const move=pos=>view.dispatch({selection:{anchor:mark??pos,head:pos},scrollIntoView:true,userEvent:'select'});
    const replace=(a,b,insert)=>{
      writable(panel).dispatch({changes:{from:a,to:b,insert},selection:{anchor:a+insert.length},
        scrollIntoView:true,userEvent:insert?'input.org-yank':'delete.org-kill'});
    };
    if(name!=='kill')continuation=null;
    if(name==='local'||name==='global'){
      clear();notify(fold(view,name==='global'));
    }else if(name==='mark'){
      mark=mark===null?head:null;markDoc=doc;move(head);notify(mark===null?'Mark cleared':'Mark set. Use the arrow keys to select text.');
    }else if(name==='cancel'){clear();move(head);notify('Mark cleared');}
    else if(name==='kill'){
      const end=doc.lineAt(head).to;
      const until=end>head?end:Math.min(doc.length,head+1);
      if(until===head)return;
      const next=(continuation?.doc===doc&&continuation.pos===head?killed:'')+doc.sliceString(head,until);
      replace(head,until,'');clear();killed=next;continuation={pos:head,doc:view.state.doc};
    }else if(name==='yank'){
      if(!killed)throw Error('The kill buffer for this tab is empty.');
      replace(from,to,killed);clear();
    }else if(name==='copy'||name==='cut'){
      if(from===to)throw Error('Select a region first.');
      const next=doc.sliceString(from,to);
      if(name==='cut')replace(from,to,'');
      clear();killed=next;if(name==='copy')move(head);
    }else{
      const line=doc.lineAt(head);
      const position={left:()=>view.moveByChar(selection.main,false).head,
        right:()=>view.moveByChar(selection.main,true).head,up:()=>view.moveVertically(selection.main,false).head,
        down:()=>view.moveVertically(selection.main,true).head,start:()=>line.from,end:()=>line.to}[name];
      if(!position)return;
      move(position());
    }
    view.focus();
  }
  function key(event){
    if(!enabled||!isOrg()||event.defaultPrevented||event.isComposing||event.keyCode===229||
        event.metaKey||!event.target.closest('.jp-FileEditorCodeWrapper .cm-content'))return;
    const key=event.key.toLowerCase(),cm=mountedView(panel);
    if(cm.composing||cm.state.selection.ranges.length!==1)return;
    if(markDoc!==cm.state.doc)mark=null;
    let cmd;
    if(event.ctrlKey&&!event.altKey&&!event.shiftKey){
      cmd={k:'kill',y:'yank',' ':'mark',g:'cancel',b:'left',f:'right',n:'down',p:'up',a:'start',e:'end'}[key];
    }else if(event.altKey&&!event.ctrlKey&&key==='w')cmd='copy';
    else if(!event.ctrlKey&&!event.altKey&&key==='tab'){
      if(event.shiftKey)cmd='global';
      else if(cm.state.selection.main.empty&&/^\*+\s+/.test(cm.state.doc.lineAt(cm.state.selection.main.head).text))cmd='local';
    }else if(!event.ctrlKey&&!event.altKey&&mark!==null)
      cmd={arrowleft:'left',arrowright:'right',arrowup:'up',arrowdown:'down',home:'start',end:'end'}[key];
    if(!cmd){if(!['control','alt','shift'].includes(key))clear();return;}
    event.preventDefault();event.stopPropagation();
    try{action(cmd);}catch(e){notify(e.message);}
  }
  root.addEventListener('keydown',key,true);root.addEventListener('pointerdown',clear,true);
  panel.disposed.connect(()=>{reset();root.removeEventListener('keydown',key,true);
    root.removeEventListener('pointerdown',clear,true);panel.context.pathChanged.disconnect(reset);});
  return {action,toggle(){enabled=!enabled;clear();notify(enabled?'Org shortcuts on':'Native shortcuts restored');},get enabled(){return enabled;}};
}

// EXTERNAL MODULE: consume shared module (default) @jupyterlab/services@* (singleton)
var services_singleton_ = __webpack_require__(587);
;// ./tools.js
// Paths are Jupyter Contents paths. Never pass a source link to a browser
// navigation or a filesystem API as a URL.
function relativePath(base,value){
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
function orgPath(path){
  if(typeof path!=='string'||relativePath('',path)!==path||!/^.+\.org$/i.test(path))throw Error('Use a .org file path relative to the Jupyter root.');
  return path;
}
function targetFor(path,target){
  const s=target.trim();
  if(!s||s.length>1500)throw Error('Empty or oversized link.');
  if(/^(?:#|\*|id:)/i.test(s))return {path,anchor:s};
  const match=s.replace(/^file:/i,'').match(/^(.+?)(?:::(.+)|(#.+))?$/);
  if(!match)throw Error('Check the link format.');
  if(!/^file:/i.test(s)&&!/[/.]/.test(match[1]))return {path,anchor:s};
  return {path:relativePath(path,match[1]),anchor:match[2]||match[3]||''};
}

;// ./workspace.js





const box=(title,subtitle)=>ye(title,subtitle,'wb-jupyter-org-dialog');

const settings=services_singleton_.ServerConnection.makeSettings();
const base=settings.baseUrl.replace(/\/$/,'');
async function digest(text){
  if(!globalThis.crypto?.subtle)throw Error('Use HTTPS or localhost for source verification.');
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  return Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
}
function assertFile(m,path){
  if(!m||m.type!=='file'||m.path!==path)throw Error('Select an ordinary file within this Jupyter server.');
}
function checkText(text){
  if(typeof text!=='string'||text.length>600000||text.includes('\0')||text.split('\n',14001).length>14000)
    throw Error('Use a smaller plain text Org file.');
  return text.replace(/\r\n?/g,'\n');
}
function route(kind,path){
  const url=new URL(base+'/'+kind+'/'+path.split('/').map(encodeURIComponent).join('/'),location.href);
  if(url.origin!==location.origin)throw Error('This action requires the same Jupyter origin.');
  return url;
}
async function request(op,body){
  const r=await services_singleton_.ServerConnection.makeRequest(base+'/wb-jupyter/'+op,{method:'POST',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(body)},settings);
  if(!r.ok)throw Error('Profile lookup is unavailable.');
  return r.json();
}

function workspace({app,browser,target,editors,load}) {
  const files=app.serviceManager.contents;
  const local='This Jupyter account';
  const get=async(path,format)=>{
    try{
      const meta=await files.get(path,{content:false});
      assertFile(meta,path);
      if(!format)return meta;
      if(meta.size>(format==='text'?2500000:8000000))throw Error('File exceeds the preview limit.');
      const item=await files.get(path,{type:'file',content:true,format});
      assertFile(item,path);
      if(item.format!==format||typeof item.content!=='string')throw Error('Unsupported file representation.');
      return item;
    } catch(e) {
      if(e.response||e.name==='NetworkError')throw Error('File unavailable. Check the path and Jupyter permissions.');
      throw e;
    }
  };
  function localEditor(path) {
    const matches=Array.from(editors.values()).filter(e=>e.ctx.path===path&&!e.panel.isDisposed);
    if(matches.length>1)throw Error('Several editors have this file open. Select one first.');
    return matches[0];
  }
  async function readOrg(path) {
    orgPath(path);
    const open=localEditor(path);
    const text=checkText(open?open.ctx.model.sharedModel.getSource():(await get(path,'text')).content);
    return {path,text,version:await digest(text),dirty:!!open?.ctx.model.dirty};
  }

  // Never send a note through a query string, settings or localStorage. A
  // receiving editor must match the one-time channel, account, path and text.
  async function account(){
    const u=app.serviceManager.user;await u.ready;
    const name=u.identity?.username||u.identity?.name;
    if(!name)throw Error('Jupyter account is unavailable. Reopen this page.');
    return digest(JSON.stringify([location.origin,settings.baseUrl,name]));
  }
  function directURL(path){return route('edit',path);}
  async function deliver(editor,message) {
    const {path,version,line,addition}=message;
    await editor.ctx.ready;
    if(editor.ctx.path!==path||editor.panel.isDisposed||!editor.panel.isVisible)
      throw Error('Choose the exact target editor before continuing.');
    const text=checkText(editor.ctx.model.sharedModel.getSource());
    if(version && await digest(text)!==version)throw Error('The target has changed. Review it again.');
    if(text!==editor.ctx.model.sharedModel.getSource().replace(/\r\n?/g,'\n')||path!==editor.ctx.path)
      throw Error('The target changed while opening.');
    if(addition!==undefined) {
      if(typeof addition!=='string'||!addition||addition.length>20000)throw Error('Invalid capture.');
      const saved=editor.ctx.model.dirty?checkText((await get(path,'text')).content):text;
      if(editor.ctx.path!==path||editor.panel.isDisposed||!editor.panel.isVisible||
         checkText(editor.ctx.model.sharedModel.getSource())!==text)throw Error('The target changed while opening.');
      const clean=()=>!editor.ctx.model.dirty&&text===saved;
      const q=box('Save Org entry',path);
      const review=h('pre',addition);
      review.setAttribute('data-filled','');
      const direct=clean();
      const guidance=h('p',direct?
        'Append and save writes this entry at the end of the file. Add to editor leaves saving to Jupyter.':
        'This editor has other unsaved changes. Add the entry, review the whole file, then choose File → Save in Jupyter.');
      const copy=q.action('Copy entry',async()=>{await navigator.clipboard.writeText(addition);q.say('Copied. Check the destination before pasting.');});
      const add=async persist=>{
        const ready=()=>editor.panel.isVisible&&!editor.panel.isDisposed&&
          !editor.ctx.isDisposed&&editor.ctx.path===path;
        if(!ready())throw Error('Reopen the original target editor.');
        const old=await get(path,'text');
        if(saved!==checkText(old.content)||old.writable===false)
          throw Error('The saved file changed or is read-only. Copy the entry and check the file first.');
        if(!q.root.open)return;
        if(!ready())throw Error('Select the original editor again.');
        if(persist&&(!direct||!clean()))throw Error('Review unsaved work before saving this entry.');
        if(editor.viewMode()==='view')editor.hide();
        const extra=(text?(text.endsWith('\n')?'\n':'\n\n'):'')+addition;
        const expected=text+extra;
        insertText(editor.panel,{text,path},text.length,extra);
        // From here the entry is in the editor. Never offer a second append
        // on a delayed or failed save. A server may have received the first.
        review.removeAttribute('data-filled');
        actions.replaceChildren(copy);
        if(!persist){
          q.close();writable(editor.panel).focus();
          mt('Added to '+path+'. Choose File → Save in Jupyter. Undo removes the entry.');return;
        }
        // A native modal would make Jupyter's own save conflict dialog inert.
        // Transfer control back to the editor before requesting the save.
        q.close();mt('Saving '+path+'…');
        const matches=()=>ready()&&checkText(editor.ctx.model.sharedModel.getSource())===expected;
        try{
          if(!matches())throw Error();
          await editor.ctx.save();
          if(!matches()||editor.ctx.model.dirty||checkText((await get(path,'text')).content)!==expected||
              !matches()||editor.ctx.model.dirty)throw Error();
          mt('Saved entry in '+path+'.');
        }catch{
          // Keep the entry available even when Jupyter reverts a conflicting
          // edit. Do not issue another write or obstruct Jupyter's own dialog.
          const warning=h('aside','','wb-org-unsaved');
          warning.setAttribute('role','alert');
          warning.style.cssText='position:fixed;bottom:20px;right:16px;z-index:980;max-width:min(420px,90vw);border:1px solid #bb8454;border-radius:8px;background:#fffcf4;color:#433623;padding:16px;font:14px/1.5 system-ui;overflow-wrap:anywhere';
          const status=h('p','Saving could not be confirmed for '+path+'. Check the editor and saved file before retrying. If the entry is in the editor use File → Save. Do not append it twice.');
          const retry=ie('Copy entry',async()=>{
            try{await navigator.clipboard.writeText(addition);retry.textContent='Copied';}
            catch{review.tabIndex=0;review.style.cssText='max-height:23vh;overflow:auto;white-space:pre-wrap';warning.append(review);review.focus();}
          });
          warning.append(status,retry,ie('Dismiss',()=>warning.remove()));
          document.body.append(warning);document.getElementById('wb-org-notice')?.remove();
        }
      };
      const actions=X(...(direct?[q.action('Append and save',()=>add(true),true)]:[]),
        q.action('Add to editor',()=>add(false),!direct),copy);
      q.body.append(guidance,review,actions);
    } else {
      await editor.show();
      if(line)editor.command({jump:line,version});
    }
  }
  async function connected(path) {
    // Notebook can detach and reattach the document while restoring the shell.
    // Wait for the unique matching, current editor to stay visible across ticks.
    let previous;
    for(let i=0;i<100;i++){
      const e=localEditor(path);
      if(e&&e===target()&&e.panel.isVisible&&e.panel.node.isConnected&&!e.ctx.isDisposed){
        if(previous===e)return e;
        previous=e;
      }else previous=undefined;
      await new Promise(resolve=>setTimeout(resolve,50));
    }
    throw Error('Open the selected Org editor and try again.');
  }
  const receive=async editor=>{
    const token=location.hash.match(/^#wb-org-([0-9a-f-]{36})$/)?.[1];
    if(!token||!window.BroadcastChannel||!editor.ctx.path.match(/\.org$/i))return;
    history.replaceState(history.state,'',location.pathname+location.search);
    const channel=new BroadcastChannel('wb-org-'+token);
    const expire=setTimeout(()=>{channel.close();mt('This request expired. Return to the original page.');},45000);
    try {
      await Promise.all([app.restored,editor.ctx.ready]);
      const who=await account(),path=editor.ctx.path;
      await connected(path);
      channel.onmessage=async({data})=>{
        clearTimeout(expire);channel.onmessage=null;
        try{
          if(data?.account!==who||data.path!==path||await account()!==who)throw Error('Wrong account or destination. Review the source again.');
          await deliver(await connected(path),data);
          channel.postMessage({accepted:true,account:who});
        }catch(e){channel.postMessage({accepted:false,account:who,changed:re(e).includes('changed')});mt(re(e));}
        finally{channel.close();}
      };
      channel.postMessage({ready:path,account:who});
    }catch(e){clearTimeout(expire);channel.close();mt(re(e));}
  };
  async function visit(payload,q,valid=()=>true){
    const path=orgPath(payload.path);
    let editor=localEditor(path);
    if(!editor&&app.name==='JupyterLab'){
      await app.commands.execute('docmanager:open',{path,factory:'Editor'});
      editor=localEditor(path);
    }
    if(editor) {
      if(!editor.panel.isVisible)app.shell.activateById(editor.panel.id);
      if(!editor.panel.isVisible)throw Error('Open the destination tab and try again.');
      if(!valid())throw Error('The capture changed. Review it again.');
      await deliver(editor,payload);if(valid())q?.close();return;
    }
    if(!window.BroadcastChannel)throw Error('Open the destination manually and copy the entry.');
    const who=await account(),channelId=crypto.randomUUID();
    const url=directURL(path);url.hash='wb-org-'+channelId;
    if(q&&!q.root.open)return;
    const channel=new BroadcastChannel('wb-org-'+channelId);
    let finished=false,sent=false,completed;
    const stop=()=>{finished=true;clearTimeout(expire);channel.close();completed?.();};
    const expire=setTimeout(()=>{stop();(q?.say||mt)('The target did not respond. Allow this Jupyter tab to open or use Copy.');},45000);
    channel.onmessage=({data})=>{
      if(finished||data?.account!==who)return;
      if(sent){
        if(typeof data.accepted!=='boolean')return;
        stop();
        if(!data.accepted)(q?.say||mt)(data.changed?'The target changed. Review it again.':'The target editor could not open. Check the destination and try again.',true);
        else if(q&&payload.addition&&valid())q.close();
        else if(q)q.say('Opened '+path+'.');
        return;
      }
      if(data.ready!==path)return;
      if(!valid()){
        stop();q.say('The capture changed. Review it again.',true);return;
      }
      sent=true;channel.postMessage({...payload,account:who});
    };
    q?.cleanup.push(stop);
    (q?.say||mt)('Opening '+path+'. Allow the new Jupyter tab if prompted.');
    await new Promise(resolve=>{
      completed=resolve;
      window.open(url.href,'_blank','noopener,noreferrer');
    });
  }

  async function create(folder){
    if(folder)relativePath('',folder+'/starter.org');
    const m=await files.newUntitled({type:'file',ext:'.org',path:folder});
    const path=orgPath(m.path);
    const current=await get(path,'text');
    if(current.content!==''||current.writable!==true||current.path.split('/').slice(0,-1).join('/')!==folder)
      throw Error('A new file was created but could not be initialized. Inspect it in Jupyter.');
    const content=pt('Research notes');
    const receipt=await files.save(path,{type:'file',format:'text',content});
    if(receipt.path!==path||(await get(path,'text')).content!==content)
      throw Error('Check the new Org document in Jupyter before continuing.');
    await browser?.model.refresh();return path;
  }
  async function newFile(){
    const folder=browser?.model.path;
    if(typeof folder!=='string')throw Error('Use New in the Jupyter file browser.');
    const path=await create(folder);
    mt('Created '+path+'. Open it from the file browser if a new tab was blocked.');
    if(app.name==='JupyterLab')await app.commands.execute('docmanager:open',{path,factory:'Editor'});
    else window.open(directURL(path).href,'_blank','noopener,noreferrer');
  }

  async function follow(editor,snap,raw){
    try{
      if(!editor.same(snap))throw Error('The source changed. Refresh first.');
      const {path,anchor}=targetFor(editor.ctx.path,raw);
      if(path===editor.ctx.path){
        const line=gt(le(snap.text),anchor);
        editor.command({jump:line,version:snap.version});
        return;
      }
      if(/\.org$/i.test(path)){
        const other=await readOrg(path);
        if(!editor.same(snap))throw Error('The source changed. Refresh first.');
        return await visit({path,line:anchor?gt(le(other.text),anchor):undefined,version:other.version});
      }
      if(anchor)throw Error('Use a heading or line target in an Org document.');
      if(/\.(png|jpe?g|webp)$/i.test(path)){
        const url=await image(path);
        if(!editor.same(snap))throw Error('The source changed. Refresh first.');
        const q=box('Figure',path),img=h('img');img.alt=path.split('/').pop();img.src=url;q.body.append(img);return;
      }
      await get(path);
      if(!editor.same(snap))throw Error('The source changed. Refresh first.');
      const q=box('Open linked file',path);
      if(/\.(md|txt|py|json|tex|qmd|csv|tsv|log|html|js|css|ipynb)$/i.test(path)){
        const link=h('a','Open as text');link.target='_blank';link.rel='noopener noreferrer';
        link.href=directURL(path).href;q.body.append(link);
      }else q.say('Use the Jupyter file browser for this file type. Nothing has run.');
    }catch(e){mt(re(e));}
  }
  async function image(path){
    if(!/\.(png|jpe?g|webp)$/i.test(path))throw Error('Use a PNG, JPEG or WebP figure.');
    const m=await get(path,'base64');
    const s=m.content.replace(/\s+/g,'');
    if(s.length>11000000||!/^[-A-Za-z0-9+/]+=*$/.test(s)||!/^(iVBORw0KGgo|\/9j\/|UklGR)/.test(s))
      throw Error('Unsupported image. Check the file format and size.');
    const blob=new Blob([Uint8Array.from(atob(s),c=>c.charCodeAt(0))]);
    const bitmap=await createImageBitmap(blob);
    try{
      if(!bitmap.width||!bitmap.height||bitmap.width*bitmap.height>14000000)
        throw Error('Choose a smaller figure.');
      const canvas=h('canvas');canvas.width=bitmap.width;canvas.height=bitmap.height;
      canvas.getContext('2d').drawImage(bitmap,0,0);
      return canvas.toDataURL('image/png');
    } finally {bitmap.close();}
  }
  const pasteFromClipboard=apply=>bt(apply,{dialog:box,read:()=>navigator.clipboard.readText()});
  async function paste(item){
    if(item.viewMode()==='view')throw Error('Choose an editor layout and put the cursor where the entry belongs.');
    const cm=writable(item.panel),source=cm.state.doc,selection=cm.state.selection.main;
    const expected={path:item.ctx.path,text:source.toString()};
    if(!selection.empty)throw Error('Place a single cursor before pasting an entry. Selected text stays unchanged.');
    await pasteFromClipboard(({raw})=>{
      if(target()!==item||item.viewMode()==='view')throw Error('Choose the original editor again.');
      const view=writable(item.panel),at=view.state.selection.main;
      if(!at.empty||at.head!==selection.head||view.state.doc!==source)
        throw Error('Cursor or text changed. Choose a position and paste again.');
      const pos=at.head,lead=pos&&expected.text[pos-1]!=='\n'?'\n':'';
      insertText(item.panel,expected,pos,lead+raw);
      mt('Pasted an entry at the cursor. Review it in the editor. Undo removes the entry.');
    });
  }

  function insert(item,kind){
    const cm=writable(item.panel),source=cm.state.doc,selection=cm.state.selection.main;
    const expected={path:item.ctx.path,text:source.toString()};
    wt(kind,{expected,resolvePath:relativePath,dialog:box,insert(text){
      if(target()!==item)throw Error('Choose the original editor again.');
      const pos=selection.to;
      const prefix=kind!=='file'&&pos&&expected.text[pos-1]!=='\n'?'\n':'';
      if(item.viewMode()==='view')item.hide();
      insertText(item.panel,expected,pos,prefix+text);
    },afterInsert:()=>writable(item.panel).focus()});
  }

  async function registry(){
    const identity=await account();
    const profiles=new Set();let failed=false,uid='';
    try{
      // An Org-only installation has no remote Profile service.
      if(app.hasPlugin?.('wb-notebook:interaction')!==false){
        const opt=await request('options',{});
        uid=opt.account?.user_id||'';
        for(const d of opt.destinations||[])if(d.profile)profiles.add(d.profile);
        if(opt.managed_studies){
          const result=await request('study',{epoch:opt.epoch,action:'profiles',data:{}});
          for(const name of result.profiles||[])profiles.add(name);
        }
      }
    }catch{failed=true;}
    if(failed){profiles.clear();uid='';}
    const valid=s=>typeof s==='string'&&s.trim()===s&&s.length>0&&s.length<=128&&!/[\x00-\x1f]/.test(s);
    const names=[...profiles].filter(valid).sort();
    const storage='wb-org:1:'+await digest(JSON.stringify([identity,uid]));
    let raw=localStorage.getItem(storage);
    if(raw&&raw.length>64000)throw Error('Agenda registrations exceed their local limit.');
    const data=raw===null?[]:JSON.parse(raw);
    if(!Array.isArray(data)||data.length>32||
      data.some(r=>!r||!valid(r.profile)||!valid(r.group)||orgPath(r.path)!==r.path))
      throw Error('This agenda list is not valid. Review the browser settings.');
    async function save(next){
      if(next.length>32)throw Error('Use up to 32 registered files.');
      if(identity!==await account()||localStorage.getItem(storage)!==raw)
        throw Error('Your account or registrations changed. Reopen this command.');
      const value=JSON.stringify(next);
      if(value.length>64000)throw Error('Reduce the number of registered paths.');
      localStorage.setItem(storage,value);raw=value;data.splice(0,data.length,...next);
    }
    function available(r){return names.includes(r.profile)||r.profile===local;}
    return {data,names:[...names,local],save,available,failed};
  }

  function organize(mode){
    return yt(mode,{
      path:target()?.ctx.path,local,registry,orgPath: orgPath,get,create,readOrg,visit,dialog:box,
      copy:text=>navigator.clipboard.writeText(text),paste:pasteFromClipboard,
      labels:{account:'this Jupyter account',path:'Jupyter path',editor:'Org editor',
        origin:'No Notebook text is taken.',other:'Other tabs contribute their saved edition.'}
    });
  }
  return {receive,follow,insert,paste,newFile,organize,exportDoc:item=>exportDoc(item,image,load)};
}

async function exportDoc(item,image,load) {
  const snap=await item.snapshot();
  const api=await load();
  return api.showExport({
    name:snap.name,path:snap.path,text:snap.text,dirty:item.ctx.model.dirty,
    same:()=>item.same(snap),resolvePath:relativePath,image,dialog:box,
    print(frame){frame.contentWindow.focus();frame.contentWindow.print();},
    download(filename,content,container){
      const url=URL.createObjectURL(new Blob([content],{type:'text/html;charset=utf-8'}));
      const a=h('a');a.href=url;a.download=filename;
      container.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    }
  });
}

;// ./index.js
// Optional Jupyter editor companion. Bind the real file context, including
// unsaved edits. A reader never infers a file path from a tab title or DOM.








const load=()=>__webpack_require__.e(/* import() */ 222).then(() => (__webpack_require__(222)));

async function hash(text) {
  const digest = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest),n=>n.toString(16).padStart(2,'0')).join('');
}

function binding(widget,ctx,tools,commands) {
  const backlog=[];
  let sink,automatic=true;
  const command=cmd=>{if(sink)sink(cmd);else if(backlog.length<8)backlog.push(cmd);};
  const editor=widget.content.node;
  const pane=document.createElement('aside');
  pane.className='wb-jupyter-org wb-org-reader';pane.setAttribute('aria-label','Org reading pane');pane.hidden=true;
  const text=()=>ctx.model.sharedModel.getSource().replace(/\r\n|\r/g,'\n');
  const current=()=>!widget.isDisposed && !ctx.isDisposed && /\.org$/i.test(ctx.path);
  let dispose, loading=false;
  const fit=()=>{widget.content.update();widget.update();};
  let mode='side', composing=false;
  const changed=()=>pane.dispatchEvent(new Event('pane-state'));
  const composition=ev=>{
    if(pane.contains(ev.target))return;
    composing=ev.type==='compositionstart';changed();
  };
  function layout(value) {
    mode=value;editor.dataset.orgMode=mode;
    if(mode==='view' && !pane.contains(document.activeElement))pane.querySelector('select')?.focus();
    fit();changed();
  }
  function hide() {pane.hidden=true;delete editor.dataset.orgMode;editor.classList.remove('wb-org-split');fit();changed();}
  const host={
    follow:(snap,link)=>tools.follow(item,snap,link),
    connect(fn){sink=fn;for(const cmd of backlog.splice(0))fn(cmd);return ()=>{sink=undefined;};},
    automatic(value){automatic=value;commands.notifyCommandChanged('wb-org-reader:auto');},
    async snapshot() {
      if (!current()) throw Error('Open an Org file in the Jupyter editor.');
      const path=ctx.path, buf=text();
      if (buf.length>600000 || buf.split('\n').length>14000 || buf.includes('\0'))
        throw Error('This edition exceeds the reading limit. Use the source editor.');
      const snapshot={id:'org-'+await hash(path),name:path.split('/').pop(),
        version:await hash(buf),text:buf,path};
      if (!host.same(snapshot)) throw Error('The editor changed while reading. Open the viewer again.');
      return snapshot;
    },
    same:s=>current() && s.path===ctx.path && s.text===text(),
    dirty:()=>Boolean(ctx.model.dirty),
    layout,
    visible:()=>current() && !pane.hidden && !document.hidden && !composing && !!pane.getClientRects().length,
    delay:()=>ct(text()),
    go:(s,line)=>{
      if(!host.same(s))return;
      if(mode!=='view'){
        const ed=widget.content.editor;
        if(ed?.setCursorPosition && ed.revealPosition){
          const pos={line:line-1,column:0};
          ed.setCursorPosition(pos);ed.revealPosition(pos);
        }
      }
    },
    listen(fn) {
      const signals=[ctx.model.contentChanged,ctx.model.stateChanged,ctx.pathChanged].filter(Boolean);
      for (const signal of signals) signal.connect(fn);
      pane.addEventListener('pane-state',fn);
      document.addEventListener('visibilitychange',fn);
      editor.addEventListener('compositionstart',composition,true);
      editor.addEventListener('compositionend',composition,true);
      const observer=new ResizeObserver(()=>{if(!pane.hidden)fn();});
      observer.observe(editor);
      return ()=>{for (const signal of signals) signal.disconnect(fn);
        pane.removeEventListener('pane-state',fn);
        document.removeEventListener('visibilitychange',fn);
        editor.removeEventListener('compositionstart',composition,true);
        editor.removeEventListener('compositionend',composition,true);
        observer.disconnect();
      };
    },hide
  };
  const pathChanged=()=>{if(!current())hide();};
  ctx.pathChanged.connect(pathChanged);
  widget.disposed.connect(()=>{ctx.pathChanged.disconnect(pathChanged);dispose?.();pane.remove();});
  async function show(){
    if (!current() || loading) return;
    if (!pane.hidden)return;
    loading=true;
    try {
      await ctx.ready;
      if (!current()) return;
      editor.appendChild(pane);
      pane.hidden=false;
      if (!dispose) {
        pane.textContent='Opening local reader…';
        const [view,snap]=await Promise.all([load(),host.snapshot()]);
        if(!host.same(snap))throw Error('Document changed. Close and reopen the reader.');
        if(!document.getElementById('wb-org-skin')){
          const tag=document.createElement('style');tag.id='wb-org-skin';tag.textContent=view.skin;document.head.appendChild(tag);
        }
        pane.replaceChildren();
        dispose=view.mount(pane,host,snap);
      }
      editor.classList.add('wb-org-split');layout(mode);
    } catch (e) {
      pane.replaceChildren();
      const p=document.createElement('p');p.textContent=e.message||'The reader is unavailable.';
      const close=document.createElement('button');close.textContent='Close';close.onclick=hide;
      pane.append(p,close);
    } finally {loading=false;}
  };

  const item={ctx,panel:widget,show,hide,command,same:host.same,viewMode:()=>pane.hidden?'edit':mode,
    open:()=>pane.hidden?show():hide(),isAutomatic:()=>automatic,
    keys:orgKeys(widget,current,mt),snapshot:host.snapshot};
  return item;
}

/* harmony default export */ const index = ({
  id:'wb-org-reader:preview',autoStart:true,optional:[apputils_singleton_.ICommandPalette,mainmenu_singleton_.IMainMenu,filebrowser_singleton_.IDefaultFileBrowser],
  activate(app,palette,menuBar,browser) {
    const editors=new Map();
    const tools=workspace({app,browser,target,editors,load});
    let menu,checking=false;
    const id=name=>'wb-org-reader:'+name;
    function register(panel,ctx) {
      if(!ctx||!panel.content||editors.has(panel))return;
      const item=binding(panel,ctx,tools,app.commands);
      editors.set(panel,item);
      const ready=()=>{sync();if(target()===item)tools.receive(item).catch(e=>mt(e.message));};
      ctx.ready.then(()=>requestAnimationFrame(ready)).catch(()=>{});
      panel.disposed.connect(()=>{editors.delete(panel);ctx.pathChanged.disconnect(sync);queueMicrotask(sync);});
      ctx.pathChanged.connect(sync);
    }
    function target(){
      const w=app.shell.currentWidget;
      if(w?.content?.node?.classList.contains('jp-FileEditor')&&w.context)register(w,w.context);
      const visible=[...editors.values()].filter(item=>item.panel.isVisible&&!item.panel.isDisposed);
      const entry=editors.get(w)||(!w?.context&&visible.length===1?visible[0]:undefined);
      return entry&&!entry.panel.isDisposed&&/\.org$/i.test(entry.ctx.path)?entry:undefined;
    }
    function registerCommand(name,label,run,options={}){
      const command=id(name);
      const {global=false,toggled,shortcut=''}=options;
      app.commands.addCommand(command,{label,caption:shortcut||label,
        ...(name==='new'?{icon:()=>app.commands.icon('filebrowser:create-new-file')}:{}),
        isVisible:()=>name==='new'?!!browser?.isVisible:global||!!target(),
        isEnabled:()=>name==='new'?!!browser?.isVisible:global||!!target(),
        ...(toggled?{isToggled:()=>!!toggled(target())}:{}),
        execute:async()=>{
          const item=target();
          if(!global&&!item)return;
          try{await run(item);}catch(e){mt(e.message||'This action is unavailable.');}
        }});
      palette?.addItem({command,category:global?'Workbench':'wb-org'});
    }
    registerCommand('open','Org Viewer',x=>x.open());
    registerCommand('paste','Paste entry',item=>tools.paste(item));
    registerCommand('capture','Org Capture',()=>tools.organize('capture'),{global:true});
    registerCommand('agenda','Org Agenda',()=>tools.organize('agenda'),{global:true});
    registerCommand('manage','Agenda files',()=>tools.organize('manage'),{global:true});
    registerCommand('new','wb-Org (Emacs)',()=>tools.newFile(),{global:true});
    for(const [layout,label] of Object.entries({edit:'Editor only',side:'Side by side',stack:'Stacked',view:'Viewer only'}))
      registerCommand(layout,label,async x=>{
        if(layout==='edit')x.hide();
        else {await x.show();x.command({layout});}
      },{toggled:x=>x?.viewMode()===layout});
    for(const [action,label] of Object.entries({refresh:'Refresh view',auto:'Auto refresh',agenda:'This file’s agenda'}))
      registerCommand(action==='agenda'?'file-agenda':action,label,async x=>{
        await x.show();x.command({action});
      },action==='auto'?{toggled:x=>x?.isAutomatic()}:{});
    for(const [kind,label] of Object.entries({file:'File link',figure:'Figure',python:'Python source',equation:'Equation'}))
      registerCommand(kind,'Insert '+label,x=>tools.insert(x,kind));
    registerCommand('export','Export HTML or PDF',x=>tools.exportDoc(x));
    registerCommand('keys','Org shortcuts',x=>x.keys.toggle(),{toggled:x=>x?.keys.enabled});
    const shortcuts={kill:'Ctrl+K',yank:'Ctrl+Y',mark:'Ctrl+Space',cut:'',copy:'Alt+W',local:'Tab',global:'Shift+Tab'};
    for(const [key,label] of Object.entries(editNames))
      registerCommand(key,label+(shortcuts[key]?'   '+shortcuts[key]:''),x=>{
        if(x.viewMode()==='view')x.hide();
        x.keys.action(key);
      });
    const spec={command:id('open')};
    app.contextMenu.addItem({...spec,selector:'.jp-FileEditor',rank:4});
    function sync(){
      if(checking)return;
      checking=true;
      try{
        const open=target();
        app.commands.notifyCommandChanged(id('open'));
        if(!open&&menu){menu.dispose();menu=null;}
        if(!open||!menuBar||menu)return;
        const make=(label,names)=>{
          const m=new widgets_singleton_.Menu({commands:app.commands});m.title.label=label;
          for(const name of names)m.addItem(name?{command:id(name)}:{type:'separator'});
          return m;
        };
        menu=make('wb-org',['edit','view','side','stack','','auto','refresh','']);
        menu.id='wb-org-menu';
        for(const [name,names] of [['Insert',['file','figure','python','equation']],
          ['Editing and outline',['keys','','kill','yank','mark','cut','copy','','local','global']]]){
          const sub=make(name,names);
          menu.addItem({type:'submenu',submenu:sub});
          menu.disposed.connect(()=>sub.dispose());
        }
        for(const name of ['','file-agenda','agenda','manage','capture','paste','','export'])
          menu.addItem(name?{command:id(name)}:{type:'separator'});
        menuBar.addMenu(menu,true,{rank:660});
      }finally{checking=false;}
    }
    app.docRegistry.addWidgetExtension('Editor',{
      createNew(panel,ctx) {
        register(panel,ctx);
        return {isDisposed:false,dispose(){editors.delete(panel);this.isDisposed=true;queueMicrotask(sync);}};
      }
    });
    function updateNew(){
      if(!browser?.toolbar)return;
      const dropdown=Array.from(browser.toolbar.children()).find(w=>w.hasClass('jp-DropdownMenu')&&w.menus);
      const newMenu=dropdown?.menus.find(m=>m.items.some(i=>i.command==='filebrowser:create-new-file'));
      if(newMenu&&!newMenu.items.some(i=>i.command===id('new'))){
        // Join the optional Notebook starter even when the adapters load in reverse order.
        if(!newMenu.items.some(i=>i.command==='wb-notebook:new-python') &&
           newMenu.items.at(-1)?.type!=='separator')newMenu.addItem({type:'separator'});
        newMenu.addItem({command:id('new')});
      }
    }
    app.shell.currentChanged?.connect(sync);
    app.shell.layoutModified?.connect(sync);
    app.restored.then(()=>{
      sync();updateNew();
      if(browser?.toolbar){
        const observer=new MutationObserver(updateNew);
        observer.observe(browser.toolbar.node,{childList:true,subtree:true});
        const rebuild=()=>queueMicrotask(updateNew);
        const specs=app.serviceManager.kernelspecs;
        specs?.specsChanged.connect(rebuild);
        browser.disposed.connect(()=>{observer.disconnect();specs?.specsChanged.disconnect(rebuild);});
      }
    });
  }
});


/***/ }

}]);