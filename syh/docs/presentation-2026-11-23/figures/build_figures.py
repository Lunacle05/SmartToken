"""Editable SVG and vector PDF diagrams for the SYH architecture presentation."""
from pathlib import Path
from html import escape
import math
import sys
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

OUT=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent
OUT.mkdir(parents=True,exist_ok=True)
W,H=1920,1080
pdfmetrics.registerFont(TTFont('CN','C:/Windows/Fonts/msyhbd.ttc'))
# Matched to the supplied blue/white portfolio PPTX, using actual slide colors.
NAVY='#2F4380'; BLUE='#2F4380'; TEAL='#2F4380'; GRAY='#191919'; LINE='#2F4380'

class Figure:
    def __init__(self,name,title,subtitle):
        self.name=name; self.c=canvas.Canvas(str(OUT/(name+'.pdf')),pagesize=(W,H))
        self.c.setTitle(title);self.svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
        self.rect(0,0,W,H,'#ffffff',None)
        self.text(70,77,title,46,NAVY)
        self.text(72,122,subtitle,23,GRAY)
    def rect(self,x,y,w,h,fill='white',stroke=LINE,r=0,dash=False):
        c=self.c;c.setLineWidth(2);c.setDash([9,6] if dash else [])
        c.setFillColor(HexColor(fill or '#ffffff'));c.setStrokeColor(HexColor(stroke or '#ffffff'))
        c.roundRect(x,H-y-h,w,h,r,fill=bool(fill),stroke=bool(stroke))
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill or "none"}" stroke="{stroke or "none"}" stroke-width="2"'+(' stroke-dasharray="9 6"' if dash else '')+'/>')
    def text(self,x,y,s,size=25,color=NAVY,anchor='start'):
        self.c.setFillColor(HexColor(color));self.c.setFont('CN',size)
        {'start':self.c.drawString,'middle':self.c.drawCentredString,'end':self.c.drawRightString}[anchor](x,H-y,s)
        self.svg.append(f'<text x="{x}" y="{y}" font-family="Microsoft YaHei, sans-serif" font-weight="700" font-size="{size}" fill="{color}" text-anchor="{anchor}">{escape(s)}</text>')
    def line(self,pts,arrow=False,color=LINE,dash=False):
        c=self.c;c.setStrokeColor(HexColor(color));c.setLineWidth(2.5);c.setDash([9,6] if dash else [])
        p=c.beginPath();p.moveTo(pts[0][0],H-pts[0][1])
        for x,y in pts[1:]:p.lineTo(x,H-y)
        c.drawPath(p)
        self.svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in pts)+f'" fill="none" stroke="{color}" stroke-width="2.5"'+(' stroke-dasharray="9 6"' if dash else '')+'/>')
        if arrow:
            (a,b),(x,y)=pts[-2:];ang=math.atan2(y-b,x-a);l=13
            ends=[(x-l*math.cos(ang-d),y-l*math.sin(ang-d)) for d in (.42,-.42)]
            self.line([ends[0],(x,y),ends[1]],color=color)
    def label(self,x,y,s,size=22):
        width=pdfmetrics.stringWidth(s,'CN',size)+12
        self.rect(x-width/2,y-size+1,width,size+10,'#ffffff',None)
        self.text(x,y,s,size,GRAY,'middle')
    def process(self,x,y,num,title,detail,w=250,h=130):
        self.rect(x,y,w,h,'#EDF0F7',BLUE,18)
        self.line([(x,y+38),(x+w,y+38)],color=BLUE)
        self.text(x+w/2,y+28,num,22,BLUE,'middle')
        self.text(x+w/2,y+78,title,29,NAVY,'middle')
        self.text(x+w/2,y+110,detail,22,GRAY,'middle')
    def entity(self,x,y,id,title,w=200,h=100):
        self.rect(x,y,w,h,'#F5F6F4',NAVY)
        self.text(x+w/2,y+36,id,22,GRAY,'middle');self.text(x+w/2,y+76,title,27,NAVY,'middle')
    def store(self,x,y,id,title,w=360,h=70):
        self.line([(x+w,y),(x,y),(x,y+h),(x+w,y+h)],color=TEAL)
        self.line([(x+58,y),(x+58,y+h)],color=TEAL)
        self.text(x+29,y+44,id,22,TEAL,'middle');self.text(x+75,y+44,title,24,TEAL)
    def footer(self,s):
        self.line([(70,1005),(1850,1005)],color='#D5DAE8')
        self.text(72,1043,s,20,GRAY);self.text(1848,1043,'SmartToken / SYH',20,GRAY,'end')
    def save(self):
        self.c.showPage();self.c.save();self.svg.append('</svg>')
        (OUT/(self.name+'.svg')).write_text('\n'.join(self.svg),encoding='utf-8')


