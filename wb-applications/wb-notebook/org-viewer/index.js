// Optional Jupyter editor companion. Bind the real file context, including
// unsaved edits. A reader never infers a file path from a tab title or DOM.
import {ICommandPalette} from '@jupyterlab/apputils';
import {IMainMenu} from '@jupyterlab/mainmenu';
import {IDefaultFileBrowser} from '@jupyterlab/filebrowser';
import {Menu} from '@lumino/widgets';
import {editNames,orgKeys} from './editing';
import {notice,workspace} from './workspace';
import {refreshDelay} from './outline.mjs';

const load=()=>import('./view.mjs');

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
    delay:()=>refreshDelay(text()),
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
    keys:orgKeys(widget,current,notice),snapshot:host.snapshot};
  return item;
}

export default {
  id:'wb-org-reader:preview',autoStart:true,optional:[ICommandPalette,IMainMenu,IDefaultFileBrowser],
  activate(app,palette,menuBar,browser) {
    const editors=new Map();
    const tools=workspace({app,browser,target,editors,load});
    let menu,checking=false;
    const id=name=>'wb-org-reader:'+name;
    function register(panel,ctx) {
      if(!ctx||!panel.content||editors.has(panel))return;
      const item=binding(panel,ctx,tools,app.commands);
      editors.set(panel,item);
      const ready=()=>{sync();if(target()===item)tools.receive(item).catch(e=>notice(e.message));};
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
          try{await run(item);}catch(e){notice(e.message||'This action is unavailable.');}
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
          const m=new Menu({commands:app.commands});m.title.label=label;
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
};
