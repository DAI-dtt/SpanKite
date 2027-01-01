"""Independent experiment on model proposals. Never edit stored labels or review status."""

from collections import Counter
from pathlib import Path
import math, hashlib
from core import box, geom_area, save

DEFAULT_KEYS = {
    0: ("coating_peeling", "surface_stain"),
    1: ("pavement_crack", "alligator_crack"),
    2: ("hollow", "crack", "leakage"),
}


def eligible(o):
    score = o.get("conf")
    src = o.get("src", "")
    meta = o.get("other") or {}
    return (
        o.get("status") == "待复核"
        and (src == "旧模型预标注" or src.endswith(" · 原模型") or src.endswith(" · 研究模型"))
        and not o.get("excluded_from_training")
        and not meta.get("flags", {}).get("excluded_from_training")
        and not meta.get("excluded_from_training")
        and isinstance(score, (float, int))
        and not isinstance(score, bool)
        and math.isfinite(score)
        and 0 <= score <= 1
    )


def geometry(o):
    pts = o.get("pts", [])
    try:
        if not (
            (o.get("shape") == "rectangle" and len(pts) == 2)
            or (o.get("shape") == "polygon" and len(pts) >= 3)
        ):
            return False
        return (
            all(math.isfinite(x) and math.isfinite(y) and min(x, y) >= 0 for x, y in pts)
            and geom_area(o) >= 1
        )
    except (ValueError, TypeError, OverflowError):
        return False


def overlap(a, b):
    l, t, r, u = box(a)
    x, y, z, w = box(b)
    s = max(0, min(r, z) - max(l, x)) * max(0, min(u, w) - max(t, y))
    return s / max((r - l) * (u - t) + (z - x) * (w - y) - s, 1e-10)


def select(d, mode, keys, threshold, hold):
    if mode not in (1, 2) or not 0 <= threshold <= 1:
        raise ValueError("免复核训练需选择单图模式和有效阈值。")
    side = "v" if mode == 1 else "t"
    active = {k for k, c in d["cats"].items() if c["active"] and c["train"]}
    if not set(keys) <= active or len(keys) != len(set(keys)):
        raise ValueError("类别表已变化，请重新设置训练类别。")
    result = [[], []]
    scores = [Counter(), Counter()]
    removed = Counter()
    for p in d["photos"]:
        if not p[side] or p.get("verified") or not p["zone"].strip() or p["zone"] == "未分组":
            continue
        items = []
        ignore = []
        for a in p["obs"]:
            if a["s"] != side or a["k"] not in keys:
                continue
            if not geometry(a):
                removed["无效或非面积图形"] += 1
                continue
            if not eligible(a) or a["conf"] < threshold:
                removed["非候选或低于阈值"] += 1
                if a["status"] != "已排除":
                    ignore.append(a)
                continue
            items.append(a)
        chosen = []
        for a in sorted(items, key=lambda a: -a["conf"]):
            if any(b["k"] == a["k"] and overlap(a, b) >= 0.7 for b in chosen):
                removed["同类高重叠"] += 1
                ignore.append(a)
            else:
                chosen.append(a)
        if not chosen:
            continue
        i = int(p["zone"] == hold)
        scores[i].update(a["k"] for a in chosen)
        result[i].append(dict(p, obs=chosen, ignored=ignore))
    return result, scores, dict(removed)


def check_plan(rows, scores, keys, cats):
    if not keys:
        return "至少选择一个有候选的类别。"
    if not all(rows):
        return "筛选后训练组和留出组都要有候选。请检查分组、模式或置信度。"
    for side in range(2):
        missing = [cats[k]["name"] for k in keys if not scores[side][k]]
        if missing:
            return (
                ("留出组" if side else "训练组")
                + "缺少 "
                + "、".join(missing)
                + "。请取消该类或调整分组和阈值。"
            )
    names = [{Path(p[s]).name.casefold() for p in split for s in "vt" if p[s]} for split in rows]
    if names[0] & names[1]:
        return "分组间有同名照片，需先检查重复。"
    return ""


def dataset(job, folder):
    d = job["project"]
    keys = job["pseudo_keys"]
    side = "v" if job["mode"] == 1 else "t"
    rows, scores, removed = select(d, job["mode"], keys, job["label_cut"], job["hold"])
    err = check_plan(rows, scores, keys, d["cats"])
    if err:
        raise ValueError(err)
    print(f"伪标签实验 · 训练 {len(rows[0])} 组，留出 {len(rows[1])} 组。检查原图和重复样本…", flush=True)
    seen = set()
    audit = []
    for i, split in enumerate(rows):
        for p in split:
            file = Path(p[side])
            if not file.is_file():
                raise ValueError("原图缺失，请在照片管理中重连 " + str(file))
            sha = hashlib.sha256(file.read_bytes()).hexdigest()
            if sha in seen:
                raise ValueError("存在重复原图，请从项目中移除重复项或检查分组：" + file.name)
            seen.add(sha)
            if len(seen) % 100 == 0:
                print("已检查原图",len(seen),flush=True)
            audit.append(
                dict(
                    use="留出" if i else "训练",
                    photo=p["id"],
                    name=file.name,
                    zone=p["zone"],
                    sha256=sha,
                    proposals=[
                        dict(
                            id=a["id"],
                            source=a["src"],
                            category=a["k"],
                            confidence=a["conf"],
                            model=a.get("runmodel", ""),
                        )
                        for a in p["obs"]
                    ],
                )
            )
    config = dict(
        label_threshold=job["label_cut"],
        overlap_threshold=0.7,
        training_counts=dict(scores[0]),
        holdout_counts=dict(scores[1]),
        filtered=removed,
    )
    save(folder / "pseudo_samples.json", dict(settings=config, samples=audit))
    return keys, rows[0], rows[1], config
