from pathlib import Path
import csv,json,sys,tempfile,os,shutil
from docx import Document
from docx.shared import Pt,Cm,RGBColor
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as A
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT

root=Path(__file__).resolve().parent
os.chdir(root)
out=root/"results"
try:
    from insert_note import insert_note
except ModuleNotFoundError as exc:
    if exc.name != "insert_note":
        raise
    insert_note = None
title="基于图像配准与多尺度差分的PCB电路板微小缺陷自动检测系统"
target=root/(title+".docx")
doc=Document()
doc.core_properties.title=title
doc.core_properties.subject="光电图像处理课程实践报告"
doc.core_properties.author=os.getenv("PCB_AUTHOR","")
sec=doc.sections[0]
sec.page_width=Cm(21)
sec.page_height=Cm(29.7)
sec.left_margin=sec.right_margin=Cm(2.45)
sec.top_margin=Cm(2.15)
sec.bottom_margin=Cm(2.05)
sec.header_distance=sec.footer_distance=Cm(1.05)
def tag(name,**attr):
    el=OxmlElement("w:"+name)
    for k,v in attr.items():el.set(qn("w:"+k),str(v))
    return el


def sty(name,sz,indent=0,bold=False,before=0,after=0,lines=18,align=A.JUSTIFY):
    s=doc.styles[name] if name in doc.styles else doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    if name!="Normal":s.base_style=doc.styles["Normal"]
    s.font.name="Times New Roman"
    s.font.size=Pt(sz)
    s.font.bold=bold
    s.font.italic=False
    s.font.color.rgb=RGBColor(0,0,0)
    prop=s.element.get_or_add_rPr()
    f=prop.rFonts
    for k in list(f.attrib):del f.attrib[k]
    for k,v in [("ascii","Times New Roman"),("hAnsi","Times New Roman"),("cs","Times New Roman"),("eastAsia","宋体")]:
        f.set(qn("w:"+k),v)
    for el in prop.xpath("./w:spacing | ./w:kern"):prop.remove(el)
    pf=s.paragraph_format
    pf.alignment=align
    pf.space_before=Pt(before)
    pf.space_after=Pt(after)
    pf.line_spacing=Pt(lines) if lines else 1.0
    pf.first_line_indent=Pt(indent*sz)
    pf.keep_with_next=name.startswith("Heading")
    pf.widow_control=True
    p=s.element.get_or_add_pPr()
    p.find(qn("w:ind")).set(qn("w:firstLineChars"),str(indent*100))
    for el in p.xpath("./w:pBdr | ./w:tabs"):p.remove(el)
    for opt in ("autoSpaceDE","autoSpaceDN","snapToGrid"):p.append(tag(opt,val=0))
    return s


sty("Normal",10.5,2,after=4,lines=18)
sty("Heading 1",14,0,True,6,5,23,A.LEFT)
sty("Heading 2",12,2,True,6,4,21,A.LEFT)
sty("Title",17,0,True,0,5,25,A.CENTER)
sty("Credit",10.5,0,False,0,7,18,A.CENTER)
sty("Caption",10.5,0,False,4,5,16,A.CENTER)
sty("Graphic",10.5,0,False,4,0,0,A.CENTER)
sty("Cell",10.5,0,False,2,2,15,A.CENTER)
sty("Header",9,0,False,0,0,14,A.CENTER)
sty("Footer",10.5,0,False,0,0,14,A.CENTER)
sty("Footnote Text",9,0,False,0,0,13,A.LEFT)
for grid in sec._sectPr.xpath("./w:docGrid"):sec._sectPr.remove(grid)
sec.header.paragraphs[0].add_run("光电图像处理课程实践报告")
for n in ("Header","Footer"):
    p=(sec.header if n=="Header" else sec.footer).paragraphs[0]
    p.style=n


def field(p,instr,value):
    r=p.add_run()
    r._r.append(tag("fldChar",fldCharType="begin"))
    el=tag("instrText")
    el.text=instr
    r._r.append(el)
    r._r.append(tag("fldChar",fldCharType="separate"))
    p.add_run(str(value))
    p.add_run()._r.append(tag("fldChar",fldCharType="end"))


field(sec.footer.paragraphs[0],"PAGE",1)
def h(s,new=False):
    if s[0].isdigit():
        n,label=s.split("　",1)
        s="一二三四五六七八"[int(n)-1]+"、"+label
    p=doc.add_paragraph(s,"Heading 1")
    if new:p.paragraph_format.page_break_before=True
def sub(s,new=False):
    p=doc.add_paragraph(s,"Heading 2")
    if new:p.paragraph_format.page_break_before=True
