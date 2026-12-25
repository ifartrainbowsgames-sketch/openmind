/** Writes .dev.vars with fresh random secrets for this computer only. Adds what is missing and never changes what is there. */
import { createHash, randomBytes } from 'node:crypto'
import { appendFileSync, existsSync, readFileSync } from 'node:fs'

const file = new URL('../.dev.vars', import.meta.url)
const secret = () => randomBytes(32).toString('hex')
const token = secret()
const entries = {
  SPRIGLET_MASTER_KEY: [`SPRIGLET_MASTER_KEY=${secret()}`],
  SPRIGLET_OPERATORS: [
    `SPRIGLET_OPERATORS=local:${createHash('sha256').update(token).digest('hex')}`,
    '# Read by scripts/smoke.mjs. The Worker never sees it.',
    `SPRIGLET_OPERATOR_TOKEN=${token}`,
  ],
  SPRIGLET_BLANK_KEYS: [`SPRIGLET_BLANK_KEYS=${secret()}`],
}
const current = existsSync(file) ? readFileSync(file, 'utf8') : ''
const missing = Object.keys(entries).filter((name) => !new RegExp(`^${name}=`, 'm').test(current))
if (missing.length > 0) {
  const gap = current === '' || current.endsWith('\n') ? '' : '\n'
  appendFileSync(file, `${gap}${missing.flatMap((name) => entries[name]).join('\n')}\n`)
}
console.log(missing.length > 0 ? `Added to .dev.vars: ${missing.join(', ')}` : '.dev.vars is complete; left as it is')
