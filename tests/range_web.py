"""Compare rendered maps and backups with and without HTTP byte ranges."""
from pathlib import Path
from collections import Counter
import os, json, re, sys, threading
from web import ROOT,QA,Silent,ready,blocks,server,sync_playwright

class Bytes(Silent):
    mode='full'
    events=[]
    fault=None
    injected=set()
    lock=threading.Lock()

    def do_GET(self):
        if not re.fullmatch(r'/data/(?:packs|overlays)/[a-zA-Z0-9-]+\.bin',self.path):
            return super().do_GET()
        raw=(ROOT/self.path[1:]).read_bytes()
        match=re.fullmatch(r'bytes=(\d+)-(\d+)',self.headers.get('Range',''))
        status=200
        body=raw
        if match and self.mode!='full':
            a,b=map(int,match.groups())
            assert 0<=a<=b<len(raw)
            status=206
            body=raw[a:b+1]
            with self.lock:
                if self.fault is None and self.mode in ('wrong','short','refuse'):
                    Bytes.fault=self.path
                    self.injected.add((self.mode,self.path))
                    if self.mode=='wrong':a+=1;b+=1
                    if self.mode=='short':body=body[:-1]
                    if self.mode=='refuse':body=b'';status=416
        self.events.append((self.path,status,len(body),len(raw)))
        self.send_response(status)
        self.send_header('Content-Type','application/octet-stream')
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Cache-Control','no-store')
        if status==206:self.send_header('Content-Range',f'bytes {a}-{b}/{len(raw)}')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

def canvas(p):
    return p.evaluate("""async()=>{
      const c=document.getElementById('map');
      const px=c.getContext('2d').getImageData(0,0,c.width,c.height);
      const hash=await crypto.subtle.digest('SHA-256',px.data);
      return Array.from(new Uint8Array(hash)).map(x=>x.toString(16).padStart(2,'0')).join('');
    }""")

def difference(p,original):
    # A few antialiased edge pixels can vary slightly even for identical
    # decoded imagery. Measure the count and peak 8-bit colour difference.
    return p.evaluate("""async raw=>{
      const c=document.getElementById('map'),ref=new Image();
      ref.src=raw;await ref.decode();
      const tmp=document.createElement('canvas');
      tmp.width=c.width;tmp.height=c.height;
      const t=tmp.getContext('2d');
      t.drawImage(ref,0,0);
      const x=t.getImageData(0,0,c.width,c.height).data;
      const y=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      let count=0,peak=0;
      for(let i=0;i<x.length;i+=4){
        const d=Math.max(Math.abs(x[i]-y[i]),Math.abs(x[i+1]-y[i+1]),Math.abs(x[i+2]-y[i+2]));
        if(d){count++;peak=Math.max(d,peak)}
      }
      return [count,peak];
    }""",original)