def body(s,note=0):
    p=doc.add_paragraph(s,"Normal")
    if note:p.add_run(f"[[N{note}]]" if insert_note else f"[{note}]")
    return p
seq={"图":0,"表":0}
def cap(k,s):
    seq[k]+=1
    p=doc.add_paragraph(k,"Caption")
    field(p,"SEQ "+("Figure" if k=="图" else "Table")+" \\* ARABIC",seq[k])
    p.add_run("　"+s)
    p.paragraph_format.keep_with_next=k=="表"
def fig(name,s,width=15.8):
    p=doc.add_paragraph(style="Graphic")
    p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(out/(name+".png")),width=Cm(width))
    cap("图",s)
def table(s,heads,rows,widths):
    cap("表",s)
    tb=doc.add_table(rows=0,cols=len(heads))
    tb.alignment=WD_TABLE_ALIGNMENT.CENTER
    tb.autofit=False
    borders=tag("tblBorders")
    for k in ("top","left","bottom","right","insideH","insideV"):
        v=k in ("top","bottom")
        borders.append(tag(k,val="single" if v else "nil",sz=10 if v else 0,color="000000"))
    tb._tbl.tblPr.append(borders)
    for col,w in zip(tb.columns,widths):col.width=Cm(w*15.8/sum(widths))
    for j,row in enumerate([heads]+rows):
        tr=tb.add_row()
        pr=tr._tr.get_or_add_trPr()
        pr.append(tag("cantSplit"))
        if not j:pr.append(tag("tblHeader"))
        for i,(c,txt) in enumerate(zip(tr.cells,row)):
            c.width=Cm(widths[i]*15.8/sum(widths))
            p=c.paragraphs[0]
            p.style="Cell"
            p.paragraph_format.keep_with_next=j==0
            p.add_run(str(txt)).bold=j==0
            if not j:
                edge=tag("tcBorders")
                edge.append(tag("bottom",val="single",sz=5,color="000000"))
                c._tc.get_or_add_tcPr().append(edge)
    return tb


metrics={row[0]:row[2:] for row in list(csv.reader((out/"metrics.csv").open(encoding="utf-8-sig")))[1:]}
def score(k):
    a=metrics[k]
    return a[:3]+[f"{float(x):.2f}" for x in a[3:]]
cols=["判定条件","TP","FP","FN","精确率/%","召回率/%","F1/%"]
widths=[4,1.6,1.4,1.4,2.2,2.2,1.8]
classes=["断路","短路","缺口","毛刺","多余铜","针孔"]
train,test=json.loads((out/"stats.json").read_bytes())["counts"]
extra=json.loads((out/"extended.json").read_bytes())
def result(row):
    return row[:3]+[f"{x:.2f}" for x in row[3:]]
def formula(expr):
    p=doc.add_paragraph(style="Credit")
    math=OxmlElement("m:oMath")
    r=OxmlElement("m:r")
    pr=OxmlElement("m:rPr")
    normal=OxmlElement("m:nor")
    pr.append(normal)
    r.append(pr)
    font=tag("rPr")
    font.append(tag("rFonts",ascii="Times New Roman",hAnsi="Times New Roman",eastAsia="宋体"))
    font.append(tag("sz",val=22))
    r.append(font)
    t=OxmlElement("m:t")
    t.text=expr
    r.append(t)
    math.append(r)
    p._p.append(math)
doc.add_paragraph("基于图像配准与多尺度差分的\nPCB电路板微小缺陷自动检测系统","Title")
if doc.core_properties.author:
    doc.add_paragraph(doc.core_properties.author,"Credit")
h("摘　要")
body("电路板走线密集，模板偏移几个像素就会在正常边缘产生大面积差异。本系统用相位相关估计平移量，在三个邻域尺度上比较铜箔覆盖情况，再用随机森林区分背景和六类缺陷。DeepPCB测试集包含500组图像、3140处缺陷，系统正确定位并分类2919处，精确率为97.92%，召回率为92.96%，F1为95.38%。在标注框长边不超过32像素的520处缺陷中，多尺度方案比单尺度方案多检出31处。")
body("关键词　印制电路板、图像配准、多尺度差分、连通域分析、随机森林")
h("1　检测任务与实验数据")
sub("1.1　检测对象")
body("印制电路板（PCB）的断路和短路会改变线路连通关系。缺口和毛刺都出现在边缘，前者缺少铜箔，后者向外突出。多余铜和针孔常呈孤立斑点。将同一位置的模板和待检图并排比较，可以同时辨认材料增减和走线连接方式。")
fig("types","样本00041204的六类缺陷局部对照",14.6)
sub("1.2　样本来源与划分")
body("DeepPCB的图像来自线阵CCD扫描。数据集将原图裁成640×640像素的图块，完成模板匹配与二值化，并按实际缺陷形态补充人工缺陷。每组包含模板、待检图及记录矩形框和类别的标注文件。实验沿用官方训练集与测试集。",1)
table("各类缺陷的标注数量（处）",["集合",*classes,"合计"],[[label,*a[1:],sum(a)] for label,a in [("训练集",train),("测试集",test)]],[2.2,1.6,1.6,1.6,1.6,2,1.6,1.8])

