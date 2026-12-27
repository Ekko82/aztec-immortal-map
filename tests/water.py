"""Check depths against the processed survey grids and actual painted pixels."""
from common import *
import math,re
LAKES=json.loads((ROOT/'data/great-lakes.json').read_bytes())['lakes']
def project(s,lon,lat):
    v=s['view']
    k=256*2**v['z']/360
    return [round(s['width']/2+(lon-v['x'])*k),round(s['height']/2+(v['y']-math.degrees(math.asinh(math.tan(math.radians(lat)))))*k)]
def pixels(p,coords):
    s=state(p)
    return p.evaluate("""points=>{
        const canvas=document.getElementById('map'),tmp=document.createElement('canvas'),r=canvas.width/innerWidth;
        tmp.width=canvas.width;tmp.height=canvas.height;
        const c=tmp.getContext('2d',{willReadFrequently:true});c.drawImage(canvas,0,0);
        return points.map(([x,y])=>[...c.getImageData(Math.round(x*r),Math.round(y*r),1,1).data].slice(0,3));
    }""",[project(s,*q) for q in coords])
def readings(p,coords):
    return p.evaluate("co=>readAtlas(co).readings",coords)
def light(rgb):return round(sum(a*b for a,b in zip(rgb,[.2126,.7152,.0722])),2)

def test(p):
    visit(p,'greatlakes')
    s=state(p);assert not s['failures']
    # Every substitute text anchor must be in its own surveyed lake.
    for site in D['P']:
        if site.get('labelAnchors'):
            for coord,(title,_) in zip(site['labelAnchors'],readings(p,site['labelAnchors'])):
                assert title.startswith(site['t']+' · '),(site['t'],coord,title)
    points=[r['maxPoint'] for r in LAKES]
    values=readings(p,points)
    lake_px=pixels(p,points)
    shot(p,'surveys'+('-phone' if s['width']<760 else ''))
    for lake,(label,note),rgb in zip(LAKES,values,lake_px):
        print(label,note,rgb,flush=True)
        assert label.startswith(lake['name']) and 'NOAA' in note and '800' in note
        assert abs(int(re.search(r'\d+',label).group())-lake['max'])<=2.5
        assert ('草案' in note)==lake['draft']
    assert light(lake_px[0])<light(lake_px[3])
    # Inside the atlas lake outlines, but outside valid survey coverage.
    gaps=[[-85.804159,47.352959],[-86.772731,45.500363],[-81.464571,45.558376],
          [-82.821032,41.715996],[-76.422688,43.901145]]
    missing=readings(p,gaps)
    assert all('测深缺失' in title and not re.search(r'\d+\s*米',title) for title,_ in missing),missing
    print('Five survey gaps correctly marked as unavailable',flush=True)
    # Whitefish Bay, Saginaw Bay, North Channel and Georgian Bay each used
    # to cancel out a larger lake ring in the even-odd clip and hit test.
    bays=[[-84.778313,46.683837],[-83.160562,44.198481],[-83.211038,45.967098],[-81.504952,45.253424]]
    islands=[[-84.484199,46.90189],[-80.200312,44.84369],[-82.204817,45.759015],
             [-80.15778,45.293775],[-82.646978,45.943585],[-82.233204,46.02704]]
    bay_values=readings(p,bays)
    assert all('NOAA' in note and label.startswith(lake) for (label,note),lake in
               zip(bay_values,['苏必利尔湖']+['休伦湖']*3)),bay_values
    # At phone overview scale a single pixel spans kilometres. Keep the
    # nearshore depth probes above, but test pixel colours inside the bays.
    centres=[[-84.76829,46.688605],[-83.711317,43.816003],[-83.421775,46.115396],[-80.891099,45.380634]]
    inside=pixels(p,centres)
    assert all(b-r>38 for r,g,b in inside),inside
    land=readings(p,islands)
    assert all('陆地' in title for title,_ in land),land
    print('Four bays and six islands passed', [v[0] for v in bay_values],flush=True)
    channels=[[-83.07919,42.306715],[-84.491985,46.463485],[-84.201015,46.353635],[-84.100265,46.34598]]
    ch=readings(p,channels)
    for (label,note),river in zip(ch,['底特律河']+['圣玛丽斯河']*3):
        assert label.startswith(river) and 'USGS' in note and '米' not in label,(label,note)
    preserved=readings(p,[[-84.619,45.866],[-83.161,42.144]])
    assert all('陆地' in label for label,_ in preserved),preserved
    strait=readings(p,[[-84.65465,45.83354],[-84.53351,45.83354]]+
        [[x,y] for y in [45.81242,45.80538,45.79833] for x in [-84.78,-84.77,-84.761]])
    assert all('NOAA' in note for _,note in strait),strait
    assert '35 米' in strait[0][0] and '50 米' in strait[1][0],strait
    print('Both connecting rivers, two islands and 11 points in the strait passed',flush=True)
    p.keyboard.press('d')
    p.mouse.click(*project(s,*points[0]))
    p.wait_for_function("document.getElementById('depthName').innerText.includes('苏必利尔湖')")
    p.keyboard.press('Escape');ready(p)
    visit(p,'mississippi')
    shot(p,'delta-gulf'+('-phone' if s['width']<760 else ''))
    s=state(p);assert not s['failures']
    gulf=[-90.4,25.64]
    at=readings(p,[gulf])[0]
    g=pixels(p,[gulf])[0]
    print('Gulf',at,g,flush=True)
    assert '海深' in at[0] and int(re.search(r'[\d,]+',at[0])[0].replace(',',''))>2000
    assert light(g)<min(map(light,lake_px))
    # Sample the main channel around Baton Rouge at a section north of the delta.
    candidates=[[-91.19+i*.002,30.45] for i in range(-32,33)]
    results=readings(p,candidates)
    river=[xy for xy,r in zip(candidates,results) if '河道' in r[0]]
    assert river,results[::12]
    colors=pixels(p,river)
    blues=[a for a in colors if a[2]-a[0]>45 and a[2]-a[1]>9]
    print('river',river[len(river)//2],blues[:3],flush=True)
    assert blues and min(map(light,blues))>light(g)+30
    visit(p,'mexico')
    # The common interior of the two former outlines, away from either shore.
    solis=[[-100.486853,20.055806]]
    assert '索利斯' not in readings(p,solis)[0][0]
    for sel in ['#layers','[data-switch=modern]','#drawer [data-do=close]']:press(p,sel)
    reservoir=readings(p,solis)
    assert '索利斯' in reservoir[0][0],reservoir
    print('Solís reservoir in modern comparison only',flush=True)
    assert not events,events
    print('Water tests passed',flush=True)
if __name__=='__main__':
    with browser() as br:
        for w,h in [(1280,768),(390,844)]:
            p=openmap(br,w,h,touch=w<760,dpr=2 if w<760 else 1)
            try:test(p)
            finally:p.context.close()
