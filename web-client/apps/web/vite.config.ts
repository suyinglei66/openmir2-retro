import { defineConfig } from 'vite';
import { realpathSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// Windows目录联接与实际中文目录必须使用同一个根路径，否则HTML输出会越过构建目录。
const webRoot = realpathSync(fileURLToPath(new URL('.', import.meta.url)));
const pages = ['index', 'actors', 'play', 'perf', 'ui-calibration', 'resources'];

export default defineConfig({
  root: webRoot,
  publicDir: resolve(webRoot, '../../assets/web'),
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: { '/ws': { target: 'ws://127.0.0.1:18800', ws: true } },
  },
  build: {
    outDir: resolve(webRoot, '../../dist/web'),
    emptyOutDir: true,
    rollupOptions: {
      input: Object.fromEntries(pages.map(page => [page, resolve(webRoot, `${page}.html`)])),
    },
  },
});
