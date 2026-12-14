import {test} from 'node:test';
import assert from 'node:assert/strict';
import * as api from '@wb/research-ui';
import {locate,snippet} from '@wb/research-ui/org-tools';
import {plan,printHTML} from '@wb/research-ui/org-export';
import {relativePath,orgPath,targetFor} from './tools';

test('Links remain relative to an authorized Jupyter root and a unique target',()=>{
  assert.equal(relativePath('folder/a.org','../figures/a%20b.png'),'figures/a b.png');
  for(const bad of ['../other.org','%2e%2e/file.org','https://invalid','~/.doc','foo/.hidden','/x','file://x','a%00.org','ftp:x'])
    assert.throws(()=>relativePath('a.org',bad));
  assert.throws(()=>orgPath('a.py'));assert.throws(()=>orgPath('x/../a.org'));
  assert.deepEqual(targetFor('doc/start.org','file:another.org::#target'),{path:'doc/another.org',anchor:'#target'});
  const org=api.parseOrg('* A\n:PROPERTIES:\n:ID: exact\n:END:\n* B\n* B\n#+name: eq-sample\n\\[\nx\n\\]');
  assert.equal(locate(org,'id:exact'),1);assert.equal(locate(org,'eq-sample'),7);
  assert.throws(()=>locate(org,'*B'));assert.throws(()=>locate(org,'#unknown'));
});


test('The Jupyter path policy also controls shared snippets and exported assets',()=>{
  const values={path:'../private.png',title:'Result',body:''};
  assert.throws(()=>snippet('figure',values,'','doc.org',relativePath));
  const figure=snippet('figure',{...values,path:'fig/a.png'},'','notes/start.org',relativePath);
  const reading=plan(figure+'\n[[file:../../unavailable.png]]','notes/start.org',relativePath);
  assert.deepEqual(reading.files,['notes/fig/a.png']);
  assert(!printHTML(reading,{title:'Demo'}).html.includes('unavailable.png'));
});
