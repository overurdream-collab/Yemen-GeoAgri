"""GeoAgri phase 0: field-level NDVI with explicit quality gates."""
import numpy as np


def analyze(red, nir, scl, field_mask, min_pixels=30, min_coverage=.70):
    red, nir, scl, field_mask = map(np.asarray, (red, nir, scl, field_mask))
    red, nir = red.astype(float, copy=False), nir.astype(float, copy=False)
    if not (red.shape == nir.shape == scl.shape == field_mask.shape):
        raise ValueError('All arrays must have identical grids')
    field = field_mask.astype(bool)
    # Conservative: vegetation and non-vegetated land, not clouds/shadows/water.
    valid = field & np.isin(scl, [4,5]) & np.isfinite(red) & np.isfinite(nir) & (red >= 0) & (nir >= 0) & ((red+nir)>0)
    n = int(field.sum()); k = int(valid.sum()); coverage = k/n if n else 0.
    ndvi = np.full(red.shape, np.nan, dtype=float)
    np.divide(nir-red,nir+red,out=ndvi,where=valid)
    result = {'field_pixels':n,'valid_pixels':k,'coverage':round(coverage,4),'status':'insufficient_data','median_ndvi':None,'p10':None,'p90':None}
    enough_pixels = k >= min_pixels
    enough_coverage = coverage >= min_coverage
    result['quality'] = {
        'minimum_valid_pixels': min_pixels,
        'minimum_coverage': min_coverage,
        'below_minimum_pixels': not enough_pixels,
        'below_minimum_coverage': not enough_coverage,
    }
    if enough_pixels and enough_coverage:
        result.update(status='usable', median_ndvi=float(np.median(ndvi[valid])),p10=float(np.percentile(ndvi[valid],10)),p90=float(np.percentile(ndvi[valid],90)))
    return result, ndvi


def change(previous,current,threshold=.12):
    if previous['status']!='usable' or current['status']!='usable':
        return {'status':'insufficient_data','delta':None}
    delta=current['median_ndvi']-previous['median_ndvi']
    return {'status':'review_required' if delta<=-threshold else 'no_drop_flag','delta':round(delta,4),'note':'Screening only; verify phenology, irrigation, imagery and field observations.'}
