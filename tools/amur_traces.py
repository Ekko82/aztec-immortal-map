"""Checked downstream paths on the modern SWORD v17c Amur network.

Call output.update(amur_reaches(features, lines)) in downstream.build().
Use the blocks resulting from amur_tributaries.py. Row numbers are zero based.
These paths follow modern river flow, not the novel's direction of travel.
"""
GEOMETRY='https://doi.org/10.5281/zenodo.23870877'
ZEYA='https://amurbvu.ru/files/NDV_na_r.Zeya.pdf#page=21'
JOIN=(1288870,517426)
# First and last SWORD reach numbers in each comment. At the Selemdzha
# fork use rid_dn_m (42264100181), not the other channel to the south.
TRACES={
    # 42256600101 -> 42256100011
    'bureya':(
        '黑龙江汇流口','沿布列亚河干流向西南，经过今天的水库区，最后沿一支河道汇入黑龙江。这里用现代河网辨认水系，不能据此复原旧河床或马队的路线。',
        (1295018,494318),
        {'130_50_3':[*range(112,99,-1),*range(95,82,-1),*range(61,46,-1)],
         '130_45_3':[328],'125_45_3':range(216,209,-1)},
        'amur','https://old.bigenc.ru/geography/text/1889262'),
    # 42212900011 -> 42212100011
    'amgun':(
        '黑龙江下游汇流口','从河谷向东北再向东，经过今波琳娜奥西片科村附近的河段，到黑龙江下游。箭头顺水而行，书中买马队沿恨古河向西时走的是上游方向。',
        (1397113,529499),
        {'135_50_3':[*range(107,95,-1),*range(84,70,-1),*range(67,61,-1),70,69,68,48,42]},
        '','https://amurbvu.ru/files/NDV_na_r.Amgun.pdf#page=12'),
    # 42264700131 -> 42264100181
    'selemdzha':(
        '结雅河汇流口','沿谢列姆贾河向西南，在下游分汊处沿西汊进入结雅河。换到结雅河可从同一个汇流点继续向黑龙江看。',
        JOIN,{'130_50_3':[*range(162,152,-1),147,146,145,144],
              '125_50_3':[103,102,101,100,99,78,77,76,75,74,73,85]},
        'zeya',ZEYA),
    # 42263000111 -> 42261000021
    'zeya':(
        '黑河附近的黑龙江汇流口','从谢列姆贾河西汊汇入处起，沿结雅河下行，在今黑河对岸附近汇入黑龙江。结雅河即书中所说的精奇里江。',
        (1275982,502361),{'125_50_3':[*range(68,57,-1),*range(40,31,-1)]},
        'amur',ZEYA),
}


def amur_reaches(features,lines):
    marks={f['id']:(round(f['lon']*10000),round(f['lat']*10000)) for f in features}
    out={}
    for key,(end,note,terminal,steps,into,source) in TRACES.items():
        coords,breaks=[],[]
        for tile,rows in steps.items():
            for i in rows:
                t,q=lines('river',tile)[i]
                assert t in (605,805,1004) and len(q)>1
                if not coords:
                    assert q[0]==marks[key]
                    coords.extend(q)
                else:
                    assert coords[-1]==q[0]
                    breaks.append(len(coords)-1)
                    coords.extend(q[1:])
        assert coords[-1]==terminal and len(coords)==len(set(coords))
        out[key]=dict(end=end,note=note,coords=coords,breaks=breaks,
                      source=source,geometry=GEOMETRY)
        if into:
            out[key]['into']=into
    assert out['selemdzha']['coords'][-1]==out['zeya']['coords'][0]
    return out
