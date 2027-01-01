from core import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *
from PyQt5.QtWidgets import *

STYLE = """
QWidget{font:10pt 'Microsoft YaHei UI';color:#193446}
QMainWindow,QDialog,QWidget#paper{background:#f1f5f8}
QFrame#card{background:white;border:1px solid #dee7eb;border-radius:12px}
QFrame#bar{background:#132d3e;border:none}
QLabel#hero{font-size:26px;font-weight:700}
QLabel#big{font-size:18px;font-weight:600}
QLabel#hint{color:#5b7082;font-size:13px}
QLabel#logo{color:white;font-size:19px;font-weight:600}
QLabel#tag{color:#04796d;font-size:13px;font-weight:600}
QLabel#tile{background:#e2f4f1;color:#076f68;font-weight:bold;padding:5px 10px;border-radius:6px}
QPushButton{background:white;border:1px solid #d8e2e8;border-radius:6px;padding:7px 11px;font-weight:500;min-height:18px}
QPushButton:hover{border-color:#098979;color:#067265;background:#edf9f7}
QPushButton:checked{color:#00786d;background:#d9f3ee;border-color:#d9f3ee}
QPushButton#main{background:#007e73;color:white;border:1px solid #007e73;font-weight:bold}
QPushButton#main:hover{background:#00685f}
QPushButton#strong{background:#183e57;color:white;border:1px solid #183e57;font-weight:bold}
QPushButton#nav{background:transparent;color:#bfd0db;border:0;border-radius:0;border-bottom:3px solid transparent;padding:14px 11px}
QPushButton#nav:hover,QPushButton#nav:checked{color:white;border-bottom-color:#27c6b3}
QPushButton:disabled,QPushButton#main:disabled{color:#92a6b1;background:#e1e9ed;border-color:#d7e1e6}
QToolTip{color:white;background:#153548;border:none;padding:4px}
QLineEdit,QSpinBox,QDoubleSpinBox,QComboBox,QTextEdit,QPlainTextEdit{background:white;padding:6px;border:1px solid #d3e0e7;border-radius:5px;selection-background-color:#037d73}
QComboBox QAbstractItemView{background:white;selection-background-color:#dff4f0;selection-color:#114c48}
QListWidget,QTableWidget{background:white;border:1px solid #dee7eb;border-radius:7px;outline:0;gridline-color:#edf1f5;alternate-background-color:#f7fafc}
QListWidget::item{border-radius:4px;padding:8px}
QListWidget::item:selected,QTableWidget::item:selected{background:#dff3f1;color:#00594f}
QHeaderView::section{background:#eaf1f5;color:#445e70;border:none;padding:7px;font-weight:bold}
QSplitter::handle{background:#edf2f6}
QScrollArea{border:none;background:transparent}
QCheckBox{spacing:5px}
QMenu{background:white;border:1px solid #c5d7df;padding:5px}
QMenu::item{padding:7px 22px}
QMenu::item:selected{background:#e3f5f2}
"""


def layout(w=None, h=False, m=0, space=9):
    q = (QHBoxLayout if h else QVBoxLayout)(w)
    q.setContentsMargins(m, m, m, m)
    q.setSpacing(space)
    return q


def card(parent=None, h=False, m=16):
    w = QFrame()
    w.setObjectName("card")
    l = layout(w, h, m)
    if parent is not None:
        parent.addWidget(w)
    return w, l


def row(parent, *items):
    r = layout(None, True)
    parent.addLayout(r)
    for a in items:
        if a is None:
            r.addStretch()
        else:
            r.addWidget(a)
    return r


def lab(text="", style="", wrap=False):
    w = QLabel(text)
    w.setObjectName(style)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(wrap)
    return w


def btn(text, fn=None, kind="", tip=""):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName(kind)
    b.setAutoDefault(False)
    if fn:
        b.clicked.connect(lambda _: fn())
    if tip:
        b.setToolTip(tip)
    return b


