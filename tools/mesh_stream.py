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
    if body[3] not in (128, 129) or len(body) < 14 or not 7 <= size <= 400000:
        raise ValueError("Invalid terrain header")

    # The range-coded stream restores the same variable-length integer
    # records, followed by one class per vertex on classified surfaces.
    tail = int.from_bytes(body[7:10], "little")
    if body[3] == 128 and (tail > size - 4 or bool(tail) != bool(body[6] & 2)):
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

    if body[3] == 129:
        restored = _unpack_tree(body, size, tail, bit)
        if cursor != len(body):
            raise ValueError("Incorrect terrain length")
        return restored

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


def _unpack_tree(body, size, count, bit):
    """Restore the original midpoint sequence and its optional class tail."""
    depth, unit, flags = body[4:7]
    if not 1 <= depth <= 8 or flags > 3 or not unit:
        raise ValueError("Invalid terrain parameters")
    n = 1 << depth
    stride = n + 1
    last = stride * stride - 1
    end = size - count if flags & 2 else size
    if not 4 <= count <= min(last + 1, end - 3):
        raise ValueError("Invalid terrain vertex count")
    raw = bytearray(size)
    raw[:3] = body[4:7]
    # Low bits: 0 unseen, 1 omitted, 2 retained, 3 required by a neighbour.
    # High bits hold canopy (2 bits) and land class (4 bits).
    state = bytearray(last + 1)
    height = [0] * (last + 1)
    pos, verts, prev, energy = 3, 0, 0, 8

    def take(m, a, b, c, level):
        nonlocal pos, verts, prev, energy
        col = m % stride
        edge = m <= n or m >= last - n or col == 0 or col == n
        d = m if edge else a + b - c
        opposite = state[d] & 3
        known = opposite == 2
        if level and state[m] != 3:
            ctx = 72 if edge else 8 * min(level, 8) + 4 * known + min(3, energy >> 2)
            if opposite == 1 or not bit(ctx, 4):
                state[m] = 1
                pos += 1
                return
        if not edge and opposite == 0:
            state[d] = 3
        if verts >= count:
            raise ValueError("Excess terrain vertices")
        v = g = 0
        if flags & 1:
            tip = (state[c] >> 2) & 3
            if known:
                tip = (tip + ((state[d] >> 2) & 3) + 1) >> 1
            pair = ((state[a] >> 2) & 3) + ((state[b] >> 2) & 3)
            ctx = 128 + 3 * (4 * pair + tip)
            high = bit(ctx, 4)
            v = high * 2 + bit(ctx + 1 + high, 4)
        group = 4 * min(7, energy >> 2) + min(4, level) - 1 if level else 32
        ctx = 256 + 24 * group
        k = 0
        while bit(ctx + k):
            k += 1
            if k > 21:
                raise ValueError("Invalid terrain residual")
        energy += k - ((energy + 1) >> 2)
        ctx = 1088 + 24 * min(k, 17)
        code = 1
        for h in range(k - 1, -1, -1):
            code = code * 2 + bit(ctx + h, 6)
        code -= 1
        base = height[a] + height[b]
        pred = (base + height[c] + height[d] + 1) >> 2 if known else base >> 1
        height[m] = pred + ((code >> 1) ^ -(code & 1))
        delta = height[m] - (base >> 1)
        q = (delta << 1) ^ (delta >> 31)
        if flags & 1:
            q = (q << 2) | v
        q += 1
        if flags & 2:
            left, right = state[a] >> 4, state[b] >> 4
            ctx = 1536 + 64 * (left if left == right else prev) + 16 * v
            node = 1
            for _ in range(4):
                node = node * 2 + bit(ctx + node, 4)
            prev = g = node - 16
            raw[end + verts] = g
        state[m] = 2 | (v << 2) | (g << 4)
        verts += 1
        if pos >= end or q >= (1 << 21):
            raise ValueError("Invalid terrain vertex")
        while q >= 128:
            raw[pos] = 128 + (q & 127)
            pos += 1
            q >>= 7
        if pos >= end:
            raise ValueError("Invalid terrain record length")
        raw[pos] = q
        pos += 1

    def visit(a, b, c, level):
        m = (a + b) >> 1
        if state[m] in (0, 3):
            take(m, a, b, c, level)
        if level > 1 and (state[m] & 3) == 2:
            visit(c, a, m, level - 1)
            visit(b, c, m, level - 1)

    for i in (0, n, last, last - n):
        take(i, i, i, i, 0)
    visit(0, last, n, 2 * depth)
    visit(last, 0, last - n, 2 * depth)
    if pos != end or verts != count:
        raise ValueError("Incorrect terrain payload length")
    return bytes(raw)
