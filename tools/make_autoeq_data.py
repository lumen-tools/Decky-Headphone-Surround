#!/usr/bin/env python3
# Decky Headphone Surround - builds the AutoEq profiles that come with the plugin (offline use).
#
# Same principle as Virtual Surround Host: AutoEq's "Recommended Results" (results/README.md: the best
# measurement per headphone) of a fixed AutoEq commit, read from a sparse git checkout, with each
# headphone's ParametricEQ.txt already parsed. Written gzip-compressed as JSON:
#   {"commit": ..., "entries": [{name, path, source, rig, recommended}], "profiles": {path: {preamp, filters}}}
# The entries have the fields of main.py's AutoEq index; the profiles those of a parsed ParametricEQ.txt.
# Files are read through git (cat-file), not the file system: no trouble with long paths.
# Usage: make_autoeq_data.py <AutoEq checkout> <commit> <output file>

import gzip
import json
import os
import re
import subprocess
import sys
from urllib.parse import unquote

INDEX_LINE = re.compile(r"^- \[(?P<name>.+?)\]\(\./(?P<path>.+)\) by (?P<rest>.+)$")
README_LINE = re.compile(r"^- \[(.+?)\]\(\./(.+)\)\s*$")
PREAMP = re.compile(r"^Preamp:\s*(-?[0-9.]+)\s*dB", re.IGNORECASE)
FILTER = re.compile(r"^Filter\s*\d*:\s*ON\s+(LSC|LS|PK|PEQ|HSC|HS)\s+Fc\s+([0-9.]+)\s*Hz\s+Gain\s+(-?[0-9.]+)\s*dB\s+Q\s+([0-9.]+)",
                    re.IGNORECASE)


def parse_parametric(text):
    """As main.py's parse_autoeq_parametric: {preamp, filters} or None."""
    preamp, filters = 0.0, []
    for line in text.splitlines():
        line = line.strip()
        m = PREAMP.match(line)
        if m:
            preamp = float(m.group(1))
            continue
        m = FILTER.match(line)
        if m:
            kind = {"LS": "LSC", "PEQ": "PK", "HS": "HSC"}.get(m.group(1).upper(), m.group(1).upper())
            filters.append({"type": kind, "fc": float(m.group(2)), "gain": float(m.group(3)), "q": float(m.group(4))})
    return {"preamp": preamp, "filters": filters} if filters else None


def main():
    repo, commit, out = sys.argv[1], sys.argv[2], sys.argv[3]
    cat = subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(path):
        cat.stdin.write(("HEAD:" + path + "\n").encode("utf-8"))
        cat.stdin.flush()
        header = cat.stdout.readline().decode("utf-8", "replace").split()
        if len(header) < 3 or header[1] != "blob":
            return None
        data = cat.stdout.read(int(header[2]))
        cat.stdout.read(1)  # the newline after the content
        return data.decode("utf-8", "replace")

    readme, index = read("results/README.md"), read("results/INDEX.md")
    if not readme or not index:
        sys.exit("AutoEq: results/README.md or results/INDEX.md not found")

    # Source and rig of every measurement, from the full index.
    details = {}
    for line in index.splitlines():
        m = INDEX_LINE.match(line.strip())
        if m:
            source, _, rig = m.group("rest").partition(" on ")
            details[unquote(m.group("path"))] = (source.strip(), rig.strip())

    entries, profiles, missing = [], {}, 0
    for line in readme.splitlines():
        m = README_LINE.match(line.strip())
        if not m:
            continue
        path = unquote(m.group(2))
        folder = path.rsplit("/", 1)[-1]
        text = read("results/" + path + "/" + folder + " ParametricEQ.txt")
        parsed = parse_parametric(text) if text else None
        if not parsed:
            missing += 1
            continue
        source, rig = details.get(path, (path.split("/", 1)[0], ""))
        entries.append({"name": m.group(1), "path": path, "source": source, "rig": rig, "recommended": True})
        profiles[path] = parsed
    cat.stdin.close()
    cat.wait()
    if len(entries) < 1000:
        sys.exit(f"AutoEq: only {len(entries)} profiles found")

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump({"commit": commit, "entries": entries, "profiles": profiles}, f, separators=(",", ":"))
    print(f"AutoEq: {len(entries)} profiles built in ({missing} listed without a profile), "
          f"{os.path.getsize(out) // 1024} KB")


if __name__ == "__main__":
    main()
