"""Decode one stored TIN before parsing its vertices. No GIS dependencies."""

import zlib


def unpack(body):
    if len(body) < 4:
        raise ValueError("Truncated terrain header")
    size = int.from_bytes(body[:3], "little")
    if body[3] == 0:
        raw = zlib.decompress(body[4:], -15)
        if len(raw) != size:
            raise ValueError("Unexpected terrain size")
        return raw
    if body[3] != 128 or len(body) < 14 or not 7 <= size <= 400000:
        raise ValueError("Invalid terrain header")

    # The range-coded stream restores the same variable-length integer
    # records, followed by one class per vertex on classified surfaces.
    tail = int.from_bytes(body[7:10], "little")
    if tail > size - 4 or bool(tail) != bool(body[6] & 2):
        raise ValueError("Invalid land class count")
    limit = size - tail
    raw = bytearray(body[4:7])
    model = [2048] * 4096
    code = int.from_bytes(body[10:14], "big")
    width = 0xFFFFFFFF
    cursor = 14

    def bit(context, rate=5):
        nonlocal cursor, width, code
        p = model[context]
        split = (width >> 12) * p
        if code < split:
            value = 1
            model[context] += (4096 - p) >> rate
            width = split
        else:
            value = 0
            model[context] -= p >> rate
            width -= split
            code -= split
        while width < 1 << 24:
            if cursor == len(body):
                raise ValueError("Truncated terrain stream")
            width <<= 8
            code = (code << 8) + body[cursor]
            cursor += 1
        return value

    flags, previous, energy = 0, 0, 8
    forest = raw[2] & 1
    while len(raw) < limit:
        split = bit(flags)
        flags = (2 * flags + split) & 127
        if not split:
            raw.append(0)
            continue
        if forest:
            ctx = 1024 + previous * 3
            high = bit(ctx)
            previous = (previous * 4 + high * 2 + bit(ctx + 1 + high)) & 15
        ctx = 1408 + 24 * min(12, energy >> 2)
        k = 0
        while bit(ctx + k):
            k += 1
            if k > 21:
                raise ValueError("Invalid terrain residual")
        energy += k - ((energy + 1) >> 2)
        value = 1
        ctx = 2290 + 24 * min(k, 17)
        for i in range(k - 1, -1, -1):
            value = value * 2 + bit(ctx + i, 6)
        if forest:
            value = (value - 1) * 4 + (previous & 3) + 1
        while value >= 128:
            raw.append(128 + (value & 127))
            value >>= 7
        raw.append(value)
    previous = 0
    for _ in range(tail):
        node = 1
        for _ in range(4):
            node = node * 2 + bit(3072 + previous * 16 + node)
        previous = node - 16
        raw.append(previous)
    if len(raw) != size or cursor != len(body):
        raise ValueError("Incorrect terrain length")
    return bytes(raw)
