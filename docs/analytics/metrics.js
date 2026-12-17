export const packages = ['merge-guide', 'codex-insights'].map(name => '@mangeshraut712/' + name)
export const dateKey = ms => new Date(ms).toISOString().slice(0, 10)
const day = 86400000
export const daysEnding = end => Array.from({length: 35}, (_, i) => dateKey(Date.parse(end) - (34 - i) * day))
export const source = (name, dates, kind) =>
  'https://api.npmjs.org/downloads/' + kind + '/' + dates[0] + ':' + dates.at(-1) + '/' + name

export function validate(dates, responses) {
  if (responses.length !== 2 || dates.length !== 35) throw new Error('Missing series')
  const series = responses.map(([range, point], i) => {
    for (const item of [range, point]) {
      if (item.package !== packages[i] || item.start !== dates[0] || item.end !== dates.at(-1)) {
        throw new Error('Wrong package or dates')
      }
    }
    if (range.downloads.length !== dates.length) throw new Error('Incomplete series')
    const counts = range.downloads.map(({day, downloads}, index) => {
      if (day !== dates[index] || !Number.isSafeInteger(downloads) || downloads < 0) {
        throw new Error('Invalid daily count')
      }
      return downloads
    })
    if (counts.reduce((a,b) => a+b, 0) !== point.downloads) throw new Error('Totals disagree')
    return counts
  })
  return dates.map((date, i) => [date, series[0][i], series[1][i]])
}

export async function readWindow(end, get) {
  const dates = daysEnding(end)
  const results = await Promise.all(packages.map(name =>
    Promise.all(['range','point'].map(kind => get(source(name, dates, kind))))))
  return validate(dates, results)
}

export const totals = rows => [1,2].map(i => rows.reduce((sum,row) => sum + row[i], 0))
export function change(before, after) {
  if (before === 0) return after === 0 ? '0%' : 'No baseline'
  const percent = Math.round(100 * (after - before) / before)
  return (percent > 0 ? '+' : '') + percent + '%'
}
