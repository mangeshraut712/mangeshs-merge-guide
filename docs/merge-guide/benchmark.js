// The table is the source of truth and remains readable without scripting.
for (const panel of document.querySelectorAll('.bench-panel')) {
  const metrics = panel.querySelector('#metrics')
  const table = panel.querySelector('table')
  if (!metrics || !table || !table.tBodies.length) continue
  const buttons = Array.from(metrics.querySelectorAll('button'))
  const rows = Array.from(table.tBodies[0].rows)
  if (!buttons.length || !rows.length || rows.some(row => row.cells.length !== buttons.length + 2)) continue

  function showMetric(index) {
    const column = index + 2
    const values = rows.map(row => Number(row.cells[column].textContent.replace(/,/g, '')))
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
}
