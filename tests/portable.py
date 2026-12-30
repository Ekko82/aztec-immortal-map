"""Compare every inline tile in the released single file with its source bytes.

Call python tests/portable.py after tools/build.py. Does not depend on a browser,
unpacked terrain sources or an external network. Browser export is checked by
tests/web.py against this same file.
"""
from base64 import b64decode
from hashlib import sha256
import json
import zlib
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from build import DATA, INDEX, jread, assets, split_water, lite_keys


def decode(text):
    size = (ord(text[0]) - 256) * 32768 + ord(text[1]) - 256
    buf = bytearray()
    acc = bits = 0
    for word in map(ord, text[2:]):
        if 256 <= word < 0xd800:
            x = word - 256
            acc |= (x // 2 + (x % 2) * 32768) << bits
            bits += 16
        else:
            assert 0xe000 <= word < 0xf480
            acc |= (word - 0xe000 + 0x6b80) << bits
            bits += 15
        while bits >= 8:
            buf.append(acc & 255)
            acc >>= 8
            bits -= 8
    assert not acc and size <= len(buf) <= size+1 and not any(buf[size:])
    return buf[:size]


def encoded_blocks(path):
    tag = re.compile(r'<script type="text/x-map" data-tiles="([^"]+)">([^<]+)</script>')
    with path.open('r', encoding='utf-16') as stream:
        for line in stream:
            for names, body in tag.findall(line):
                start = 0
                for entry in names.split():
                    key, length = entry.split(':')
                    end = start + int(length)
                    yield key, body[start:end]
                    start = end
                assert start == len(body)


def verify(path):
    from portable_tiles import encode
    import random
    rng = random.Random(419)
    # Includes the transition between 15- and 16-bit prefixes and all tails.
    for sample in [bytes(n) for n in range(1,20)] + [b'\xff'*n for n in range(1,19)] + [
        bytes(range(256)), b''.join(i.to_bytes(2,'little') for i in range(65536)),
        *(rng.randbytes(n) for n in range(1,81))]:
        value = encode(sample)
        assert '<' not in value and decode(value)==sample
    blocks=dict(assets(jread(INDEX)))
    blocks['water_0_0'],today,east,north=split_water(blocks['water_0_0'])
    blocks.update(water_1_0=today,water_2_0=east,water_3_0=north)
    # Resolve the exact current hashes. An open page of a previous version
    # can still fetch its route geometry after the new site is published.
    web=(ROOT/'index.html').read_bytes()
    encoded=re.search(rb'id="packs">([^<]+)',web)[1]
    current=json.loads(zlib.decompress(b64decode(encoded)[4:],-15))
    for kind in ('tracks','cities','history','streams','ming'):
        key=kind+'_0_0'
        name,=(s for s in current if s.startswith('overlays/'+kind+'-'))
        raw=(DATA/(name+'.bin')).read_bytes()
        assert current[name]==[[key,len(raw)]] and name.endswith(sha256(raw).hexdigest()[:16])
        blocks[key]=raw
    for key in ('water_1_0','water_2_0','water_3_0'):
        raw=blocks[key]
        assert raw==(DATA/'overlays'/('water-'+sha256(raw).hexdigest()[:16]+'.bin')).read_bytes()

    if path.name.endswith('-lite.html'):
        mesh=jread(DATA/'mobile/mesh/index.json')
        places=jread(DATA/'story.json')['P']
        keep=lite_keys(mesh,places)
        cells=[(x,y,s) for x,y,s,n,*_ in mesh if (x,y,s) in keep and 111195*s/n<=2200]
        for pt in places:
            lon,lat=pt['co']
            assert any(x<=lon<x+s and y<=lat<y+s for x,y,s in cells),pt['t']
        blocks={k:b for k,b in blocks.items() if not k.startswith('mesh_')
                or tuple(map(float,k.split('_')[1:])) in keep}
    count=n=chars=0
    for key,raw in encoded_blocks(path):
        payload=blocks.pop(key)
        assert decode(raw)==payload, key
        n+=len(payload)
        chars+=len(raw)
        count+=1
    assert not blocks, list(blocks)[:12]
    print('Matched',count,'inline blocks:',n,'payload bytes in',chars*2,'packed bytes')


if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'dist'/'aztec-immortal-map.html')
