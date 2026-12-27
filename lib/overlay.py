#!/usr/bin/env python3
"""Android's own way to change its settings without touching them: an overlay, a
package that holds values alone and no code.

  python3 -I -B lib/overlay.py <aapt2> <framework-res.apk> <recipe .xml> <target package> <key folder> <new .apk>

aapt2 packs the values; the signature is made here, with openssl and a key that
is made once in the key folder. Android wants every package signed, and on the
system's own partition any key will do."""
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
import zipfile

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="s24u.overlay.{name}" android:versionCode="1" android:versionName="1">
    <uses-sdk android:minSdkVersion="35" android:targetSdkVersion="35" />
    <application android:hasCode="false" />
    <overlay android:targetPackage="{target}" android:isStatic="true" android:priority="50" />
</manifest>
"""
RSA_SHA256, BLOCK_V2 = 0x0103, 0x7109871A


def _run(*args, data=None):
    r = subprocess.run([str(a) for a in args], input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        raise ValueError(f"{os.path.basename(str(args[0]))} {args[1]}: " + r.stderr.decode(errors="replace")[-600:])
    return r.stdout


def key(folder):
    """The key and its certificate, made on first use: (key file, certificate, public key)"""
    pem, cert = os.path.join(folder, "overlay-key.pem"), os.path.join(folder, "overlay-cert.pem")
    if not os.path.exists(pem):
        os.makedirs(folder, mode=0o700, exist_ok=True)
        os.umask(0o077)
        _run("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256", "-days", "10950", "-subj", "/CN=s24u overlay", "-keyout", pem, "-out", cert)
    return pem, _run("openssl", "x509", "-in", cert, "-outform", "DER"), _run("openssl", "pkey", "-in", pem, "-pubout", "-outform", "DER")


def _long(b):
    return struct.pack("<I", len(b)) + b


def sign(body, pem, cert, public):
    """Android's signature scheme v2, as its document has it: a block between the files and the zip's own list"""
    end = body.rfind(b"PK\5\6")
    size, start = struct.unpack_from("<II", body, end + 12)
    if start + size != end:
        raise ValueError("not a plain zip, or signed already")
    parts = [p[i:i + (1 << 20)] for p in (body[:start], body[start:end], body[end:]) for i in range(0, len(p), 1 << 20)]
    sums = b"".join(hashlib.sha256(b"\xa5" + _long(p)).digest() for p in parts)
    top = hashlib.sha256(b"\x5a" + struct.pack("<I", len(parts)) + sums).digest()
    signed = _long(_long(struct.pack("<I", RSA_SHA256) + _long(top))) + _long(_long(cert)) + _long(b"")
    by = _run("openssl", "dgst", "-sha256", "-sign", pem, data=signed)
    signer = _long(signed) + _long(_long(struct.pack("<I", RSA_SHA256) + _long(by))) + _long(public)
    value = _long(_long(signer))
    pair = struct.pack("<QI", len(value) + 4, BLOCK_V2) + value
    length = struct.pack("<Q", len(pair) + 24)
    block = length + pair + length + b"APK Sig Block 42"
    return body[:start] + block + body[start:end] + body[end:end + 16] + struct.pack("<I", start + len(block)) + body[end + 20:]


def make(aapt2, framework, values, target, keys):
    """The finished package's bytes"""
    name = os.path.splitext(os.path.basename(values))[0]
    with tempfile.TemporaryDirectory() as work:
        folder, manifest = os.path.join(work, "res", "values"), os.path.join(work, "AndroidManifest.xml")
        os.makedirs(folder)
        with open(values, "rb") as f, open(os.path.join(folder, "values.xml"), "wb") as g:
            g.write(f.read())
        with open(manifest, "w") as f:
            f.write(MANIFEST.format(name=name, target=target))
        _run(aapt2, "compile", "--dir", os.path.join(work, "res"), "-o", os.path.join(work, "res.zip"))
        _run(aapt2, "link", "--no-resource-deduping", "--no-resource-removal", "-I", framework, "--manifest", manifest, "-o", os.path.join(work, "a.apk"), os.path.join(work, "res.zip"))
        with zipfile.ZipFile(os.path.join(work, "a.apk")) as z:
            table = z.getinfo("resources.arsc")
            if table.compress_type != zipfile.ZIP_STORED:
                raise ValueError("resources.arsc is packed, and Android wants it plain")
        with open(os.path.join(work, "a.apk"), "rb") as f:
            return sign(f.read(), *key(keys))


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit(__doc__)
    with open(sys.argv[6], "wb") as out:
        out.write(make(*sys.argv[1:6]))
