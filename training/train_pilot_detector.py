"""Experimental single-class anchor-free detector for the RDD India pilot."""
import json, random, hashlib
from pathlib import Path
import numpy as np
from PIL import Image
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader
GRID=8
SIZE=128
class RDD(Dataset):
    def __init__(self,root,split):
        self.root=Path(root)
        self.split=split
        self.files=sorted((self.root/"images"/split).glob("*.jpg"))
    def __len__(self):return len(self.files)
    def __getitem__(self,i):
        p=self.files[i]
        with Image.open(p) as im:
            x=np.asarray(im.convert("RGB").resize((SIZE,SIZE)),dtype=np.float32)/255
        boxes=[]
        for line in (self.root/"labels"/self.split/(p.stem+".txt")).read_text().splitlines():
            k,xc,yc,w,h=map(float,line.split())
            if k!=0 or min(w,h)<=0:raise ValueError("unexpected label")
            boxes.append([xc,yc,w,h])
        target=torch.zeros((5,GRID,GRID))
        for xc,yc,w,h in sorted(boxes,key=lambda b:b[2]*b[3]):
            ix=min(GRID-1,int(xc*GRID));iy=min(GRID-1,int(yc*GRID))
            target[:,iy,ix]=torch.tensor([1,xc*GRID-ix,yc*GRID-iy,w,h])
        return torch.from_numpy(x.transpose(2,0,1).copy()),target,boxes
def collate(batch):
    return torch.stack([x[0] for x in batch]),torch.stack([x[1] for x in batch]),[x[2] for x in batch]
def layer(a,b):return nn.Sequential(nn.Conv2d(a,b,3,stride=2,padding=1),nn.BatchNorm2d(b),nn.ReLU())
class Detector(nn.Module):
    def __init__(self):
        super().__init__()
        self.net=nn.Sequential(layer(3,12),layer(12,24),layer(24,48),layer(48,64),nn.Conv2d(64,32,3,padding=1),nn.ReLU(),nn.Conv2d(32,5,1))
    def forward(self,x):return self.net(x)
def corners(b):
    x,y,w,h=b;return [max(0,x-w/2),max(0,y-h/2),min(1,x+w/2),min(1,y+h/2)]
def iou(a,b):
    a=corners(a);b=corners(b)
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/max(1e-12,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)
def decode(z):
    p=z.sigmoid().cpu().numpy();c=[]
    for y in range(GRID):
        for x in range(GRID):
            score,dx,dy,w,h=map(float,p[:,y,x])
            c.append((score,[(x+dx)/GRID,(y+dy)/GRID,w,h]))
    kept=[]
    for score,box in sorted(c,reverse=True,key=lambda a:a[0]):
        if all(iou(box,b)<.5 for _,b in kept):
            kept.append((score,box))
    return kept
def evaluate(model,loader):
    model.eval();pred=[];truth=[]
    with torch.no_grad():
        for x,_,boxes in loader:
            z=model(x)
            for i,b in enumerate(boxes):
                idx=len(truth);truth.append(b)
                pred.extend((s,idx,box) for s,box in decode(z[i]))
    total=sum(len(x) for x in truth)
    if not total:return {"ap50":None,"ground_truth_boxes":0}
    matched=[set() for _ in truth];tp=[];fp=[]
    for score,idx,b in sorted(pred,reverse=True,key=lambda a:a[0]):
        matches=[(iou(b,g),j) for j,g in enumerate(truth[idx]) if j not in matched[idx]]
        best=max(matches,default=(0,-1))
        hit=best[0]>=.5
        if hit:matched[idx].add(best[1])
        tp.append(int(hit));fp.append(int(not hit))
    t=np.cumsum(tp);f=np.cumsum(fp);r=t/total;p=t/np.maximum(t+f,1)
    ap=float(np.mean([p[r>=v].max(initial=0) for v in np.linspace(0,1,101)]))
    return {"ap50":ap,"max_recall":float(r[-1]) if len(r) else 0,"ground_truth_boxes":total,"images":len(truth)}
def main():
    torch.manual_seed(42);random.seed(42);np.random.seed(42);torch.set_num_threads(2)
    root=Path("data/rdd_india_pilot")
    receipt=json.loads((root/"manifest.json").read_text())
    loaders={s:DataLoader(RDD(root,s),batch_size=8,shuffle=s=="train",num_workers=0,collate_fn=collate) for s in ("train","valid","test")}
    if any(not len(l.dataset) for l in loaders.values()):raise ValueError("missing split")
    model=Detector();opt=torch.optim.Adam(model.parameters(),lr=.001)
    obj=nn.BCEWithLogitsLoss(pos_weight=torch.tensor(20.));best=-1;history=[]
    out=root/"artifacts";out.mkdir(exist_ok=True)
    for epoch in range(12):
        model.train();total=0
        for x,y,_ in loaders["train"]:
            opt.zero_grad();z=model(x);pos=y[:,0]>0
            boxloss=nn.functional.smooth_l1_loss(z[:,1:].sigmoid().permute(0,2,3,1)[pos],y[:,1:].permute(0,2,3,1)[pos]) if pos.any() else z.sum()*0
            loss=obj(z[:,0],y[:,0])+5*boxloss;loss.backward();opt.step();total+=float(loss.item())
        m=evaluate(model,loaders["valid"])
        history.append({"epoch":epoch+1,"train_loss":total/len(loaders["train"]),"validation":m})
        if m["ap50"] is not None and m["ap50"]>best:
            best=m["ap50"];torch.save(model.state_dict(),out/"detector.pt")
        print(history[-1],flush=True)
    if best<0:raise ValueError("validation has no positives")
    model.load_state_dict(torch.load(out/"detector.pt",weights_only=True,map_location="cpu"))
    report={"scope":"small research pilot from RDD mirror; no road safety or official challenge claim","source_revision":receipt["revision"],"split_counts":receipt["counts"],"history":history,"test":evaluate(model,loaders["test"])}
    (out/"metrics.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report["test"],indent=2))
if __name__=="__main__":main()
