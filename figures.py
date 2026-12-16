from pcb import *
from PIL import Image,ImageFont,ImageDraw
import json,csv,os

os.chdir(ROOT)
test=manifest("test")
records=json.loads((OUT/"detections.json").read_bytes())
sim=json.loads((OUT/"simulation.json").read_bytes())
metrics={r[0]:list(map(float,r[1:])) for r in list(csv.reader((OUT/"metrics.csv").open(encoding="utf-8-sig")))[1:]}
rf=cv.ml.RTrees_load("results/multi.xml")
teal="#00695d"
red="#ae3827"
ink="#142b33"


def text(d,x,y,s,size=32,color=ink):
    font=ImageFont.truetype("C:/Windows/Fonts/"+("times.ttf" if s.isascii() else "simsun.ttc"),size)
    d.text((x,y),s,font=font,anchor="mm",fill=color)


def grid(name,rows,cols,tiles,side=260,label=120):
    im=Image.new("RGB",(label+len(cols)*(side+18),72+len(rows)*(side+16)),"white")
    d=ImageDraw.Draw(im)
    for i,c in enumerate(cols):
        x=label+i*(side+18)
        text(d,x+side/2,33,c,35)
        for j,r in enumerate(rows):
            y=70+j*(side+16)
            if i==0:text(d,label/2-4,y+side/2,r,34)
            tile=Image.fromarray(tiles[j][i]).resize((side,side),Image.Resampling.NEAREST)
            im.paste(tile,(x,y))
            d.rectangle((x,y,x+side,y+side),outline="#82969c",width=2)
    im.save(OUT/(name+".png"))


def pair(k):
    a,b=images(test[k])
    return register(binary(b),binary(a))[0],binary(b)


