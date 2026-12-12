import numpy as np
import pytest
from core import analyze,change

def make(nir=.6,scl=4):
    return np.full((10,10),.2),np.full((10,10),nir),np.full((10,10),scl),np.ones((10,10),bool)

def test_ndvi():
    r,a=analyze(*make()); assert r['status']=='usable'; assert r['median_ndvi']==pytest.approx(.5)

def test_cloud():
    r,a=analyze(*make(scl=9)); assert r['status']=='insufficient_data'; assert np.isnan(a).all()

def test_small_field():
    x=make(); x[3][:]=False; x[3][:2]=True
    r,_=analyze(*x); assert r['valid_pixels']==20 and r['median_ndvi'] is None

def test_coverage():
    x=make(); x[2][:4]=9
    r,_=analyze(*x); assert r['coverage']==.6 and r['status']=='insufficient_data'

def test_drop():
    a,_=analyze(*make()); b,_=analyze(*make(nir=.3)); assert change(a,b)['status']=='review_required'

def test_missing_comparison():
    a,_=analyze(*make()); b,_=analyze(*make(scl=9)); assert change(a,b)['delta'] is None

def test_shape():
    with pytest.raises(ValueError): analyze(np.zeros((1,1)),*make()[1:])

def test_no_change():
    a,_=analyze(*make()); assert change(a,a)['status']=='no_drop_flag'
