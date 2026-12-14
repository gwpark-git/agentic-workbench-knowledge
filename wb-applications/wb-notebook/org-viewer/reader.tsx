// Jupyter grants clipboard and file transfers only after the corresponding reader action.
import React from 'react';
import {createRoot} from 'react-dom/client';
import {OrgReader, type OrgReaderHost, type Snapshot} from '@wb/research-ui/org-reader';
import '@wb/research-ui/styles.css';
import '@wb/research-ui/org-reader.css';
import './style.css';
export {showExport} from '@wb/research-ui/org-print';

export function mount(node:HTMLElement,editor:OrgReaderHost,initial:Snapshot) {
  const host:OrgReaderHost={...editor,editorName:'Jupyter',quoteLabel:'Copy for Notebook',
    copy:text=>navigator.clipboard.writeText(text),
    readNotes:file=>file.text(),
    downloadNotes(json){
      const url=URL.createObjectURL(new Blob([json],{type:'application/json'}));
      const link=document.createElement('a'); link.href=url;link.download='passage-notes.json';link.click();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
    }};
  const root=createRoot(node);
  root.render(<OrgReader host={host} initial={initial}/>);
  return ()=>root.unmount();
}
