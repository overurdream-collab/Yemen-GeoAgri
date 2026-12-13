"""Opt-in public Sentinel-2 calibration; requires network. No farm input."""
import json, math, statistics
from fractions import Fraction
import pipeline
original = pipeline.analyze
reports = []
def verify(red,nir,scl,mask,*args,**kwargs):
    rows=[]
    n=0
    classes={}
    for r,i,c,f in zip(red.flat,nir.flat,scl.flat,mask.flat):
        if not f: continue
        n+=1
        classes[int(c)]=classes.get(int(c),0)+1
        if c not in (4,5) or not math.isfinite(r) or not math.isfinite(i) or min(r,i)<0 or r+i<=0: continue
        rr,ii=round(float(r)*10000), round(float(i)*10000)
        assert math.isclose(rr/10000,r,abs_tol=1e-10) and math.isclose(ii/10000,i,abs_tol=1e-10)
        rows.append(Fraction(ii-rr,ii+rr))
    wanted=float(statistics.median(rows)) if len(rows)>=30 and len(rows)*10>=n*7 else None
    actual,grid=original(red,nir,scl,mask,*args,**kwargs)
    assert actual['valid_pixels']==len(rows) and actual['field_pixels']==n
    if wanted is None: assert actual['median_ndvi'] is None
    else: assert math.isclose(actual['median_ndvi'],wanted,abs_tol=1e-12)
    reports.append(dict(field=n, valid=len(rows), scl=classes, oracle_median=wanted))
    return actual,grid
if __name__ == "__main__":
    pipeline.analyze=verify
    tiny={'type':'Polygon','coordinates':[[[44.268,15.422],[44.2683,15.422],[44.2683,15.4223],[44.268,15.4223],[44.268,15.422]]]}
    outputs={}
    for name,area in [('public_example',pipeline.DEMO),('tiny_subset',tiny)]:
        reports.clear()
        out=pipeline.run(area,'2026-12-05','2026-12-10')
        assert len(out['observations'])==3
        assert out['usable_dates']==(3 if name=='public_example' else 0)
        outputs[name]=dict(observations=out['observations'],oracle_acquisition_order=reports.copy())
    print(json.dumps(outputs,indent=2))