sub("1.3　从生产质检要求确定检测流程",True)
body("同一版电路板反复生产时，合格板提供了走线位置、宽度和连接方式的参照。检测人员需要在密集走线中快速找到与模板不同的位置，再判断差异是否改变了导电路径。系统将任务分为位置校正、异常区域提取和类别判定三个环节，最终输出可回查的矩形框。")
body("假设一段水平走线长100像素，整条线向下平移1像素。即使宽度保持不变，原位置的上缘会少一行铜箔，新位置的下缘会多一行铜箔。直接比较两幅图会得到约200个差异像素。相比之下，一处宽4像素、长10像素的缺口只占40个像素。先校正全局位置，可以减少这类沿线分布的干扰。")
body("检测流程保留三种中间结果。配准后的模板用于检查线路能否重合，融合响应图显示差异集中在哪些位置，闭运算掩膜显示哪些像素最终连成同一块。复核时逐层回看，可以区分配准偏差、分割遗漏和分类错误。")
sub("1.4　数据核验与微小缺陷的尺度定义")
body("按官方清单读取1000组训练图像和500组测试图像，检查编号、图像尺寸和标注文件的对应关系。训练与测试编号没有交集，合计10013个标注框。每组测试图含2至13处标注，平均6.28处，其中含6处标注的图像最多，共154组。")
body("本实验用水平跨度和垂直跨度中的较大值作为标注框长边。长边不超过32像素时，缺陷框在任一方向上最多覆盖图宽的5%。以此划分微小目标组，既能按同一规则复查样本，也能将小目标召回率与全体平均值分开比较。")
table("测试集标注框长边的分布及微小目标数量",["类别","下四分位/像素","中位数/像素","上四分位/像素","微小目标/处"],
      [[c,*r] for c,r in zip(classes,[(35,40,53,83),(39,45,54,8),(33,36,40,140),(33,36,39,92),(35,39,45,58),(32,36,40,139)])],[2.1,3.6,3.1,3.6,3.2])
body("缺口和针孔合计279处，占微小目标的53.65%。短路的标注框长边中位数为45像素，只有8处进入微小目标组。短路需要跨过两段导线之间的间隙，外接矩形可能较长，真正连接两端的铜箔却很细。因此，尺寸分组与缺陷类别需要分别考察。")
sub("1.5　实验问题与对照设计")
body("实验先在训练集测量阈值对候选数量的影响，再固定候选区域比较不同特征。测试阶段用同一幅图上的同一处标注对照单尺度与多尺度结果，最后对同一批图像施加可控扰动，分别观察几何错位和照明变化造成的损失。")

h("2　配准与多尺度缺陷提取",True)
sub("2.1　以待检图为基准进行配准")
body("系统分别对模板与待检图进行大津法阈值分割，将灰度归为0和255。黑色区域对应铜箔，白色区域对应背景。模板向待检图对齐，后续输出的矩形框直接使用待检图坐标。")
body("平移会改变图像傅里叶谱的相位。系统将两幅图的频谱作共轭相乘，再按幅值归一化。对所得互功率谱作逆变换，相关峰的位置给出相对平移量。程序调用OpenCV的phaseCorrelate计算偏移和响应值，按相反方向移动模板。",2)
body("位移取整后执行平移，避免插值改变细线宽度。相关响应低于0.05或任一方向偏移超过16像素时，系统沿用原位置。平移后缺少模板的边缘用待检图对应像素填充，使边缘差分为零。500组测试图中有180组得到非零位移。")
sub("2.2　比较不同邻域的铜箔占比")
body("对同一位置分别取边长为3、7、13像素的正方形窗口。窗口内的二值均值等于白色像素占比乘以255。将模板与待检图的窗口均值相减并取绝对值，得到该尺度的响应。细线断开会在小窗口形成高响应，较宽的铜箔变化还会影响周围窗口。")
fig("steps","断路和短路从原图到候选掩膜的处理过程")
body("三个尺度的权重依次为0.48、0.32和0.20。系统只保留原二值图不同且加权响应达到105的像素。图2中，断路对应黑色走线中断，短路对应两条线路之间新增的黑色连接。绝对差能标出两者的位置，变化方向由原图补充。")
sub("2.3　去除碎片并形成候选框")
body("系统先用3×3方形结构元素做闭运算，连接缺陷内部的小间隙，再按八邻域标记连通域。面积小于12像素的碎片和长边超过140像素的区域被剔除。保留区域的外接矩形向四周各扩展9像素，裁到图像边界，保留分类所需的邻近走线。")
body("单尺度对照只采用3×3窗口，响应阈值、形态学操作和候选框扩展量保持相同。两个方案分别用各自生成的训练候选框训练分类器，检验差分尺度对完整检测流程的影响。")

