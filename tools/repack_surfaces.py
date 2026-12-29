"""Losslessly repack terrain without changing TINs or the viewport request groups.

Requires NumPy and Numba only to make new compact packets. The normal HTML
build needs neither. Write a separate candidate tree for review. Unchanged
packs retain their existing names and are not copied. Inputs may mix formats.
By default, process non-opening tiles of one degree and smaller. --overview
also considers larger non-opening tiles. --opening independently includes
all initial terrain. The two switches may be used together.
"""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

import numba
import numpy as np

from build import DATA, MOBILE, INDEX, PACKS, jread, compact
from mesh_stream import unpack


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


@numba.njit(cache=True)
def compress129(raw, count):
    """Walk the original RTIN, predicting a midpoint from its incident triangles."""
    n = 1 << raw[0]
    stride = n + 1
    last = stride * stride - 1
    corners = (0, n, last, last - n)
    state = np.zeros(last + 1, np.uint8)
    height = np.zeros(last + 1, np.int32)
    # The two root triangles and their DFS stack, one sibling per level.
    stack = np.empty((32, 4), np.int32)
    stack[0, 0], stack[0, 1], stack[0, 2], stack[0, 3] = last, 0, last - n, raw[0] * 2
    stack[1, 0], stack[1, 1], stack[1, 2], stack[1, 3] = 0, last, n, raw[0] * 2
    ptr = 2
    buf = np.zeros(len(raw) * 3 + 96, np.uint8)
    enc = np.array([0, 4294967295, 10], np.int64)
    model = np.full(2560, 2048, np.int32)
    ground = bool(raw[2] & 2)
    forest = bool(raw[2] & 1)
    buf[0], buf[1], buf[2], buf[3] = len(raw) & 255, (len(raw) >> 8) & 255, len(raw) >> 16, 129
    buf[4:7] = raw[0:3]
    buf[7], buf[8], buf[9] = count & 255, (count >> 8) & 255, count >> 16
    i, end = 3, len(raw) - count * int(ground)
    verts, prev, energy = 0, 0, 8
    while ptr:
        if verts < 4:
            m = corners[verts]
            a, b, c, level = m, m, m, 0
        else:
            ptr -= 1
            a, b, c, level = stack[ptr, 0], stack[ptr, 1], stack[ptr, 2], stack[ptr, 3]
            m = (a + b) >> 1
        status = state[m] & 3
        if status == 0 or status == 3:
            q = np.int64(raw[i])
            i += 1
            if q >= 128:
                t = np.int64(raw[i])
                i += 1
                q = (q & 127) | ((t & 127) << 7)
                if t >= 128:
                    q |= np.int64(raw[i]) << 14
                    i += 1
            col = m % stride
            edge = m <= n or m >= last - n or col == 0 or col == n
            d = m if edge else a + b - c
            opposite = state[d] & 3
            known = opposite == 2
            # A retained midpoint belongs to both incident triangles. The
            # opposite tip must exist, even if we visit it much later.
            if not level or status == 3:
                if not q:
                    return buf[:0]
            elif opposite == 1:
                if q:
                    return buf[:0]
            else:
                ctx = 72 if edge else 8 * min(level, 8) + 4 * int(known) + min(3, energy >> 2)
                send(buf, enc, model, ctx, int(q != 0), 4)
            if q == 0:
                state[m] = 1
                continue
            if not edge and opposite == 0:
                state[d] = 3
            q -= 1
            v, g = 0, 0
            if forest:
                v = q & 3
                q >>= 2
                tip = (state[c] >> 2) & 3
                if known:
                    tip = (tip + ((state[d] >> 2) & 3) + 1) >> 1
                pair = ((state[a] >> 2) & 3) + ((state[b] >> 2) & 3)
                ctx = 128 + 3 * (4 * pair + tip)
                send(buf, enc, model, ctx, v >> 1, 4)
                send(buf, enc, model, ctx + 1 + (v >> 1), v & 1, 4)
            base = np.int64(height[a]) + height[b]
            value = (base >> 1) + ((q >> 1) ^ -(q & 1))
            height[m] = value
            pred = (base + height[c] + height[d] + 1) >> 2 if known else base >> 1
            error = value - pred
            code = 1 + ((error << 1) ^ (error >> 31))
            k, t = 0, code
            while t > 1:
                t >>= 1
                k += 1
            assert k <= 21
            group = 4 * min(7, energy >> 2) + min(4, level) - 1 if level else 32
            ctx = 256 + 24 * group
            for h in range(k):
                send(buf, enc, model, ctx + h, 1, 5)
            send(buf, enc, model, ctx + k, 0, 5)
            energy += k - ((energy + 1) >> 2)
            ctx = 1088 + 24 * min(k, 17)
            for h in range(k - 1, -1, -1):
                send(buf, enc, model, ctx + h, (code >> h) & 1, 6)
            if ground:
                g = np.int64(raw[end + verts])
                assert g < 16
                left, right = np.int64(state[a]) >> 4, np.int64(state[b]) >> 4
                ctx = 1536 + 64 * (left if left == right else prev) + 16 * v
                node = 1
                for h in range(3, -1, -1):
                    bit = (g >> h) & 1
                    send(buf, enc, model, ctx + node, bit, 4)
                    node = node * 2 + bit
                prev = g
            state[m] = 2 | (v << 2) | (g << 4)
            verts += 1
        if level > 1 and (state[m] & 3) == 2:
            stack[ptr, 0], stack[ptr, 1], stack[ptr, 2], stack[ptr, 3] = b, c, m, level - 1
            ptr += 1
            stack[ptr, 0], stack[ptr, 1], stack[ptr, 2], stack[ptr, 3] = c, a, m, level - 1
            ptr += 1
    assert i == end and verts == count
    for _ in range(4):
        flush(buf, enc)
    return buf[:enc[2]]


def pack(block, count):
    if block[3] == 129:
        return block
    raw = unpack(block)
    if len(raw) > 400000 or not 1 <= raw[0] <= 8:
        raise ValueError("Unexpected mesh size")
    packet = compress129(np.frombuffer(raw, dtype=np.uint8), count).tobytes()
    # Keep the original packet if the saving is small or a legacy
    # triangulation cannot infer an opposite tip from its shared edge.
    return packet if packet and len(packet) < len(block) * 0.94 and len(block) - len(packet) >= 100 else block


def generate(dest, overview=False, opening=False):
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
            eligible = opening if key in initial else (overview or row[2] <= 1)
            if eligible:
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
    cli.add_argument("--overview", action="store_true", help="Include non-opening tiles larger than one degree")
    cli.add_argument("--opening", action="store_true", help="Include opening terrain at all scales")
    args = cli.parse_args()
    generate(args.output, args.overview, args.opening)
