"""Local project format and geometry in original (unrotated) image pixels."""

from pathlib import Path
import os, sys, uuid, json, datetime as dt, re, math, copy, csv

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf8").strip()
DEFAULT = Path.home() / "SpanKite"
if os.name == "nt" and Path("D:/").exists():
    DEFAULT = Path("D:/SpanKite") / Path.home().name
OUT = Path(os.environ.get("SPANKITE_HOME", DEFAULT)).expanduser().resolve() / VERSION
BASE = OUT
WORK = OUT / "cache"
PROJECTS = OUT / "projects"
os.environ["MPLBACKEND"] = "Agg"

def open_local(path):
    from PyQt5.QtCore import QUrl
    from PyQt5.QtGui import QDesktopServices
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(path).resolve()))):
        raise OSError(f"请手动打开 {path}")

for d in [WORK, PROJECTS, WORK / "temp", WORK / "cache"]:
    d.mkdir(exist_ok=True, parents=True)
for k in "TMP TEMP TMPDIR".split():
    os.environ[k] = str(WORK / "temp")
for (
    k
) in "YOLO_CONFIG_DIR TORCH_HOME MPLCONFIGDIR CUDA_CACHE_PATH XDG_CACHE_HOME HF_HOME NUMBA_CACHE_DIR".split():
    os.environ[k] = str(WORK / "cache")
os.environ.update(
    BRIDGE_CACHE_DIR=str(WORK / "cache"),
    CUDA_CACHE_DISABLE="1",
    PYTHONDONTWRITEBYTECODE="1",
    PYTHONUTF8="1",
    PYTHONNOUSERSITE="1",
    YOLO_OFFLINE="true",
    QT_AUTO_SCREEN_SCALE_FACTOR="1",
)


def uid():
    return uuid.uuid4().hex


def stamp():
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def save(p, data):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    q = p.with_name(p.name + "." + uid() + ".tmp")
    with q.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(q, p)


def home(d):
    if not re.fullmatch("[a-f0-9]{32}",d["id"]):
        raise ValueError("无效的项目编号")
    return PROJECTS / d["id"]


TYPES = ["桥梁", "普通道路", "外墙保温"]
MODES = ["融合识别", "可见光识别", "红外识别"]
VIEWS = ["可见光", "红外"]
SHAPES = {"rectangle": "矩形", "polygon": "多边形", "linestrip": "折线", "line": "线段"}
COLORS = [
    "#cf3035",
    "#1266d4",
    "#873cba",
    "#d35e06",
    "#097d70",
    "#974029",
    "#a06500",
    "#08729c",
    "#6247bc",
    "#ba3773",
    "#007c53",
    "#2763b5",
]
NAMES = dict(
    zip(
        "surface_crack pavement_crack alligator_crack concrete_spalling exposed_rebar rust_stain efflorescence wetspot honeycombing cavity coating_peeling surface_stain".split(),
        "表面裂缝 铺装裂缝 铺装龟裂 混凝土剥落 露筋 锈迹 泛碱析出 湿斑／渗水痕迹 蜂窝麻面 孔洞 涂层／饰面剥落 表面污渍".split(),
    )
)
WALL = dict(zip("hollow leakage crack bridge fall hole".split(), "空鼓 渗漏 裂缝 热桥 脱落 孔洞".split()))


def category(k, n, i=0):
    return dict(key=k, name=n, code=str(i + 1), color=COLORS[i % len(COLORS)], train=True, active=True)


def newproject(name, kind):
    return dict(
        id=uid(),
        name=name,
        kind=kind,
        cats={k: category(k, n, i) for i, (k, n) in enumerate((WALL if kind == 2 else NAMES).items())},
        photos=[],
        idx=0,
        models=[],
        history=[],
        modified=stamp(),
        schema=1,
        mesh="",
        mode=0,
    )


def cat(d, k):
    if k not in d["cats"]:
        d["cats"][k] = category(k, k, len(d["cats"]))
    return d["cats"][k]


def picture(v="", t="", zone="未分组"):
    return dict(id=uid(), v=str(v), t=str(t), zone=zone, obs=[], verified=False, scale={}, hom=None)


