"""Read bounded Sentinel-2 L2A windows and analyze explicit, approved AOIs."""
import argparse
from datetime import date, datetime, timezone
import json
import math
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

import numpy as np
from osgeo import gdal, ogr, osr

from core import analyze

CATALOG = 'https://earth-search.aws.element84.com/v1/search'
COLLECTION = 'sentinel-2-c1-l2a'
ASSET_HOST = 'e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com'
# Deliberately illustrative bounding box within an agricultural region; no farm assigned.
DEMO = {'type': 'Polygon', 'coordinates': [[[44.268, 15.422], [44.271, 15.422],
    [44.271, 15.425], [44.268, 15.425], [44.268, 15.422]]]}
MAX_PIXELS = 5_000_000
MAX_SCENE_ATTEMPTS = 6
TARGET_USABLE_DATES = 3

gdal.UseExceptions()
ogr.UseExceptions()

def field(geojson):
    if not isinstance(geojson, dict):
        raise ValueError('Expected GeoJSON object')
    if 'crs' in geojson:
        raise ValueError('Export RFC 7946 GeoJSON without a custom CRS')
    if geojson.get('type') == 'Feature':
        geojson = geojson.get('geometry')
    if not isinstance(geojson, dict) or geojson.get('type') not in ('Polygon', 'MultiPolygon'):
        raise ValueError('Expected a Polygon or MultiPolygon')
    if 'crs' in geojson:
        raise ValueError('Export RFC 7946 GeoJSON without a custom CRS')
    encoded = json.dumps(geojson, allow_nan=False, separators=(',', ':'))
    if len(encoded) > 48_000:
        raise ValueError('Field geometry is too large')
    try:
        geom = ogr.CreateGeometryFromJson(encoded)
        # GEOS logs the exact location of topology defects unless suppressed.
        gdal.PushErrorHandler('CPLQuietErrorHandler')
        try:
            valid = geom is not None and not geom.IsEmpty() and geom.IsValid()
        finally:
            gdal.PopErrorHandler()
        if not valid or geom.GetCoordinateDimension() != 2:
            raise ValueError('Invalid polygon')
    except RuntimeError as exc:
        raise ValueError('Invalid polygon') from exc
    west, east, south, north = geom.GetEnvelope()
    if not (42 <= west < east <= 55 and 11 <= south < north <= 20):
        raise ValueError('Expected Yemen coordinates in longitude, latitude order')
    if east - west > .15 or north - south > .15:
        raise ValueError('Choose a smaller field, at most 0.15 degrees per side')
    return geom, [west, south, east, north]

def _days(start, end):
    if not all(isinstance(s,str) and len(s)==10 for s in (start,end)):
        raise ValueError('Dates must use YYYY-MM-DD')
    first,last = date.fromisoformat(start),date.fromisoformat(end)
    if not (0 <= (last-first).days <= 92):
        raise ValueError('Dates must be ordered and span at most 92 days')
    return first,last

def discover_page(geojson, start, end, limit=6):
    _, bbox = field(geojson)
    first,last = _days(start, end)
    params = {'collections': COLLECTION, 'bbox': ','.join(map(str,bbox)),
              'datetime':f'{first}T00:00:00Z/{last}T23:59:59Z', 'limit': limit}
    req = Request(CATALOG+'?'+urlencode(params), headers={'Accept':'application/geo+json, application/json','User-Agent':'Yemen-GeoAgri-Pilot/0.1'})
    with urlopen(req, timeout=12) as response:
        raw = response.read(6_000_001)
    if len(raw)>6_000_000:
        raise ValueError('Catalog response exceeds limit')
    result=json.loads(raw)
    features = sorted(result.get('features', [])[:limit],
        key=lambda item: item.get('properties', {}).get('datetime') or '', reverse=True)
    truncated = any(link.get('rel') == 'next' for link in result.get('links', []))
    return features, truncated

def discover(geojson, start, end, limit=6):
    return discover_page(geojson, start, end, limit)[0]

def _metadata(asset):
    records=asset.get('raster:bands')
    if not isinstance(records,list) or len(records)!=1:
        raise ValueError('Missing explicit single-band raster metadata')
    m=records[0]
    scale,offset,nodata=(m.get(k) for k in ('scale','offset','nodata'))
    if not all(type(x) in (int,float) and math.isfinite(x) for x in (scale,offset,nodata)) or scale <= 0:
        raise ValueError('Missing or invalid reflectance scale, offset, or nodata')
    return scale,offset,nodata

