"""Round-two refinement: aligned stages, readable mappings and clear flow hierarchy."""
from pathlib import Path
import runpy
from reportlab.lib.utils import ImageReader
HERE=Path(__file__).parent
b=runpy.run_path(str(HERE/'build_visual_architecture.py'))
g=b['text'].__globals__;f=b['Figure']('07-Technical-Architecture-Refined','SmartToken Technical Architecture','');g['f']=f;f.text=b['draw_text']
text=b['text'];arrow=b['arrow'];node=b['node'];document=b['document'];chip=b['chip']
B=b['B'];RED=b['RED'];CYAN=b['CYAN'];GOLD=b['GOLD'];LINE=b['LINE'];MUTED=b['MUTED'];INK=b['INK']
BLUE='#EAF1FC';GREEN='#ECF6F0';AMBER='#FFF4DA';PINK='#F9EEF1';PURPLE='#8064A2'

def box(x,y,w,h,s,color=B,fill='#FFFFFF',size=24):
    f.rect(x,y,w,h,fill,color,6);text(x+w/2,y+h/2+8,s,size,color,width=w-12)

def tilevector(x,y,colors,w=15,h=27):
    for i,c in enumerate(colors):f.rect(x+i*(w+4),y,w,h,c,LINE,1)

def logo(name,x,y,w=40):
    p=(HERE/'assets/model-brands'/name).resolve();f.c.drawImage(ImageReader(str(p)),x,1080-y-w,w,w,mask='auto')
    f.svg.append(f'<image x="{x}" y="{y}" width="{w}" height="{w}" href="{p.as_posix()}"/>')

# Scientific figure sections, not a collection of UI cards.
stages=[(25,185,'','INPUT',BLUE,B),(240,420,'01','ML planning',BLUE,B),(700,455,'02','DL estimates',GREEN,'#326D55'),(1195,455,'03','Optimization',AMBER,'#8C621A'),(1675,215,'04','Delivery',PINK,'#854B65')]
for x,w,num,name,fill,color in stages:
    f.rect(x,70,w,68,fill,None,8)
    if num:text(x+30,113,num,24,color)
    text(x+w/2+(20 if num else 0),113,name,31 if w>250 else 28,color,width=w-(65 if num else 20))
    tint={BLUE:'#FCFDFF',GREEN:'#FCFEFD',AMBER:'#FFFEFA',PINK:'#FFFCFD'}[fill]
    f.rect(x,198,w,770,tint,LINE,8,dash=True)
text(25,35,'SMARTTOKEN',22,B,anchor='start')
f.line([(25,49),(1890,49)],color=LINE,width=1.5)

# Supported prompt/context input; budget and quality are control inputs.
document(69,240,89,108,B,'Task')
arrow([(160,294),(260,294)],B,4.5)
document(69,466,89,108,B,'Context')
arrow([(160,520),(225,520),(225,294)],B,2.5)
for i in range(5):f.line([(54,636+17*i),(180-(i%2)*28,636+17*i)],color=LINE,width=4)
text(115,746,'Prompt text',22,MUTED)
text(116,820,'Budget',23,B)
f.line([(53,846),(181,846)],color=B,width=3);node(103,846,'',B,7)
text(116,891,'Quality / preference',19,B,width=180)
f.line([(55,910),(180,910)],color=B,width=3);node(147,910,'',B,7)
# Upper control lane stays outside every stage body.
arrow([(48,846),(39,846),(39,179),(1415,179),(1415,204)],GOLD,2.8)
text(1010,165,'Budget, quality requirements',21,GOLD)

