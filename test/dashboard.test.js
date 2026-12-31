import {test} from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {delayUntilCheck, restoreReport} from '../docs/analytics/refresh.js'
import {checkUpdate, change, completeReport, daysEnding, packages, readReport, totals, validate} from '../docs/analytics/metrics.js'

const snapshot = JSON.parse(readFileSync(new URL('../docs/analytics/downloads.json', import.meta.url)))
const dates = daysEnding(snapshot[0][0].end)

test('snapshot agrees with available fixed-date npm totals and uses UTC days', () => {
  const rows = validate(dates, snapshot)
  assert.deepEqual(totals(rows), snapshot.map(pair => pair[1]?.downloads ?? null))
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

test('refresh checks both sources for all three skills over the same dates', async () => {
  const requests = []
  const pauses = []
  const {rows} = await readReport(dates.at(-1), async url => {
    requests.push(url)
    assert.ok(url.startsWith('https://api.npmjs.org/downloads/'))
    assert.ok(url.includes(dates[0] + ':' + dates.at(-1)))
    return snapshot[packages.findIndex(name => url.endsWith(name))][url.includes('/point/') ? 1 : 0]
  }, () => pauses.push(requests.length))
  assert.deepEqual(pauses, [2, 4])
  assert.equal(new Set(requests).size,6)
  assert.equal(rows.length,35)
  await assert.rejects(readReport(dates.at(-1), async () => { throw Error('Offline') }))
})

test('a missing package, an inconsistent cache or a future report cannot replace verified counts', async () => {
  const checkedAt = Date.parse(dates.at(-1)) + 86400000
  const rows = completeReport(snapshot, dates.at(-1))
  assert.deepEqual(restoreReport({snapshot, checkedAt}, checkedAt).rows, rows)
  assert.throws(() => restoreReport({snapshot, checkedAt}, checkedAt - 1))
  assert.throws(() => restoreReport({snapshot, checkedAt:checkedAt - 1}, checkedAt))
  const copy = structuredClone(snapshot)
  copy[2][1].downloads++
  assert.throws(() => restoreReport({snapshot:copy, checkedAt}, checkedAt))
  copy[2] = [null, null]
  assert.throws(() => completeReport(copy, dates.at(-1)))
  await assert.rejects(readReport(dates.at(-1), async () => null))
})

test('auto-refresh honors the cache, UTC rollover and the retry deadline after a manual failure', () => {
  const start = Date.parse('2026-12-29T23:45:00Z')
  const minute = 60000
  assert.equal(delayUntilCheck(start, 0, 0), 0)
  assert.equal(delayUntilCheck(start + minute, start, 0), 29 * minute)
  assert.equal(delayUntilCheck(start + 15 * minute, start, 0), 0)
  assert.equal(delayUntilCheck(start, start, start + minute), minute)
  assert.equal(delayUntilCheck(start + minute, start, start + minute), 0)
  assert.equal(delayUntilCheck(start, start - 30 * minute, 0), 0)
})

test('pending Actions Nurse stats are distinct from a verified zero', () => {
  const pending = [...snapshot.slice(0,2), [null,null]]
  const rows = validate(dates, pending)
  assert.equal(totals(rows)[2], null)
  assert.equal(rows[0][3], null)
  assert.equal(change(null,null), '—')
  const third = structuredClone(snapshot[0])
  for (const item of third) item.package = '@mangeshraut712/actions-nurse'
  for (const day of third[0].downloads) day.downloads = 0
  third[1].downloads = 0
  const all = [...snapshot.slice(0,2), third]
  assert.equal(totals(validate(dates, all))[2], 0)
  third[0].downloads.at(-1).downloads = 8
  assert.throws(() => validate(dates, all))
  third[1].downloads = 8
  assert.equal(totals(validate(dates, all).slice(-7))[2], 8)
  assert.throws(() => validate(dates, [pending[0],pending[1],[null,third[1]]]))
  assert.throws(() => validate(dates, [[null,null],pending[1],third]))
})

test('every published page links all three skills, support and download data', () => {
  const skills = ['merge-guide', 'insights', 'actions-nurse']
  for (const dir of ['', ...skills, 'analytics']) {
    const path = dir ? dir + '/' : ''
    const page = readFileSync(new URL('../docs/' + path + 'index.html', import.meta.url), 'utf8')
    const prefix = dir ? '../' : './'
    const footer = page.slice(page.indexOf('<footer'))
    for (const skill of skills) {
      assert.ok(footer.includes('href="' + prefix + skill + '/"'), dir + ' footer misses ' + skill)
    }
    assert.ok(page.includes('href="' + prefix + 'analytics/"'))
    assert.ok(page.includes('id="support"'))
    const ids = [...page.matchAll(/\sid="([^"]+)"/g)].map(match => match[1])
    assert.equal(ids.length, new Set(ids).size, 'duplicate IDs on ' + path)
    for (const [, target] of page.matchAll(/href="#([^"]+)"/g)) {
      assert.ok(ids.includes(target), path + ' has a missing target ' + target)
    }
    if (skills.includes(dir)) {
      const pkg = packages[skills.indexOf(dir)]
      assert.match(page, /class="meta"[^>]*>[^<]*v(\d+\.\d+\.\d+)/)
      assert.ok(page.includes('npx ' + pkg + '@latest '))
      assert.ok(ids.includes('install') && ids.includes('command') && ids.includes('copy'))
    }
  }
})

test('local page assets and cross-page skill links resolve from the Pages subdirectory', () => {
  const root = new URL('../docs/', import.meta.url)
  for (const dir of ['', 'merge-guide/', 'insights/', 'actions-nurse/', 'analytics/']) {
    const url = new URL(dir + 'index.html', root)
    const page = readFileSync(url, 'utf8')
    for (const [, ref] of page.matchAll(/(?:href|src|srcset)="([^"]+)"/g)) {
      if (ref.startsWith('https:') || ref.startsWith('#')) continue
      const target = new URL(ref, url)
      assert.ok(target.href.startsWith(root.href), dir + ' link escapes site root: ' + ref)
      const file = target.pathname.endsWith('/') ? new URL('index.html', target) : target
      const content = readFileSync(file)
      assert.ok(content.length > 0, ref)
      if (target.hash) assert.ok(content.includes('id="' + target.hash.slice(1) + '"'), ref)
    }
  }
})

