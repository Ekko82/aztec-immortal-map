"""Read the native WorldCover 2021 v200 N21W099 subset. Local full tile or HTTPS COG ranges."""
import argparse
import concurrent.futures
import io
from pathlib import Path
import numpy as np
import tifffile

URL='https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N21W099_Map.tif'
# Integer pixels in NW-origin WGS84 tile. Margin includes the Tamesí wetlands.
L,T,R,B=4800,17160,15120,25560   # -98.60, 22.57, -97.74, 21.87

def fetch(byte_range):
    import requests
    left,right=byte_range
    response=requests.get(URL,headers={'Range':f'bytes={left}-{right}','Accept-Encoding':'identity'},timeout=60)
    response.raise_for_status()
    if response.status_code!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {left}-{right}/'):
        raise ValueError(f'Expected COG byte range {left}-{right}, got {response.status_code}')
    return response.content

def prepare(tile,destination):
    local=tile is not None
    with tifffile.TiffFile(tile if local else io.BytesIO(fetch((0,65535)))) as f:
        p=f.pages[0]
        assert p.shape==(36000,36000) and p.tilewidth==p.tilelength==1024
        assert p.tags['ModelTiepointTag'].value[3:5]==(-99.,24.)
        assert abs(p.tags['ModelPixelScaleTag'].value[0]*12000-1)<1e-8
        spans=[]
        for j in range(T//1024,(B-1)//1024+1):
            first=j*36+L//1024
            last=j*36+(R-1)//1024
            spans.append((p.dataoffsets[first],p.dataoffsets[last]+p.databytecounts[last]-1,first,last))
        print('WorldCover tile rows',len(spans),'compressed bytes',sum(v-u+1 for u,v,_,_ in spans),flush=True)
        def local_read(interval):
            left,right=interval
            f.filehandle.seek(left)
            return f.filehandle.read(right-left+1)
        result=np.empty((B-T,R-L),np.uint8)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1 if local else 4) as pool:
            for (left,right,start,end),chunk in zip(spans,pool.map(local_read if local else fetch,[row[:2] for row in spans])):
                for i in range(start,end+1):
                    start_byte=p.dataoffsets[i]-left
                    pix=p.decode(chunk[start_byte:start_byte+p.databytecounts[i]],i)[0][0,:,:,0]
                    x=i%36*1024
                    y=i//36*1024
                    a,b,c,d=max(x,L),max(y,T),min(x+1024,R),min(y+1024,B)
                    result[b-T:d-T,a-L:c-L]=pix[b-y:d-y,a-x:c-x]
    np.savez_compressed(destination,classes=result,origin=np.array([L,T]))
    print(destination.name,result.shape,np.sum(result==80),'permanent water pixels',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tile',type=Path,help='optional full ESA_WorldCover_10m_2021_v200_N21W099_Map.tif')
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    prepare(args.tile,args.output)
