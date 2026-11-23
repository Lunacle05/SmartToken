"""English PNG originals and two illustrative PowerPoint highlight states."""
from pathlib import Path
import runpy
import sys
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE=Path(__file__).parent
BUILD=HERE.parents[2]/'logs/english-diagrams'
BUILD=BUILD.resolve();BUILD.mkdir(parents=True,exist_ok=True)
sys.argv=[str(HERE/'build_figures.py'),str(BUILD)]
base=runpy.run_path(str(HERE/'build_figures.py'),run_name='drawing_base')
Figure=base['Figure']; BLUE=base['BLUE'];GRAY=base['GRAY']; NAVY=base['NAVY']
pdfmetrics.registerFont(TTFont('CN','C:/Windows/Fonts/arialbd.ttf'))
ACCENT='#4776D0'


def focus(f,x,y,w,h):
    f.c.setLineWidth(5);f.c.setStrokeColor(base['HexColor'](ACCENT));f.c.setDash([])
    f.c.roundRect(x,1080-y-h,w,h,14,fill=0,stroke=1)
    f.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="none" stroke="{ACCENT}" stroke-width="5"/>')


def note(f,num,title,detail,x=1220,w=630):
    f.rect(x,35,w,105,'#EDF2FE','#BCCCF0',12)
    f.rect(x+16,53,44,44,ACCENT,None,10)
    f.text(x+38,84,str(num),28,'#ffffff','middle')
    f.text(x+78,76,title,25,BLUE)
    f.text(x+78,114,detail,21,GRAY)


def architecture(marked=False):
    name='01-System-Architecture'+('-Annotated' if marked else '')
    f=Figure(name,'SmartToken | System Architecture','Conceptual view | Task planning, resource estimation, route selection and delivery')
    f.rect(70,165,1780,150,'#F5F6F4','#D5DAE8',16)
    f.text(100,202,'USER INTERFACE',23,GRAY)
    f.text(960,229,'SmartToken Workbench',34,BLUE,'middle')
    f.text(960,275,'Task & constraints   /   Compare three strategies   /   Select a route   /   View results & costs',25,GRAY,'middle')
    f.rect(70,385,1780,355,'#FFFFFF','#D5DAE8',16)
    f.text(100,425,'APPLICATION',23,GRAY)
    nodes=[(120,'01  Task Planning','LY','Capabilities / Direct & Split'),
           (550,'02  Resources & Models','LLC / YJR','Tokens / Capability / Pricing'),
           (980,'03  Route Optimization','SYH','Constraints / Top 3 per strategy'),
           (1410,'04  Workflow Delivery','SYH','Dependencies / Outputs / Costs')]
    for x,title,owner,desc in nodes:
        f.rect(x,465,340,180,'#EDF0F7',BLUE,14)
        f.text(x+170,512,title,26,BLUE,'middle');f.text(x+170,555,owner,25,BLUE,'middle')
        f.text(x+170,604,desc,20,GRAY,'middle')
    for x,lab in [(460,'Plan'),(890,'Estimates'),(1320,'Route')]:
        f.line([(x,555),(x+90,555)],True,BLUE);f.text(x+45,538,lab,19,GRAY,'middle')
    f.line([(290,315),(290,465)],True,BLUE);f.label(290,357,'Task / constraints',22)
    f.line([(1150,465),(1150,315)],True,BLUE);f.label(1150,357,'Recommendations',22)
    f.line([(1580,465),(1580,315)],True,BLUE);f.line([(1580,315),(1580,465)],True,BLUE)
    f.label(1580,357,'Selection / results',22)
    f.text(960,701,'COST: lowest total cost     /     BALANCED: highest Q / C     /     QUALITY: highest Q',24,BLUE,'middle')
    f.text(100,800,'DATA / APIs',23,GRAY)
    items=[(120,'Task & Dependency Data','Task structure / Input requirements'),
           (550,'Model & Historical Data','Capability / Pricing / Token statistics'),
           (980,'Plan & Result Snapshots','Route IDs / Steps / Cost records'),
           (1410,'Model Service Interface','Adapter / Extensible execution')]
    for x,a,b in items:
        f.rect(x,835,340,105,'#EDF0F7','#BFC7DD',10)
        f.text(x+170,875,a,24,BLUE,'middle');f.text(x+170,914,b,18,GRAY,'middle')
        f.line([(x+170,835),(x+170,740)],color=BLUE)
    f.footer('Q = historical quality reference; C = full estimated cost. Module links are expanded in the DFD.')
    if marked:
        focus(f,983,468,334,174)
        focus(f,435,670,1115,57)
        note(f,1,'Compare feasible routes','Budget + capability + context limits')
        f.rect(1298,443,40,40,ACCENT,None,10);f.text(1318,472,'1',26,'#ffffff','middle')
    f.save()


