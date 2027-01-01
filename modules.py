from widgets import *
from collections import Counter
import subprocess


class TaskPages:
    def __init__(self, h):
        self.h = h
        self.proc = None
        l = h.pages[2]
        row(l, lab("智能检测", "hero"), None, btn("进入复核  →", lambda: h.go(3), "strong"))
        _, a = card(l)
        row(
            a,
            lab("识别模式"),
            self.make_combo("mode", MODES),
            lab("输入范围"),
            self.make_combo("scope", ["当前照片组", "全部照片组"]),
            None,
        )
        self.mode.currentIndexChanged.connect(self.refresh)
        self.model = combo([])
        self.model.setMinimumWidth(290)
        self.cut = num(0.6, 1, 2)
        self.cut.setSingleStep(0.05)
        row(
            a,
            lab("权重版本"),
            self.model,
            lab("研究模型阈值"),
            self.cut,
            None,
            btn("导入研究权重", self.importmodel),
        )
        self.desc = lab("", "hint", True)
        a.addWidget(self.desc)
        row(
            a,
            self.make_btn("detect", "开始检测", self.infer),
            btn("停止", self.stop),
            None,
            btn("选择照片", lambda: h.go(1)),
        )
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText("任务日志将在这里显示。首次加载模型可能需要数十秒。")
        self.log.setMaximumHeight(115)
        self.previews = []
        center = row(l)
        for label in VIEWS:
            w, col = card(m=12)
            center.addWidget(w, 1)
            col.addWidget(lab(label, "big"))
            im = lab()
            im.setAlignment(Qt.AlignCenter)
            im.setMinimumHeight(110)
            im.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
            im.setStyleSheet("background:#162c3a;color:#b6cdd6;border-radius:5px")
            col.addWidget(im, 1)
            self.previews.append(im)
        l.setStretch(l.indexOf(center), 1)
        l.addWidget(self.log)
        self.model.currentIndexChanged.connect(self.set_threshold)
        self.model.activated.connect(self.remember_model)
        l = h.pages[4]
        row(
            l,
            lab("训练与评估", "hero"),
            None,
            btn("训练教程", self.training_guide),
            btn("设置训练类别", h.categories),
            btn("查看任务目录", lambda: open_local(str(WORK))),
        )
        _, b = card(l)
        self.epochs = sbox(10, 3000)
        self.res = combo(["256", "384", "512", "640"], 1)
        row(
            b,
            lab("训练模式"),
            self.make_combo("training", MODES),
            lab("留出分组"),
            self.make_combo("hold", []),
            lab("轮数"),
            self.epochs,
            lab("输入边长"),
            self.res,
            None,
        )
        self.engine = combo(["分割研究模型 · 支持融合及单图"])
        self.engine.setMinimumWidth(328)
        self.review_policy = combo(["仅已复核", "直接训练（含待复核）"])
        self.review_policy.setMinimumWidth(216)
        self.hold.setMinimumWidth(185)
        row(
            b,
            lab("训练引擎"),
            self.engine,
            lab("人工复核"),
            self.review_policy,
            None,
        )
        for field in (self.training, self.review_policy, self.engine):
            field.currentIndexChanged.connect(self.update_training)
        self.hold.currentIndexChanged.connect(self.training_counts)
        self.traindesc = lab("", "hint", True)
        b.addWidget(self.traindesc)
        b.addWidget(
            lab(
                "直接训练使用已有标注和候选，跳过待核查、已排除及未复核空图。“免复核训练”可按置信度筛选候选。",
                "hint",
                True,
            )
        )
        row(
            b,
            btn("训练新版本", self.train, "main"),
            btn("免复核训练", self.train_pseudo, "strong"),
            btn("停止任务", self.stop),
            None,
            btn("评估选中版本", self.evaluate),
            btn("查看指标", self.stats),
        )
        self.models = table(["模式与版本", "分辨率", "训练组数", "留出样本", "留出分组", "平均 IoU"])
        self.models.setColumnWidth(0, 300)
        self.models.setColumnWidth(4, 180)
        l.addWidget(self.models, 1)
        self.trainlog = QPlainTextEdit()
        self.trainlog.setReadOnly(True)
        self.trainlog.setMaximumHeight(145)
        l.addWidget(self.trainlog)
        self.scope.currentIndexChanged.connect(self.refresh)

    def remember_model(self, i):
        if 0 <= i < len(self.options):
            choice = self.options[i]
            self.h.d.setdefault("preferred_models", {})[str(self.mode.currentIndex())] = (
                choice["file"] if choice else "legacy"
            )
            self.h.persist()

    def set_threshold(self, i):
        active = (
            0 <= i < len(self.options)
            and self.options[i]
            and self.options[i]["architecture"] == "InspectNet-1"
        )
        self.cut.setEnabled(bool(active))
        if active:
            self.cut.setValue(self.options[i]["cut"])

    def show_previews(self):
        if self.h.stack.currentIndex() != 2:
            return
        p = self.h.d["photos"][self.h.d["idx"]] if self.h.d["photos"] else None
        for label, s in zip(self.previews, "vt"):
            if not p or not p[s]:
                label.setText("暂无照片，请从照片管理导入")
                continue
            rd = QImageReader(p[s])
            rd.setScaledSize(rd.size().scaled(label.size(), Qt.KeepAspectRatio))
            px = QPixmap.fromImage(rd.read())
            if px.isNull():
                label.setText("照片不可读，请重连原图")
            else:
                label.setPixmap(px)

    def make_combo(self, k, x):
        c = combo(x)
        setattr(self, k, c)
        return c

    def make_btn(self, k, t, f):
        b = btn(t, f, "main")
        setattr(self, k, b)
        return b

    def reset_project(self):
        self.log.clear()
        self.trainlog.clear()
        self.scope.blockSignals(True)
        self.scope.setCurrentIndex(0)
        self.scope.blockSignals(False)
        self.mode.blockSignals(True)
        self.mode.setCurrentIndex(self.h.d.get("mode", 0))
        self.mode.blockSignals(False)
        self.training.setCurrentIndex(self.mode.currentIndex())
        self.review_policy.setCurrentIndex(0)
        self.hold.clear()
        self.engine.setCurrentIndex(0)

    def refresh(self):
        d = self.h.d
        if not d:
            return
        m = self.mode.currentIndex()
        d["mode"] = m
        self.model.blockSignals(True)
        self.model.clear()
        self.options = []
        for rec in sorted(reversed(d["models"]), key=lambda r: bool(r.get("pseudo"))):
            if rec["mode"] == m and rec.get("architecture") == "InspectNet-1":
                self.model.addItem(rec["name"])
                self.options.append(rec)
        if not self.options:
            self.model.addItem("暂无匹配权重")
        preferred = d.get("preferred_models", {}).get(str(m))
        for i, opt in enumerate(self.options):
            if (opt["file"] if opt else "legacy") == preferred:
                self.model.setCurrentIndex(i)
                break
        self.model.blockSignals(False)
        self.set_threshold(self.model.currentIndex())
        QTimer.singleShot(30, self.show_previews)
        self.photos = d["photos"] if self.scope.currentIndex() else d["photos"][d["idx"] : d["idx"] + 1]
        valid = sum(
            bool(p["hom"] and p["v"] and p["t"]) if not m else bool(p["v" if m == 1 else "t"])
            for p in self.photos
        )
        info = f"可处理 {valid} / {len(self.photos)} 组    ·    "
        if not self.options:
            info += "当前模式未配置权重。可先训练、导入同类研究模型或手动切换模式。"
        elif m == 0:
            info += "共同使用两张照片，候选显示在可见光图上。未配准组将跳过。"
        elif d["kind"] == 1:
            info += "道路项目需使用匹配的道路模型。输出仅供人工核查。"
        else:
            info += "候选可直接用于训练。正式统计前请复核。"
        if self.photos and self.scope.currentIndex() == 0:
            info += "\n当前组    " + Path(self.photos[0]["v"] or self.photos[0]["t"]).name
        self.desc.setText(info)
        self.detect.setEnabled(bool(valid and self.options and not self.h.busy))
        self.update_training()
        self.models.setRowCount(0)
        for r in d["models"]:
            scores = [a["IoU"] for a in r["metrics"].values() if a["IoU"] is not None]
            trrow(
                self.models,
                [
                    r["name"],
                    r["res"],
                    r["training"],
                    r["samples"],
                    r["hold"],
                    f"{sum(scores)/len(scores):.3f}" if scores else "未覆盖",
                ],
            )
        if d["models"]:
            self.models.selectRow(len(d["models"]) - 1)

    def training_guide(self):
        guide = ROOT / "docs" / "guide.html"
        if not guide.is_file():
            return tell(self.h, "请检查安装包中的 docs/guide.html。")
        open_local(str(guide))

    def update_training(self):
        d = self.h.d
        if not d:
            return
        self.training_keys = [k for k, c in d["cats"].items() if c["active"] and c["train"]]
        self.training_rows = training_rows(
            d, self.training.currentIndex(), self.training_keys, self.review_policy.currentIndex() == 1
        )
        zones = sorted({p["zone"] for p in self.training_rows})
        prior = self.hold.currentText()
        self.hold.blockSignals(True)
        self.hold.clear()
        self.hold.addItems(zones)
        if prior in zones:
            self.hold.setCurrentText(prior)
        self.hold.blockSignals(False)
        self.training_counts()

    def training_counts(self):
        if not self.h.d or not hasattr(self, "training_rows"):
            return
        rows = self.training_rows
        hold = self.hold.currentText()
        n = sum(p["zone"] == hold for p in rows)
        pending = sum(a["status"] == "待复核" for p in rows for a in p["obs"])
        names = "、".join(self.h.d["cats"][k]["name"] for k in self.training_keys)
        text = f"训练 {len(rows)-n} 组   ·   留出 {n} 组   ·   含待复核标注 {pending} 条   ·   类别  {names or '未选'}"
        if not rows and not self.review_policy.currentIndex():
            text = "当前没有符合条件的已复核样本。已有标注可将“人工复核”改为“直接训练（含待复核）”。"
        elif self.engine.currentIndex() and any(a["shape"] != "polygon" for p in rows for a in p["obs"]):
            text += "。当前含非多边形标注，矩形请用分割研究模型。"
        self.traindesc.setText(text)

    def importmodel(self):
        path = selectfile(
            self.h, "选择本工作站 model.json 与同目录 model.pt", "模型描述 (model.json)", str(PROJECTS)
        )
        if not path:
            return
        r = load(path)
        file = Path(path).with_suffix(".pt")
        if (
            r.get("architecture") != "InspectNet-1"
            or r.get("kind") != self.h.d["kind"]
            or not file.exists()
        ):
            return tell(self.h, "不是同类项目的完整研究权重。")
        for key in r["keys"]:
            if key not in self.h.d["cats"]:
                self.h.d["cats"][key] = r["cats"][key]
        r["file"] = str(file)
        self.h.d["models"].append(r)
        self.h.d.setdefault("preferred_models", {})[str(r["mode"])] = r["file"]
        self.h.persist()
        self.mode.setCurrentIndex(r["mode"])
        self.refresh()

    def logtext(self, t):
        for panel in [self.log, self.trainlog]:
            panel.appendPlainText(t.rstrip())
        if t.strip():
            self.h.status.setText("任务    /    " + t.strip().splitlines()[-1][:105])

    def start(self, action, mode, **kw):
        h = self.h
        if h.busy:
            return tell(h, "已有任务正在运行。")
        h.persist()
        self.folder = WORK / "runs" / stamp()
        self.action = action
        self.m = mode
        self.req = dict(action=action, mode=mode, project=copy.deepcopy(h.d), **kw)
        save(self.folder / "request.json", self.req)
        self.logtext("开始  ·  " + self.folder.name)
        self.proc = QProcess(h)
        self.proc.setWorkingDirectory(str(self.folder))
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.finished.connect(self.finished)
        py = sys.executable
        if os.name == "nt" and Path(py).name.lower() == "pythonw.exe":
            py = str(Path(py).with_name("python.exe"))
        self.proc.start(py, ["-B", "-X", "utf8", "-u", str(ROOT / "jobs.py"), str(self.folder)])
        if not self.proc.waitForStarted(3000):
            return tell(h, "无法启动计算环境 " + self.proc.errorString())
        h.busy = True
        self.stopped = False
        self.detect.setEnabled(False)

    def read(self):
        self.logtext(bytes(self.proc.readAllStandardOutput()).decode("utf-8", "replace"))

    def stop(self):
        if self.h.busy and ask(self.h, "停止本次后台任务？已完成的原始标注保持不变。"):
            self.stopped = True
            self.proc.kill()

    def finished(self, code, status):
        h = self.h
        h.busy = False
        self.refresh()
        if self.stopped:
            self.logtext("任务已停止")
            return
        if code or not (self.folder / "result.json").exists():
            msg = (
                load(self.folder / "error.json")["error"]
                if (self.folder / "error.json").exists()
                else "进程退出 " + str(code)
            )
            self.logtext("任务失败：" + msg)
            return tell(h, msg[:500])
        result = load(self.folder / "result.json")
        d = h.d
        h.archive()
        if self.action in ("original", "predict"):
            ps = {p["id"]: p for p in d["photos"]}
            n = 0
            skipped = []
            prev = {p["id"]: p for p in self.req["photos"]}
            src = MODES[self.m] + (" · 原模型" if self.action == "original" else " · 研究模型")
            if (self.req.get("model") or {}).get("pseudo"):
                src = MODES[self.m] + " · 伪标签模型"
            for r in result:
                pid = r.pop("pid")
                p = ps.get(pid)
                if "error" in r:
                    skipped.append(r["error"])
                    continue
                if not p or any(p[k] != prev[pid][k] for k in ("v", "t", "hom")):
                    skipped.append("源组发生变化")
                    continue
                if any(
                    a.get("runmodel") == self.req["version"]
                    and a["pts"] == r["pts"]
                    and a["k"] == r["k"]
                    and a["s"] == r["s"]
                    for a in p["obs"]
                ):
                    continue
                add_obs(
                    d,
                    p,
                    r.pop("s"),
                    r.pop("k"),
                    r.pop("pts"),
                    source=src,
                    runmodel=self.req["version"],
                    batch=self.folder.name,
                    **r,
                )
                n += 1
            msg = f"新增待复核候选 {n} 条，异常 {len(skipped)} 项。" + "  ".join(skipped[:2])
            h.undoes = []
            h.p = None
        elif self.action == "train":
            d["models"].append(result)
            if result.get("direct"):
                self.mode.setCurrentIndex(self.m)
                msg = "直接训练完成，已保存独立版本。请在智能检测中选择“" + result["name"] + "”。标注复核状态保持不变。"
            elif result.get("pseudo"):
                msg = (
                    "伪标签训练完成，已保存独立版本。请在智能检测选择“"
                    + result["name"]
                    + "”。指标仅表示与伪标签的一致性。"
                )
                self.mode.setCurrentIndex(self.m)
            else:
                d.setdefault("preferred_models", {})[str(self.m)] = result["file"]
                self.mode.setCurrentIndex(self.m)
                msg = "训练完成，已为当前模式选中新版本。可在训练评估页查看指标。"
        elif self.action == "evaluate":
            msg = "留出分组评估完成"
            self.metrics(result)
        d["history"].append(
            dict(
                job=self.action,
                run=str(self.folder),
                mode=self.m,
                summary=msg,
                version=self.req.get("version", ""),
            )
        )
        h.persist()
        self.refresh()
        self.logtext(msg)
        if h.stack.currentIndex() in (1, 3, 5, 6):
            h.go(h.stack.currentIndex())
        tell(h, msg)

    def infer(self):
        if not self.options:
            return
        r = self.options[self.model.currentIndex()]
        m = self.mode.currentIndex()
        targets = [
            p
            for p in self.photos
            if (p["hom"] and p["v"] and p["t"] if m == 0 else p["v" if m == 1 else "t"])
        ]
        if not targets:
            return
        self.start(
            "predict",
            m,
            model=r,
            photos=targets,
            version=r["file"],
            cut=self.cut.value(),
        )

    def train_pseudo(self):
        from pseudo_dialog import PseudoDialog

        if self.h.busy:
            return tell(self.h, "请先等待当前任务结束。")
        dlg = PseudoDialog(self.h)
        if dlg.exec_() == QDialog.Accepted:
            self.start("train", **dlg.parameters())

    def train(self):
        self.update_training()
        direct = self.review_policy.currentIndex() == 1
        if not self.training_keys:
            return tell(self.h, "请先设置训练类别。")
        if self.hold.count() < 2:
            hint = "请检查标注、分组、训练模式和类别。" if direct else "已有待复核标注可选择“直接训练（含待复核）”。"
            return tell(self.h, "需要至少两个有可用样本的独立分组。" + hint)
        hold = self.hold.currentText()
        covered = {a["k"] for p in self.training_rows if p["zone"] != hold for a in p["obs"]}
        missing = [self.h.d["cats"][k]["name"] for k in self.training_keys if k not in covered]
        if missing:
            return tell(self.h, "训练组缺少以下类别，请调整留出分组或取消勾选：" + "、".join(missing))
        note = ("会使用待复核标注，包括未按置信度筛选的模型候选。指标仅代表与现有标注的一致性。"
                if direct else "仅使用已完成复核的照片。")
        if not ask(self.h, f"{self.review_policy.currentText()}，留出“{hold}”。{self.traindesc.text()}\n{note}\n确认开始训练？"):
            return
        self.start(
            "train",
            self.training.currentIndex(),
            direct=direct,
            hold=self.hold.currentText(),
            epochs=self.epochs.value(),
            res=int(self.res.currentText()),
            cut=self.cut.value(),
        )

    def evaluate(self):
        i = self.models.currentRow()
        if i >= 0:
            r = self.h.d["models"][i]
            if r.get("pseudo"):
                return self.metrics(r)
            if self.hold.currentText() != r["hold"] or self.training.currentIndex() != r["mode"] or bool(
                self.review_policy.currentIndex()
            ) != bool(r.get("direct")):
                policy = "直接训练（含待复核）" if r.get("direct") else "仅已复核"
                return tell(self.h, f"请按原版本选择 {MODES[r['mode']]}、{policy}、留出分组 {r['hold']}。")
            self.start("evaluate", r["mode"], model=r, hold=r["hold"], cut=r["cut"])

    def stats(self):
        i = self.models.currentRow()
        if i >= 0:
            self.metrics(self.h.d["models"][i])

    def metrics(self, r):
        dlg, l = dialog(
            self.h, ("伪标签一致性 · " if r.get("pseudo") else "分割评估 · ") + r["hold"], 740
        )
        if r.get("direct"):
            l.addWidget(lab(f"直接训练 · 留出组含 {r.get('pending_holdout', 0)} 条待复核标注。结果表示与现有标注的像素一致性，不能作为现场准确率。", "tag", True))
        if r.get("pseudo"):
            l.addWidget(
                lab(
                    "留出组也来自模型推断。以下为训练结束时记录的像素一致性，不代表真实检测精度。",
                    "tag",
                    True,
                )
            )
        t = table(["类别", "IoU", "精确率", "召回率", "误检像素"])
        t.setColumnWidth(0, 175)
        l.addWidget(t)
        for k, z in r["metrics"].items():
            trrow(
                t,
                [self.h.d["cats"].get(k, {}).get("name", k)]
                + [
                    z[v] if z[v] != None else "—"
                    for v in ("IoU", "precision", "recall", "false_positive_pixels")
                ],
            )
        l.addWidget(
            lab("样本数 " + str(r["samples"]) + "   ·   按像素统计，未覆盖类别不计入平均 IoU。", "hint")
        )
        if "losses" in r:
            l.addWidget(
                lab(
                    "每轮损失（最近 12 轮）   " + "  ".join(f"{v:.4f}" for v in r["losses"][-12:]),
                    "hint",
                    True,
                )
            )
            l.addWidget(btn("查看权重与完整记录", lambda: open_local(str(Path(r["file"]).parent))))
        dlg.resize(740, 460)
        dlg.exec_()


