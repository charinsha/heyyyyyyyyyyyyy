import sys
import numpy as np
from PIL import Image
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QPushButton, QLabel, QLineEdit,
    QFileDialog, QGridLayout, QHBoxLayout, QVBoxLayout, QMessageBox, QSizePolicy
)
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtCore import Qt

def compress_brightness(img: Image.Image, lo=0.50, hi=0.90) -> Image.Image:
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    v = arr.max(axis=2)
    v_min, v_max = float(v.min()), float(v.max())
    if v_max - v_min < 1e-6:
        v_new = np.full_like(v, (lo + hi) / 2.0)
    else:
        v_new = lo + (v - v_min) * (hi - lo) / (v_max - v_min)
    scale = np.where(v > 1e-6, v_new / np.maximum(v, 1e-6), 0.0)
    out = np.clip(arr * scale[..., None], 0.0, 1.0)
    return Image.fromarray((out * 255).round().astype(np.uint8))


def _rgb_to_hsv_np(im):
    a = np.asarray(im, dtype=np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(axis=2); mn = a.min(axis=2); diff = mx - mn
    v = mx
    s = np.where(mx > 1e-6, diff / np.maximum(mx, 1e-6), 0.0)
    hh = np.zeros_like(mx)
    m = (mx == r) & (diff > 1e-6); hh[m] = (60 * ((g[m] - b[m]) / diff[m])) % 360
    m = (mx == g) & (diff > 1e-6); hh[m] = 60 * ((b[m] - r[m]) / diff[m]) + 120
    m = (mx == b) & (diff > 1e-6); hh[m] = 60 * ((r[m] - g[m]) / diff[m]) + 240
    return hh, s, v


def _hsv_to_rgb_np(hh, s, v):
    hh = hh % 360.0
    c = v * s
    x = c * (1 - np.abs((hh / 60.0) % 2 - 1))
    m = v - c
    r = np.zeros_like(hh); g = np.zeros_like(hh); b = np.zeros_like(hh)
    idx = (hh < 60);                r[idx] = c[idx]; g[idx] = x[idx]
    idx = (60 <= hh) & (hh < 120);  r[idx] = x[idx]; g[idx] = c[idx]
    idx = (120 <= hh) & (hh < 180); g[idx] = c[idx]; b[idx] = x[idx]
    idx = (180 <= hh) & (hh < 240); g[idx] = x[idx]; b[idx] = c[idx]
    idx = (240 <= hh) & (hh < 300); r[idx] = x[idx]; b[idx] = c[idx]
    idx = (300 <= hh);              r[idx] = c[idx]; b[idx] = x[idx]
    return np.stack([r + m, g + m, b + m], axis=-1)


def blend_hue(base: Image.Image, top: Image.Image) -> Image.Image:
    base = base.convert("RGB"); top = top.convert("RGB")
    w = min(base.width, top.width); h = min(base.height, top.height)
    base = base.crop((0, 0, w, h)); top = top.crop((0, 0, w, h))
    h2, s2, _ = _rgb_to_hsv_np(top)
    _, _, v1  = _rgb_to_hsv_np(base)
    out = _hsv_to_rgb_np(h2, s2, v1)
    return Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8))