def _remote_asset(asset):
    href=asset.get('href','')
    url=urlsplit(href)
    if (url.scheme!='https' or url.netloc!=ASSET_HOST or url.query or url.fragment
            or not url.path.startswith('/sentinel-2-c1-l2a/') or not url.path.endswith('.tif')):
        raise ValueError('Unexpected asset origin')
    return '/vsicurl/'+href

class SceneCoverageError(ValueError):
    """The complete field does not fit the actual candidate raster extent."""


def _window(red, geom):
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    raster_srs=red.GetSpatialRef()
    if raster_srs is None or not raster_srs.IsProjected():
        raise ValueError('Expected a projected red-band grid')
    raster_srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    geom=geom.Clone()
    geom.Transform(osr.CoordinateTransformation(srs,raster_srs))
    gt=red.GetGeoTransform()
    if not(gt[1]>0 and gt[5]<0 and gt[2]==0 and gt[4]==0):
        raise ValueError('Expected north-up raster')
    west,east,south,north=geom.GetEnvelope()
    x0,x1=math.floor((west-gt[0])/gt[1]),math.ceil((east-gt[0])/gt[1])
    y0,y1=math.floor((north-gt[3])/gt[5]),math.ceil((south-gt[3])/gt[5])
    # Do not call partial tile coverage a field-wide observation.
    if not (0<=x0<x1<=red.RasterXSize and 0<=y0<y1<=red.RasterYSize):
        raise SceneCoverageError('Field does not fully fit the candidate scene')
    if (x1-x0)*(y1-y0)>MAX_PIXELS:
        raise ValueError('Field window exceeds maximum processing size')
    left,top=gdal.ApplyGeoTransform(gt,x0,y0)
    right,bottom=gdal.ApplyGeoTransform(gt,x1,y1)
    return geom,(x0,y0,x1-x0,y1-y0),(left,bottom,right,top),(left,gt[1],0,top,0,gt[5])

def _footprint(geom, raster_srs, gt, w, h):
    projection=raster_srs.ExportToWkt()
    footprint=gdal.GetDriverByName('MEM').Create('',w,h,1,gdal.GDT_Byte)
    footprint.SetGeoTransform(gt)
    footprint.SetProjection(projection)
    vector=ogr.GetDriverByName('Memory').CreateDataSource('')
    layer=vector.CreateLayer('field',srs=raster_srs)
    feature=ogr.Feature(layer.GetLayerDefn())
    feature.SetGeometry(geom)
    layer.CreateFeature(feature)
    gdal.RasterizeLayer(footprint,[1],layer,burn_values=[1])
    return footprint.ReadAsArray().astype(bool)

def _read_scene_grid(geojson, item, opener):
    geom,_=field(geojson)
    props=item['properties']
    assets=item['assets']
    red_meta,nir_meta=(_metadata(assets[k]) for k in ('red','nir'))
    red,nir,scl=(gdal.Open(opener(assets[k]),gdal.GA_ReadOnly) for k in ('red','nir','scl'))
    geom,win,bounds,gt = _window(red,geom)
    _,_,w,h=win
    projection=red.GetProjection()
    red_raw=red.ReadAsArray(*win)
    nir_window=gdal.Warp('',nir,format='MEM',outputBounds=bounds,width=w,height=h,
        dstSRS=projection,resampleAlg='near',srcNodata=nir_meta[2],dstNodata=nir_meta[2])
    scl_window=gdal.Warp('',scl,format='MEM',outputBounds=bounds,width=w,height=h,
        dstSRS=projection,resampleAlg='near',dstNodata=0)
    def reflectance(raw,metadata):
        scale,offset,nodata=metadata
        return np.where(raw==nodata,np.nan,raw.astype(np.float64)*scale+offset)
    mask = _footprint(geom, red.GetSpatialRef(), gt, w, h)
    result, ndvi = analyze(reflectance(red_raw, red_meta),
        reflectance(nir_window.ReadAsArray(), nir_meta), scl_window.ReadAsArray(), mask)
    observation = {'scene_id':item['id'],'datetime':props.get('datetime'),
        'tile_cloud_percent':props.get('eo:cloud_cover'), 'source':'Sentinel-2 L2A / Earth Search',**result}
    return observation, ndvi, mask, projection, gt


def process_scene(geojson, item, opener=_remote_asset):
    return _read_scene_grid(geojson, item, opener)[0]

