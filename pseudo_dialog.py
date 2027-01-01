"""One explicit, separate experiment configuration. Defaults do not edit the project."""

from widgets import *
from pseudo import DEFAULT_KEYS, select, check_plan


class PseudoDialog(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.d = d = owner.d
        self.setWindowTitle("免复核训练")
        self.resize(738, 585)
        l = layout(self, m=20, space=12)
        row(l, lab("免复核训练", "hero"), None, lab("伪标签实验   /   单图分割研究模型", "tag"))
        l.addWidget(
            lab(
                "使用待复核的模型候选，保留原标注状态。筛掉无分数和低分候选，同类框交并比达到 0.70 时保留高分框。",
                "hint",
                True,
            )
        )
        wall = d["kind"] == 2
        self.mode = combo(["可见光识别", "红外识别"], int(wall))
        self.label_cut = num(0.40, 1, 2)
        self.label_cut.setSingleStep(0.05)
        self.label_cut.setMinimum(0.01)
        self.groups = combo([])
        self.groups.setMinimumWidth(152)
        row(
            l,
            lab("输入"),
            self.mode,
            None,
            lab("候选最低置信度"),
            self.label_cut,
            None,
            lab("留出分组"),
            self.groups,
        )
        self.epochs = sbox(10, 3000)
        self.res = combo(["256", "384", "512", "640"], 1)
        row(
            l,
            lab("训练轮数"),
            self.epochs,
            lab("输入边长"),
            self.res,
            None,
            lab("留出组仅做对照，不参与训练", "hint"),
        )
        self.boxes = {}
        self.keys = [k for k, c in d["cats"].items() if c["active"] and c["train"]]
        defaults = set(DEFAULT_KEYS[d["kind"]]) & set(self.keys)
        self.keys.sort(key=lambda k: k not in defaults)
        self.t = table(["参与训练", "类别", "训练候选", "留出候选"])
        self.t.setSelectionMode(QAbstractItemView.NoSelection)
        self.t.setColumnWidth(0, 108)
        self.t.setColumnWidth(1, 223)
        self.t.setColumnWidth(2, 160)
        self.t.verticalHeader().setDefaultSectionSize(33)
        self.t.setMinimumHeight(128)
        l.addWidget(self.t, 1)
        for i, k in enumerate(self.keys):
            trrow(self.t, ["", d["cats"][k]["name"], 0, 0])
            c = QCheckBox("选用")
            c.setStyleSheet("padding-left:12px;")
            c.setChecked(k in defaults or not defaults)
            self.t.setCellWidget(i, 0, c)
            self.boxes[k] = c
            c.toggled.connect(self.preview)
        self.overview = lab("", "tag", True)
        l.addWidget(self.overview)
        self.note = lab("", "hint", True)
        l.addWidget(self.note)
        self.go = btn("开始伪标签训练", self.accept, "main")
        row(
            l,
            lab("指标只描述与伪标签的一致性，不能代表实际检测精度。", "hint"),
            None,
            btn("取消", self.reject),
            self.go,
        )
        self.groups.currentIndexChanged.connect(self.preview)
        self.mode.currentIndexChanged.connect(self.update_groups)
        self.label_cut.valueChanged.connect(self.preview)
        self.update_groups()

    def update_groups(self):
        side = "t" if self.mode.currentIndex() else "v"
        options = sorted(
            {
                p["zone"]
                for p in self.d["photos"]
                if p[side] and p["zone"].strip() and p["zone"] != "未分组" and not p.get("verified")
            }
        )
        self.groups.blockSignals(True)
        self.groups.clear()
        self.groups.addItems(options)
        target = "B区2栋" if self.d["kind"] == 2 else "1029 航次207"
        if options:
            self.groups.setCurrentText(target if target in options else options[-1])
        self.groups.blockSignals(False)
        self.preview()

    def preview(self):
        hold = self.groups.currentText()
        mode = self.mode.currentIndex() + 1
        selected = [k for k, c in self.boxes.items() if c.isChecked()]
        cut = self.label_cut.value()
        _, all_scores, _ = select(self.d, mode, self.keys, cut, hold)
        for i, k in enumerate(self.keys):
            for col in (0, 1):
                self.t.item(i, col + 2).setText(str(all_scores[col][k]))
        rows, counts, _ = select(self.d, mode, selected, cut, hold)
        msg = check_plan(rows, counts, selected, self.d["cats"])
        if not self.keys:
            msg = "请先在“设置训练类别”启用需要的类别。"
        elif len(rows[0]) + len(rows[1]) == 0 and not sum(sum(x.values()) for x in all_scores):
            msg = "没有合适的候选。请检查模式、阈值和分组，或先在“智能检测”用已导入的模型生成候选。"
        elif self.groups.count() < 2:
            msg = "请在照片管理按独立区域分成至少两组。"
        self.overview.setText(
            f"预计训练 {len(rows[0])} 组    ·    留出 {len(rows[1])} 组    ·    采用 {sum(sum(c.values()) for c in counts)} 条候选"
        )
        self.note.setText(
            msg or "只用有入选候选的照片。系统会检查重复原图，请另核对不同分组是否拍到同一区域。"
        )
        self.note.setStyleSheet("color:#ac4918" if msg else "")
        self.go.setEnabled(not msg)

    def parameters(self):
        return dict(
            mode=self.mode.currentIndex() + 1,
            hold=self.groups.currentText(),
            epochs=self.epochs.value(),
            res=int(self.res.currentText()),
            cut=0.6,
            pseudo=True,
            label_cut=self.label_cut.value(),
            pseudo_keys=[k for k, c in self.boxes.items() if c.isChecked()],
        )
