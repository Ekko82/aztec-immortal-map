"""Check all pre-1.5 stops in delayed mobile preview, deep links and V2 saves."""
from retry_tracks import Tracks, ready, ROOT, server, sync_playwright
import threading,os
class Preview(Tracks):
    proceed=threading.Event()
    def copyfile(self,f,out):
        if self.path!='/':return super().copyfile(f,out)
        doc=f.read()
        k=doc.index(b'<script type="application/x-atlas-deflate" id="packs">')
        out.write(doc[:k]);out.flush()
        self.proceed.wait(25)
        out.write(doc[k:])

# Stop numbers here are one-based. IDs come straight from pre-1.5 story.json.
old={4:([262,263,248,264,244,219],[1,3,5,6,7,9]),
     18:([35,79,38,85,84],[1,3,4,5,6]),
     19:([38,84,86,131,132,88,12,79],[1,2,3,4,5,7,8,9]),
     8:(list(range(265,275)),[1,2,3,4,5,6,7,8,10,12]),
     9:([*range(275,292),274],[2,3,4,5,6,7,8,9,10,12,15,16,17,18,19,20,21,22])}
cases=[[route,i+1,target,point] for route,(points,ordinals)in old.items() for i,(target,point)in enumerate(zip(ordinals,points))]
def check(br,base):
    Preview.proceed.clear();Tracks.reads.clear()
    ctx=br.new_context(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,
                       reduced_motion='reduce',accept_downloads=False)
    errors=[]
    try:
        p=ctx.new_page();p.set_default_timeout(11000)
        p.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('response',lambda r:errors.append([r.status,r.url.rsplit('/',1)[-1]]) if r.status>=400 else None)
        p.on('requestfailed',lambda r:errors.append([r.failure,r.url.rsplit('/',1)[-1]]) if not r.is_navigation_request() else None)
        p.on('request',lambda r:None if r.url.startswith((base,'data:','blob:')) else errors.append(r.url))
        p.add_init_script(script="""localStorage.setItem('aztec-reader-bookmarks-v1',JSON.stringify(%s));""" %
                          ['r-%d-%d-%d'%(r-1,j-1,i) for r,j,_,i in cases])
        p.goto(base+'#route=8&stop=9',wait_until='commit')
        p.locator('#reader-start [data-begin]:visible').wait_for()
        assert not Tracks.reads
        p.evaluate("""async items=>{
            const begin=document.querySelector('#reader-start [data-begin]');
            for(const [r,i,next] of items){
              const h='#route='+r+'&stop='+i;
              if(location.hash!==h)await new Promise(done=>{
                window.addEventListener('hashchange',done,{once:true});location.hash=h;
              });
              if(begin.hidden||!begin.textContent.includes('第 '+next+' 站')||location.hash!==h)
                throw Error([h,begin.textContent,location.hash].join(' '));
            }
        }""",cases)
        p.locator('#reader-start [data-begin]').tap()
        assert p.evaluate("location.hash==='#route=9&stop=22&edition=3'")
        Preview.proceed.set()
        p.wait_for_function('window.readAtlas&&readAtlas().leg===21')
        p.wait_for_function('readAtlas().ready')
        print('first state',p.evaluate('[readAtlas().selection,readAtlas().failures.slice(0,2)]'),errors[:4],Tracks.reads,flush=True)
        assert ready(p)['states']['selected']==274
        print('early links',len(cases),'and migration passed',flush=True)
        p.evaluate("""async items=>{
          for(const [r,i,next,id] of items){
            const h='#route='+r+'&stop='+i;
            await new Promise(done=>{window.addEventListener('hashchange',done,{once:true});location.hash=h});
            const a=readAtlas();
            if(a.states.route!==r-1||a.leg!==next-1||a.states.selected!==id)throw Error([h,a.leg,id].join(' '));
          }
        }""",cases)
        ready(p)
        print('map links',len(cases),'passed',flush=True)
        for route,orig,new,point in [cases[i] for i in (1,4,10,12,21,22,23,32,33,40)]:
            p.evaluate("""([r,i,p])=>{
                const s=readAtlas().states;
                localStorage.removeItem('aztec-reader-'+s.version);
                Object.assign(s,{version:1789,routeSchema:2,route:r-1,leg:i-1,selected:p,overview:false});
                localStorage.setItem('aztec-reader-1789',JSON.stringify(s));
            }""",[route,orig,point])
            p.locator('#share').tap()
            p.locator('#drawer [data-do=restore]').tap()
            p.wait_for_function("""([r,j,t])=>{const a=readAtlas();
               return a.states.route===r-1&&a.leg===j-1&&a.states.selected===t}""",arg=[route,new,point])
            ready(p)
        p.locator('#search').dispatch_event('input')
        p.locator('#drawer [data-open="bookmarks"]').first.click()
        found=p.locator('#drawer .bookmarks [data-bookmark]').evaluate_all('bs=>bs.map(b=>b.dataset.bookmark)')
        expected=['r-%d-%d-%d'%(r-1,k-1,i) for r,_,k,i in cases]
        assert found==expected,(set(expected)-set(found),set(found)-set(expected))
        print('pre-1.5 bookmarks',len(found),'passed')
        assert Tracks.reads==['ok'],Tracks.reads
        assert not errors,errors[:2]
        print('legacy saves 10 passed, one track request',flush=True)
    finally:
        Preview.proceed.set();ctx.close()

with server(ROOT,Preview) as url,sync_playwright() as pw:
    for typ in ('chromium','webkit'):
        opts={} if typ=='webkit' else dict(channel=os.getenv('CHANNEL'),args=['--disable-background-networking','--no-first-run'])
        br=getattr(pw,typ).launch(headless=True,**opts)
        try:
            print(typ,flush=True)
            check(br,url)
        finally:br.close()
        assert not br.is_connected()
print('resources closed')
