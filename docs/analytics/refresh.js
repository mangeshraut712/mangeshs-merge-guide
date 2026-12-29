import {checkUpdate, completeReport, dateKey, readReport} from './metrics.js?v=5'

const key = 'mangeshraut712:skill-downloads:v1'
const minute = 60000
const interval = 30 * minute
const yesterday = () => dateKey(Date.now() - 86400000)

async function get(url) {
  const response = await fetch(url, {
    cache:'no-store', credentials:'omit', referrerPolicy:'no-referrer', signal:AbortSignal.timeout(12000)
  })
  if (!response.ok) {
    const error = new Error('Downloads unavailable')
    const retry = response.headers.get('Retry-After')
    if (retry) error.retryAt = /^\d+$/.test(retry) ? Date.now() + Number(retry) * 1000 : Date.parse(retry)
    throw error
  }
  return response.json()
}

// Keep the actual npm responses so the same checks apply to live and saved data.
export function restoreReport(record, now = Date.now()) {
  const {snapshot, checkedAt} = record
  const end = snapshot[0][0].end
  if (!Number.isSafeInteger(checkedAt) || checkedAt <= 0 || checkedAt > now ||
      end !== dateKey(checkedAt - 86400000)) throw new Error('Wrong cache date')
  return {rows:completeReport(snapshot, end), checkedAt}
}

// A failed manual check must retry even when the previous success is recent.
export function delayUntilCheck(now, checkedAt, retryAt) {
  if (retryAt) return Math.max(0, retryAt - now)
  if (!checkedAt || checkedAt > now || dateKey(now) !== dateKey(checkedAt)) return 0
  return Math.max(0, checkedAt + interval - now)
}

export function watchDownloads(display, status, button) {
  let rows = []
  let checkedAt = 0
  let retryAt = 0
  let failures = 0
  let pending = false
  let timer

  function message() {
    const through = rows.length ? rows.at(-1)[0] + ' UTC.' : ''
    if (pending) return through ? 'Checking npm. Showing counts through ' + through : 'Checking npm…'
    if (failures) return (through ? 'Saved counts through ' + through : 'Counts unavailable.') +
      ' npm refresh failed. Retrying automatically.'
    return (checkedAt ? 'Verified with npm through ' : 'Saved counts through ') + through
  }

  function useSavedReport() {
    try {
      const cached = restoreReport(JSON.parse(localStorage.getItem(key)))
      if (cached.checkedAt <= checkedAt) return
      rows = checkUpdate(rows, cached.rows)
      checkedAt = cached.checkedAt
      failures = retryAt = 0
      display(rows)
    } catch {
      // Storage may be blocked, empty or corrupt. Live reads still work.
    }
  }

  function schedule() {
    clearTimeout(timer)
    if (document.hidden || pending) return
    const delay = delayUntilCheck(Date.now(), checkedAt, retryAt)
    timer = setTimeout(() => refresh(), Math.min(interval, delay))
  }

  async function refresh(force = false) {
    if (pending || document.hidden) return
    useSavedReport()
    const now = Date.now()
    const end = dateKey(now - 86400000)
    if (!force && delayUntilCheck(now, checkedAt, retryAt) > 0) {
      status.textContent = message()
      schedule()
      return
    }

    pending = true
    if (button) button.disabled = true
    status.textContent = message()
    try {
      const {rows:updated, snapshot} = await readReport(end, get)
      // A different tab may have finished a more recent check in the meantime.
      useSavedReport()
      if (checkedAt > now && checkedAt <= Date.now()) return
      rows = checkUpdate(rows, updated)
      checkedAt = now
      failures = retryAt = 0
      display(rows)
      try {
        localStorage.setItem(key, JSON.stringify({checkedAt, snapshot}))
      } catch {
        // Continue with the verified in-memory report.
      }
    } catch (error) {
      failures++
      const delay = failures === 1 ? minute : failures === 2 ? 5 * minute : interval
      retryAt = Math.max(Date.now() + delay, error.retryAt || 0)
    } finally {
      pending = false
      if (button) button.disabled = false
      status.textContent = message()
      schedule()
    }
  }

  if (button) button.onclick = () => refresh(true)
  document.addEventListener('visibilitychange', () => document.hidden ? clearTimeout(timer) : refresh())
  window.addEventListener('pageshow', event => { if (event.persisted) refresh() })
  window.addEventListener('online', () => refresh(true))
  refresh()
  // A late bundled snapshot may fill a gap, never supersede a live correction.
  if (!rows.length || rows.at(-1)[0] < yesterday()) {
    get(new URL('./downloads.json', import.meta.url)).then(snapshot => {
      const end = snapshot[0][0].end
      if (end > yesterday() || (rows.length && end <= rows.at(-1)[0])) return
      rows = completeReport(snapshot, end)
      display(rows)
      status.textContent = message()
    }).catch(() => { /* The live check works without the bundled copy. */ })
  }
}
