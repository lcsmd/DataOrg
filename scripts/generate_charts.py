#!/usr/bin/env python3
"""
Generate charts from a directory map JSONL produced by scan_folders.py.

Outputs (PNG):
- category_sizes_bar.png: Total size by category
- top_dirs_bar.png: Top N directories by size

Usage:
  python3 scripts/generate_charts.py --input state/dirmap_full.jsonl --outdir state/data_map --top 30
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate charts from dirmap JSONL")
    p.add_argument("--input", required=True, help="Path to JSONL produced by scan_folders.py")
    p.add_argument("--outdir", required=True, help="Output directory to write PNG charts")
    p.add_argument("--top", type=int, default=30, help="Top N directories by size to chart")
    return p.parse_args()


def human_bytes_si(n: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB", "PB"]:
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} EB"


def main() -> int:
    args = parse_args()
    inp = Path(args.input)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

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

    # Sort by size
    rows.sort(key=lambda x: int(x.get("size_bytes", 0)), reverse=True)
    top = rows[: max(1, args.top)]

    # Try to import matplotlib lazily and provide a helpful error if unavailable
    try:
        import matplotlib
        matplotlib.use("Agg")  # headless
        import matplotlib.pyplot as plt
    except Exception as e:
        msg = (
            "matplotlib is required to generate charts but isn't available. "
            "Install it (e.g., pip install matplotlib) and rerun this script.\n"
            f"Import error: {e}"
        )
        (outdir / "CHARTS_NOT_GENERATED.txt").write_text(msg, encoding="utf-8")
        print(msg)
        return 1

    # Chart 1: Category sizes (bar)
    cats_sorted = sorted(cat_sizes.items(), key=lambda x: x[1], reverse=True)
    labels = [c for c, _ in cats_sorted]
    sizes = [s for _, s in cats_sorted]
    sizes_gb = [s / (1024 ** 3) for s in sizes]

    plt.figure(figsize=(12, max(4, 0.35 * len(labels))))
    bars = plt.barh(labels, sizes_gb, color="#4C78A8")
    plt.xlabel("Size (GB)")
    plt.title("Total Size by Category")
    # Annotate bars
    for bar, val in zip(bars, sizes):
        plt.text(bar.get_width(), bar.get_y() + bar.get_height() / 2,
                 human_bytes_si(int(val)), va='center', ha='left', fontsize=8)
    plt.tight_layout()
    out_path1 = outdir / "category_sizes_bar.png"
    plt.savefig(out_path1, dpi=150)
    plt.close()

    # Chart 2: Top N directories (bar)
    top_labels = [r.get("path", "?") for r in top]
    top_sizes_gb = [int(r.get("size_bytes", 0)) / (1024 ** 3) for r in top]

    plt.figure(figsize=(12, max(4, 0.35 * len(top_labels))))
    bars2 = plt.barh(top_labels, top_sizes_gb, color="#F58518")
    plt.xlabel("Size (GB)")
    plt.title(f"Top {len(top)} Directories by Size")
    # Annotate
    for bar, r in zip(bars2, top):
        plt.text(bar.get_width(), bar.get_y() + bar.get_height() / 2,
                 f"{r.get('category','unknown')} ({r.get('confidence',0):.2f})",
                 va='center', ha='left', fontsize=8)
    plt.tight_layout()
    out_path2 = outdir / "top_dirs_bar.png"
    plt.savefig(out_path2, dpi=150)
    plt.close()

    print(f"Wrote charts: {out_path1}, {out_path2}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
