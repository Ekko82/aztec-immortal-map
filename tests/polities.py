"""The same phrase can describe different groups in different chapters.

Run after tools/build.py. Serve only files from the working copy, with the
browser offline. Each label must remain both visible and touchable.
"""
import json
import os

from playwright.sync_api import sync_playwright
from guides import jump
from reader_check import ROOT, WEB, serve, ready, open_map, tap, progress, check_view, copy_link
from routes import validate_labels


def read(name):
    return json.loads((ROOT/'data'/(name+'.json')).read_bytes())


terms = {t['name']: t for t in read('gazetteer')}
by_id = {t['id']: t for t in terms.values()}
places = read('story')['P']
output = ROOT/'qa'/'polities'


def marker(name):
    return terms[name]['id']


def check_sources():
    for t in terms.values():
        other = t.get('related', [])
        assert len(other) == len(set(other)) and t['id'] not in other
        assert all(key in by_id for key in other), t['name']
        if 'labels' in t:
            assert len(t['tabs']) == 2 and all(t['tabs'])
            assert list(map(int, t['labels'])) == t['anchors']
    assert terms['外围十一邦']['anchors'] == terms['传统七邦']['anchors'] + terms['新征服四邦']['anchors']
    assert terms['传统七邦']['anchors'] == terms['北方四邦']['anchors'] + terms['南方三邦']['anchors']
    assert terms['特拉斯卡拉四邦']['anchors'] == terms['特拉斯卡拉北方两邦']['anchors'] + terms['特拉斯卡拉南方两邦']['anchors']
    assert set(terms['特拉斯卡拉邦']['anchors']) == {108,109,110,111}
    coast = terms['海滨十城']['anchors']
    assert len(coast)==10 and 349 in coast and 148 not in coast and 46 in coast
    assert places[667]['t']=='天台山国清寺' and places[667]['n']=='1547'


def check_labels(page, state, term, use_names):
    validate_labels(state)
    labels = {v[0]: v for v in state['labels']}
    for i in term['anchors']:
        text = term['labels'][str(i)] if use_names else places[i].get('label') or places[i]['t']
        assert i in labels and labels[i][1]==text, (term['name'],i,text,labels.get(i),state['view'])
    points = [labels[i][2:4] for i in term['anchors']]
    elements = page.evaluate('pts=>pts.map(p=>document.elementFromPoint(...p)?.id)',points)
    assert set(elements)=={'ink'}, (term['name'],state['width'],elements)
    assert page.locator('#drawer').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    assert page.locator('#drawer [data-viewtheme][aria-pressed=true]').count()==1


def chapter_links(page):
    for n, show, hide in [(492,'特拉斯卡拉南方两邦','高山城与盐湖城'),
                          (1455,'高山城与盐湖城','特拉斯卡拉南方两邦'),
                          (495,'墨西加十一邦','外围十一邦'),
                          (1079,'外围十一邦','墨西加十一邦'),
                          (765,'龙兰塞','特拉斯卡拉南方两邦')]:
        jump(page, '#figure=chapter-'+str(n))
        assert page.locator('#drawer [data-figure="'+marker(show)+'"]').count(), (n,show)
        assert not page.locator('#drawer [data-figure="'+marker(hide)+'"]').count(), (n,hide)
    for q, matches in [('十一邦',['墨西加十一邦','外围十一邦']),
                       ('南方兩邦',['特拉斯卡拉南方两邦','高山城与盐湖城']),
                       ('龍蘭要塞',['龙兰塞']), ('崎溪塞',['崎溪塞'])]:
        page.locator('#search').fill(q)
        for name in matches:
            assert page.locator('#drawer .termRow[data-figure="'+marker(name)+'"]').count(), (q,name)
    for q, i in [('欽聰燦',35), ('喬盧拉邦',42), ('隱蛇聖城',49), ('雪山鯨島',202),
                 ('開原互市',262), ('國清寺',667), ('先祖神峰',232)]:
        page.locator('#search').fill(q)
        assert page.locator(f'#drawer [data-spot="{i}"]').count(), (q,i)
    page.locator('#search').fill('吳淞江')
    assert page.locator('#drawer [data-landmark=wusong]').count()
    page.locator('#search').fill('蘇州河')
    tap(page,'#drawer [data-landmark=wusong]')
    tap(page,'#drawer [data-do=traceRiver]')
    state = tap(page,'#drawer [data-do=intoRiver]')
    assert state['states']['landmark']=='huangpu-lower' and state['states']['downstream']


def retention(page):
    start = jump(page,'#route=28&stop=26&layers=clans')
    page.locator('#search').fill('十一邦')
    first = tap(page,'#drawer .termRow[data-figure="'+marker('墨西加十一邦')+'"]')
    assert progress(first)[:2] == progress(start)[:2]
    second = tap(page,'#drawer [data-figure="'+marker('外围十一邦')+'"]')
    changed = tap(page,'#drawer [data-viewtheme=names]')
    check_view(changed, second)
    assert changed['states']['layers']==start['states']['layers']
    link = copy_link(page)
    assert 'compare=names' in link and marker('外围十一邦') in link
    restored = jump(page, '#'+link.split('#',1)[1])
    assert restored['states']['compare']=='names'
    assert restored['states']['layers']==start['states']['layers']
    check_view(changed,restored)
    assert progress(tap(page,'#drawer [data-do=resume]'))==progress(start)


def run(br, width, height, mobile):
    errors=[]
    ctx=br.new_context(is_mobile=mobile,offline=True,has_touch=True,reduced_motion='reduce',
                       device_scale_factor=2 if width==390 else 1)
    try:
        ctx.set_default_timeout(10000)
        ctx.route('**/*',serve)
        ctx.on('weberror',lambda e:errors.append(str(e.error)))
        ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f; Object.defineProperty(navigator,'clipboard',{value:undefined})")
        page=open_map(ctx,WEB+'#figure='+marker('外围十一邦'),width,height)
        pairs=0
        for t in terms.values():
            if 'labels' not in t:continue
            base=jump(page,'#figure='+t['id'])
            check_labels(page,base,t,False)
            state=tap(page,'#drawer [data-viewtheme=names]')
            check_labels(page,state,t,True)
            check_view(base,state)
            if t['name'] in ['海滨十城','外围十一邦','特拉斯卡拉四邦']:
                page.screenshot(path=output/(t['id']+'-'+str(width)+'.png'),scale='css')
            check_view(base,tap(page,'#drawer [data-viewtheme=base]'))
            pairs+=1
        if width in (390,1320):
            chapter_links(page)
            retention(page)
        assert not errors,errors[:3]
        print(width,height,pairs,'gazetteer comparisons, label positions and links passed',flush=True)
    finally:
        ctx.close()


if __name__=='__main__':
    check_sources()
    output.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        for phone in (False,True):
            br=pw.webkit.launch(headless=True) if phone else pw.chromium.launch(channel=os.getenv('CHANNEL') or None,headless=True)
            try:
                for w,h in ([(390,844)] if phone else [(1320,798),(320,568),(667,375)]):
                    run(br,w,h,w<760)
            finally:
                br.close()
            assert not br.is_connected()
