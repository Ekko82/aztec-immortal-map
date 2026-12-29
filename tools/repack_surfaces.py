"""Losslessly repack terrain without changing TINs or the viewport request groups.

Requires NumPy and Numba only to make new compact packets. The normal HTML
build needs neither. Write a separate candidate tree for review. Unchanged
packs retain their existing names and are not copied. Inputs may mix formats.
"""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import zlib

import numba
import numpy as np

from build import DATA, MOBILE, INDEX, PACKS, jread, compact


@numba.njit(cache=True, inline="always")
def flush(buf, enc):
    low = enc[0]
    i = enc[2]
    if low >> 32:
        back = i - 1
        while back >= 0 and buf[back] == 255:
            buf[back] = 0
            back -= 1
        assert back >= 10
        buf[back] += 1
    buf[i] = (low >> 24) & 255
    enc[0] = (low & 0xFFFFFF) << 8
    enc[2] = i + 1


@numba.njit(cache=True)
def send(buf, enc, p, c, value, s):
    prob = p[c]
    width = enc[1]
    split = (width >> 12) * prob
    if value:
        p[c] = prob + ((4096 - prob) >> s)
        width = split
    else:
        p[c] = prob - (prob >> s)
        width -= split
        enc[0] += split
    while width < 16777216:
        flush(buf, enc)
        width <<= 8
    enc[1] = width


@numba.njit(cache=True)
def compress(raw, count):
    rate = 5
    buf = np.zeros(len(raw) * 3 + 96, np.uint8)
    enc = np.array([0, 4294967295, 10], np.int64)
    p = np.full(4096, 2048, np.int32)
    ground = bool(raw[2] & 2)
    forest = bool(raw[2] & 1)
    end = len(raw) - count * int(ground)
    buf[0] = len(raw) & 255
    buf[1] = (len(raw) >> 8) & 255
    buf[2] = len(raw) >> 16
    buf[3] = 128
    buf[4:7] = raw[0:3]
    if ground:
        buf[7] = count & 255
        buf[8] = (count >> 8) & 255
        buf[9] = count >> 16
    flags = 0
    fpre = 0
    energy = 8
    i = 3
    verts = 0
    # Zero records are omitted midpoints. Other records contain a
    # signed prediction residual and, optionally, two bits of canopy.
    while i < end:
        q = np.int64(raw[i])
        i += 1
        if q > 127:
            r = np.int64(raw[i])
            i += 1
            q = q - 128 + (r & 127) * 128
            if r >= 128:
                q += np.int64(raw[i]) << 14
                i += 1
        branch = int(q != 0)
        send(buf, enc, p, flags, branch, rate)
        flags = (flags * 2 + branch) & 127
        if not branch:
            continue
        verts += 1
        q -= 1
        if forest:
            f = q & 3
            q >>= 2
            n = 1024 + fpre * 3
            send(buf, enc, p, n, f >> 1, rate)
            send(buf, enc, p, n + 1 + (f >> 1), f & 1, rate)
            fpre = (fpre * 4 + f) & 15
        q += 1
        t = q
        k = 0
        while t > 1:
            t >>= 1
            k += 1
        assert k <= 21
        group = min(12, energy >> 2)
        n = 1408 + group * 24
        for h in range(k):
            send(buf, enc, p, n + h, 1, rate)
        send(buf, enc, p, n + k, 0, rate)
        energy = energy + k - ((energy + 1) >> 2)
        for h in range(k - 1, -1, -1):
            send(buf, enc, p, 2290 + 24 * min(k, 17) + h, (q >> h) & 1, rate + 1)
    assert verts == count
    # The final byte per vertex is a land class, never a height.
    prev = 0
    for i in range(end, len(raw)):
        g = int(raw[i])
        assert g < 16
        v = 1
        for h in range(3, -1, -1):
            b = (g >> h) & 1
            send(buf, enc, p, 3072 + prev * 16 + v, b, rate)
            v = v * 2 + b
        prev = g
    for i in range(4):
        flush(buf, enc)
    return buf[: enc[2]]


def pack(block, count):
    if block[3] == 128:
        return block
    raw = zlib.decompress(block[4:], -15)
    if len(raw) != int.from_bytes(block[:4], "little") or len(raw) > 400000:
        raise ValueError("Unexpected mesh size")
    packet = compress(np.frombuffer(raw, dtype=np.uint8), count).tobytes()
    # Keep the faster deflate path for small gains and the startup list.
    return packet if len(packet) < len(block) * 0.94 and len(block) - len(packet) >= 100 else block


def generate(dest):
    if (dest / "data").resolve() == DATA.resolve():
        raise ValueError("Use a separate staging directory")
    out = dest / "data/packs"
    out.mkdir(parents=True, exist_ok=True)
    rows = jread(MOBILE / "mesh/index.json")
    mesh = {"mesh_" + "_".join(f"{x:g}" for x in row[:3]): row for row in rows}
    initial = set(jread(DATA / "initial-keys.json"))
    index = {}
    converted = saved = 0
    for name, entries in jread(INDEX).items():
        if not name.startswith("mesh-"):
            index[name] = entries
            continue
        old = (PACKS / (name + ".bin")).read_bytes()
        if not name.endswith(sha256(old).hexdigest()[:16]):
            raise ValueError("Unexpected hash for " + name)
        offset = 0
        new = bytearray()
        for item in entries:
            key, size = item
            block = old[offset : offset + size]
            offset += size
            row = mesh[key]
            assert row[7] == len(block) == size
            if row[2] <= 1 and key not in initial:
                block = pack(block, row[6])
                if len(block) < size:
                    row[7] = item[1] = len(block)
                    converted += 1
            new.extend(block)
        assert offset == len(old)
        if new != old:
            name = "mesh-" + sha256(new).hexdigest()[:16]
            (out / (name + ".bin")).write_bytes(new)
            saved += len(old) - len(new)
        index[name] = entries
    for target, obj in (
        (dest / "data/pack-index.json", index),
        (dest / "data/mobile/mesh/index.json", rows),
    ):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((compact(obj) + "\n").encode())
    print(converted, "mesh records repacked,", saved, "bytes saved")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    generate(cli.parse_args().output)
