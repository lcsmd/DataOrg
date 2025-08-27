#!/usr/bin/env python3
"""
Folder scanner: builds a directory map with child counts and approximate sizes.
- Cross-platform defaults (macOS, Linux)
- Outputs JSON Lines (one JSON object per directory)
- Skips symlinks by default to avoid cycles
- Handles permission errors gracefully

Metrics per directory (recursive):
- path: absolute path of the directory
- depth: depth from the scan root
- immediate_children: count of direct entries (files + dirs)
- files: total number of files under this directory (recursive)
- dirs: total number of subdirectories under this directory (recursive)
- size_bytes: total size of files (recursive)
- mtime_latest: latest modification time (epoch seconds) among contained files/dirs

Usage examples:
  python3 scripts/scan_folders.py --output state/dirmap.jsonl
  python3 scripts/scan_folders.py --roots / /Volumes --output state/dirmap.jsonl --exclude '*/Library/*' '*/System/*'
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import sys
import time
from dataclasses import dataclass, field
import hashlib
import re
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple


@dataclass
class DirStats:
    path: str
    depth: int
    immediate_children: int = 0
    files: int = 0
    dirs: int = 0
    size_bytes: int = 0
    mtime_latest: float = 0.0
    # Classification fields
    category: str = "unknown"
    confidence: float = 0.0
    _sample_ext_counts: Dict[str, int] = field(default_factory=dict, repr=False)
    _sample_keyword_counts: Dict[str, int] = field(default_factory=dict, repr=False)
    _sampled_files: int = 0

    def to_json(self) -> str:
        return json.dumps(
            {
                "path": self.path,
                "depth": self.depth,
                "immediate_children": self.immediate_children,
                "files": self.files,
                "dirs": self.dirs,
                "size_bytes": self.size_bytes,
                "mtime_latest": self.mtime_latest,
                "category": self.category,
                "confidence": round(self.confidence, 3),
                "evidence": {
                    "top_exts": sorted(self._sample_ext_counts.items(), key=lambda x: (-x[1], x[0]))[:5],
                    "top_keywords": sorted(self._sample_keyword_counts.items(), key=lambda x: (-x[1], x[0]))[:7],
                    "sampled_files": self._sampled_files,
                },
            },
            ensure_ascii=False,
        )


def default_roots() -> List[str]:
    if sys.platform == "darwin":
        return ["/", "/Volumes", "/Users"]
    # linux and others
    roots = ["/", "/mnt", "/media", "/home"]
    return [r for r in roots if os.path.exists(r)]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Scan directories and summarize sizes")
    p.add_argument("--roots", nargs="*", default=None, help="Root directories to scan")
    p.add_argument("--output", required=True, help="Path to JSONL output file")
    p.add_argument("--exclude", nargs="*", default=[], help="Glob patterns to exclude (matched against absolute paths)")
    p.add_argument("--follow-symlinks", action="store_true", help="Follow directory symlinks (risk cycles)")
    p.add_argument("--max-depth", type=int, default=None, help="Optional maximum depth relative to roots")
    p.add_argument("--quiet", action="store_true", help="Suppress progress printing")
    p.add_argument("--progress-interval", type=int, default=2000, help="Print a progress line every N directories when not quiet")
    p.add_argument("--sample-rate", type=float, default=0.2, help="Max fraction of files to sample per directory (0-0.2)")
    p.add_argument("--sample-cap", type=int, default=200, help="Cap on number of sampled files per directory")
    p.add_argument("--skip-app-bundles", action="store_true", default=True, help="On macOS, do not descend into *.app bundles; label them as applications")
    p.add_argument("--names-file", default=None, help="Optional file with person/entity names (one per line) to boost classification")
    p.add_argument("--extra-keywords-file", default=None, help="Optional JSON or text file with extra keywords per category")
    p.add_argument("--resume-from", default=None, help="Optional existing JSONL to resume from; previously written paths will be skipped entirely")
    return p.parse_args()


def is_excluded(path: str, exclude_patterns: List[str]) -> bool:
    if not exclude_patterns:
        return False
    return any(fnmatch.fnmatch(path, pat) for pat in exclude_patterns)


def safe_scandir(path: str) -> Iterator[os.DirEntry]:
    try:
        with os.scandir(path) as it:
            for entry in it:
                yield entry
    except (PermissionError, FileNotFoundError, OSError):
        return


STOPWORDS: Set[str] = set(
    "the a an and or for of to in on at by with from as into over under within without is are was were be been being this that these those it its your my our their but not no yes".split()
)

KEYWORD_RE = re.compile(r"[A-Za-z0-9]{3,}")


def should_sample(file_path: str, sample_rate: float, cap: int, current_count: int) -> bool:
    if current_count >= cap:
        return False
    # Deterministic hash-based sampling
    h = hashlib.md5(file_path.encode("utf-8", errors="ignore")).digest()[0]
    return (h / 255.0) < sample_rate


def add_sample(ds: DirStats, file_path: str) -> None:
    ds._sampled_files += 1
    name = os.path.basename(file_path).lower()
    # Extension
    ext = os.path.splitext(name)[1].lstrip('.')
    if ext:
        ds._sample_ext_counts[ext] = ds._sample_ext_counts.get(ext, 0) + 1
    # Keywords from name
    for tok in KEYWORD_RE.findall(name):
        if tok in STOPWORDS:
            continue
        ds._sample_keyword_counts[tok] = ds._sample_keyword_counts.get(tok, 0) + 1


def classify(ds: DirStats) -> None:
    path_l = ds.path.lower()
    ext = ds._sample_ext_counts
    kw = ds._sample_keyword_counts

    scores: Dict[str, float] = {}

    def bump(cat: str, val: float):
        scores[cat] = scores.get(cat, 0.0) + val

    # Location-based hints
    if path_l.startswith("/system") or "/system/" in path_l or "/private/" in path_l:
        bump("os_system", 5)
    if path_l.startswith("/applications") or "/applications/" in path_l or "app" in kw:
        bump("applications", 3)
    if any(seg in path_l for seg in ["/library/", "/usr/", "/bin/", "/sbin/"]):
        bump("os_system", 2)

    # Extension-driven (MIME-ish hints)
    media_video = {"mp4", "mov", "mkv", "avi", "wmv", "flv", "m4v"}
    media_audio = {"mp3", "wav", "flac", "aac", "m4a", "ogg"}
    media_image = {"jpg", "jpeg", "png", "gif", "tiff", "bmp", "heic", "raw", "nef", "cr2"}
    books = {"pdf", "epub", "mobi", "azw", "djvu"}
    code = {"py", "js", "ts", "go", "rs", "java", "c", "cpp", "h", "hpp", "cs", "rb", "php", "sh", "sql", "ipynb"}
    archives = {"zip", "tar", "gz", "tgz", "bz2", "xz", "7z", "rar"}
    office = {"doc", "docx", "xls", "xlsx", "ppt", "pptx", "pages", "numbers", "key"}

    def sum_ext(e: Set[str]) -> int:
        return sum(ext.get(x, 0) for x in e)

    v, a, i = sum_ext(media_video), sum_ext(media_audio), sum_ext(media_image)
    b = sum_ext(books)
    c = sum_ext(code)
    z = sum_ext(archives)
    o = sum_ext(office)

    if v:
        bump("videos", v * 2)
    if a:
        bump("audio", a * 1.5)
    if i:
        bump("photos", i * 1.8)
    if b:
        bump("books_articles", b * 1.7)
    if c:
        bump("code_projects", c * 1.6)
    if z:
        bump("archives", z * 1.2)
    if o:
        bump("office_docs", o * 1.3)

    # Keyword-driven (legal/medical/etc.) – expanded
    kw_multi = {
        "legal": [
            "legal", "contract", "agreement", "nda", "estate", "will", "trust", "deed", "mortgage",
            "policy", "claim", "claims", "subpoena", "court", "settlement", "attorney", "notary",
            "passport", "visa"
        ],
        "medical_records": [
            "medical", "record", "records", "chart", "lab", "radiology", "mri", "ct", "xray", "imaging",
            "prescription", "hipaa", "icd", "cpt", "rx", "immunization"
        ],
        "finance": [
            "invoice", "receipt", "bank", "statement", "tax", "irs", "w2", "1099", "payroll", "financ",
            "brokerage", "401k", "ira", "equity", "option", "robinhood", "schwab", "fidelity"
        ],
        "photos": ["photos", "camera", "dcim"],
        "applications": ["app", "application", "bundle"],
        "books_articles": ["article", "paper", "ebook", "book", "journal"],
        "insurance": ["insurance", "policy", "claim", "claims", "benefit", "benefits"],
        "identity": ["passport", "visa", "ssn", "social", "driver", "license", "idcard", "id"]
    }
    # Merge in any configured extra keywords per category
    try:
        for cat, toks in GLOBAL_EXTRA_KEYWORDS.items():
            base = kw_multi.setdefault(cat, [])
            for t in toks:
                if t not in base:
                    base.append(t)
    except NameError:
        pass
    for cat, toks in kw_multi.items():
        bumps = sum(kw.get(t, 0) for t in toks)
        if bumps:
            bump(cat, float(bumps))

    # People/entity names hint list (can be extended via --names-file)
    name_keywords = GLOBAL_NAME_KEYWORDS
    name_hits = sum(kw.get(n, 0) for n in name_keywords)
    if name_hits and (kw.get("medical", 0) or kw.get("record", 0)):
        bump("medical_records", 2 + name_hits * 0.5)
    if name_hits and (kw.get("legal", 0) or kw.get("estate", 0)):
        bump("legal", 2 + name_hits * 0.5)

    if not scores:
        ds.category = "random"
        ds.confidence = 0.2
        return

    # Select best score and normalize confidence
    best_cat, best_score = max(scores.items(), key=lambda x: x[1])
    total = sum(scores.values())
    conf = best_score / total if total > 0 else 0.0
    ds.category = best_cat
    ds.confidence = min(0.99, max(0.05, conf))


def scan_root(root: str, exclude: List[str], follow_symlinks: bool, max_depth: Optional[int], quiet: bool, out_fh, sample_rate: float, sample_cap: int, progress_interval: int, skip_app_bundles: bool, resume_skip: Set[str]) -> None:
    root = os.path.abspath(root)
    if is_excluded(root, exclude) or not os.path.isdir(root):
        return

    # We do a DFS with post-order aggregation
    stack: List[Tuple[str, int, bool]] = [(root, 0, False)]  # (path, depth, visited)
    stats: Dict[str, DirStats] = {}

    processed_dirs = 0
    start_time = time.time()
    while stack:
        path, depth, visited = stack.pop()
        # Resume support: skip entire subtree if root dir already emitted previously
        if path in resume_skip:
            continue
        if max_depth is not None and depth > max_depth:
            # Still need to record the directory entry itself
            if path not in stats:
                stats[path] = DirStats(path=path, depth=depth)
            continue

        if not visited:
            if is_excluded(path, exclude):
                continue
            # First visit: push marker then children
            stack.append((path, depth, True))
            entries = list(safe_scandir(path))
            # Initialize stats
            ds = stats.get(path) or DirStats(path=path, depth=depth)
            ds.immediate_children = len(entries)
            stats[path] = ds

            for e in entries:
                try:
                    if e.is_symlink() and not follow_symlinks:
                        continue
                    if e.is_dir(follow_symlinks=follow_symlinks):
                        # Special-case macOS application bundles (*.app): treat as app, don't descend (size left 0)
                        name_lower = e.name.lower()
                        if sys.platform == "darwin" and name_lower.endswith(".app") and skip_app_bundles:
                            app_ds = DirStats(path=e.path, depth=depth + 1)
                            app_ds.category = "applications"
                            app_ds.confidence = 0.95
                            out_fh.write(app_ds.to_json() + "\n")
                            continue
                        stack.append((e.path, depth + 1, False))
                    elif e.is_file(follow_symlinks=False):
                        # Accumulate file info immediately to parent; full aggregation when we pop
                        try:
                            st = e.stat(follow_symlinks=False)
                            ds.size_bytes += st.st_size
                            ds.files += 1
                            if st.st_mtime > ds.mtime_latest:
                                ds.mtime_latest = st.st_mtime
                            # Sampling for classification (immediate files in this directory)
                            if should_sample(e.path, min(0.2, max(0.0, sample_rate)), sample_cap, ds._sampled_files):
                                add_sample(ds, e.path)
                        except (PermissionError, FileNotFoundError, OSError):
                            continue
                except (PermissionError, FileNotFoundError, OSError):
                    continue
        else:
            # Post-order: aggregate children into parent
            ds = stats[path]
            # Aggregate child directories into this directory
            entries = list(safe_scandir(path))
            for e in entries:
                try:
                    if e.is_symlink() and not follow_symlinks:
                        continue
                    if e.is_dir(follow_symlinks=follow_symlinks):
                        child_path = e.path
                        child = stats.get(child_path)
                        if child:
                            ds.size_bytes += child.size_bytes
                            ds.files += child.files
                            ds.dirs += 1 + child.dirs
                            if child.mtime_latest > ds.mtime_latest:
                                ds.mtime_latest = child.mtime_latest
                except (PermissionError, FileNotFoundError, OSError):
                    continue
            # If no samples at this level but many children, inherit dominant child category
            if ds._sampled_files == 0:
                # Look at children categories
                cat_counts: Dict[str, int] = {}
                for e in entries:
                    try:
                        if e.is_dir(follow_symlinks=follow_symlinks):
                            child = stats.get(e.path)
                            if child and child.category != "unknown":
                                cat_counts[child.category] = cat_counts.get(child.category, 0) + 1
                    except Exception:
                        continue
                if cat_counts:
                    best_cat = max(cat_counts.items(), key=lambda x: x[1])[0]
                    ds.category = best_cat
                    ds.confidence = 0.4
                else:
                    classify(ds)
            else:
                classify(ds)
            # Emit JSONL
            out_fh.write(ds.to_json() + "\n")
            processed_dirs += 1
            if not quiet and progress_interval > 0 and (processed_dirs % progress_interval == 0):
                elapsed = max(1e-6, time.time() - start_time)
                rate = processed_dirs / elapsed
                print(f"[progress] root={root} processed={processed_dirs} rate={rate:.1f} dirs/s last={path}")
            if not quiet and ds.depth == 0:
                print(f"Scanned root {ds.path}: children={ds.immediate_children} size={ds.size_bytes/1e9:.2f} GB")


def main() -> int:
    args = parse_args()
    roots = args.roots if args.roots else default_roots()

    # Reasonable default excludes to reduce noise/permissions
    default_excludes = [
        "*/.git/*",
        "*/.Trash/*",
        "*/.cache/*",
        "*/node_modules/*",
        "*/__pycache__/*",
        "*/build/*",
        "*/dist/*",
        "*/venv/*",
        "*/.venv/*",
        "*/env/*",
        "*/Pods/*",
        "*/DerivedData/*",
        "*/System/*",  # macOS
        "*/private/var/*",  # macOS hot areas
        "*/proc/*",  # linux
        "*/sys/*",   # linux
        "*/dev/*",   # linux devices
    ]
    exclude = default_excludes + list(args.exclude)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Load names file if provided
    global GLOBAL_NAME_KEYWORDS
    GLOBAL_NAME_KEYWORDS = ["mary", "sullivan", "john", "doe", "jane", "smith"]
    if args.names_file:
        try:
            with open(args.names_file, "r", encoding="utf-8") as fh:
                for line in fh:
                    name = line.strip().lower()
                    if name and name not in GLOBAL_NAME_KEYWORDS:
                        GLOBAL_NAME_KEYWORDS.append(name)
        except Exception:
            pass

    # Load extra keywords file if provided (JSON: {category: ["kw", ...]} or newline text: "category,keyword")
    global GLOBAL_EXTRA_KEYWORDS
    GLOBAL_EXTRA_KEYWORDS = {}
    if args.extra_keywords_file and Path(args.extra_keywords_file).exists():
        try:
            text = Path(args.extra_keywords_file).read_text(encoding="utf-8")
            data = None
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                data = {}
                for line in text.splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = [p.strip() for p in line.split(",", 1)]
                    if len(parts) == 2 and parts[0] and parts[1]:
                        data.setdefault(parts[0], []).append(parts[1])
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, list):
                        GLOBAL_EXTRA_KEYWORDS[k] = [str(x).lower() for x in v]
        except Exception:
            pass

    # Resume support: load already processed paths to skip
    resume_skip: Set[str] = set()
    if args.resume_from and Path(args.resume_from).exists():
        try:
            with open(args.resume_from, "r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        obj = json.loads(line)
                        p = obj.get("path")
                        if isinstance(p, str):
                            resume_skip.add(p)
                    except json.JSONDecodeError:
                        continue
        except Exception:
            pass

    with out_path.open("w", encoding="utf-8") as out_fh:
        for r in roots:
            scan_root(
                r,
                exclude,
                args.follow_symlinks,
                args.max_depth,
                args.quiet,
                out_fh,
                sample_rate=min(0.2, max(0.0, args.sample_rate)),
                sample_cap=max(1, args.sample_cap),
                progress_interval=max(0, args.progress_interval),
                skip_app_bundles=bool(args.skip_app_bundles),
                resume_skip=resume_skip,
            )

    if not args.quiet:
        print(f"Wrote directory map to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
