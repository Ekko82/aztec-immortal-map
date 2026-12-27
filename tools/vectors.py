"""Read and write atlas vector blocks using only Python's standard library.

A closed ring is a LineString here, including holes. The renderer combines
all rings with the same tag using the even-odd fill rule.
"""
from pathlib import Path
import argparse,json,zlib
ROOT=Path(__file__).resolve().parents[1]
SCALES=json.loads((ROOT/'data/mobile/scales.json').read_bytes())
def decode(body):
    data=zlib.decompress(body[4:],-15)
    if len(data)!=int.from_bytes(body[:4],'little'):raise ValueError('Length mismatch')
    i=0
    def read():
        nonlocal i
        n=0;shift=0
        while True:
            b=data[i];i+=1
            n|=(b&127)<<shift
            if b<128:return n
            shift+=7
    def signed():
        n=read()
        return (n>>1)^-(n&1)
    while i<len(data):
        tag=read();count=read()
        x=y=0;points=[]
        for _ in range(count):
            x+=signed();y+=signed()
            points.append((x,y))
        yield tag,points
def encode(items):
    raw=bytearray()
    def put(v):
        if v<0:raise ValueError(v)
        while v>=128:raw.append(128|(v&127));v>>=7
        raw.append(v)
    for tag,line in items:
        if len(line)<2:raise ValueError('Too few points')
        put(tag);put(len(line));x=y=0
        for a,b in line:
            dx=a-x;dy=b-y
            put((dx<<1)^(dx>>31));put((dy<<1)^(dy>>31))
            x,y=a,b
    z=zlib.compressobj(9,zlib.DEFLATED,-15)
    return len(raw).to_bytes(4,'little')+z.compress(raw)+z.flush()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['export','import'])
    parser.add_argument('layer',choices=sorted(SCALES))
    parser.add_argument('src',type=Path)
    parser.add_argument('dst',type=Path)
    args=parser.parse_args()
    scale=SCALES[args.layer]
    if args.action=='export':
        with args.dst.open('w',encoding='utf8') as f:
            f.write('{"type":"FeatureCollection","features":[\n')
            for i,(tag,points) in enumerate(decode(args.src.read_bytes())):
                if i:f.write(',\n')
                f.write(json.dumps(dict(type='Feature',properties=dict(tag=tag),
                    geometry=dict(type='LineString',coordinates=[(x/scale,y/scale) for x,y in points])),separators=(',',':')))
            f.write(']}\n')
    else:
        def records():
            for feat in json.loads(args.src.read_bytes())['features']:
                geom=feat['geometry']
                if geom['type']!='LineString':raise ValueError('Each record must be a LineString')
                yield int(feat['properties']['tag']),[(round(x*scale),round(y*scale)) for x,y in geom['coordinates']]
        args.dst.write_bytes(encode(records()))
if __name__=='__main__':main()
