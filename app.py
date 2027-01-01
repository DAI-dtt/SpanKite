from widgets import *
import traceback
from functools import partial
from collections import Counter


class Studio(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SpanKite  " + VERSION + "  ·  无人机巡检工作站")
        self.resize(1480, 890)
        self.setMinimumSize(1060, 680)
        self.setWindowIcon(QIcon(str(ROOT / "inspect.ico")))
        self.d = None
        self.p = None
        self.undoes = []
        self.active = "v"
        self.tool = ""
        self.tie = {"v": [], "t": []}
        self.busy = False
        self.navs = []
        w = QWidget()
        self.setCentralWidget(w)
        main = layout(w, space=0)
        bar = QFrame()
        bar.setObjectName("bar")
        main.addWidget(bar)
        hdr = layout(bar, True, 0, 6)
        hdr.addSpacing(16)
        icon = lab()
        icon.setPixmap(QIcon(str(ROOT / "inspect.ico")).pixmap(36, 36))
        hdr.addWidget(icon)
        hdr.addWidget(lab("SpanKite", "logo"))
        hdr.addSpacing(12)
        self.projectTitle = lab()
        self.projectTitle.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.projectTitle.setStyleSheet("color:#afd2d8")
        hdr.addWidget(self.projectTitle, 1)
        for i, n in enumerate(
            ["项目", "照片管理", "智能检测", "标注复核", "训练评估", "三维定位", "统计报告"]
        ):
            b = btn(n, partial(self.go, i), "nav")
            b.setCheckable(True)
            hdr.addWidget(b)
            self.navs.append(b)
        hdr.addSpacing(14)
        bar.setMinimumHeight(62)
        self.stack = QStackedWidget()
        main.addWidget(self.stack, 1)
        self.pages = []
        for i in range(7):
            page = QWidget()
            page.setObjectName("paper")
            self.stack.addWidget(page)
            self.pages.append(layout(page, m=19, space=13))
        self.status = lab("  本机工作站", "hint")
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.status.setStyleSheet("padding:3px 14px;background:#e3ecf1;")
        main.addWidget(self.status)
        self.make_home()
        self.make_photos()
        self.make_review()
        from modules import TaskPages, ModelView, ReportPage

        self.tasks = TaskPages(self)
        self.model = ModelView(self)
        self.report = ReportPage(self)
        for key, fn in [
            ("Ctrl+Z", self.undo),
            ("Ctrl+S", self.persist),
            ("Delete", self.remove_obs),
            ("Esc", lambda: self.choose("")),
            ("R", lambda: self.choose("rectangle")),
            ("P", lambda: self.choose("polygon")),
            ("L", lambda: self.choose("linestrip")),
            ("A", lambda: self.change(-1)),
            ("D", lambda: self.change(1)),
            ("Return", lambda: self.canv[self.active].finishpoly()),
        ]:
            QShortcut(
                QKeySequence(key), self, activated=lambda f=fn: self.stack.currentIndex() == 3 and f()
            )
        self.go(0)

    def make_home(self):
        l = self.pages[0]
        l.setContentsMargins(58, 30, 58, 20)
        row(
            l,
            lab("项目工作台", "hero"),
            None,
            btn("打开项目", self.openfile),
            btn("项目目录", lambda: open_local(PROJECTS)),
            btn("全流程教程", lambda: open_local(ROOT / "docs" / "guide.html"), "main"),
        )
        l.addWidget(lab("选择检测对象新建项目，或继续上次的复核工作。", "hint"))
        line = row(l)
        for n, (title_, hint, name) in enumerate(
            [
                ("桥梁道路检测", "桥梁按桥跨和构件管理，普通道路按路段统计。", "新建桥梁项目"),
                ("外墙保温检测", "按楼栋和立面组织照片，复核热异常和保温层范围。", "新建外墙项目"),
            ]
        ):
            w, a = card(m=22)
            line.addWidget(w, 1)
            a.setSpacing(12)
            row(a, lab("01   /   交通基础设施" if not n else "02   /   建筑围护结构", "tag"), None)
            a.addWidget(lab(title_, "hero"))
            a.addWidget(lab(hint, "hint", True))
            a.addStretch()
            z = row(a, btn(name, partial(self.create, 2 if n else 0), "main"))
            if not n:
                z.addWidget(btn("新建道路项目", partial(self.create, 1)))
            z.addStretch()
        l.addSpacing(9)
        row(l, lab("最近项目", "big"), None, btn("打开合成示例", self.demo), btn("练习新图", self.new_sample), btn("刷新", self.recent))
        self.list = table(["项目名称", "类型", "照片组", "待复核", "最近修改"])
        self.list.setColumnWidth(0, 320)
        self.list.setColumnWidth(1, 150)
        self.list.cellDoubleClicked.connect(lambda n, c: self.openrow(n))
        l.addWidget(self.list, 1)
        row(
            l,
            lab("双击项目继续工作    ·    原始照片按路径引用，修改单独保存。", "hint"),
            None,
            btn("进入项目  →", lambda: self.openrow(self.list.currentRow()), "strong"),
        )

    def recent(self):
        self.files = []
        self.list.clearSpans()
        self.list.setRowCount(0)
        for path in sorted(
            PROJECTS.glob("*/project.json"), key=lambda x: x.stat().st_mtime, reverse=True
        ):
            try:
                d = load(path)
                t = dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d   %H:%M")
                trrow(
                    self.list,
                    [
                        d["name"],
                        TYPES[d["kind"]],
                        len(d["photos"]),
                        sum(a["status"] == "待复核" for p in d["photos"] for a in p["obs"]),
                        t,
                    ],
                )
                self.files.append(path)
            except Exception as e:
                self.status.setText("项目读取失败 " + str(e))
        if self.files:
            self.list.selectRow(0)
        else:
            trrow(self.list, ["还没有项目。点击上方“打开合成示例”体验复核。", "", "", "", ""])
            self.list.setSpan(0, 0, 1, 5)
            self.list.item(0, 0).setFlags(Qt.NoItemFlags)

    def create(self, k):
        name, ok = QInputDialog.getText(self, "新建" + TYPES[k] + "项目", "项目名称")
        if ok and name.strip():
            self.activate(newproject(name.strip(), k))

    def openfile(self):
        path = selectfile(self, "选择工作站项目", "工作站 (project.json)", str(PROJECTS))
        if path:
            self.activate(load(path))

    def openrow(self, n):
        if 0 <= n < len(self.files):
            self.activate(load(self.files[n]))

    def activate(self, d):
        if self.busy:
            return tell(self, "请等待任务结束再切换项目")
        if d.get("schema") != 1 or not re.fullmatch("[a-f0-9]{32}", d["id"]):
            raise ValueError("项目文件不匹配")
        if self.d and self.d["id"] != d["id"]:
            self.persist()
        if any(m.get("architecture")!="InspectNet-1" for m in d.get("models",[])):
            return tell(self,"此项目包含不兼容的外部模型。请新建项目并导入照片与 LabelMe 标注。")
        self.d = d
        self.undoes = []
        self.p = None
        self.tool = ""
        self.tie = {"v": [], "t": []}
        self.active = "v"
        self.model.reset_project()
        self.tasks.reset_project()
        self.report.reset_project()
        for c in self.canv.values():
            c.showfile("")
        self.edit.setChecked(False)
        self.tools.hide()
        self.reg.hide()
        self.projectTitle.setText(TYPES[d["kind"]] + "   /   " + d["name"][:14])
        self.projectTitle.setToolTip(d["name"])
        self.persist()
        self.go(1)

    def demo(self):
        if self.busy:
            return tell(self, "请先等待后台任务结束。")
        for path in self.files:
            d = load(path)
            if d.get("demo") and d["photos"]:
                self.activate(d)
                self.inspect(0)
                return
        from examples import make_demo
        demo = make_demo()
        self.activate(demo)
        self.inspect(0)

    def new_sample(self):
        if self.busy:
            return tell(self, "请先等待后台任务完成。")
        if not self.d or not self.d.get("demo"):
            return tell(self, "请先打开合成示例，训练一个模型后回到项目页。")
        demo = self.d
        folder = home(demo) / "Synthetic"
        p = picture(folder / "Kite_05_V.png", folder / "Kite_05_T.png", zone="C")
        if not all(Path(p[k]).is_file() for k in "vt"):
            return tell(self, "请检查合成示例照片是否完整。")
        p["hom"] = [[1,0,0],[0,1,0],[0,0,1]]
        project = newproject("SpanKite · 合成新图", 0)
        project.update(photos=[p], mode=1, models=copy.deepcopy(demo["models"]), cats=copy.deepcopy(demo["cats"]))
        self.activate(project)
        self.go(2)

    def persist(self):
        if not self.d:
            return
        self.d["modified"] = stamp()
        save(home(self.d) / "project.json", self.d)
        self.status.setText(
            "已保存    /    "
            + self.d["name"]
            + "     ·     "
            + dt.datetime.now().strftime("%H:%M:%S")
            + "     ·     "
            + str(home(self.d))
        )

    def go(self, i):
        if i and not self.d:
            i = 0
        if i == 3 and not self.d["photos"]:
            i = 1
        if self.stack.currentIndex() == 3 and i != 3:
            self.choose("")
            self.tie = {"v": [], "t": []}
        for j, b in enumerate(self.navs):
            b.setEnabled(j == 0 or self.d is not None)
            b.setChecked(i == j)
        self.stack.setCurrentIndex(i)
        if i == 0:
            self.recent()
        elif i == 1:
            self.refphotos()
        elif i == 3:
            self.refresh()
        elif i in (2, 4):
            self.tasks.refresh()
        elif i == 5:
            self.model.refresh()
        elif i == 6:
            self.report.refresh()

    def make_photos(self):
        l = self.pages[1]
        row(
            l,
            lab("照片管理", "hero"),
            None,
            btn("类别管理", self.categories),
            btn("导入标注目录", self.import_labels),
            btn("导入照片", self.import_photos, "main"),
        )
        self.summary = lab("", "hint")
        l.addWidget(self.summary)
        self.pt = table(["可见光照片", "红外照片", "分组", "配对状态", "标记", "复核"])
        for i, width in enumerate([270, 270, 165, 168, 64]):
            self.pt.setColumnWidth(i, width)
        self.pt.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.pt.currentCellChanged.connect(
            lambda n, c, prior, old: self.d.update(idx=n) if self.d and n >= 0 else None
        )
        self.pt.cellDoubleClicked.connect(lambda n, c: self.inspect(n))
        l.addWidget(self.pt, 1)
        row(
            l,
            btn("调整分组", self.zone),
            btn("配对 / 重连", self.relink),
            btn("移出项目", self.remove_photo),
            btn("导出 LabelMe", self.export_labels),
            None,
            btn("智能检测", lambda: self.go(2)),
            btn("进入复核  →", lambda: self.inspect(self.pt.currentRow()), "strong"),
        )

    def refphotos(self):
        d = self.d
        self.pt.blockSignals(True)
        self.pt.setRowCount(0)
        for p in d["photos"]:
            state = "已配准" if p["hom"] else p.get("warn") or ("待配准" if p["v"] and p["t"] else "单图")
            trrow(
                self.pt,
                [
                    Path(p["v"]).name or "—",
                    Path(p["t"]).name or "—",
                    p["zone"],
                    state,
                    len(p["obs"]),
                    "已复核" if p.get("verified") else "待复核",
                ],
            )
        self.summary.setText(
            f"{len(d['photos'])} 组照片    ·    {sum(bool(p['v'] and p['t']) for p in d['photos'])} 对双图    ·    分组依据：{groupname(d['kind'])}     ·     双击照片可编辑标注"
        )
        if d["photos"]:
            self.pt.selectRow(d["idx"])
        self.pt.blockSignals(False)

    def import_photos(self):
        dlg, l = dialog(self, "导入照片", 690)
        l.addWidget(
            lab(
                "可分别选择目录或单张照片。对同目录的 DJI 照片，点击“混合目录”按 _V、_T 区分。",
                "hint",
                True,
            )
        )
        paths = [[], []]
        edits = [QLineEdit(), QLineEdit()]

        def choose(i, folder):
            if folder:
                f = selectdir(dlg, "选择图像目录")
            else:
                f = QFileDialog.getOpenFileNames(
                    dlg,
                    "选择图像",
                    str(Path.home()),
                    "图片 (*.jpg *.jpeg *.png *.bmp *.tif *.tiff)",
                    options=QFileDialog.DontUseNativeDialog,
                )[0]
            if not f:
                return
            paths[i] = image_files(f) if folder else f
            edits[i].setText(f"{len(paths[i])} 张  " + str(f if folder else f[0]))

        def mix():
            f = selectdir(dlg, "选择混合目录")
            if not f:
                return
            allfiles = image_files(f)
            for i, s in enumerate("vt"):
                paths[i] = [v for v in allfiles if Path(v).stem.lower().endswith("_" + s)]
                edits[i].setText(f"{len(paths[i])} 张  " + f)

        for i, edit in enumerate(edits):
            edit.setReadOnly(True)
            row(
                l,
                lab(VIEWS[i]),
                edit,
                btn("选目录", partial(choose, i, True)),
                btn("选照片", partial(choose, i, False)),
            )
        zone = QLineEdit()
        zone.setPlaceholderText(groupname(self.d["kind"]) + "，训练时按此分组隔离样本")
        row(l, lab("分组"), zone, btn("混合目录", mix))
        if not finish(dlg, l, "检查并导入"):
            return
        existing = {str(Path(p[s])).casefold() for p in self.d["photos"] for s in "vt" if p[s]}
        valid = [
            [f for f in arr if str(Path(f)).casefold() not in existing and Path(f).stat().st_size > 0]
            for arr in paths
        ]
        if not any(valid):
            return tell(self, "未找到新图像。检查重复路径和零字节文件。")
        if set(valid[0]) & set(valid[1]):
            return tell(self, "同一文件不能同时作为可见光和红外数据，请使用混合目录。")
        group = zone.text().strip() or "未分组"
        photos = pair_paths(*valid, group)
        old = len(self.d["photos"])
        self.d["photos"].extend(photos)
        self.d["idx"] = old
        self.persist()
        self.refphotos()
        tell(
            self,
            f"新增 {len(photos)} 组，单图 {sum(not (p['t'] and p['v']) for p in photos)} 组，需核对 {sum('warn' in p for p in photos)} 组。跳过重复或空文件 {sum(map(len,paths))-sum(map(len,valid))} 张。",
        )

    def rows(self):
        return sorted(i.row() for i in self.pt.selectionModel().selectedRows())

    def zone(self):
        s, ok = QInputDialog.getText(self, "调整所选组", groupname(self.d["kind"]))
        if ok and s.strip():
            for i in self.rows():
                self.d["photos"][i]["zone"] = s.strip()
            self.persist()
            self.refphotos()

    def relink(self):
        n = self.pt.currentRow()
        if n < 0:
            return
        p = self.d["photos"][n]
        side, ok = QInputDialog.getItem(self, "重连原图", "选择影像", VIEWS, 0, False)
        if not ok:
            return
        s = "vt"[VIEWS.index(side)]
        f = selectfile(self, "选择对应照片", "照片 (*.jpg *.png *.jpeg *.bmp *.tif)")
        if not f:
            return
        if any(Path(q[k]) == Path(f) for q in self.d["photos"] for k in "vt"):
            return tell(self, "该图已在项目中。请先核对重复项。")
        if p[s] and any(o["s"] == s for o in p["obs"]):
            if Path(p[s]).stem != Path(f).stem or not ask(
                self, "仅当新路径指向同一原图时可以保留标注。确认是同一张照片？"
            ):
                return
        p[s] = f
        p["hom"] = None
        p["verified"] = False
        p.pop("warn", None)
        p.pop("ties", None)
        self.undoes = []
        self.persist()
        self.refphotos()

    def remove_photo(self):
        rows = self.rows()
        if rows and ask(self, "从项目移出所选照片组及其标注？原图不动，修改前的项目将保留快照。"):
            self.archive()
            for i in reversed(rows):
                del self.d["photos"][i]
            self.d["idx"] = 0
            self.p = None
            self.undoes = []
            self.persist()
            self.refphotos()

    def archive(self):
        if self.d:
            save(home(self.d) / "版本" / f"{stamp()}.json", self.d)

    def import_labels(self):
        src = selectdir(self, "选择一套 LabelMe 标注目录")
        if not src:
            return
        by = {}
        for f in Path(src).rglob("*.json"):
            by.setdefault(f.stem.lower(), []).append(f)
        self.archive()
        n = 0
        problem = []
        for p in self.d["photos"]:
            for s in "vt":
                k = Path(p[s]).stem.lower()
                if not p[s] or k not in by:
                    continue
                try:
                    if len(by[k]) != 1:
                        raise ValueError("同名文件冲突，请选择单一标注子目录")
                    if any(o["s"] == s for o in p["obs"]):
                        raise ValueError("已存在标注，跳过")
                    size = QImageReader(p[s]).size()
                    n += read_labels(self.d, p, s, by[k][0], (size.width(), size.height()))
                except Exception as e:
                    problem.append(k + " " + str(e))
        self.undoes = []
        self.persist()
        self.refphotos()
        tell(
            self,
            "导入标记 "
            + str(n)
            + " 条，异常或跳过 "
            + str(len(problem))
            + " 项。\n"
            + "\n".join(problem[:5]),
        )

    def export_labels(self):
        target = home(self.d) / "标注导出" / stamp()
        for p in self.d["photos"]:
            for s in "vt":
                if not p[s]:
                    continue
                size = QImageReader(p[s]).size()
                if not size.isValid():
                    raise ValueError("无法读取 " + p[s])
                data = labelme(self.d, p, s, (size.width(), size.height()))
                data["imagePath"] = p[s]
                save(target / p["id"] / s / (Path(p[s]).stem + ".json"), data)
        if target.exists():
            open_local(str(target))

    def categories(self):
        dlg, l = dialog(self, "病害类别与训练范围", 830)
        dlg.resize(830, 615)
        c = copy.deepcopy(self.d["cats"])
        l.addWidget(
            lab(
                "标识与旧模型绑定。删除会停用当前类别，保留历史标注。双击文字可修改显示编号或名称。",
                "hint",
                True,
            )
        )
        t = table(["训练", "启用", "固定标识", "编号", "显示名称", "颜色"])
        t.setEditTriggers(QAbstractItemView.DoubleClicked)
        for i, w in enumerate([58, 58, 193, 68, 197]):
            t.setColumnWidth(i, w)
        l.addWidget(t)

        def insert(k):
            a = c[k]
            i = t.rowCount()
            trrow(t, ["", "", k, a["code"], a["name"], ""])
            for col, key in enumerate(["train", "active"]):
                cb = QCheckBox()
                cb.setChecked(a[key])
                t.setCellWidget(i, col, cb)
            t.item(i, 2).setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            b = btn("选择")
            t.setCellWidget(i, 5, b)

            def update():
                b.setStyleSheet("background:" + a["color"] + ";color:white")

            def color():
                v = QColorDialog.getColor(
                    QColor(a["color"]), dlg, options=QColorDialog.DontUseNativeDialog
                )
                if v.isValid():
                    a["color"] = v.name()
                    update()

            b.clicked.connect(color)
            update()

        def add():
            s, ok = QInputDialog.getText(dlg, "新增类别", "名称")
            if ok and s.strip():
                k = "custom_" + uid()[:10]
                c[k] = category(k, s.strip(), len(c))
                insert(k)
                t.scrollToBottom()

        for k in c:
            insert(k)

        def off():
            if t.currentRow() >= 0:
                t.cellWidget(t.currentRow(), 1).setChecked(False)

        row(l, btn("新增类别", add), btn("删除选中类别", off), None)
        while finish(dlg, l, "保存类别"):
            for i, (k, a) in enumerate(c.items()):
                a.update(
                    name=t.item(i, 4).text().strip(),
                    code=t.item(i, 3).text().strip(),
                    train=t.cellWidget(i, 0).isChecked(),
                    active=t.cellWidget(i, 1).isChecked(),
                )
            active = [v for v in c.values() if v["active"]]
            if (
                not active
                or any(not a["name"] or not a["code"] for a in active)
                or any(len({a[k] for a in active}) < len(active) for k in ["code", "name"])
            ):
                tell(self, "至少启用一类，名称和编号须非空且各自唯一。")
                return
            self.archive()
            self.d["cats"] = c
            self.persist()
            if self.stack.currentIndex() == 3:
                self.refresh()
            if self.stack.currentIndex() == 4:
                self.tasks.refresh()
            return

    def make_review(self):
        l = self.pages[3]
        self.pos = lab("", "hint")
        self.grid = btn("九宫格", self.repaint_views)
        self.labels = btn("编号", self.repaint_views)
        for b in [self.grid, self.labels]:
            b.setCheckable(True)
            b.setChecked(True)
        self.edit = btn("编辑标注", self.edit_toggle)
        self.edit.setCheckable(True)
        row(
            l,
            lab("双图复核", "hero"),
            self.pos,
            None,
            self.grid,
            self.labels,
            self.edit,
            btn("影像配准", self.tie_mode),
            btn("复位", self.resetview),
        )
        self.tools = QWidget()
        l.addWidget(self.tools)
        bar = layout(self.tools, True)
        self.selcat = combo([])
        self.selcat.setMinimumWidth(152)
        bar.addWidget(self.selcat)
        self.toolbtn = {}
        for tool, text in [
            ("", "选择"),
            ("rectangle", "矩形 R"),
            ("polygon", "多边形 P"),
            ("linestrip", "折线 L"),
        ]:
            b = btn(text, partial(self.choose, tool))
            b.setCheckable(True)
            bar.addWidget(b)
            self.toolbtn[tool] = b
        for name, fn in [
            ("改类", self.relabel),
            ("删除", self.remove_obs),
            ("撤销", self.undo),
            ("类别管理", self.categories),
            ("导入 JSON", self.add_json),
            ("识别蓝框", self.blue),
        ]:
            bar.addWidget(btn(name, fn))
        bar.addStretch()
        self.tools.hide()
        self.reg = QWidget()
        l.addWidget(self.reg)
        a = layout(self.reg, True)
        a.addWidget(
            lab("两侧按相同顺序各点 ≥4 个分散的同名点，推荐另加独立核验点。右键撤销一点。", "hint", True),
            1,
        )
        for n, f in [
            ("自动匹配", self.match),
            ("计算配准", self.register),
            ("重选", self.tie_mode),
            ("退出", lambda: self.choose("")),
        ]:
            a.addWidget(btn(n, f))
        self.reg.hide()
        centerrow = row(l)
        self.canv = {}
        self.titles = {}
        self.frames = {}
        for s, n in zip("vt", VIEWS):
            w, r = card(m=10)
            centerrow.addWidget(w, 1)
            self.frames[s] = w
            self.titles[s] = lab("", "hint")
            row(r, lab(n, "big"), self.titles[s], None, btn("放大 ↗", partial(self.enlarge, s)))
            c = Canvas(self, s)
            r.addWidget(c, 1)
            self.canv[s] = c
        side, h = card(m=12)
        side.setFixedWidth(279)
        centerrow.addWidget(side)
        row(h, lab("关联复核", "big"), None, btn("查找关联", self.suggest))
        self.oblist = QListWidget()
        self.oblist.setSelectionMode(QAbstractItemView.MultiSelection)
        self.oblist.itemSelectionChanged.connect(self.highlight)
        h.addWidget(self.oblist, 1)
        self.detail = lab("", "hint", True)
        self.detail.setMinimumHeight(50)
        h.addWidget(self.detail)
        h.addWidget(btn("确认合并", partial(self.decide, "合并"), "main"))
        row(
            h,
            btn("确认 / 独立", partial(self.decide, "独立")),
            btn("待核查", partial(self.decide, "待核查")),
            btn("排除", partial(self.decide, "已排除")),
        )
        row(h, btn("撤销", self.undo), btn("定位", lambda: self.go(5)), btn("标定", self.scale))
        self.filelabel = lab("", "hint", True)
        self.filelabel.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.done = btn("完成复核并下一组", self.verify, "strong")
        bar = row(
            l,
            self.filelabel,
            btn("‹ 上一组", partial(self.change, -1)),
            btn("下一组 ›", partial(self.change, 1)),
            self.done,
        )
        bar.setStretch(0, 1)
        l.setStretch(l.indexOf(centerrow), 1)

    def inspect(self, n):
        if not 0 <= n < len(self.d["photos"]):
            return
        self.d["idx"] = n
        self.go(3)

    def change(self, delta):
        if self.p:
            self.inspect(max(0, min(self.d["idx"] + delta, len(self.d["photos"]) - 1)))

    def obs(self, s):
        return [a for a in self.p["obs"] if a["s"] == s] if self.p else []

    def selected(self):
        if not self.p:
            return []
        keys = {i.data(Qt.UserRole) for i in self.oblist.selectedItems()}
        return [a for a in self.p["obs"] if a["id"] in keys]

    def sizes(self):
        return {s: (c.pic.width(), c.pic.height()) for s, c in self.canv.items() if not c.pic.isNull()}

    def repaint_views(self):
        for c in self.canv.values():
            c.update()

    def refresh(self):
        n = self.d["idx"]
        p = self.d["photos"][n]
        if self.p is not p:
            self.choose("")
            self.p = p
            self.undoes = []
            self.active = "v" if p["v"] else "t"
            for s in "vt":
                self.frames[s].setVisible(bool(p[s]))
                self.canv[s].showfile(p[s])
        self.pos.setText(
            f"第 {n+1} / {len(self.d['photos'])} 组   ·   "
            + ("已复核" if p["verified"] else "待复核")
            + "    "
            + ("已配准" if p.get("hom") else p.get("warn", ""))
        )
        self.filelabel.setText(Path(p["v"] or p["t"]).stem + "    /    " + p["zone"])
        self.filelabel.setToolTip(p["v"] + "\n" + p["t"])
        self.keys = [k for k, v in self.d["cats"].items() if v["active"]]
        idx = self.selcat.currentIndex()
        self.selcat.clear()
        self.selcat.addItems([cat(self.d, k)["name"] for k in self.keys])
        self.selcat.setCurrentIndex(max(0, min(idx, len(self.keys) - 1)))
        for s, (w, h) in self.sizes().items():
            self.titles[s].setText(f"{w} × {h}")
        self.oblist.blockSignals(True)
        self.oblist.clear()
        for a in p["obs"]:
            size = self.sizes().get(a["s"])
            where = grid(a, size) if size else "无图"
            text = (
                title(self.d, a)
                + "    "
                + a["status"]
                + "\n"
                + ("可见光" if a["s"] == "v" else "红外")
                + "  ·  "
                + where
                + "  ·  "
                + (
                    "已关联"
                    if a["case"] and sum(b["case"] == a["case"] for b in p["obs"]) > 1
                    else SHAPES[a["shape"]]
                )
            )
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, a["id"])
            it.setToolTip(a["id"] + "\n" + a["src"] + "\n" + a.get("case", ""))
            pm = QPixmap(10, 10)
            pm.fill(QColor(cat(self.d, a["k"])["color"]))
            it.setIcon(QIcon(pm))
            self.oblist.addItem(it)
        self.oblist.blockSignals(False)
        self.highlight()

    def highlight(self):
        z = self.selected()
        if len(z) == 1:
            a = z[0]
            self.active = a["s"]
            area = geom_area(a)
            scale = self.p["scale"].get(self.active, 0)
            desc = a["src"] + ("   %.1f%%" % (100 * a["conf"]) if a["conf"] is not None else "")
            if area is not None:
                desc += ("\n框内 " if a["shape"] == "rectangle" else "\n轮廓 ") + f"{area:.0f} px²"
                if scale:
                    desc += f" ≈ {area*scale**2/1e6:.4f} m²"
            self.detail.setText(desc[:92])
        else:
            self.detail.setText(
                f"已选 {len(z)} 条，确认后合并计为一处。"
                if z
                else "点选标记，可多选。滚轮缩放，按住 Alt 拖动平移。"
            )
        self.repaint_views()

    def pick(self, a, more=False):
        if not more:
            self.oblist.clearSelection()
        for i in range(self.oblist.count()):
            it = self.oblist.item(i)
            if it.data(Qt.UserRole) == a["id"]:
                it.setSelected(True)
                self.oblist.scrollToItem(it)
                break

    def checkpoint(self):
        self.undoes = (self.undoes + [copy.deepcopy(self.p)])[-35:]

    def commit(self):
        self.model.undo = []
        self.p["verified"] = False
        self.persist()
        self.refresh()

    def undo(self):
        if not self.p:
            return
        if self.canv[self.active].tmp:
            self.canv[self.active].tmp.pop()
            self.repaint_views()
            return
        if self.undoes:
            self.p.clear()
            self.p.update(self.undoes.pop())
            self.persist()
            self.refresh()
        else:
            self.status.setText("当前照片没有可撤销的操作")

    def changed(self, a):
        a["point"] = None
        a.pop("locreason", None)
        a["status"] = "待复核"
        a["case"] = ""
        if a["src"] != "人工标注":
            a["src"] = "人工修订"
            a["conf"] = None

    def remove_obs(self):
        sel = self.selected()
        if sel:
            self.checkpoint()
            for a in sel:
                self.p["obs"].remove(a)
            self.commit()

    def relabel(self):
        z = self.selected()
        if not z or self.selcat.currentIndex() < 0:
            return
        self.checkpoint()
        k = self.keys[self.selcat.currentIndex()]
        for a in z:
            if k == a["k"]:
                continue
            a["n"] = 1 + max([b["n"] for b in self.obs(a["s"]) if b["k"] == k] + [0])
            a["k"] = k
            self.changed(a)
        self.commit()

    def drawn(self, s, pts):
        self.checkpoint()
        k = self.keys[self.selcat.currentIndex()]
        a = add_obs(self.d, self.p, s, k, pts, self.tool)
        self.commit()
        self.pick(a)

    def decide(self, how):
        z = self.selected()
        if not z or (how == "合并" and len(z) < 2):
            return tell(self, "请先选中相应记录，合并需要至少两条。")
        self.checkpoint()
        set_case(z, how)
        self.commit()

    def verify(self):
        if any(a["status"] not in ["已确认", "已排除"] for a in self.p["obs"]):
            return tell(self, "还有待核查的标记，请先确认、合并或排除。")
        if not self.sizes() or any(self.p[s] and s not in self.sizes() for s in "vt"):
            return tell(self, "图像不完整，需重连原图。")
        if not any(a["status"] == "已确认" for a in self.p["obs"]) and not ask(
            self, "确认已逐图核查无目标，并作为负样本？"
        ):
            return
        self.p["verified"] = True
        self.p["review_time"] = stamp()
        self.persist()
        self.change(1)

    def resetview(self):
        for s in "vt":
            self.frames[s].setVisible(bool(self.p and self.p[s]))
            self.canv[s].reset()

    def enlarge(self, s):
        if not self.p:
            return
        self.active = s
        other = "t" if s == "v" else "v"
        if self.p[other]:
            self.frames[other].setVisible(not self.frames[other].isVisible())

    def edit_toggle(self):
        self.choose("")
        self.tools.setVisible(self.edit.isChecked())

    def choose(self, k):
        self.tool = k
        self.tie = {"v": [], "t": []}
        for c in self.canv.values():
            c.tmp = []
            c.drag = None
            c.update()
            c.setCursor(Qt.CrossCursor if k else Qt.ArrowCursor)
        for item, b in self.toolbtn.items():
            b.setChecked(k == item)
        if k in SHAPES:
            self.edit.setChecked(True)
            self.tools.show()
        self.reg.setVisible(k == "tie")
        if k in ("polygon", "linestrip"):
            self.status.setText("左键逐点绘制，右键或回车结束，Ctrl+Z 撤销点，Esc 取消")

    def tie_mode(self):
        if len(self.sizes()) != 2:
            return tell(self, "配准需要可见光与红外两张有效照片。")
        self.edit.setChecked(False)
        self.tools.hide()
        self.resetview()
        self.choose("tie")

    def match(self):
        from align import matches

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            pairs = matches(self.p["v"], self.p["t"])
        finally:
            QApplication.restoreOverrideCursor()
        if not pairs:
            return tell(
                self,
                "未找到足够可靠的跨影像特征。请选择同一平面的角点等可辨认位置，手动给出至少 4 对对应点。",
            )
        pairs = pairs[:60]
        self.tie = {"t": [p[0] for p in pairs], "v": [p[1] for p in pairs]}
        self.repaint_views()
        self.register()

    def register(self):
        import numpy as np, cv2

        v = self.tie["v"]
        t = self.tie["t"]
        if len(t) != len(v) or len(t) < 4:
            return tell(self, "两侧点数须一致且不少于四组。")
        H, mask = cv2.findHomography(np.array(t), np.array(v), cv2.RANSAC, 6)
        if H is None or mask.sum() < 4 or not np.isfinite(H).all() or abs(np.linalg.det(H)) < 1e-9:
            return tell(self, "点位退化，需重新选择。")
        err = np.linalg.norm(np.array(project_pts(t, H)) - np.array(v), axis=1)
        w, h = self.sizes()["v"]
        i, j = self.sizes()["t"]
        for pts, ww, hh in [(t, i, j), (v, w, h)]:
            if cv2.contourArea(cv2.convexHull(np.float32(pts))) < ww * hh * 0.01:
                return tell(self, "控制点过于集中，请覆盖更大区域。")
        if err.max() > max(8, w * 0.005):
            return tell(self, "控制点误差过大，请重新选择。")
        dlg, l = dialog(self, "配准预览 · 可见光与红外叠加", 760)
        imgs = []
        for s in "vt":
            imgs.append(cv2.imdecode(np.fromfile(self.p[s], np.uint8), 129))
        scale = min(710 / w, 415 / h)
        sz = int(w * scale), int(h * scale)
        vis = cv2.resize(imgs[0], sz)
        mat = np.diag([scale, scale, 1]) @ H
        ir = cv2.warpPerspective(imgs[1], mat, sz)
        valid = cv2.warpPerspective(np.ones((j, i), np.uint8), mat, sz)
        if valid.mean() < 0.07:
            return tell(self, "有效重叠不足，请重选控制点。")
        img = cv2.addWeighted(vis, 0.5, ir, 0.5, 0)
        img[valid == 0] = vis[valid == 0]
        prev = lab()
        prev.setPixmap(QPixmap.fromImage(QImage(img.data, *sz, img.strides[0], QImage.Format_BGR888)))
        l.addWidget(prev)
        l.addWidget(
            lab(
                f"控制点最大残差 {err.max():.1f} px，非独立验证。请检查重叠区，深度变化处可能错位。",
                "hint",
                True,
            )
        )
        if not finish(dlg, l, "确认配准"):
            return
        self.checkpoint()
        self.p.update(hom=H.tolist(), ties=self.tie, reg_error=float(err.max()))
        for a in self.obs("t"):
            if a.get("point", {}) and a["point"]["method"] == "自动":
                a["point"] = None
        self.choose("")
        self.commit()
        self.suggest()

    def suggest(self):
        if not self.p["hom"] or len(self.sizes()) != 2:
            return tell(self, "请先完成影像配准。也可直接多选两侧记录，人工确认关联。")
        pairs = associate(self.p, self.sizes())
        if not pairs:
            return tell(self, "没有找到位置接近的待复核记录。")
        _, a, b = pairs[0]
        self.pick(a)
        self.pick(b, True)
        self.detail.setText("位置接近，建议对照原图。仅人工确认后才合并。")

    def add_json(self):
        s = self.active
        if not self.p[s]:
            return
        path = selectfile(self, "选择当前图的标注文件", "标注 (*.json)", str(Path(self.p[s]).parent))
        if path:
            self.checkpoint()
            read_labels(self.d, self.p, s, path, self.sizes()[s])
            self.commit()

    def scale(self):
        dlg, l = dialog(self, "当前照片的投影尺度")
        l.addWidget(
            lab("按本张图的有效标定填写，0 代表未知。不同拍摄距离或裁切方式须分别标定。", "hint", True)
        )
        fields = {}
        for s in self.sizes():
            f = num(self.p["scale"].get(s, 0), 100000, 6)
            fields[s] = f
            row(l, lab("可见光" if s == "v" else "红外"), f, lab("毫米 / 像素"))
        if finish(dlg, l):
            self.checkpoint()
            self.p["scale"] = {s: f.value() for s, f in fields.items()}
            self.persist()
            self.highlight()

    def blue(self):
        import numpy as np, cv2

        if not self.p["t"]:
            return tell(self, "需选择带人工闭合蓝框的红外 PNG。")
        path = selectfile(self, "选择与红外照片同尺寸的人工蓝框图", "蓝框 (*.png)")
        if not path:
            return
        mat = cv2.imdecode(np.fromfile(path, np.uint8), 129)
        if mat is None or mat.shape[:2][::-1] != self.sizes().get("t"):
            return tell(self, "图像与红外原图尺寸不符。")
        ink = np.all(mat == [255, 174, 16], axis=2).astype(np.uint8)
        n, labmap, stats, _ = cv2.connectedComponentsWithStats(1 - ink, connectivity=4)
        h, w = ink.shape
        mask = np.zeros_like(ink)
        for j in range(1, n):
            x, y, r, b, pix = stats[j]
            if x > 0 and y > 0 and x + r < w and y + b < h and pix >= 4:
                mask[labmap == j] = 1
        mask |= cv2.dilate(mask, np.ones((5, 5), np.uint8)) & ink
        polys = [
            cv2.approxPolyDP(c, 1, True).reshape(-1, 2).tolist()
            for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
            if len(c) > 2
        ]
        if not polys:
            return tell(self, "未找到标准蓝色 RGB(16,174,255) 闭合区域，请手动绘制。")
        if not ask(self, f"按同图并集导入 {len(polys)} 个区域？请确认图像内容与当前红外图相符。"):
            return
        self.checkpoint()
        for pts in polys:
            add_obs(
                self.d,
                self.p,
                "t",
                self.keys[self.selcat.currentIndex()],
                pts,
                "polygon",
                "人工蓝框",
                bluefile=path,
            )
        self.commit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "tasks") and self.stack.currentIndex() == 2:
            if not hasattr(self, "delay"):
                self.delay = QTimer(self)
                self.delay.setSingleShot(True)
                self.delay.timeout.connect(self.tasks.show_previews)
            self.delay.start(170)

    def closeEvent(self, event):
        if self.busy:
            tell(self, "请先停止任务或等待完成。")
            event.ignore()
            return
        if self.d:
            self.persist()
        event.accept()


def launch():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)

    def error(t, e, tb):
        trace = "".join(traceback.format_exception(t, e, tb))
        (WORK / "last_error.txt").write_text(trace, encoding="utf-8")
        if sys.stderr:
            print(trace, file=sys.stderr, flush=True)
        QMessageBox.warning(
            None, "操作未完成", str(e)[:490] + "\n详细信息见 " + str(WORK / "last_error.txt")
        )

    sys.excepthook = error
    from PyQt5.QtNetwork import QLocalSocket, QLocalServer

    key = "SpanKite." + VERSION
    channel = QLocalSocket()
    channel.connectToServer(key)
    if channel.waitForConnected(250):
        channel.write(b"show")
        channel.waitForBytesWritten(250)
        return 0
    server = QLocalServer()
    if not server.listen(key):
        raise RuntimeError("无法初始化工作站窗口，请确认已有窗口是否正在打开")
    win = Studio()

    def raise_existing():
        other = server.nextPendingConnection()
        if other:
            other.disconnectFromServer()
            other.deleteLater()
        if win.isMinimized():
            win.showNormal()
        win.raise_()
        win.activateWindow()

    server.newConnection.connect(raise_existing)
    win.showMaximized()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(launch())
