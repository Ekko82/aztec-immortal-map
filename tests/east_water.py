"""Check deferred northern and eastern shores, including retries."""
import os
import zlib
import struct
from guides import jump
from reader_check import ROOT, WEB, open_map, ready, serve, sync_playwright


def measure(p, x, y):
    return p.evaluate('xy=>readAtlas([xy]).readings[0]', [x, y])


def check(browser, host, mobile):
    errors, hits = [], []
    broken = host == WEB
    with browser.new_context(is_mobile=mobile, has_touch=True, offline=True,
                             service_workers='block', reduced_motion='reduce') as ctx:
        ctx.set_default_timeout(12000)
        ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f")
        ctx.on('weberror',lambda e:errors.append(str(e.error)))

        def serve_map(route):
            url=route.request.url
            if '/overlays/water-' in url:
                hits.append(url)
                if broken:
                    # The byte count is correct but the last coordinate is incomplete.
                    n=(ROOT/url.removeprefix(WEB)).stat().st_size
                    codec=zlib.compressobj(wbits=-15)
                    payload=struct.pack('<I',1)+codec.compress(b'\x80')+codec.flush()
                    route.fulfill(body=payload.ljust(n,b'\0'))
                    return
            serve(route)

        if host == WEB:
            ctx.route('**/*',serve_map)
        else:
            ctx.on('request',lambda req:errors.append(req.url) if req.url.startswith('http') else None)
        p=open_map(ctx,host,390 if mobile else 1240,844 if mobile else 790)
        assert not hits
        if broken:
            for region,x,y in ((2,120.128,31.228),(3,-86.594915,46.917526)):
                broken=True
                p.evaluate(f"location.hash='view={x},{y},10'")
                p.wait_for_function(f"readAtlas().failures.includes('water_{region}_0')")
                assert p.locator('#retryData').is_visible()
                p.wait_for_function("readAtlas().ready")
                assert '未载入' in measure(p,x,y)[0]
                broken=False
                p.locator('#retryData').tap()
                ready(p)
                assert not p.locator('#retryData').is_visible()
        for _ in range(2):
            for x,y,name in [(120.128,31.228,'太湖'),(117.55,31.573,'巢湖'),
                             (136.9,50.0755,'黑龙江'),(136.9979,50.1984,'陆地'),
                             (-86.594915,46.917526,'苏必利尔湖')]:
                jump(p,f'#view={x},{y},10')
                a=measure(p,x,y)
                assert name in a[0],(x,y,a)
            jump(p,'#view=-101.645,19.603,11.36')
            assert '帕茨夸罗' in measure(p,-101.647,19.597)[0]
        assert len(hits)==(4 if host==WEB else 0),hits
        assert not errors, errors[:2]
    print('Phone' if mobile else 'Desktop','web' if host==WEB else 'file',
          'northern and eastern shores, retry and repeated lake visits passed',flush=True)


if __name__=='__main__':
    with sync_playwright() as pw:
        for mobile in (False,True):
            br=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.getenv('CHANNEL'))
            try:
                for host in (WEB,(ROOT/'dist/aztec-immortal-map.html').as_uri()):
                    check(br,host,mobile)
            finally:
                br.close()
                assert not br.is_connected()
