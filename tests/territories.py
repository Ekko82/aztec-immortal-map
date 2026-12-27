"""Exercise the three reader layers in Chromium and WebKit.
Uses the shipped app, including web deep links and offline view restoration.
"""
from common import *
from web import server
from water import pixels
from routes import validate_labels
DATA=json.loads((ROOT/'data/territories.json').read_bytes())
KEYS=('clans','polities','peoples')
LOC=ROOT/'qa/regions'
LOC.mkdir(parents=True,exist_ok=True)
def snap(p,name):
    ready(p)
    p.screenshot(path=LOC/(name+'.png'),scale='css',animations='disabled')
def flags(p):
    s=state(p)
    return [k for k in KEYS if s['states']['layers'][k]]
def opened(p):
    return state(p)['pane']
def hit(p,sel):
    p.locator(sel).first.click(timeout=6500)
    ready(p)
def close(p):
    if opened(p):hit(p,'#drawer [data-do=close]')
def top(p):
    if opened(p)!='territories':hit(p,'.geographyChip')
def toggle(p,key):
    hit(p,'#drawer [data-switch='+key+']')
def usable(p):
    return not p.evaluate("""()=>[...document.querySelectorAll('.top,#drawer,#travel,.fieldTours,.routeFields,.themeIndex .filters')].some(e=>{
     if(!e.offsetWidth)return false;
     const r=e.getBoundingClientRect();
     return e.scrollWidth>e.clientWidth+1||r.left<-1||r.right>innerWidth+1;
    })""")
def read_labels(p):
    s=state(p)
    validate_labels(s)
    return [t[:4] for t in s['labels'] if t[0]>=0 and not t[-1]]
def slug(p):
    return 'phone' if state(p)['width']<760 else 'desktop'
def choose_label(p):
    for k,x,y in state(p)['districts']:
        if p.evaluate('([x,y])=>document.elementFromPoint(x,y)?.id==="ink"',[x,y]):
            p.mouse.click(x,y)
            p.wait_for_function('id=>readAtlas().inspected===id',arg=k)
            ready(p)
            return k
    raise AssertionError('No clickable region label')
def check_index(p):
    """Open every card from the catalogue. Check references without fetching them."""
    for f in DATA['features']:
        js_press(p,'.geographyChip',False)
        js_press(p,'#drawer [data-topic='+f['layer']+']',False)
        js_press(p,'#drawer .fieldRow[data-district="'+f['id']+'"]')
        s=state(p)
        assert s.get('inspected')==f['id'] and not s['failures'] and usable(p), f['id']
        assert f['title'] in p.locator('#drawer').inner_text()
        links=p.locator('#drawer .basisNote a').evaluate_all('(els)=>els.map(el=>el.getAttribute("href"))')
        assert links==[DATA['sources'][k][1] for k in f['sources']], f['id']
        assert all(link.startswith('https://') for link in links), f['id']
    js_press(p,'#attribution')
    assert p.locator('#drawer a[href^="https://doi.org/10.7289/"]').count()==4
    close(p)
    print(slug(p),'catalogue',len(DATA['features']),'cards and all reference links checked',flush=True)