sub("2.4　多尺度响应的计算与边缘抑制",True)
body("令T和I分别为已对齐的模板与待检二值图，p为中心像素，B表示对边长为k的窗口取算术平均。将两幅图在同一邻域内的均值差取绝对值，得到响应D。每个尺度都在原分辨率上计算，三个通道的同一坐标对应同一个检测位置。")
formula("D(k,p) = |B(k,T,p) − B(k,I,p)|")
formula("S(p) = 0.48D(3,p) + 0.32D(7,p) + 0.20D(13,p)")
body("先求均值再相减，邻域中方向相反的材料变化会互相抵消。先做逐像素绝对差再求均值时，所有变化都给出正贡献。前一种顺序有助于压低轻微错位造成的局部明暗交替。为保留准确边界，最终还要求中心像素在两幅二值图中取值不同。")
body("以宽1像素、穿过窗口中心的直线状差异为例。它在三个窗口中所占比例依次为三分之一、七分之一和十三分之一，加权响应约为56，低于105。若变化区扩大为居中的3×3实心方块，三个窗口分别覆盖9、9、9个变化像素，响应约为140。两个区域都含有灰度完全翻转的像素，融合后的响应却有明显差别。")
sub("2.5　响应阈值的敏感性实验")
body("在1000组训练图上将响应门限从75逐步提高至135，每次增加15。各档均使用相同的闭运算、面积过滤和外扩规则。先对候选框与标注框做一对一位置匹配，统计进入分类器的框数和保留的标注数，观察前端筛选造成的损失。")
table("训练集差分阈值与候选覆盖情况",["阈值","候选框数","已匹配标注","未匹配标注","候选召回率/%"],
      [[t,n,m,g-m,f"{100*m/g:.2f}"] for t,(n,m,g) in zip([75,90,105,120,135],extra["sweep"])],[1.8,3.2,3.4,3.4,3.5])
body("从75提高到120时，候选框减少16990个，匹配标注反而增加187处。较低的门限保留了较多边缘碎片，闭运算可能把相邻区域连成过大的矩形。提高门限能够分离部分相连区域，改善它们与标注框的重合程度。")
body("五档中，120取得最高的候选召回率。继续提高到135后，又有45处匹配损失。主实验沿用原设定105，表3比较的是分类前的候选覆盖率。若将门限改成120，训练候选的背景比例和形状都会改变，需要同步重训分类器，再用独立验证集比较联合检测效果。")

h("3　缺陷分类与系统实现",True)
sub("3.1　候选区的几何与结构特征")
body("每个候选框提取59维特征。其中11维描述掩膜面积、宽高、填充率、主轴方向和差分响应。其余48维由模板和待检图各提供24维，包括掩膜内均值、边缘占比、黑白连通块数量、主要连通块面积和不同范围的边界灰度。")
body("以短路为例，局部多出一条黑带时，判断关键在于它接触了几条原有走线。程序统计局部连通块，并比较候选区向外扩展2、5、12像素时四条边的灰度均值。两幅图的连通性和邻域分布共同描述新增铜箔与周围线路的关系。")
sub("3.2　随机森林与背景过滤")
body("多尺度方案在训练集生成22397个候选框。按交并比从高到低逐一匹配标注框，匹配成功的6636个候选框沿用缺陷类别，其余15761个标为背景。随机森林包含120棵树，最大深度为18，最小样本数设为3，随机种子为2026。各树投票后取票数最多的类别，背景框不进入结果列表。",3)
sub("3.3　检测、复核与导出")
fig("workbench","检测工作台运行截图，选中第6处断路",16)
body("样本00041204的模板向上移动3像素后，系统检出六类缺陷各一处。图3中绿色框对应的断路中心为（311，382），局部放大图显示斜向走线出现间隙。选择其他条目时，两幅局部图同步切换，便于比较走线是否连通。")
body("工作台支持切换测试样本、导入图像对、查看融合响应和闭运算掩膜。导出的CSV逐行记录样本编号、缺陷序号、类别、框的两个对角点与得票率。第6处断路得到119票，导出值为0.9917。")

