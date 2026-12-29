"""Find the two Xing'an garrisons by voice input, chapter and map labels."""
from pathlib import Path
import os, json
from playwright.sync_api import sync_playwright
from common import FILE
from guides import jump
from reader_check import WEB, serve, ready, open_map, progress

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'qa'/'xing-an'
TERMS=json.loads((ROOT/'data/gazetteer.json').read_bytes())
ID={t['name']:t['id'] for t in TERMS}
WEST,EAST,BOTH='土鲁亭山卫','朵儿必河卫','兴安岭诸卫所'
WEST_R,EAST_R='牛满河上游','恨古河谷'


def check(ctx,mobile,w,h):
    center='#view=134.92,52.02,'
    page=open_map(ctx,(WEB if mobile else FILE.as_uri())+center+'6.4',w,h)
    pick=page.touchscreen.tap if mobile else page.mouse.click
    def shot(name):
        OUT.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=OUT/f'{name}-{w}.jpg',quality=93,scale='css')
    def labels(s,required):
        names={word:(x,y,rect) for i,word,x,y,rect,extra in s['labels'] if not extra}
        missing=[name for name in required if name not in names]
        if missing:
            shot('missing')
        assert not missing,(w,s['view'],missing,list(names)[:24])
        for name in required:
            a,b,r=names[name]
            assert page.evaluate('pt=>document.elementFromPoint(...pt)?.id',[a,b])=='ink',(w,name,a,b)
            assert not any(min(r[2],e[2])>max(r[0],e[0]) and min(r[3],e[3])>max(r[1],e[1])
                           for other,(_,_,e) in names.items() if other!=name),(name,w)
        return names
    try:
        for z in (5.4,6.4,6.85):
            s=jump(page,center+str(z))
            labels(s,[WEST,EAST]+([WEST_R,EAST_R] if z>=6.35 else []))
            if z==6.4:shot('banks')
        for name,r,x,y in [(WEST,WEST_R,133.1684,51.6145),(EAST,EAST_R,136.5186,52.4045)]:
            for z in (7.5,9.25,11.1):
                s=jump(page,f'#view={x},{y},{z}')
                a,b,_=labels(s,[name,r])[name]
            pick(a,b)
            page.wait_for_function('id=>readAtlas().states.figure===id',arg=ID[name],timeout=6000)
            assert '大致方位' in page.locator('.lexicon').inner_text()
            shot('entry-'+('west' if name==WEST else 'east'))
        print('Labels and taps',w,flush=True)
        search=page.locator('#search')
        for q,name in [('多尔必和卫',EAST),('图鲁庭山卫',WEST),('duo er bi he wei',EAST),
                       ('Tǔlǔtíngshānwèi',WEST),('这么大的宝寨',WEST),('土魯亭山衛',WEST),
                       ('朵兒必河衛',EAST),('第1551章 图鲁庭山卫',WEST),('兴安岭的卫所',BOTH)]:
            search.fill(q)
            target=page.locator('#drawer [data-figure="'+ID[name]+'"]')
            if not target.count():shot('nohit')
            assert target.count(), (q,page.locator('#drawer').inner_text()[:120])
            if q in ['多尔必和卫','图鲁庭山卫','Tǔlǔtíngshānwèi']:
                assert '读音相近' in page.locator('#drawer').inner_text()
            if q=='多尔必和卫':shot('sound')
            search.press('Enter')
            state=ready(page)['states']
            assert state.get('figure')==ID[name],(q,state)
        assert state.get('compare')=='names'
        shot('three')
        search.fill('多尔必和卫和图鲁庭山卫')
        assert page.locator('.suggestedNames .termRow').count()==2,page.locator('#drawer').inner_text()[:180]
        search.press('Enter')
        assert page.locator('.suggestedNames').is_visible()
        search.fill('1551');search.press('Enter')
        s=ready(page)
        assert s['states']['figure']=='chapter-1551'
        for k in [WEST,EAST]:
            assert page.locator('.figDetail [data-figure="'+ID[k]+'"]').count()
        page.locator('[data-viewtheme="scene2"]').first.click()
        s=ready(page)
        assert s['states']['compare']=='scene2'
        shot('recall')
        labels(s,[WEST,EAST,WEST_R,EAST_R])
        for n,target in [(1551,'堡寨'),(1552,'三卫'),(1554,'铜印'),(1555,'三卫')]:
            s=jump(page,f'#figure=chapter-{n}')
            assert target in page.locator('.chapterHead').inner_text(),n
        print('PASS regional names, chapter and speech lookup',w,flush=True)
        # Every named area that borrows a nearby reference point should
        # remain readable above the information panel when opened directly.
        positioned=[t for t in TERMS if t.get('mapLabel')]
        for t in positioned:
            s=jump(page,'#figure='+t['id'])
            labels(s,[t['name']])
        print('PASS',len(positioned),'focused labels',w,flush=True)
    finally:
        page.close()


def main():
    with sync_playwright() as pw:
        for mobile in (False,True):
            b=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                ctx=b.new_context(offline=True,is_mobile=mobile,has_touch=mobile,
                                  device_scale_factor=2 if mobile else 1,reduced_motion='reduce')
                ctx.set_default_timeout(7000)
                ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
                errors=[]
                ctx.on('weberror',lambda e:errors.append(str(e.error)))
                if mobile:ctx.route('**/*',serve)
                for w,h in ([(390,844),(320,568)] if mobile else [(1380,816)]):
                    check(ctx,mobile,w,h)
                assert not errors,errors
                ctx.close()
            finally:
                b.close()
            assert not b.is_connected()


if __name__=='__main__':main()
