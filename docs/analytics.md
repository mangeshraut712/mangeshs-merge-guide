# Adoption analytics

## Reproduce the November 13 – December 12, 2026 count

The [dated npm total](https://api.npmjs.org/downloads/point/2026-11-13:2026-12-12/@mangeshraut712/merge-guide) and the sum of the [30 daily counts](https://api.npmjs.org/downloads/range/2026-11-13:2026-12-12/@mangeshraut712/merge-guide) both give **2,012 downloads**. The weekly badge and the rolling URL in the [snapshot](adoption.json) change over time. Use the dated links to check this period.

Compare each UTC day to the version timestamps in the [npm registry](https://registry.npmjs.org/%40mangeshraut712%2Fmerge-guide). Count a day once even when multiple versions shipped. November 14, 20, 23, 28 and 29 and December 11 account for **1,425 downloads**. The other 24 days account for **587**. This split describes timing only. It cannot determine what triggered a download.

Run this check with Python 3 and public network access. It requires no account or installed skill.

```python
import json
from urllib.request import urlopen

def read(url):
    with urlopen(url, timeout=30) as response:
        return json.load(response)

package = "@mangeshraut712/merge-guide"
period = "2026-11-13:2026-12-12"
base = "https://api.npmjs.org/downloads"
daily = read(f"{base}/range/{period}/{package}")["downloads"]
total = read(f"{base}/point/{period}/{package}")["downloads"]
registry = read(f"https://registry.npmjs.org/{package}")
published = {registry["time"][v][:10] for v in registry["versions"]}
release_days = [d for d in daily if d["day"] in published]
assert len({d["day"] for d in daily}) == len(daily) == 30
assert sum(d["downloads"] for d in daily) == total == 2012
assert len(release_days) == 6
assert sum(d["downloads"] for d in release_days) == 1425
```

## Reading and refreshing the snapshot

The machine-readable [snapshot](adoption.json) records its UTC retrieval time and source URLs. It contains public aggregate counts only; the installer sends no tracking events.

- **Stars and forks:** current GitHub repository counters, not people actively using the skill.
- **Release asset downloads:** sum across every page of GitHub releases. This excludes source archives, repository clones and npm downloads. Repeat downloads are included.
- **npm downloads:** the npm API’s last-month window, including its start/end dates when available. Downloads are not unique users or successful installs. A missing package is `not_published` and its download value is `null`, never an invented zero.
- API failures abort refresh and preserve the previous snapshot. Its date stays unchanged. Registry existence does not establish package quality or successful invocation.

Refresh from the repository root with `npm run metrics` (Python 3.9+, authenticated GitHub CLI and network access required). Review and commit `docs/adoption.json`; update any dated README summary from the same snapshot. No recurring job is installed.

The metrics do not establish better contribution acceptance rates, model accuracy or time savings. Those require a defined comparison dataset and reproducible evaluation. Fixture tests demonstrate supported behavior only.
