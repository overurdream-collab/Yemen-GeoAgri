"""Local synthetic acceptance for field quality via the public analyze endpoint.

The catalog transport is replaced with a local STAC-like fixture. All raster
windowing, reprojection, masking, statistics and HTTP response handling are real.
No private AOI, network request or remote asset is used.
"""
import json
from http.client import HTTPConnection
from http.server import HTTPServer
from threading import Thread
import unittest
from unittest.mock import patch

import numpy as np
from osgeo import gdal, osr

import pipeline
from app import Handler
def ref(n):
 a=osr.SpatialReference();assert a.ImportFromEPSG(n)==0;a.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER);return a
utm,wgs=ref(32638),ref(4326)
tr=osr.CoordinateTransformation(utm,wgs)
x,y=400000,1700000
def poly(*rects):
 result=[]
 for a,b,c,d in rects:
  result.append([tr.TransformPoint(x+i*10,y-j*10)[:2] for i,j in [(a,b),(c,b),(c,d),(a,d),(a,b)]])
 return dict(type='Polygon',coordinates=result)
def build(k,arr,res):
 path='/vsimem/quality_'+k+'.tif'
 if gdal.VSIStatL(path):gdal.Unlink(path)
 ds=gdal.GetDriverByName('GTiff').Create(path,arr.shape[1],arr.shape[0],1,gdal.GDT_UInt16)
 ds.SetProjection(utm.ExportToWkt());ds.SetGeoTransform((x,res,0,y,0,-res))
 ds.GetRasterBand(1).SetNoDataValue(0);ds.GetRasterBand(1).WriteArray(arr);ds=None
 return {'href':path,'raster:bands':[{'scale':.0001,'offset':-.1,'nodata':0}]}

class FieldQualityAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(2)
        for key in ('r', 'n', 's'):
            gdal.Unlink('/vsimem/quality_' + key + '.tif')

    def test_field_thresholds_and_geometry(self):
        cases = [
            ('under-30', [(2, 2, 9, 6)], (28, 28), {}),
            ('at-30', [(2, 2, 8, 7)], (30, 30), {}),
            ('cloud-70-exact', [(2, 2, 12, 7)], (50, 35),
             dict(clouds=[(1, 2, 1, 4, 9)], holes=[(6, 7, 2, 5)])),
            ('cloud-below', [(2, 2, 12, 7)], (50, 34),
             dict(clouds=[(1, 2, 1, 4, 9)], holes=[(6, 7, 2, 6)])),
            ('zero-centres', [(2.01, 2.01, 2.49, 2.49)], (0, 0), {}),
            ('hole-excluded', [(2, 2, 12, 12), (4, 4, 8, 8)], (84, 84),
             dict(clouds=[(2, 4, 2, 4, 9)])),
            ('partial-tile', [(-.2, 2, 8, 8)], None, {}),
            ('rounded-coverage', [(2, 2, 41, 79)], (3003, 2102),
             dict(holes=[(2, 25, 2, 41), (25, 26, 2, 6)])),
        ]
        for name, rects, counts, opts in cases:
            with self.subTest(case=name):
                self.check_case(name, rects, counts, **opts)

    def check_case(self, name, rects, expect, N=84, clear=4, clouds=(), holes=()):
        original = pipeline.process_scene
        red=np.full((N,N),3000,dtype=np.uint16);nir=np.full_like(red,7000)
        scl=np.full((N//2,N//2),clear,dtype=np.uint8)
        for b,a,c,d,typ in clouds:scl[b:a,c:d]=typ
        for b,a,c,d in holes:red[b:a,c:d]=0
        assets={'red':build('r',red,10),'nir':build('n',nir,10),'scl':build('s',scl,20)}
        item={'id':'SYNTHETIC-'+name,'properties':{'datetime':'2026-01-01T00:00:00Z','eo:cloud_cover':1},'assets':assets}
        body={'mode':'field','consent':True,'geojson':poly(*rects),'start':'2026-01-01','end':'2026-01-01'}
        with patch('pipeline.discover_page',return_value=([item],False)),patch('pipeline.process_scene',side_effect=lambda g,i:original(g,i,lambda a:a['href'])),patch('pipeline.urlopen',side_effect=AssertionError('external network forbidden')):
            c=HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
            c.request('POST','/api/analyze',json.dumps(body),{'Content-Type':'application/json','Origin':f'http://127.0.0.1:{self.server.server_port}'})
            resp=c.getresponse();assert (resp.status,resp.getheader('Cache-Control'))==(200,'no-store');data=json.load(resp);c.close()
        assert data['study_kind']=='field'
        if expect is None:
            assert data['observations']==[] and data['skipped_assets_or_coverage']==1,data
            return
        o,=data['observations'];target,good=expect
        expected=good >= 30 and target > 0 and 10 * good >= 7 * target
        assert (o['field_pixels'],o['valid_pixels'])==(target,good),o
        assert (o['status']=='usable')==expected,o
        assert data['usable_dates']==int(expected),data
        assert o['quality'] == {
            'minimum_valid_pixels': 30,
            'minimum_coverage': .7,
            'below_minimum_pixels': good < 30,
            'below_minimum_coverage': not target or 10 * good < 7 * target,
        },o
        if expected:
            assert abs(o['median_ndvi']-.5)<1.e-12,o
        else:
            assert [o[k] for k in ('median_ndvi','p10','p90')]==[None]*3,o

