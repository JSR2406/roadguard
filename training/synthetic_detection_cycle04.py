"""Evaluate simple connected-component detector on generated road-like rectangles.
No real potholes or trained Faster R-CNN are used."""
from pathlib import Path
import json,numpy as np
from scipy.ndimage import label,find_objects
from detection_eval import evaluate
def main():
    rng=np.random.default_rng(42);rows=[]
    for i in range(120):
        im=rng.normal(150,8,(96,128));gold=[]
        if i%4:
            x,y=int(rng.integers(8,90)),int(rng.integers(8,65));w,h=int(rng.integers(8,25)),int(rng.integers(8,22))
            im[y:y+h,x:x+w]=rng.normal(30,6,(h,w));gold=[[x,y,x+w,y+h]]
        if i%7==0:im[2:5,3:6]=20
        # Fixed threshold; no access to gold labels during prediction.
        components,_=label(im<75);pred=[]
        for sl in find_objects(components):
            if sl is None:continue
            yy,xx=sl;area=(yy.stop-yy.start)*(xx.stop-xx.start)
            if area>=40:pred.append({"box":[xx.start,yy.start,xx.stop,yy.stop],"score":float(np.clip(1-im[sl].mean()/150,0,1))})
        rows.append({"image_id":str(i),"group":"generated-"+str(i),"split":"test","ground_truth":gold,"predictions":pred})
    r=evaluate(rows);r.update(synthetic=True,scope="Generated rectangle detection only; fixed threshold connected components, not field pothole detection",internal_gate_passed=False,production_approved=False)
    Path("synthetic_detection_report.json").write_text(json.dumps(r,indent=2),encoding="utf-8");print(json.dumps(r,indent=2))
if __name__=="__main__":main()
