"""Compare every inline tile in the released single file with its source bytes.

Call python tests/portable.py after tools/build.py. Does not depend on a browser,
unpacked terrain sources or an external network. Browser export is checked by
tests/web.py against this same file.
"""
from base64 import a85decode, b64decode
from hashlib import sha256
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from build import DATA, INDEX, jread, assets, split_water, travel_block


def decode(raw):
    if raw.startswith(b'~'):
        return a85decode(raw[1:].replace(b'v',b'<'))
    return b64decode(raw,validate=True)


def verify(path):
    for sample in [bytes(n) for n in range(1,13)] + [b'\xff'*n for n in range(1,9)] + [bytes(range(256))]:
        raw=travel_block(sample).encode()
        assert b'<' not in raw and decode(raw)==sample
    blocks=dict(assets(jread(INDEX)))
    blocks['water_0_0'],today,east=split_water(blocks['water_0_0'])
    blocks.update(water_1_0=today,water_2_0=east)
    for kind in ['tracks','cities']:
        f,=(DATA/'overlays').glob(kind+'-*.bin')
        blocks[kind+'_0_0']=f.read_bytes()
    for key in ('water_1_0','water_2_0'):
        raw=blocks[key]
        assert raw==(DATA/'overlays'/('water-'+sha256(raw).hexdigest()[:16]+'.bin')).read_bytes()

    pattern=re.compile(rb'<script type="(?:text/x-map|application/octet-stream)" id="([^"]+)">([^<]+)</script>')
    count,n,chars=0,0,0
    with path.open('rb') as stream:
        for line in stream:
            for key,raw in pattern.findall(line):
                key=key.decode('ascii')
                payload=blocks.pop(key)
                assert decode(raw)==payload, key
                n+=len(payload)
                chars+=len(raw)
                count+=1
    assert not blocks, list(blocks)[:12]
    print('Matched',count,'inline blocks:',n,'payload bytes in',chars,'ASCII characters')


if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'dist'/'aztec-immortal-map.html')
