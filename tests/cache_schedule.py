"""Real browsers, local responses only. Playwright routing disables HTTP caching."""
import os
import re
import sys
from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, ready, serve
from zoom_cache import remember, compare, WHEEL

MAYA = WEB + '#view=-89.65,17.44,8.5'
INIT = """
window.__atlasProbe=f=>window.readAtlas=f;
Object.defineProperty(navigator,'connection',{value:{effectiveType:'4g',saveData:false}});
const nativeFetch=window.fetch.bind(window);
window.stats={aborted:0,idle:0,arrivals:0,wire:0,regions:[]};
window.fetch=async(url,opts={})=>{
  if(opts.priority==='low'){
    stats.idle++;
    if(window.hold)await new Promise((resolve,reject)=>{
      const cancel=()=>{stats.aborted++;reject(new DOMException('Cancelled','AbortError'))};
      if(opts.signal.aborted)cancel();else opts.signal.addEventListener('abort',cancel,{once:true});
    });
  }else stats.arrivals++;
  const res=await nativeFetch(url,opts);
  const n=Number(res.headers.get('Content-Length'));
  if(opts.priority==='low')stats.wire+=n;
  const start=Number((res.headers.get('Content-Range')||'bytes 0-').slice(6).split('-')[0]);
  stats.regions.push([String(url),start,start+n]);
  return res;
};
window.saved=()=>new Promise((resolve,reject)=>{
 const op=indexedDB.open('aztec-map-packs',1);
 op.onerror=()=>reject(op.error);
 op.onsuccess=()=>{
   const db=op.result;
   const r=db.transaction('data').objectStore('data').get('@index');
   r.onsuccess=()=>{db.close();resolve(r.result||[])};
   r.onerror=()=>{db.close();reject(r.error)};
 };
});
"""

def respond(route, traffic, policy):
    url=route.request.url
    path=url.removeprefix(WEB)
    if not url.startswith(WEB) or not re.fullmatch(r'data/(?:packs|overlays)/[a-z0-9-]+\.bin',path):
        return serve(route)
    raw=(ROOT/path).read_bytes()
    match=re.fullmatch(r'bytes=(\d+)-(\d+)',route.request.headers.get('range',''))
    headers={'Cache-Control':policy,'Accept-Ranges':'bytes','Content-Type':'application/octet-stream'}
    if match:
        a,b=map(int,match.groups())
        assert 0<=a<=b<len(raw)
        headers['Content-Range']=f'bytes {a}-{b}/{len(raw)}'
        raw=raw[a:b+1]
    traffic.append((path,len(raw),bool(match)))
    headers['Content-Length']=str(len(raw))
    route.fulfill(status=206 if match else 200,headers=headers,body=raw)

def non_overlapping(p):
    seen={}
    for key,a,b in p.evaluate('stats.regions'):
        spans=seen.setdefault(key,[])
        assert all(a>=j or b<=i for i,j in spans),(key,a,b,spans)
        spans.append((a,b))
    return sum(len(values)>1 for values in seen.values())

