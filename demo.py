import json
import numpy as np
from core import analyze,change
# Synthetic reflectance only, NOT a real field or satellite observation.
mask=np.ones((10,10),bool); scl=np.full((10,10),4); scl[:2,:]=9
red=np.full((10,10),.15); nir=np.full((10,10),.65)
a,_=analyze(red,nir,scl,mask); b,_=analyze(red,np.full((10,10),.35),scl,mask)
print(json.dumps({'source':'SYNTHETIC DEMO ONLY','previous':a,'current':b,'comparison':change(a,b)},indent=2))