def capture(engine,url,phone,cases,results):
    context=engine.new_context(viewport=dict(width=390,height=844) if phone else dict(width=1280,height=800),
        is_mobile=phone,has_touch=phone,device_scale_factor=2 if phone else 1,reduced_motion='reduce')
    errors=[]
    context.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    p=context.new_page()
    p.on('pageerror',lambda e:errors.append(str(e)))
    sent={}
    p.on('request',lambda r:sent.update({r:Bytes.mode}))
    def rejected(r):
        # A browser may reject an intentionally malformed Content-Range
        # before handing the incomplete body to JavaScript.
        # Error events from the previous document can arrive after a
        # navigation. Match its originating request, not the current page.
        mode=sent.get(r)
        path=r.url.removeprefix(url.rstrip('/'))
        if (mode,path) in Bytes.injected and r.headers.get('range'):
            print('Rejected injected response',mode,r.failure,flush=True)
            return
        errors.append((mode,path[:75],str(r.failure),r.headers.get('range'),list(Bytes.injected)))
    p.on('requestfailed',rejected)
    def open_view(key,mode):
        Bytes.mode=mode;Bytes.events.clear();Bytes.fault=None
        p.goto(url+'?test='+mode+'#'+key)
        # Two successive partial views can share a document. WebKit may
        # return from goto() before the hashchange has selected a new place.
        if key.startswith('place='):
            p.wait_for_function("i=>window.readAtlas && readAtlas().states.selected===i",arg=int(key[6:])-1)
        state=ready(p)
        assert not errors,errors[:3]
        packet=list(Bytes.events)
        if mode in ('wrong','short','refuse'):
            assert Bytes.fault
            assert [r[1] for r in packet if r[0]==Bytes.fault][-1]==200
        total=sum(k[2] for k in packet)
        labels=[(x[0],x[1]) for x in state['labels']]
        return [canvas(p),labels,state['tiles'],state['selection'] if 'selection' in state else None],total,packet
    try:
        Bytes.injected.clear()
        for key in cases:
            full,before,_=open_view(key,'full')
            ref=p.evaluate("document.getElementById('map').toDataURL()")
            thin,after,ev=open_view(key,'partial')
            changed,peak=(0,0) if full[0]==thin[0] else difference(p,ref)
            counts=Counter(e[1] for e in ev)
            record=dict(device='mobile' if phone else 'desktop',key=key,before=before,after=after,
                partial=counts[206],whole=counts[200],changed=changed,peak=peak,labels=full[1:]==thin[1:])
            results.append(record)
            print(record['device'],key or 'home',before,after,counts[206],changed,peak,record['labels'],flush=True)
            assert full[1:]==thin[1:],record
            assert after<=before
            if key=='place=479':
                assert counts[206]>0 and after<before*.55
                for fault in ['wrong','short','refuse']:
                    got,_,bad=open_view(key,fault)
                    assert got[1:]==full[1:] and (got[0]==full[0] or difference(p,ref)[1]<=1),(key,fault)
                print('Invalid range, short body and HTTP 416 recovered',flush=True)
        # Go out of the first interval, revisit the old viewport, then save
        # from a view with cached ranges. A saved file must hold every record.
        start,_,_=open_view('place=480','partial')
        camera=p.evaluate("readAtlas().view")
        first=p.evaluate("document.getElementById('map').toDataURL()")
        for h,key in [('place=479','满泾卫'),('place=480','福余卫')]:
            p.evaluate("h=>location.hash=h",h)
            p.wait_for_function("v=>readAtlas().selection===v",arg=key)
            ready(p)
        assert p.evaluate('readAtlas().view')==camera
        assert canvas(p)==start[0] or difference(p,first)[1]<=1
        if not phone:
            p.evaluate("document.querySelector('[data-open=share]').click()")
            with p.expect_download(timeout=90000) as dl:p.locator('[data-do=html]').click()
            local=QA/'range-save.html'
            dl.value.save_as(local)
            try:
                all_blocks=blocks(local)
                assert all_blocks==blocks(ROOT/'dist/aztec-immortal-map.html')
                context.set_offline(True)
                p.goto(local.as_uri())
                assert ready(p)['selection']=='福余卫'
                assert canvas(p)==start[0] or difference(p,first)[1]<=1
                print('Offline backup has',len(all_blocks),'identical records and the same pixels',flush=True)
            finally:local.unlink(missing_ok=True)
        assert not errors,errors[:4]
    finally:context.close()

if __name__=='__main__':
    quick=['place=479','place=480','view=121.36,31.62,8.8&era=1495','area=liao','route=28&stop=26']
    cases=quick if '--quick' in sys.argv else quick+['','landmark=owikeno-lake','figure=chapter-1475',
        'figure=horses','area=valley','area=kingdom','area=maya','area=huanghuai&era=1495','route=29&stop=5',
        'area=aleut','view=114.814,29.48,7.59&era=1495','place=134']
    report=[]
    try:
        with server(ROOT,Bytes) as url,sync_playwright()as pw:
            for phone in ([True] if '--mobile' in sys.argv else [False,True]):
                # Compare transfers in a repeatable rasterizer. On Windows,
                # even two full transfers can change GPU antialias samples.
                # The other browser suites still use the default canvas.
                br=pw.webkit.launch(headless=True) if phone else pw.chromium.launch(
                    headless=True,channel=os.environ.get('CHANNEL') or None,
                    args=['--disable-accelerated-2d-canvas'])
                try:capture(br,url,phone,cases,report)
                finally:br.close()
    finally:
        (QA/'web-ranges.json').write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding='utf8')
    assert all(r['peak']<=4 and r['changed']<=20 for r in report),[r for r in report if r['peak']>4 or r['changed']>20]