test('automatic updates accept first reports and corrections but preserve confirmed data on outages', () => {
  const pending = [['2026-12-16', 10, 20, null]]
  const first = [['2026-12-17', 11, 21, 0]]
  const reported = [['2026-12-17', 11, 21, 4]]
  assert.equal(checkUpdate([], pending), pending)
  assert.equal(checkUpdate(pending, first), first)
  assert.equal(checkUpdate(first, reported), reported)
  assert.equal(checkUpdate(reported, first), first)
  assert.throws(() => checkUpdate(reported, [['2026-12-18', 12, 22, null]]))
  assert.throws(() => checkUpdate(reported, [['2026-12-16', 10, 20, 3]]))
})

test('benchmark table keeps startup inside the uncached total and separates triage', () => {
  const guide = readFileSync(new URL('../docs/merge-guide/index.html', import.meta.url), 'utf8')
  const section = guide.split('<section id="history"')[1].split('</section>')[0]
  const number = text => Number(text.replaceAll(',', ''))
  const totals = [...section.matchAll(/<tr><th scope="row">.*?<\/th><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td><\/tr>/g)]
  assert.equal(totals.length, 14)
  assert.equal(totals[0][1], 'Triage')
  for (const [, , fresh, cached, total] of totals) {
    assert.equal(number(fresh) + number(cached), number(total))
  }
  const breakdown = [...section.matchAll(/<dd>([\d,]+)<\/dd>/g)].map(m => number(m[1]))
  assert.equal(breakdown.length, 3)
  const measured = breakdown.reduce((sum, part) => sum + part, 0)
  assert.equal(measured, number(totals[0][2]))
  assert.equal(measured, number(section.match(/<strong>([\d,]+)<\/strong>/)[1]))
  assert.equal(measured - 20000, number(section.match(/<span>([\d,]+) above/)[1]))
})

