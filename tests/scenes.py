"""Inspect map highlights and the two wetland alignments in a real browser."""
from web import *
from playwright.sync_api import sync_playwright
import json
def browse(br,base):
    ctx=br.new_context(viewport={'width':1280,'height':752},reduced_motion='reduce')
    ctx.add_init_script('window.__atlasProbe=read=>{window.readAtlas=read}')
    page=ctx.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda msg:errors.append(msg.text[:210]) if msg.type=='error' else None)
    shots=QA/'scenes'
    shots.mkdir(exist_ok=True)
    def visit(name,part):
        page.goto(base+'#'+part,timeout=30000)
        page.wait_for_function('([u])=>location.hash.slice(1)===u && window.readAtlas',arg=[part])
        page.evaluate('() => new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(()=>ok(true))))')
        s=ready(page)
        page.screenshot(path=shots/(name+'.png'),scale='css')
        print(name,round(s['view']['x'],3),s['tiles'],len(s['labels']),s['states']['route'],flush=True)
        return s
    try:
        for region in ['valley','delta','capital','seattle','caribbean','maya','peten','aleut','liao','threePeaks','hardy','glaciers']:
            visit(region,'area='+region)
        visit('atitlan','view=-91.134,14.39,10.1')
        visit('atitlan-mouth','view=-91.06,14.014,11.29')
        visit('date-line','view=-179.979,66.916,10.05')
        visit('texcoco','place=172')
        visit('voyage','route=28')
        visit('wetland','view=-92.9161,18.2515,15')
        assert '塔巴斯科' in page.evaluate('readAtlas([[-92.9178,18.2518]]).readings[0][0]')
        for sel in ['#layers','[data-switch=modern]','#drawer [data-do=close]']:
            page.locator(sel).first.click()
            ready(page)
        t=page.evaluate('readAtlas([[-92.9178,18.2518],[-92.9149,18.2518]]).readings')
        print('modern',t,flush=True)
        assert '陆地' in t[0][0] and '河道' in t[1][0]
        page.screenshot(path=shots/'wetland-modern.png')
        assert not errors,errors
    finally:ctx.close()
if __name__=='__main__':
    with server(ROOT) as base,sync_playwright() as pw:
        br=pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
        try:browse(br,base)
        finally:br.close()
