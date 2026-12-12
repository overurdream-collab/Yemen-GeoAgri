"""Discover candidate Sentinel-2 C1 L2A scenes using public Earth Search STAC."""
import argparse, json, requests
from datetime import date
from shapely.geometry import shape, mapping

URL='https://earth-search.aws.element84.com/v1/search'
def search(geometry,start,end):
    geom=shape(geometry)
    if geom.geom_type not in ('Polygon','MultiPolygon') or geom.is_empty or not geom.is_valid:
        raise ValueError('Valid WGS84 field polygon required')
    if date.fromisoformat(start)>date.fromisoformat(end): raise ValueError('Invalid dates')
    minx,miny,maxx,maxy=geom.bounds
    if not (-180<=minx<=maxx<=180 and -90<=miny<=maxy<=90): raise ValueError('Expected longitude/latitude')
    payload={'collections':['sentinel-2-c1-l2a'],'intersects':mapping(geom),'datetime':f'{start}T00:00:00Z/{end}T23:59:59Z','limit':100}
    response=requests.post(URL,json=payload,timeout=60); response.raise_for_status(); body=response.json()
    features=body.get('features',[])
    return {'scene_count_this_page':len(features),'truncated':any(x.get('rel')=='next' for x in body.get('links',[])), 'scenes':[{'id':f['id'],'datetime':f['properties'].get('datetime'),'tile_cloud_percent':f['properties'].get('eo:cloud_cover'),'assets':{k:v.get('href') for k,v in f.get('assets',{}).items() if k in ('red','nir','scl','swir16','rededge1')}} for f in features]}
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('geojson'); p.add_argument('start'); p.add_argument('end'); a=p.parse_args()
    with open(a.geojson,encoding='utf-8') as f: g=json.load(f)
    if g.get('type')=='Feature': g=g['geometry']
    print(json.dumps(search(g,a.start,a.end),indent=2))
