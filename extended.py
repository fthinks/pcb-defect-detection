"""Supplementary experiments. The original classifiers and split remain unchanged."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import os
from experiment import counts, dump, json, model
from pcb import *

THRESHOLDS = [75,90,105,120,135]


def candidates(row):
    a,b = map(binary,images(row))
    reg,_ = register(b,a)
    gt=labels(row)
    boxes,x,s,_=proposals(reg,b)
    m=match(boxes,gt)
    y=[gt[m[i]][4] if i in m else 0 for i in range(len(boxes))]
    return boxes,x,y,gt


def sweep(row):
    a,b=map(binary,images(row))
    a,_=register(b,a)
    score,_=maps(a,b,"multi")
    diff=cv.absdiff(a,b)
    gt=labels(row)
    result=[]
    for th in THRESHOLDS:
        mask=cv.bitwise_and(diff,cv.compare(score,th,cv.CMP_GE))
        closed=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
        stats=cv.connectedComponentsWithStats(closed)[2]
        boxes=[[max(0,x-9),max(0,y-9),min(640,x+w+9),min(640,y+h+9)]
               for x,y,w,h,n in stats[1:].tolist() if n>=12 and max(w,h)<=140]
        result.append([len(boxes),len(match(boxes,gt)),len(gt)])
    return result


def compensate(b):
    # Estimate the white level independently in each vertical strip.
    ref=cv.dilate(b.max(axis=0)[None,:],np.ones((1,15),np.uint8)).astype(np.float32)
    return np.uint8(np.clip(b.astype(np.float32)*255/np.maximum(ref,32),0,255))


def illumination(item):
    k,row=item
    a,b=images(row)
    result={}
    for name,t in [("clean",b),("shade",np.uint8(b*np.linspace(.25,1,640)))]:
        fixed=compensate(t)
        pred=detect(a,fixed,model())[0]
        result[name]=[pred,cv.countNonZero(cv.absdiff(binary(b),binary(fixed))),
                      cv.countNonZero(cv.absdiff(binary(b),binary(t)))]
        if k=="13000215" and name=="shade":
            from figures import grid
            grid("corrected",[""],["渐变照明","列增益补偿","补偿后分割"],[[t,fixed,binary(fixed)]],470,2)
    return k,result


def compare(d):
    changes=[]
    for k,v in d.items():
        g=v["gt"]
        p,q=[v[m] for m in ("single","multi")]
        a,b=[set(match(pred,g,True).values()) for pred in (p,q)]
        changes.append([len(a&b),len(b-a),len(a-b),len(g)-len(a|b),len(p),len(q),len(g)])
    z=np.array(changes)
    rng=np.random.default_rng(2026)
    r=z[rng.integers(0,500,size=(5000,500))].sum(axis=1)
    delta=200*((r[:,0]+r[:,1])/(r[:,5]+r[:,6])-(r[:,0]+r[:,2])/(r[:,4]+r[:,6]))
    groups={}
    for prefix in sorted({k[:5] for k in d}):
        items=[v for k,v in d.items() if k.startswith(prefix)]
        groups[prefix]=[len(items),*[counts([(v[m],v["gt"]) for v in items]) for m in ("single","multi")]]
    levels=[]
    for th in [0,.5,.7,.8,.9]:
        pairs=[([p for p in v["multi"] if p[-1]>=th],v["gt"]) for v in d.values()]
        levels.append([th,*counts(pairs)])
    return dict(change=z.sum(0).tolist(),interval=np.percentile(delta,[2.5,97.5]).tolist(),
                groups=groups,levels=levels,board_counts=dict(Counter(len(v["gt"]) for v in d.values())))


def main():
    os.chdir(ROOT)
    d=json.loads((OUT/"detections.json").read_bytes())
    sims=json.loads((OUT/"simulation.json").read_bytes())
    training,test=manifest("trainval"),manifest("test")
    result=compare(d)
    print(result,flush=True)
    with ProcessPoolExecutor(5) as pool:
        result["sweep"]=np.sum(list(pool.map(sweep,training.values(),chunksize=10)),axis=0).tolist()
        print("thresholds",result["sweep"],flush=True)
        light=dict(pool.map(illumination,[(k,test[k]) for k in sims],chunksize=4))
        dump("corrected.json",light)
        result["light"]={}
        for mode in ("clean","shade"):
            pairs=[(v[mode][0],d[k]["gt"]) for k,v in light.items()]
            result["light"][mode]=[counts(pairs),sum(v[mode][1] for v in light.values()),sum(v[mode][2] for v in light.values())]
        print(result["light"],flush=True)
        sets=list(pool.map(candidates,training.values(),chunksize=10))
        evaluation=list(pool.map(candidates,test.values(),chunksize=10))
    X=np.float32([f for _,x,_,_ in sets for f in x])
    Y=[v for _,_,y,_ in sets for v in y]
    result["features"]={}
    for key,idx in [("shape",list(range(11))),("both",list(range(20))+list(range(35,44)))]:
        rf=train(X[:,idx],Y)
        pairs=[(predict(rf,b,np.float32(x)[:,idx]) if x else [],gt) for b,x,_,gt in evaluation]
        result["features"][key]=[counts(pairs),counts(pairs,False),[counts(pairs,cls=i)[4] for i in range(1,7)]]
        print(key,result["features"][key],flush=True)
    dump("extended.json",result)


if __name__=="__main__":
    main()
