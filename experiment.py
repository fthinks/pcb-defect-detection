from pcb import *
from concurrent.futures import ProcessPoolExecutor
import time
import csv
import json
import os

MODES = ["single","multi"]


def sample(row):
    a,b = images(row)
    gt = labels(row)
    assert a.shape==b.shape==(640,640)
    assert all(1<=z[4]<=6 and z[0]<z[2] and z[1]<z[3] for z in gt)
    a,b = binary(a),binary(b)
    reg,shift = register(b,a)
    data = {}
    for mode in MODES:
        boxes,x,*_ = proposals(reg,b,mode)
        m = match(boxes,gt)
        y = [gt[m[i]][4] if i in m else 0 for i in range(len(boxes))]
        data[mode] = (boxes,x,y)
    return data,gt,shift


def counts(records,typed=True,th=.33,cls=None):
    tp = fp = fn = 0
    for pred,gt in records:
        if cls is not None:
            pred = [p for p in pred if p[4]==cls]
            gt = [p for p in gt if p[4]==cls]
        n = len(match(pred,gt,typed,th))
        tp+=n
        fp+=len(pred)-n
        fn+=len(gt)-n
    return [tp,fp,fn,100*tp/max(1,tp+fp),100*tp/max(1,tp+fn),200*tp/max(1,2*tp+fp+fn)]


def simulate(item):
    k,row = item
    a,b = images(row)
    rng = np.random.default_rng(int(k)+2026)
    result = {}
    rf = model()
    for d in (0,2,4,8):
        alt = cv.warpAffine(a,np.float32([[1,0,d],[0,1,0]]),(640,640),borderMode=cv.BORDER_REPLICATE)
        for align in (False,True):
            pred,shift,*_ = detect(alt,b,rf,align)
            result[f"dx{d}_{int(align)}"] = [pred,shift]
    noise = rng.normal(0,1,b.shape)
    for name,im in [("noise20",b+20*noise),("noise50",b+50*noise),
                    ("light",b*.55+45),("shade",b*np.linspace(.25,1,640))]:
        pred,shift,*_ = detect(a,np.uint8(np.clip(im,0,255)),rf)
        result[name] = [pred,shift]
    return k,result


def model():
    if not hasattr(model,"rf"):
        model.rf = cv.ml.RTrees_load("results/multi.xml")
    return model.rf


def dump(name,data):
    (OUT/name).write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")


def run():
    os.chdir(ROOT)
    trainset,test = manifest("trainval"),manifest("test")
    assert not set(trainset)&set(test) and (len(trainset),len(test))==(1000,500)
    rows = []
    def record(name,pairs,**kw):
        res=counts(pairs,**kw)
        rows.append([name,len(pairs),*res])
        print(name,*[round(t,3) for t in res],flush=True)
    with ProcessPoolExecutor(5) as pool:
        training = list(pool.map(sample,trainset.values(),chunksize=8))
        models = {}
        for mode in MODES:
            x,y = [],[]
            for data,gt,_ in training:
                x.extend(data[mode][1])
                y.extend(data[mode][2])
            print(mode,len(x),np.bincount(y),flush=True)
            models[mode] = train(x,y)
            models[mode].save(f"results/{mode}.xml")
        testing = list(pool.map(sample,test.values(),chunksize=8))
        dist = [np.bincount([z[4] for _,g,_ in group for z in g]).tolist() for group in [training,testing]]
        print("class counts",dist,flush=True)
        details = {k:{"gt":gt,"shift":shift} for k,(_,gt,shift) in zip(test,testing)}
        for mode in MODES:
            for k,(data,gt,_) in zip(test,testing):
                boxes,feats,_ = data[mode]
                details[k][mode]=predict(models[mode],boxes,feats)
            record(mode+"_candidates",[(data[mode][0],gt) for data,gt,_ in testing],typed=False)
            pairs=[(v[mode],v["gt"]) for v in details.values()]
            record(mode+"_loc",pairs,typed=False)
            record(mode,pairs)
        record("multi50",pairs,th=.5)
        for c in range(1,7):
            record("c"+str(c),pairs,cls=c)
        cm = np.zeros((7,7),int)
        for p,g in pairs:
            m = match(p,g)
            for i,z in enumerate(p):
                cm[g[m[i]][4] if i in m else 0,z[4]]+=1
            for j,z in enumerate(g):
                if j not in m.values():
                    cm[z[4],0]+=1
        dump("detections.json",details)
        dump("stats.json",{"counts":dist,"confusion":cm.tolist()})
        selected = [list(test)[i] for i in sorted(np.random.default_rng(2026).choice(500,100,replace=False))]
        sims=dict(pool.map(simulate,[(k,test[k]) for k in selected],chunksize=3))
        dump("simulation.json",sims)
        for name in sims[selected[0]]:
            record(name,[(sims[k][name][0],details[k]["gt"]) for k in selected])
    with (OUT/"metrics.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer=csv.writer(f)
        writer.writerow(["experiment","images","TP","FP","FN","precision_pct","recall_pct","F1_pct"])
        writer.writerows(rows)
    timings=[]
    for k in selected:
        a,b=images(test[k])
        start=time.perf_counter()
        pred,*_=detect(a,b,models["multi"])
        timings.append((time.perf_counter()-start)*1000)
        assert pred == details[k]["multi"]
    dump("timings_ms.json",dict(zip(selected,timings)))
    print("median p90",np.percentile(timings,[50,90]))


if __name__=="__main__":
    run()
