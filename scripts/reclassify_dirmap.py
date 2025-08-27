#!/usr/bin/env python3
"""
Reclassify existing dirmap JSONL produced by scan_folders.py using updated
names/keywords without rescanning the filesystem.

- Reads input JSONL (each line a dict with fields from DirStats)
- Rebuilds a lightweight DirStats with evidence ext/keywords from JSONL
- Runs classify() logic (embedded here, aligned with scan_folders.py)
- Writes updated JSONL with new category/confidence (other fields preserved)

Usage:
  python3 scripts/reclassify_dirmap.py \
    --input state/dirmap_users.jsonl \
    --output state/dirmap_users_reclass.jsonl \
    --names-file config/names.txt \
    --extra-keywords-file config/extra_keywords.json
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

STOPWORDS: Set[str] = set(
    "the a an and or for of to in on at by with from as into over under within without is are was were be been being this that these those it its your my our their but not no yes".split()
)
KEYWORD_RE = re.compile(r"[A-Za-z0-9]{3,}")

@dataclass
class DirStats:
    path: str
    depth: int
    immediate_children: int = 0
    files: int = 0
    dirs: int = 0
    size_bytes: int = 0
    mtime_latest: float = 0.0
    category: str = "unknown"
    confidence: float = 0.0
    _sample_ext_counts: Dict[str, int] = field(default_factory=dict, repr=False)
    _sample_keyword_counts: Dict[str, int] = field(default_factory=dict, repr=False)
    _sampled_files: int = 0

    def to_json_obj(self) -> dict:
        return {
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
        }


def classify(ds: DirStats, extra_keywords: Dict[str, List[str]], name_keywords: List[str]) -> None:
    path_l = ds.path.lower()
    ext = ds._sample_ext_counts
    kw = ds._sample_keyword_counts

    scores: Dict[str, float] = {}

    def bump(cat: str, val: float):
        scores[cat] = scores.get(cat, 0.0) + val

    # Location hints (kept for parity, though we don't change paths)
    if path_l.startswith("/system") or "/system/" in path_l or "/private/" in path_l:
        bump("os_system", 5)
    if path_l.startswith("/applications") or "/applications/" in path_l or "app" in kw:
        bump("applications", 3)
    if any(seg in path_l for seg in ["/library/", "/usr/", "/bin/", "/sbin/"]):
        bump("os_system", 2)

    # Extension-driven hints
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

    # Keyword-driven sets (expanded) + merge extra_keywords
    kw_multi = {
        "legal": [
            "legal", "contract", "agreement", "nda", "estate", "will", "trust", "deed", "mortgage",
            "policy", "claim", "claims", "subpoena", "court", "settlement", "attorney", "notary",
            "passport", "visa",
        ],
        "medical_records": [
            "medical", "record", "records", "chart", "lab", "radiology", "mri", "ct", "xray", "imaging",
            "prescription", "hipaa", "icd", "cpt", "rx", "immunization",
        ],
        "finance": [
            "invoice", "receipt", "bank", "statement", "tax", "irs", "w2", "1099", "payroll", "financ",
            "brokerage", "401k", "ira", "equity", "option", "robinhood", "schwab", "fidelity",
        ],
        "photos": ["photos", "camera", "dcim"],
        "applications": ["app", "application", "bundle"],
        "books_articles": ["article", "paper", "ebook", "book", "journal"],
        "insurance": ["insurance", "policy", "claim", "claims", "benefit", "benefits"],
        "identity": ["passport", "visa", "ssn", "social", "driver", "license", "idcard", "id"],
    }
    for cat, toks in (extra_keywords or {}).items():
        base = kw_multi.setdefault(cat, [])
        for t in toks:
            if t not in base:
                base.append(t)

    bumps = 0
    for cat, toks in kw_multi.items():
        cat_bumps = sum(kw.get(t, 0) for t in toks)
        if cat_bumps:
            bump(cat, float(cat_bumps))
            bumps += cat_bumps

    # Names boost
    name_hits = sum(kw.get(n, 0) for n in (name_keywords or []))
    if name_hits and (kw.get("medical", 0) or kw.get("record", 0)):
        bump("medical_records", 2 + name_hits * 0.5)
    if name_hits and (kw.get("legal", 0) or kw.get("estate", 0)):
        bump("legal", 2 + name_hits * 0.5)

    if not scores:
        ds.category = "random"
        ds.confidence = 0.2
        return

    best_cat, best_score = max(scores.items(), key=lambda x: x[1])
    total = sum(scores.values())
    conf = best_score / total if total > 0 else 0.0
    ds.category = best_cat
    ds.confidence = min(0.99, max(0.05, conf))


def load_names(path: Optional[str]) -> List[str]:
    names: List[str] = ["mary", "sullivan", "john", "doe", "jane", "smith"]
    if path and Path(path).exists():
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for line in fh:
                    name = line.strip().lower()
                    if name and name not in names:
                        names.append(name)
        except Exception:
            pass
    return names


def load_extra_keywords(path: Optional[str]) -> Dict[str, List[str]]:
    if not path or not Path(path).exists():
        return {}
    try:
        txt = Path(path).read_text(encoding="utf-8")
        try:
            data = json.loads(txt)
        except json.JSONDecodeError:
            # support simple CSV-like lines: category,keyword
            data = {}
            for line in txt.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = [p.strip() for p in line.split(",", 1)]
                if len(parts) == 2 and parts[0] and parts[1]:
                    data.setdefault(parts[0], []).append(parts[1])
        # normalize
        out: Dict[str, List[str]] = {}
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(v, list):
                    out[k] = [str(x).lower() for x in v]
        return out
    except Exception:
        return {}


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Reclassify an existing dirmap JSONL using updated names/keywords")
    ap.add_argument("--input", required=True, help="Path to existing dirmap JSONL")
    ap.add_argument("--output", required=True, help="Path to write updated JSONL")
    ap.add_argument("--names-file", default=None, help="Optional file with person/entity names (one per line)")
    ap.add_argument("--extra-keywords-file", default=None, help="Optional JSON or text file with extra keywords per category")
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    names = load_names(args.names_file)
    extra = load_extra_keywords(args.extra_keywords_file)

    in_path = Path(args.input)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with in_path.open("r", encoding="utf-8") as inf, out_path.open("w", encoding="utf-8") as outf:
        for line in inf:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            # Build ds from existing record
            ds = DirStats(
                path=str(obj.get("path", "")),
                depth=int(obj.get("depth", 0)),
                immediate_children=int(obj.get("immediate_children", 0)),
                files=int(obj.get("files", 0)),
                dirs=int(obj.get("dirs", 0)),
                size_bytes=int(obj.get("size_bytes", 0)),
                mtime_latest=float(obj.get("mtime_latest", 0.0)),
                category=str(obj.get("category", "unknown")),
                confidence=float(obj.get("confidence", 0.0)),
            )
            ev = obj.get("evidence") or {}
            top_exts = ev.get("top_exts") or []
            top_keywords = ev.get("top_keywords") or []
            ds._sample_ext_counts = {str(k): int(v) for k, v in top_exts}
            ds._sample_keyword_counts = {str(k): int(v) for k, v in top_keywords}
            ds._sampled_files = int(ev.get("sampled_files", 0))

            # Reclassify
            classify(ds, extra_keywords=extra, name_keywords=names)

            # Write updated obj, preserving fields not touched
            new_obj = obj.copy()
            new_obj["category"] = ds.category
            new_obj["confidence"] = round(ds.confidence, 3)
            # also re-emit evidence top_* for transparency
            new_obj["evidence"] = ds.to_json_obj()["evidence"]
            outf.write(json.dumps(new_obj, ensure_ascii=False) + "\n")
            count += 1

    print(f"Reclassified {count} records -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
