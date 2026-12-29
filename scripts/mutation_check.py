"""Run targeted fault injections on temporary copies of the local skill."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MUTATIONS = [
    ("work_queue", "len(active) >= 3", "len(active) >= 4"),
    ("work_queue", 'row.get("failed")', 'False'),
    ("work_queue", "if not busy:", "if True:"),
    ("upstream", "who not in used", "True"),
    ("quality", 'run["head"] == head', 'True'),
    ("quality", 'run["executed"] > 0', 'True'),
    ("quality", 'repo TEXT PRIMARY KEY', 'repo TEXT'),
]


def main():
    with tempfile.TemporaryDirectory() as folder:
        source = Path(__file__).resolve().parents[1] / "skills/oss-contribution-insights/scripts"
        for path in source.glob("*.py"):
            shutil.copy(path, folder)
        def test():
            return subprocess.run([sys.executable, "-B", "-m", "unittest", "test_work_queue",
                                   "test_quality", "test_upstream"], cwd=folder, capture_output=True,
                                  text=True, timeout=45)
        if test().returncode:
            raise SystemExit("Baseline failed")
        for module, original, broken in MUTATIONS:
            path = Path(folder)/(module+".py")
            text = path.read_text()
            if text.count(original) != 1:
                raise SystemExit("Refresh mutation target "+original)
            path.write_text(text.replace(original, broken))
            result = test()
            path.write_text(text)
            if result.returncode != 1 or "FAIL:" not in result.stderr or "ERROR:" in result.stderr:
                raise SystemExit("Survived or invalid mutation "+original+" "+result.stderr[-300:])
            print("Killed", original)


if __name__ == "__main__":
    main()
