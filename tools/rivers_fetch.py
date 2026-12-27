"""Download the independent river inputs. Keep this work directory outside the site.

All source geometries remain editable in their native formats. Service snapshots
may evolve. The SWORD selection follows the original v17c archive and CRCs.
"""
from pathlib import Path
import argparse
import gzip
import json
import struct
import zlib
import requests

# Local ZIP-header byte offsets, compressed lengths, and uncompressed CRC32.
# Only the four regional reaches layers are used from the global shapefile ZIP.
SWORD='https://zenodo.org/api/records/23870877/files/SWORD_v17c_shp.zip/content'
MEMBERS={
    '34.shp':(495697914,31856326,2511186088),'34.shx':(119911112,41707,2545622135),
    '34.dbf':(1044666497,3132749,379658230),'35.shp':(454444739,41252988,1230335757),
    '35.shx':(119852428,58592,308393025),'35.dbf':(1040385455,4280950,2170027017),
    '41.shp':(2546304848,3555090,2868197527),'41.shx':(2710978305,10898,93569897),
    '41.dbf':(3041455029,733736,3682252857),'42.shp':(124372319,22369668,49628262),
    '42.shx':(1420898,35818,3138205407),'42.dbf':(1076624349,2582792,3971434099),
}
ICE_TILES=('N60W144','N60W141','N57W141','N60W147','N57W138',
           'N63W153','N63W150','N60W153','N60W150')
NE='ne_10m_rivers_lake_centerlines.zip'


def download(work):
    work.mkdir(parents=True,exist_ok=True)
    def store(filename,url):
        path=work/filename
        if path.exists():return
        with requests.get(url,timeout=120) as r:
            r.raise_for_status()
            path.write_bytes(r.content)
    store(NE,'https://naturalearth.s3.amazonaws.com/10m_physical/'+NE)
    for tile in ICE_TILES:
        store(tile+'.tif','https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/'
              f'ESA_WorldCover_10m_2021_v200_{tile}_Map.tif')
    for tile in ('N19W099','N19W100'):
        name=f'Copernicus_DSM_COG_10_{tile[:3]}_00_{tile[3:]}_00_DEM'
        store(tile+'-30.tif',f'https://copernicus-dem-30m.s3.eu-central-1.amazonaws.com/{name}/{name}.tif')
    for key,(pos,n,crc) in MEMBERS.items():
        number,ext=key.split('.')
        name=f'as_sword_reaches_hb{number}_v17c.{ext}'
        path=work/name
        if path.is_file():continue
        with requests.get(SWORD,headers={'Range':f'bytes={pos}-{pos+n+512}'},
                          stream=True,timeout=120) as r:
            if r.status_code!=206:
                raise RuntimeError('Extract shp/as_sword_reaches_hb{34,35,41,42}_v17c.* manually from '+SWORD)
            raw=r.content
        start=30+sum(struct.unpack_from('<HH',raw,26))
        assert raw[30:30+len(name)+4]==('shp/'+name).encode()
        data=zlib.decompress(raw[start:start+n],-15)
        assert zlib.crc32(data)==crc
        path.write_bytes(data)
    survey_files(work)


def survey_files(work):
    def save(target,service,params,features):
        snapshot=dict(service=service,params=params,features=features)
        with gzip.open(target,'wt',encoding='utf8') as f:
            json.dump(snapshot,f,separators=(',',':'))
    layer='WHSE_BASEMAPPING.FWA_STREAM_NETWORKS_SP'
    url=f'https://openmaps.gov.bc.ca/geo/pub/{layer}/ows'
    for name,where in [
        ('north-vancouver-fwa',"BBOX(GEOMETRY,-128.22,50.27,-126.89,50.96,'EPSG:4326') "
         'AND (STREAM_ORDER>=3 OR GNIS_NAME IS NOT NULL)'),
        ('inlet-discharge-fwa','(BLUE_LINE_KEY=360885716 AND DOWNSTREAM_ROUTE_MEASURE<5700) '
         'OR (BLUE_LINE_KEY=360877652 AND DOWNSTREAM_ROUTE_MEASURE<8400)')]:
        target=work/(name+'.json.gz')
        if target.exists():continue
        params=dict(service='WFS',version='1.0.0',request='GetFeature',typeName='pub:'+layer,
                    outputFormat='application/json',srsName='EPSG:4326',maxFeatures=5000,
                    propertyName='GEOMETRY,BLUE_LINE_KEY,LINEAR_FEATURE_ID,DOWNSTREAM_ROUTE_MEASURE,'
                    'LENGTH_METRE,STREAM_ORDER,GNIS_NAME,EDGE_TYPE,WATERSHED_GROUP_CODE',
                    cql_filter=where,sortBy='LINEAR_FEATURE_ID')
        rows=[]
        while True:
            with requests.get(url,params=dict(params,startIndex=len(rows)),timeout=90) as r:
                r.raise_for_status()
                page=r.json()['features']
            rows.extend(page)
            if len(page)<params['maxFeatures']:break
        assert len({v['id'] for v in rows})==len(rows)
        save(target,url,params,rows)
    target=work/'copper-nhd.json.gz'
    if target.exists():return
    url='https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/6/query'
    params=dict(f='json',geometry='-146.1,60.24,-144.8,60.74',geometryType='esriGeometryEnvelope',
                inSR=4326,outSR=4326,where='ftype IN (460,558)',
                outFields='OBJECTID,ftype,flowdir,gnis_name',geometryPrecision=6,
                maxAllowableOffset=.00009,orderByFields='OBJECTID',returnGeometry='true',
                spatialRel='esriSpatialRelIntersects')
    rows=[]
    while True:
        with requests.get(url,params=dict(params,resultOffset=len(rows),resultRecordCount=1800),timeout=90) as r:
            r.raise_for_status()
            page=r.json()
        rows.extend(page['features'])
        if not page.get('exceededTransferLimit') or not page['features']:break
    assert len({v['attributes']['OBJECTID'] for v in rows})==len(rows)
    save(target,url,params,rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    download(parser.parse_args().work)
