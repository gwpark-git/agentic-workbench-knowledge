// Build the prebuilt Jupyter module federation container using host singletons.
const webpack = require('webpack');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(__dirname, '../labextension');
const name = 'wb-notebook';
const shared = {};
for (const dependency of ['@lumino/widgets', '@jupyterlab/services', '@jupyterlab/notebook', '@jupyterlab/filebrowser', '@jupyterlab/apputils']) {
  shared[dependency] = { singleton: true, import: false, requiredVersion: false };
}
const config = {
  mode: 'production', context: __dirname, entry: {}, devtool: false,
  output: { path: path.join(out, 'static'), clean: true, publicPath: 'auto',
    filename: '[name].[contenthash:12].js', chunkFilename: '[name].[contenthash:12].js',
    uniqueName: name },
  optimization: { minimize: false },
  plugins: [new webpack.container.ModuleFederationPlugin({
    name, library: { type: 'var', name: ['_JUPYTERLAB', name] },
    filename: 'remoteEntry.[contenthash:12].js', exposes: { './extension': './index.js' }, shared
  })]
};
webpack(config, (err, stats) => {
  if (err || stats.hasErrors()) {
    console.error(err || stats.toString({ all: false, errors: true })); process.exitCode = 1; return;
  }
  const entry = fs.readdirSync(config.output.path).find(n => n.startsWith('remoteEntry.'));
  const sourcePackage = require('./package.json');
  const pkg = { name, version: sourcePackage.version, license: 'MIT',
    description: 'Workbench actions in Jupyter Notebook 7',
    jupyterlab: { ...sourcePackage.jupyterlab, _build: { load: 'static/' + entry, extension: './extension' } } };
  // JupyterLab Server reads each federated plugin's schema and version here.
  const schemas = path.join(out, 'schemas', name);
  fs.mkdirSync(schemas, { recursive: true });
  fs.copyFileSync(path.join(__dirname, sourcePackage.jupyterlab.schemaDir, 'interaction.json'), path.join(schemas, 'interaction.json'));
  fs.copyFileSync(path.join(__dirname, 'package.json'), path.join(schemas, 'package.json.orig'));
  const webpackRoot = path.dirname(require.resolve('webpack/package.json'));
  fs.copyFileSync(path.join(webpackRoot, 'LICENSE'), path.join(out, 'LICENSE-webpack.txt'));
  fs.writeFileSync(path.join(out, 'package.json'), JSON.stringify(pkg, null, 2) + '\n');
});
