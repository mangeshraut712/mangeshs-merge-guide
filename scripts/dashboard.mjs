// Manual publication of the same data the browser validates on refresh.
import {writeFile, rename} from 'node:fs/promises'
import {dateKey, readReport} from '../docs/analytics/metrics.js'

const yesterday = dateKey(Date.now() - 86400000)
const end = process.argv[2] ?? yesterday
if (!/^\d{4}-\d\d-\d\d$/.test(end) || dateKey(Date.parse(end)) !== end || end > yesterday) {
  throw new Error('Expected a completed UTC date in YYYY-MM-DD format')
}
const {snapshot} = await readReport(end, async url => {
  const response = await fetch(url, {signal:AbortSignal.timeout(20000)})
  if (response.status === 404) return null
  if (!response.ok) throw new Error('npm returned ' + response.status)
  const {package:name, start, end, downloads} = await response.json()
  const counts = Array.isArray(downloads) ? downloads.map(({day, downloads}) => ({day, downloads})) : downloads
  return {package:name, start, end, downloads:counts}
})
const file = new URL('../docs/analytics/downloads.json', import.meta.url)
const temp = new URL(file.href + '.tmp')
await writeFile(temp, JSON.stringify(snapshot,null,2) + '\n')
await rename(temp,file)
console.log('Updated public downloads through', end)
