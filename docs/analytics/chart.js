import {packages, dateKey, daysEnding, validate, readWindow, totals, source, change} from './metrics.js'

const el = id => document.getElementById(id)
const format = value => value.toLocaleString('en-US')
const short = date => new Date(date).toLocaleDateString('en-US', {month:'short', day:'numeric', timeZone:'UTC'})
const span = rows => short(rows[0][0]) + ' – ' + short(rows.at(-1)[0])
const windowEnd = () => dateKey(Date.now() - 86400000)
let days = 30
let data = []

function row(id, values) {
  const tr = el(id).insertRow()
  for (const value of values) tr.insertCell().textContent = value
}

function chart(rows) {
  const bars = el('bars')
  const max = Math.max(...rows.flatMap(item => item.slice(1)))
  const step = Math.max(1, Math.ceil(max/4))
  el('ticks').replaceChildren()
  for (let i = 0; i <= 4; i++) {
    const tick = document.createElement('span')
    tick.style.bottom = i * 25 + '%'
    tick.append(document.createElement('b'))
    tick.firstChild.textContent = format(step * i)
    el('ticks').append(tick)
  }
  bars.replaceChildren()
  rows.forEach(([date, guide, insights], i) => {
    const button = document.createElement('button')
    const text = short(date) + ' · Merge Guide ' + format(guide) + ' · Codex Insights ' + format(insights)
    button.setAttribute('aria-label', text)
    for (const amount of [guide, insights]) {
      const bar = document.createElement('i')
      bar.style.height = (amount / (4 * step) * 100) + '%'
      button.append(bar)
    }
    const select = () => {
      for (const node of bars.children) {
        node.setAttribute('aria-pressed', String(node === button))
        node.tabIndex = node === button ? 0 : -1
      }
      el('point').textContent = text
    }
    button.onfocus = button.onclick = button.onmouseenter = select
    button.onkeydown = event => {
      const index = {ArrowLeft:i - 1, ArrowRight:i + 1, Home:0, End:rows.length - 1}[event.key]
      if (index !== undefined) {
        event.preventDefault()
        bars.children[index]?.focus()
      }
    }
    bars.append(button)
    if (i === rows.length - 1) select()
  })
  el('axis').replaceChildren(...[0, Math.floor(rows.length/2), rows.length - 1].map(i => {
    const tick = document.createElement('span')
    tick.textContent = short(rows[i][0])
    return tick
  }))
}

function render() {
  const rows = data.slice(-days)
  const [mg, ci] = totals(rows)
  for (const [id, count] of Object.entries({mg, ci, sum:mg + ci})) el(id).textContent = format(count)
  el('dates').textContent = rows[0][0] + ' – ' + rows.at(-1)[0] + ' UTC'
  chart(rows)
  const prior = data.slice(-14,-7)
  const recent = data.slice(-7)
  el('prior').textContent = span(prior)
  el('latest').textContent = span(recent)
  el('compare').replaceChildren()
  const before = totals(prior), after = totals(recent)
  for (const [i, name] of ['Merge Guide','Codex Insights'].entries()) {
    row('compare', [name, format(before[i]), format(after[i]), change(before[i],after[i])])
  }
  el('rows').replaceChildren()
  for (const item of [...rows].reverse()) row('rows', item)
  for (const [i,id] of ['mgSource','ciSource'].entries()) {
    el(id).href = source(packages[i], rows.map(r => r[0]), 'range')
  }
  el('stats').hidden = false
}

async function get(url) {
  const response = await fetch(url, {referrerPolicy:'no-referrer', credentials:'omit', signal:AbortSignal.timeout(12000)})
  if (!response.ok) throw new Error('Data unavailable')
  return response.json()
}

async function refresh() {
  el('refresh').disabled = true
  el('status').textContent = 'Checking daily downloads and both totals…'
  try {
    const updated = await readWindow(windowEnd(), get)
    if (data.length && updated.at(-1)[0] < data.at(-1)[0]) throw new Error('Clock predates snapshot')
    data = updated
    render()
    el('status').textContent = 'Verified with npm through ' + data.at(-1)[0] + ' UTC.'
  } catch {
    el('status').textContent = 'Refresh unavailable. ' + (data.length
      ? 'Keeping verified data through ' + data.at(-1)[0] + ' UTC.' : 'Use the source links below or retry.')
  } finally {
    el('refresh').disabled = false
  }
}

for (const button of el('periods').children) button.onclick = () => {
  for (const node of el('periods').children) node.setAttribute('aria-pressed', String(node === button))
  days = Number(button.dataset.days)
  if (data.length) render()
}
el('csv').onclick = () => {
  const csv = ['Date UTC,Merge Guide,Codex Insights', ...data.slice(-days).map(r => r.join(','))].join('\r\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([csv], {type:'text/csv'}))
  link.download = 'skill-downloads-' + days + 'd-' + data.at(-1)[0] + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
el('refresh').disabled = true
try {
  const snapshot = await get('./downloads.json')
  const end = snapshot[0][0].end
  data = validate(daysEnding(end), snapshot)
  render()
  el('status').textContent = 'Verified snapshot through ' + end + ' UTC. Refresh for newer data.'
} catch {
  el('status').textContent = 'Snapshot unavailable. Refresh from npm or use the source links below.'
}
el('refresh').disabled = false
el('refresh').onclick = refresh
