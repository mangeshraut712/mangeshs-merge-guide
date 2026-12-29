import {format, totals} from './analytics/metrics.js?v=5'
import {watchDownloads} from './analytics/refresh.js?v=5'

function display(data) {
  const rows = data.slice(-30)
  const max = Math.max(1,...rows.flatMap(row => row.slice(1)))
  const counts = totals(rows)
  for (const [index, id] of ['guide','insights','nurse'].entries()) {
    document.getElementById(id+'-count').textContent = format(counts[index])
    const graph = document.getElementById(id+'-bars')
    graph.replaceChildren(...rows.map((row,i) => {
      const bar = document.createElementNS('http://www.w3.org/2000/svg','rect')
      const height = 42 * row[index+1]/max
      for (const [key,value] of Object.entries({x:i*4,y:42-height,width:3,height,rx:1})) bar.setAttribute(key,value)
      return bar
    }))
  }
}

watchDownloads(display, document.querySelector('#fresh'))