sub("3.4　不同特征对定位和分类的贡献",True)
body("断路与短路都可能在绝对差图上形成一条短带。断路使原有铜箔消失，短路使原有间隙被填满，取绝对值会丢掉这个方向信息。为检验分类器依赖哪些线索，固定多尺度候选框、训练标签、树的数量和随机种子，依次使用三组特征训练模型。")
body("第一组只使用11维掩膜几何与响应特征。第二组从两个原始图块分别加入9维统计量，包括掩膜内均值、框内均值、边缘占比，以及黑白两种区域的连通块数量和最大两块面积，共29维。第三组再加入30维邻域特征，分别描述三个外扩范围内的整体均值和四边均值。")
ab=extra["features"]
table("固定候选框后的特征消融结果",["特征组合","维数","定位F1/%","正确检出","误报","漏检","联合F1/%"],
      [[label,n,f"{loc[-1]:.2f}",*joint[:3],f"{joint[-1]:.2f}"] for label,n,joint,loc in [
      ("几何与响应",11,*ab["shape"][:2]),("加入双图统计",29,*ab["both"][:2]),("加入邻域统计",59,[*metrics["multi"][:3],float(metrics["multi"][-1])],[float(metrics["multi_loc"][-1])])]],
      [3.4,1.4,2.5,2.3,1.6,1.6,2.5])
body("只保留几何与响应时，2690处预测框能够匹配位置，其中995处同时判对类别。加入双图统计后，正确检出数增加1918处，说明材料变化的方向和原有连接关系提供了主要分类信息。进一步加入邻域统计后，正确检出增加6处，误报减少21处。")
sub("3.5　同一处缺陷在工作台中的追踪过程")
fig("difference","样本00041204的融合响应视图与局部复核截图",14.3)
body("图4左侧保留配准模板，中间切换为融合响应图。点击第6个框，右侧同时显示同一坐标处的模板和待检图。模板中水平黑带连续，待检图的白色斜缝贯穿黑带。沿走线两侧检查可见，斜缝将原有线路分成两段，符合断路的几何特征。")

h("4　检测性能与尺度对比",True)
sub("4.1　评价方法")
body("把预测框和标注框的交集面积除以并集面积，得到交并比（IoU）。按DeepPCB评价条件，IoU大于0.33且类别相同记为检出。每张图内按IoU递减顺序匹配，每个框只使用一次。另设只判断位置的对照，并将联合判定阈值提高至0.50，检查定位精度。")
body("全测试集累加正确检出数TP、未匹配预测数FP和未匹配标注数FN。精确率为TP除以预测总数，召回率为TP除以标注总数，F1取两者的调和平均数。错分会同时产生一项误报和一项漏检。")
table("500组测试图的定位与分类结果",cols,[[s,*score(k)] for s,k in [
    ("单尺度定位","single_loc"),("多尺度定位","multi_loc"),("单尺度联合","single"),("多尺度联合","multi"),("多尺度联合（0.50）","multi50")]],widths)
sub("4.2　多尺度差分减少了哪些漏检")
body("单尺度生成20850个候选框，其中2991个与标注匹配。多尺度将候选框减至14458个，同时将匹配数提高到3050个。大窗口降低了薄边缘的相对响应，部分原本与走线边缘相连的差异得以分离，进入分类器的背景框减少6451个。")
body("经过分类，联合判定的正确检出数增加132处，误报增加6处。召回率提高4.20个百分点，精确率下降0.11个百分点，F1提高2.21个百分点。把IoU阈值提高到0.50后，正确检出数减少35处，说明部分预测框与标注范围存在偏差。")
fig("size","按标注框长边分组的联合检测召回率，横轴单位为像素")
body("四组依次包含520、2060、427和133处缺陷。最小一组的检出数从439处增至470处，召回率提高5.96个百分点。长边33至48像素的组别增加88处，贡献了最多的新增检出。四组的净增量分别为31、88、10和3处。")

