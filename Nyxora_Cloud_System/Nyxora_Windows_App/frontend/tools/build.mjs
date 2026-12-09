import { build } from 'esbuild';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const root = fileURLToPath(new URL('../', import.meta.url));
const output = path.resolve(root, '../web');
await mkdir(output, { recursive: true });
const result = await build({
  entryPoints: [path.join(root, 'src/main.jsx')],
  outfile: path.join(output, 'app.js'),
  bundle: true,
  format: 'iife',
  platform: 'browser',
  target: ['es2020'],
  minify: true,
  sourcemap: false,
  define: { 'process.env.NODE_ENV': '"production"' },
  legalComments: 'eof',
  metafile: true,
  logLevel: 'info',
});
await build({
  entryPoints: [path.join(root, 'src/style.css')],
  outfile: path.join(output, 'style.css'),
  bundle: true,
  minify: true,
  target: ['chrome100', 'edge100'],
  logLevel: 'info',
});
await copyFile(path.join(root, 'index.html'), path.join(output, 'index.html'));
await copyFile(path.join(root, 'logo.svg'), path.join(output, 'logo.svg'));
const pkg = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
const inputs = Object.keys(result.metafile.inputs);
if (!inputs.some(name => name.includes('@react-three/fiber'))) throw new Error('React Three Fiber is missing from the bundle.');
if (Object.values(result.metafile.outputs).some(file => file.imports.length)) throw new Error('The dashboard must have a self-contained bundle.');
await writeFile(path.join(root, 'BUILD_INFO.json'), JSON.stringify({
  framework: 'React Three Fiber',
  dependencies: pkg.dependencies,
  output: ['web/index.html', 'web/app.js', 'web/style.css', 'web/logo.svg'],
  bundledModules: inputs.length,
  externalRuntimeImports: 0,
  backendChanges: false,
}, null, 2) + '\n');
console.log('Ready: all UI assets are local. Existing Python launchers remain unchanged.');
