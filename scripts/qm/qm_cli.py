#!/usr/bin/env python3
"""CLI utility wrapping qm_tools functions."""
import argparse
import json
import sys
from pathlib import Path

from qm_tools import insert_record, get_record, update_record, delete_record, search_records


def main():
    parser = argparse.ArgumentParser(description="OpenQM CLI helper")
    sub = parser.add_subparsers(dest="cmd")

    addp = sub.add_parser("add")
    addp.add_argument("entity")
    addp.add_argument("json_payload")

    getp = sub.add_parser("get")
    getp.add_argument("entity")
    getp.add_argument("key")

    upd = sub.add_parser("update")
    upd.add_argument("entity")
    upd.add_argument("key")
    upd.add_argument("json_patch")

    delp = sub.add_parser("delete")
    delp.add_argument("entity")
    delp.add_argument("key")

    srch = sub.add_parser("search")
    srch.add_argument("entity")
    srch.add_argument("field")
    srch.add_argument("value")

    args = parser.parse_args()

    if args.cmd == "add":
        data = json.loads(args.json_payload)
        key = insert_record(args.entity, data)
        print(key)
    elif args.cmd == "get":
        rec = get_record(args.entity, args.key)
        print(json.dumps(rec, indent=2) if rec else "Not found")
    elif args.cmd == "update":
        patch = json.loads(args.json_patch)
        update_record(args.entity, args.key, patch)
        print("Updated")
    elif args.cmd == "delete":
        delete_record(args.entity, args.key)
        print("Deleted")
    elif args.cmd == "search":
        res = search_records(args.entity, args.field, args.value)
        print(json.dumps(res, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
