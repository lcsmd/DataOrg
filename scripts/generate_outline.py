#!/usr/bin/env python3
"""
Generate a human-readable Markdown outline of the data map.

- Groups by volume -> root bucket -> category
- Shows counts and human-readable sizes
- Excludes noisy/system categories and paths (same filters as high-level map)

Outputs:
  - state/data_map/outline.md
  - state/data_map/volumes/<vol>/outline.md (per-volume)
"""
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Dict, Tuple

SKIP_CATEGORIES = {"random", "os_system", "applications"}
SKIP_PATTERNS = [
    "/.Trash/",
    "/.cache/",
    "/node_modules/",
    "/__pycache__",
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


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Generate readable Markdown outline for data map")
    ap.add_argument("--input", required=True, help="Path to combined dirmap JSONL")
    ap.add_argument("--out-dir", default="state/data_map", help="Output directory for outline")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    in_path = Path(args.input)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # volume -> root -> cat -> {count, size}
    tree: Dict[str, Dict[str, Dict[str, Dict[str, int]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: {"count":0, "size":0})))
    totals_vol: Dict[str, int] = defaultdict(int)
    totals_root: Dict[str, int] = defaultdict(int)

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
            cat = str(obj.get("category", "unknown"))
            size = int(obj.get("total_size", 0) or 0)

            if cat in SKIP_CATEGORIES:
                continue
            lower = path.lower()
            if any(pat.lower() in lower for pat in SKIP_PATTERNS):
                continue

            vol = volume_root(path)
            root = root_bucket(path)
            node = tree[vol][root][cat]
            node["count"] += 1
            node["size"] += size
            totals_vol[vol] += size
            totals_root[root] += size

    # Global outline
    outline_path = out_dir / "outline.md"
    lines = []
    lines.append("# Data Map Outline\n")
    lines.append("(Noise/system excluded)\n")
    for vol, _sz in sorted(totals_vol.items(), key=lambda x: -x[1]):
        lines.append(f"- {vol} — {fmt_bytes(totals_vol[vol])}")
        # roots under this volume
        roots = tree[vol]
        for root, _rsz in sorted(((r, sum(c["size"] for c in cats.values())) for r, cats in roots.items()), key=lambda x: -x[1]):
            lines.append(f"  - {root} — {fmt_bytes(_rsz)}")
            cats = roots[root]
            for cat, data in sorted(cats.items(), key=lambda kv: -kv[1]["size"]):
                lines.append(f"    - {cat}: {fmt_bytes(data['size'])} ({data['count']} dirs)")
    outline_path.write_text("\n".join(lines)+"\n", encoding="utf-8")

    # Per-volume outlines
    vols_dir = out_dir / "volumes"
    vols_dir.mkdir(parents=True, exist_ok=True)
    for vol, roots in tree.items():
        vdir = vols_dir / (vol.replace("/", "_").strip("_") or "root")
        vdir.mkdir(parents=True, exist_ok=True)
        vpath = vdir / "outline.md"
        vlines = []
        vlines.append(f"# Outline for {vol}\n")
        vlines.append(f"Total: {fmt_bytes(totals_vol[vol])}\n")
        for root, _rsz in sorted(((r, sum(c["size"] for c in cats.values())) for r, cats in roots.items()), key=lambda x: -x[1]):
            vlines.append(f"- {root} — {fmt_bytes(_rsz)}")
            cats = roots[root]
            for cat, data in sorted(cats.items(), key=lambda kv: -kv[1]["size"]):
                vlines.append(f"  - {cat}: {fmt_bytes(data['size'])} ({data['count']} dirs)")
        vpath.write_text("\n".join(vlines)+"\n", encoding="utf-8")

    print(f"Wrote outline to {outline_path} and per-volume outlines under {vols_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