def crop(z,box,size=86):
    x=max(0,min(640-size,(box[0]+box[2]-size)//2))
    y=max(0,min(640-size,(box[1]+box[3]-size)//2))
    return z[y:y+size,x:x+size]


def gallery():
    k="00041204"
    a,b=pair(k)
    g=records[k]["gt"]
    grid("types",["模板","待检"],NAMES[1:],[[crop(z,t) for t in g] for z in (a,b)],220)
    tiles=[]
    for box in [g[0],g[1]]:
        sc,m=maps(a,b,"multi")
        tiles.append([crop(z,box,104) for z in (a,b,cv.absdiff(a,b),sc,cv.morphologyEx(m,cv.MORPH_CLOSE,np.ones((3,3),np.uint8)))])
    grid("steps",["断路","短路"],["配准模板","待检图","绝对差","融合响应","闭运算"],tiles)
    tiles=[]
    for k,j in [("20085303",2),("50600066",2)]:
        a,b=pair(k)
        box=records[k]["gt"][j]
        bb,f,sc,m=proposals(a,b)
        idx=max(range(len(bb)),key=lambda i:iou(bb[i],box))
        print(k,bb[idx],rf.getVotes(np.float32([f[idx]]),0),iou(bb[idx],box))
        color=cv.cvtColor(b,cv.COLOR_GRAY2RGB)
        cv.rectangle(color,box[:2],box[2:4],(0,160,140),1)
        cv.rectangle(color,bb[idx][:2],bb[idx][2:],(218,66,22),1)
        tiles.append([crop(z,box,92) for z in (a,b,sc,m,color)])
    grid("errors",["20085303","50600066"],["模板","待检图","融合响应","候选掩膜","标注与候选"],tiles,260,178)
    k="12100016"
    a,b=images(test[k])
    a=cv.warpAffine(a,np.float32([[1,0,8],[0,1,0]]),(640,640),borderMode=cv.BORDER_REPLICATE)
    b=binary(b)
    reg,shift=register(b,binary(a))
    print("shift case",shift,len(sim[k]["dx8_0"][0]),len(sim[k]["dx8_1"][0]),len(records[k]["gt"]))
    grid("shift",[""],["待检图","错位差分","配准后差分"],[[b,cv.absdiff(binary(a),b),cv.absdiff(reg,b)]],470,2)


def chart(name,labels,series,unit,lo):
    im=Image.new("RGB",(1600,610),"white")
    d=ImageDraw.Draw(im)
    for j,(title,values,col) in enumerate(series):
        x=630+j*405
        d.line((x-145,45,x-75,45),fill=col,width=7)
        text(d,x+40,45,title,36)
    text(d,85,43,unit,32)
    y=lambda v: 503-(v-lo)*390/(100-lo)
    for n in range(lo,101,5 if lo==80 else 10):
        text(d,78,y(n),str(n),36)
        d.line((145,y(n),1530,y(n)),fill="#cfdadd",width=2)
    for i,t in enumerate(labels):
        x=230+i*398
        text(d,x,565,t,36)
    for j,(title,values,col) in enumerate(series):
        pts=[(230+i*398,y(n)) for i,n in enumerate(values)]
        d.line(pts,fill=col,width=8)
        for (x,yy),val in zip(pts,values):
            if j:d.rectangle((x-10,yy-10,x+10,yy+10),fill=col)
            else:d.ellipse((x-12,yy-12,x+12,yy+12),fill=col)
            text(d,x,yy+(-34 if j==0 else 37),f"{val:.2f}",38,col)
    im.save(OUT/(name+".png"))


def summary():
    sizes=[]
    for lo,hi in [(0,32),(32,48),(48,64),(64,999)]:
        group=[(k,j) for k,v in records.items() for j,z in enumerate(v["gt"]) if lo<max(z[2]-z[0],z[3]-z[1])<=hi]
        sizes.append([len(group)]+[sum(j in match(records[k][m],records[k]["gt"],True).values() for k,j in group) for m in ("single","multi")])
    print(sizes)
    chart("size",["≤32","33–48","49–64",">64"],[("多尺度",[100*v[2]/v[0] for v in sizes],teal),("单尺度",[100*v[1]/v[0] for v in sizes],red)],"召回率/%",80)
    # Horizontal offsets are shown on a linear axis.
    im=Image.new("RGB",(1600,610),"white")
    d=ImageDraw.Draw(im)
    text(d,83,43,"F1/%",36)
    y=lambda v:510-(v-30)*5.7
    for n in range(30,101,10):
        text(d,76,y(n),str(n),36)
        d.line((135,y(n),1530,y(n)),fill="#d6dfe2",width=2)
    for i in (0,2,4,8):
        text(d,213+153*i,555,str(i),37)
    text(d,805,583,"模板水平偏移量（像素）",32)
    for j,(s,c) in enumerate([("开启配准",teal),("关闭配准",red)]):
        x=600+j*410
        d.line((x-155,41,x-85,41),fill=c,width=7)
        text(d,x+20,41,s,36)
        points=[(213+153*i,metrics[f"dx{i}_{1-j}"][-1]) for i in (0,2,4,8)]
        d.line([(x,y(v)) for x,v in points],fill=c,width=7)
        for x,v in points:
            yy=y(v)
            if j:d.rectangle((x-10,yy-10,x+10,yy+10),fill=c)
            else:d.ellipse((x-11,yy-11,x+11,yy+11),fill=c)
            text(d,x,yy+(37 if j else -33),f"{v:.2f}",38,c)
    im.save(OUT/"trend.png")
    print("left/right shade")
    for mode in ["dx0_1","shade"]:
        hits=np.zeros(2,int)
        totals=hits.copy()
        for k,entry in sim.items():
            g=records[k]["gt"]
            m=match(entry[mode][0],g,True)
            for j,t in enumerate(g):
                idx=int(t[0]+t[2]>=640)
                hits[idx]+=int(j in m.values())
                totals[idx]+=1
        print(mode,hits,totals,hits/totals)
    k="13000215"
    a,b=images(test[k])
    shade=np.uint8(b*np.linspace(.25,1,640))
    print("shade case",k,len(sim[k]["dx0_1"][0]),len(sim[k]["shade"][0]),cv.threshold(shade,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)[0])
    grid("shade",[""],["原待检图","渐变照明","全局阈值分割"],[[b,shade,binary(shade)]],470,2)
    from experiment import counts
    for sel in (True,False):
        print("overlay",sel,counts([(v["multi"],v["gt"]) for k,v in records.items() if (k=="44000020")==sel]))
    a,b=images(test["44000020"])
    pred=records["44000020"]["multi"]
    z=cv.cvtColor(b,cv.COLOR_GRAY2RGB)
    for i,box in enumerate(pred):
        cv.rectangle(z,box[:2],box[2:4],(0,145,124) if i in match(pred,records["44000020"]["gt"],True) else (210,47,21),4)
    grid("overlay",[""],["标准模板","原待检图","检测结果"],[[a,b,z]],480,2)


if __name__=="__main__":
    gallery()
    summary()
