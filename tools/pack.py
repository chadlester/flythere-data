#!/usr/bin/env python3
"""Compress the built files for the app and write manifest.json.

Usage: python3 tools/pack.py OUT_DIR CYCLE

Each file is published as <name>.deflate (raw DEFLATE, which iOS decompresses with
NSData.decompressed(using: .zlib)). manifest.json lists each file's SHA-256 before
compression, so the app can check what it downloaded before using it.
"""
import datetime
import hashlib
import json
import os
import sys
import zlib

NAMES = ["airports.tsv", "airport-info.tsv", "diagrams.tsv"]

out, cycle = sys.argv[1], sys.argv[2]
files = []
for name in NAMES:
    with open(os.path.join(out, name), "rb") as f:
        data = f.read()
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = c.compress(data) + c.flush()
    with open(os.path.join(out, name + ".deflate"), "wb") as f:
        f.write(packed)
    files.append({"name": name, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                  "packed_bytes": len(packed)})
    print(f"{name}: {len(data):,} -> {len(packed):,} bytes")

with open(os.path.join(out, "airports.tsv"), encoding="utf-8") as f:
    data_date = f.readline().split()[-1]
manifest = {"data_date": data_date, "cycle": cycle,
            "built": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "files": files}
with open(os.path.join(out, "manifest.json"), "w") as f:
    json.dump(manifest, f, indent=1)
print(json.dumps(manifest, indent=1))