class Surface(QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.data = None
        self.press = None
        self.markers = []
        self.setMinimumWidth(350)
        self.setMinimumHeight(240)
        self.setCursor(Qt.OpenHandCursor)
        self.reset()

    def reset(self):
        self.yaw = 0.0
        self.pitch = 0.55
        self.zoom = 1.0
        self.shift = [0.0, 0.0]
        self.update()

    def orient(self, a, b):
        self.reset()
        self.yaw = a
        self.pitch = b
        self.update()

    def load(self, file):
        import trimesh, numpy as np

        scene = trimesh.load(str(file), force="scene", process=False)
        geo = scene.dump()
        total = sum(len(m.faces) for m in geo if hasattr(m, "faces"))
        pts = []
        colors = []
        if total == 0:
            raise ValueError("需要三角网格模型")
        for m in geo:
            if not hasattr(m, "faces") or not len(m.faces):
                continue
            count = max(200, round(720000 * len(m.faces) / total))
            xyz, ids = trimesh.sample.sample_surface(m, count, seed=21)
            # Orthographic preview samples points on triangles. Each selectable point retains its model coordinates.
            face = m.triangles[ids]
            normal = np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0])
            shade = np.abs(normal @ np.array([0.25, 0.4, 0.85])) / (
                np.linalg.norm(normal, axis=1) + 1e-12
            )
            color = np.clip((0.46 + 0.54 * shade[:, None]) * [168, 192, 201], 0, 255)
            try:
                if m.visual.kind == "texture" and m.visual.uv is not None:
                    uv = m.visual.uv[m.faces[ids]]
                    bc = trimesh.triangles.points_to_barycentric(face, xyz)
                    raw = m.visual.material.to_color((uv * bc[:, :, None]).sum(1))
                    if np.ndim(raw) == 2:
                        color = raw[:, :3]
                elif m.visual.kind in ("vertex", "face"):
                    color = m.visual.face_colors[ids, :3]
            except (ValueError, AttributeError, TypeError, IndexError):
                pass
            pts.append(xyz)
            colors.append(color.astype("uint8"))
        coords = np.vstack(pts)
        self.middle = (coords.max(0) + coords.min(0)) / 2
        self.length = max(np.ptp(coords, axis=0).max(), 1e-5)
        self.data = (coords - self.middle).astype("float32")
        self.colors = np.vstack(colors)
        self.reset()

    def paintEvent(self, ev):
        q = QPainter(self)
        q.fillRect(self.rect(), QColor("#132b3a"))
        q.setPen(Qt.white)
        if self.data is None:
            q.drawText(self.rect(), Qt.AlignCenter, "载入 GLB / PLY / OBJ 三角网格，选中记录后手动补点")
            q.end()
            return
        import numpy as np

        w, h = self.width(), self.height()
        c = math.cos(self.yaw)
        s = math.sin(self.yaw)
        a = math.cos(self.pitch)
        b = math.sin(self.pitch)
        self.R = np.float32([[c, -s, 0], [s * b, c * b, -a], [s * a, c * a, b]]).T
        self.factor = min(w * 0.88, h * 1.14) / self.length * self.zoom
        self.ori = np.float32([w / 2 + self.shift[0], h / 2 + self.shift[1]])
        step = 5 if self.press else 1
        points = self.data[::step] @ self.R
        screen = (points[:, :2] * self.factor + self.ori).astype("int32")
        xx, yy = screen.T
        visible = np.flatnonzero((xx >= 0) & (yy >= 0) & (xx < w) & (yy < h))
        idx = visible[np.argsort(points[visible, 2])]
        canvas = np.empty((h, w, 3), np.uint8)
        canvas[:] = [19, 43, 58]
        self.buffer = np.full((h, w), -1, np.int32)
        y, x = yy[idx], xx[idx]
        self.buffer[y, x] = idx * step
        if self.zoom > 1.7 or self.press:
            for dy, dx in [(0, 1), (1, 0), (1, 1)]:
                canvas[(y + dy).clip(0, h - 1), (x + dx).clip(0, w - 1)] = self.colors[idx * step]
        canvas[y, x] = self.colors[idx * step]
        q.drawImage(0, 0, QImage(canvas.data, w, h, w * 3, QImage.Format_RGB888))
        q.setRenderHint(QPainter.Antialiasing)
        self.markers = []
        occupied = set()
        labels = []
        selected = self.owner.lst.currentRow()
        ordered = sorted(enumerate(self.owner.items), key=lambda item: item[0] != selected)
        for i, (_, o) in ordered:
            pt = o.get("point")
            if not pt:
                continue
            pos = QPointF(
                *(((np.asarray(pt["xyz"]) - self.middle) @ self.R)[:2] * self.factor + self.ori)
            )
            if not self.rect().contains(pos.toPoint()):
                continue
            on = selected == i
            color = QColor(cat(self.owner.h.d, o["k"])["color"])
            q.setPen(QPen(Qt.white, 2))
            q.setBrush(color)
            rad = 8 if on else 5
            if pt["method"] == "人工":
                q.drawRect(QRectF(pos.x() - rad, pos.y() - rad, rad * 2, rad * 2))
            else:
                q.drawEllipse(pos, rad, rad)
            self.markers.append((QRectF(pos.x() - 8, pos.y() - 8, 16, 16), i))
            # Only the caption moves when observations share one location.
            text = q.fontMetrics().elidedText(title(self.owner.h.d, o), Qt.ElideMiddle, 152)
            width = q.fontMetrics().horizontalAdvance(text) + 16
            for dy in (-32, 9, -64, 41, -96, 73):
                placed = False
                for dx in (18, -width - 18):
                    rect = QRectF(pos.x() + dx, pos.y() + dy, width, 24)
                    if not self.rect().adjusted(2, 32, -2, -2).contains(rect.toAlignedRect()):
                        continue
                    cells = {
                        (x, y)
                        for x in range(int(rect.left() / 8), int(rect.right() / 8) + 1)
                        for y in range(int(rect.top() / 8), int(rect.bottom() / 8) + 1)
                    }
                    if occupied.isdisjoint(cells):
                        occupied.update(cells)
                        labels.append((rect, pos, color, text, on, i))
                        placed = True
                        break
                if placed:
                    break
        for rect, pos, color, text, on, i in labels:
            q.setPen(QPen(Qt.white if on else color, 2 if on else 1))
            q.drawLine(pos, rect.center())
        for rect, pos, color, text, on, i in labels:
            q.setPen(QPen(Qt.white, 2 if on else 1))
            q.setBrush(color)
            q.drawRoundedRect(rect, 4, 4)
            q.setPen(Qt.black if color.lightnessF() > 0.62 or color.green() > 185 else Qt.white)
            q.drawText(rect, Qt.AlignCenter, text)
            self.markers.append((rect, i))
        q.setPen(QColor("#d1e3ea"))
        q.drawText(16, 27, "左键旋转    右键平移    滚轮缩放    ·    模型表面采样预览")
        q.end()

    def wheelEvent(self, e):
        self.zoom = min(40.0, max(0.2, self.zoom * 1.2 ** (e.angleDelta().y() / 120)))
        self.update()

    def mousePressEvent(self, e):
        self.press = e.pos()
        self.initial = e.pos()

    def mouseMoveEvent(self, e):
        if not self.press:
            return
        delta = e.pos() - self.press
        self.press = e.pos()
        if e.buttons() & Qt.RightButton:
            self.shift[0] += delta.x()
            self.shift[1] += delta.y()
        else:
            self.yaw += delta.x() * 0.008
            self.pitch += delta.y() * 0.008
        self.update()

    def mouseReleaseEvent(self, e):
        self.press = None
        self.update()
        if self.data is None or (e.pos() - self.initial).manhattanLength() > 4:
            return
        if not self.owner.edit.isChecked():
            for v, i in reversed(self.markers):
                if v.contains(e.localPos()):
                    self.owner.lst.setCurrentRow(i)
                    return
            return
        import numpy as np

        x, y = e.x(), e.y()
        buf = self.buffer
        left = max(x - 5, 0)
        top = max(y - 5, 0)
        iy, ix = np.where(buf[top : y + 6, left : x + 6] >= 0)
        if not len(iy):
            return tell(self, "未选中模型表面，请放大或调整视角后重试。")
        k = np.argmin((iy + top - y) ** 2 + (ix + left - x) ** 2)
        i = buf[iy[k] + top, ix[k] + left]
        self.owner.put((self.data[i] + self.middle).tolist())


