"""DocFlow: read-only structural and ID checks for planning Markdown documents.

Run with an absolute path from any working directory:
  python /abs/skill/scripts/validate_documents.py --project-root DIR [--check-ids] DOC [DOC ...]

Python 3.9+, standard library only. Checks headings, leftover {{...}} placeholders and
relative links outside fenced code. With --check-ids it also checks duplicate
ID definitions and unresolved ID references. It does not judge meaning.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlparse

DEFAULT_PREFIXES = "FR,NFR,CON,DEC,RQ,H,EXP,MET"

HEADING_RE = re.compile(r"^#{1,6}\s+\S", re.MULTILINE)
PLACEHOLDER_RE = re.compile(r"\{\{[^{}\n]+\}\}")
LINK_RE = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^)\n]+)\)")


def build_id_patterns(prefixes: list[str]):
    # Longest first so NFR is not read as FR.
    alt = "|".join(sorted((re.escape(p) for p in prefixes), key=len, reverse=True))
    ident = rf"(?:{alt})-\d{{3,}}"
    return {
        "any": re.compile(rf"(?<![A-Za-z0-9]){ident}(?![A-Za-z0-9])"),
        # Definition forms: first table cell, "- ID: X-001", or a heading starting with the ID.
        "table": re.compile(rf"^\|\s*({ident})\s*\|"),
        "item": re.compile(rf"^[-*]\s*(?:\*\*)?ID(?:\*\*)?\s*:\s*({ident})\b", re.IGNORECASE),
        "heading": re.compile(rf"^#{{1,6}}\s+({ident})\b"),
    }


def visible_lines(content: str):
    """Yield (line number, text) outside fenced code blocks."""
    fence_char, fence_len = None, 0
    for number, line in enumerate(content.splitlines(), 1):
        fence = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            token = fence.group(1)
            if fence_char is None:
                fence_char, fence_len = token[0], len(token)
            elif token[0] == fence_char and len(token) >= fence_len and not fence.group(2).strip():
                fence_char, fence_len = None, 0
            continue
        if fence_char is None:
            yield number, line


def read_text(path: Path):
    try:
        return path.read_text(encoding="utf-8-sig"), None
    except (OSError, UnicodeError) as exc:
        return None, str(exc)


def structure_problems(path: Path, root: Path) -> list[str]:
    rel = path.relative_to(root)
    if not path.is_file():
        return [f"ERROR {rel}: file does not exist"]
    if path.suffix.lower() != ".md":
        return [f"ERROR {rel}: not a Markdown (.md) file"]
    content, failure = read_text(path)
    if failure is not None:
        return [f"ERROR {rel}: cannot read as UTF-8 ({failure})"]
    if not content.strip():
        return [f"ERROR {rel}: document is empty"]

    problems = []
    visible = list(visible_lines(content))
    if not HEADING_RE.search("\n".join(line for _, line in visible)):
        problems.append(f"ERROR {rel}: no '#' heading found")
    for number, line in visible:
        for match in PLACEHOLDER_RE.finditer(line):
            problems.append(f"ERROR {rel}:{number}: unfilled placeholder {match.group()}")
        for match in LINK_RE.finditer(line):
            raw = match.group(1).strip()
            target = raw[1:].split(">", 1)[0] if raw.startswith("<") else (raw.split() or [""])[0]
            if not target or target.startswith("#"):
                continue
            parsed = urlparse(target)
            if parsed.scheme or target.startswith("//") or re.match(r"^[A-Za-z]:[\\/]", target):
                continue  # External or absolute Windows paths are not checked.
            link_path = unquote(parsed.path)
            if not link_path:
                continue
            resolved = root / link_path.lstrip("/") if link_path.startswith("/") else path.parent / link_path
            if not resolved.exists():
                problems.append(f"ERROR {rel}:{number}: broken relative link {target}")
    return problems


def scan_sources(root: Path, documents: set[Path], extra_dirs: list[Path]) -> set[Path]:
    """Given documents, plus every .md under each document's top-level folder and --scan-dir."""
    sources = set(documents)
    folders = set(extra_dirs)
    for doc in documents:
        parts = doc.relative_to(root).parts
        if len(parts) > 1:
            folders.add(root / parts[0])
    for folder in folders:
        if folder.is_dir():
            sources.update(p.resolve() for p in folder.rglob("*.md") if p.is_file())
    return {p for p in sources if p.is_file() and p.is_relative_to(root)}


