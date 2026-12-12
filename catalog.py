"""Bounded Sentinel-2 L2A catalog search. Only a bounding box reaches the provider."""
import argparse
import json
from pathlib import Path
from urllib.error import URLError

from pipeline import DEMO, discover_page

ASSETS = ('red', 'nir', 'scl', 'swir16', 'rededge1')
MAX_FILE_BYTES = 65_536

def _result(geometry, start, end):
    items, truncated = discover_page(geometry, start, end)
    return {
        'scene_count_this_page': len(items),
        'truncated': truncated,
        'scenes': [
            {'id': item['id'],
             'datetime': item['properties'].get('datetime'),
             'tile_cloud_percent': item['properties'].get('eo:cloud_cover'),
             'assets': {k: v.get('href') for k, v in item.get('assets', {}).items() if k in ASSETS}}
            for item in items
        ],
    }

def search(geometry, start, end, *, consent_to_source=False):
    """Caller must have owner's consent to send the surrounding bbox, not the polygon."""
    if consent_to_source is not True:
        raise ValueError('Field-owner approval to send its bounding box is required')
    return _result(geometry, start, end)

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('geojson', nargs='?', type=Path, help='Owner-approved WGS84 GeoJSON')
    parser.add_argument('start', help='YYYY-MM-DD')
    parser.add_argument('end', help='YYYY-MM-DD')
    parser.add_argument('--public-example', action='store_true', help='Use a generic teaching area')
    parser.add_argument('--consent-to-source', action='store_true',
                        help='Authorize transmission of the private area bounding box to Earth Search')
    args = parser.parse_args(argv)
    if args.public_example == bool(args.geojson):
        parser.error('Specify either --public-example or a GeoJSON file, not both')
    if args.geojson and not args.consent_to_source:
        parser.error('Field-owner approval and --consent-to-source are required before reading the file')
    try:
        if args.public_example:
            result = _result(DEMO, args.start, args.end)
        else:
            with args.geojson.open('rb') as source:
                raw = source.read(MAX_FILE_BYTES + 1)
            if len(raw) > MAX_FILE_BYTES:
                parser.error('GeoJSON exceeds 64 KiB')
            result = search(json.loads(raw), args.start, args.end, consent_to_source=True)
    except (URLError, TimeoutError):
        parser.exit(1, 'Earth Search unavailable; no alternate data was returned.\n')
    except (OSError, ValueError, TypeError, KeyError):
        parser.exit(2, 'Invalid GeoJSON, date range, or catalog response.\n')
    print(json.dumps(result, indent=2, allow_nan=False))

if __name__ == '__main__':
    main()