def _scene_day(item, first, last):
    """Use the documented STAC acquisition timestamp, never the scene ID."""
    acquired = datetime.fromisoformat(item['properties']['datetime'])
    if acquired.tzinfo is None:
        raise ValueError('Scene timestamp must include a time zone')
    day = acquired.astimezone(timezone.utc).date()
    if not first <= day <= last:
        raise ValueError('Scene acquisition outside requested dates')
    return day

def run(geojson,start,end,*,scene_processor=None):
    scene_processor = process_scene if scene_processor is None else scene_processor
    first,last=_days(start,end)
    gdal.SetConfigOption('GDAL_DISABLE_READDIR_ON_OPEN','EMPTY_DIR')
    gdal.SetConfigOption('GDAL_HTTP_TIMEOUT','10')
    gdal.SetConfigOption('GDAL_HTTP_CONNECTTIMEOUT','5')
    gdal.SetConfigOption('GDAL_HTTP_MAX_RETRY','0')
    items,truncated=discover_page(geojson,start,end,limit=MAX_SCENE_ATTEMPTS)
    daily={}
    skipped=0
    incomplete_coverage=0
    usable=0
    for item in items[:MAX_SCENE_ATTEMPTS]:
        try:
            day=_scene_day(item,first,last)
            prior=daily.get(day)
            if prior and prior['status']=='usable':
                continue
            result=scene_processor(geojson,item)
        except SceneCoverageError:
            skipped+=1
            incomplete_coverage+=1
            continue
        except (RuntimeError, KeyError, ValueError, TypeError):
            skipped+=1
            continue
        if not prior or result['status']=='usable' or result['valid_pixels']>prior['valid_pixels']:
            daily[day]={**result,'date':day.isoformat()}
        if result['status']=='usable':
            usable+=1
            if usable==TARGET_USABLE_DATES:
                break
    if usable:
        outcome = 'usable'
    elif daily:
        outcome = 'insufficient_pixels'
    elif items:
        outcome = 'candidates_unreadable'
    else:
        outcome = 'no_catalog_candidates'
    return {'mode':'live','outcome':outcome,'candidates_returned':len(items),'skipped_assets_or_coverage':skipped,
            'candidate_failure_counts':{'incomplete_raster_extent':incomplete_coverage,
                'read_or_validation_unconfirmed':skipped-incomplete_coverage},
            'observations':[daily[day] for day in sorted(daily)],
            'usable_dates':usable,'target_usable_dates':TARGET_USABLE_DATES,'catalog_has_more':truncated,
            'note':'Screening only. Dates have independent pixel masks; this is not pixel-matched change or a diagnosis.'}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--public-example',action='store_true')
    group.add_argument('--geojson',type=Path)
    parser.add_argument('--consent-to-source',action='store_true',help='Authorize sending only the bounding box to Earth Search')
    parser.add_argument('--start',required=True)
    parser.add_argument('--end',required=True)
    parser.add_argument("--private-report", action="store_true",
                        help="Render local-only Arabic Markdown for a private field")
    args=parser.parse_args(argv)
    if args.private_report and not args.geojson:
        parser.error("--private-report requires an authorized field file")
    if args.geojson and not args.consent_to_source:
        parser.error('Field-owner approval and --consent-to-source are required for external lookup')
    if args.geojson and not args.private_report and args.geojson.stat().st_size>65_536:
        parser.error('GeoJSON exceeds 64 KiB')
    if args.private_report:
        from private_field_report import render_field_report
        gdal.PushErrorHandler("CPLQuietErrorHandler")
        try:
            if not args.geojson.is_file():
                raise ValueError("Not a regular file")
            with args.geojson.open("rb") as handle:
                raw=handle.read(65_537)
            if len(raw)>65_536:
                raise ValueError("GeoJSON exceeds limit")
            geom=json.loads(raw)
            print(render_field_report(dict(run(geom,args.start,args.end), study_kind="field")), end="")
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, RecursionError, OverflowError):
            parser.exit(1, "تعذر تجهيز تقرير صالح؛ لم يُعرض تقرير بديل.\n")
        finally:
            gdal.PopErrorHandler()
    else:
        geom= DEMO if args.public_example else json.loads(args.geojson.read_text(encoding="utf-8"))
        print(json.dumps(run(geom,args.start,args.end),indent=2,allow_nan=False))

if __name__ == '__main__':
    main()
