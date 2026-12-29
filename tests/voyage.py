"""One outward-and-return voyage. Check repeated calls, searches and v2 progress."""
from common import *
from routes import validate_labels
import math
folder=OUTPUT/'v22'
folder.mkdir(exist_ok=True,parents=True)
idx,=[i for i,r in enumerate(D['routes']) if r.get('series')=='东海探索']
r=D['routes'][idx]
nav=json.loads((ROOT/'data/navigation.json').read_bytes())['sea']
paths=nav[str(idx)]
assert idx==27 and len(D['routes'])==29 and len(r['pts'])==len(r['episodes'])==37
assert r['pts'][-2:]==[44,48] and r['episodes'][-1][0]=='919'
assert len(set(r['pts']))==29 and not any(a==b for a,b in zip(r['pts'],r['pts'][1:]))
assert all(a[-1]==b[0] for a,b in zip(paths,paths[1:]))
assert all(0<=i<len(paths) for i in r['dashed']+r['seaParts'])
ids=[k for path in paths for k in path if isinstance(k,int)]
pos=0
for n in r['pts']:pos=ids.index(n,pos)+1

def run(br,tag,w,h,touch,quick):
    p=openmap(br,w,h,touch=touch,dpr=2 if touch else 1)
    def tap(sel):
        el=p.locator(sel).first
        if touch:el.tap()
        else:el.click()
        ready(p)
    def shot(name):
        p.screenshot(path=folder/(tag+'-'+name+'.png'),scale='css',animations='disabled')
    def search(word):
        tap('#search');p.locator('#search').fill(word)
        p.wait_for_function('readAtlas().pane==="search"')
        ready(p);return p.locator('#drawer [data-route="27"]')
    report={}
    try:
        tap('.top [data-open=routes]');shot('list')
        assert p.locator('#drawer [data-route="27"]').count()==1
        tap('#drawer [data-route="27"]')
        t=state(p);a=validate_labels(t);q=t['stations']
        shot('all')
        if touch:
            # The first tap opens a section without changing any visit.
            chunks={tuple(s['range']) for s in q if 'range' in s}
            assert chunks and not any(a<=r['turn']<b for a,b in chunks)
            assert all(s['found'] for s in q)
            t1=next(s for s in q if 'range' in s)
            p.touchscreen.tap(t1['ax'],t1['ay'])
            p.wait_for_function("z=>readAtlas().view.z>z",arg=t['view']['z'])
            ready(p)
            assert state(p)['leg']==-1 and state(p)['states']['route']==idx
            tap('[data-do=overview]')
            tap('[data-do=badges]')
            t=state(p);q=t['stations'];a=validate_labels(t)
            assert not any('range' in s for s in q)
            report['ranges']=sorted(chunks)
            shot('individual')
        report['badges']=len(q)
        report['hidden']=[s['i'] for s in q if not s['found']]
        report['underControls']=p.evaluate("readAtlas().stations.filter(s=>document.elementFromPoint(s.ax,s.ay)?.id!=='ink').map(s=>s.i)")
        report['longLeaders']=sum(1 for s in q if math.hypot(s['x']-s['ax'],s['y']-s['ay'])>70)
        log(tag,'overview',report)
        if quick:return
        assert len(q)==37 and not report['hidden']+report['underControls']
        tap('#travel [data-do=endRoute]')
        assert state(p)['view']==t['view'] and validate_labels(state(p))==a
        assert search('往东探索').count()==1
        tap('#drawer [data-route="27"]')
        tap('[data-open=itinerary]')
        assert p.locator('#drawer [data-leg]').count()==37
        tap('#drawer [data-leg="16"]')
        assert '去程' in p.locator('.episode').inner_text()
        old=p.locator('.episode').inner_text()
        p.select_option('#steps','25');ready(p);shot('return')
        assert state(p)['selection']=='埃卡布港' and '返航' in p.locator('.episode').inner_text()!=old
        tap('#travel [data-do=related]')
        assert p.locator('#drawer [data-route="27"]').count()==2
        tap('#drawer [data-route="27"][data-start="25"]')
        assert state(p)['leg']==25
        tap('#travel [data-do=overview]')
        if touch:
            tap('[data-do=badges]')
            assert not any('range' in s for s in state(p)['stations'])
        for n in range(len(r['pts'])):
            dot=next(k for k in state(p)['stations'] if k['i']==n)
            if touch:p.touchscreen.tap(dot['ax'],dot['ay'])
            else:p.mouse.click(dot['ax'],dot['ay'])
            p.wait_for_function('n=>readAtlas().leg===n&&!readAtlas().states.overview',arg=n)
            ready(p)
            s=state(p)
            assert s['selection']==D['P'][r['pts'][n]]['t'],(tag,n,s['selection'])
            active=next(k for k in s['stations'] if k['i']==n)
            assert math.hypot(active['ax']-active['x'],active['ay']-active['y'])>active['radius']+17,(tag,n)
            assert len(p.locator('.episode').inner_text())>16
            tap('#travel [data-do=overview]')
        report['tapEveryBadge']=len(r['pts'])
        for j in [7,16,22,28,32]:
            p.select_option('#steps',str(j-1));ready(p)
            for n in (j,j+1):
                tap('#travel [data-do=next]');assert state(p)['leg']==n and state(p)['states']['route']==27
            tap('#travel [data-do=prev]');assert state(p)['leg']==j
        for word,start in [('659',14),('835',23),('919',33)]:
            found=search(word);assert found.count()==1
            tap('#drawer [data-route="27"]')
            if start is not None:assert state(p)['leg']==start,(word,state(p)['leg'])
            if word=='659':shot('tail')
        p.select_option('#steps','25');ready(p)
        search('钦聪灿');tap('#drawer [data-spot]')
        assert state(p)['leg']==25 and state(p)['selection']!='埃卡布港'
        tap('#travel [data-do=resume]')
        assert state(p)['selection']=='埃卡布港' and '返航' in p.locator('.episode').inner_text()
        # Recover old indices with and without a duplicated handover.
        for i,old,n in [(27,7,7),(28,7,14),(29,6,22),(30,3,25),(31,3,31),(32,3,35)]:
            p.evaluate("""([route,leg,id])=>{const s=readAtlas().states;delete s.routeSchema;
                localStorage.removeItem('aztec-reader-'+s.version);
                Object.assign(s,{version:1789,route,leg,selected:id,overview:false});
                localStorage.setItem('aztec-reader-'+s.version,JSON.stringify(s))}""",[i,old,r['pts'][n]])
            js_press(p,'#share');js_press(p,'#drawer [data-do=restore]')
            assert state(p)['states']['route']==idx and state(p)['leg']==n
        report['migrated']=6
        # A v2.2 save already had continuous station numbers. Never migrate it twice.
        p.evaluate("""id=>{const s=readAtlas().states;
            Object.assign(s,{version:1789,route:27,leg:25,selected:id,overview:false});
            localStorage.setItem('aztec-reader-1789',JSON.stringify(s))}""",r['pts'][25])
        js_press(p,'#share')
        assert '1789' in p.locator('#drawer [data-do=restore]').inner_text()
        js_press(p,'#drawer [data-do=restore]')
        assert state(p)['leg']==25 and state(p)['selection']=='埃卡布港'
        report['restoredV22']=True
        p.select_option('#steps','21');ready(p)
        tap('[data-do=togglePlay]')
        assert state(p)['leg']==22
        if tag!='small':
            p.wait_for_function('readAtlas().leg===23',timeout=11500);ready(p)
            assert state(p)['playing'] and state(p)['states']['route']==27
            report['autoplayAcrossTurn']=True
        tap('[data-do=togglePlay]')
        assert not state(p)['playing'] and not events and not state(p)['failures']
        report.update(passed=True,events=events[:])
        (folder/(tag+'-voyage.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
        log(tag,'passed')
    finally:p.context.close()
if __name__=='__main__':
    quick='quick' in sys.argv
    with browser() as br:run(br,'desktop',1376,828,False,quick)
    with sync_playwright() as pw:
        br=pw.webkit.launch(headless=True)
        try:
            run(br,'touch',390,844,True,quick)
            run(br,'small',320,568,True,quick)
        finally:br.close()