def combo(options, index=0):
    c = QComboBox()
    c.addItems(options)
    c.setCurrentIndex(index)
    c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(6)
    return c


def dialog(parent, title, width=510):
    d = QDialog(parent)
    d.setWindowTitle(title)
    d.resize(width, 200)
    l = layout(d, m=20, space=13)
    l.addWidget(lab(title, "big"))
    return d, l


def finish(d, l, caption="确定"):
    row(l, None, btn("取消", d.reject), btn(caption, d.accept, "main"))
    return d.exec_() == QDialog.Accepted


def ask(w, msg):
    return (
        QMessageBox.question(w, "请确认", msg, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        == QMessageBox.Yes
    )


def tell(w, msg):
    QMessageBox.information(w, "巡检工作站", str(msg))


def sbox(v=1, mx=1000, lo=1):
    s = QSpinBox()
    s.setRange(lo, mx)
    s.setValue(v)
    return s


def num(v=0, mx=10000, places=3):
    s = QDoubleSpinBox()
    s.setDecimals(places)
    s.setRange(0, mx)
    s.setValue(v)
    return s


def table(names):
    w = QTableWidget(0, len(names))
    w.setHorizontalHeaderLabels(names)
    w.setSelectionBehavior(QAbstractItemView.SelectRows)
    w.setEditTriggers(QAbstractItemView.NoEditTriggers)
    w.setAlternatingRowColors(True)
    w.verticalHeader().hide()
    w.verticalHeader().setDefaultSectionSize(40)
    w.horizontalHeader().setStretchLastSection(True)
    w.setShowGrid(False)
    return w


def trrow(t, items):
    n = t.rowCount()
    t.insertRow(n)
    for i, v in enumerate(items):
        e = QTableWidgetItem(str(v))
        e.setToolTip(str(v))
        t.setItem(n, i, e)


def clearLayout(l):
    while l.count():
        i = l.takeAt(0)
        if i.widget():
            i.widget().deleteLater()
        elif i.layout():
            clearLayout(i.layout())


def selectfile(w, prompt, filter="所有文件 (*)", start="D:/"):
    return QFileDialog.getOpenFileName(w, prompt, start, filter, options=QFileDialog.DontUseNativeDialog)[
        0
    ]


def selectdir(w, prompt, start="D:/"):
    return QFileDialog.getExistingDirectory(
        w, prompt, start, QFileDialog.ShowDirsOnly | QFileDialog.DontUseNativeDialog
    )


class Canvas(QWidget):
    def __init__(self, host, s):
        super().__init__()
        self.host = host
        self.s = s
        self.pic = QImage()
        self.file = ""
        self.tmp = []
        self.drag = None
        self.setMinimumSize(130, 150)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)
        self.offset = QPointF()
        self.zoom = 1
        self.mouse = QPointF()

    def showfile(self, path):
        if path != self.file:
            self.pic = QImage(path) if path else QImage()
            self.file = path
            self.reset()
        self.update()

    def reset(self):
        self.zoom = 1
        self.offset = QPointF()
        self.tmp = []
        self.drag = None
        self.update()

    def transform(self):
        w, h = max(self.pic.width(), 1), max(self.pic.height(), 1)
        self.f = min(self.width() / w, self.height() / h) * self.zoom
        self.org = (
            QPointF((self.width() - self.f * w) / 2, (self.height() - self.f * h) / 2) + self.offset
        )

    def screen(self, pt):
        return self.org + QPointF(*pt) * self.f

    def pixel(self, v):
        p = (v - self.org) / self.f
        return [
            round(max(0, min(self.pic.width() - 1, p.x())), 2),
            round(max(0, min(self.pic.height() - 1, p.y())), 2),
        ]

    def paintEvent(self, ev):
        q = QPainter(self)
        q.fillRect(self.rect(), QColor("#152b39"))
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if self.pic.isNull():
            q.setPen(QColor("#c2d2dc"))
            q.drawText(
                self.rect(),
                Qt.AlignCenter,
                (
                    "图像无法读取"
                    if self.file
                    else ("未导入" + ("可见光" if self.s == "v" else "红外") + "照片")
                ),
            )
            q.end()
            return
        self.transform()
        w, h = self.pic.width(), self.pic.height()
        rect = QRectF(self.org, QSizeF(w * self.f, h * self.f))
        q.drawImage(rect, self.pic)
        if self.host.grid.isChecked():
            q.setPen(QPen(QColor(255, 255, 255, 175), 1, Qt.DashLine))
            for j in [1, 2]:
                q.drawLine(self.screen([j * w / 3, 0]), self.screen([j * w / 3, h]))
                q.drawLine(self.screen([0, j * h / 3]), self.screen([w, j * h / 3]))
        active = self.host.selected()
        taken = []
        for a in self.host.obs(self.s):
            col = QColor(cat(self.host.d, a["k"])["color"])
            chosen = a in active
            if a["status"] == "已排除":
                col = QColor("#8c9399")
            pts = [self.screen(v) for v in a["pts"]]
            if not pts:
                continue
            pen = QPen(col, 3 if chosen else 2)
            q.setPen(pen)
            q.setBrush(Qt.NoBrush)
            if a["shape"] == "rectangle":
                q.drawRect(QRectF(*pts[:2]).normalized())
            elif a["shape"] == "polygon":
                q.drawPolygon(QPolygonF(pts))
            else:
                q.drawPolyline(QPolygonF(pts))
            if chosen:
                q.setBrush(Qt.white)
                for v in pts:
                    q.drawEllipse(v, 3.5, 3.5)
            if not self.host.labels.isChecked():
                continue
            t = title(self.host.d, a)
            q.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
            tw = q.fontMetrics().horizontalAdvance(t) + 14
            x, y, _, _ = box(a)
            top = self.screen([x, y])
            if top.x() > self.width() or top.y() > self.height() or top.x() < -tw or top.y() < -26:
                continue
            r = QRectF(max(0, min(self.width() - tw, top.x())), max(1, top.y() - 24), tw, 23)
            for _ in range(8):
                if not any(r.intersects(k) for k in taken):
                    break
                r.translate(0, -24 if top.y() > self.height() / 2 else 24)
            taken.append(r)
            q.setPen(Qt.NoPen)
            q.setBrush(col)
            q.drawRoundedRect(r, 3, 3)
            q.setPen(Qt.white if col.lightness() < 155 else Qt.black)
            q.drawText(r, Qt.AlignCenter, t)
        if self.tmp:
            q.setPen(QPen(QColor("#23ffee"), 2, Qt.DashLine))
            q.setBrush(Qt.NoBrush)
            a = [self.screen(x) for x in self.tmp] + [self.mouse]
            if self.host.tool == "rectangle":
                q.drawRect(QRectF(a[0], a[-1]).normalized())
            else:
                q.drawPolyline(QPolygonF(a))
        for i, xy in enumerate(self.host.tie[self.s]):
            v = self.screen(xy)
            q.setBrush(QColor("#00837a"))
            q.setPen(QPen(Qt.white, 2))
            q.drawEllipse(v, 11, 11)
            q.drawText(QRectF(v.x() - 11, v.y() - 11, 22, 22), Qt.AlignCenter, str(i + 1))
        q.end()

    def wheelEvent(self, e):
        if not self.pic.isNull():
            self.transform()
            p = e.position()
            px = (p - self.org) / self.f
            self.zoom = max(1, min(80, self.zoom * 1.22 ** (e.angleDelta().y() / 120)))
            self.transform()
            self.offset += p - (self.org + px * self.f)
            if self.zoom == 1:
                self.offset = QPointF()
            self.update()

    def mousePressEvent(self, e):
        if self.pic.isNull():
            return
        self.host.active = self.s
        self.transform()
        v = e.localPos()
        pt = self.pixel(v)
        self.mouse = v
        if e.button() == Qt.MiddleButton or e.modifiers() & Qt.AltModifier:
            self.drag = ("pan", v)
            return
        tool = self.host.tool
        if e.button() == Qt.RightButton:
            if self.tmp:
                self.finishpoly()
            elif tool == "tie" and self.host.tie[self.s]:
                self.host.tie[self.s].pop()
                self.update()
            else:
                self.reset()
            return
        if tool == "tie":
            self.host.tie[self.s].append(pt)
            self.update()
            return
        if tool in SHAPES:
            self.tmp.append(pt)
            self.update()
            return
        if not self.host.edit.isChecked():
            for a in reversed(self.host.obs(self.s)):
                l, t, r, b = box(a)
                if QRectF(self.screen([l, t]), self.screen([r, b])).adjusted(-5, -5, 5, 5).contains(v):
                    self.host.pick(a, bool(e.modifiers() & Qt.ControlModifier))
                    return
            self.drag = ("pan", v)
            return
        for a in self.host.selected():
            if a["s"] != self.s:
                continue
            for i, xy in enumerate(a["pts"]):
                if (self.screen(xy) - v).manhattanLength() < 11:
                    self.drag = ("vertex", a, i, copy.deepcopy(a["pts"]))
                    return
        hits = []
        for a in self.host.obs(self.s):
            l, t, r, b = box(a)
            if QRectF(self.screen([l, t]), self.screen([r, b])).adjusted(-5, -5, 5, 5).contains(v):
                hits.append(((r - l) * (b - t), a))
        if hits:
            a = min(hits, key=lambda z: z[0])[1]
            self.host.pick(a, bool(e.modifiers() & Qt.ControlModifier))
            self.drag = ("move", a, pt, copy.deepcopy(a["pts"]))
        else:
            self.drag = ("pan", v)

    def mouseMoveEvent(self, e):
        if self.pic.isNull():
            return
        v = e.localPos()
        self.mouse = v
        if self.drag:
            if self.drag[0] == "pan":
                self.offset += v - self.drag[1]
                self.drag = ("pan", v)
            else:
                mode, a, i, old = self.drag
                pt = self.pixel(v)
                if mode == "vertex":
                    a["pts"][i] = pt
                else:
                    dx = max(
                        -min(x for x, y in old),
                        min(self.pic.width() - 1 - max(x for x, y in old), pt[0] - i[0]),
                    )
                    dy = max(
                        -min(y for x, y in old),
                        min(self.pic.height() - 1 - max(y for x, y in old), pt[1] - i[1]),
                    )
                    a["pts"] = [[x + dx, y + dy] for x, y in old]
        if self.tmp or self.drag:
            self.update()

    def mouseReleaseEvent(self, e):
        if self.pic.isNull():
            return
        if self.drag and self.drag[0] != "pan":
            _, a, _, old = self.drag
            if a["pts"] != old:
                new = a["pts"]
                a["pts"] = old
                self.host.checkpoint()
                a["pts"] = new
                self.host.changed(a)
                self.host.commit()
        elif not self.drag and self.host.tool == "rectangle" and self.tmp:
            end = self.pixel(e.localPos())
            start = self.tmp[0]
            self.tmp = []
            if abs(end[0] - start[0]) >= 2 and abs(end[1] - start[1]) >= 2:
                self.host.drawn(self.s, [start, end])
        self.drag = None
        self.update()

    def finishpoly(self):
        if self.host.tool in ["polygon", "linestrip"] and len(self.tmp) >= (
            3 if self.host.tool == "polygon" else 2
        ):
            pts = self.tmp[:]
            self.tmp = []
            self.host.drawn(self.s, pts)
        else:
            self.tmp = []
        self.update()

    def mouseDoubleClickEvent(self, e):
        if self.tmp:
            self.finishpoly()
        elif not self.host.tool:
            self.host.enlarge(self.s)
