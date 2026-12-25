"""Small monochrome navigation glyphs drawn at runtime; no app logo asset."""
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QIcon,QPixmap,QPainter,QPen,QColor,QPainterPath

def icon(kind,color,size=18):
    pix=QPixmap(size*2,size*2);pix.fill(Qt.GlobalColor.transparent)
    p=QPainter(pix);p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size*2/24,size*2/24)
    pen=QPen(QColor(color),1.8,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen);p.setBrush(Qt.BrushStyle.NoBrush)
    def line(x,y,a,b):p.drawLine(QPointF(x,y),QPointF(a,b))
    def rect(x,y,w,h,r=2):p.drawRoundedRect(QRectF(x,y,w,h),r,r)
    if kind=="download":
        line(12,3,12,15);line(7,10,12,15);line(12,15,17,10);line(4,17,4,21);line(4,21,20,21);line(20,21,20,17)
    elif kind=="usb":
        line(12,21,12,4);line(9,7,12,4);line(12,4,15,7);line(12,15,6,11);line(6,11,6,8);line(12,18,18,13);line(18,13,18,9);rect(16.5,6,3,3,.5);p.drawEllipse(QRectF(4.5,5,3,3))
    elif kind=="network":
        rect(9,3,6,5,1);rect(3,16,6,5,1);rect(15,16,6,5,1);line(12,8,12,12);line(6,12,18,12);line(6,12,6,16);line(18,12,18,16)
    elif kind=="web":
        p.drawEllipse(QRectF(3,3,18,18));p.drawEllipse(QRectF(8,3,8,18));line(3,12,21,12);line(5,7,19,7);line(5,17,19,17)
    elif kind=="monitor":
        rect(3,4,18,13);line(8,21,16,21);line(12,17,12,21);line(6,9,9,12);line(9,12,6,15);line(12,14,17,14)
    elif kind=="settings":
        for x,y in ((8,6),(15,12),(10,18)):
            line(3,y,x-3,y);line(x+3,y,21,y);p.drawEllipse(QRectF(x-3,y-3,6,6))
    else:
        p.drawArc(QRectF(3,9,12,8),-90*16,270*16);p.drawArc(QRectF(9,7,12,8),90*16,270*16);line(9,12,15,12)
    p.end();pix.setDevicePixelRatio(2)
    return QIcon(pix)
