"""DeepPCB: binary template comparison, integer registration and defect classification."""
from pathlib import Path
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "PCBData"
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
NAMES = ["背景","断路","短路","缺口","毛刺","多余铜","针孔"]
cv.setNumThreads(1)


def manifest(split):
    rows = {}
    for line in (DATA / (split+".txt")).read_text().splitlines():
        p, a = line.split()
        k = Path(p).stem
        assert k not in rows and Path(a).stem == k
        rows[k] = (DATA/p[:-4], DATA/a)
    return rows


def images(row):
    return tuple(cv.imdecode(np.fromfile(str(row[0])+suffix+".jpg",np.uint8),0)
                 for suffix in ("_temp","_test"))


def labels(row):
    return [list(map(int,line.split())) for line in row[1].read_text().splitlines() if line.strip()]


def binary(im):
    return cv.threshold(im,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)[1]


def register(a,b):
    # A known mechanical tolerance bounds the admissible translation.
    (x,y),quality = cv.phaseCorrelate(a.astype(np.float32),b.astype(np.float32))
    dx,dy = round(x),round(y)
    if quality < .05 or max(abs(dx),abs(dy)) > 16:
        dx,dy = 0,0
    aligned = b
    if dx or dy:
        aligned = np.roll(b,(-dy,-dx),(0,1))
        if dx:
            s = slice(-dx,None) if dx>0 else slice(None,-dx)
            aligned[:,s] = a[:,s]
        if dy:
            s = slice(-dy,None) if dy>0 else slice(None,-dy)
            aligned[s] = a[s]
    return aligned,(dx,dy)


def maps(a,b,mode):
    raw = cv.absdiff(a,b)
    if mode == "raw":
        return raw,raw
    scores = []
    for k in ([3] if mode=="single" else [3,7,13]):
        av, bv = (cv.blur(z,(k,k)) for z in (a,b))
        scores.append(cv.absdiff(av,bv))
    if mode == "single":
        score = scores[0]
    else:
        score = cv.addWeighted(cv.addWeighted(scores[0],.6,scores[1],.4,0),.8,scores[2],.2,0)
    # Require a locally consistent change as well as a pixel mismatch.
    mask = cv.bitwise_and(raw,cv.compare(score,105,cv.CMP_GE))
    return score,mask


def features(a,b,mask,score,box):
    x,y,r,t = box
    ma = mask[y:t,x:r]
    v,u = np.nonzero(ma)
    w,h = int(np.ptp(u))+1,int(np.ptp(v))+1
    n = len(u)
    mom = cv.moments(ma,True)
    angle = np.arctan2(2*mom["mu11"],mom["mu20"]-mom["mu02"])
    f = [n,w,h,w/h,n/(w*h),min(w,h),max(w,h),np.cos(angle),np.sin(angle),
         score[y:t,x:r][v,u].mean(),score[y:t,x:r][v,u].max()]
    # Local topology separates a break from a notch, or a bridge from a spur.
    for im in (a,b):
        crop = im[y:t,x:r]
        f.extend([crop[v,u].mean(),crop.mean(),cv.countNonZero(cv.morphologyEx(
            crop,cv.MORPH_GRADIENT,np.ones((3,3),np.uint8)))/crop.size])
        for part in (crop,255-crop):
            count,_,stats,_ = cv.connectedComponentsWithStats(part)
            areas = sorted(stats[1:,4],reverse=True)
            f.extend([sum(q>=8 for q in areas),*(list(areas)+[0,0])[:2]])
        for margin in (2,5,12):
            patch = im[max(0,y+int(v.min())-margin):y+int(v.max())+margin+1,
                       max(0,x+int(u.min())-margin):x+int(u.max())+margin+1]
            f.extend([patch.mean(),patch[0].mean(),patch[-1].mean(),patch[:,0].mean(),patch[:,-1].mean()])
    return f


def proposals(a,b,mode="multi",pad=9):
    score,mask = maps(a,b,mode)
    closed = cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
    count,_,stats,_ = cv.connectedComponentsWithStats(closed)
    boxes, feats = [],[]
    for x,y,w,h,n in stats[1:].tolist():
        if n < 12 or max(w,h)>140:
            continue
        box = [max(0,x-pad),max(0,y-pad),min(a.shape[1],x+w+pad),min(a.shape[0],y+h+pad)]
        boxes.append(box)
        feats.append(features(a,b,closed,score,box))
    return boxes,feats,score,closed


def iou(a,b):
    inter = max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def match(pred,gt,typed=False,threshold=.33):
    pairs = [(iou(a,b),i,j) for i,a in enumerate(pred) for j,b in enumerate(gt)
             if not typed or a[4]==b[4]]
    assigned,used = {},set()
    for value,i,j in sorted(pairs,reverse=True):
        if value<=threshold:
            break
        if i not in assigned and j not in used:
            assigned[i]=j
            used.add(j)
    return assigned


def train(X,Y):
    cv.setRNGSeed(2026)
    rf = cv.ml.RTrees_create()
    rf.setMaxDepth(18)
    rf.setMinSampleCount(3)
    rf.setTermCriteria((cv.TERM_CRITERIA_MAX_ITER,120,0))
    rf.train(np.float32(X),cv.ml.ROW_SAMPLE,np.int32(Y))
    return rf


def predict(rf,boxes,feats):
    if not boxes:
        return []
    votes = rf.getVotes(np.float32(feats),0)
    result = []
    for box,row in zip(boxes,votes[1:]):
        c = int(votes[0,row.argmax()])
        if c:
            result.append(box+[c,round(float(row.max()/row.sum()),4)])
    return result


def detect(a,b,rf,align=True):
    ta,tb = binary(a),binary(b)
    reg,shift = register(tb,ta) if align else (ta,(0,0))
    boxes,f,score,mask = proposals(reg,tb)
    return predict(rf,boxes,f),shift,reg,score,mask