def exercise(browser, phone, mode):
    traffic,errors=[],[]
    ctx=browser.new_context(viewport=dict(width=390 if phone else 1440,height=844 if phone else 890),
        device_scale_factor=2 if phone else 1,is_mobile=phone,has_touch=phone,service_workers='block')
    try:
        policy='no-store' if mode=='no-store' else 'public,max-age=600'
        ctx.route('**/*',lambda route:respond(route,traffic,policy))
        ctx.add_init_script(INIT+{
            'blocked':"Object.defineProperty(window,'indexedDB',{get(){throw new Error('unavailable')}});",
            'no-store':"navigator.connection.saveData=true;",
            'cancel':"window.hold=true;",
            'quota':"""const put=IDBObjectStore.prototype.put;
                        IDBObjectStore.prototype.put=function(...a){
                          if(this.name==='data')throw new DOMException('Full','QuotaExceededError');
                          return put.apply(this,a);
                        };"""
        }.get(mode,''))
        def open_maya():
            p=ctx.new_page()
            p.on('pageerror',lambda e:errors.append(str(e)[:180]))
            p.goto(MAYA)
            return p,ready(p)
        p,first=open_maya()
        assert any(part for _,_,part in traffic),traffic[:2]
        start=len(traffic)
        remember(p)
        if mode=='normal':
            p.wait_for_timeout(5900)
            warm=ready(p)
            s=p.evaluate('stats')
            assert 0<s['wire']<=(3500000 if phone else 3800000),s
            mark=len(traffic)
            for sign in (1,-1,1,-1):
                p.evaluate(WHEEL,[sign,10,48])
                now=ready(p)
                assert now['surfaceBuilds']==warm['surfaceBuilds'] and len(traffic)==mark,(sign,traffic[mark:])
            delta=compare(p,first,now)[2]
            assert delta<.1,delta
            stored=p.evaluate('saved()')
            assert stored and all(re.fullmatch(r'(?:overlays/)?[a-z0-9-]+-[a-f0-9]{16}',k) for k,_ in stored)
            colours=sum(span[2] for _,span in stored if len(span)>2)
            assert 0<colours<=(8 if phone else 17)*1048576
            total=sum(span[1] for _,span in stored)+colours
            assert 0<total<=(24 if phone else 48)*1048576
            assert non_overlapping(p)>0
            print('cold',start,'idle',mark-start,'bytes',s['wire'],'stored',len(stored),total,'delta',delta)
            p.close()
            traffic.clear()
            p,last=open_maya()
            assert last['centerSource']==first['centerSource'] and last['view']==first['view']
            assert [r[:2] for r in last['labels']]==[r[:2] for r in first['labels']]
            print('reopen',len(traffic),'requests, builds',first['surfaceBuilds'],last['surfaceBuilds'])
            assert not traffic,traffic[:5]
            assert last['surfaceBuilds'] < first['surfaceBuilds']
            # Changing the lighting rule invalidates colours alone. Simulate
            # a previous revision and keep the original compressed heights.
            awaiter = """() => new Promise((resolve,reject)=>{
              const op=indexedDB.open('aztec-map-packs',1);
              op.onerror=()=>reject(op.error);
              op.onsuccess=()=>{
                const db=op.result, tx=db.transaction('data','readwrite');
                tx.oncomplete=()=>{db.close();resolve()};
                tx.onabort=()=>{db.close();reject(tx.error)};
                const cursor=tx.objectStore('data').openCursor();
                cursor.onsuccess=()=>{
                  const row=cursor.result;
                  if(!row)return;
                  const v=row.value;
                  if(v.shades){v.revision='previous';row.update(v)}
                  row.continue();
                };
              };
            })"""
            signature=p.evaluate("document.querySelector('#map').toDataURL()")
            p.evaluate(awaiter)
            p.close()
            traffic.clear()
            p,rebuilt=open_maya()
            assert not traffic,traffic[:5]
            assert rebuilt['surfaceBuilds']==first['surfaceBuilds']
            assert rebuilt['centerSource']==first['centerSource']
            # Compare decoded pixels. Different PNG encodings or tiny river
            # edge antialiasing differences do not indicate a lost tile.
            p.evaluate("""async src=>{
                const image=new Image();
                image.src=src;await image.decode();
                const c=document.createElement('canvas');
                c.width=image.width;c.height=image.height;
                const g=c.getContext('2d');
                g.drawImage(image,0,0);
                window.reference=g.getImageData(0,0,c.width,c.height);
            }""", signature)
            pixels=compare(p,last,rebuilt)
            print('rebuild pixel delta',pixels)
            assert pixels[2]<.1,pixels
        elif mode=='overview':
            p.wait_for_timeout(5600)
            p.evaluate("document.querySelector('[data-open=share]').click()")
            button=p.locator('[data-do=worldCache]')
            button.scroll_into_view_if_needed()
            box=p.locator('#overviewSave')
            assert box.is_visible() and button.is_enabled()
            assert box.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
            orig=p.evaluate('saved()')
            mark=len(traffic)
            state=ready(p)
            button.click()
            p.wait_for_function('async n=>(await saved()).length>=n+3',arg=len(orig))
            button.click()
            p.wait_for_timeout(450)
            paused=len(traffic)
            assert paused>mark and '继续' in button.text_content()
            p.wait_for_timeout(520)
            assert paused==len(traffic)
            button.click()
            p.wait_for_function("document.querySelector('#overviewSave progress').value===100",timeout=40000)
            stored=p.evaluate('saved()')
            assert '已预存' in button.text_content() and not button.is_enabled()
            assert ready(p)['surfaceBuilds']==state['surfaceBuilds']
            assert sum(n for _,n,_ in traffic[mark:])<=4200000
            assert non_overlapping(p)>0
            assert compare(p,first,ready(p))[2]<.1
            print('overview added',len(stored)-len(orig),'packs',sum(n for _,n,_ in traffic[mark:]),'bytes')
            p.close()
            p,last=open_maya()
            p.evaluate("document.querySelector('[data-open=share]').click()")
            assert p.locator('#overviewSave progress').evaluate('el=>el.value')==100
            p.locator('[data-do=save]').click()
            before=p.evaluate('JSON.stringify(localStorage)')
            assert before!='{}'
            p.locator('[data-do=clearMaps]').click()
            p.wait_for_function('async ()=>(await saved()).length===0')
            assert p.evaluate('JSON.stringify(localStorage)')==before
            assert p.locator('#overviewSave progress').evaluate('el=>el.value')==0
            assert ready(p)['view']==first['view']
        elif mode=='cancel':
            p.wait_for_function('stats.idle>=2')
            p.evaluate("window.hold=false;location.hash='view=126.55,43.85,9.2'")
            p.wait_for_function("readAtlas().view.x>120 && readAtlas().ready")
            assert ready(p)['tiles']
            assert p.evaluate('stats.aborted')>=2,p.evaluate('stats')
        else:
            p.wait_for_timeout(1150)
            if mode=='no-store':
                assert not p.evaluate('saved()') and not p.evaluate('stats.idle')
            if mode in ('quota','blocked'):
                p.evaluate("document.querySelector('[data-open=share]').click()")
                p.wait_for_function("document.querySelector('[data-do=worldCache]').disabled")
                p.locator('#drawer [data-do=close]').first.click()
            for sign in (1,-1):
                p.evaluate(WHEEL,[sign,10,48])
                last=ready(p)
            assert compare(p,first,last)[2]<.1
        assert not errors and not p.locator('#retryData').is_visible(),errors
        print('phone' if phone else 'desktop',mode,'passed')
    finally:
        ctx.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        for phone in (True,False):
            br=pw.webkit.launch() if phone else pw.chromium.launch(channel=os.environ.get('CHANNEL') or None)
            try:
                for mode in (sys.argv[1:] or ['normal','blocked','no-store','quota','cancel','overview']):
                    exercise(br,phone,mode)
            finally:
                br.close()
