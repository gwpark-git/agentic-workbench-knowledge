// This adapter is for the host CodeMirror 6 instance. No global bindings.
import {codeFolding,foldState,foldedRanges,foldEffect,unfoldEffect} from '@codemirror/language';
import {StateEffect} from '@codemirror/state';
import {foldPlan} from './outline.mjs';

export const editNames={
  kill:'Kill line', yank:'Yank', mark:'Set or cancel mark', cut:'Kill region',
  copy:'Copy region to kill buffer', local:'Cycle heading', global:'Cycle whole outline'
};
export function mountedView(panel){
  const view=panel.content.editor?.editor;
  if(!view?.state?.doc || !view.dispatch)throw Error('This command needs a CodeMirror 6 text editor.');
  return view;
}
export function writable(panel){
  const cm=mountedView(panel);
  if(panel.isDisposed||panel.context.isDisposed||panel.context.contentsModel?.writable!==true||
     !/\.org$/i.test(panel.context.path)||cm.state.readOnly||!cm.contentDOM.isContentEditable)
    throw Error('Open a writable Org file in the Jupyter editor.');
  if(cm.state.selection.ranges.length!==1)throw Error('Use one cursor for this action.');
  return cm;
}
export function insertText(panel,expected,offset,text){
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
  foldedRanges(view.state).between(0,doc.length,(from,to)=>{folds.push({from,to});});
  const {before,next,label}=foldPlan(doc.toString(),at.number,whole,folds);
  const effects=before.map(r=>unfoldEffect.of(r));
  if(!view.state.field(foldState,false))effects.unshift(StateEffect.appendConfig.of(codeFolding()));
  effects.push(...next.map(r=>foldEffect.of(r)));
  const head=view.state.selection.main.head;
  const covered=next.find(r=>head>r.from&&head<=r.to);
  view.dispatch({effects,...(covered?{selection:{anchor:covered.from}}:{})});
  return label;
}

export function orgKeys(panel,isOrg,notify){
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
