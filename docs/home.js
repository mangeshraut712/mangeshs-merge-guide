import {format, dateKey, daysEnding, validate, readWindow, totals} from './analytics/metrics.js?v=3'

const status = document.querySelector('#fresh')
const get = async url => {
  const response = await fetch(url, {cache:'no-store', credentials:'omit', referrerPolicy:'no-referrer', signal:AbortSignal.timeout(12000)})
  if (response.status === 404) return null
  if (!response.ok) throw new Error('Unavailable')
  return response.json()
}
let through = ''
let pending = false
function display(data) {
  const rows = data.slice(-30)
  const max = Math.max(1,...rows.flatMap(row => row.slice(1)))
  const counts = totals(rows)
  for (const [index, id] of ['guide','insights','nurse'].entries()) {
    document.getElementById(id+'-count').textContent = format(counts[index])
    const graph = document.getElementById(id+'-bars')
    const missing = counts[index] === null
    graph.style.display = missing ? 'none' : ''
    graph.replaceChildren(...(missing ? [] : rows).map((row,i) => {
      const bar = document.createElementNS('http://www.w3.org/2000/svg','rect')
      const height = 42 * row[index+1]/max
      for (const [key,value] of Object.entries({x:i*4,y:42-height,width:3,height,rx:1})) bar.setAttribute(key,value)
      return bar
    }))
  }
  through = rows.at(-1)[0]
}
function fallbackStatus() {
  status.textContent = through ? 'Saved counts through '+through+' UTC. Live data unavailable.' : 'Download counts unavailable.'
}
async function refresh() {
  if (pending) return
  pending = true
  try {
    const rows = await readWindow(dateKey(Date.now()-86400000),get)
    if (rows.at(-1)[0] < through) throw new Error('Earlier than snapshot')
    display(rows)
    status.textContent = 'Available counts verified with npm through '+through+' UTC.' +
      (rows[0][3] === null ? ' Actions Nurse is awaiting its first npm report.' : '')
  } catch {
    fallbackStatus()
  } finally {
    pending = false
  }
}
get('./analytics/downloads.json').then(snapshot => {
  if (through) return
  display(validate(daysEnding(snapshot[0][0].end),snapshot))
  if (!pending) fallbackStatus()
}).catch(() => { if (!pending && !through) fallbackStatus() })
window.addEventListener('pageshow', event => { if (event.persisted) refresh() })
refresh()