def id_problems(root: Path, sources: set[Path], patterns) -> tuple[list[str], list[str]]:
    definitions, mentions = defaultdict(list), defaultdict(list)
    errors, warnings = [], []
    for path in sorted(sources):
        rel = path.relative_to(root)
        content, failure = read_text(path)
        if failure is not None:
            warnings.append(f"WARNING {rel}: skipped in ID scan ({failure})")
            continue
        for number, line in visible_lines(content):
            declared = (
                patterns["table"].match(line)
                or patterns["item"].match(line.strip())
                or patterns["heading"].match(line)
            )
            if declared:
                definitions[declared.group(1)].append(f"{rel}:{number}")
            for match in patterns["any"].finditer(line):
                mentions[match.group(0)].append(f"{rel}:{number}")
    for ident, places in sorted(definitions.items()):
        if len(places) > 1:
            errors.append(f"ERROR duplicate definition {ident}: {', '.join(places)}")
    for ident, places in sorted(mentions.items()):
        if ident not in definitions:
            warnings.append(f"WARNING {places[0]}: {ident} is referenced but not defined in scanned files")
    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="DocFlow read-only checks: headings, {{placeholders}}, relative links, optional IDs.",
        epilog=(
            "ID definitions: an ID in the first table cell, '- ID: EXP-001', or a heading that "
            "starts with the ID ('## DEC-001 ...'). Every other occurrence is a reference, so "
            "reference tables should use links like [FR-001](requirements.md). "
            "ID scan covers the given files plus all .md files under each file's top-level "
            "folder (e.g. docs/, study/) and any --scan-dir. Not checked: reference-style links, "
            "images, anchors, remote URLs, meaning. Exit 0 = PASS or WARNING, 1 = BLOCKED."
        ),
    )
    parser.add_argument("--project-root", type=Path, required=True, help="project root directory")
    parser.add_argument("--check-ids", action="store_true", help="check duplicate and unresolved IDs")
    parser.add_argument("--id-prefixes", default=DEFAULT_PREFIXES,
                        help=f"comma-separated ID prefixes (default: {DEFAULT_PREFIXES})")
    parser.add_argument("--scan-dir", type=Path, action="append", default=[],
                        help="extra folder (relative to root) to include in the ID scan; repeatable")
    parser.add_argument("documents", nargs="+", type=Path, help="Markdown files, relative to the root or absolute")
    args = parser.parse_args(argv)

    root = args.project_root.expanduser().resolve()
    if not root.is_dir():
        print(f"BLOCKED: project root not found: {root}")
        return 1

    errors, warnings, selected = [], [], set()
    for doc in args.documents:
        path = (doc.expanduser() if doc.is_absolute() else root / doc).resolve()
        if not path.is_relative_to(root):
            errors.append(f"ERROR {path}: outside project root")
            continue
        selected.add(path)
        errors.extend(structure_problems(path, root))

    if args.check_ids:
        prefixes = [p.strip() for p in args.id_prefixes.split(",") if p.strip()]
        extra = [(root / d).resolve() for d in args.scan_dir]
        sources = scan_sources(root, selected, extra)
        id_errors, id_warnings = id_problems(root, sources, build_id_patterns(prefixes))
        errors.extend(id_errors)
        warnings.extend(id_warnings)

    for line in errors + warnings:
        print(line)
    if errors:
        print(f"BLOCKED: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    if warnings:
        print(f"WARNING: {len(warnings)} warning(s) to review; structural checks passed")
        return 0
    print(f"PASS: {len(selected)} document(s) checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