def architecture():
    f=Figure('01-architecture','SmartToken · 整体架构','概念模块视图  /  从任务理解到可解释的路径选择与交付')
    f.rect(70,165,1780,150,'#F5F6F4','#D5DAE8',16)
    f.text(100,202,'交互层',24,GRAY)
    f.text(960,229,'SmartToken 工作台',34,NAVY,'middle')
    f.text(960,275,'任务与约束输入     ·     三类路径比较     ·     用户选路     ·     结果与费用展示',25,GRAY,'middle')
    f.rect(70,385,1780,355,'#FFFFFF','#D5DAE8',16)
    f.text(100,425,'应用层',24,GRAY)
    nodes=[(120,'01  理解与规划','LY','能力识别 / Direct与Split'),
        (550,'02  资源与候选','LLC · YJR','Token预测 / 模型能力与价格'),
        (980,'03  路径优化','SYH','预算约束 / 三目标各Top 3'),
        (1410,'04  工作流交付','SYH','依赖调度 / 产物与费用汇总')]
    for x,title,owner,desc in nodes:
        f.rect(x,465,340,180,'#EDF0F7',BLUE,14)
        f.text(x+170,512,title,28,NAVY,'middle');f.text(x+170,555,owner,25,BLUE,'middle')
        f.text(x+170,604,desc,21,GRAY,'middle')
    for x,lab in [(460,'任务计划'),(890,'资源估计'),(1320,'所选路径')]:
        f.line([(x,555),(x+90,555)],True,BLUE);f.label(x+45,538,lab,20)
    f.line([(290,315),(290,465)],True,BLUE);f.label(290,357,'任务 / 约束',22)
    f.line([(1150,465),(1150,315)],True,BLUE);f.label(1150,357,'推荐方案',22)
    f.line([(1580,465),(1580,315)],True,BLUE)
    f.line([(1580,315),(1580,465)],True,BLUE)
    f.label(1580,357,'选路 / 交付交互',22)
    f.text(960,701,'省钱：完整费用最低       均衡：历史质量参考 / 费用最高       质量：历史质量参考最高',24,TEAL,'middle')
    f.text(100,800,'数据与接口',24,GRAY)
    labels=[(120,'任务与依赖数据','任务结构 / 输入要求'),(550,'模型与历史参考','能力 / 价格 / Token统计'),(980,'方案与结果快照','路径标识 / 步骤与费用'),(1410,'模型服务接口','Adapter / 可扩展执行边界')]
    for x,a,b in labels:
        f.rect(x,835,340,105,'#EDF0F7','#BFC7DD',10)
        f.text(x+170,875,a,26,TEAL,'middle');f.text(x+170,914,b,21,GRAY,'middle')
        f.line([(x+170,835),(x+170,740)],color=TEAL)
    f.footer('模块说明图：连线表示模块交互；详细数据名称与存储读写见DFD。')
    f.save()


