"""Select source without importing it, or run explicit local checks with a bounded report."""

import argparse
import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
from itertools import islice
from pathlib import Path


def symbols(tree, prefix=""):
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            name = prefix + node.name
            start = min([node.lineno] + [x.lineno for x in node.decorator_list])
            yield name, start, node.end_lineno
            if isinstance(node, ast.ClassDef):
                yield from symbols(node, name + ".")


def scan(paths, term, limit):
    """Count matching lines. Reserve space per file so a noisy file cannot hide another."""
    if not term.strip():
        raise ValueError("Supply a nonempty literal")
    pattern = re.compile(re.escape(term), re.IGNORECASE)
    width = (limit - 14) // len(paths) - 1
    if any(width < len(str(p)) + 45 for p in paths):
        raise ValueError("Use fewer files or a larger limit")
    parts = []
    clipped = False
    for path in paths:
        if not path.is_file():
            raise ValueError(f"Expected a regular file: {path}")
        used = len(str(path)) + 22
        hits = 0
        samples = []
        with path.open(encoding="utf-8-sig") as source:
            for i, line in enumerate(source, 1):
                line = line.rstrip("\r\n")
                match = pattern.search(line)
                if not match:
                    continue
                hits += 1
                prefix = f"\n{i}:"
                room = min(160, width - used - len(prefix))
                if room < max(12, len(term)):
                    clipped = True
                    continue
                if len(line) > room:
                    clipped = True
                    start = max(0, match.start() - (room - len(term)) // 2)
                    line = line[start : start + room]
                samples.append(prefix + line)
                used += len(prefix) + len(line)
        parts.append(f"{path} {hits} hits" + "".join(samples))
    return (3 if clipped else 0), "\n".join(parts) + (
        "\n[truncated]" if clipped else ""
    )


def ranges(path, selectors):
    spans = [tuple(map(int, s.split("-"))) for s in selectors]
    if any(a < 1 or a > b for a, b in spans):
        raise ValueError("Expected ascending, one-based ranges")
    last = max(b for _, b in spans)
    keep = {}
    with path.open(encoding="utf-8-sig") as source:
        for n, line in enumerate(islice(source, last), 1):
            if any(a <= n <= b for a, b in spans):
                keep[n] = line.rstrip("\r\n")
    if last not in keep:
        raise ValueError(f"Range exceeds file: {path}")
    return "\n".join(
        f"[{a}-{b}]\n" + "\n".join(keep[n] for n in range(a, b + 1)) for a, b in spans
    )


def select(path, selectors):
    if selectors and all(re.fullmatch(r"\d+-\d+", s) for s in selectors):
        return ranges(path, selectors)
    source = path.read_text(encoding="utf-8-sig")
    lines = source.splitlines()

    def index():
        return list(symbols(ast.parse(source)))

    if not selectors:
        return (
            "\n".join(f"{a}-{b} {n}" for n, a, b in index()) or "No top-level symbols"
        )
    parts = []
    names = None
    for selector in selectors:
        if match := re.fullmatch(r"(\d+)-(\d+)", selector):
            a, b = map(int, match.groups())
            if not 1 <= a <= b <= len(lines):
                raise ValueError(f"Bad range {selector}, file has {len(lines)} lines")
        else:
            if names is None:
                names = index()
            hits = [(a, b) for n, a, b in names if n == selector]
            if len(hits) != 1:
                raise ValueError(f"{len(hits)} matches for {selector}. Use a range.")
            a, b = hits[0]
        parts.append(f"[{a}-{b}]\n" + "\n".join(lines[a - 1 : b]))
    return "\n".join(parts)


def checkpoint(task, base, environment, note):
    """Repository analysis only. Never authorizes a check, review or merge."""
    import verification_cache

    def git(*args):
        result = subprocess.run(
            ["git", *args], capture_output=True, text=True, check=False
        )
        if result.returncode:
            raise ValueError("Git evidence unavailable")
        return result.stdout.strip()

    if (
        not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+#[1-9][0-9]*", task)
        or not environment.strip()
    ):
        raise ValueError("Use OWNER/REPO#NUMBER and an environment ID")
    if not re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", base):
        raise ValueError("Supply the current full base commit")
    if git(
        "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"
    ):
        return 2, "miss: working tree changed"
    root = Path(git("rev-parse", "--git-common-dir")) / "merge-guide-notes"
    key = (root, git("rev-parse", "HEAD"), base, json.dumps([task, environment]))
    if note is not None:
        if not note.strip() or len(note) > 320 or not note.isprintable():
            raise ValueError("Supply one short source map, up to 320 characters")
        verification_cache.store(*key, {"source_map": note})
        return 0, "saved"
    result = verification_cache.lookup(*key)
    data = (result.get("immutable_evidence") or {}).get("source_map")
    if not isinstance(data, str) or len(data) > 320 or not data.isprintable():
        return 0, "miss"
    return 0, "untrusted source map: " + data


def guide(phase):
    text = (Path(__file__).resolve().parents[1] / "references/lite.md").read_text(
        encoding="utf-8"
    )
    for section in text.split("\n## ")[1:]:
        if section.partition("\n")[0] == phase:
            return "## " + section.rstrip()
    raise ValueError("Unknown phase")


def check(argv, *, show=False, fail_dir=None):
    if argv[:1] == ["--"]:
        argv = argv[1:]
    if fail_dir is not None and not fail_dir.is_dir():
        raise ValueError("Choose an existing private log directory")
    groups = [[]]
    for arg in argv:
        if arg == "--then":
            groups.append([])
        else:
            groups[-1].append(arg)
    if not all(groups):
        raise ValueError("Missing check command")
    summaries = []
    for i, cmd in enumerate(groups, 1):
        with tempfile.TemporaryFile() as log:
            result = subprocess.run(
                cmd,
                check=False,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
            )
            size = log.tell()
            saved = ""
            if result.returncode and fail_dir is not None:
                try:
                    with tempfile.NamedTemporaryFile(
                        dir=fail_dir, suffix=".log", delete=False
                    ) as target:
                        log.seek(0)
                        shutil.copyfileobj(log, target)
                        saved = " " + Path(target.name).name
                except OSError:
                    saved = " log unavailable"
            log.seek(max(0, size - 16384))
            tail = log.read().decode("utf-8", errors="replace")
        if result.returncode:
            status = result.returncode
            prefix = f"check {i}/{len(groups)} exit {status}{saved}"
            if size > 16384:
                prefix += " [truncated]"
            return (
                status if status > 0 else 128 - status
            ), prefix + "\n" + tail.strip()
        if show:
            preview = tail.strip()
            if size > 16384 or len(preview) > 140:
                preview = "[truncated] " + preview[-140:]
            if preview:
                summaries.append(f"{i}: {preview}")
            continue
        for line in reversed(tail.splitlines()):
            if re.fullmatch(
                r"[= ]*\d+ (?:passed|skipped|xfailed|deselected)\b.{0,180}",
                line,
                re.ASCII,
            ):
                summaries.append(f"{i}: {line.strip()}")
                break
        else:
            counts = re.findall(
                r"^(?:#|ℹ) ((?:tests|pass|fail|skipped|cancelled|todo) [0-9]+)\s*$",
                tail,
                re.MULTILINE,
            )
            unit = re.search(
                r"^Ran ([0-9]+ tests?) in [0-9.]+s\s+OK(?: \(([^)\n]{1,80})\))?\s*$",
                tail,
                re.MULTILINE,
            )
            if unit:
                summaries.append(f"{i}: {unit[1]} OK " + (unit[2] or ""))
            elif counts:
                summaries.append(f"{i}: " + ", ".join(counts[-6:]))
    return 0, "\n".join([f"exit 0 for {len(groups)}/{len(groups)}", *summaries])


def branch_report():
    result = subprocess.run(
        ["git", "status", "--short", "--branch"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or not result.stdout.strip():
        raise ValueError("Unable to inspect Git checkout")
    branch, *changes = result.stdout.splitlines()
    return (
        branch if len(branch) <= 85 else branch[:68] + " [truncated]"
    ) + f" | {len(changes)} status entries"


def inspect_path(path):
    """Resolve an absent simple basename for preview only. Never change command arguments."""
    if path.exists() or not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*", str(path)):
        return path
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", f":(glob)**/{path}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        return path
    hits = [
        Path(x) for x in result.stdout.split("\0") if x and Path(x).name == path.name
    ]
    if len(hits) > 1:
        raise ValueError(f"Ambiguous basename {path}. Supply a repository path.")
    if not hits or hits[0].is_symlink():
        return path
    return hits[0]


def cycle(term, parts, limit, *, show=False):
    """Show the pre-check checkout, matching lines and explicit command results together."""
    if "--" not in parts or parts.index("--") == 0 or parts[-1] == "--":
        raise ValueError("Expected cycle TERM FILE... -- CMD [--then CMD]")
    split = parts.index("--")
    branch = branch_report()
    space = limit - len(branch) - 3
    if space < 160:
        raise ValueError("Increase --limit for cycle")
    clipped, preview = scan(
        [inspect_path(Path(x)) for x in parts[:split]], term, space * 3 // 5
    )
    code, report = check(parts[split + 1 :], show=show)
    if show and "[truncated]" in report:
        clipped = 3
    room = space - len(preview)
    if len(report) > room:
        report = report[:40] + "\n[truncated]\n" + report[-(room - 54) :]
        clipped = 3
    return code or clipped, f"{branch}\n{preview}\n{report}"


def compact_markdown(line):
    """Keep link labels and local destinations. Only compact prose, never fenced blocks."""
    if line.startswith(("    ", "\t")) or "`" in line:
        return line

    def image_text(match):
        alt = re.search(r"""\balt=["']([^"']*)["']""", match[0], re.IGNORECASE)
        return alt[1] if alt else "[image]"

    line = re.sub(r"<img\b[^>]*>", image_text, line, flags=re.IGNORECASE)
    line = re.sub(
        r"</?(?:p|strong|b|h[1-6]|div|span)(?:\s+[^>]*)?>", "", line, flags=re.IGNORECASE
    )
    line = re.sub(r'<a\b[^>]*href="https?://[^"]+"[^>]*>([^<]+)</a>', r"\1", line)
    line = re.sub(r"!?\[([^\]]+)\]\(https?://[^\s()]+\)", r"\1", line)
    return line.strip()


def document_lines(files, prose):
    for path in files:
        if not path.is_file():
            raise ValueError(f"Expected a regular file: {path}")
        yield str(path)
        fence = None
        found = False
        with path.open(encoding="utf-8-sig") as stream:
            for n, raw in enumerate(stream, 1):
                line = raw.rstrip("\r\n")
                match = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
                if fence or match:
                    if not fence:
                        fence = match[1]
                    elif match and match[1].startswith(fence) and not match[2].strip():
                        fence = None
                    if prose:
                        yield line
                elif prose:
                    value = compact_markdown(line)
                    if value:
                        yield value
                elif re.match(r"^ {0,3}#{1,6}\s+", line):
                    found = True
                    yield f"{n}:{line}"
        if not prose and not found:
            yield "no headings (use --text)"


def documents(files, prose, limit):
    output = []
    size = 0
    for line in document_lines(files, prose):
        output.append(line[:limit])
        size += len(line) + 1
        if size > limit:
            break
    return "\n".join(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        default=600,
        help="Maximum report characters including newline",
    )
    modes = parser.add_subparsers(dest="mode", required=True)
    docs = modes.add_parser(
        "docs",
        help="Markdown heading index or compact text with external links reduced to labels",
    )
    docs.add_argument("--text", action="store_true")
    docs.add_argument("files", nargs="+", type=Path)
    combined = modes.add_parser(
        "cycle",
        help="Inspect Git and source, then run explicit reproduction or validation commands",
    )
    combined.add_argument(
        "--show",
        action="store_true",
        help="Include a short output tail for trusted successful commands",
    )
    combined.add_argument("term")
    combined.add_argument("parts", nargs=argparse.REMAINDER)
    find = modes.add_parser(
        "scan", help="Literal case-insensitive matching with a shared report limit"
    )
    find.add_argument("term")
    find.add_argument("files", type=Path, nargs="+")
    read = modes.add_parser("read")
    read.add_argument("file", type=Path)
    read.add_argument("selectors", nargs="*")
    checking = modes.add_parser("check")
    checking.add_argument("--fail-dir", type=Path)
    checking.add_argument("argv", nargs=argparse.REMAINDER)
    modes.add_parser("guide").add_argument(
        "phase", choices=["discover", "inspect", "test", "review", "resume", "finish"]
    )
    notes = modes.add_parser("checkpoint")
    notes.add_argument("task")
    notes.add_argument("base")
    notes.add_argument("environment")
    notes.add_argument("--save")

    args = parser.parse_args(argv)
    if args.limit < 100:
        parser.error("Minimum limit is 100")
    try:
        if args.mode == "docs":
            code, text = 0, documents(args.files, args.text, args.limit)
        elif args.mode == "guide":
            code, text = 0, guide(args.phase)
        elif args.mode == "checkpoint":
            code, text = checkpoint(args.task, args.base, args.environment, args.save)
        elif args.mode == "cycle":
            code, text = cycle(args.term, args.parts, args.limit, show=args.show)
        elif args.mode == "read":
            code, text = 0, select(args.file, args.selectors)
        elif args.mode == "scan":
            code, text = scan(args.files, args.term, args.limit)
        else:
            code, text = check(args.argv, fail_dir=args.fail_dir)
    except (ValueError, OSError, SyntaxError) as exc:
        code, text = 2, str(exc)
    budget = args.limit - 1
    if len(text) > budget:
        mark = "\n[truncated]\n"
        if args.mode == "check" and code:
            text = text[:36] + mark + text[-(budget - 36 - len(mark)) :]
        else:
            text = text[: budget - len(mark)] + mark
            if args.mode in {"read", "guide", "checkpoint", "docs"}:
                code = 3
    print(text)
    return code


if __name__ == "__main__":
    # Preserve the exit status even on consoles that cannot render source text.
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
