"""Illustrated architecture using editable vector primitives, no raster assets."""
from pathlib import Path
import runpy
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from html import escape

HERE=Path(__file__).parent
base=runpy.run_path(str(HERE/'build_english_examples.py'))
Figure=base['Figure']; B=base['BLUE']; RED=base['FLOW_RED']; CYAN=base['FLOW_CYAN']; GOLD=base['FLOW_GOLD']
INK='#191919'; LIGHT='#EDF2FA'; LINE='#CBD5E8'; MUTED='#5E6C85'
f=Figure('03-Visual-Architecture','SmartToken System Architecture','')
pdfmetrics.registerFont(TTFont('VisualArial','C:/Windows/Fonts/arialbd.ttf'))
def draw_text(x,y,s,size=25,color=B,anchor='start'):
    f.c.setFillColor(HexColor(color));f.c.setFont('VisualArial',size)
    {'start':f.c.drawString,'middle':f.c.drawCentredString,'end':f.c.drawRightString}[anchor](x,1080-y,s)
    f.svg.append(f'<text x="{x}" y="{y}" font-family="Arial" font-weight="700" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>')
f.text=draw_text

def text(x,y,s,size=24,color=INK,width=None,anchor='middle'):
    if width is not None:
        assert pdfmetrics.stringWidth(s,'VisualArial',size)<=width, (s,size,width)
    f.text(x,y,s,size,color,anchor)

def arrow(points,color=B,width=3):
    f.line(points,True,color,width=width)

def node(x,y,label='',color=B,r=21):
    f.rect(x-r,y-r,2*r,2*r,'#FFFFFF',color,r)
    if label:text(x,y+7,label,20,color,width=2*r-4)

def document(x,y,w=60,h=74,color=B,kind=''):
    f.rect(x,y,w,h,'#FFFFFF',color,6)
    if kind:text(x+w/2,y+25,kind,20,color,width=w-8)
    for n,scale in enumerate([.66,.78,.49]):
        f.line([(x+10,y+h-32+10*n),(x+10+(w-20)*scale,y+h-32+10*n)],color=color,width=2)

def chip(x,y,w=68,h=48,color=B,label=''):
    f.rect(x,y,w,h,'#FFFFFF',color,7)
    for d in [12,24,36]:
        if d<h:
            f.line([(x-6,y+d),(x,y+d)],color=color,width=2)
            f.line([(x+w,y+d),(x+w+6,y+d)],color=color,width=2)
    if label:text(x+w/2,y+h/2+7,label,21,color,width=w-8)

def label(x,y,s,color):
    w=pdfmetrics.stringWidth(s,'VisualArial',23)+18
    f.rect(x-w/2,y-24,w,33,'#FFFFFF',None)
    text(x,y,s,23,color)

# USER: four numbered actions with small, concrete vector icons.
text(50,48,'USER',25,B,anchor='start')
f.rect(50,68,1830,140,'#F5F7FB',LINE,18)
for x,num,title in [(50,'1','Task and budget'),(520,'2','Compare routes'),(990,'3','Choose a route'),(1460,'4','View results')]:
    f.rect(x+18,89,38,38,B,None,19)
    text(x+37,116,num,23,'#FFFFFF')
    text(x+230,130,title,31,B,width=330)
    if num=='1':
        document(x+160,151,35,40,B)
        text(x+280,181,'Task + files',21,MUTED)
    elif num=='2':
        for k in range(3):
            f.line([(x+125,158+13*k),(x+160,158+13*k),(x+175,151+13*k)],color=B,width=2)
        text(x+270,181,'Three strategies',21,MUTED)
    elif num=='3':
        f.rect(x+125,153,30,30,'#FFFFFF',B,5)
        f.line([(x+131,169),(x+139,177),(x+151,159)],color=B,width=3)
        text(x+265,181,'Any ranked route',21,MUTED)
    else:
        for k,h in enumerate([13,25,36]):f.rect(x+130+14*k,190-h,9,h,B,None,2)
        text(x+275,181,'Outputs + costs',21,MUTED)
for x in [470,940,1410]:arrow([(x,127),(x+40,127)],B,3)

text(50,330,'CORE',25,B,anchor='start')
for x,num,title in [(50,'01','Task Planning'),(520,'02','Resource Estimates'),(990,'03','Route Optimization'),(1460,'04','Workflow Delivery')]:
    f.rect(x,365,420,535,'#FFFFFF',LINE,18)
    f.rect(x+1,366,418,72,LIGHT,None,16)
    f.rect(x+16,382,42,42,B,None,21)
    text(x+37,410,num,21,'#FFFFFF')
    text(x+240,413,title,30,B,width=340)

# 01: capability chips and two visibly different plan structures.
x=50
text(x+210,478,'Capability tags',25,B)
for dx,name in [(20,'Code'),(150,'Math'),(280,'Language')]:
    f.rect(x+dx,494,120,42,LIGHT,None,10)
    text(x+dx+60,523,name,22,B,width=114)
f.rect(x+18,568,384,107,'#F6F8FC',None,12)
text(x+75,600,'DIRECT',23,B,width=120)
document(x+35,615,32,38,B)
arrow([(x+78,635),(x+146,635)],B,2.5)
chip(x+160,600,80,54,B,'M')
text(x+318,635,'One model',23,B,width=150)
f.rect(x+18,700,384,171,'#F6F8FC',None,12)
text(x+75,733,'SPLIT',23,B)
for cx,cy,name in [(x+75,794,'T1'),(x+205,762,'T2'),(x+330,810,'T3')]:
    node(cx,cy,name,B,25)
arrow([(x+101,794),(x+135,794),(x+135,762),(x+179,762)],B,2.5)
arrow([(x+231,762),(x+268,762),(x+268,810),(x+304,810)],B,2.5)
text(x+210,854,'Steps with dependencies',22,MUTED,width=360)

