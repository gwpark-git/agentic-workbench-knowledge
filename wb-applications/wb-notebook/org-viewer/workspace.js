import {ServerConnection} from '@jupyterlab/services';
import {parseOrg,starter,locate,
  box as dialog,showInsert,showOrganizer,pasteEntry,notice,el,button,row,note} from './outline.mjs';
import {orgPath,relativePath,targetFor} from './tools';
import {insertText,writable} from './editing';
export {notice};
const box=(title,subtitle)=>dialog(title,subtitle,'wb-jupyter-org-dialog');

const settings=ServerConnection.makeSettings();
const base=settings.baseUrl.replace(/\/$/,'');
export async function digest(text){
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
  const r=await ServerConnection.makeRequest(base+'/wb-jupyter/'+op,{method:'POST',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(body)},settings);
  if(!r.ok)throw Error('Profile lookup is unavailable.');
  return r.json();
}

export function workspace({app,browser,target,editors,load}) {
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
      const review=el('pre',addition);
      review.setAttribute('data-filled','');
      const direct=clean();
      const guidance=el('p',direct?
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
          notice('Added to '+path+'. Choose File → Save in Jupyter. Undo removes the entry.');return;
        }
        // A native modal would make Jupyter's own save conflict dialog inert.
        // Transfer control back to the editor before requesting the save.
        q.close();notice('Saving '+path+'…');
        const matches=()=>ready()&&checkText(editor.ctx.model.sharedModel.getSource())===expected;
        try{
          if(!matches())throw Error();
          await editor.ctx.save();
          if(!matches()||editor.ctx.model.dirty||checkText((await get(path,'text')).content)!==expected||
              !matches()||editor.ctx.model.dirty)throw Error();
          notice('Saved entry in '+path+'.');
        }catch{
          // Keep the entry available even when Jupyter reverts a conflicting
          // edit. Do not issue another write or obstruct Jupyter's own dialog.
          const warning=el('aside','','wb-org-unsaved');
          warning.setAttribute('role','alert');
          warning.style.cssText='position:fixed;bottom:20px;right:16px;z-index:980;max-width:min(420px,90vw);border:1px solid #bb8454;border-radius:8px;background:#fffcf4;color:#433623;padding:16px;font:14px/1.5 system-ui;overflow-wrap:anywhere';
          const status=el('p','Saving could not be confirmed for '+path+'. Check the editor and saved file before retrying. If the entry is in the editor use File → Save. Do not append it twice.');
          const retry=button('Copy entry',async()=>{
            try{await navigator.clipboard.writeText(addition);retry.textContent='Copied';}
            catch{review.tabIndex=0;review.style.cssText='max-height:23vh;overflow:auto;white-space:pre-wrap';warning.append(review);review.focus();}
          });
          warning.append(status,retry,button('Dismiss',()=>warning.remove()));
          document.body.append(warning);document.getElementById('wb-org-notice')?.remove();
        }
      };
      const actions=row(...(direct?[q.action('Append and save',()=>add(true),true)]:[]),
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
    const expire=setTimeout(()=>{channel.close();notice('This request expired. Return to the original page.');},45000);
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
        }catch(e){channel.postMessage({accepted:false,account:who,changed:note(e).includes('changed')});notice(note(e));}
        finally{channel.close();}
      };
      channel.postMessage({ready:path,account:who});
    }catch(e){clearTimeout(expire);channel.close();notice(note(e));}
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
    const expire=setTimeout(()=>{stop();(q?.say||notice)('The target did not respond. Allow this Jupyter tab to open or use Copy.');},45000);
    channel.onmessage=({data})=>{
      if(finished||data?.account!==who)return;
      if(sent){
        if(typeof data.accepted!=='boolean')return;
        stop();
        if(!data.accepted)(q?.say||notice)(data.changed?'The target changed. Review it again.':'The target editor could not open. Check the destination and try again.',true);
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
    (q?.say||notice)('Opening '+path+'. Allow the new Jupyter tab if prompted.');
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
    const content=starter('Research notes');
    const receipt=await files.save(path,{type:'file',format:'text',content});
    if(receipt.path!==path||(await get(path,'text')).content!==content)
      throw Error('Check the new Org document in Jupyter before continuing.');
    await browser?.model.refresh();return path;
  }
  async function newFile(){
    const folder=browser?.model.path;
    if(typeof folder!=='string')throw Error('Use New in the Jupyter file browser.');
    const path=await create(folder);
    notice('Created '+path+'. Open it from the file browser if a new tab was blocked.');
    if(app.name==='JupyterLab')await app.commands.execute('docmanager:open',{path,factory:'Editor'});
    else window.open(directURL(path).href,'_blank','noopener,noreferrer');
  }

  async function follow(editor,snap,raw){
    try{
      if(!editor.same(snap))throw Error('The source changed. Refresh first.');
      const {path,anchor}=targetFor(editor.ctx.path,raw);
      if(path===editor.ctx.path){
        const line=locate(parseOrg(snap.text),anchor);
        editor.command({jump:line,version:snap.version});
        return;
      }
      if(/\.org$/i.test(path)){
        const other=await readOrg(path);
        if(!editor.same(snap))throw Error('The source changed. Refresh first.');
        return await visit({path,line:anchor?locate(parseOrg(other.text),anchor):undefined,version:other.version});
      }
      if(anchor)throw Error('Use a heading or line target in an Org document.');
      if(/\.(png|jpe?g|webp)$/i.test(path)){
        const url=await image(path);
        if(!editor.same(snap))throw Error('The source changed. Refresh first.');
        const q=box('Figure',path),img=el('img');img.alt=path.split('/').pop();img.src=url;q.body.append(img);return;
      }
      await get(path);
      if(!editor.same(snap))throw Error('The source changed. Refresh first.');
      const q=box('Open linked file',path);
      if(/\.(md|txt|py|json|tex|qmd|csv|tsv|log|html|js|css|ipynb)$/i.test(path)){
        const link=el('a','Open as text');link.target='_blank';link.rel='noopener noreferrer';
        link.href=directURL(path).href;q.body.append(link);
      }else q.say('Use the Jupyter file browser for this file type. Nothing has run.');
    }catch(e){notice(note(e));}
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
      const canvas=el('canvas');canvas.width=bitmap.width;canvas.height=bitmap.height;
      canvas.getContext('2d').drawImage(bitmap,0,0);
      return canvas.toDataURL('image/png');
    } finally {bitmap.close();}
  }
  const pasteFromClipboard=apply=>pasteEntry(apply,{dialog:box,read:()=>navigator.clipboard.readText()});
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
      notice('Pasted an entry at the cursor. Review it in the editor. Undo removes the entry.');
    });
  }

  function insert(item,kind){
    const cm=writable(item.panel),source=cm.state.doc,selection=cm.state.selection.main;
    const expected={path:item.ctx.path,text:source.toString()};
    showInsert(kind,{expected,resolvePath:relativePath,dialog:box,insert(text){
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
    return showOrganizer(mode,{
      path:target()?.ctx.path,local,registry,orgPath,get,create,readOrg,visit,dialog:box,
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
      const a=el('a');a.href=url;a.download=filename;
      container.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    }
  });
}