sub("4.3　逐标注对照与检出变化",True)
body("以图像编号和标注行号确定同一处缺陷，将两种方案的匹配结果逐项对齐。两者共同检出2750处，均未正确检出184处。只有多尺度检出的有169处，只有单尺度检出的有37处。新增的169处扣除损失的37处，得到整体净增量132处。")
body("以样本00041204的断路为例，标注框左上角和右下角分别为（281，351）与（340，408），预测框为（282，356）与（340，408）。按坐标之差计算，两个框的面积分别为3363和3016平方像素。预测框位于标注框内，交并比为3016除以3363，约为0.897，两个阈值下均匹配成功。")
sub("4.4　不同图像组的差异")
body("沿用数据目录中的五位组号，对各组图像单独累加检出、误报和漏检数。图像数量从7组到146组不等，表中列出各组的样本量和净增检出数，用于追踪总体指标的主要来源。")
table("按数据目录分组比较联合检测表现",["图像组号","图像对数","标注数","单尺度F1/%","多尺度F1/%","净增检出"],
      [[key,n,b[0]+b[2],f"{a[-1]:.2f}",f"{b[-1]:.2f}",f"{b[0]-a[0]:+d}" if b[0]!=a[0] else 0] for key,(n,a,b) in extra["groups"].items()],[2.3,2.3,2.1,3.1,3.1,2.5])
body("11个图像组中有9组的F1提高，1组持平，1组下降。12300和90100两组合计多检出96处，占总净增量的72.73%。44000组两种方案各有18处误报，多尺度少检出9处。对这一组应优先检查细窄差异在大窗口平均后是否低于门限。")
sub("4.5　按图像成对重采样")
body("同一图像中的多个缺陷共享模板与成像条件。为保留这种关联，每次从500组图像中有放回抽取500组，两种方案使用相同的抽样编号。重复5000次后，多尺度相对单尺度的F1差值在第2.5和第97.5百分位分别为1.62和2.82个百分点。该区间描述当前图像集合内由样本构成变化引起的波动。")

h("5　分类型结果与误差追踪",True)
sub("5.1　不同缺陷的检出差异")
table("六类缺陷的联合检测结果",["类别",*cols[1:]],[[c,*score(f"c{i}")] for i,c in enumerate(classes,1)],[2,1.6,1.6,1.6,2.5,2.5,2])
body("针孔和多余铜的召回率分别为99.36%和98.92%。这两类缺陷常位于相对均匀的区域，材料增减方向清楚。短路的精确率达到99.06%，召回率为88.49%，在六类中最低。478处短路中有50处未能匹配到位置，另有4处被判为毛刺、1处被判为多余铜。")
body("只看位置时，2931处缺陷与预测框匹配，其中12处类别错误。其余209处没有匹配到预测框。按流程追踪，候选阶段有90处未匹配，背景过滤后定位缺额又增加119处。改进召回率需要优先检查候选筛选和背景判别。")
sub("5.2　短路漏检与缺口错分")
fig("errors","两处失败样本的局部放大图，绿色为标注框，橙色为候选框")
body("样本20085303的上、下两段黑色走线在左端已经相接，待检图中的额外铜箔又填充了弯折内部。候选框与短路标注的IoU为0.718。120棵树中有57棵判为背景，26棵判为毛刺，25棵判为短路。候选区已被提取，最终漏检发生在背景过滤环节。")
body("样本50600066的缺口沿斜线向铜箔内部延伸。连接外部白区的细颈在掩膜中消失，留下孤立亮斑。针孔得到54票，缺口得到47票。保留原图中亮区与外部背景的连通路径，可为这两类缺陷提供额外的判别依据。")

sub("5.3　混淆矩阵与错误来源",True)
body("先忽略类别，按位置匹配预测框和标注框，再把对应类别填入混淆矩阵。行表示标注，列表示预测。末列记录没有匹配预测框的标注，末行记录没有匹配标注的预测框。每一行的合计可与表1的测试集数量核对。")
cm=json.loads((out/"stats.json").read_bytes())["confusion"]
order=[1,2,3,4,5,6,0]
table("按位置匹配后的分类混淆矩阵（处）",["标注类别",*classes,"未检出"],
      [[label,*[cm[i][j] if i or j else "无" for j in order]] for i,label in zip(order,classes+["额外预测"])],[2.5,1.7,1.7,1.7,1.7,2,1.7,2])
