#!/usr/bin/env python3
"""Create OpenQM files, dictionary entries, and WRITE include equate files.

Usage:
    python3 setup_qm_schema.py --create-files --write-includes

Flags:
    --create-files     Actually issue CREATE-FILE and DICT commands (otherwise dry-run)
    --write-includes   Generate include .h files under scripts/qm/include/

Requires valid connection settings in qm_config.json.
"""
from __future__ import annotations
import argparse
import logging
import os
from pathlib import Path
from typing import Dict, List

from qm_connection import QMConnection
from qm_schema import schema_manager

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("setup_qm_schema")

# ----------------------------- meta schema ----------------------------------
FileMeta = Dict[str, Dict[str, List[str]]]

SCHEMA: FileMeta = {
    "DOCUMENT": {
        "prefix": "DOC",
        "fields": [
            "TITLE",
            "PATH",
            "CHECKSUM",
            "CREATED",
            "TAGS",
            "MIME",
        ],
    },
    "MEDIA": {
        "prefix": "MED",
        "fields": [
            "FILENAME",
            "PATH",
            "TYPE",
            "CREATED",
            "TAGS",
            "WIDTH",
            "HEIGHT",
        ],
    },
    "TRANSCRIPT": {
        "prefix": "TRN",
        "fields": [
            "SOURCE_ID",
            "TEXT",
            "LANG",
            "CREATED",
        ],
    },
    "TAG": {
        "prefix": "TAG",
        "fields": [
            "NAME",
            "PARENT",
            "USE_COUNT",
        ],
    },
    "USER": {"prefix": "USR", "fields": ["NAME", "EMAIL", "ROLE", "CREATED"]},
    "JOB": {"prefix": "JOB", "fields": ["TYPE", "STATUS", "START", "END", "LOG"]},
    "EVENT": {
        "prefix": "EVT",
        "fields": ["TYPE", "SOURCE", "TS", "DETAILS"],
    },
    "CONFIG": {"prefix": "CFG", "fields": ["KEY", "VALUE", "UPDATED"]},
    "EMAIL": {"prefix": "EML", "fields": ["FROM","TO","SUBJECT","DATE","BODY","TAGS"]},
    "CONTACT": {"prefix": "CON", "fields": ["NAME","EMAIL","PHONE","ADDRESS","TAGS"]},
    "TASK": {"prefix": "TSK", "fields": ["TITLE","DUE","STATUS","TAGS"]},
    "CAL_EVENT": {"prefix": "EVN", "fields": ["TITLE","START","END","LOCATION","TAGS"]},
    "MESSAGE": {"prefix": "MSG", "fields": ["SENDER","RECIPIENT","DATE","TEXT","TAGS"]},
    "FAX": {"prefix": "FAX", "fields": ["NUMBER","DATE","PAGES","PATH","TAGS"]},
    "PHOTO": {"prefix": "PHO", "fields": ["FILENAME","PATH","WIDTH","HEIGHT","CREATED","TAGS"]},
    "MUSIC": {"prefix": "MUS", "fields": ["TITLE","ARTIST","ALBUM","PATH","DURATION","TAGS"]},
    "BOOK": {"prefix": "BOK", "fields": ["TITLE","AUTHOR","PATH","PAGES","TAGS"]},
    "AUDIOBOOK": {"prefix": "AUD", "fields": ["TITLE","AUTHOR","PATH","DURATION","TAGS"]},
    "FIN_TRANS": {"prefix": "FIN", "fields": ["DATE","ACCOUNT","AMOUNT","PAYEE","CATEGORY","MEMO"]},
}

INCLUDE_DIR = Path(__file__).parent / "include"
INCLUDE_DIR.mkdir(exist_ok=True)

# ----------------------------- helpers --------------------------------------

def create_qm_file(file_name: str):
    logger.info("Creating QM file %s", file_name)
    with QMConnection.from_config() as qm:
        qm.send_cmd(f"CREATE-FILE {file_name} 1 1 1")
        # create dict too
        qm.send_cmd(f"CREATE-FILE DICT {file_name} 1 1 1")


def create_dict_entries(file_name: str, prefix: str, fields: List[str]):
    logger.info("Creating DICT entries for %s", file_name)
    with QMConnection.from_config() as qm:
        for idx, fld in enumerate(fields, start=1):
            dict_id = f"{prefix}.{fld}"
            cmd = f"WRITE {idx} ON DICT {file_name} , {dict_id}"
            qm.send_cmd(cmd)


def write_include_file(file_name: str, prefix: str, fields: List[str]):
    path = INCLUDE_DIR / f"{prefix.lower()}_equates.h"
    logger.info("Writing include %s", path)
    lines = [f"* EQUATE file: {file_name}\n"]
    lines.append(f"EQU {prefix}_ID = 0\n")
    for idx, fld in enumerate(fields, start=1):
        lines.append(f"EQU {prefix}_{fld} = {idx}\n")
    path.write_text("".join(lines))


# ----------------------------- main -----------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--create-files", action="store_true")
    parser.add_argument("--write-includes", action="store_true")
    args = parser.parse_args()

    for file_id, (file_name, meta) in enumerate(SCHEMA.items(), start=1):
        prefix = meta["prefix"]
        fields = meta["fields"]
        schema_manager.ensure_file(file_name, {f.lower(): {} for f in fields})
        if args.create_files:
            try:
                create_qm_file(file_name)
            except Exception as e:
                logger.warning("%s (ignored)", e)
            create_dict_entries(file_name, prefix, fields)
        if args.write_includes:
            write_include_file(file_name, prefix, fields)

    logger.info("Schema setup completed")


if __name__ == "__main__":
    main()
