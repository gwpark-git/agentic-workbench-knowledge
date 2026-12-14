// Notebook 7 file browser adapter. No patch to notebook:create-new and no
// startup interceptor. An existing document is never a starter candidate.
import {envelope, formatGuide, referenceGuide} from './reference.js';

const command='wb-notebook:new-python';
const org='wb-org-reader:new';
const id=()=>crypto.randomUUID().replaceAll('-','');
const two=n=>String(n).padStart(2,'0');
export function creationTime(date) {
  const offset=-date.getTimezoneOffset(), absolute=Math.abs(offset);
  return date.getFullYear()+'-'+two(date.getMonth()+1)+'-'+two(date.getDate())+
    ' '+two(date.getHours())+':'+two(date.getMinutes())+' UTC'+(offset<0?'-':'+')+
    two(Math.floor(absolute/60))+':'+two(absolute%60);
}
export function starterCells(account,date) {
  const user=account?.user_id;
  const author=typeof user==='string' && /^user-[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$/.test(user)
    ? '**User Profile** `'+user+'`'
    : 'Set a default User Profile such as `user-xxx` and connect it to fill in future notebooks.';
  const title='# Research notebook\n\n'+envelope(['**Created** '+creationTime(date)+' · '+author]);
  const markdown=source=>({id:id(),cell_type:'markdown',metadata:{},source});
  return [markdown(title),markdown(formatGuide(referenceGuide(),false)),
    {id:id(),cell_type:'code',source:'',metadata:{},execution_count:null,outputs:[]}];
}
function safeFolder(path) {
  return typeof path==='string' && (!path || path.split('/').every(part=>
    part && part!=='.' && part!=='..' && !/[\\:\u0000-\u001f]/.test(part)));
}
const source=c=>Array.isArray(c.source)?c.source.join(''):c.source;
function blank(book) {
  return book?.nbformat===4 && Array.isArray(book.cells) &&
    (!book.cells.length || (book.cells.length===1 && book.cells[0].cell_type==='code' &&
     source(book.cells[0])==='' && book.cells[0].execution_count===null &&
     !book.cells[0].outputs?.length && !Object.keys(book.cells[0].metadata||{}).length));
}
export async function makeStarter(files,folder,account,kernel) {
  if(!safeFolder(folder))throw Error('Choose a local folder in this Jupyter file browser.');
  const created=await files.newUntitled({type:'notebook',path:folder});
  const path=created?.path;
  const changed='The new notebook was not blank and writable at the expected location. Check the directory before trying again.';
  if(!safeFolder(path) || !path.endsWith('.ipynb') || path.split('/').slice(0,-1).join('/')!==folder ||
     created.type!=='notebook' || !created.last_modified || !created.created)throw Error(changed);
  const read=()=>files.get(path,{type:'notebook',format:'json',content:true});
  const fresh=await read();
  if(fresh.path!==path || fresh.type!=='notebook' || fresh.writable!==true ||
     fresh.created!==created.created || fresh.last_modified!==created.last_modified ||
     !blank(fresh.content))throw Error(changed);
  const book=fresh.content;
  const date=new Date(created.created);
  const cells=starterCells(account,Number.isFinite(date.getTime())?date:new Date());
  const kernelspec={name:kernel,display_name:'Python 3',language:'python'};
  const content={...book,nbformat_minor:Math.max(book.nbformat_minor||0,5),
    metadata:{...book.metadata,kernelspec},cells};
  const receipt=await files.save(path,{type:'notebook',format:'json',content});
  const after=await read(), saved=after.content?.cells;
  if(receipt.path!==path || after.path!==path || after.content?.metadata?.kernelspec?.name!==kernel ||
     !Array.isArray(saved) || saved.length!==cells.length || cells.some((c,i)=>
       saved[i].id!==c.id || saved[i].cell_type!==c.cell_type || source(saved[i])!==c.source) ||
       saved[2].execution_count!==null || saved[2].outputs?.length)
    throw Error('Could not verify the saved starter. Inspect the new notebook in Jupyter.');
  return path;
}
export function addStarter(menu) {
  if(!menu || menu.items.some(item=>item.command===command))return;
  const peer=menu.items.findIndex(item=>item.command===org);
  if(peer>=0)menu.insertItem(peer,{command});
  else {
    if(menu.items.at(-1)?.type!=='separator')menu.addItem({type:'separator'});
    menu.addItem({command});
  }
}
function notice(text,error=false) {
  const n=document.createElement('div');
  n.className='wb-starter-status';
  n.setAttribute('role',error?'alert':'status');
  n.style.cssText='position:fixed;bottom:1.5rem;left:1.5rem;max-width:min(36rem,82vw);padding:14px 18px;'+
    'font:14px/1.5 system-ui;color:white;background:'+(error?'#752f22':'#164b48')+
    ';border-radius:8px;box-shadow:0 6px 24px #162c3c33;z-index:19999;overflow-wrap:anywhere';
  n.textContent=text;document.body.append(n);setTimeout(()=>n.remove(),error?14000:8000);
}
async function accountFor(options) {
  let timer;
  try {
    const result=await Promise.race([options(),new Promise(resolve=>{timer=setTimeout(resolve,3500);})]);
    return result?.account;
  } catch {return null;} finally {clearTimeout(timer);}
}
export function registerStarter(app,browser,options,baseUrl) {
  if(!browser?.toolbar || !globalThis.crypto?.randomUUID)return;
  const manager=app.serviceManager, specs=manager.kernelspecs;
  const python=()=>specs?.specs?.kernelspecs?.python3?.language?.toLowerCase()==='python';
  let busy=false;
  app.commands.addCommand(command,{
    icon:()=>app.commands.icon('notebook:create-new',{kernelName:'python3',isLauncher:true}),
    label:'wb-python 3',caption:'New Python 3 notebook with a dated heading and wb-? guide',
    isVisible:()=>!!browser.isVisible && python(),isEnabled:()=>!busy && browser.isVisible && python(),
    execute:async()=>{
      if(busy || !browser.isVisible || !python())return;
      busy=true;
      try {
        const folder=browser.model.path, account=await accountFor(options);
        if(browser.isDisposed || !browser.isVisible || browser.model.path!==folder || !python())
          throw Error('The active folder or kernel changed. Choose New again.');
        const path=await makeStarter(manager.contents,folder,account,'python3');
        await browser.model.refresh();
        notice('Created '+path+'. If no tab opened, open it in this folder.');
        if(app.name==='JupyterLab')await app.commands.execute('docmanager:open',{path,factory:'Notebook',kernel:{name:'python3'}});
        else {
          const url=new URL(baseUrl.replace(/\/$/,'')+'/notebooks/'+path.split('/').map(encodeURIComponent).join('/'),location.href);
          if(url.origin!==location.origin)throw Error('Open the notebook from this Jupyter server.');
          window.open(url.href,'_blank','noopener,noreferrer');
        }
      } catch(e) {notice('wb-python 3 · '+(e.message||'Check the file browser before retrying.'),true);}
      finally {busy=false;}
    }
  });
  function update() {
    if(browser.isDisposed || !python())return;
    const dropdown=Array.from(browser.toolbar.children()).find(w=>w.hasClass('jp-DropdownMenu')&&w.menus);
    addStarter(dropdown?.menus.find(m=>m.items.some(i=>i.command==='filebrowser:create-new-file')));
  }
  app.restored.then(()=>{
    if(browser.isDisposed)return;
    const rebuild=()=>queueMicrotask(update);
    const observer=new MutationObserver(update);
    observer.observe(browser.toolbar.node,{childList:true,subtree:true});
    specs?.specsChanged.connect(rebuild);
    browser.disposed.connect(()=>{observer.disconnect();specs?.specsChanged.disconnect(rebuild);});
    update();
  });
}
