export const packages = ['merge-guide', 'codex-insights', 'actions-nurse'].map(name => '@mangeshraut712/' + name)
export const names = ['Merge Guide', 'Codex Insights', 'Actions Nurse']
export const format = value => value === null ? 'Pending' : value.toLocaleString('en-US')
export const dateKey = ms => new Date(ms).toISOString().slice(0, 10)
const day = 86400000
export const daysEnding = end => Array.from({length: 35}, (_, i) => dateKey(Date.parse(end) - (34 - i) * day))
export const source = (name, dates, kind) =>
  'https://api.npmjs.org/downloads/' + kind + '/' + dates[0] + ':' + dates.at(-1) + '/' + name

export function validate(dates, responses) {
  if (!Array.isArray(responses) || responses.length !== packages.length || dates.length !== 35) throw new Error('Missing series')
  const series = responses.map(([range, point], i) => {
    // A new package may exist in the registry before npm indexes its downloads.
    if (packages[i] === '@mangeshraut712/actions-nurse' && range === null && point === null) {
      return dates.map(() => null)
    }
    for (const item of [range, point]) {
      if (item.package !== packages[i] || item.start !== dates[0] || item.end !== dates.at(-1)) {
        throw new Error('Wrong package or dates')
      }
    }
    if (!Array.isArray(range.downloads) || range.downloads.length !== dates.length) throw new Error('Incomplete series')
    const counts = range.downloads.map(({day, downloads}, index) => {
      if (day !== dates[index] || !Number.isSafeInteger(downloads) || downloads < 0) {
        throw new Error('Invalid daily count')
      }
      return downloads
    })
    if (!Number.isSafeInteger(point.downloads) || counts.reduce((a,b) => a+b, 0) !== point.downloads) throw new Error('Totals disagree')
    return counts
  })
  return dates.map((date, i) => [date, ...series.map(values => values[i])])
}

// All three packages now have reports. An absent pair is an outage, even
// though validate() can still read historical, pre-launch snapshots.
export function completeReport(snapshot, end) {
  const rows = validate(daysEnding(end), snapshot)
  if (rows[0].includes(null)) throw new Error('Missing npm report')
  return rows
}

export async function readReport(end, get, pause = () => new Promise(resolve => setTimeout(resolve, 500))) {
  const dates = daysEnding(end)
  const snapshot = []
  // Limit bursts to one package at a time. Wait for both responses before
  // starting the next pair, and stop on a network or rate-limit failure.
  for (const name of packages) {
    if (snapshot.length) await pause()
    const pair = await Promise.all(['range','point'].map(kind => get(source(name, dates, kind))))
    if (pair.includes(null)) throw new Error('Missing npm report')
    snapshot.push(pair)
  }
  return {snapshot, rows:completeReport(snapshot, end)}
}

export const totals = rows => packages.map((_, i) =>
  rows.some(row => row[i+1] === null) ? null : rows.reduce((sum,row) => sum + row[i+1], 0))
export function change(before, after) {
  if (before === null || after === null) return '—'
  if (before === 0) return after === 0 ? '0%' : 'No baseline'
  const percent = Math.round(100 * (after - before) / before)
  return (percent > 0 ? '+' : '') + percent + '%'
}

// A pair of 404s can mean "not indexed yet" or a temporary registry issue.
// Never replace confirmed downloads with a pending series or older window.
export function checkUpdate(previous, next) {
  if (previous.length && (next.at(-1)[0] < previous.at(-1)[0] ||
      (previous.at(-1)[3] !== null && next.at(-1)[3] === null))) {
    throw new Error('New report is older or missing a verified package')
  }
  return next
}