def process(f,x,y,num,title,detail):
    f.rect(x,y,270,130,'#EDF0F7',BLUE,18)
    f.line([(x,y+38),(x+270,y+38)],color=BLUE)
    f.text(x+135,y+28,num,22,BLUE,'middle')
    f.text(x+135,y+78,title,26,BLUE,'middle')
    f.text(x+135,y+110,detail,20,GRAY,'middle')


def dfd(marked=False):
    name='02-Level-1-DFD'+('-Annotated' if marked else '')
    f=Figure(name,'SmartToken | Level 1 Data Flow Diagram','Gane-Sarson notation | Named data flows; process numbers do not indicate execution order')
    f.entity(70,325,'E1','User',210,110);f.entity(70,680,'E1 (repeated)','User',210,110)
    process(f,420,310,'1.0','Plan Tasks','Capabilities / Task links')
    process(f,850,310,'2.0','Estimate Resources','Per-model estimates')
    process(f,1280,310,'3.0','Optimize Routes','Direct / Split / Objectives')
    process(f,1280,680,'4.0','Deliver Route','Dependencies / Budget')
    process(f,850,680,'5.0','Compile Results','Outputs / Cost records')
    f.store(850,165,'D1','Model Catalog & Historical References',700,62)
    f.store(1620,475,'D2','Saved Plan',250,85)
    f.entity(1660,690,'E2','Model Service',210,110)
    f.line([(280,370),(420,370)],True);f.text(350,348,'Task / limits',20,GRAY,'middle')
    f.line([(690,370),(850,370)],True);f.text(770,348,'Plan / limits',21,GRAY,'middle')
    f.line([(1120,370),(1280,370)],True);f.text(1200,348,'Estimates',22,GRAY,'middle')
    f.line([(970,227),(970,310)],True,color=BLUE);f.label(970,270,'Prices / Token references',20)
    f.line([(1415,227),(1415,310)],True,color=BLUE);f.label(1415,270,'Capability / Eligibility',20)
    f.line([(1415,440),(1415,505),(175,505),(175,680)],True)
    f.text(700,482,'Recommended routes, steps, estimated costs & quality references',22,GRAY,'middle')
    f.line([(1550,370),(1745,370),(1745,475)],True,color=BLUE);f.label(1745,430,'Plan data',22)
    f.line([(1620,520),(1585,520),(1585,650),(1415,650),(1415,680)],True,color=BLUE)
    f.label(1480,635,'Plan & price snapshot',20)
    selection=[(280,725),(340,725),(340,570),(1235,570),(1235,725),(1280,725)]
    f.line(selection,True);f.label(770,556,'Route choice (plan_id / route_id)',23)
    f.line([(1550,720),(1660,720)],True);f.text(1605,701,'Request',21,GRAY,'middle')
    f.line([(1660,780),(1550,780)],True);f.text(1605,840,'Output / Usage / Error',20,GRAY,'middle')
    f.line([(1280,760),(1120,760)],True);f.text(1200,805,'Step records',21,GRAY,'middle')
    f.line([(850,760),(280,760)],True);f.text(570,802,'Deliverables & cost records',23,GRAY,'middle')
    f.text(75,910,'KEY',23,BLUE)
    f.rect(160,880,130,55,'#F5F6F4',BLUE);f.text(310,916,'External entity',22,GRAY)
    f.rect(560,880,130,55,'#EDF0F7',BLUE,12);f.text(710,916,'Process',22,GRAY)
    f.store(930,880,'D','Data',170,55);f.text(1130,916,'Data store',22,GRAY)
    f.line([(1390,907),(1520,907)],True);f.text(1550,916,'Named data flow',22,GRAY)
    f.footer('Target logical design. E1 is repeated; D1 is read-only in scope. Model calls use an adapter boundary.')
    if marked:
        focus(f,1609,463,273,109)
        focus(f,515,522,510,43)
        note(f,2,'Match selection to its saved plan','The chosen route determines the workflow',x=1200,w=650)
        f.rect(1836,448,40,40,ACCENT,None,10);f.text(1856,477,'2',26,'#ffffff','middle')
    f.save()


architecture();dfd();architecture(True);dfd(True)
print(BUILD)
