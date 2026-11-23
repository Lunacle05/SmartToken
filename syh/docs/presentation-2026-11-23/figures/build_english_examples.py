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
    f=Figure(name,'SmartToken | System Architecture','Plan the task. Estimate resources. Compare routes. Organize delivery.')
    def centered(x,y,text,size,width,color=GRAY):
        actual=pdfmetrics.stringWidth(text,'CN',size)
        assert actual <= width, (text,actual,width)
        f.text(x,y,text,size,color,'middle')

    # Each text region has its own padding; connectors use dedicated gutters.
    f.rect(80,170,1760,125,'#F5F6F4','#D5DAE8',16)
    f.text(104,205,'USER INTERFACE',20,GRAY)
    centered(960,220,'SmartToken Workbench',42,1160,BLUE)
    centered(960,266,'Task & budget   /   Compare routes   /   Choose a route   /   View results',25,1480)

    f.rect(60,390,1800,420,'#FFFFFF','#D5DAE8',16)
    f.text(84,428,'CORE',23,GRAY)
    cards=[
        (80,'01','Task Planning','LY',['Identify capabilities','Prepare Direct / Split']),
        (550,'02','Resource Estimates','LLC / YJR',['Predict token usage','Check capability & price']),
        (1020,'03','Route Optimization','SYH',['Apply budget constraints','Top 3 per objective']),
        (1490,'04','Workflow Delivery','SYH',['Follow dependencies','Collect outputs & costs']),
    ]
    for x,num,title,owner,lines in cards:
        f.rect(x,460,350,220,'#EDF0F7',BLUE,16)
        f.text(x+24,492,num,21,BLUE)
        centered(x+175,535,title,32,320,BLUE)
        centered(x+175,582,lines[0],22,302)
        centered(x+175,615,lines[1],22,302)
        centered(x+175,655,owner,22,302,BLUE)
    for x,caption in [(430,'Plan'),(900,'Estimates'),(1370,'Route')]:
        f.line([(x,585),(x+120,585)],True,BLUE)
        centered(x+60,558,caption,22 if caption=='Estimates' else 24,114)

    f.line([(255,295),(255,460)],True,BLUE)
    f.label(255,353,'Task & budget',26)
    f.line([(1195,460),(1195,295)],True,BLUE)
    f.label(1195,353,'Recommendations',26)
    f.line([(1665,460),(1665,295)],True,BLUE)
    f.line([(1665,295),(1665,460)],True,BLUE)
    f.label(1665,353,'Selection / results',26)

    for x,title,detail in [(285,'COST','Lowest full cost'),(825,'BALANCED','Highest Q / C'),(1365,'QUALITY','Highest Q')]:
        f.rect(x,716,450,69,'#F5F6F4',None,10)
        centered(x+225,744,title,28,414,BLUE)
        centered(x+225,772,detail,21,414)

    f.text(84,848,'DATA',22,GRAY)
    data=[(80,'Tasks & Dependencies','Task structure / Inputs'),
          (550,'Model References','Capability / Price / Tokens'),
          (1020,'Plan Snapshots','Route IDs / Steps / Costs'),
          (1490,'Model Adapter','Model service interface')]
    for x,title,detail in data:
        f.line([(x+175,810),(x+175,870)],color=BLUE)
        f.rect(x,870,350,100,'#EDF0F7','#BFC7DD',12)
        centered(x+175,909,title,28,320,BLUE)
        centered(x+175,948,detail,21,302)
    f.footer('Q = historical quality reference. C = full estimated cost. See the DFD for detailed data flows.')
    if marked:
        focus(f,1026,466,338,208)
        focus(f,279,709,1542,82)
        note(f,1,'Compare feasible routes','Budget + capability + context limits')
        f.rect(1338,440,40,40,ACCENT,None,10)
        f.text(1358,469,'1',26,'#ffffff','middle')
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