def run(p):
    label=slug(p)
    assert flags(p)==[]
    top(p);snap(p,label+'-list');assert usable(p)
    for k,n in zip(KEYS,(19,23,25)):
        hit(p,'[data-topic='+k+']')
        assert p.locator('#drawer .fieldRow').count()==n
    hit(p,'[data-tour=yucatan]')
    assert flags(p)==['clans']
    name0=read_labels(p)
    snap(p,label+'-clans')
    assert {'feather','deer'}<={v[0] for v in state(p)['districts']}
    coast=[[-89.64,21.41],[-89.35,21.43],[-87.95,21.74]]
    water=pixels(p,coast)
    print(label,'clans',len(state(p)['districts']),len(name0),'places',flush=True)
    k=choose_label(p);assert usable(p)
    snap(p,label+'-detail')
    close(p)
    top(p);toggle(p,'clans');toggle(p,'polities');close(p)
    assert flags(p)==['polities']
    assert name0==read_labels(p)
    snap(p,label+'-history')
    print(label,'history',len(state(p)['districts']),flush=True)
    top(p);toggle(p,'clans');toggle(p,'peoples');close(p)
    assert flags(p)==list(KEYS) and name0==read_labels(p)
    assert pixels(p,coast)==water,'District fills crossed the north shore'
    snap(p,label+'-combined')
    hit(p,'#share');hit(p,'[data-do=save]');close(p)
    top(p);hit(p,'[data-do=noThemes]');assert not flags(p)
    hit(p,'#share');hit(p,'[data-do=restore]')
    assert flags(p)==list(KEYS)
    top(p);hit(p,'[data-do=noThemes]')
    hit(p,'#layers');toggle(p,'peoples');close(p)
    visit(p,'heartlands');assert flags(p)==['peoples']
    snap(p,label+'-peoples')
    assert 'mexica' in {v[0] for v in state(p)['districts']}
    assert sum(''.join(t[1].split())=='太平洋' for t in state(p)['labels'])<=1
    print(label,'peoples',len(state(p)['districts']),flush=True)
    top(p);hit(p,'[data-do=noThemes]')
    for name,key in [('维雨','feather'),('尾雨','feather'),('西乌','xiu'),('阿斯特克人','mexica'),('阿兹特克人','mexica'),('Ceh Pech','cehpech')]:
        p.locator('#search').fill(name)
        hit(p,'#drawer [data-district="'+key+'"]')
        s=state(p);assert s['inspected']==key and usable(p) and not s['failures'],(name,key,s['inspected'])
        if key=='feather':snap(p,label+'-feather')
        close(p)
    top(p);hit(p,'[data-do=noThemes]')
    top(p);hit(p,'[data-wolf=journey]')
    s=state(p);assert s['states']['route']==28 and len(s['stations'])==12 and flags(p)==['clans']
    print(label,'wolf route',len(s['stations']),'stations',len(s['districts']),'area labels',flush=True)
    snap(p,label+'-wolf')
    assert p.locator('.routeBody .sideLegend span').count()==3
    assert {'feather','deer'}<={v[0] for v in s['districts']}
    hidden=p.evaluate("readAtlas().stations.filter(s=>document.elementFromPoint(s.ax,s.ay)?.id!=='ink').map(s=>s.i)")
    assert not hidden,hidden
    p.select_option('#steps','4');ready(p)
    a=state(p);assert a['states']['selected']==147
    before=p.locator('.episode').inner_text()
    snap(p,label+'-visit')
    assert usable(p)
    hit(p,'#travel [data-district=feather]');assert state(p)['leg']==4
    hit(p,'#drawer [data-do=resume]');assert state(p)['leg']==4
    p.select_option('#steps','6');ready(p)
    assert state(p)['states']['selected']==147 and before!=p.locator('.episode').inner_text()
    hit(p,'#travel [data-wolf=layers]');assert not flags(p)
    assert state(p)['leg']==6
    hit(p,'#travel [data-do=endRoute]')
    assert state(p)['states']['route']==-1
    check_index(p)
    assert not events,events
    print(label,'switches, overlay labels, aliases, progress and repeated visits passed',flush=True)
def check_web(p,url):
    def visit_hash(h):
        p.goto(url+'#'+h,timeout=45000)
        p.evaluate('()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))')
        ready(p,70000)
        s=state(p)
        assert not s['failures'],(h,s['failures'][:3])
        return s
    assert visit_hash('district=feather')['inspected']=='feather'
    assert visit_hash('area=yucatan&layers=polities')['pane']=='' and flags(p)==['polities']
    visit_hash('area=heartlands');assert flags(p)==['peoples']
    s=visit_hash('route=29&stop=5&layers=clans,polities')
    assert flags(p)==['clans','polities'] and s['leg']==4 and s['states']['selected']==147
    hit(p,'#share')
    p.evaluate("Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>window.webLink=t}})")
    hit(p,'[data-do=copyLink]')
    u=p.evaluate('window.webLink')
    assert 'layers=clans,polities' in u and '#route=29&stop=5' in u,u
    visit_hash('area=greatlakes')
    assert not flags(p)
    reads=p.evaluate("readAtlas([[-86.594915,46.917526],[-79.900754,42.513158]]).readings")
    assert all('NOAA' in a[1] for a in reads),reads
    print('web links, layer sharing and lake packets passed',flush=True)
if __name__=='__main__':
    with browser() as br:
        p=openmap(br,1280,786)
        try:run(p)
        finally:p.context.close()
        # Fresh link without a preceding action or transient notification.
        with server(ROOT) as url:
            p=br.new_page(viewport=dict(width=1280,height=786),reduced_motion='reduce')
            p.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
            p.on('pageerror',lambda e:events.append(str(e)))
            try:
                p.goto(url+'#route=29&layers=clans')
                snap(p,'campaign')
                assert len(state(p)['stations'])==12 and not state(p)['failures']
            finally:p.close()
    with sync_playwright() as pw:
        br=pw.webkit.launch(headless=True)
        try:
            p=openmap(br,390,844,touch=True,dpr=2)
            try:run(p)
            finally:p.context.close()
            with server(ROOT) as url:
                p=br.new_page(viewport=dict(width=390,height=844),has_touch=True,is_mobile=True,reduced_motion='reduce')
                p.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
                p.on('pageerror',lambda e:events.append(str(e)))
                try:check_web(p,url)
                finally:p.close()
        finally:br.close()
    assert not events,events
