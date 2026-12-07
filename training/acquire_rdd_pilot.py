"""Small reproducible India pilot from a labeled RDD2022 mirror, preserving its splits."""
import hashlib,json,urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from huggingface_hub import HfApi
repo="ilyes2027/RDD2022"
root=Path("data/rdd_india_pilot")
def read(url,cap):
    with urllib.request.urlopen(url,timeout=35) as r:
        b=r.read(cap+1)
    if len(b)>cap:raise ValueError("size cap")
    return b
def main():
    api=HfApi()
    revision=api.dataset_info(repo).sha
    selected=[]
    for split,limit in (("train",120),("valid",30),("test",30)):
        candidates=[]
        for f in api.list_repo_tree(repo,path_in_repo="data/labels/"+split,recursive=True,repo_type="dataset",revision=revision):
            p=f.path
            if Path(p).name.lower().startswith("india") and p.endswith(".txt"):
                candidates.append(p)
        candidates.sort(key=lambda p:hashlib.sha256(p.encode()).hexdigest())
        if len(candidates)<limit:raise ValueError(f"insufficient India labels {split}: {len(candidates)}")
        selected.extend((split,p) for p in candidates[:limit])
        print(split,len(candidates),"selected",limit,flush=True)
    def item(pair):
        split,p=pair
        url=f"https://huggingface.co/datasets/{repo}/resolve/{revision}/"
        lab=read(url+p,100000).decode().strip()
        out=[]
        for line in lab.splitlines():
            cols=line.split()
            if len(cols)!=5:raise ValueError("bad box")
            k=int(cols[0]);v=list(map(float,cols[1:]))
            if not 0<=k<=3 or not all(0<=x<=1 for x in v) or min(v[2:])<=0:raise ValueError("bad label")
            if k==3:out.append("0 "+" ".join(cols[1:]))
        image=p.replace("/labels/","/images/").rsplit(".",1)[0]+".jpg"
        b=read(url+image,5_000_000)
        from PIL import Image
        import io
        with Image.open(io.BytesIO(b)) as im:im.verify()
        dest=root/"images"/split/Path(image).name
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
        label=root/"labels"/split/Path(p).name
        label.parent.mkdir(parents=True,exist_ok=True);label.write_text("\n".join(out)+("\n" if out else ""))
        return {"split":split,"image":image,"label":p,"sha256":hashlib.sha256(b).hexdigest(),"pothole_boxes":len(out)}
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(item,selected))
    hashes={}
    for r in rows:
        if hashes.setdefault(r["sha256"],r["split"])!=r["split"]:raise ValueError("cross-split image duplicate")
    report={"source":repo,"revision":revision,"original":"https://doi.org/10.6084/m9.figshare.21431547.v1","license":"mirror declares CC BY-SA 4.0; verify original archive scope and redistribution before release","scope":"small mirror split pilot, not official challenge test","counts":{s:{"images":sum(r["split"]==s for r in rows),"pothole_images":sum(r["split"]==s and r["pothole_boxes"]>0 for r in rows)} for s in ("train","valid","test")},"records":rows}
    (root/"manifest.json").write_text(json.dumps(report,indent=2))
    (root/"dataset.yaml").write_text(f"path: {root.resolve().as_posix()}\ntrain: images/train\nval: images/valid\ntest: images/test\nnames:\n  0: pothole\n")
    print(report["counts"],flush=True)
if __name__=="__main__":main()
