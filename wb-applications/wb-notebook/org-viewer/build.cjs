// Run from a detached copy. Webpack comes from the existing pinned Notebook build.
const fs=require('node:fs'), path=require('node:path');
const esbuild=require('esbuild'), webpack=require('webpack'), pkg=require('./package.json');
const {name,version,license,description}=pkg;
if(!fs.readFileSync('pyproject.toml','utf8').includes('version = "'+version+'"'))
  throw Error('Match the Python and frontend versions.');
if (require('webpack/package.json').version!=='5.110.3') throw Error('Use the pinned Notebook frontend Webpack.');
if (!fs.existsSync('research-ui/src/org-workspace/OrgReader.tsx')) throw Error('Copy the research-ui source beside the build input.');
if(require('./research-ui/package.json').version!=='0.2.0')throw Error('Use @wb/research-ui 0.2.0.');
// Text editing, capture and agenda actions work without loading the
// React and math bundle on demand for the reading and export commands.
const textOnly=esbuild.buildSync({stdin:{resolveDir:__dirname,contents:
  'export * from "@wb/research-ui/org-tools"; export * from "@wb/research-ui/org-dialogs";'},
  bundle:true,format:'esm',target:'es2022',metafile:true,
  minify:true,legalComments:'inline',outfile:'outline.mjs'});
if(Object.keys(textOnly.metafile.inputs).some(path=>path.includes('node_modules/')||path.endsWith('.tsx')))
  throw Error('Text commands must not preload a rendering library.');
const build=esbuild.buildSync({entryPoints:['reader.tsx'],bundle:true,format:'esm',target:'es2022',
  jsx:'automatic',minify:true,legalComments:'inline',write:false,metafile:true,
  define:{'process.env.NODE_ENV':'"production"'},outfile:'view.js'});
fs.writeFileSync('bundle.json',JSON.stringify(build.metafile,null,2));
const style=build.outputFiles.find(f=>f.path.endsWith('.css')).text.replaceAll(':root{','.wb-jupyter-org{');
fs.writeFileSync('view.mjs',build.outputFiles.find(f=>f.path.endsWith('.js')).text+'\nexport const skin='+JSON.stringify(style)+';\n');
const out=path.resolve('labextension'), dir=path.join(out,'static');
const plugin=new webpack.container.ModuleFederationPlugin({
  name,library:{type:'var',name:['_JUPYTERLAB',name]},
  filename:'remoteEntry.[contenthash:12].js',exposes:{'./extension':'./index.js'},
  shared:Object.fromEntries(['@jupyterlab/apputils','@jupyterlab/services','@jupyterlab/filebrowser',
    '@jupyterlab/mainmenu','@lumino/widgets','@codemirror/language','@codemirror/state']
    .map(name=>[name,{singleton:true,import:false,requiredVersion:false}]))
});
webpack({mode:'production',context:__dirname,entry:{},devtool:false,
  output:{path:dir,publicPath:'auto',clean:true,uniqueName:name,chunkFilename:'[name].[contenthash:12].js'},
  optimization:{minimize:false},plugins:[plugin]},(error,stats)=>{
    if (error || stats.hasErrors()) throw error||Error(stats.toString({all:false,errors:true}));
    const entry=fs.readdirSync(dir).find(n=>n.startsWith('remoteEntry.'));
    const schemas=path.join(out,'schemas',name);fs.mkdirSync(schemas,{recursive:true});
    fs.copyFileSync('schema/preview.json',path.join(schemas,'preview.json'));
    fs.copyFileSync('package.json',path.join(schemas,'package.json.orig'));
    const ext={name,version,description,license,jupyterlab:{...pkg.jupyterlab,_build:{load:'static/'+entry,extension:'./extension'}}};
    fs.writeFileSync(path.join(out,'package.json'),JSON.stringify(ext,null,2)+'\n');
    const install={packageManager:'python',packageName:name,uninstallInstructions:'Remove wb-org-reader from the Jupyter server environment and restart the server.'};
    fs.writeFileSync(path.join(out,'install.json'),JSON.stringify(install,null,2)+'\n');
    const included = [...new Set(Object.keys(build.metafile.inputs).filter(k=>k.startsWith('node_modules/')).map(k=>k.split('/')[1]))].sort();
    const licenses=['LICENSE','research-ui/LICENSE','research-ui/NOTICE.md'];
    for(const id of [...included,'webpack']){
      const root=path.dirname(require.resolve(id+'/package.json'));
      const notice=fs.readdirSync(root).filter(n=>/^(?:license|notice)(?:\.[a-z]+)?$/i.test(n));
      if(!notice.length)throw Error('Missing notice for '+id);
      for(const file of notice)licenses.push(path.join(root,file));
      console.log(id,JSON.parse(fs.readFileSync(path.join(root,'package.json'))).version);
    }
    const notices=licenses.map(file=>path.basename(path.dirname(file))+'/'+path.basename(file)+'\n'+fs.readFileSync(file,'utf8'));
    fs.writeFileSync(path.join(out,'NOTICES.txt'),notices.join('\n\n'));
    console.log('entry',entry);
  });
