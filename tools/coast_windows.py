"""Read four ESA WorldCover v200 (2021) windows for shore_patch.py.
CC BY 4.0, https://doi.org/10.5281/zenodo.7254221.
Use downloaded GeoTIFFs via --tiles or fetch only the required byte ranges.
"""
from pathlib import Path
import math,io,argparse
import requests,tifffile,numpy as np
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
URL='https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif'
# West, South, East, North in WGS84. Pixel alignment follows the source grid.
BOXES={
 '511':(-134.465,58.202,-134.28,58.34),
 '521':(18.315,-34.42,18.57,-34.235),
 '515a':(-1.455,5.021,-1.112,5.189),
 '568a':(102.012,2.036,102.566,2.395),
}
def tilecode(w,s):return f"{'N' if s>=0 else 'S'}{abs(s):02d}{'E' if w>=0 else 'W'}{abs(w):03d}"
META={}
def window(name,box):
 dest=OUT/(name+'.npz')
 if dest.is_file():return
 w,s,e,n=box
 tx=3*math.floor(w/3);ty=3*math.floor(s/3)
 assert e<=tx+3 and n<=ty+3,(name,box)
 a=round((w-tx)*12000);b=round((ty+3-n)*12000);c=round((e-tx)*12000);d=round((ty+3-s)*12000)
 tile=tilecode(tx,ty);source=URL.format(tile=tile)
 path=next((f for fld in TILES for pat in [tile+'.tif',tile+'-WC.tif',source.split('/')[-1]]if (f:=fld/pat).is_file()),None)
 total=0
 with requests.Session()as session:
  session.mount('https://',HTTPAdapter(max_retries=Retry(total=2,backoff_factor=.5,status_forcelist=[429,500,502,503,504])))
  def get(l,r):
   nonlocal total
   if path:
    f.filehandle.seek(l)
    return f.filehandle.read(r-l+1)
   with session.get(source,headers={'Range':f'bytes={l}-{r}','Accept-Encoding':'identity'},timeout=(10,35),stream=True)as resp:
    resp.raise_for_status()
    assert resp.status_code==206 and resp.headers.get('Content-Range','').startswith(f'bytes {l}-{r}/'),(name,resp.status_code,resp.headers.get('Content-Range'))
    value=resp.content;assert len(value)==r-l+1;total+=len(value);return value
  if not path and source not in META:META[source]=get(0,65535)
  with tifffile.TiffFile(path or io.BytesIO(META[source]))as f:
   page=f.pages[0];length=page.tilewidth
   assert page.shape==(36000,36000) and length==page.tilelength==1024
   assert page.tags['ModelTiepointTag'].value[3:5]==(tx,ty+3)
   assert abs(page.tags['ModelPixelScaleTag'].value[0]*12000-1)<1e-8
   out=np.zeros((d-b,c-a),np.uint8)
   for j in range(b//length,(d-1)//length+1):
    first=j*36+a//length;last=j*36+(c-1)//length
    left=page.dataoffsets[first];right=page.dataoffsets[last]+page.databytecounts[last]-1
    chunk=get(left,right)
    for i in range(first,last+1):
     offset=page.dataoffsets[i]-left
     pix=page.decode(chunk[offset:offset+page.databytecounts[i]],i)[0][0,:,:,0]
     x=i%36*length;y=i//36*length
     u,v,r,q=max(x,a),max(y,b),min(x+length,c),min(y+length,d)
     out[v-b:q-b,u-a:r-a]=pix[v-y:q-y,u-x:r-x]
  print(name,tile,out.shape,total,'bytes',len(np.unique(out)),'classes',flush=True)
  OUT.mkdir(parents=True,exist_ok=True)
  np.savez_compressed(dest,classes=out,origin=[tx+a/12000,ty+3-b/12000],tile=tile,source=source)

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('windows',type=Path)
 p.add_argument('--tiles',type=Path,nargs='*',default=[])
 args=p.parse_args()
 OUT,TILES=args.windows,args.tiles
 for name,box in BOXES.items():window(name,box)
