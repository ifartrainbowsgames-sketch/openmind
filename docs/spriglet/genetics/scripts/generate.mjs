// Writes every generated file. With --check, compares them instead and writes nothing.
import { readFileSync, writeFileSync } from 'node:fs'
import { generatedFiles } from '../src/report.mjs'

const check = process.argv.includes('--check')
const stale = []
for (const [path, content] of Object.entries(await generatedFiles())) {
  const url = new URL(`../${path}`, import.meta.url)
  if (!check) {
    writeFileSync(url, content)
    console.log(`wrote ${path}`)
  } else if (readFileSync(url, 'utf8').replaceAll('\r\n', '\n') !== content) {
    stale.push(path)
  }
}
if (stale.length > 0) {
  console.error(`Out of date: ${stale.join(', ')}. Run "npm run generate".`)
  process.exitCode = 1
} else if (check) {
  console.log('All generated files are up to date.')
}