class ModelView:
    def __init__(self, h):
        self.h = h
        self.items = []
        self.path = ""
        self.undo = []
        l = h.pages[5]
        row(
            l,
            lab("三维定位", "hero"),
            None,
            btn("合成桥梁", lambda: self.open(str(ROOT / "examples" / "bridge.obj"))),
            btn("打开模型", self.choose),
        )
        self.info = lab("", "hint", True)
        l.addWidget(self.info)
        a = row(l)
        self.view = Surface(self)
        a.addWidget(self.view, 1)
        w, b = card(m=12)
        w.setFixedWidth(318)
        a.addWidget(w)
        row(b, lab("影像记录", "big"), None, btn("回到原图", self.back))
        self.lst = QListWidget()
        b.addWidget(self.lst, 1)
        self.lst.currentRowChanged.connect(self.detail)
        self.msg = lab("", "hint", True)
        b.addWidget(self.msg)
        self.edit = btn("手动补点 / 修改位置", self.editmode)
        self.edit.setCheckable(True)
        b.addWidget(self.edit)
        row(b, btn("撤销补点", self.revert), btn("移除位置", lambda: self.put(None)))
        b.addWidget(
            lab(
                "颜色对应病害类别，方点表示人工定位。单击标签选择，双击列表回到原图。",
                "hint",
                True,
            )
        )
        self.lst.itemDoubleClicked.connect(lambda _: self.back())
        row(
            l,
            btn("复位", self.view.reset),
            btn("顶面", lambda: self.view.orient(0, math.pi / 2)),
            btn("底面", lambda: self.view.orient(0, -math.pi / 2)),
            btn("左侧", lambda: self.view.orient(0, 0)),
            btn("右侧", lambda: self.view.orient(math.pi, 0)),
            None,
            btn("导出四视图", self.four),
        )
        l.setStretch(l.indexOf(a), 1)

    def reset_project(self):
        self.path = ""
        self.view.data = None
        self.undo = []
        self.edit.setChecked(False)
        self.editmode()

    def refresh(self, focus=None):
        h = self.h
        self.items = [(p, a) for p in h.d["photos"] for a in p["obs"] if a["status"] != "已排除"]
        self.lst.blockSignals(True)
        self.lst.clear()
        n = 0
        for i, (p, o) in enumerate(self.items):
            pt = o.get("point")
            label = pt["method"] + "定位" if pt else o.get("locreason", "未定位")
            item = QListWidgetItem(title(h.d, o) + "    " + label + "\n" + Path(p[o["s"]]).stem)
            pm = QPixmap(10, 10)
            pm.fill(QColor(cat(h.d, o["k"])["color"]))
            item.setIcon(QIcon(pm))
            item.setToolTip(o["id"])
            self.lst.addItem(item)
            if focus == o["id"] or (not focus and o in h.selected()):
                n = i
        self.lst.blockSignals(False)
        mesh = h.d["mesh"]
        if mesh != self.path:
            self.view.data = None
            if mesh:
                QApplication.setOverrideCursor(Qt.WaitCursor)
                try:
                    self.view.load(mesh)
                    self.path = mesh
                finally:
                    QApplication.restoreOverrideCursor()
        self.info.setText(
            (Path(mesh).name if mesh else "未加载模型")
            + "    ·    "
            + str(len(self.items))
            + " 条记录    ·    已定位 "
            + str(sum(bool(o.get("point")) for p, o in self.items))
            + " 条    ·    点位仅用于复核，不能单独推算面积"
        )
        self.lst.setCurrentRow(n)
        self.detail()

    def detail(self, *_):
        i = self.lst.currentRow()
        self.view.update()
        if i < 0:
            self.msg.setText("请先在复核页添加标注。")
            return
        p, o = self.items[i]
        pt = o.get("point")
        self.msg.setText(
            "模型局部坐标    " + ", ".join(f"{v:.3f}" for v in pt["xyz"])
            if pt
            else "未定位    " + o.get("locreason", "可选择已有模型补点")
        )

    def editmode(self):
        self.view.setCursor(Qt.CrossCursor if self.edit.isChecked() else Qt.OpenHandCursor)

    def put(self, xyz):
        n = self.lst.currentRow()
        if n < 0:
            return tell(self.h, "请先选中一条标注记录。")
        p, o = self.items[n]
        self.undo.append((o["id"], o.get("point")))
        o["point"] = dict(xyz=xyz, method="人工", time=stamp()) if xyz else None
        self.edit.setChecked(False)
        self.editmode()
        self.h.undoes = []
        self.h.persist()
        self.refresh(o["id"])

    def revert(self):
        if not self.undo:
            return
        k, pt = self.undo.pop()
        for p, o in self.items:
            if o["id"] == k:
                o["point"] = pt
        self.h.undoes = []
        self.h.persist()
        self.refresh(k)

    def back(self):
        i = self.lst.currentRow()
        if i < 0:
            return
        p, o = self.items[i]
        self.h.inspect(self.h.d["photos"].index(p))
        self.h.pick(o)

    def choose(self):
        f = selectfile(self.h, "打开本地模型", "三角网格 (*.glb *.ply *.obj)", str(Path.home()))
        if f:
            self.open(f)

    def open(self, f):
        if not Path(f).exists():
            raise FileNotFoundError(f)
        if f != self.h.d["mesh"]:
            if any(a.get("point") for p, a in self.items) and not ask(
                self.h, "切换坐标系会清除本项目当前点位，先保存一份项目快照。确认切换？"
            ):
                return
            self.h.archive()
            self.undo = []
            self.h.undoes = []
            for p in self.h.d["photos"]:
                for o in p["obs"]:
                    o["point"] = None
                    o.pop("locreason", None)
            self.h.d["mesh"] = f
            self.h.d.pop("origin", None)
            self.h.persist()
        self.refresh()

    def four(self):
        if self.view.data is None:
            return tell(self.h, "请先加载三维模型。")
        output = home(self.h.d) / "四视图" / stamp()
        output.mkdir(parents=True)
        for name, y, p in [
            ("顶面", 0, math.pi / 2),
            ("底面", 0, -math.pi / 2),
            ("左侧", 0, 0),
            ("右侧", math.pi, 0),
        ]:
            self.view.orient(y, p)
            if not self.view.grab().save(str(output / (name + ".png"))):
                raise IOError("无法保存视图")
        self.view.reset()
        open_local(str(output))


