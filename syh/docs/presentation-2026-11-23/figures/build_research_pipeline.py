"""Conference-style Input -> ML -> DL -> Optimization research pipeline."""
from pathlib import Path
import runpy
HERE=Path(__file__).parent
b=runpy.run_path(str(HERE/'build_visual_architecture.py'))
g=b['text'].__globals__
f=b['Figure']('04-Research-Pipeline','SmartToken Research Pipeline','')
g['f']=f;f.text=b['draw_text']
text=b['text'];arrow=b['arrow'];node=b['node'];document=b['document'];chip=b['chip']
B=b['B'];RED=b['RED'];CYAN=b['CYAN'];GOLD=b['GOLD'];LINE=b['LINE'];LIGHT=b['LIGHT'];MUTED=b['MUTED']
PURPLE='#8064A2';GREEN='#77933C'

def block(x,y,w,h,s,color=B,size=25,fill='#F5F8FD'):
    f.rect(x,y,w,h,fill,color,9);text(x+w/2,y+h/2+8,s,size,color,width=w-12)

def vector(x,y,colors,w=19,h=32,gap=4):
    for i,color in enumerate(colors):f.rect(x+i*(w+gap),y,w,h,color,LINE,2)

def path(x,y,color=B,scale=1):
    for i in range(3):node(x+i*44*scale,y,'',color,5*scale)
    for i in range(2):f.line([(x+5*scale+i*44*scale,y),(x+39*scale+i*44*scale,y)],color=color,width=2)

# Four research stages; no UI/workflow/data-layer framing.
for x,w,title,subtitle,color in [(30,230,'Input','Task and material',B),(310,450,'ML','Task understanding',B),(810,640,'DL','Model-aware prediction',PURPLE),(1500,390,'Optimization','Constrained search',CYAN)]:
    f.rect(x,65,w,90,'#EDF2FA',None,12)
    text(x+w/2,106,title,36,color,width=w-20)
    text(x+w/2,138,subtitle,23,MUTED,width=w-18)
for x in [285,785,1475]:f.line([(x,185),(x,925)],color=LINE,dash=True,width=2)

# Input: task, files and local parsing; material is a separate lower data path.
document(101,220,88,105,B,'Task')
f.line([(111,275),(175,275)],color=B,width=2)
for x,y,kind,color in [(55,433,'PDF',RED),(103,453,'CSV',GREEN),(150,433,'DOC',CYAN)]:document(x,y,63,85,color,kind)
text(145,558,'Files',25,B)
arrow([(145,580),(145,640)],B,3)
block(47,654,196,66,'Local parsing',B,24)
for i in range(4):f.line([(70,763+i*16),(223-(i%2)*35,763+i*16)],color=LINE,width=4)
text(145,850,'Extracted text',23,MUTED,width=220)
f.line([(200,270),(300,270),(300,190),(643,190)],color=B,width=3)
arrow([(300,250),(335,250)],B,3)
arrow([(643,190),(643,215)],B,3)