body("由对角线求和可得2919处正确检出。六类之间有12处错分，末列共209处，末行共50处。因此联合判定产生221处漏检和62处误报。其中，断路与缺口合计有120处未匹配到位置，占全部位置漏检的57.42%。")
body("短路误判为毛刺出现4次，是最常见的类别混淆。两者都表现为新增铜箔，区别在于新增区域是否接触对侧导线。复核时可沿新增黑带的两端向外追踪，确认两端在模板里是否属于不同的线路。")
sub("5.4　得票率门限与人工复核量")
body("主流程输出所有得票最多的类别为缺陷的候选框。为估计人工复核量，另按得票率筛选已输出的预测框，并在每档门限下重新计算一对一匹配结果。")
table("增加最低得票率限制后的检测结果",["最低得票率",*cols[1:]],[[f"{100*r[0]:.0f}%",*result(r[1:])] for r in extra["levels"]],widths)
body("以50%为界，低票组有66个框，分布在51组图像中。直接删除这些框会减少28处误报，同时损失38处正确检出。实际复核可先查看这51组图像，保留其余结果。把门限提高到90%后，误报仅剩2处，但漏检增加到739处，微小缺陷筛查更适合保留低票结果供人工判读。")

h("6　模拟错位与配准效果",True)
sub("6.1　平移扰动设计")
body("用随机种子2026从测试集中无放回抽取100组图像，共628处标注。将模板分别向右平移0、2、4、8像素，左侧空白用边缘值填充。待检图和标注框保持原位。每组分别关闭和开启配准，使用同一多尺度分类器，比较各偏移量下的联合检测结果。")
fig("shift","样本12100016的模板右移8像素后，配准前后的绝对差分",14)
body("图7中，错位造成的连续亮边沿走线分布，覆盖了局部缺陷。系统估计出8像素的水平偏移，将模板向左移回后，差分图中只剩分散的局部响应。该图的预测框由20个减至8个。")
sub("6.2　配准对误报和漏检的影响")
fig("trend","配准开关对不同水平偏移量下F1的影响",14.8)
body("关闭配准时，模板偏移从0增加到8像素，F1从93.88%降至42.08%。在8像素偏移下，开启配准使误报从464处降至22处，漏检从337处降至42处。校正后的F1为94.82%，与同一批原图开启配准时的94.90%相差0.08个百分点。")
body("为分离原始残余错位的影响，将扰动后估计的位移减去原始估计值。水平偏移为2、4、8像素时，分别有88、91、90组图像的二维位移增量与施加值完全一致。其余样本的整数位移存在偏差，三个条件下的F1仍均高于94%。")

h("7　噪声与光照变化实验",True)
sub("7.1　灰度扰动与对照条件")
body("沿用平移实验的100组图像，恢复原始模板，只改变待检图。噪声实验叠加均值为0、标准差为20或50的高斯噪声，同一图像的两档强度共用一组随机数。均匀亮度变换将灰度乘以0.55后加45。渐变照明从左至右把灰度增益由0.25线性提高到1.00。所有结果截断到0至255后转为八位图像。")
table("不同成像扰动下的联合检测结果",["待检图条件",*cols[1:]],[[s,*score(k)] for s,k in [
    ("原图","dx0_1"),("噪声标准差20","noise20"),("噪声标准差50","noise50"),("均匀亮度变换","light"),("渐变照明","shade")]],widths)
body("噪声标准差为50时，正确检出数由586处降到579处。原始图像以黑白两级为主，较多受扰动像素仍落在分割阈值的同一侧。均匀亮度变换使两个灰度峰一起移动，大津法重新选取阈值后，检出数、误报数和漏检数均与原图一致。")
sub("7.2　暗侧漏检的空间分布")
fig("shade","样本13000215在模拟渐变照明下的灰度与分割结果",14.8)
body("图9的全局分割阈值为135。左侧较暗的白色间隙落到阈值以下，与相邻铜箔一起变黑，原有线路边界消失。相位相关只能补偿图像位置变化，无法恢复已经合并的边界。该图的预测框由9个降至1个。")
body("以标注框中心横坐标320为界，左半幅共399处缺陷，正确检出数从370处降至195处，召回率从92.73%降至48.87%。右半幅229处缺陷中，两次均检出216处。整组少检出的175处全部来自左半幅的净损失。改善暗侧分割应优先校正照明场，再计算局部差分。")

