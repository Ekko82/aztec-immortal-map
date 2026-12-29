"""Compare the embedded terrain worker with the offline, synchronous path.

Use a freshly built map. Block all networking and run the same camera on
the default worker path, without Worker, and with a blocked worker script.
"""

from hashlib import sha256
import os
from playwright.sync_api import sync_playwright

from reader_check import ROOT, ready
from guides import jump


SCENES = (
    "135.4,52.37,7.52",
    "112.73,35.75,8.03",
    "-127.54,52.138,9.99",
    "138.31,36.022,9.17",
    "158.81,53.58,10.6",
    "-99.17,19.46,11.55",
)
OFFLINE = (ROOT / "dist/aztec-immortal-map.html").as_uri()


def render(browser, mode):
    context = browser.new_context(offline=True, reduced_motion="reduce")
    workers, errors, result = [], [], []
    context.on("weberror", lambda ev: errors.append(str(ev.error)[:120]))
    context.on(
        "request",
        lambda req: errors.append(req.url[:80]) if req.url.startswith(("https:", "http:")) else None,
    )
    context.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;")
    if mode == "disabled":
        context.add_init_script("window.Worker=undefined;")
    elif mode == "blocked":
        context.add_init_script(
            "window.Worker=class{constructor(){throw Error('blocked local blob')}};"
        )
    try:
        p = context.new_page()
        p.set_viewport_size({"width": 880, "height": 650})
        p.on("worker", lambda w: workers.append(w))
        p.goto(OFFLINE + "#view=" + SCENES[0], timeout=60000)
        ready(p)
        for target in SCENES:
            s = jump(p, "#view=" + target)
            assert s["tiles"] and not s["failures"]
            assert s["workersOK"] == (mode == "default")
            assert 0 <= s["terrainWorkers"] <= 2
            # Compare only the geographic canvas, ignoring cursor and UI.
            src = p.evaluate("document.querySelector('#map').toDataURL()")
            result.append(sha256(src.encode()).hexdigest())
        assert bool(workers) == (mode == "default")
        p.wait_for_function("readAtlas().terrainWorkers===0", timeout=8000)
        p.wait_for_function("readAtlas().ready")
        assert not errors, errors[:4]
        print(mode, len(result), "views,", len(workers), "workers, none left idle")
        return result
    finally:
        context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("CHANNEL", "msedge"), headless=True)
        try:
            normal = render(browser, "default")
            for mode in ("disabled", "blocked"):
                alternate = render(browser, mode)
                assert normal == alternate, [s for s, a, b in zip(SCENES, normal, alternate) if a != b]
        finally:
            browser.close()
        assert not browser.is_connected()
