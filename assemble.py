#!/usr/bin/env python3
"""Assemble resume.json from the split files.

The split files are the source of record; resume.json is built from them and
never edited by hand. Edit the small file that owns a change, commit it, then
run this and commit resume.json.

`updated` is set to today's date (YYYY-MM-DD) only when some other field changed, so
re-running on unchanged sources leaves resume.json byte-for-byte as it was.

    ./assemble.py           write resume.json
    ./assemble.py --check   exit 1 if resume.json is not what the split files assemble to
"""

import json
import os
import sys
from datetime import date

INDENT = 2  # what bare `jq .` emits
OUT = "resume.json"

# resume.json's top-level keys, in order, and the split file each comes from.
# `meta` fields are spread into the top level; `updated` is computed.
LAYOUT = [
    ("$id", "meta.json"),
    ("title", "meta.json"),
    ("updated", None),
    ("branch", "meta.json"),
    ("tag", "meta.json"),
    ("versions", "versions.json"),
    ("recommendations", "recommendations.json"),
    ("gigs", "gigs.json"),
    ("me", "me.json"),
    ("gigTypes", "gigTypes.json"),
    ("tiers", "tiers.json"),
    ("intros", "intros.json"),
    ("skillCategories", "skillCategories.json"),
    ("skills", "skills.json"),
    ("companies", "companies.json"),
]


def canonical(data) -> str:
    """Byte-for-byte what `jq .` produces."""
    return json.dumps(data, indent=INDENT, ensure_ascii=False) + "\n"


def section(data, key):
    """Split files are sometimes a bare value, sometimes {about, <key>: ...}."""
    if isinstance(data, dict) and key in data:
        return data[key]
    return data


def source_of(key: str) -> str | None:
    return dict(LAYOUT)[key]


def assemble(directory: str = ".", previous: dict | None = None) -> dict:
    """Build resume.json's content from the split files in `directory`.

    `updated` is carried over from `previous` when nothing else differs,
    otherwise it is today's date.
    """
    cache: dict[str, object] = {}

    def load(fn):
        if fn not in cache:
            with open(os.path.join(directory, fn), encoding="utf-8") as f:
                cache[fn] = json.load(f)
        return cache[fn]

    out = {}
    for key, fn in LAYOUT:
        if fn is None:
            out[key] = None
        elif fn == "meta.json":
            out[key] = section(load(fn), "meta")[key]
        else:
            out[key] = section(load(fn), key)

    today = date.today().isoformat()
    if previous is not None:
        rest = {k: v for k, v in out.items() if k != "updated"}
        prev_rest = {k: v for k, v in previous.items() if k != "updated"}
        if rest == prev_rest and "updated" in previous:
            today = previous["updated"]
            if isinstance(today, int) or (isinstance(today, str) and len(today) == 8 and today.isdigit()):
                today = f"{str(today)[:4]}-{str(today)[4:6]}-{str(today)[6:]}"  # legacy YYYYMMDD
    out["updated"] = today
    return out


def main() -> int:
    check = "--check" in sys.argv
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, OUT)

    raw = None
    previous = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            raw = f.read()
        previous = json.loads(raw)

    built = assemble(here, previous)
    text = canonical(built)

    if check:
        if text == raw:
            return 0
        stale = [k for k, _ in LAYOUT
                 if k != "updated" and (previous or {}).get(k) != built[k]]
        for k in stale:
            print(f"{OUT}[{k!r}] disagrees with {source_of(k)}", file=sys.stderr)
        if not stale:
            print(f"{OUT} is not canonically formatted or has extra keys", file=sys.stderr)
        print("run ./assemble.py", file=sys.stderr)
        return 1

    if text == raw:
        print(f"{OUT} unchanged")
        return 0
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {OUT} (updated {built['updated']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