def add_obs(d, p, s, key, pts, shape="rectangle", source="人工标注", **extra):
    cat(d, key)
    n = max([o["n"] for o in p["obs"] if o["s"] == s and o["k"] == key] + [0]) + 1
    a = dict(
        id=uid(),
        s=s,
        k=key,
        n=n,
        pts=pts,
        shape=shape,
        src=source,
        status="待复核",
        case="",
        conf=None,
        point=None,
    )
    a.update(extra)
    p["obs"].append(a)
    p["verified"] = False
    return a


def box(a):
    xs, ys = zip(*a["pts"])
    return min(xs), min(ys), max(xs), max(ys)


def center(a):
    x, y, r, b = box(a)
    return ((x + r) / 2, (y + b) / 2)


def grid(a, size):
    x, y = center(a)
    w, h = size
    return ["左上", "正上", "右上", "左中", "中央", "右中", "左下", "正下", "右下"][
        max(0, min(2, int(y * 3 / h))) * 3 + max(0, min(2, int(x * 3 / w)))
    ]


def title(d, a):
    return cat(d, a["k"])["name"] + " " + str(a["n"]).zfill(2)


def geom_area(a):
    pts = a["pts"]
    if a["shape"] == "rectangle":
        x, y, r, b = box(a)
        return (r - x) * (b - y)
    if a["shape"] == "polygon":
        return abs(sum(x * v - u * y for (x, y), (u, v) in zip(pts, pts[1:] + pts[:1]))) / 2
    return None


def groupname(kind):
    return ["桥跨 / 构件", "路段", "楼栋 / 立面"][kind]


def pair_paths(vs, ts, zone):
    def info(f):
        b = re.sub("_[vt]$", "", Path(f).stem.lower())
        m = re.fullmatch(r"dji_(\d{14})_(\d+)", b)
        try:
            return b, dt.datetime.strptime(m[1], "%Y%m%d%H%M%S"), m[2]
        except (ValueError, TypeError):
            return b, None, ""

    from collections import defaultdict, Counter

    tv = defaultdict(list)
    by = defaultdict(list)
    cnt = Counter(info(v)[0] for v in vs)
    for t in ts:
        b, date, i = info(t)
        tv[b].append(t)
        if i:
            by[i].append((date, t))
    used = set()
    out = []
    for v in vs:
        b, date, i = info(v)
        matches = tv[b]
        loose = False
        if not matches and date:
            matches = [
                t for u, t in by[i] if abs((date - u).total_seconds()) <= 1 and not cnt[info(t)[0]]
            ]
            loose = True
        t = matches[0] if len(matches) == 1 and cnt[b] == 1 and matches[0] not in used else ""
        if t:
            used.add(t)
        p = picture(v, t, zone)
        if loose and t:
            p["warn"] = "拍摄时间相差 1 秒，待核对"
        if not t and matches:
            p["warn"] = "存在配对冲突"
        out.append(p)
    out.extend(picture("", t, zone) for t in ts if t not in used)
    return out


def read_labels(d, p, s, file, size):
    j = load(file)
    path = Path(p[s])
    if j.get("imagePath") and Path(j["imagePath"]).stem.casefold() != path.stem.casefold():
        raise ValueError("标注文件与照片名称不符")
    if (j.get("imageWidth") or size[0], j.get("imageHeight") or size[1]) != tuple(size):
        raise ValueError("标注和原图尺寸不一致")
    parsed = []
    for a in j["shapes"]:
        key = str(a["label"]).strip()
        if not key:
            raise ValueError("未填写类别")
        shape = a.get("shape_type", "polygon")
        points = [[float(x), float(y)] for x, y in a["points"]]
        if (
            shape not in SHAPES
            or len(points) < (3 if shape == "polygon" else 2)
            or (shape in ("rectangle", "line") and len(points) != 2)
        ):
            raise ValueError("不支持或无效的图形 " + shape)
        if any(not (0 <= x <= size[0] and 0 <= y <= size[1]) for x, y in points):
            raise ValueError("标注越界")
        key = next((k for k, c in d["cats"].items() if key in (c["name"], k)), key)
        parsed.append(
            (
                key,
                points,
                shape,
                {k: v for k, v in a.items() if k not in ["label", "points", "shape_type"]},
            )
        )
    for k, pts, shape, other in parsed:
        meta = j.get("inspection_classes", {}).get(k)
        if k not in d["cats"] and meta and isinstance(meta.get("name"), str):
            c = category(k, meta["name"], len(d["cats"]))
            if re.fullmatch(r"#[0-9a-fA-F]{6}", str(meta.get("color"))):
                c["color"] = meta["color"]
            d["cats"][k] = c
        add_obs(d, p, s, k, pts, shape, "导入标注", other=other)
    return len(parsed)


