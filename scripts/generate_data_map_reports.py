#!/usr/bin/env python3
"""
Generate comprehensive data map reports from a combined dirmap JSONL.

Inputs: JSONL produced by scan_folders.py or reclassify_dirmap.py with objects like:
  {"path": "/foo", "category": "photos", "confidence": 0.92, "total_size": 123456, "mtime_latest": 1700000000}

Outputs written under --out-dir (default: state/data_map/):
  - overview.md (category breakdown, key counts)
  - by_category.csv (category, count, total_size, avg_size)
  - top_dirs_by_size.csv (path, category, total_size, confidence) sorted desc by size
  - per_category_top.csv (category, path, total_size, confidence) top N per category
  - media_by_year.csv (year, photos_count, videos_count, audio_count)
  - unresolved_random.csv (random-like items to triage)

Usage:
  python3 scripts/generate_data_map_reports.py \
    --input state/dirmap_top.jsonl \
    --out-dir state/data_map \
    --per-category-top 50
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from collections import defaultdict, Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Tuple
import re

YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")


def infer_year(path: str, mtime_latest: float | int | None) -> str | None:
    m = YEAR_RE.search(path)
    if m:
        y = int(m.group(1))
        if 1970 <= y <= 2100:
            return str(y)
    if mtime_latest:
        try:
            import datetime as _dt
            return str(_dt.datetime.fromtimestamp(float(mtime_latest)).year)
        except Exception:
            return None
    return None


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Generate comprehensive data map reports")
    ap.add_argument("--input", required=True, help="Path to combined dirmap JSONL")
    ap.add_argument("--out-dir", default="state/data_map", help="Directory to write reports")
    ap.add_argument("--per-category-top", type=int, default=50, help="Top N per category by size")
    return ap.parse_args()


def load_rows(in_path: Path) -> List[dict]:
    rows: List[dict] = []
    with in_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows.append(obj)
    return rows


def fmt_bytes(n: int | float | None) -> str:
    if not n or n <= 0:
        return "0 B"
    n = float(n)
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    i = 0
    while n >= 1024 and i < len(units) - 1:
        n /= 1024.0
        i += 1
    return f"{n:.2f} {units[i]}"


def write_csv(path: Path, headers: List[str], rows: Iterable[Iterable]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for r in rows:
            w.writerow(r)


def main() -> int:
    args = parse_args()
    in_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = load_rows(in_path)

    # Aggregations
    by_cat_count: Counter = Counter()
    by_cat_size: Dict[str, int] = defaultdict(int)

    media_year_counts: Dict[str, Counter] = defaultdict(Counter)  # year -> cat -> count

    top_dirs: List[Tuple[int, str, str, float]] = []  # (size, path, category, confidence)
    per_cat_paths: Dict[str, List[Tuple[int, str, float]]] = defaultdict(list)  # cat -> [(size, path, conf)]

    unresolved_rows: List[dict] = []

    for obj in rows:
        path = str(obj.get("path", ""))
        if not path:
            continue
        cat = str(obj.get("category", "unknown"))
        conf = float(obj.get("confidence", 0.0))
        size = int(obj.get("total_size", 0) or 0)
        mtime = float(obj.get("mtime_latest", 0.0) or 0.0)

        by_cat_count[cat] += 1
        by_cat_size[cat] += size

        if cat in ("photos", "videos", "audio"):
            y = infer_year(path, mtime)
            if y:
                media_year_counts[y][cat] += 1

        # Build tops
        top_dirs.append((size, path, cat, conf))
        per_cat_paths[cat].append((size, path, conf))

        # Unresolved/random for triage
        if cat in ("random", "unknown") or (conf < 0.4 and cat not in ("applications", "os_system")):
            unresolved_rows.append(obj)

    # Write by_category.csv
    by_category_rows = []
    for cat in sorted(by_cat_count, key=lambda k: (-(by_cat_size[k]), -by_cat_count[k], k)):
        cnt = by_cat_count[cat]
        sz = by_cat_size[cat]
        avg = sz / cnt if cnt else 0
        by_category_rows.append([cat, cnt, sz, fmt_bytes(sz), f"{avg:.0f}", fmt_bytes(avg)])
    write_csv(out_dir / "by_category.csv", ["category", "count", "total_size_bytes", "total_size", "avg_size_bytes", "avg_size"], by_category_rows)

    # Write top_dirs_by_size.csv
    top_dirs.sort(key=lambda t: t[0], reverse=True)
    write_csv(out_dir / "top_dirs_by_size.csv", ["path", "category", "total_size_bytes", "total_size", "confidence"],
              ([p, c, s, fmt_bytes(s), round(conf, 3)] for s, p, c, conf in top_dirs[:1000]))

    # Write per_category_top.csv
    per_cat_rows: List[List] = []
    for cat, lst in per_cat_paths.items():
        lst.sort(key=lambda t: t[0], reverse=True)
        for s, p, conf in lst[:args.per_category_top]:
            per_cat_rows.append([cat, p, s, fmt_bytes(s), round(conf, 3)])
    per_cat_rows.sort(key=lambda r: (r[0], -int(r[2])))
    write_csv(out_dir / "per_category_top.csv", ["category", "path", "total_size_bytes", "total_size", "confidence"], per_cat_rows)

    # Write media_by_year.csv
    years_sorted = sorted(media_year_counts.keys())
    media_rows = []
    for y in years_sorted:
        counts = media_year_counts[y]
        media_rows.append([y, counts.get("photos", 0), counts.get("videos", 0), counts.get("audio", 0)])
    write_csv(out_dir / "media_by_year.csv", ["year", "photos", "videos", "audio"], media_rows)

    # Write unresolved_random.csv
    write_csv(out_dir / "unresolved_random.csv", ["path", "category", "confidence"],
              ([r.get("path", ""), r.get("category", ""), round(float(r.get("confidence", 0.0)), 3)] for r in unresolved_rows))

    # Overview markdown
    overview = out_dir / "overview.md"
    total_dirs = len(rows)
    total_size = sum(by_cat_size.values())
    md_lines = []
    md_lines.append(f"# Data Map Overview\n")
    md_lines.append(f"Total directories: {total_dirs}")
    md_lines.append(f"\nTotal size (sum of directory totals): {fmt_bytes(total_size)}\n")
    md_lines.append("## Category Breakdown\n")
    md_lines.append("See: by_category.csv\n")
    md_lines.append("## Largest Directories\n")
    md_lines.append("See: top_dirs_by_size.csv\n")
    md_lines.append("## Top N Per Category\n")
    md_lines.append("See: per_category_top.csv\n")
    md_lines.append("## Media By Year\n")
    md_lines.append("See: media_by_year.csv\n")
    md_lines.append("## Unresolved / Needs Review\n")
    md_lines.append("See: unresolved_random.csv\n")
    overview.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Wrote reports to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
