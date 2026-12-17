import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {change, daysEnding, readWindow, totals, validate} from '../docs/analytics/metrics.js'

const snapshot = JSON.parse(readFileSync(new URL('../docs/analytics/downloads.json', import.meta.url)))
const dates = daysEnding(snapshot[0][0].end)

test('snapshot agrees with both fixed-date npm totals and uses UTC days', () => {
  const rows = validate(dates, snapshot)
  assert.deepEqual(totals(rows), snapshot.map(pair => pair[1].downloads))
  assert.equal(daysEnding('2024-03-01').at(-2),'2024-02-29')
  assert.equal(change(0,0),'0%')
  assert.equal(change(0,8),'No baseline')
  assert.equal(change(8,4),'-50%')
  assert.equal(change(51,496),'+873%')
})

test('rejects wrong dates, unknown packages, missing days, invalid counts and stale totals', () => {
  for (const mutate of [
    pair => { pair[0].downloads[0].day = dates[1] },
    pair => { pair[1].package = 'another-package' },
    pair => { pair[0].downloads.pop() },
    pair => { pair[0].downloads[1].downloads = -1 },
    pair => { pair[1].downloads++ },
    pair => { pair[0].end = dates[1] },
  ]) {
    const copy = structuredClone(snapshot)
    mutate(copy[1])
    assert.throws(() => validate(dates, copy))
  }
})

test('refresh checks both sources for both skills over the same dates', async () => {
  const requests = []
  const rows = await readWindow(dates.at(-1), async url => {
    requests.push(url)
    assert.ok(url.startsWith('https://api.npmjs.org/downloads/'))
    assert.ok(url.includes(dates[0] + ':' + dates.at(-1)))
    return snapshot[url.endsWith('/merge-guide') ? 0 : 1][url.includes('/point/') ? 1 : 0]
  })
  assert.equal(new Set(requests).size,4)
  assert.equal(rows.length,35)
  await assert.rejects(readWindow(dates.at(-1), async () => { throw Error('Offline') }))
})
