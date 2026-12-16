# PCB电路板微小缺陷自动检测系统

系统对标准模板和待检图进行相位相关配准，在3×3、7×7和13×13三个尺度上提取差异区域，再用随机森林识别断路、短路、缺口、毛刺、多余铜和针孔。工作台支持逐框复核、切换差分图和导出CSV。

## 首次运行

在Windows上安装64位Python 3.12，进入仓库目录并在PowerShell中依次执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare.py
.\.venv\Scripts\python.exe experiment.py
.\.venv\Scripts\python.exe server.py --open
```

`prepare.py`下载并校验DeepPCB。`experiment.py`训练模型并评估500组测试图，完成后会生成`results/multi.xml`。数据集、模型、截图和Word文档均在本地生成。后续启动可以直接双击`启动检测系统.cmd`。浏览器没有自动打开时，请访问[本机工作台](http://127.0.0.1:8793/)。

## 测试结果

使用DeepPCB官方测试集的3140处标注，采用类别一致且IoU大于0.33的一对一匹配。

| 方法 | 正确检出 | 误报 | 漏检 | 精确率 | 召回率 | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 单尺度 | 2787 | 56 | 353 | 98.03% | 88.76% | 93.16% |
| 多尺度 | 2919 | 62 | 221 | 97.92% | 92.96% | 95.38% |

## 打开检测工作台

双击`启动检测系统.cmd`，浏览器打开本机工作台。端口为8793，默认样本00041204含六类缺陷。工作台可以切换500组测试样本，或导入两张640×640像素的模板图和待检图。点击检测框或结果行可复核局部差异。CSV坐标以待检图左上角为原点，按横坐标、纵坐标排列。得票率是所选类别在120棵树中获得的票数比例。

手动启动时可在本目录运行`python server.py --open`。关闭启动窗口或按Ctrl+C停止该窗口启动的服务。服务只监听本机回环地址。

## 数据与复现

数据来自[DeepPCB官方仓库](https://github.com/tangsanli5201/DeepPCB/tree/08e98c4db5922613fb97176eb3d6497d48260cb1)，仅用于研究。`tree.json`为对应提交的Git清单。`data/README.md`和`data/LICENSE`保留原说明。用`python prepare.py --files`可按Git对象哈希核对4505个文件并补齐缺失项。图像索引只使用`trainval.txt`与`test.txt`给出的1500组，仓库中未列入两份清单的单张模板90100034不参加计算。

实验使用64位Python 3.12.16、OpenCV 4.11.0和NumPy 2.3.5。下文中的`python`指安装了项目依赖的解释器。使用上述虚拟环境时可直接替换为`.\.venv\Scripts\python.exe`。

1. `python experiment.py`分别训练单尺度、多尺度随机森林，测试500组图，再用固定种子2026抽取100组做平移、噪声和亮度实验。重新训练后重启工作台加载新模型。
2. `python figures.py`生成局部对照图、召回率及配准曲线，输出误差样本票数、不同尺度检出数和照明分区统计。图中文字依赖Windows宋体和Times New Roman。
3. `python extended.py`在原实验基础上运行训练集阈值扫描、特征消融、图像组对比、成对重采样、得票率分析和列增益补偿实验。补充实验保留原有模型和官方数据划分。
4. 保持工作台运行，安装Node.js和Edge后，在仓库目录另开终端执行`npm install --no-save --package-lock=false playwright`，再执行`node check.cjs`。脚本核对工作台与批量评估的结果，生成截图及样本CSV。
5. 完成上述步骤后，运行`python report.py`生成Word报告。作者默认留空，可通过环境变量`PCB_AUTHOR`设置。脚本默认生成文末参考文献，若环境提供兼容的`insert_note`模块则可生成脚注。报告正文包含原实验的固定数值，重新训练后需核对文字与新结果。已安装Microsoft Word时，可运行`.\proof.ps1`检查分页。

前端图标的许可声明见[Lucide-LICENSE.txt](Lucide-LICENSE.txt)。

## 实验记录

| 文件 | 内容 |
| --- | --- |
| `pcb.py` | 配准、差分、候选框提取、特征、随机森林和一对一匹配 |
| `results/metrics.csv` | 各项实验的TP、FP、FN、精确率、召回率和F1 |
| `results/detections.json` | 每张测试图的标注、配准估计、单尺度和多尺度预测 |
| `results/simulation.json` | 100组扰动样本及预测，dx后为水平位移，末位1表示开启配准 |
| `results/stats.json` | 类别分布和仅按位置匹配的混淆矩阵，行是真值，列是预测，0为未匹配 |
| `results/timings_ms.json` | 单图计算时间，单位为毫秒 |
| `results/single.xml`、`results/multi.xml` | 两个已训练的OpenCV模型 |
| `results/00041204.csv` | 工作台导出示例 |
| `results/extended.json` | 扩写版各项补充实验的汇总指标 |
| `results/corrected.json` | 100组光照补偿前后的二值像素差异计数与补偿后的预测框 |
| `results/corrected.png` | 样本13000215的列增益补偿局部实验图 |

检测框格式为`[x1,y1,x2,y2,类别,得票率]`。类别1至6依次为断路、短路、缺口、毛刺、多余铜和针孔。`shift`记录模板相对待检图的估计偏移，工作台显示反向校正量。联合检测采用同类且IoU大于0.33的一对一匹配。测试样本44000020自带文字和框线，主结果保留此样本，报告第8节列出单独复核结果。
