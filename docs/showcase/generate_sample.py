from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from math import sin,cos,pi
from pathlib import Path
p=Path('docs/showcase/mounting-plate.pdf')
c=canvas.Canvas(str(p),pagesize=(240*mm,160*mm),pageCompression=0)
c.setLineWidth(.25*mm)
def line(x,y,X,Y):c.line(x*mm,y*mm,X*mm,Y*mm)
def circle(x,y,r):c.circle(x*mm,y*mm,r*mm,stroke=1,fill=0)
def text(x,y,s):c.setFont('Helvetica',9);c.drawString(x*mm,y*mm,s)
# front: outlines, eight flange holes and central bore, two corner slots
c.roundRect(20*mm,55*mm,140*mm,80*mm,5*mm,stroke=1,fill=0)
circle(90,95,22)
for i in range(8):circle(90+31*cos(i*pi/4),95+31*sin(i*pi/4),3.5)
for x in (35,145):
 c.roundRect((x-5)*mm,75*mm,10*mm,40*mm,5*mm,stroke=1,fill=0)
# end view, stepped ribs
c.rect(20*mm,25*mm,140*mm,12*mm,stroke=1,fill=0)
for x in (42,128):c.rect(x*mm,37*mm,10*mm,9*mm,stroke=1,fill=0)
line(68,25,68,37);line(112,25,112,37)
# right view
c.rect(185*mm,55*mm,12*mm,80*mm,stroke=1,fill=0);line(185,73,197,73);line(185,117,197,117)
text(20,142,'MOUNTING PLATE - VECTOR PDF SAMPLE');text(20,48,'FRONT VIEW');text(20,15,'TOP VIEW');text(183,48,'SIDE VIEW')
c.showPage();c.save()
# Serialize PDF operators one per line for a controlled, reproducible fixture.
# The converter is unmodified; compact operator support is a separate test.
from pypdf import PdfWriter
from pypdf.generic import ContentStream
writer=PdfWriter(clone_from=str(p)); page=writer.pages[0]
content=ContentStream(page.get_contents(),writer)
content.operations=content.operations
page.replace_contents(content)
with p.open("wb") as f: writer.write(f)
