"""Local raster integration tests; no external network or actual farm."""
from datetime import date
from http.client import HTTPConnection
from http.server import HTTPServer
import json
from threading import Thread
import unittest
from unittest.mock import patch

import numpy as np
from osgeo import gdal, ogr, osr

from app import Handler
from pipeline import DEMO, _days, _metadata, _remote_asset, process_scene, field

def reference(epsg):
    ref=osr.SpatialReference()
    ref.ImportFromEPSG(epsg)
    ref.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    return ref

class RasterTests(unittest.TestCase):
    def setUp(self):
        self.utm=reference(32638)
        self.wgs=reference(4326)
        self.x=400000
        self.y=1700000
        self.paths=[]
        self.data={'id':'SYNTHETIC-TILE-UNIT-TEST','properties':{'datetime':'2026-01-01T00:00:00Z'},
            'assets':{k:{'href':'/vsimem/test_geo_'+k+'.tif',
                  'raster:bands':[{'scale':.0001,'offset':-.1,'nodata':0}]}
                  for k in ('red','nir','scl')}}
        red=np.full((18,18),3000,dtype=np.uint16)
        nir=np.full((18,18),7000,dtype=np.uint16)
        scl=np.full((9,9),4,dtype=np.uint8)
        scl[0:2,:]=9
        self.create('red',red,10)
        self.create('nir',nir,10)
        self.create('scl',scl,20)

    def create(self,key,arr,scale):
        path=self.data['assets'][key]['href']
        if path not in self.paths:
            self.paths.append(path)
        ds=gdal.GetDriverByName('GTiff').Create(path,arr.shape[1],arr.shape[0],1,gdal.GDT_UInt16)
        ds.SetProjection(self.utm.ExportToWkt())
        ds.SetGeoTransform((self.x,scale,0,self.y,0,-scale))
        ds.GetRasterBand(1).SetNoDataValue(0)
        ds.GetRasterBand(1).WriteArray(arr)
        ds=None

    def geometry(self,x0=1,y0=1,x1=17,y1=17):
        to_wgs=osr.CoordinateTransformation(self.utm,self.wgs)
        xy=[(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]
        points=[to_wgs.TransformPoint(self.x+x*10,self.y-y*10)[:2] for x,y in xy]
        return {'type':'Polygon','coordinates':[points]}

    def tearDown(self):
        for path in self.paths:
            gdal.Unlink(path)

    def test_real_window_align_scale_mask_and_provenance(self):
        got=process_scene(self.geometry(),self.data,opener=lambda a:a['href'])
        self.assertEqual((got['field_pixels'],got['valid_pixels']),(256,208))
        self.assertAlmostEqual(got['median_ndvi'],0.5,places=8)
        self.assertEqual(got['coverage'],0.8125)
        self.assertEqual(got['scene_id'],'SYNTHETIC-TILE-UNIT-TEST')

    def test_no_data_returns_null_not_zero(self):
        self.create('nir',np.zeros((18,18),dtype=np.uint16),10)
        got=process_scene(self.geometry(),self.data,opener=lambda a:a['href'])
        self.assertEqual(got['valid_pixels'],0)
        self.assertIsNone(got['median_ndvi'])

    def test_partial_tile_rejected(self):
        with self.assertRaisesRegex(ValueError,'fully fit'):
            process_scene(self.geometry(x0=-1),self.data,opener=lambda a:a['href'])

    def test_metadata_and_remote_origin_fail_closed(self):
        for value in (None,[],[{}],[{'scale':True,'offset':0,'nodata':0}]):
            with self.subTest(value=value),self.assertRaises(ValueError):
                _metadata({'raster:bands':value})
        for url in ('http://example.com/scene.tif','file:///etc/passwd','https://e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com.evil.test/sentinel-2-c1-l2a/test.tif','https://127.0.0.1/test.tif'):
            with self.subTest(url=url),self.assertRaises(ValueError):
                _remote_asset({'href':url})

    def test_reject_unusable_geometry_and_dates(self):
        for obj in ([],{'type':'Point','coordinates':[44,15]}, {'type':'Polygon','coordinates':[[[15,44],[15,45],[16,45],[15,44]]]}):
            with self.subTest(obj=obj),self.assertRaises(ValueError):
                field(obj)
        for start,end in (('2026-01-02','2026-01-01'),('2026-01-02','2026-09-01'),('20260101','2026-01-01')):
            with self.subTest(start=start,end=end),self.assertRaises(ValueError):
                _days(start,end)
        self.assertEqual(_days('2026-01-01','2026-01-04')[0],date(2026,1,1))

class HttpTests(unittest.TestCase):
    def setUp(self):
        self.http=HTTPServer(('127.0.0.1',0),Handler)
        self.port=self.http.server_port
        self.thread=Thread(target=self.http.serve_forever,daemon=True)
        self.thread.start()

    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join(timeout=3)

    def request(self,method,path,payload=None,origin=None):
        client=HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            headers={'Content-Type':'application/json'}
            if origin is not None:
                headers['Origin']=origin
            client.request(method,path,json.dumps(payload) if payload is not None else None,headers)
            r=client.getresponse()
            return r.status,r.getheader('Cache-Control'),r.read().decode()
        finally:
            client.close()

    @patch('app.run')
    def test_consent_and_origin_required(self,run):
        payload={'mode':'field','geojson':DEMO,'start':'2026-11-20','end':'2026-12-11'}
        self.assertEqual(self.request('POST','/api/analyze',payload,'https://example.test')[0],403)
        self.assertEqual(self.request('POST','/api/analyze',payload,f'http://127.0.0.1:{self.port}')[0],400)
        run.assert_not_called()

    @patch('app.run')
    def test_live_result_is_uncached_and_mode_labelled(self,run):
        run.return_value={'mode':'live','observations':[]}
        status,cache,body=self.request('POST','/api/analyze',{'mode':'public-example','start':'2026-11-20','end':'2026-12-11'},f'http://127.0.0.1:{self.port}')
        self.assertEqual((status,cache),(200,'no-store'))
        self.assertEqual(json.loads(body)['study_kind'],'public-example')
        run.assert_called_once_with(DEMO,'2026-11-20','2026-12-11')

    def test_serves_arabic_shell(self):
        status,cache,body=self.request('GET','/')
        self.assertEqual((status,cache),(200,'no-store'))
        self.assertIn('dir="rtl"',body)
        self.assertIn('جلب صور حقيقية',body)


class TimelineTests(unittest.TestCase):
    @staticmethod
    def scene(label, day):
        return {'id':label,'properties':{'datetime':day+'T08:10:00Z'}}

    @patch('pipeline.process_scene')
    @patch('pipeline.discover_page')
    def test_one_usable_scene_per_day_and_chronological_output(self, discover, process):
        from pipeline import run
        discover.return_value=([
            self.scene('failed-tile','2026-12-10'),
            self.scene('cloudy-tile','2026-12-10'),
            self.scene('good-tile','2026-12-10'),
            self.scene('duplicate-good-day','2026-12-10'),
            self.scene('day-2','2026-12-08'),
            self.scene('day-1','2026-12-05'),
        ],True)
        def process_item(_geometry,item):
            if item['id']=='failed-tile':
                raise RuntimeError('synthetic failed asset')
            good=item['id']!='cloudy-tile'
            return {'scene_id':item['id'],'status':'usable' if good else 'insufficient_data',
                    'valid_pixels':100 if good else 10,'median_ndvi':.28 if good else None}
        process.side_effect=process_item
        result=run(DEMO,'2026-12-01','2026-12-11')
        self.assertEqual([item['scene_id'] for item in result['observations']],
                         ['day-1','day-2','good-tile'])
        self.assertEqual(result['usable_dates'],3)
        self.assertEqual(result['outcome'],'usable')
        self.assertTrue(result['catalog_has_more'])
        self.assertEqual(result['skipped_assets_or_coverage'],1)
        self.assertEqual(process.call_count,5)

    @patch('pipeline.process_scene')
    @patch('pipeline.discover_page')
    def test_unusable_day_shows_no_value_and_attempts_are_bounded(self, discover, process):
        from pipeline import run, MAX_SCENE_ATTEMPTS
        discover.return_value=([self.scene(str(i),'2026-12-07') for i in range(9)],False)
        process.return_value={'status':'insufficient_data','median_ndvi':None,'valid_pixels':0}
        result=run(DEMO,'2026-12-01','2026-12-11')
        self.assertEqual(len(result['observations']),1)
        self.assertEqual(result['observations'][0]['date'],'2026-12-07')
        self.assertIsNone(result['observations'][0]['median_ndvi'])
        self.assertEqual(result['usable_dates'],0)
        self.assertEqual(result['outcome'],'insufficient_pixels')
        self.assertEqual(process.call_count, MAX_SCENE_ATTEMPTS)

    @patch('pipeline.discover_page')
    def test_distinguishes_no_candidate_from_unreadable_candidate(self, discover):
        from pipeline import run
        for items, wanted in (([], 'no_catalog_candidates'),
                              ([self.scene('scene', '2026-12-07')], 'candidates_unreadable')):
            with self.subTest(wanted=wanted):
                discover.return_value = (items, bool(items))
                def unreadable(_geom, _item):
                    raise RuntimeError('private test detail must not be exposed')
                result = run(DEMO,'2026-12-01','2026-12-11',scene_processor=unreadable)
                self.assertEqual(result['outcome'], wanted)
                self.assertEqual(result['observations'], [])
                self.assertEqual(result['usable_dates'], 0)
                self.assertNotIn('private test detail', json.dumps(result))

    @patch('pipeline.discover_page')
    def test_failure_counts_without_retries_or_fake_observations(self, discover):
        from pipeline import run, SceneCoverageError
        discover.return_value=([self.scene(label, '2026-12-07') for label in ('extent','unknown')], False)
        calls=[]
        def fail(_area, item):
            calls.append(item['id'])
            if item['id']=='extent':
                raise SceneCoverageError('geometry details')
            raise RuntimeError('provider details')
        result=run(DEMO,'2026-12-07','2026-12-07',scene_processor=fail)
        self.assertEqual(calls,['extent','unknown'])
        self.assertEqual(result['candidate_failure_counts'],
            {'incomplete_raster_extent':1,'read_or_validation_unconfirmed':1})
        self.assertEqual(result['observations'],[])
        self.assertEqual(result['skipped_assets_or_coverage'],2)
        self.assertNotIn('details',json.dumps(result))

if __name__=='__main__':
    unittest.main()