def context():
    f=Figure('02-dfd-context','SmartToken · DFD 上下文图','系统边界视图  /  将SmartToken作为一个整体处理过程')
    f.entity(120,430,'E1','用户',260,170)
    f.process(750,390,'0','SmartToken 系统','规划 · 预测 · 优化 · 交付',420,250)
    f.entity(1500,430,'E2','模型执行服务',300,170)
    f.line([(380,465),(750,465)],True);f.label(565,445,'任务、约束与路径选择')
    f.line([(750,565),(380,565)],True);f.label(565,605,'推荐路径、交付产物与费用')
    f.line([(1170,465),(1500,465)],True);f.label(1335,445,'模型调用请求',23)
    f.line([(1500,565),(1170,565)],True);f.label(1335,605,'输出、用量或错误',23)
    f.text(960,790,'E1 / E2 是系统外部实体；0号过程在一级DFD中分解。',26,GRAY,'middle')
    f.text(960,845,'模型目录、历史参考与方案快照属于系统内部数据，不在上下文图展开。',23,GRAY,'middle')
    f.footer('逻辑目标方案 · 模型执行服务为Adapter对接边界；不表示本次案例调用了外部模型。')
    f.save()


def dfd():
    f=Figure('03-dfd-level1','SmartToken · 一级数据流图','Gane–Sarson风格  /  箭头表示命名数据；编号表示处理过程，不表示时间顺序')
    f.entity(70,325,'E1','用户',210,110)
    f.entity(70,680,'E1（重复）','用户',210,110)
    f.process(420,310,'1.0','解析与规划任务','能力标签 / 依赖结构',270)
    f.process(850,310,'2.0','估计模型资源','逐任务 × 逐模型预测',270)
    f.process(1280,310,'3.0','优化候选路径','Direct / Split · 三目标',270)
    f.process(1280,680,'4.0','组织所选交付','路径校验 / 依赖与预算',270)
    f.process(850,680,'5.0','汇总交付结果','步骤产物 / 费用记录',270)
    f.store(850,165,'D1','模型目录与历史参考',700,62)
    f.store(1620,475,'D2','方案快照',250,85)
    f.entity(1660,690,'E2','模型执行服务',210,110)
    f.line([(280,370),(420,370)],True);f.label(350,348,'任务 / 约束',22)
    f.line([(690,370),(850,370)],True);f.label(770,348,'计划与约束',22)
    f.line([(1120,370),(1280,370)],True);f.label(1200,348,'候选预测数据',22)
    f.line([(970,227),(970,310)],True,color=TEAL)
    f.label(970,270,'价格 / 预测参考',22)
    f.line([(1415,227),(1415,310)],True,color=TEAL)
    f.label(1415,270,'候选能力 / 约束',22)
    f.line([(1415,440),(1415,480),(175,480),(175,680)],True)
    f.label(700,467,'推荐路径及其步骤、预计费用与质量参考',23)
    f.line([(1550,370),(1745,370),(1745,475)],True,color=TEAL)
    f.label(1745,430,'方案快照',22)
    f.line([(1620,520),(1585,520),(1585,650),(1415,650),(1415,680)],True,color=TEAL)
    f.label(1480,635,'方案及价格快照',21)
    f.line([(280,725),(340,725),(340,570),(1235,570),(1235,725),(1280,725)],True)
    f.label(770,556,'路径选择（plan_id / route_id）',23)
    f.line([(1550,720),(1660,720)],True);f.label(1605,701,'调用请求',22)
    f.line([(1660,780),(1550,780)],True);f.label(1605,840,'输出 / 用量 / 错误',22)
    f.line([(1280,760),(1120,760)],True);f.label(1200,805,'步骤执行记录',22)
    f.line([(850,760),(280,760)],True);f.label(570,802,'交付产物与费用记录',23)
    f.text(75,910,'图例',23,NAVY)
    f.rect(160,880,130,55,'#F5F6F4',NAVY);f.text(310,916,'外部实体',22,GRAY)
    f.rect(510,880,130,55,'#EDF0F7',BLUE,12);f.text(660,916,'处理过程',22,GRAY)
    f.store(870,880,'D','数据',170,55);f.text(1070,916,'数据存储',22,GRAY)
    f.line([(1300,907),(1430,907)],True);f.text(1460,916,'命名数据流',22,GRAY)
    f.footer('逻辑目标方案 · E1为同一用户的重复绘制 · 参考库在本业务范围内只读 · 外部执行为适配接口。')
    f.save()


if __name__=='__main__':
    architecture();context();dfd()