sub("7.3　利用列亮度估计补偿渐变照明",True)
body("渐变照明实验中，同一列像素受到相同的衰减。若这一列中存在背景白区，列内最大灰度就能近似表示该位置的白色参考值。利用这个特点，可以从待检图自身估计各列的亮度衰减，再执行全局分割。")
body("先对每列计算最大灰度，得到长度为640的白色参考曲线。为减少整列铜箔造成的局部低谷，在曲线上取宽度为15的滑动最大值，记作L。用255除以参考值获得每列的增益，分母下限设为32，避免暗区的放大倍数过高。")
formula("G(x) = 255 / max(32, L(x))")
formula("J(x,y) = min(255, I(x,y) × G(x))")
body("其中I为受扰动的待检图，J为补偿结果。计算增益只读取当前待检图，不使用模板、原始亮度曲线或缺陷标注。补偿后继续调用原检测程序，保持配准、差分和随机森林参数不变。")
fig("corrected","样本13000215经过列增益补偿后的亮度和分割结果",14.6)
sub("7.4　补偿前后的逐像素核对")
body("以原始待检图的二值结果为参照，逐像素统计分割变化。100组图像共40960000个像素，渐变照明改变了7090892个像素的归属，约占17.31%。补偿后这100组图像的二值结果全部恢复，样本13000215的检测框从1个回到9个。")
table("列增益补偿前后的联合检测结果",["输入条件",*cols[1:]],[
    ["原图",*score("dx0_1")],["原图加补偿",*result(extra["light"]["clean"][0])],
    ["渐变照明",*score("shade")],["渐变照明加补偿",*result(extra["light"]["shade"][0])]],widths)
body("本组模拟的亮度沿水平方向平缓变化，列参考值与扰动方向一致。若同一列同时出现强反光和阴影，最大灰度会偏向亮区，使暗区补偿不足。下一步可将列参考曲线扩展为二维亮度场，用不同方向的阴影检验补偿效果。")

h("8　样本复核与实践结论",True)
sub("8.1　图像附加标记造成的误报")
body("按单图误报数排序，样本44000020排在首位。该图在数据集的待检图中已经带有英文标签和矩形框，模板中没有这些内容。文字边缘和框线与走线叠加后产生新的连通块，系统在多处标记附近输出了额外的检测框。")
fig("overlay","样本44000020的原始标记与检测结果，绿色为正确检出，红色为误报",15.1)
body("该图有9处标注，系统输出23个框，其中8处判定正确，15处误报，占全测试集误报的24.19%。表12保留完整测试集成绩，并单独计算去掉这一组后的结果。精确率变化0.49个百分点，召回率变化约0.01个百分点。")
table("附加标记样本对整体结果的影响",["样本范围",*cols[1:]],[["全部500组",*score("multi")],["其余499组",2911,47,220,"98.41","92.97","95.62"]],widths)
sub("8.2　运行效率与实际使用")
times=sorted(json.loads((out/"timings_ms.json").read_bytes()).values())
body(f"实验平台为Intel Core i5-13420H，使用Python 3.12与OpenCV 4.11，单图处理时OpenCV使用一个线程。对100组已读入内存的图像依次计时，从二值化到分类输出的耗时中位数为{(times[49]+times[50])/2:.2f}毫秒，第90百分位为{.9*times[89]+.1*times[90]:.2f}毫秒。界面刷新与文件读写单独执行。")
sub("8.3　结论与改进方向")
body("系统在500组图像中有327组的全部标注都被正确定位和分类，且没有多余预测框。多尺度差分对小目标的收益最明显，长边不超过32像素的缺陷召回率由84.42%提高到90.38%。平移配准有效消除了错位产生的连续边缘，使8像素扰动下的F1恢复到94.82%。")
body("后续改进可从两个环节入手。采集端保留无文字叠加的原始图像，用均匀参考板估计照明增益。分类端对疑似短路和缺口保留更大范围的走线连通信息，优先复核背景票与缺陷票接近的候选区域。")

notes=[
    ("Tang et al., DeepPCB, README, “Dataset Description,” “Image Annotation” and “Benchmarks,” 08e98c4.",
     "DeepPCB","https://github.com/tangsanli5201/DeepPCB/tree/08e98c4db5922613fb97176eb3d6497d48260cb1"),
    ("OpenCV, Image Processing, version 4.11.0, cv::phaseCorrelate, imgproc.hpp.",
     "Image Processing","https://github.com/opencv/opencv/blob/4.11.0/modules/imgproc/include/opencv2/imgproc.hpp"),
    ("OpenCV, Machine Learning, version 4.11.0, cv::ml::RTrees::getVotes, ml.hpp.",
     "Machine Learning","https://github.com/opencv/opencv/blob/4.11.0/modules/ml/include/opencv2/ml.hpp")]
if insert_note:
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"0.docx"
        doc.save(path)
        for i,(source,link,url) in enumerate(notes,1):
            new=Path(tmp)/f"{i}.docx"
            insert_note(str(path),str(new),"footnote",f"[[N{i}]]",source,link_text=link,link_url=url)
            path=new
        shutil.copyfile(path,target)
else:
    h("参考文献")
    for i,(source,link,url) in enumerate(notes,1):
        doc.add_paragraph(f"[{i}] {source}\n{url}","Footnote Text")
    doc.save(target)
print(len(doc.tables),len(doc.inline_shapes),len(doc.paragraphs))
