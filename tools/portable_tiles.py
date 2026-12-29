"""Binary records in an HTML file with a UTF-16LE signature.

Most input words consume 16 bits. Reserve a smaller alphabet for the
15-bit prefixes that would otherwise become markup, control characters
or surrogates. One output symbol is always one safe BMP code unit.
The browser counterpart lives in src/portable.js.
"""
from array import array


def encode(data):
    # Original length precedes the packed stream, also as two safe units.
    n = len(data)
    if n >= 1 << 30:
        raise ValueError('Block too large')
    words = array('H', [256 + (n >> 15), 256 + (n & 32767)])
    push = words.append
    bits = acc = 0
    for b in data:
        acc |= b << bits
        bits += 8
        if bits >= 16:
            low = acc & 32767
            if low < 0x6b80:
                push(256 + 2 * low + ((acc >> 15) & 1))
                acc >>= 16
                bits -= 16
            else:
                push(0xe000 + low - 0x6b80)
                acc >>= 15
                bits -= 15
    if bits:
        push(256 + 2 * acc if acc < 0x6b80 else 0xe000 + acc - 0x6b80)
    # 'H' has native byte order, as does this decoder without an explicit endianness.
    return words.tobytes().decode('utf-16')


def group(records):
    table, chunks = [], []
    for key, data in records:
        block = encode(data)
        table.append(f'{key}:{len(block)}')
        chunks.append(block)
    return '<script type="text/x-map" data-tiles="' + ' '.join(table) + '">' + ''.join(chunks) + '</script>\n'
