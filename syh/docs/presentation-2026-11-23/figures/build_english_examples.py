"""English PNG originals and two illustrative PowerPoint highlight states."""
from pathlib import Path
import runpy
import sys
import math
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

HERE=Path(__file__).parent
BUILD=HERE.parents[2]/'logs/english-diagrams'
BUILD=BUILD.resolve();BUILD.mkdir(parents=True,exist_ok=True)
sys.argv=[str(HERE/'build_figures.py'),str(BUILD)]
base=runpy.run_path(str(HERE/'build_figures.py'),run_name='drawing_base')
DrawingBase=base['Figure']; BLUE=base['BLUE'];GRAY=base['GRAY']; NAVY=base['NAVY']
pdfmetrics.registerFont(TTFont('CN','C:/Windows/Fonts/arialbd.ttf'))
ACCENT='#4776D0'
FLOW_RED='#C0504D'
FLOW_CYAN='#31859B'
FLOW_GOLD='#E46C0A'


class Figure(DrawingBase):
    def __init__(self,name,title,subtitle):
        super().__init__(name,'','')
        self.c.setTitle(title)
    def line(self,pts,arrow=False,color=BLUE,dash=False,width=2.5):
        c=self.c;c.setStrokeColor(base['HexColor'](color));c.setLineWidth(width);c.setDash([9,6] if dash else [])
        p=c.beginPath();p.moveTo(pts[0][0],1080-pts[0][1])
        for x,y in pts[1:]:p.lineTo(x,1080-y)
        c.drawPath(p)
        self.svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in pts)+f'" fill="none" stroke="{color}" stroke-width="{width}"/>')
        if arrow:
            (a,b),(x,y)=pts[-2:];ang=math.atan2(y-b,x-a);length=15 if width>3 else 13
            ends=[(x-length*math.cos(ang-d),y-length*math.sin(ang-d)) for d in (.42,-.42)]
            self.line([ends[0],(x,y),ends[1]],color=color,width=width)
    def store(self,x,y,id,title,w=360,h=70):
        self.line([(x+w,y),(x,y),(x,y+h),(x+w,y+h)],color=BLUE)
        self.line([(x+58,y),(x+58,y+h)],color=BLUE)
        self.text(x+29,y+h/2+9,id,25,BLUE,'middle')
        self.text(x+75,y+h/2+9,title,26,BLUE)
    def footer(self,text):
        self.line([(70,1005),(1850,1005)],color='#D5DAE8')
        self.text(72,1043,text,18.5,GRAY)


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
    f.text(84,153,'USER',23,GRAY)
    for x,label in [(255,'Task and budget'),(725,'Compare routes'),(1195,'Choose a route'),(1665,'View results')]:
        centered(x,245,label,36,340,BLUE)
    for x in (450,920,1390):
        f.line([(x,232),(x+80,232)],True,BLUE)

    f.rect(60,390,1800,420,'#FFFFFF','#D5DAE8',16)
    f.text(84,428,'CORE',23,GRAY)
    cards=[
        (80,'01','Task Planning',[]),
        (550,'02','Resource Estimates',['Token usage','Model capability','Total cost']),
        (1020,'03','Route Optimization',['Constraints','Route ranking','Top 3 per objective']),
        (1490,'04','Workflow Delivery',['Dependencies','Outputs','Costs']),
    ]
    for x,num,title,lines in cards:
        f.rect(x,460,350,220,'#EDF0F7',BLUE,16)
        f.text(x+24,492,num,21,BLUE)
        centered(x+175,535,title,32,320,BLUE)
        if num=='01':
            centered(x+175,580,'Capabilities',26,302)
            centered(x+104,632,'Plan',26,110)
            centered(x+245,614,'Direct',26,140)
            centered(x+245,650,'Split',26,140)
        for y,line in zip((582,615,650),lines):
            centered(x+175,y,line,26,302)
    for x,caption,color in [(430,'Plan',FLOW_RED),(900,'Estimates',FLOW_RED),(1370,'Route',FLOW_CYAN)]:
        f.line([(x,585),(x+120,585)],True,color,width=4.5)
        centered(x+60,558,caption,22 if caption=='Estimates' else 24,114,color)

    def flow_label(x,y,text,color):
        width=pdfmetrics.stringWidth(text,'CN',26)+16
        f.rect(x-width/2,y-25,width,36,'#FFFFFF',None)
        centered(x,y,text,26,width,color)
    f.line([(255,295),(255,460)],True,FLOW_RED,width=4.5)
    flow_label(255,353,'Task and budget',FLOW_RED)
    f.line([(1195,460),(1195,295)],True,FLOW_RED,width=4.5)
    flow_label(1195,353,'Recommendations',FLOW_RED)
    f.line([(1665,460),(1665,295)],True,FLOW_GOLD,width=4.5)
    f.line([(1665,295),(1665,460)],True,FLOW_GOLD,width=4.5)
    flow_label(1665,353,'Selection and results',FLOW_GOLD)

    for x,title,detail in [(285,'COST','Lowest full cost'),(825,'BALANCED','Highest Q per dollar'),(1365,'QUALITY','Highest Q')]:
        f.rect(x,716,450,69,'#F5F6F4',None,10)
        centered(x+225,744,title,28,414,BLUE)
        centered(x+225,772,detail,21,414)

    f.text(84,848,'DATA',22,GRAY)
    data=[(80,'Task Dependencies','Task inputs and links'),
          (550,'Model References','Capabilities, prices, tokens'),
          (1020,'Plan Snapshots','Route IDs, steps, costs'),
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
    assert pdfmetrics.stringWidth(detail,'CN',23)<=276, detail
    f.rect(x,y,300,175,'#EDF0F7',BLUE,18)
    f.line([(x,y+44),(x+300,y+44)],color=BLUE)
    f.text(x+150,y+32,num,26,BLUE,'middle')
    if pdfmetrics.stringWidth(title,'CN',30)>288:
        first,second=title.split(' ',1)
        f.text(x+150,y+86,first,30,BLUE,'middle')
        f.text(x+150,y+121,second,30,BLUE,'middle')
        f.text(x+150,y+158,detail,23,GRAY,'middle')
    else:
        f.text(x+150,y+96,title,30,BLUE,'middle')
        f.text(x+150,y+143,detail,23,GRAY,'middle')


def dfd(marked=False):
    name='02-Level-1-DFD'+('-Annotated' if marked else '')
    f=Figure(name,'SmartToken | Level 1 Data Flow Diagram','')
    for y,id in [(265,'E1'),(675,'E1 (repeated)')]:
        f.rect(50,y,230,135,'#F5F6F4',BLUE)
        f.text(165,y+43,id,25,GRAY,'middle')
        f.text(165,y+95,'User',32,BLUE,'middle')
    process(f,420,245,'1.0','Plan Tasks','Capabilities / Task links')
    process(f,850,245,'2.0','Estimate Resources','Per-model estimates')
    process(f,1280,245,'3.0','Optimize Routes','Direct / Split paths')
    process(f,1280,650,'4.0','Deliver Route','Dependencies / Budget')
    process(f,850,650,'5.0','Compile Results','Outputs / Cost records')
    f.store(850,65,'D1','Model Catalog & Historical References',730,85)
    f.store(1620,465,'D2','Saved Plan',270,100)
    f.rect(1690,660,210,145,'#F5F6F4',BLUE)
    f.text(1795,696,'E2',25,GRAY,'middle')
    f.text(1795,743,'Model',30,BLUE,'middle')
    f.text(1795,781,'Service',30,BLUE,'middle')
    f.line([(280,335),(420,335)],True);f.text(350,313,'Task input',23,GRAY,'middle')
    f.line([(720,335),(850,335)],True);f.text(785,313,'Plan data',24,GRAY,'middle')
    f.line([(1150,335),(1280,335)],True);f.text(1215,313,'Estimates',24,GRAY,'middle')
    f.line([(1000,150),(1000,245)],True,color=BLUE);f.label(1000,201,'Prices / Token references',24)
    f.line([(1430,150),(1430,245)],True,color=BLUE);f.label(1430,201,'Capability / Eligibility',24)
    f.line([(1430,420),(1430,490),(165,490),(165,675)],True)
    f.text(700,468,'Recommended routes, steps, estimated costs & quality references',25,GRAY,'middle')
    f.line([(1580,335),(1770,335),(1770,465)],True,color=BLUE);f.label(1770,412,'Plan data',25)
    f.line([(1620,515),(1585,515),(1585,620),(1430,620),(1430,650)],True,color=BLUE)
    f.label(1480,605,'Plan & price snapshot',24)
    f.line([(280,720),(340,720),(340,570),(1235,570),(1235,710),(1280,710)],True)
    f.label(785,550,'Route choice (plan_id / route_id)',26)
    f.line([(1580,710),(1690,710)],True);f.text(1635,688,'Request',23,GRAY,'middle')
    f.line([(1690,780),(1580,780)],True);f.text(1640,861,'Output / Usage / Error',23,GRAY,'middle')
    f.line([(1280,755),(1150,755)],True);f.text(1215,860,'Step logs',24,GRAY,'middle')
    f.line([(850,755),(280,755)],True);f.text(570,860,'Deliverables & cost records',25,GRAY,'middle')
    f.text(75,949,'KEY',24,BLUE)
    f.rect(160,915,130,55,'#F5F6F4',BLUE);f.text(310,951,'External entity',24,GRAY)
    f.rect(560,915,130,55,'#EDF0F7',BLUE,12);f.text(710,951,'Process',24,GRAY)
    f.store(930,915,'D','Data',170,55);f.text(1130,951,'Data store',24,GRAY)
    f.line([(1390,942),(1520,942)],True);f.text(1550,951,'Named data flow',24,GRAY)
    f.footer('Target logical design. E1 is repeated; D1 is read-only in scope. Model calls use an adapter boundary.')
    if marked:
        focus(f,1609,454,292,122)
        focus(f,500,513,570,47)
        note(f,2,'Match selection to its saved plan','The chosen route determines the workflow',x=50,w=720)
        f.rect(1850,440,40,40,ACCENT,None,10);f.text(1870,469,'2',26,'#ffffff','middle')
    f.save()


architecture();dfd();architecture(True);dfd(True)
print(BUILD)
