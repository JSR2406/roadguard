"""One-class pothole AP50 evaluator, no detector promotion on pilot metrics alone."""
import math,json
from pathlib import Path

def box(b):
    if len(b)!=4 or any(type(x) not in (float,int) or not math.isfinite(x) for x in b) or b[2]<=b[0] or b[3]<=b[1]:raise ValueError('Invalid xyxy box')
    return b

def iou(a,b):
    a,b=box(a),box(b);inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)

def evaluate(rows):
    truth={};pred=[];groups={};seen=set()
    for r in rows:
        i=r['image_id'];g=r['group'];s=r['split']
        if i in seen or s not in ('train','validation','test') or not g:raise ValueError('Invalid image or split')
        seen.add(i)
        if g in groups and groups[g]!=s:raise ValueError('Capture-group leakage')
        groups[g]=s
        if s!='test':continue
        truth[i]=[box(b) for b in r['ground_truth']]
        for p in r['predictions']:
            score=p['score'];b=box(p['box'])
            if type(score) not in (float,int) or not math.isfinite(score) or not 0<=score<=1:raise ValueError('Invalid prediction score')
            pred.append((score,i,b))
    total=sum(map(len,truth.values()))
    if not total:raise ValueError('No positive test boxes')
    used={i:set() for i in truth};tp=fp=0;curve=[]
    for _,i,b in sorted(pred,key=lambda x:-x[0]):
        candidates=[(iou(b,t),j) for j,t in enumerate(truth[i]) if j not in used[i]]
        best=max(candidates,default=(0,-1))
        if best[0]>=.5:tp+=1;used[i].add(best[1])
        else:fp+=1
        curve.append((tp/total,tp/(tp+fp)))
    ap=sum(max((p for r,p in curve if r>=k/100),default=0) for k in range(101))/101
    return {'ap50_101point':ap,'max_recall':tp/total,'ground_truth_boxes':total,'test_images':len(truth),'internal_gate_passed':total>=100 and len(truth)>=100 and ap>=.5 and tp/total>=.7,'production_approved':False,'scope':'One-class box evaluation; license, independent captures and field safety must be reviewed separately'}
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('predictions');p.add_argument('--out',required=True);a=p.parse_args();r=evaluate(json.loads(Path(a.predictions).read_text()));Path(a.out).write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
