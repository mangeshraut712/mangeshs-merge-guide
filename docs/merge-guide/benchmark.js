// The table is the source of truth and remains readable without scripting.
const panel = document.querySelector('.bench-panel')
const metrics = panel.querySelector('#metrics')
const buttons = Array.from(metrics.querySelectorAll('button'))
const table = panel.querySelector('table')
const rows = Array.from(table.tBodies[0].rows)

function showMetric(index) {
  const column = index + 2
  const values = rows.map(row => Number(row.cells[column].textContent.replaceAll(',', '')))
  const peak = Math.max(...values, 1)
  for (const row of table.rows) {
    for (let i = 2; i < row.cells.length; i++) row.cells[i].hidden = i !== column
  }
  rows.forEach((row, i) => {
    row.style.setProperty('--amount', (values[i] / peak * 100) + '%')
  })
  buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)))
}

buttons.forEach((button, index) => button.addEventListener('click', () => showMetric(index)))
showMetric(0)
panel.classList.add('interactive')
metrics.hidden = false
