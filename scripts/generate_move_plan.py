#!/usr/bin/env python3
"""
Generate a DRY-RUN move plan CSV from a directory map (JSONL) produced by scan_folders.py
or reclassify_dirmap.py. No filesystem access is required. This only maps source -> target.

- Reads JSONL with fields: path, category, confidence, mtime_latest, etc.
- Applies simple routing rules per category to a destination root (e.g., /data)
- Adds safety and review flags (e.g., skip low confidence, skip apps)
- Emits CSV with columns: source_path, target_path, category, confidence, action, reason

Usage:
  python3 scripts/generate_move_plan.py \
    --input state/dirmap_top.jsonl \
    --dest-root /data \
    --out state/move_plan.csv \
    --min-confidence 0.5
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

CATEGORY_FOLDERS = {
    "legal": "legal",
    "medical_records": "medical",
    "finance": "finance",
    "insurance": "finance/insurance",
    "identity": "identity",
    "photos": "photos",
    "videos": "videos",
    "audio": "audio",
    "books_articles": "books_articles",
    "office_docs": "office",
    "code_projects": "code",
    "archives": "archives",
    "applications": None,  # skip
    # user special-interest categories map to their own top-level
    "conserve": "conserve",
    "psychiatry": "psychiatry",
    "ai": "ai",
    "computer_science": "computer_science",
    "medicine": "medicine",
    "estate": "estate",
    "correspondence": "correspondence",
    "memorabilia": "memorabilia",
    "writing": "writing",
    # fallback
    "random": "misc",
    "unknown": "misc",
}

YEAR_RE = re.compile(r"(?<!\d)(19\d{2}|20\d{2})(?!\d)")


# Skip patterns to reduce noise and system clutter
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
    "/Volumes/Mac1 - Data/Volumes/",  # nested volume mirrors
    "/BOOTCAMP/",
    "/System/",
    "/private/var/",
    "/proc/",
    "/sys/",
    "/dev/",
]


def infer_year_from_path(path: str) -> str | None:
    m = YEAR_RE.search(path)
    if m:
        y = int(m.group(1))
        if 1970 <= y <= 2100:
            return str(y)
    return None


def decide_destination(dest_root: str, src_path: str, category: str, mtime_latest: float) -> Tuple[str | None, str]:
    # Skip anything already under dest_root to prevent loops
    if os.path.abspath(src_path).startswith(os.path.abspath(dest_root) + os.sep):
        return None, "already_under_dest"

    folder = CATEGORY_FOLDERS.get(category, "misc")
    if folder is None:
        return None, "category_skipped"

    # Per-category refinements
    subparts: List[str] = []
    if category in ("photos", "videos", "audio"):
        # Try year from path; fall back to mtime year
        y = infer_year_from_path(src_path)
        if not y and mtime_latest:
            try:
                import datetime as _dt
                y = str(_dt.datetime.fromtimestamp(float(mtime_latest)).year)
            except Exception:
                y = None
        if y:
            subparts.append(y)
    elif category == "code_projects":
        subparts.append(os.path.basename(src_path) or "project")
    elif category in ("legal", "medical_records", "finance", "insurance", "identity", "estate", "correspondence"):
        # Cluster under category directly; later we can add person/entity routing
        pass
    # user-defined categories map flat for now

    parts = [dest_root, folder] + subparts
    target = os.path.join(*parts)
    return target, "ok"


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Generate dry-run move plan from dirmap JSONL")
    ap.add_argument("--input", required=True, help="Path to combined dirmap JSONL")
    ap.add_argument("--dest-root", required=True, help="Destination root, e.g., /data")
    ap.add_argument("--out", required=True, help="CSV path for the plan")
    ap.add_argument("--min-confidence", type=float, default=0.5, help="Minimum confidence to auto-move; below -> review")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    in_path = Path(args.input)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with in_path.open("r", encoding="utf-8") as inf, out_path.open("w", newline="", encoding="utf-8") as outf:
        writer = csv.writer(outf)
        writer.writerow(["source_path", "target_path", "category", "confidence", "action", "reason"])

        for line in inf:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            src = str(obj.get("path", ""))
            if not src:
                continue
            cat = str(obj.get("category", "unknown"))
            conf = float(obj.get("confidence", 0.0))
            mtime = float(obj.get("mtime_latest", 0.0))

            # Safety: skip system-y and virtual paths just in case
            lower = src.lower()
            if any(seg.lower() in lower for seg in SKIP_PATTERNS):
                writer.writerow([src, "", cat, conf, "skip", "noisy_or_system_path"])
                continue

            # Auto-skip low-signal categories
            if cat in ("random", "os_system", "applications"):
                writer.writerow([src, "", cat, conf, "skip", "category_skipped"])
                continue

            target, reason = decide_destination(args.dest_root, src, cat, mtime)
            if target is None:
                writer.writerow([src, "", cat, conf, "skip", reason])
                continue

            action = "move" if conf >= args.min_confidence else "review"

            writer.writerow([src, target, cat, round(conf, 3), action, reason])

    print(f"Wrote move plan CSV to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