# 02: named candidate pool and model-aware neural predictor.
x=520
f.rect(x+16,454,388,218,'#F6F8FC',LINE,12)
text(x+210,484,'Candidate model pool',25,B,width=360)
models=[(30,501,'Llama'),(152,501,'Qwen'),(274,501,'DeepSeek'),(91,582,'Hermes'),(213,582,'Gemma')]
model_colors={'Llama':'#4066A8','Qwen':'#8064A2','DeepSeek':CYAN,'Hermes':RED,'Gemma':'#77933C'}
for dx,dy,name in models:
    f.rect(x+dx,dy,112,69,'#FFFFFF',LINE,10)
    chip(x+dx+41,dy+9,30,23,model_colors[name],name[0])
    text(x+dx+56,dy+57,name,18.5,model_colors[name],width=108)
arrow([(x+210,676),(x+210,705)],B,2.5)
f.rect(x+16,710,388,103,LIGHT,None,12)
text(x+210,739,'Model-aware MLP',25,B,width=350)
for a in range(3):
    for b in range(3):f.line([(x+75,759+a*17),(x+155,759+b*17)],color='#AEBEDD',width=1)
for a in range(3):f.line([(x+155,759+a*17),(x+225,776)],color='#AEBEDD',width=1)
for xx,ys in [(x+75,[759,776,793]),(x+155,[759,776,793]),(x+225,[776])]:
    for yy in ys:node(xx,yy,'',B,6)
text(x+310,784,'Predict',23,B,width=110)
arrow([(x+210,817),(x+210,836)],B,2.5)
for dx,name,symbol in [(20,'Tokens','T'),(222,'Total cost','$')]:
    f.rect(x+dx,842,178,43,'#F6F8FC',LINE,9)
    text(x+dx+23,872,symbol,25,B)
    text(x+dx+107,871,name,22,B,width=126)

# 03: filtering plus three sets of ranked route schematics (no measured scores).
x=990
text(x+210,478,'Feasibility checks',25,B)
for dx,title in [(18,'Budget'),(148,'Capability'),(278,'Context')]:
    f.rect(x+dx,493,124,40,LIGHT,None,9)
    text(x+dx+62,521,title,21.5,B,width=116)
text(x+210,572,'Top 3 per strategy',25,B)
for y,title,color in [(590,'COST',RED),(684,'BALANCED',B),(778,'QUALITY',CYAN)]:
    f.rect(x+18,y,384,83,'#F7F9FC',LINE,11)
    text(x+99,y+34,title,22,color,width=154)
    detail={'COST':'min cost','BALANCED':'max Q per dollar','QUALITY':'max Q'}[title]
    text(x+99,y+63,detail,17,color,width=160)
    for rank,dy in enumerate([16,39,62],1):
        text(x+206,y+dy+6,str(rank),18,color)
        for nn in range(3):node(x+240+50*nn,y+dy,'',color,5)
        f.line([(x+245,y+dy),(x+285,y+dy)],color=color,width=2)
        f.line([(x+295,y+dy),(x+335,y+dy)],color=color,width=2)

# 04: selected route -> ordered model steps -> visible output artefacts.
x=1460
text(x+210,478,'Selected workflow',25,B)
for cx,name in [(x+77,'T1'),(x+210,'T2'),(x+343,'T3')]:
    node(cx,531,name,CYAN,25)
arrow([(x+103,531),(x+184,531)],CYAN,3)
arrow([(x+236,531),(x+317,531)],CYAN,3)
for cx in [x+77,x+210,x+343]:
    f.line([(cx,559),(cx,579)],color=CYAN,width=2)
    chip(cx-27,584,54,43,CYAN,'M')
text(x+210,668,'Model adapter',24,CYAN)
arrow([(x+210,678),(x+210,718)],GOLD,3)
for dx,name,kind in [(23,'Output','DOC'),(222,'Cost record','$')]:
    f.rect(x+dx,734,175,139,'#F6F8FC',LINE,12)
    document(x+dx+56,749,64,66,GOLD,kind)
    text(x+dx+88,852,name,23,B,width=166)

# Inter-module flows and explicit user selection.
for start,end,name,color in [(470,520,'Plan',RED),(940,990,'Estimates',RED),(1410,1460,'Route',CYAN)]:
    arrow([(start,640),(end,640)],color,4)
arrow([(260,208),(260,365)],RED,4)
label(260,286,'Task and budget',RED)
arrow([(1200,365),(1200,208)],RED,4)
label(1200,286,'Recommendations',RED)
arrow([(1670,208),(1670,365)],GOLD,4)
arrow([(1670,365),(1670,208)],GOLD,4)
label(1670,286,'Selection and results',GOLD)

# DATA: retained as support services, separated from the main computation.
text(50,948,'DATA',25,B,anchor='start')
for x,title,detail in [(50,'Task Dependencies','Inputs and task links'),(520,'Model References','Capability, price, tokens'),(990,'Plan Snapshots','Route IDs and records'),(1460,'Model Adapter','Model service interface')]:
    f.line([(x+210,900),(x+210,964)],color=LINE,width=2)
    f.rect(x,967,420,76,LIGHT,LINE,12)
    f.rect(x+17,987,35,35,'#FFFFFF',B,7)
    for yy in [996,1006,1016]:f.line([(x+25,yy),(x+44,yy)],color=B,width=2)
    text(x+239,997,title,26,B,width=350)
    text(x+239,1025,detail,21,MUTED,width=350)
text(52,1070,'Q: historical quality reference. Cost and token usage are estimates. Route diagrams are schematic.',19,MUTED,anchor='start')
f.save()
print(base['BUILD']/'03-Visual-Architecture.pdf')
