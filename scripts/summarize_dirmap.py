#!/usr/bin/env python3
"""
Summarize a directory map JSONL produced by scan_folders.py.
Outputs:
- Top N directories by size
- Category distribution
- Optional CSV export

Usage:
  python3 scripts/summarize_dirmap.py --input state/dirmap.jsonl --top 50 --out state/dirmap_summary.md
  python3 scripts/summarize_dirmap.py --input state/dirmap.jsonl --csv state/dirmap_top.csv --top 200
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Summarize dirmap JSONL")
    p.add_argument("--input", required=True, help="Path to JSONL produced by scan_folders.py")
    p.add_argument("--top", type=int, default=50, help="How many top directories to list by size")
    p.add_argument("--out", default=None, help="Optional Markdown output path")
    p.add_argument("--csv", default=None, help="Optional CSV output path for top directories")
    return p.parse_args()


def human_bytes(n: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} EB"


def main() -> int:
    args = parse_args()
    inp = Path(args.input)
    if not inp.exists():
        raise SystemExit(f"Input not found: {inp}")

    rows: List[Dict] = []
    cat_sizes: Dict[str, int] = {}

    with inp.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows.append(obj)
            cat = obj.get("category", "unknown") or "unknown"
            cat_sizes[cat] = cat_sizes.get(cat, 0) + int(obj.get("size_bytes", 0))

    rows.sort(key=lambda x: int(x.get("size_bytes", 0)), reverse=True)
    top = rows[: max(1, args.top)]

    md_lines: List[str] = []
    md_lines.append("# Directory Map Summary")
    md_lines.append("")
    md_lines.append("## Top directories by size")
    md_lines.append("")
    md_lines.append("| Rank | Size | Files | Dirs | Category | Path |")
    md_lines.append("|---:|---:|---:|---:|:--|:--|")
    for i, r in enumerate(top, 1):
        md_lines.append(
            f"| {i} | {human_bytes(int(r.get('size_bytes', 0)))} | {int(r.get('files', 0))} | {int(r.get('dirs', 0))} | {r.get('category', 'unknown')} ({r.get('confidence', 0):.2f}) | {r.get('path')} |"
        )
    md_lines.append("")
    md_lines.append("## Size by category")
    md_lines.append("")
    total = sum(cat_sizes.values()) or 1
    for cat, sz in sorted(cat_sizes.items(), key=lambda x: x[1], reverse=True):
        pct = 100.0 * sz / total
        md_lines.append(f"- {cat}: {human_bytes(sz)} ({pct:.1f}%)")

    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text("\n".join(md_lines), encoding="utf-8")
        print(f"Wrote Markdown summary to {outp}")
    else:
        print("\n".join(md_lines))

    if args.csv:
        import csv

        csvp = Path(args.csv)
        csvp.parent.mkdir(parents=True, exist_ok=True)
        with csvp.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["rank", "size_bytes", "files", "dirs", "category", "confidence", "path"])
            for i, r in enumerate(top, 1):
                w.writerow([
                    i,
                    int(r.get("size_bytes", 0)),
                    int(r.get("files", 0)),
                    int(r.get("dirs", 0)),
                    r.get("category", "unknown"),
                    r.get("confidence", 0.0),
                    r.get("path"),
                ])
        print(f"Wrote CSV to {csvp}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
