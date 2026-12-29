# Adoption analytics

[Compare all three skills on the public dashboard](https://mangeshraut712.github.io/mangeshs-merge-guide/analytics/). Select a period, inspect daily counts or download a CSV. The homepage shows 30 days. The dashboard supports 7, 14, 30 and 35 days. All three packages use the same UTC cutoff. We sum daily counts from npm and check the 35-day total against a second dated response for each package. A missing or inconsistent report never becomes a zero.

The first visible page checks npm, one package at a time. Both pages reuse the last verified public responses in browser storage for up to 30 minutes. They recheck while visible, catch up when a hidden tab returns and refresh when connectivity returns. The dashboard’s refresh button checks immediately. Browser storage is optional.

During an outage, the pages retain verified counts with their cutoff date. They retry after one minute, then five minutes, then every 30 minutes while visible, honoring longer retry intervals reported by npm. A bundled snapshot covers first visits when live data is unavailable. No private GitHub traffic or skill activity is included.

## Reproduce the November 17 – December 16, 2026 count

The [dated npm total](https://api.npmjs.org/downloads/point/2026-11-17:2026-12-16/@mangeshraut712/merge-guide) and the sum of the [30 daily counts](https://api.npmjs.org/downloads/range/2026-11-17:2026-12-16/@mangeshraut712/merge-guide) both give **1,517 downloads**. The weekly badge and the rolling URL in the [snapshot](adoption.json) change over time. Use the dated links to check this period.

Compare each UTC day to the version timestamps in the [npm registry](https://registry.npmjs.org/%40mangeshraut712%2Fmerge-guide). Count a day once even when multiple versions shipped. November 20, 23, 28 and 29 and December 11 account for **848 downloads**. The other 25 days account for **669**. This split describes timing only. It cannot determine what triggered a download.

Run this check with Python 3 and public network access. It requires no account or installed skill.

```python
import json
from urllib.request import urlopen

def read(url):
    with urlopen(url, timeout=30) as response:
        return json.load(response)

package = "@mangeshraut712/merge-guide"
period = "2026-11-17:2026-12-16"
base = "https://api.npmjs.org/downloads"
daily = read(f"{base}/range/{period}/{package}")["downloads"]
total = read(f"{base}/point/{period}/{package}")["downloads"]
registry = read(f"https://registry.npmjs.org/{package}")
published = {registry["time"][v][:10] for v in registry["versions"]}
release_days = [d for d in daily if d["day"] in published]
assert len({d["day"] for d in daily}) == len(daily) == 30
assert sum(d["downloads"] for d in daily) == total == 1517
assert sum(d["downloads"] for d in daily[-7:]) == 318
assert sum(d["downloads"] for d in daily[-14:-7]) == 82
assert len(release_days) == 5
assert sum(d["downloads"] for d in release_days) == 848
```

## Comparing weeks

The [snapshot](adoption.json) gives **318** for December 10–16 and **82** for December 3–9. The two weeks use the same UTC cutoff as the monthly count. During verification, the rolling weekly endpoint still ended on December 15 and returned 288. Check dates before comparing totals. The December 17 release falls outside both weeks.

## Reading and refreshing the snapshot

The machine-readable [snapshot](adoption.json) records its UTC retrieval time and source URLs. It contains public aggregate counts only; the installer sends no tracking events.

- **Stars and forks:** current GitHub repository counters, not people actively using the skill.
- **Release asset downloads:** sum across every page of GitHub releases. This excludes source archives, repository clones and npm downloads. Repeat downloads are included.
- **npm downloads:** the last 30 days reported by npm. The updater verifies each date and the total against the dated daily series before computing the last two complete seven-day windows. Downloads are not unique users or successful installs. A missing package is `not_published` and its download value is `null`, never an invented zero.
- Missing download data for a published package, inconsistent daily counts and network failures abort refresh and preserve the previous snapshot. Its date stays unchanged. Registry existence does not establish package quality or successful invocation.

Refresh from the repository root with `npm run metrics` (Python 3.9+, authenticated GitHub CLI and network access required). Review and commit `docs/adoption.json`; update any dated README summary from the same snapshot. No recurring job is installed.

The metrics do not establish better contribution acceptance rates, model accuracy or time savings. Those require a defined comparison dataset and reproducible evaluation. Fixture tests demonstrate supported behavior only.

## Update the website snapshot

The dashboard loads the verified snapshot alongside the live requests. The refresh button retries them without reloading the page. To update the checked-in snapshot, run `npm run metrics:dashboard` with Node.js 20 or later. To choose a particular cutoff, use `npm run metrics:dashboard -- 2026-12-28`. Review the 35 days in `docs/analytics/downloads.json` and run `npm test` before publishing. Browser updates run independently of this checked-in fallback. No background job is installed.
