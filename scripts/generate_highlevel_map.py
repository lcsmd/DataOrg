#!/usr/bin/env python3
"""
Produce a concise high-level map from a combined dirmap JSONL, excluding noise and OS files.
Outputs:
  - highlevel_map.md: human-friendly overview
  - highlevel_map.csv: aggregated rows (root, category, count, total_size_bytes)

Noise/system excluded:
  categories: random, os_system, applications
  paths containing SKIP_PATTERNS (Time Machine, caches, etc.)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from collections import defaultdict, Counter
from pathlib import Path
from typing import Dict, Tuple

SKIP_CATEGORIES = {"random", "os_system", "applications"}
SKIP_PATTERNS = [
    "/.Trash/",
    "/.cache/",
    "/node_modules/",
    "/__pycache__/",
    "/.TemporaryItems/",
    "/.Spotlight/",
    "/.fseventsd/",
    "/Time Machine/",
    "/.timemachine/",
    "/Volumes/Mac1 - Data/Volumes/",
    "/BOOTCAMP/",
    "/System/",
    "/private/var/",
    "/proc/",
    "/sys/",
    "/dev/",
]


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Generate high-level data map (noise-free)")
    ap.add_argument("--input", required=True, help="Path to combined dirmap JSONL")
    ap.add_argument("--out-dir", default="state/data_map", help="Output directory")
    ap.add_argument("--include-prefix", default="", help="Only include paths that start with this prefix (e.g., /Users/lawr)")
    ap.add_argument("--split-by-volume", action="store_true", help="Generate one map per volume under out-dir/volumes/<vol>/")
    return ap.parse_args()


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


def root_bucket(path: str) -> str:
    # Normalize some root-level groupings
    p = os.path.abspath(path)
    parts = p.strip(os.sep).split(os.sep)
    if not parts or parts == ['']:
        return "/"
    if parts[0] == "Users" and len(parts) >= 2:
        return f"/Users/{parts[1]}"
    if parts[0] == "Volumes" and len(parts) >= 2:
        return f"/Volumes/{parts[1]}"
    return f"/{parts[0]}"


def volume_root(path: str) -> str:
    p = os.path.abspath(path)
    parts = p.strip(os.sep).split(os.sep)
    if parts and parts[0] == "Volumes" and len(parts) >= 2:
        return f"/Volumes/{parts[1]}"
    return "/"  # system/root volume


def main() -> int:
    args = parse_args()
    in_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    agg: Dict[Tuple[str, str], Dict[str, int]] = defaultdict(lambda: {"count": 0, "size": 0})
    totals_by_root: Dict[str, int] = defaultdict(int)
    totals_by_cat: Dict[str, int] = defaultdict(int)
    vols_seen: Dict[str, int] = defaultdict(int)

    with in_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            path = str(obj.get("path", ""))
            if not path:
                continue
            if args.include_prefix and not path.startswith(args.include_prefix):
                continue
            cat = str(obj.get("category", "unknown"))
            size = int(obj.get("total_size", 0) or 0)

            if cat in SKIP_CATEGORIES:
                continue
            lower = path.lower()
            if any(pat.lower() in lower for pat in SKIP_PATTERNS):
                continue

            root = root_bucket(path)
            vol = volume_root(path)
            key = (root, cat)
            agg[key]["count"] += 1
            agg[key]["size"] += size
            totals_by_root[root] += size
            totals_by_cat[cat] += size
            vols_seen[vol] += size

    # Write CSV (all)
    csv_path = out_dir / "highlevel_map.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as cf:
        w = csv.writer(cf)
        w.writerow(["root", "category", "count", "total_size_bytes", "total_size"])
        # sort by root total size desc, then by category size desc
        def sort_key(item):
            (root, cat), data = item
            return (-totals_by_root[root], -data["size"], root, cat)
        for (root, cat), data in sorted(agg.items(), key=sort_key):
            w.writerow([root, cat, data["count"], data["size"], fmt_bytes(data["size"])])

    # Write Markdown (all)
    md_path = out_dir / "highlevel_map.md"
    lines = []
    lines.append("# High-level Data Map (noise-free)\n")
    grand_total = sum(totals_by_root.values())
    lines.append(f"Total size (filtered): {fmt_bytes(grand_total)}\n")

    # Roots summary
    lines.append("## By Root (top)\n")
    for root, sz in sorted(totals_by_root.items(), key=lambda x: -x[1])[:20]:
        lines.append(f"- {root}: {fmt_bytes(sz)}")
    lines.append("")

    # Categories summary
    lines.append("## By Category (top)\n")
    for cat, sz in sorted(totals_by_cat.items(), key=lambda x: -x[1])[:20]:
        lines.append(f"- {cat}: {fmt_bytes(sz)}")
    lines.append("")

    lines.append("See CSV: highlevel_map.csv for full breakdown by root+category.")
    md_path.write_text("\n".join(lines), encoding="utf-8")

    # Optionally split by volume
    if args.split_by_volume:
        vols_dir = out_dir / "volumes"
        vols_dir.mkdir(parents=True, exist_ok=True)
        # build maps filtered per volume
        for vol, _sz in sorted(vols_seen.items(), key=lambda x: -x[1]):
            vol_key = vol.replace("/", "_").strip("_") or "root"
            v_out = vols_dir / vol_key
            v_out.mkdir(parents=True, exist_ok=True)

            # aggregate only entries matching this volume
            v_agg: Dict[Tuple[str, str], Dict[str, int]] = defaultdict(lambda: {"count": 0, "size": 0})
            v_totals_by_root: Dict[str, int] = defaultdict(int)
            v_totals_by_cat: Dict[str, int] = defaultdict(int)

            for (root, cat), data in agg.items():
                if root.startswith(vol):
                    v_agg[(root, cat)] = data
                    v_totals_by_root[root] += data["size"]
                    v_totals_by_cat[cat] += data["size"]

            # CSV per volume
            v_csv = v_out / "highlevel_map.csv"
            with v_csv.open("w", newline="", encoding="utf-8") as cf2:
                w2 = csv.writer(cf2)
                w2.writerow(["root", "category", "count", "total_size_bytes", "total_size"])
                def v_sort_key(item):
                    (root, cat), data = item
                    return (-v_totals_by_root[root], -data["size"], root, cat)
                for (root, cat), data in sorted(v_agg.items(), key=v_sort_key):
                    w2.writerow([root, cat, data["count"], data["size"], fmt_bytes(data["size"])])

            # Markdown per volume
            v_md = v_out / "highlevel_map.md"
            v_lines = []
            v_lines.append(f"# High-level Data Map for {vol}\n")
            v_grand = sum(v_totals_by_root.values())
            v_lines.append(f"Total size (filtered): {fmt_bytes(v_grand)}\n")
            v_lines.append("## By Root (within volume)\n")
            for root, sz in sorted(v_totals_by_root.items(), key=lambda x: -x[1])[:20]:
                v_lines.append(f"- {root}: {fmt_bytes(sz)}")
            v_lines.append("")
            v_lines.append("## By Category (within volume)\n")
            for cat, sz in sorted(v_totals_by_cat.items(), key=lambda x: -x[1])[:20]:
                v_lines.append(f"- {cat}: {fmt_bytes(sz)}")
            v_lines.append("")
            v_lines.append("See CSV: highlevel_map.csv")
            v_md.write_text("\n".join(v_lines), encoding="utf-8")

    print(f"Wrote high-level map to {md_path} and {csv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
