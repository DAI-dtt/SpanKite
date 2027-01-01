"""Local dual-stream segmentation baseline. Separate reviewed and experimental pseudo-label supervision."""

from core import *
import cv2, numpy as np, torch
from torch import nn
from torch.nn import functional as F


def block(a, b):
    return nn.Sequential(
        nn.Conv2d(a, b, 3, padding=1, bias=False),
        nn.GroupNorm(4, b),
        nn.SiLU(),
        nn.Conv2d(b, b, 3, padding=1, bias=False),
        nn.GroupNorm(4, b),
        nn.SiLU(),
    )


class InspectNet(nn.Module):
    def __init__(self, mode, n):
        super().__init__()
        self.mode = mode
        if mode != 2:
            self.rgb = block(3, 16)
        if mode != 1:
            self.thermal = block(3, 16)
        self.mix = block(32 if mode == 0 else 16, 24)
        self.pool = nn.MaxPool2d(2)
        self.mid = block(24, 48)
        self.core = block(48, 80)
        self.d1 = block(80 + 48, 48)
        self.d2 = block(48 + 24, 24)
        self.head = nn.Conv2d(24, n, 1)

    def forward(self, x):
        if self.mode == 0:
            t = torch.cat((self.rgb(x[:, :3]), self.thermal(x[:, 3:])), dim=1)
        elif self.mode == 1:
            t = self.rgb(x)
        else:
            t = self.thermal(x)
        a = self.mix(t)
        b = self.mid(self.pool(a))
        z = self.core(self.pool(b))
        z = self.d1(torch.cat((F.interpolate(z, scale_factor=2), b), 1))
        return self.head(self.d2(torch.cat((F.interpolate(z, scale_factor=2), a), 1)))


def photo(path):
    im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None:
        raise ValueError(f"无法解码 {path}")
    return im


def prepare(p, mode, keys, res=384, supervision=False):
    side = "t" if mode == 2 else "v"
    if not p[side] or (mode == 0 and not (p["hom"] and p["t"])):
        raise ValueError("融合需要已配准的照片对，单图识别需要对应照片")
    im = photo(p[side])
    h, w = im.shape[:2]
    r = (res, res)
    scale = np.diag([res / w, res / h, 1])
    x = cv2.resize(im, r, interpolation=cv2.INTER_AREA)
    val = np.ones(r, np.uint8)
    if mode == 0:
        ir = photo(p["t"])
        proj = scale @ np.array(p["hom"])
        ti = cv2.warpPerspective(ir, proj, r)
        val = cv2.warpPerspective(np.ones(ir.shape[:2], np.uint8), proj, r, flags=cv2.INTER_NEAREST)
        if val.mean() < 0.07:
            raise ValueError("重叠范围过小，请核对配准点")
        x = np.concatenate([x, ti], axis=2)
        x[val == 0] = 0
    y = np.zeros((len(keys), res, res), np.uint8)
    if supervision:
        weak = supervision == "pseudo"
        if weak:
            # Only accept in-memory targets selected in the worker, never mark a candidate as confirmed.
            val = np.ones_like(y)
        targets = [(a, False) for a in p.get("ignored", [])] if weak else []
        targets.extend((a, True) for a in p["obs"])
        for o, use in targets:
            if (not weak and o["status"] != "已确认" and not (
                supervision == "direct" and o["status"] == "待复核"
            )) or o["k"] not in keys or (mode and o["s"] != side):
                continue
            if weak:
                l, t, right, bottom = box(o)
                if right > w or bottom > h or l < 0 or t < 0:
                    raise ValueError("标注超出原图，请检查 " + Path(p[side]).name)
            pts = np.asarray(o["pts"], np.float32)
            if o["shape"] == "rectangle":
                l, t, b, c = box(o)
                pts = np.array([[l, t], [b, t], [b, c], [l, c]], np.float32)
            if o["shape"] not in ["rectangle", "polygon"]:
                continue
            pts = np.rint(
                cv2.perspectiveTransform(pts[None], proj if mode == 0 and o["s"] == "t" else scale)[0]
            ).astype(np.int32)
            if weak:
                pts = pts.clip(0, res - 1)
            cv2.fillPoly((y if use else val)[keys.index(o["k"])], [pts], int(use))
        if weak:
            val[y > 0] = 1
        else:
            y[:, val == 0] = 0
    return (
        torch.from_numpy(x.transpose(2, 0, 1).copy()).float() / 255,
        torch.from_numpy(y).float(),
        torch.from_numpy(val).float(),
        (w, h),
    )


