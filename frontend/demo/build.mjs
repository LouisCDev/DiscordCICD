// Builds the simulation into one self-contained file: docs/demo/index.html
import react from '@vitejs/plugin-react'
import { mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'

const root = fileURLToPath(new URL('.', import.meta.url))
const temp = join(root, '..', 'dist', 'demo')
const target = join(root, '..', '..', 'docs', 'demo')

await build({ configFile: false, root, base: './', plugins: [react()], build: { outDir: temp, emptyOutDir: true, modulePreload: false } })

const assets = readdirSync(join(temp, 'assets'))
const read = (ext) => readFileSync(join(temp, 'assets', assets.find((f) => f.endsWith(ext))), 'utf8')
const script = read('.js').replaceAll('</script', '<\\/script')
const html = readFileSync(join(temp, 'index.html'), 'utf8')
  .replace(/<script[^>]*src="[^"]*"[^>]*><\/script>/, '')
  .replace(/<link[^>]*rel="stylesheet"[^>]*>/, () => `<style>${read('.css')}</style>`)
  .replace('</body>', () => `<script type="module">${script}</script>\n</body>`)

mkdirSync(target, { recursive: true })
writeFileSync(join(target, 'index.html'), html)
rmSync(temp, { recursive: true, force: true })
console.log('Wrote docs/demo/index.html')