test('archived preview totals count startup once and match the CLI counters and skill overview', () => {
  const home = readFileSync(new URL('../docs/index.html', import.meta.url), 'utf8')
  const overview = home.split('id="preview-overview"')[1].split('</section>')[0]
  const history = readFileSync(new URL('../docs/results.md', import.meta.url), 'utf8')
  assert.ok(home.includes('href="./merge-guide/#preview">Compare v0.3.1 and v0.4.0</a>'))
  assert.ok(history.includes('[matched replay](https://mangeshraut712.github.io/mangeshs-merge-guide/merge-guide/#preview)'))
  assert.ok(history.includes('/mangeshs-merge-guide/#preview-cards)') && overview.includes('id="preview-cards"'))
  const runs = {
    // First uncached input, all input, cached input, output
    'merge-guide': [[9250, 101639, 86129, 1259], [9250, 103791, 87867, 1273], [9274, 103204, 89851, 1198]],
    insights: [[9674, 47377, 34442, 400], [9674, 30934, 19917, 358]],
    'actions-nurse': [[9600, 31633, 20546, 251], [9147, 29157, 19069, 241]]
  }
  for (const [slug, samples] of Object.entries(runs)) {
    const page = readFileSync(new URL('../docs/' + slug + '/index.html', import.meta.url), 'utf8')
    const section = page.split('id="preview"')[1].split('</section>')[0]
    const numbers = regex => [...section.matchAll(regex)].map(m => Number(m[1].replaceAll(',', '')))
    const cells = numbers(/<td>([\d,]+)<\/td>/g)
    assert.equal(cells.length, samples.length * 6)
    const budgets = samples.map(([startup, input, cached, output], i) => {
      const budget = input - cached + output
      assert.deepEqual(cells.filter((_, j) => j % samples.length === i),
        [startup, input - cached - startup, output, budget, cached, input + output])
      assert.ok(budget < 20000)
      return budget
    })
    assert.ok(budgets.at(-1) < 15000)
    const saving = (100 * (1 - budgets.at(-1) / budgets.at(-2))).toFixed(2)
    assert.ok(section.includes(saving + '%'))
    const card = overview.split('href="./' + slug + '/#preview"')[1].split('</div>')[0]
    for (const values of [budgets, samples.map(s => s[2])]) {
      assert.ok(card.includes(values.slice(-2).map(n => n.toLocaleString('en-US')).join(' → ')))
    }
    if (slug === 'merge-guide') {
      assert.deepEqual(numbers(/--used:(\d+)/g), budgets)
      assert.deepEqual(numbers(/<b>([\d,]+)<\/b>/g), budgets)
      assert.equal(budgets[1] - budgets[0], 428)
      assert.match(section, /replays submitted no new PR/)
    }
  }
})

test('upgrade links, install commands and GitHub releases agree on the current versions', () => {
  const home = readFileSync(new URL('../docs/index.html', import.meta.url), 'utf8')
  const cards = home.split('id="install"')[1].split('</section>')[0]
  const upgrades = home.split('id="upgrade"')[1].split('</section>')[0]
  const versions = [JSON.parse(readFileSync(new URL('../package.json', import.meta.url))).version, '0.9.3', '0.1.5']
  const repos = ['mangeshs-merge-guide', 'codex-insights', 'actions-nurse']
  for (const [i, slug] of ['merge-guide', 'insights', 'actions-nurse'].entries()) {
    const detail = readFileSync(new URL('../docs/' + slug + '/index.html', import.meta.url), 'utf8')
    const version = versions[i]
    const card = cards.split('href="./' + slug + '/"')[1].split('</article>')[0]
    assert.ok(card.includes('<span>v' + version + '</span>'))
    assert.ok(upgrades.includes('href="./' + slug + '/#install"'))
    assert.ok(upgrades.includes('https://github.com/mangeshraut712/' + repos[i] + '/releases/tag/v' + version))
    assert.ok(detail.includes(' / &nbsp; v' + version + '</span>'))
    assert.ok(detail.split('id="command"')[1].split('</code>')[0].includes(packages[i] + '@latest '))
    for (const [, command] of detail.matchAll(/<code[^>]*>((?:npx |npm install )[^<]*)<\/code>/g)) {
      if (command.includes(packages[i])) assert.ok((command + ' ').includes(packages[i] + '@latest '), command)
    }
  }
})