def valid(p, m):
    return bool(p["v"] and p["t"] and p["hom"]) if m == 0 else bool(p["v" if m == 1 else "t"])


def evaluate(model, rows, mode, keys, dev, res, threshold, supervision=True):
    model.eval()
    tp = np.zeros(len(keys))
    fp = tp.copy()
    fn = tp.copy()
    with torch.no_grad():
        for p in rows:
            x, y, mask, _ = prepare(p, mode, keys, res, supervision)
            pred = (model(x[None].to(dev))[0].sigmoid().cpu() > threshold) & mask.bool()
            gt = y.bool()
            tp += (gt & pred).sum((1, 2)).numpy()
            fp += (~gt & pred).sum((1, 2)).numpy()
            fn += (gt & ~pred).sum((1, 2)).numpy()
    return {
        k: {
            "IoU": round(float(a / (a + b + c)), 4) if a + c else None,
            "precision": round(float(a / (a + b)), 4) if a + b else None,
            "recall": round(float(a / (a + c)), 4) if a + c else None,
            "false_positive_pixels": int(b),
        }
        for k, a, b, c in zip(keys, tp, fp, fn)
    }


def handle(j, folder):
    torch.manual_seed(41)
    torch.set_num_threads(3)
    d = j["project"]
    mode = j["mode"]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    cut = j.get("cut", 0.6)
    res = j.get("res", 384)
    if j["action"] == "train":
        weak = bool(j.get("pseudo"))
        direct = not weak and j.get("direct") is True
        supervision = "pseudo" if weak else ("direct" if direct else True)
        if weak:
            from pseudo import dataset

            keys, train, test, config = dataset(j, folder)
        else:
            keys = [k for k, c in d["cats"].items() if c["active"] and c["train"]]
            if not keys:
                raise ValueError("请选择参与训练的类别")
            rows = training_rows(d, mode, keys, direct)
            train = [p for p in rows if p["zone"] != j["hold"]]
            test = [p for p in rows if p["zone"] == j["hold"]]
        if not train or not test:
            raise ValueError("训练组和留出组都需要符合当前复核选项与识别模式的样本。")
        if {Path(p[s]).name.lower() for p in train for s in "vt" if p[s]} & {
            Path(p[s]).name.lower() for p in test for s in "vt" if p[s]
        }:
            raise ValueError("训练与留出分组出现同名图像，需核查重复")
        for subset in (train, test):
            if any(
                a["shape"] in ("line", "linestrip")
                and a["k"] in keys
                and (a["status"] == "已确认" or direct)
                and (not mode or a["s"] == ("t" if mode == 2 else "v"))
                for p in subset
                for a in p["obs"]
            ):
                raise ValueError(
                    "分割训练不把裂缝中心线当作面积。请为参与训练的裂缝补充面状标注并单独保留折线。"
                )
        print("检查训练样本覆盖…", flush=True)
        counts = np.zeros(len(keys))
        cache = {}
        cache_ok = weak and len(train) * res * res * (3 + len(keys) * 2) < 512 * 1024**2
        for index, p in enumerate(train):
            x, y, mask, _ = prepare(p, mode, keys, res, supervision)
            counts += y.sum((1, 2)).numpy()
            if weak and (index+1)%100==0:
                print(f"准备训练样本 {index+1}/{len(train)}",flush=True)
            if cache_ok:
                cache[index] = ((x * 255).round().byte(), y.byte(), mask.byte())
        if weak:
            for p in test:
                prepare(p, mode, keys, res, supervision)
            print(f"校验完成 · {device} · {len(keys)} 类，以下评估仅表示与旧模型的一致性。", flush=True)
        missing = [d["cats"][k]["name"] for k, n in zip(keys, counts) if n == 0]
        if missing:
            raise ValueError("训练组缺少有效区域，请补标或在类别中取消选取：" + "、".join(missing))
        net = InspectNet(mode, len(keys)).to(device)
        opt = torch.optim.AdamW(net.parameters(), lr=0.001)
        losses = []
        rng = np.random.default_rng(75)
        for ep in range(j["epochs"]):
            net.train()
            total = 0.0
            for idx in rng.permutation(len(train)):
                if idx in cache:
                    x, y, validity = cache[idx]
                    x = x.float() / 255
                    y = y.float()
                    validity = validity.float()
                else:
                    x, y, validity, _ = prepare(train[idx], mode, keys, res, supervision)
                if rng.uniform() > 0.5:
                    x, y, validity = [t.flip(-1) for t in (x, y, validity)]
                y = y.to(device)
                v = validity.to(device)
                opt.zero_grad()
                z = net(x[None].to(device))[0]
                pred = z.sigmoid() * v
                dice = (2 * (pred * y).sum((1, 2)) + 1) / ((pred + y).sum((1, 2)) + 1)
                loss = (F.binary_cross_entropy_with_logits(z, y, reduction="none") * v).sum() / (
                    v.sum().clamp_min(1) * (1 if weak else len(keys))
                ) + (1 - dice).mean()
                if not torch.isfinite(loss):
                    raise ValueError("训练出现非有限损失")
                loss.backward()
                opt.step()
                total += loss.item()
            losses.append(round(total / len(train), 6))
            print(f'轮次 {ep+1}/{j["epochs"]}  损失 {losses[-1]:.5f}', flush=True)
        stats = evaluate(net, test, mode, keys, device, res, cut, supervision)
        export = home(d) / "权重" / folder.name
        export.mkdir(exist_ok=False, parents=True)
        torch.save(net.state_dict(), export / "model.pt")
        meta = dict(
            file=str(export / "model.pt"),
            name=("伪标签 · " if weak else "直接训练 · " if direct else "") + MODES[mode] + " · " + folder.name[:15],
            mode=mode,
            kind=d["kind"],
            keys=keys,
            cats=d["cats"],
            res=res,
            losses=losses,
            hold=j["hold"],
            training=len(train),
            samples=len(test),
            metrics=stats,
            cut=cut,
            architecture="InspectNet-1",
            annotation_version=d["modified"],
        )
        if weak:
            import shutil

            meta.update(
                pseudo=True,
                pseudo_settings=config,
                metric_basis="留出组伪标签像素一致性",
                epochs=j["epochs"],
            )
            shutil.copyfile(folder / "pseudo_samples.json", export / "pseudo_samples.json")
        if not weak:
            meta.update(training_info(rows, j["hold"], direct))
        save(export / "model.json", meta)
        return meta
    meta = j["model"]
    if meta["kind"] != d["kind"] or meta["mode"] != mode or meta["architecture"] != "InspectNet-1":
        raise ValueError("模型与项目或模式不符")
    keys = meta["keys"]
    res = meta["res"]
    net = InspectNet(mode, len(keys)).to(device)
    net.load_state_dict(torch.load(meta["file"], map_location=device, weights_only=True))
    net.eval()
    if j["action"] == "evaluate":
        direct = meta.get("direct") is True
        rows = [p for p in training_rows(d, mode, keys, direct) if p["zone"] == j["hold"]]
        if not rows:
            raise ValueError("原留出分组中没有符合该版本复核选项的样本。")
        return dict(
            metrics=evaluate(net, rows, mode, keys, device, res, cut, "direct" if direct else True),
            samples=len(rows), hold=j["hold"], **training_info(rows, j["hold"], direct)
        )
    out = []
    for i, p in enumerate(j["photos"]):
        print("预测", i + 1, "/", len(j["photos"]), flush=True)
        try:
            x, _, v, (w, h) = prepare(p, mode, keys, res)
        except Exception as err:
            out.append(dict(pid=p["id"], error=str(err)))
            continue
        with torch.no_grad():
            probs = net(x[None].to(device))[0].sigmoid().cpu().numpy() * v.numpy()
        for k, score in zip(keys, probs):
            mask = (score > cut).astype(np.uint8)
            for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
                if cv2.contourArea(c) < 5:
                    continue
                poly = cv2.approxPolyDP(c, 1, True).reshape(-1, 2)
                if len(poly) < 3:
                    continue
                pixels = cv2.drawContours(np.zeros_like(mask), [c], -1, 1, -1)
                pts = (poly.astype(float) * [w / res, h / res]).round(2).tolist()
                out.append(
                    dict(
                        pid=p["id"],
                        s="t" if mode == 2 else "v",
                        k=k,
                        pts=pts,
                        shape="polygon",
                        conf=round(float(score[(pixels & mask) > 0].mean()), 5),
                    )
                )
    return out
