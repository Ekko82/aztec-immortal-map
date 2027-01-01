"""Round-trip zoom regression against built files. No live site or analytics."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json, os, sys
from reader_check import ROOT, WEB, ready, serve

WHEEL = """async ([sign,n,delta,slowAt])=>{
 const ink=document.getElementById('ink'), start=performance.now();
 const wait=()=>new Promise(done=>requestAnimationFrame(()=>done(performance.now())));
 let last=start, peak=0;
 for(let i=0;i<n;i++){
  // Delay both the camera callback and the next input at the same frame.
  // No busy loop or global CPU throttling is needed for this stall.
  const frame=window.requestAnimationFrame;
  if(i===slowAt)window.requestAnimationFrame=cb=>setTimeout(()=>frame.call(window,cb),156);
  ink.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,
    clientX:Math.floor(innerWidth*.45),clientY:Math.floor(innerHeight*.41),
    deltaY:sign*delta}));
  const tick=wait();
  if(i===slowAt)window.requestAnimationFrame=frame;
  const now=await tick;
  peak=Math.max(peak,now-last);
  last=now;
 }
 while(!readAtlas().ready&&performance.now()-start<15000)await wait();
 return [Math.round(performance.now()-last),Math.round(peak)];
}"""

def remember(p):
    p.evaluate("""()=>{
      const c=document.getElementById('map');
      window.reference=c.getContext('2d').getImageData(0,0,c.width,c.height);
    }""")

def compare(p, first, last):
    assert all(abs(first['view'][k]-v)<1e-6 for k,v in last['view'].items())
    assert [r[:2] for r in last['labels']]==[r[:2] for r in first['labels']]
    assert first['centerSource']==last['centerSource']
    return p.evaluate("""()=>{
      const c=document.getElementById('map');
      if(c.width!==reference.width||c.height!==reference.height||c.style.transform)throw Error('camera not settled');
      const a=reference.data,b=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      let changed=0,peak=0,sum=0;
      for(let i=0;i<b.length;i+=4){
        const d=Math.max(Math.abs(b[i]-a[i]),Math.abs(b[i+1]-a[i+1]),Math.abs(b[i+2]-a[i+2]));
        if(d)changed++;
        if(d>peak)peak=d;
        sum+=d;
      }
      return [changed,peak,sum/(b.length/4)];
    }""")

def run(browser,phone,source,place='',rounds=3,quiet=3200):
    web=source.startswith('https:')
    ctx=browser.new_context(viewport=dict(width=390 if phone else 1440,height=844 if phone else 890),
        device_scale_factor=2 if phone else 1,is_mobile=phone,has_touch=phone,offline=not web,
        service_workers='block',reduced_motion='no-preference')
    errors,requests=[],[]
    try:
        ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;")
        if web:
            # This scenario expects idle requests. Test 3G and Data Saver
            # separately below, independent of the host's network estimate.
            ctx.add_init_script("""Object.defineProperty(navigator,'connection',
                {value:{effectiveType:'4g',saveData:false}})""")
            ctx.route('**/*',serve)
        p=ctx.new_page()
        p.on('pageerror',lambda e:errors.append(str(e)[:200]))
        p.on('console',lambda m:errors.append(m.text[:200]) if m.type=='error' else None)
        p.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http:','https:')) else None)
        p.goto(source+('#'+place if place else ''),timeout=50000)
        first=ready(p)
        assert first['tiles'] and not errors,errors
        remember(p)
        visible=len(requests)
        p.wait_for_timeout(quiet)
        warm=ready(p)
        before=warm.get('surfaceBuilds',0)
        n=len(requests)
        report=dict(phone=phone,file='web' if web else Path(source).name,area=place or 'home',
                    labels=len(first['labels']),start=first.get('surfaceBuilds'),warmed=before,
                    idleRequests=n-visible,cycles=[])
        for i in range(rounds):
            timings=[]
            for sign in [-1,1]:
                t=p.evaluate(WHEEL,[sign,10,48])
                current=ready(p)
                expected=first['view']['z']+(1.392 if sign<0 else 0)
                assert abs(current['view']['z']-expected)<1e-6,current['view']
                count=current.get('surfaceBuilds',0)
                timings.append(dict(settle=t[0],peak=t[1],new=count-before,requests=len(requests)-n,
                                    pixels=current['pixels']))
                n=len(requests)
                before=count
            pixels=compare(p,first,current)
            report['cycles'].append(dict(steps=timings,diff=pixels))
        assert not errors,errors
        assert (not requests if not web else all(q.startswith(WEB) for q in requests))
        return report
    finally:
        ctx.close()

def verify(report):
    assert report['warmed']>report['start'],report
    for cycle in report['cycles'][1:]:
        assert all(t['new']==0 and t['requests']==0 for t in cycle['steps']),report
        # Ignore minor antialiasing differences at edges. A stale level or
        # missing tile affects large areas, even with the same label list.
        assert cycle['diff'][2]<0.1,cycle['diff']

def touch_rounds(browser):
    """Two simulated touch points from Chromium's input API. No wheel emulation."""
    ctx=browser.new_context(viewport=dict(width=390,height=844),device_scale_factor=2,
                            is_mobile=True,has_touch=True,service_workers='block')
    try:
        ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
        ctx.route('**/*',serve)
        p=ctx.new_page()
        requests,errors=[],[]
        p.on('request',lambda r:requests.append(r.url) if r.url.startswith(WEB) else None)
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.goto(WEB)
        first=ready(p)
        remember(p)
        cd=ctx.new_cdp_session(p)
        def touch(event,d=0):
            points=[dict(x=190+side*d,y=390,id=i,force=.5) for i,side in enumerate((-1,1))] if d else []
            cd.send('Input.dispatchTouchEvent',dict(type=event,touchPoints=points))
        spread=list(range(44,115,5))
        counts=[]
        for i in range(3):
            n=len(requests)
            built=ready(p)['surfaceBuilds']
            for steps in (spread,spread[::-1]):
                touch('touchStart',steps[0])
                for d in steps[1:]:
                    touch('touchMove',d)
                touch('touchEnd')
                state=ready(p)
                if steps is spread:
                    assert 1.35<state['view']['z']-first['view']['z']<1.4,state['view']
            counts.append((len(requests)-n,state['surfaceBuilds']-built))
            assert compare(p,first,state)[2]<.1
        assert counts[1:]==[(0,0),(0,0)] and not errors,(counts,errors)
        print('Pinch requests and new surfaces',counts,flush=True)
    finally:
        ctx.close()

