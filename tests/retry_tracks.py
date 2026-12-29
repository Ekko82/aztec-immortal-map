"""First-use route failures, legacy stop links and mobile sharing on loopback."""
import os, struct, threading, zlib
from web import ROOT, Silent, ready, server, sync_playwright


class Tracks(Silent):
    mode = 'ok'
    reads = []
    gate = threading.Event()

    def end_headers(self):
        self.send_header('Content-Security-Policy', "connect-src 'self'; img-src 'self' data: blob:")
        super().end_headers()

    def do_GET(self):
        if '/tracks-' not in self.path or not self.path.endswith('.bin'):
            return super().do_GET()
        self.reads.append(self.mode)
        if self.mode == 'stall':
            self.gate.wait(10)
        if self.mode == '503':
            return self.send_error(503)
        if self.mode in ('corrupt', 'short'):
            size = os.path.getsize(self.translate_path(self.path))
            # Decodes as [], which cannot represent the full route set.
            codec = zlib.compressobj(wbits=-15)
            data = struct.pack('<I', 2) + codec.compress(b'[]') + codec.flush()
            data = data.ljust(size if self.mode == 'corrupt' else size // 2, b'\0')
            self.send_response(200)
            self.send_header('Cache-Control', 'public,max-age=3600')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        return super().do_GET()


def run(browser, base, mode):
    Tracks.mode = mode
    Tracks.reads.clear()
    Tracks.gate.clear()
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True,
        has_touch=True, reduced_motion='reduce', accept_downloads=False)
    try:
        p = ctx.new_page()
        p.set_default_timeout(9000)
        p.add_init_script('window.__atlasProbe=r=>window.readAtlas=r')
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        p.on('request', lambda r: None if r.url.startswith((base, 'data:', 'blob:')) else errors.append(r.url))

        def visit(route, stop, leg, place, edition=''):
            p.evaluate('h=>location.hash=h', f'route={route}&stop={stop}'+edition)
            p.wait_for_function("""([r,j,id])=>{const a=readAtlas();
                return a.states.route===r && a.leg===j && a.states.selected===id}""",
                arg=[route-1, leg, place])

        def loaded(route, leg):
            p.wait_for_function("""([r,j])=>{const a=readAtlas();
                return a.states.route===r && a.leg===j && a.guidance.length>0}""",arg=[route-1,leg])
            s = ready(p)
            assert sum(s['guidance']) > 2 and not p.locator('#retryData').is_visible()

        p.goto(base)
        ready(p)
        assert not Tracks.reads
        if mode == 'offline':
            ctx.set_offline(True)
        visit(8, 9, 9, 273)
        if mode == 'stall':
            visit(9, 10, 11, 284)
            Tracks.gate.set()
            loaded(9, 11)
            assert Tracks.reads == ['stall']
        else:
            p.wait_for_function("readAtlas().failures.includes('tracks_0_0')")
            p.locator('#retryData').wait_for(state='visible')
            assert not p.evaluate('readAtlas().guidance.length')
            attempts = len(Tracks.reads)
            Tracks.mode = 'ok'
            if mode == '503':
                assert attempts == 2
                p.locator('#travel [data-open=routes]').tap()
                p.locator('#drawer [data-route="8"]').tap()
                loaded(9, -1)
            elif mode == 'offline':
                ctx.set_offline(False)
                loaded(8, 9)
            elif mode == 'short':
                visit(9, 11, 14, 285)
                loaded(9, 14)
            else:
                p.locator('#retryData').tap()
                loaded(8, 9)
            assert len(Tracks.reads) == attempts+1, Tracks.reads
        if mode == 'corrupt':
            count = len(Tracks.reads)
            for args in [(8,10,11,274),(9,1,1,275),(9,10,11,284),(9,11,14,285),
                         (9,18,21,274),(8,9,8,528),(8,11,10,655),(9,14,13,275)]:
                route,stop,leg,place = args
                visit(*args, edition='&edition=3' if stop == leg+1 else '')
                loaded(route, leg)
            assert len(Tracks.reads) == count
            p.locator('#share').tap()
            for suffix in ('', '-lite'):
                url = ('https://github.com/Ekko82/aztec-immortal-map/releases/latest/download/'
                       'aztec-immortal-map'+suffix+'.html')
                link = p.locator('#drawer a[href="'+url+'"]')
                assert link.count() == 1
                link.scroll_into_view_if_needed()
                assert link.evaluate("""a=>[...a.getClientRects()].some(b=>
                    a.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2)))""")
            p.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined})")
            p.locator('#drawer [data-do=copyLink]').tap()
            href = p.locator('#manualLink:visible').input_value()
            assert '#route=9&stop=14&edition=3' in href, href
            p.reload()
            loaded(9, 13)
            assert p.evaluate('readAtlas().states.selected') == 275
        assert not errors, errors[:2]
        print(mode, 'passed', Tracks.reads, flush=True)
    finally:
        Tracks.gate.set()
        ctx.close()


def main():
    with server(ROOT, Tracks) as base, sync_playwright() as pw:
        for engine in ('chromium', 'webkit'):
            opts = {} if engine == 'webkit' else dict(channel=os.getenv('CHANNEL') or None,
                args=['--disable-background-networking', '--no-first-run'])
            browser = getattr(pw, engine).launch(headless=True, **opts)
            try:
                print(engine, flush=True)
                for mode in ('503', 'corrupt', 'short', 'stall', 'offline'):
                    run(browser, base, mode)
            finally:
                browser.close()


if __name__ == '__main__':
    main()