test('Actions Nurse downloads match the checksums of the advertised release', () => {
  const dir = new URL('../docs/actions-nurse/', import.meta.url)
  const page = readFileSync(new URL('index.html', dir), 'utf8')
  const version = page.match(/class="meta"[^>]*>[^<]*v(\d+\.\d+\.\d+)/)[1]
  const names = ['actions-nurse.zip', 'mangeshraut712-actions-nurse-' + version + '.tgz']
  const sums = readFileSync(new URL('SHA256SUMS', dir), 'utf8').trim().split(/\r?\n/)
  for (const name of names) {
    const digest = createHash('sha256').update(readFileSync(new URL(name, dir))).digest('hex')
    assert.ok(sums.includes(digest + '  ' + name))
    assert.ok(page.includes('download href="' + name))
  }
})

test('installer-specific upgrade guidance is inside the terminal controls', () => {
  const guide = readFileSync(new URL('../docs/merge-guide/index.html', import.meta.url), 'utf8')
  const controls = guide.split('id="terminal-options"')[1].split('</div>')[0]
  assert.ok(controls.includes('id="upgrade-help"'))
  assert.ok(controls.includes('value="upgrade-preview"'))
  assert.ok(controls.includes('value="upgrade"'))
})

test('published benchmarks reconcile each chat with its model calls and website totals', () => {
  const read = file => readFileSync(new URL('../docs/' + file, import.meta.url), 'utf8')
  const parse = file => read(file).trim().split(/\r?\n/).slice(1).map(row => row.split(','))
  const runs = parse('published-benchmarks.csv')
  const calls = parse('published-calls.csv')
  const overview = read('index.html').split('id="benchmarks"')[1].split('id="preview-overview"')[0]
  assert.equal(runs.length, 12)
  assert.equal(calls.length, 57)
  for (const [index, slug] of ['merge-guide', 'insights', 'actions-nurse'].entries()) {
    const detail = read(slug + '/index.html')
    const current = detail.match(/class="meta"[^>]*>[^<]*v(\d+\.\d+\.\d+)/)[1]
    const section = detail.split('id="benchmark"')[1].split('</section>')[0]
    assert.ok(section.includes('48% before and after both chats'))
    const card = overview.split('href="./' + slug + '/#benchmark"')[1].split('</dl>')[0]
    const tables = section.split('<table>').slice(1).map(part => part.split('</table>')[0])
    assert.equal(tables.length, 2)
    const cells = [...tables.join('').matchAll(/<td>([\d,]+)<\/td>/g)].map(m => Number(m[1].replaceAll(',', '')))
    const start = 2 * index
    const versions = [...runs.slice(start + 6, start + 8), ...runs.slice(start, start + 2)]
    assert.equal(versions[1][1], current)
    assert.equal(cells.length, 32)
    const pair = versions.map(([name, version, ...metrics], i) => {
      if (i < 2) assert.ok(card.includes(name) && card.includes('v' + version))
      assert.ok(tables[Math.floor(i / 2)].includes('v' + version))
      const chat = calls.filter(([skill, release]) => skill === name && release === version)
      const sum = field => chat.reduce((acc, row) => acc + Number(row[field]), 0)
      const first = Number(chat[0][3])
      const budget = sum(3) + sum(5)
      assert.deepEqual(chat.map(row => Number(row[2])), chat.map((_, j) => j + 1))
      const values = [first, sum(3) - first, sum(5), budget, sum(4), budget + sum(4), chat.length, 0]
      assert.deepEqual(metrics.map(Number), values)
      assert.deepEqual(cells.slice(i < 2 ? 0 : 16, i < 2 ? 16 : 32).filter((_, j) => j % 2 === i % 2), values)
      return values
    })
    for (const field of [0, 3, 4, 5]) {
      assert.ok(card.includes(pair.slice(0, 2).map(row => row[field].toLocaleString('en-US')).join(' → ')))
    }
    for (const field of [3, 4, 5]) {
      const diff = pair[1][field] - pair[0][field]
      const amount = Math.abs(diff) === 1 ? 'one token' : (100 * Math.abs(diff) / pair[0][field]).toFixed(2) + '%'
      const change = amount + (diff < 0 ? ' lower' : ' higher')
      assert.ok(section.includes(change))
      if (field === 3) assert.ok(card.includes(change))
    }
    assert.ok(pair[3][3] < 15000)
    assert.equal(pair[1][3], [15152, 11142, 10342][index])
  }
})

