"""Refine the user-selected three-layer/four-module layout, with sourced logos."""
from pathlib import Path

HERE=Path(__file__).parent
source=(HERE/'build_visual_architecture.py').read_text(encoding='utf-8')
source=source.replace("'03-Visual-Architecture'", "'05-Reference-Architecture'")
source=source.replace("text(x+37,410,num,21,'#FFFFFF')", "text(x+37,410,{'01':'ML','02':'DL','03':'OPT','04':'WF'}[num],18,'#FFFFFF')")
start=source.index('# 02:')
end=source.index('# 03:')
resource=r'''# 02: reference candidates and a DL token baseline are distinct inputs to pricing.
x=520
f.rect(x+16,454,388,207,'#F6F8FC',LINE,12)
text(x+210,483,'Reference model pool',25,B,width=360)
from reportlab.lib.utils import ImageReader
def logo(filename,x,y,w=51,h=51):
    path=(HERE/'assets/model-brands'/filename).resolve()
    f.c.drawImage(ImageReader(str(path)),x,1080-y-h,w,h,mask='auto',preserveAspectRatio=True)
    # A local path is consumed by the native PPT builder, never fetched at render time.
    f.svg.append(f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{path.as_posix()}"/>')
for dx,name,file in [(35,'Claude','claude.png'),(223,'DeepSeek','deepseek.png')]:
    f.rect(x+dx,503,160,112,'#FFFFFF',LINE,11)
    logo(file,x+dx+54,513)
    text(x+dx+80,596,name,23,B,width=146)
text(x+210,644,'Models, capabilities, prices',21,MUTED,width=360)

# Shared reference prediction; do not imply seven independent model-specific runs.
f.rect(x+16,687,388,115,LIGHT,None,12)
text(x+210,717,'DL token estimate',25,B,width=350)
for a in range(3):
    for bb in range(3):f.line([(x+65,740+a*19),(x+145,740+bb*19)],color='#AEBEDD',width=1)
for a in range(3):f.line([(x+145,740+a*19),(x+219,759)],color='#AEBEDD',width=1)
for xx,ys in [(x+65,[740,759,778]),(x+145,[740,759,778]),(x+219,[759])]:
    for yy in ys:node(xx,yy,'',B,6)
text(x+307,768,'Predict',23,B,width=115)
arrow([(x+210,806),(x+210,825),(x+109,825),(x+109,840)],B,2.5)
for dx,name,symbol in [(20,'Tokens','T'),(222,'Cost quotes','$')]:
    f.rect(x+dx,842,178,43,'#F6F8FC',LINE,9)
    text(x+dx+23,872,symbol,25,B)
    text(x+dx+109,871,name,21,B,width=132)
arrow([(x+199,864),(x+221,864)],B,2)
arrow([(x+395,665),(x+395,819),(x+311,819),(x+311,840)],B,2)
'''
source=source[:start]+resource+'\n'+source[end:]
source=source.replace("detail={'COST':'min cost','BALANCED':'max Q per dollar','QUALITY':'max Q'}[title]", "detail={'COST':'Low cost','BALANCED':'Trade-off','QUALITY':'Historical Q'}[title]")
source=source.replace("text(x+210,478,'Selected workflow'", "text(x+210,478,'Selected route'")
source=source.replace("text(x+210,668,'Model adapter'", "text(x+210,668,'Route snapshot'")
source=source.replace("'Outputs + costs'", "'Plan + estimates'")
source=source.replace("[(23,'Output','DOC'),(222,'Cost record','$')]", "[(23,'Plan report','DOC'),(222,'Cost estimate','$')]")
start=source.index('# Inter-module flows')
end=source.index('# DATA:')
flows=r'''# Module data flows. Choice controls delivery; recommendations do not auto-execute.
for start,end,color in [(470,520,RED),(940,990,RED)]:
    arrow([(start,640),(end,640)],color,4)
# An eligible chosen route flows from optimizer to delivery only after selection.
arrow([(1410,640),(1460,640)],CYAN,4)
arrow([(260,208),(260,365)],RED,4)
label(260,286,'Task and budget',RED)
# Recommendation returns to Compare routes (step 2).
arrow([(1200,365),(1200,310),(730,310),(730,208)],RED,4)
label(963,296,'Recommendations',RED)
# User choice (step 3) goes to delivery via a separate routing lane.
arrow([(1195,208),(1195,240),(1560,240),(1560,365)],GOLD,4)
label(1390,274,'Chosen route',GOLD)
# Final report/estimates return to View results (step 4).
arrow([(1775,365),(1775,208)],GOLD,4)
label(1775,286,'Results',GOLD)
'''
source=source[:start]+flows+'\n'+source[end:]
source=source.replace("'Q: historical quality reference. Cost and token usage are estimates. Route diagrams are schematic.'", "'Q: historical quality reference. Tokens and costs are estimates. Model icons identify reference families.'")
# Keep a single authoritative reviewed source layout; prior exports remain unchanged.
exec(compile(source,str(HERE/'build_visual_architecture.py'),'exec'),{'__file__':str(HERE/'build_visual_architecture.py'),'__name__':'reference_architecture'})