# ML: parallel encoders -> fused vector -> eight requirements -> split dependency DAG.
box(272,244,161,55,'TF-IDF',B,BLUE)
box(466,244,161,55,'Local E5',B,BLUE)
f.line([(260,294),(260,222),(546,222)],color=B,width=3)
arrow([(546,222),(546,244)],B,3)
arrow([(260,274),(272,274)],B,3)
tilevector(287,321,[BLUE,B,BLUE,B,BLUE,B],w=17)
tilevector(482,321,[BLUE,PURPLE,PURPLE,BLUE,PURPLE,BLUE],w=17)
f.line([(351,356),(351,380),(449,380)],color=B,width=3)
f.line([(546,356),(546,380),(449,380)],color=PURPLE,width=3)
arrow([(449,380),(449,409)],B,3.5)
box(304,415,290,49,'Per-dimension heads',B,BLUE,23)
text(449,504,'8 capability requirements',26,B,width=390)
labels=['Agent','Code','Reason','Know.','Math','Lang.','Modal','Follow']
for i,s in enumerate(labels):
    xx=253+(i%4)*100;yy=523+(i//4)*56
    f.rect(xx,yy,94,46,BLUE,None,5)
    f.rect(xx+6,yy+12,8,22,B if i in (1,4,5) else '#CBD8EE',None,1)
    text(xx+55,yy+31,s,21,B,width=78)
arrow([(449,637),(449,666)],B,3.5)
text(449,693,'Direct / Split',25,B)
node(319,752,'T1',B,21)
text(319,810,'Direct',21,B)
# A fork/join DAG: T2 and T3 are parallel; T4 depends on both.
coords=[(408,780,'T1'),(500,730,'T2'),(500,830,'T3'),(594,780,'T4')]
for x,y,s in coords:node(x,y,s,B,21)
for pts in [[(431,780),(449,780),(449,730),(477,730)],[(449,780),(449,830),(477,830)],[(523,730),(551,730),(551,780),(571,780)],[(523,830),(551,830),(551,780)]]:arrow(pts,B,2)
text(449,881,'ML splitter + rule fallback',20,MUTED,width=375)
text(449,915,'Subtask capabilities + DAG',20,MUTED,width=375)
f.line([(297,752),(268,752),(268,935),(650,935),(650,780)],color=B,width=2)
arrow([(615,780),(680,780),(680,489),(726,489)],B,4.5)
text(674,466,'Plan',22,B)

# DL resource estimates: model catalogue, predictor and two clearly distinguished outputs.
text(927,239,'DL model catalogue',26,'#326D55')
for xx,name,file in [(747,'Qwen','qwen.png'),(833,'Llama','meta.png'),(919,'DeepSeek','deepseek.png'),(1005,'Gemma','gemma.png'),(1091,'Claude','claude.png')]:
    logo(file,xx-21,263,42);text(xx,329,name,17,B,width=84)
box(797,351,260,37,'Model ID embeddings','#326D55',GREEN,21)
arrow([(927,392),(927,430),(937,430),(937,444)],'#326D55',2.5)
# Predictor shown as a compact network, fed by task/material features.
tilevector(726,463,[GREEN,B,GREEN,B,GREEN],w=13,h=25)
text(773,522,'Text',20,B)
for ia in range(3):
    for ib in range(3):f.line([(865,454+ia*35),(937,454+ib*35)],color='#ADC6B9',width=1)
for ia in range(3):f.line([(937,454+ia*35),(1010,489)],color='#ADC6B9',width=1)
for xx,ys in [(865,[454,489,524]),(937,[454,489,524]),(1010,[489])]:
    for yy in ys:node(xx,yy,'','#326D55',8)
arrow([(815,489),(851,489)],B,4)
text(939,569,'Token regressor',25,'#326D55')
text(927,597,'Planner: Qwen3-8B reference',19,MUTED,width=425)
arrow([(1021,489),(1098,489),(1098,609)],'#326D55',4)
text(927,635,'Task x model proxy quotes',25,'#326D55',width=420)
# Symbolic heatmap: no numbers or empirical color scale are asserted.
for j,s in enumerate(['m1','m2','m3']):text(843+j*105,666,s,21,'#326D55')
heat=[['#DFEDE3','#BFDAC9','#84B99C'],['#BCD7C5','#80B699','#4D9271'],['#D4E7DB','#A4CCB4','#70AB89'],['#BFDAC9','#91BFA4','#619E7F']]
for i in range(4):
    text(750,705+i*38,'T'+str(i+1),21,B)
    for j in range(3):f.rect(794+j*105,683+i*38,95,30,heat[i][j],'#FFFFFF',3)
f.line([(781,680),(781,831)],color='#326D55',width=2)
f.line([(794,844),(1099,844)],color='#326D55',width=2)
text(925,869,'Ref. tokens x routing prices',20,MUTED,width=410)
f.rect(720,886,410,56,GREEN,LINE,5)
text(925,909,'Routing catalogue',21,'#326D55')
text(925,933,'Prices, capability, historical Q',19,MUTED,width=400)
f.line([(1130,911),(1180,911),(1180,724)],color='#326D55',width=2)
arrow([(1099,724),(1180,724),(1180,300),(1260,300)],'#326D55',4.5)
text(1218,284,'C, Q',21,'#326D55')

# Optimization: constraints -> conceptual frontier -> objective-specific allocations.
text(1415,225,'Constraints',21,'#8C621A')
for x,s in [(1223,'Budget'),(1350,'Capability'),(1477,'Context')]:
    f.rect(x,238,113,37,AMBER,LINE,4);text(x+56,264,s,19,'#8C621A',width=107)
f.line([(1245,291),(1585,291),(1508,337),(1508,358),(1322,358),(1322,337),(1245,291)],color='#8C621A',width=3)
text(1415,334,'Feasible plans',23,'#8C621A')
arrow([(1415,364),(1415,395)],'#8C621A',2.5)
text(1415,430,'Cost - Quality trade-off',25,'#8C621A',width=390)
# Abstract concave frontier, drawn without numeric scales or measured axes.
arrow([(1260,651),(1590,651)],INK,2)
arrow([(1260,651),(1260,462)],INK,2)
text(1592,681,'Cost',19,INK)
text(1254,454,'Q',21,INK)
frontier=[(1284,622),(1311,586),(1342,556),(1380,530),(1426,510),(1484,493),(1565,479)]
f.line(frontier,color='#AD9764',width=3)
points=[(1284,622,'COST',RED),(1380,530,'BAL.',B),(1565,479,'QUALITY',CYAN)]
for x,y,s,c in points:
    node(x,y,'',c,8)
    text(x-87 if s=='QUALITY' else x+8,y-15,s,17,c,anchor='start')
text(1415,696,'Conceptual frontier',20,MUTED)
text(1420,737,'Rank up to 3 routes per strategy',25,'#8C621A',width=435)
# Tasks map to models, selected separately for each objective.
for i,(s,c) in enumerate([('COST',RED),('BAL.',B),('QUALITY',CYAN)]):
    yy=774+i*68
    text(1253,yy+17,s,20,c)
    for j in range(4):
        xx=1340+j*84
        node(xx,yy,'T'+str(j+1),c,17)
        arrow([(xx,yy+19),(xx,yy+25)],c,2)
        text(xx,yy+46,'m'+str((i+j)%3+1),22,c)
arrow([(1650,918),(1663,918),(1663,301),(1754,301)],CYAN,4.5)
text(1711,279,'Routes',21,CYAN)

# Delivery: user choice gates the selected allocation and saved report.
text(1782,250,'User choice',24,'#854B65',width=200)
f.rect(1758,277,48,48,'#FFFFFF','#854B65',4)
f.line([(1768,301),(1779,313),(1799,286)],color='#854B65',width=3)
arrow([(1782,335),(1782,385)],'#854B65',4)
text(1782,418,'Selected plan',24,'#854B65',width=205)
for x,y,s,m in [(1708,486,'T1','m1'),(1782,440,'T2','m2'),(1782,532,'T3','m3'),(1855,486,'T4','m1')]:
    node(x,y,s,B,17);text(x,y+35,m,18,B)
arrow([(1728,486),(1745,486),(1745,440),(1762,440)],B,2)
arrow([(1745,486),(1745,532),(1762,532)],B,2)
arrow([(1802,440),(1820,440),(1820,486),(1835,486)],B,2)
f.line([(1802,532),(1820,532),(1820,486)],color=B,width=2)
arrow([(1855,526),(1855,612),(1782,612),(1782,649)],'#854B65',4)
# Snapshot and report are visibly different artefacts.
f.rect(1736,669,92,72,PINK,'#854B65',8)
for yy in [686,703,720]:f.line([(1748,yy),(1815,yy)],color='#854B65',width=2)
text(1782,782,'Snapshot',22,'#854B65')
arrow([(1782,792),(1782,819)],'#854B65',2)
document(1742,829,80,80,B,'DOC')
text(1782,941,'Plan + estimates',21,B,width=204)
# Return loop represents review and revision, not automatic training or execution.
arrow([(1890,900),(1902,900),(1902,1014),(116,1014),(116,971)],GOLD,2.8)
text(1032,1000,'USER REVIEW: compare routes, choose, inspect report',21,GOLD)
f.line([(25,1035),(1890,1035)],color=LINE,width=1)
text(25,1063,'Schematic heatmap, frontier and allocations; not measured results. Q: historical quality reference. Fees and tokens are estimates.',18,MUTED,anchor='start')
f.save()
print('Technical architecture vector source saved.')
