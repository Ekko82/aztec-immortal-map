"""Measure the initial mobile viewport in an offline test edition.

No viewport manipulations enter the public build. Recompute after changing
the start position, levels of detail or map frame. No raw tile is duplicated
in the portable map.
"""
from common import *
from collections import Counter
def record():
    # Test-only instrumentation for the active set.
    root=ROOT/'qa'
    fixture=root/'trace.html'
    marker='progress:{pending:running.size,queued:queue.length}'
    doc=FILE.read_bytes()
    key=marker.encode('utf-16-le')
    assert doc.count(key)==1
    fixture.write_bytes(doc.replace(key,'neededKeys:[...needed.keys()],'.encode('utf-16-le')+key))
    del doc
    sizes=[(320,568),(360,640),(375,667),(375,812),(390,844),(393,852),
           (402,874),(414,896),(428,926),(430,932),(440,956),(390,724),(430,790)]
    keys=set()
    try:
        with browser() as br:
            p=openmap(br,*sizes[0],touch=True,dpr=2,src=fixture)
            for w,h in sizes:
                p.set_viewport_size(dict(width=w,height=h))
                p.wait_for_function("([w,h])=>readAtlas().width===w && readAtlas().height===h",arg=[w,h])
                # Use the same reset as a new visit without downloading again.
                p.evaluate("document.getElementById('locate').click()")
                ready(p)
                s=state(p);assert not s['failures']
                keys.update(s['neededKeys'])
            p.context.close()
    finally:fixture.unlink(missing_ok=True)
    index=json.loads((ROOT/'data/pack-index.json').read_bytes())
    sizes={k:n for parts in index.values() for k,n in parts}
    # oceanList first requests an overview until the detailed sea surface is ready.
    keys.update({k.rsplit('_',1)[0]+'_32' for k in keys if k.startswith('ocean_')} & sizes.keys())
    print('first visit',len(keys),'assets',sum(sizes[k] for k in keys),'bytes',Counter(k.partition('_')[0] for k in keys))
    (root/'initial-keys.json').write_text(json.dumps(sorted(keys),separators=(',',':'))+'\n',encoding='utf8')
if __name__=='__main__':record()