def labelme(d, p, s, size):
    items = []
    for a in p["obs"]:
        if a["s"] != s or a["status"] == "已排除":
            continue
        item = dict(group_id=None, flags={})
        item.update(a.get("other", {}))
        item.update(label=a["k"], shape_type=a["shape"], points=a["pts"])
        items.append(item)
    return dict(
        version="5.5.0",
        inspection_classes=d["cats"],
        flags={},
        imagePath=Path(p[s]).name,
        imageData=None,
        imageWidth=size[0],
        imageHeight=size[1],
        shapes=items,
    )


def project_pts(pts, H, inverse=False):
    import numpy as np

    m = np.asarray(H, float)
    if inverse:
        m = np.linalg.inv(m)
    a = np.c_[np.array(pts), np.ones(len(pts))] @ m.T
    if (np.abs(a[:, 2]) < 1e-9).any():
        raise ValueError("无效投影")
    return (a[:, :2] / a[:, 2:]).tolist()


def associate(p, sizes):
    if not p["hom"]:
        return []
    import numpy as np

    pairs = []
    for a in p["obs"]:
        if a["s"] != "t" or a["status"] != "待复核":
            continue
        x, y = project_pts([center(a)], p["hom"])[0]
        for b in p["obs"]:
            if b["s"] != "v" or b["status"] != "待复核":
                continue
            u, v = center(b)
            w, h = sizes["v"]
            distance = math.hypot((x - u) / w, (y - v) / h)
            if distance <= 0.055:
                pairs.append((distance, a, b))
    return sorted(pairs, key=lambda t: t[0])


def set_case(obs, how):
    joint = uid()
    for o in obs:
        o["status"] = "已确认" if how in ("合并", "独立") else how
        o["case"] = joint if how == "合并" else uid() if how == "独立" else ""


def image_files(folder):
    return sorted(
        [
            str(p)
            for p in Path(folder).rglob("*")
            if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")
        ]
    )


def training_rows(d, mode, keys, direct=False):
    """Shared UI/worker selection. Never promote observations or mutate the project."""
    allowed = {"已确认", "待复核"} if direct else {"已确认"}
    side = "t" if mode == 2 else "v"
    rows = []
    for p in d["photos"]:
        if not p[side] or (not mode and not (p["t"] and p["hom"])):
            continue
        if not direct and not p.get("verified"):
            continue
        obs = []
        for a in p["obs"]:
            if a["status"] not in allowed or a["k"] not in keys or (mode and a["s"] != side):
                continue
            other = a.get("other") or {}
            if any(v.get("excluded_from_training") for v in (a, other, other.get("flags") or {})):
                continue
            obs.append(a)
        # An unreviewed blank photo cannot establish a negative example.
        if obs or (p.get("verified") and all(a["status"] == "已排除" for a in p["obs"])):
            rows.append(dict(p, obs=obs))
    return rows


def training_info(rows, hold, direct):
    pending = [a for p in rows for a in p["obs"] if a["status"] == "待复核"]
    return dict(
        direct=direct,
        pending_labels=len(pending),
        unreviewed_photos=sum(not p.get("verified") for p in rows),
        metric_basis="留出组现有标注一致性" if direct else "留出组已复核标注",
        pending_holdout=sum(a["status"] == "待复核" for p in rows if p["zone"] == hold for a in p["obs"]),
    )