test('compact runs count startup once and reconcile all versions and meter readings', () => {
  const read = path => readFileSync(new URL('../docs/' + path, import.meta.url), 'utf8')
  const csv = path => read(path).trim().split(/\r?\n/).slice(1).map(line => line.split(','))
  const runs = csv('compact-runs.csv')
  const calls = csv('compact-calls.csv')
  const home = read('index.html').split('id="compact"')[1].split('id="published-overview"')[0]
  assert.equal(runs.length, 22)
  assert.equal(calls.length, 106)
  assert.deepEqual(runs.slice(0, 12).map(r => [...r.slice(0, 2), ...r.slice(3, 11)]), csv('published-benchmarks.csv'))
  assert.deepEqual(calls.slice(0, 57).map(r => [...r.slice(0, 2), ...r.slice(3)]), csv('published-calls.csv'))
  const key = row => row.slice(0, 3).join('/')
  assert.equal(new Set(runs.map(key)).size, runs.length)
  for (const row of runs) {
    const chat = calls.filter(c => key(c) === key(row))
    assert.deepEqual(chat.map(c => Number(c[3])), chat.map((_, i) => i + 1))
    const sum = n => chat.reduce((t, c) => t + Number(c[n]), 0)
    const first = Number(chat[0][4])
    const budget = sum(4) + sum(6)
    assert.deepEqual(row.slice(3, 11).map(Number), [
      first, sum(4) - first, sum(6), budget, sum(5), budget + sum(5), chat.length, row[12] - row[11],
    ])
  }
  for (const [i, slug] of ['merge-guide', 'insights', 'actions-nurse'].entries()) {
    const row = runs.find(r => r[0] === runs[2 * i][0] && r[2] === 'compact')
    const base = runs.find(r => r[0] === row[0] && r[1] === row[1] && r[2] === 'npm')
    assert.equal(row[2], 'compact')
    const page = read(slug + '/index.html').split('id="compact"')[1].split('</section>')[0]
    const card = home.split('href="./' + slug + '/#compact"')[1].split('</dl>')[0]
    const cells = [...page.matchAll(/<td>([\d,]+)<\/td>/g)].map(m => m[1].replaceAll(',', ''))
    assert.deepEqual(cells, base.slice(3, 11).flatMap((v, j) => [v, row[j + 3]]))
    for (const n of [3, 6, 7, 8]) {
      assert.ok(card.includes([base, row].map(r => Number(r[n]).toLocaleString('en-US')).join(' → ')))
    }
    for (const html of [page, card]) {
      assert.ok(html.includes(row[11] + '% → ' + row[12] + '%'))
      assert.ok(html.includes(Math.abs(row[6] - 10000).toLocaleString('en-US') + (row[6] < 10000 ? ' under' : ' over') + ' target'))
    }
  }
})
