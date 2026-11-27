import sys, math, xml.etree.ElementTree as ET
from PyQt6.QtWidgets import *
from PyQt6.QtGui import QImage, QPainter, QColor, QPixmap, QPolygon
from PyQt6.QtCore import Qt, QPoint

class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ЛР №4 — Трифолий")
        self.resize(950, 700)
        self.qimage, self.current_pixels = None, set()
        
        central = QWidget(); self.setCentralWidget(central)
        layout = QVBoxLayout(central); layout.setContentsMargins(10, 10, 10, 10)
        
        # --- UI ---
        top = QWidget(); top_l = QVBoxLayout(top); top_l.setSpacing(5); top_l.setContentsMargins(0,0,0,0)
        
        r1 = QHBoxLayout()
        self.w, self.h = QLineEdit("600"), QLineEdit("600")
        self.a, self.b, self.c = QLineEdit("0"), QLineEdit("0"), QLineEdit("0")
        for e in (self.w, self.h, self.a, self.b, self.c): e.setFixedWidth(45)
        btn_c = QPushButton("Создать"); btn_c.clicked.connect(self.create_canvas)
        btn_l = QPushButton("Загрузить SVG"); btn_l.clicked.connect(self.load_svg)
        self.svg_lbl = QLabel("SVG не загружен"); self.svg_lbl.setStyleSheet("color: gray;")
        
        r1.addWidget(QLabel("Холст:")); r1.addWidget(self.w); r1.addWidget(QLabel("x")); r1.addWidget(self.h)
        r1.addWidget(btn_c); r1.addSpacing(15)
        r1.addWidget(QLabel("Стороны:")); r1.addWidget(self.a); r1.addWidget(self.b); r1.addWidget(self.c)
        r1.addSpacing(15); r1.addWidget(btn_l); r1.addWidget(self.svg_lbl); r1.addStretch()

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("<b>Наложение слоев:</b>"))
        for text, method, color in [("Уравнение", "equation", "#cc0000"), ("Парам.", "parametric", "#008800"), 
                                    ("Брезенхем", "bresenham", "#0000cc"), ("Встроенные", "builtin", "#000000")]:
            btn = QPushButton(text); btn.setStyleSheet(f"color: {color}; font-weight: bold;")
            btn.clicked.connect(lambda _, m=method: self.draw_method(m)); r2.addWidget(btn)
        
        btn_s = QPushButton("Сохранить PBM"); btn_s.clicked.connect(self.save_pbm)
        btn_cl = QPushButton("Очистить"); btn_cl.clicked.connect(self.clear_canvas)
        r2.addStretch(); r2.addWidget(btn_s); r2.addWidget(btn_cl)

        top_l.addLayout(r1); top_l.addLayout(r2); layout.addWidget(top)

        # --- КАНВАС ---
        self.scene, self.view = QGraphicsScene(), QGraphicsView()
        self.view.setScene(self.scene)
        self.view.setStyleSheet("background-color: #ddd; border: 1px solid #bbb;")
        self.view.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        self.view.wheelEvent = self.wheel_ev
        layout.addWidget(self.view, stretch=1)
        
        self.create_canvas()

    # --- ЛОГИКА ---
    def get_size(self):
        try:
            w, h = int(self.w.text()), int(self.h.text())
            if w >= 200 and h >= 200: return w, h
        except: pass
        QMessageBox.critical(self, "Ошибка", "Ширина/высота > 200.")

    def get_sides(self):
        try:
            a, b, c = float(self.a.text()), float(self.b.text()), float(self.c.text())
            if min(a,b,c) <= 0 or a+b<=c or a+c<=b or b+c<=a: raise ValueError
            return a, b, c
        except: QMessageBox.critical(self, "Ошибка", "Введите корректные длины сторон")

    def create_canvas(self):
        w, h = self.get_size()
        if not w: return
        self.qimage = QImage(w, h, QImage.Format.Format_RGB32)
        self.qimage.fill(QColor("white"))
        self.current_pixels = set()
        self.update_view()

    def clear_canvas(self):
        if self.qimage: self.qimage.fill(QColor("white")); self.update_view()

    def update_view(self):
        if not self.qimage: return
        self.scene.clear(); pixmap = QPixmap.fromImage(self.qimage)
        self.scene.addPixmap(pixmap); self.scene.setSceneRect(0, 0, pixmap.width(), pixmap.height())

    def wheel_ev(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            f = 1.15 if e.angleDelta().y() > 0 else 0.85
            self.view.scale(f, f)
        else: super(QGraphicsView, self.view).wheelEvent(e)

    def load_svg(self):
        fn, _ = QFileDialog.getOpenFileName(self, "SVG", "", "SVG (*.svg)")
        if not fn: return
        try:
            root = ET.parse(fn).getroot()
            pts = []
            for el in root.iter():
                if el.tag.endswith("polygon") and "points" in el.attrib:
                    v = [float(x.strip('px,ptcmin')) for x in el.attrib["points"].replace(",", " ").split()]
                    if len(v) == 6:
                        A, B, C = (v[0],v[1]), (v[2],v[3]), (v[4],v[5])
                        a, b, c = math.dist(B,C), math.dist(C,A), math.dist(A,B)
                        self.a.setText(f"{a:.1f}"); self.b.setText(f"{b:.1f}"); self.c.setText(f"{c:.1f}")
                        self.svg_lbl.setText("Загружено"); self.svg_lbl.setStyleSheet("color: green;")
                        return
            raise ValueError
        except: QMessageBox.critical(self, "Ошибка SVG", "Не найден <polygon> с 3 точками.")

    # --- МАТЕМАТИКА ---
    @staticmethod
    def eq(cx, cy, r):
        cx, cy, r = round(cx), round(cy), max(1, round(r))
        pts = set()
        for x in range(-r, r+1):
            y = round(math.sqrt(max(0, r*r - x*x)))
            pts.update([(cx+x, cy+y), (cx+x, cy-y)])
        for y in range(-r, r+1):
            x = round(math.sqrt(max(0, r*r - y*y)))
            pts.update([(cx+x, cy+y), (cx-x, cy+y)])
        return pts

    @staticmethod
    def param(cx, cy, r):
        cx, cy, r = round(cx), round(cy), max(1, round(r))
        pts, ang = set(), 0.0
        while ang <= 2*math.pi + 1.0/r:
            pts.add((round(cx + r*math.cos(ang)), round(cy + r*math.sin(ang))))
            ang += 1.0/r
        return pts

    @staticmethod
    def bres(cx, cy, r):
        cx, cy, r = round(cx), round(cy), max(1, round(r))
        x, y, d, pts = 0, r, 2-2*r, set()
        while y >= 0:
            pts.update({(cx+x, cy+y), (cx-x, cy+y), (cx+x, cy-y), (cx-x, cy-y)})
            e = 2*(d+y)-1
            if d < 0 and e <= 0: x += 1; d += 2*x+1; continue
            e = 2*(d-x)-1
            if d > 0 and e > 0: y -= 1; d += 1-2*y; continue
            x += 1; y -= 1; d += 2*(x-y)
        return pts

    def get_pixels(self, algo):
        a, b, c = self.get_sides()
        if not a: return set()
        
        A, B, cx, cy = (0.0, 0.0), (c, 0.0), (b*b+c*c-a*a)/(2*c), 0.0
        cy = math.sqrt(max(0.0, b*b - cx*cx)); C = (cx, cy)
        
        scale = 0.5; circles = [(A, a*scale), (B, b*scale), (C, c*scale)]
        w, h = self.qimage.width(), self.qimage.height()
        
        # Центрирование и инверсия Y
        off_x, off_y = w/2 - (c/2.0), h/2 - (cy/3.0)
        t = lambda p: (p[0] + off_x, h - (p[1] + off_y))
        s_v, s_c = [t(p) for p in (A, B, C)], [(t(cen), r) for cen, r in circles]

        pts = set()
        for cen, r in s_c:
            for x, y in algo(cen[0], cen[1], r):
                # Проверка "снаружи треугольника"
                d1 = (s_v[0][0]-s_v[2][0])*(y-s_v[2][1]) - (s_v[0][1]-s_v[2][1])*(x-s_v[2][0])
                d2 = (s_v[1][0]-s_v[0][0])*(y-s_v[0][1]) - (s_v[1][1]-s_v[0][1])*(x-s_v[0][0])
                d3 = (s_v[2][0]-s_v[1][0])*(y-s_v[1][1]) - (s_v[2][1]-s_v[1][1])*(x-s_v[1][0])
                if not ((d1<0 or d2<0 or d3<0) and (d1>0 or d2>0 or d3>0)):
                    continue
                if 0 <= x < w and 0 <= y < h: pts.add((x, y))
        return pts

    def draw_method(self, method):
        if not self.qimage: return
        painter = QPainter(self.qimage)
        
        if method == "builtin":
            a, b, c = self.get_sides()
            A, B, cx = (0.0, 0.0), (c, 0.0), (b*b+c*c-a*a)/(2*c)
            C = (cx, math.sqrt(max(0.0, b*b - cx*cx)))
            w, h = self.qimage.width(), self.qimage.height()
            off_x, off_y = w/2 - (c/2.0), h/2 - (C[1]/3.0)
            t = lambda p: (p[0] + off_x, h - (p[1] + off_y))
            
            painter.setPen(QColor("black"))
            for cen, r in [(t(A), a*0.5), (t(B), b*0.5), (t(C), c*0.5)]:
                painter.drawEllipse(int(cen[0]-r), int(cen[1]-r), int(r*2), int(r*2))
                
            painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor("white"))
            painter.drawPolygon(QPolygon([QPoint(int(t(A)[0]), int(t(A)[1])), QPoint(int(t(B)[0]), int(t(B)[1])), QPoint(int(t(C)[0]), int(t(C)[1]))]))
            
            # Добавляем в общий список
            self.current_pixels.update(self.get_pixels(self.bres))
        else:
            algo, color = {
                "equation": (self.eq, QColor(255, 0, 0)),
                "parametric": (self.param, QColor(0, 200, 0)),
                "bresenham": (self.bres, QColor(0, 0, 255))
            }[method]
            painter.setPen(color)
            pixels = self.get_pixels(algo)
            for x, y in pixels: painter.drawPoint(x, y)
            
            # ДОБАВЛЯЕМ в общий список, а не перезаписываем!
            self.current_pixels.update(pixels)
            
        painter.end(); self.update_view()

    def save_pbm(self):
        if not self.qimage: return QMessageBox.warning(self, "Нет", "Холст пуст")
        fn, _ = QFileDialog.getSaveFileName(self, "PBM", "", "PBM (*.pbm)")
        if not fn: return
        try:
            w, h = self.qimage.width(), self.qimage.height()
            with open(fn, "w", encoding="ascii") as f:
                f.write(f"P1\n# Lab 4\n{w} {h}\n")
                for y in range(h):
                    row = []
                    for x in range(w):
                        color = self.qimage.pixelColor(x, y)
                        row.append("1" if color != QColor("white") else "0")
                    f.write(" ".join(row) + "\n")
            QMessageBox.information(self, "Готово", "Сохранено!")
        except Exception as e: QMessageBox.critical(self, "Ошибка", str(e))

if __name__ == "__main__":
    app = QApplication(sys.argv); window = App(); window.show(); sys.exit(app.exec())