def pil_to_qpixmap(im: Image.Image) -> QPixmap:
    im = im.convert("RGBA")
    data = im.tobytes("raw", "RGBA")
    qim = QImage(data, im.width, im.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qim.copy())

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1200, 700)

        self.img_base = None
        self.img_top  = None
        self.img_res  = None

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        self.setStyleSheet("""
            QMainWindow, QWidget#central { background-color: #222222; }

            QPushButton {
                color: white;
                background-color: #444444;
                border: 1px solid #555555;
                border-radius: 6px;
                padding: 6px 14px;
                min-height: 22px;
            }
            QPushButton:hover    { background-color: #555555; }
            QPushButton:pressed  { background-color: #666666; }
            QPushButton:disabled { background-color: #333333; color: #888888; }

            QLabel {
                background: transparent;
                color: #dcdcdc;
                border: none;               /* <-- ключевое: убираем рамку у всех QLabel */
            }
            QLineEdit {
                color: #e6e6e6;
                background-color: #2a2a2a;
                border: 1px solid #444444;
                border-radius: 4px;
                padding: 3px 6px;
            }
        """)

        root = QVBoxLayout(central)

        # -------- кнопки --------
        panel = QHBoxLayout()
        root.addLayout(panel)
        self.btn_load_base = QPushButton("  Загрузить нижний  ")
        self.btn_load_top  = QPushButton("  Загрузить верхний  ")
        self.btn_bright    = QPushButton("  Яркость 50–90%  ")
        self.btn_hue       = QPushButton("  Наложение (тон)  ")
        self.btn_save      = QPushButton("  Сохранить результат  ")
        for b in (self.btn_load_base, self.btn_load_top,
                self.btn_bright, self.btn_hue, self.btn_save):
            panel.addWidget(b)
        panel.addStretch(1)

        # -------- проценты --------
        panel2 = QHBoxLayout()
        root.addLayout(panel2)
        panel2.addWidget(QLabel("Нижняя граница, %:"))
        self.edit_lo = QLineEdit("50"); self.edit_lo.setFixedWidth(60)
        panel2.addWidget(self.edit_lo)
        panel2.addWidget(QLabel("Верхняя граница, %:"))
        self.edit_hi = QLineEdit("90"); self.edit_hi.setFixedWidth(60)
        panel2.addWidget(self.edit_hi)
        panel2.addStretch(1)

        # -------- превью --------
        grid = QGridLayout()
        root.addLayout(grid, stretch=1)
        self.lbl_base = QLabel("Нижний слой")
        self.lbl_top  = QLabel("Верхний слой")
        self.lbl_res  = QLabel("Результат")
        for i, l in enumerate((self.lbl_base, self.lbl_top, self.lbl_res)):
            l.setAlignment(Qt.AlignCenter)
            l.setStyleSheet("border:1px solid #444; background:#191919; color:#888;")
            l.setMinimumSize(300, 400)
            l.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            grid.addWidget(l, 0, i)

        self.btn_load_base.clicked.connect(self.load_base)
        self.btn_load_top.clicked.connect(self.load_top)
        self.btn_bright.clicked.connect(self.do_brightness)
        self.btn_hue.clicked.connect(self.do_hue)
        self.btn_save.clicked.connect(self.save_result)

    def _ask_image(self, title):
        path, _ = QFileDialog.getOpenFileName(
            self, title, "",
            "Изображения (*.png *.jpg *.jpeg *.bmp *.gif);;Все файлы (*.*)")
        return path

    def load_base(self):
        p = self._ask_image("Выберите нижний слой")
        if not p: return
        self.img_base = Image.open(p)
        self._show(self.lbl_base, self.img_base)

    def load_top(self):
        p = self._ask_image("Выберите верхний слой")
        if not p: return
        self.img_top = Image.open(p)
        self._show(self.lbl_top, self.img_top)

    def do_brightness(self):
        if not self.img_base:
            QMessageBox.warning(self, "Ошибка", "Сначала загрузите нижний слой.")
            return
        try:
            lo = float(self.edit_lo.text()) / 100.0
            hi = float(self.edit_hi.text()) / 100.0
        except ValueError:
            QMessageBox.warning(self, "Ошибка", "Границы должны быть числами (%).")
            return
        if not (0.0 <= lo < hi <= 1.0):
            QMessageBox.warning(self, "Ошибка",
                                "Нужно 0 ≤ lo < hi ≤ 100 (%).")
            return
        self.img_res = compress_brightness(self.img_base, lo, hi)
        self._show(self.lbl_res, self.img_res)

    def do_hue(self):
        if not self.img_base or not self.img_top:
            QMessageBox.warning(self, "Ошибка",
                                "Нужны оба слоя")
            return
        self.img_res = blend_hue(self.img_base, self.img_top)
        self._show(self.lbl_res, self.img_res)

    def save_result(self):
        if not self.img_res:
            QMessageBox.warning(self, "Ошибка", "Нет результата для сохранения.")
            return
        p, _ = QFileDialog.getSaveFileName(
            self, "Сохранить результат", "",
            "PNG (*.png);;JPEG (*.jpg);;BMP (*.bmp)")
        if not p: return
        self.img_res.save(p)

    def _show(self, label: QLabel, im: Image.Image):
        if im is None:
            label.setText("—"); return
        pm = pil_to_qpixmap(im)
        label.setPixmap(pm.scaled(label.size(),
                                  Qt.KeepAspectRatio,
                                  Qt.SmoothTransformation))

def main():
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()