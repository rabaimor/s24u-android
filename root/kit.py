#!/usr/bin/env python3
"""Fetches one public container image from ghcr.io and unpacks it into a folder. No container tool, no root.

  python3 -I root/kit.py <name> <sha256 of its manifest> <folder>

Every piece is held against the checksum the manifest names, and the manifest
against the one given here."""
import hashlib
import json
import os
import subprocess
import sys
import urllib.request

KINDS = "application/vnd.oci.image.index.v1+json,application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.list.v2+json,application/vnd.docker.distribution.manifest.v2+json"


def main(name, digest, folder):
    with urllib.request.urlopen(f"https://ghcr.io/token?scope=repository:{name}:pull") as r:
        token = json.load(r)["token"]

    def get(path):
        return urllib.request.urlopen(urllib.request.Request(f"https://ghcr.io/v2/{name}/{path}", headers={"Authorization": "Bearer " + token, "Accept": KINDS}))

    def manifest(digest):
        with get("manifests/" + digest) as r:
            body = r.read()
        if "sha256:" + hashlib.sha256(body).hexdigest() != digest:
            sys.exit("the manifest is not the one expected")
        return json.loads(body)

    m = manifest("sha256:" + digest)
    if "manifests" in m:
        m = manifest(next(x["digest"] for x in m["manifests"] if x["platform"]["architecture"] == "amd64"))
    print(f"   {sum(x['size'] for x in m['layers']) >> 20} MiB in {len(m['layers'])} pieces")
    os.makedirs(folder)
    piece = folder + ".piece"
    for layer in m["layers"]:
        have = hashlib.sha256()
        with get("blobs/" + layer["digest"]) as r, open(piece, "wb") as w:
            while b := r.read(1 << 20):
                have.update(b)
                w.write(b)
        if "sha256:" + have.hexdigest() != layer["digest"]:
            sys.exit("a piece arrived damaged; run it again")
        kind = "--zstd" if "zstd" in layer["mediaType"] else "--gzip"
        subprocess.run(["tar", "-x", kind, "-f", piece, "-C", folder, "--no-same-owner", "--delay-directory-restore", "--exclude=dev/*"], check=True)
        os.unlink(piece)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
