import {packages, names, format, totals, source, change} from './metrics.js?v=5'
import {watchDownloads} from './refresh.js?v=5'

const el = id => document.getElementById(id)
const short = date => new Date(date).toLocaleDateString('en-US', {month:'short', day:'numeric', timeZone:'UTC'})
const span = rows => short(rows[0][0]) + ' – ' + short(rows.at(-1)[0])
let days = 30
let data = []

function row(id, values) {
  const tr = el(id).insertRow()
  for (const value of values) tr.insertCell().textContent = value ?? "—"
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
  rows.forEach(([date, ...counts], i) => {
    const button = document.createElement('button')
    const text = [short(date), ...names.map((name,j) => name + ' ' + format(counts[j]))].join(' · ')
    button.setAttribute('aria-label', text)
    for (const amount of counts) {
      const bar = document.createElement('i')
      bar.style.height = ((amount ?? 0) / (4 * step) * 100) + '%'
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
  const counts = totals(rows)
  el('sum').textContent = format(counts.reduce((a,b) => a+b, 0))
  for (const [i, id] of ['mg','ci','an'].entries()) {
    el(id).textContent = format(counts[i])
  }
  el('dates').textContent = rows[0][0] + ' – ' + rows.at(-1)[0] + ' UTC'
  chart(rows)
  const prior = data.slice(-14,-7)
  const recent = data.slice(-7)
  el('prior').textContent = span(prior)
  el('latest').textContent = span(recent)
  el('compare').replaceChildren()
  const before = totals(prior), after = totals(recent)
  for (const [i, name] of names.entries()) {
    row('compare', [name, format(before[i]), format(after[i]), change(before[i],after[i])])
  }
  el('rows').replaceChildren()
  for (const item of [...rows].reverse()) row('rows', item)
  for (const [i,id] of ['mgSource','ciSource','anSource'].entries()) {
    el(id).href = source(packages[i], rows.map(r => r[0]), 'range')
  }
  el('stats').hidden = false
}

for (const button of el('periods').children) button.onclick = () => {
  for (const node of el('periods').children) node.setAttribute('aria-pressed', String(node === button))
  days = Number(button.dataset.days)
  if (data.length) render()
}
el('csv').onclick = () => {
  const csv = [['Date UTC', ...names].join(','), ...data.slice(-days).map(r => r.join(','))].join('\r\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob([csv], {type:'text/csv'}))
  link.download = 'skill-downloads-' + days + 'd-' + data.at(-1)[0] + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
watchDownloads(rows => {
  data = rows
  render()
}, el('status'), el('refresh'))
