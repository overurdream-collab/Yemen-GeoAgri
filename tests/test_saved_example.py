"""Verify the local saved example via real HTTP without a satellite provider."""
import hashlib
import http.client
from http.server import HTTPServer
import json
from threading import Thread
import unittest
from unittest.mock import patch

from app import Handler
from pipeline import field


class SavedExampleHttpTest(unittest.TestCase):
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

    def request(self, method, path, body=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=3)
        try:
            origin = f'http://127.0.0.1:{self.server.server_port}'
            conn.request(method, path, body=body,
                         headers={'Origin': origin, 'Content-Type': 'application/json'})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    @patch('app.run', side_effect=AssertionError('Static example must not invoke analysis'))
    @patch('pipeline.urlopen', side_effect=AssertionError('Static example must not invoke external HTTP'))
    def test_local_example_png(self, remote, analysis):
        status, headers, data = self.request('GET', '/broadbalk-2025-06-19.png')
        self.assertEqual((status, headers['Content-Type']), (200, 'image/png'))
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(hashlib.sha256(data).hexdigest(),
            'ed5609b8ea0382576b3e191456cd77187933aff12f0ab72dceae9990561b2ad1')
        remote.assert_not_called()
        analysis.assert_not_called()

    @patch('pipeline.urlopen', side_effect=AssertionError('Outside Yemen must not reach catalog'))
    def test_live_path_remains_yemen_only(self, remote):
        polygon = {'type': 'Polygon', 'coordinates': [[[-.38, 51.8], [-.37, 51.8],
                    [-.37, 51.81], [-.38, 51.81], [-.38, 51.8]]]}
        with self.assertRaisesRegex(ValueError, 'Yemen'):
            field(polygon)
        body = json.dumps({'mode':'field', 'consent':True, 'geojson':polygon,
                           'start':'2026-01-01', 'end':'2026-01-02'})
        status, _, response = self.request('POST', '/api/analyze', body)
        self.assertEqual(status, 400)
        self.assertIn('اليمن', json.loads(response)['error'])
        remote.assert_not_called()

    @patch('pipeline.urlopen', side_effect=AssertionError('Unexpected external request'))
    def test_explicit_crs_rejected_before_catalog(self, remote):
        polygon = {'type': 'Polygon', 'coordinates': [[[44.1, 15.1], [44.11, 15.1],
                    [44.11, 15.11], [44.1, 15.11], [44.1, 15.1]]]}
        crs = {'type': 'name', 'properties': {'name': 'EPSG:4267'}}
        for geojson in ({**polygon, 'crs': crs},
                        {'type': 'Feature', 'geometry': polygon, 'crs': crs},
                        {'type': 'Feature', 'geometry': {**polygon, 'crs': crs}}):
            with self.subTest(geojson_type=geojson['type']):
                with self.assertRaisesRegex(ValueError, 'RFC 7946'):
                    field(geojson)
                body = json.dumps({'mode': 'field', 'consent': True, 'geojson': geojson,
                                   'start': '2026-01-01', 'end': '2026-01-02'})
                status, _, _ = self.request('POST', '/api/analyze', body)
                self.assertEqual(status, 400)
        remote.assert_not_called()

    @patch('pipeline.urlopen', side_effect=AssertionError('Unexpected external request'))
    def test_crossing_edges_rejected_before_catalog(self, remote):
        polygon = {'type': 'Polygon', 'coordinates': [[[44.1, 15.1],
                    [44.11, 15.11], [44.1, 15.11], [44.108, 15.1], [44.1, 15.1]]]}
        payload = {'mode': 'field', 'consent': True, 'geojson': polygon,
                   'start': '2026-01-01', 'end': '2026-01-02'}
        status, _, _ = self.request('POST', '/api/analyze', json.dumps(payload))
        self.assertEqual(status, 400)
        remote.assert_not_called()
