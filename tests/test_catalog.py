"""Privacy and compatibility checks for catalog discovery (never actual farm data)."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import catalog

# Arbitrary internal vertices in a generic test rectangle do not leave the app.
FIXTURE = {'type':'Feature', 'geometry':{'type':'Polygon','coordinates':[
    [[44.2,15.3],[44.2011597,15.3013286],[44.21,15.3],[44.21,15.31],[44.2,15.31],[44.2,15.3]]]},
    'properties':{'fixture_label':'synthetic-private-field-only'}}
DATES = ('2026-11-20','2026-12-11')
RESPONSE = {'features':[{'id':'SYNTHETIC-ITEM','properties':{'datetime':'2026-12-05T00:00:00Z',
    'eo:cloud_cover':8},'assets':{'red':{'href':'https://example.invalid/demo.tif'},
    'other':{'href':'https://example.invalid/other.tif'}}}],
    'links':[{'rel':'next','href':'https://example.invalid/next'}]}

class CatalogTests(unittest.TestCase):
    @patch('pathlib.Path.open')
    @patch('pipeline.urlopen')
    def test_denial_precedes_file_access_and_network(self, opener, open_file):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as failure:
            catalog.main(['unread.geojson',*DATES])
        self.assertEqual(failure.exception.code,2)
        open_file.assert_not_called()
        opener.assert_not_called()
        with self.assertRaisesRegex(ValueError,'owner'):
            catalog.search(FIXTURE,*DATES)
        opener.assert_not_called()

    @patch('pipeline.urlopen',side_effect=lambda *_args, **_kw: io.BytesIO(json.dumps(RESPONSE).encode()))
    def test_private_consent_and_bbox_only_with_legacy_output(self, opener):
        with TemporaryDirectory() as directory:
            file=Path(directory)/'synthetic-private.geojson'
            file.write_text(json.dumps(FIXTURE))
            out=io.StringIO()
            with redirect_stdout(out):
                catalog.main([str(file),*DATES,'--consent-to-source'])
        request=opener.call_args.args[0]
        self.assertEqual(request.get_method(),'GET')
        self.assertIsNone(request.data)
        args=parse_qs(urlsplit(request.full_url).query)
        self.assertEqual(args['bbox'],['44.2,15.3,44.21,15.31'])
        self.assertNotIn('intersects',args)
        self.assertNotIn('44.2011597',request.full_url)
        self.assertNotIn('synthetic-private-field-only',request.full_url)
        body=json.loads(out.getvalue())
        self.assertEqual(body['scene_count_this_page'],1)
        self.assertIs(body['truncated'],True)
        self.assertEqual(body['scenes'][0]['assets'],{'red':'https://example.invalid/demo.tif'})

    @patch('pipeline.urlopen',side_effect=lambda *_args, **_kw: io.BytesIO(json.dumps(RESPONSE).encode()))
    def test_public_example_is_available_without_private_consent(self, opener):
        with redirect_stdout(io.StringIO()) as out:
            catalog.main(['--public-example',*DATES])
        self.assertEqual(json.loads(out.getvalue())['scene_count_this_page'],1)
        self.assertEqual(opener.call_count,1)

    @patch('pipeline.urlopen')
    def test_invalid_geometry_does_not_contact_provider(self, opener):
        with self.assertRaises(ValueError):
            catalog.search({'type':'Point','coordinates':[44,15]},*DATES,consent_to_source=True)
        opener.assert_not_called()