# ML: parallel feature encoders, fusion, eight binary heads and structured plan.
block(335,215,181,64,'TF-IDF',B)
block(551,215,184,64,'MiniLM',B)
vector(353,300,[LIGHT,B,LIGHT,B,LIGHT,B],w=18,h=30)
vector(569,300,[LIGHT,PURPLE,PURPLE,LIGHT,PURPLE,LIGHT],w=18,h=30)
arrow([(425,338),(425,365),(535,365),(535,390)],B,2.5)
arrow([(643,338),(643,365),(535,365)],PURPLE,2.5)
block(403,396,264,57,'Feature fusion',B,25)
arrow([(535,460),(535,485)],B,3)
text(535,515,'8 binary heads',27,B)
labels=['Agent','Code','Reason','Know.','Math','Lang.','Modal','Follow']
for i,name in enumerate(labels):
    xx=332+(i%4)*103;yy=535+(i//4)*64
    f.rect(xx,yy,93,48,LIGHT,LINE,7)
    f.rect(xx+8,yy+12,12,24,B if i in (1,4,5) else '#DDE5F4',None,2)
    text(xx+56,yy+32,name,18.5,B,width=69)
arrow([(535,658),(535,690)],B,3)
text(535,722,'Task plan',27,B)
f.rect(333,746,161,145,'#F5F8FD',LINE,10)
f.rect(517,746,218,145,'#F5F8FD',LINE,10)
text(413,778,'Direct',24,B)
chip(383,807,60,48,B,'M')
text(626,778,'Split',24,B)
for xx,yy,name in [(553,835,'T1'),(626,805,'T2'),(701,849,'T3')]:node(xx,yy,name,B,19)
arrow([(574,835),(590,835),(590,805),(605,805)],B,2)
arrow([(647,805),(666,805),(666,849),(680,849)],B,2)
arrow([(736,820),(770,820),(770,494),(850,494)],B,4)

# DL: candidate pool -> model identity, separate text/structure -> shared MLP.
text(1130,204,'Candidate model pool',28,PURPLE)
models=[('Llama','L','#4066A8'),('Qwen','Q',PURPLE),('DeepSeek','D',CYAN),('Hermes','H',RED),('Gemma','G',GREEN)]
for i,(name,symbol,color) in enumerate(models):
    xx=832+i*119
    f.rect(xx,227,110,86,'#FFFFFF',LINE,10)
    chip(xx+35,239,40,28,color,symbol)
    text(xx+55,298,name,18.5,color,width=106)
    f.line([(xx+55,317),(xx+55,343)],color=color,width=2)
f.line([(887,343),(1363,343)],color=PURPLE,width=2)
arrow([(1130,343),(1130,369)],PURPLE,3)
block(1000,376,260,49,'Model embedding',PURPLE,23)
arrow([(1130,428),(1130,499)],PURPLE,3)
block(850,467,145,55,'Text',B,24)
vector(866,532,[B,LIGHT,PURPLE,LIGHT,B],w=18,h=24)
block(850,590,145,55,'Structure',B,22)
vector(866,655,[LIGHT,B,LIGHT,B,LIGHT],w=18,h=24)
text(1129,646,'Shared MLP',25,PURPLE)
for ia in range(3):
    for ib in range(3):f.line([(1050,514+ia*40),(1130,514+ib*40)],color='#B9AFD2',width=1.4)
for ia in range(3):f.line([(1130,514+ia*40),(1203,554)],color='#B9AFD2',width=1.4)
for xx,ys in [(1050,[514,554,594]),(1130,[514,554,594]),(1203,[554])]:
    for yy in ys:node(xx,yy,'',PURPLE,9)
arrow([(996,500),(1015,500),(1015,554),(1035,554)],B,2)
arrow([(996,620),(1015,620),(1015,554)],B,2)
text(1329,457,'Per model',23,PURPLE)
for i,(_,symbol,color) in enumerate(models):
    yy=482+i*43
    f.line([(1215,554),(1277,yy)],color='#C8C0D9',width=1.5)
    block(1280,yy-15,99,31,symbol,color,21,'#FFFFFF')
    f.line([(1380,yy),(1413,yy)],color=color,width=2)
f.line([(1413,482),(1413,691),(1130,691)],color=PURPLE,width=2)
arrow([(1130,691),(1130,729)],PURPLE,3)
text(1130,760,'Task x model: output tokens',26,PURPLE,width=600)
for j,(_,symbol,color) in enumerate(models):text(989+j*83,794,symbol,22,color)
for i in range(3):
    text(883,836+i*37,'T'+str(i+1),22,B)
    for j,(_,symbol,color) in enumerate(models):
        xx=952+j*83;yy=810+i*37
        f.rect(xx,yy,73,30,'#F2F4FA',LINE,3)
        text(xx+36,yy+22,'T',19,color)
arrow([(1440,856),(1484,856),(1484,472),(1570,472)],PURPLE,3)

# Optimization: token estimates + reference pricing/quality -> constraints -> routes.
text(1695,204,'Model references',27,CYAN)
f.rect(1530,226,330,91,'#F3F8FA',LINE,10)
for dx,title,symbol in [(0,'Price','$'),(165,'Historical Q','Q')]:
    node(1577+dx,259,symbol,CYAN,20)
    text(1619+dx,299,title,21,CYAN,width=155)
arrow([(1695,326),(1695,350)],CYAN,3)
block(1530,359,330,53,'Budget + capability',CYAN,24)
text(1695,442,'Context limits',23,CYAN)
# Funnel is schematic filtering, not measured data.
f.line([(1550,458),(1840,458),(1765,513),(1765,539),(1625,539),(1625,513),(1550,458)],color=CYAN,width=3)
text(1695,500,'Full cost',23,CYAN)
arrow([(1695,541),(1695,577)],CYAN,3)
text(1695,612,'Direct vs Split',27,CYAN)
for i,(name,detail,color) in enumerate([('COST','min C',RED),('BALANCED','max Q per dollar',B),('QUALITY','max Q',CYAN)]):
    yy=644+i*88
    f.rect(1522,yy,348,76,'#F7F9FC',LINE,10)
    text(1618,yy+30,name,21,color,width=180)
    text(1618,yy+57,detail,16,color,width=180)
    for row in range(3):path(1742,yy+17+21*row,color,.8)
text(1695,948,'Top 3 per strategy',24,CYAN)

# Attachment content feeds DL separately from instruction-driven ML.
arrow([(145,865),(145,992),(822,992),(822,513),(850,513)],B,2.5)
arrow([(922,561),(922,585)],B,2)
text(485,980,'Extracted material',23,MUTED)
text(36,1055,'Schematic: 8 ML capabilities; model-aware DL token estimates; cost derived from prices; Q from historical references.',20,MUTED,anchor='start')
f.save()
print(b['base']['BUILD']/'04-Research-Pipeline.pdf')
