"""Phone regression. Stream one group for 35 s while a second stalls."""
import threading
import time
from web import ROOT, Silent, ready, server, sync_playwright

class Slow(Silent):
    lock = threading.Lock()
    streams = {}
    retry = threading.Event()

    def copyfile(self, source, output):
        if not self.path.startswith('/data/packs/mesh-'):
            return super().copyfile(source, output)
        with self.lock:
            n, hits = self.streams.setdefault(self.path, (len(self.streams), 0))
            self.streams[self.path] = n, hits + 1
        if hits or n > 1:
            if n == 1:
                self.retry.set()
            return super().copyfile(source, output)
        if n == 1:
            # Simulate a connection that stalls after headers.
            self.retry.wait(timeout=45)
            return
        data = source.read()
        for i in range(8):
            if i:
                time.sleep(5)
            output.write(data[len(data)*i//8:len(data)*(i+1)//8])
            output.flush()

class Queued(Silent):
    # The main response still has its tail in flight. Simulate a server
    # that schedules all the first map requests behind that response.
    release = threading.Event()
    def copyfile(self, source, output):
        if self.path != '/':
            return super().copyfile(source, output)
        data = source.read()
        k = data.index(b'<script type="application/x-atlas-first"')
        output.write(data[:k])
        output.flush()
        self.release.wait(timeout=60)
        output.write(data[k:])

    def do_GET(self):
        if self.path.startswith('/data/'):
            self.release.wait(timeout=60)
        super().do_GET()

def test_queued():
    with server(ROOT, Queued) as url, sync_playwright() as pw:
        browser = pw.webkit.launch(headless=True)
        try:
            p = browser.new_page(viewport=dict(width=390,height=844),
                has_touch=True,is_mobile=True,device_scale_factor=2,reduced_motion='reduce')
            p.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
            requests,failed = [],[]
            p.on('request',lambda r:requests.append(r.url) if '/data/' in r.url else None)
            p.on('requestfailed',lambda r:failed.append(r.failure))
            p.goto(url+'#place=479',wait_until='commit')
            p.wait_for_function("window.readAtlas && readAtlas().progress.queued>=6",polling=100)
            assert p.evaluate("document.readyState==='loading' && readAtlas().selection==='满泾卫'")
            p.wait_for_timeout(32500)
            assert not requests and not failed,(len(requests),failed)
            Queued.release.set()
            state=ready(p)
            assert state['selection']=='满泾卫' and state['tiles'] and not failed
            assert len(requests)==len(set(requests))
            assert len(requests)>=6
            print('WebKit: kept requests local for 32.5 s, then',len(requests),'unique map requests; no aborts')
        finally:
            Queued.release.set()
            browser.close()

def main():
    with server(ROOT, Slow) as url, sync_playwright() as pw:
        browser = pw.webkit.launch(headless=True)
        try:
            page = browser.new_page(viewport=dict(width=390, height=844),
                has_touch=True, is_mobile=True, reduced_motion='reduce')
            page.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
            start = time.monotonic()
            page.goto(url)
            ready(page)
            page.evaluate("location.hash='area=valley'")
            page.wait_for_function('Math.abs(readAtlas().view.x+99)<0.5')
            state = ready(page, timeout=75000)
            elapsed = time.monotonic() - start
            assert state['tiles'] and not page.locator('#retryData').is_visible()
            reads = dict(Slow.streams.values())
            print('WebKit', round(elapsed, 1), 's, active group requests', reads.get(0),
                  'stalled group requests', reads.get(1), 'missing blocks', len(state['failures']))
            assert reads[0] == 1 and reads[1] == 2 and Slow.retry.is_set()
        finally:
            Slow.retry.set()
            browser.close()
if __name__ == '__main__':
    main()
    test_queued()