class ReportPage:
    def __init__(self, h):
        self.h = h
        l = h.pages[6]
        row(
            l,
            lab("统计与报告", "hero"),
            None,
            btn("打开成果目录", lambda: open_local(str(home(h.d)))),
            btn("导出 Word / PDF / CSV", self.export, "main"),
        )
        self.summary = lab("", "big", True)
        l.addWidget(self.summary)
        self.t = table(
            ["所属分组", "分类编号", "图内方位", "状态", "病害编号", "标记来源", "面积估算", "定位"]
        )
        self.t.setColumnWidth(0, 154)
        self.t.setColumnWidth(1, 185)
        self.t.setColumnWidth(5, 168)
        l.addWidget(self.t, 1)
        self.t.cellDoubleClicked.connect(lambda i, j: self.jump(i))
        self.basis = lab("", "hint", True)
        l.addWidget(self.basis)
        l.addWidget(
            lab(
                "双击记录返回照片。已合并的多条观测按病害编号去重。各图投影面积可能重复，未标定仅列像素。",
                "hint",
                True,
            )
        )

    def reset_project(self):
        self.basis.clear()

    def refresh(self):
        from reports import entries, summary

        self.t.setRowCount(0)
        self.rows = entries(self.h.d)
        self.summary.setText(summary(self.h.d, self.rows))
        for r in self.rows:
            trrow(
                self.t,
                [
                    r[x]
                    for x in (
                        "分组",
                        "分类编号",
                        "图内方位",
                        "状态",
                        "病害编号",
                        "来源",
                        "投影面积 m²",
                        "定位",
                    )
                ],
            )
        self.basis.setText(self.h.d.get("bci", {}).get("brief", ""))

    def jump(self, i):
        a = self.rows[i]
        self.h.inspect(a["组序"] - 1)
        self.h.pick(next(o for o in self.h.p["obs"] if o["id"] == a["观测编号"]))

    def export(self):
        if not self.h.d["photos"]:
            return tell(self.h, "项目中没有照片。")
        from reports import export

        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            folder = export(self.h.d)
        finally:
            QApplication.restoreOverrideCursor()
        open_local(str(folder))