def idle_policy(browser,connection):
    """Idle network use must yield to the reader and fail independently."""
    ctx=browser.new_context(viewport=dict(width=390,height=844),device_scale_factor=2,
                            is_mobile=True,has_touch=True,service_workers='block')
    try:
        ctx.route('**/*',serve)
        ctx.add_init_script("""
          window.__atlasProbe=f=>window.readAtlas=f;
          Object.defineProperty(navigator,'connection',{value:"""+json.dumps(connection)+"""});
          const normal=window.fetch.bind(window);
          window.idle=[],window.active=[],window.inflight=0,window.peak=0;
          window.fetch=async(url,opts={})=>{
            if(opts.priority!=='low'){active.push(String(url));return normal(url,opts)}
            idle.push(String(url));peak=Math.max(peak,++inflight);
            try{
              if(idle.length===1)throw Error('simulated idle transfer failure');
              await new Promise(done=>setTimeout(done,50));
              return await normal(url,opts);
            }finally{inflight--}
          };
        """)
        p=ctx.new_page()
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)[:150]))
        p.goto(WEB)
        s=ready(p)
        remember(p)
        p.wait_for_timeout(2100)
        idle,peak=p.evaluate('()=>[idle,peak]')
        if connection.get('saveData') or connection['effectiveType']=='3g':
            assert not idle,idle
        else:
            assert len(idle)>3 and peak==3 and len(idle)==len(set(idle)),(idle,peak)
        assert ready(p)['view']==s['view'] and not p.locator('#retryData').is_visible()
        for sign in (-1,1):
            p.evaluate(WHEEL,[sign,10,48])
            state=ready(p)
        assert compare(p,s,state)[2]<.1 and not errors,errors
        assert not p.locator('#retryData').is_visible()
        print('Idle policy',connection,'idle requests',len(idle),'OK',flush=True)
    finally:
        ctx.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        for phone in (False,True):
            b=pw.webkit.launch() if phone else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                for source in [WEB]+([] if '--quick' in sys.argv else [
                    (ROOT/('dist/aztec-immortal-map'+suffix+'.html')).as_uri() for suffix in ('-lite','')]):
                    result=run(b,phone,source)
                    print(json.dumps(result),flush=True)
                    verify(result)
                if '--quick' not in sys.argv:
                    # The next river class in Petén used to need a separate
                    # foreground request even after all the relief was ready.
                    maya=run(b,phone,WEB,'view=-89.65,17.44,8.5',rounds=2)
                    verify(maya)
                    assert not maya['cycles'][0]['steps'][0]['requests'],maya
                    print('Maya first zoom after idle',maya['cycles'][0],flush=True)
                if not phone and '--quick' not in sys.argv:
                    touch_rounds(b)
                    for link in [dict(saveData=True,effectiveType='4g'),dict(effectiveType='3g'),dict(effectiveType='4g')]:
                        idle_policy(b,link)
            finally:
                b.close()
