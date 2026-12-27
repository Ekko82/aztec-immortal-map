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

def main():
    with server(ROOT, Slow) as url, sync_playwright() as pw:
        browser = pw.webkit.launch(headless=True)
        try:
            page = browser.new_page(viewport=dict(width=390, height=844),
                has_touch=True, is_mobile=True, reduced_motion='reduce')
            page.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
            page.goto(url)
            ready(page)
            start = time.monotonic()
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
