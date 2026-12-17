// Manual publication of the same data the browser validates on refresh.
import {writeFile, rename} from 'node:fs/promises'
import {dateKey, readWindow, daysEnding, packages, source} from '../docs/analytics/metrics.js'

const yesterday = dateKey(Date.now() - 86400000)
const end = process.argv[2] ?? yesterday
if (!/^\d{4}-\d\d-\d\d$/.test(end) || dateKey(Date.parse(end)) !== end || end > yesterday) {
  throw new Error('Expected a completed UTC date in YYYY-MM-DD format')
}
const received = new Map()
await readWindow(end, async url => {
  const response = await fetch(url, {signal:AbortSignal.timeout(20000)})
  if (response.status === 404) return null
  if (!response.ok) throw new Error('npm returned ' + response.status)
  const {package:name, start, end, downloads} = await response.json()
  const counts = Array.isArray(downloads) ? downloads.map(({day, downloads}) => ({day, downloads})) : downloads
  const result = {package:name, start, end, downloads:counts}
  received.set(url, result)
  return result
})
const dates = daysEnding(end)
const snapshot = packages.map(name => ['range','point'].map(kind => received.get(source(name,dates,kind)) ?? null))
const file = new URL('../docs/analytics/downloads.json', import.meta.url)
const temp = new URL(file.href + '.tmp')
await writeFile(temp, JSON.stringify(snapshot,null,2) + '\n')
await rename(temp,file)
console.log('Updated public downloads through', end)
