from core import *
from PyQt5.QtGui import QImageReader
from collections import defaultdict


def entries(d):
    rows = []
    for i, p in enumerate(d["photos"], 1):
        dims = {s: QImageReader(p[s]).size() for s in "vt" if p[s]}
        for a in p["obs"]:
            s = a["s"]
            pt = a.get("point")
            sz = dims[s]
            area = geom_area(a)
            scale = p["scale"].get(s, 0)
            value = round(area * scale * scale / 1e6, 6) if scale and area != None else ""
            confidence = (
                "不适用（人工标注）"
                if a["src"].startswith("人工")
                else ("未提供" if a["conf"] == None else round(a["conf"], 5))
            )
            rows.append(
                {
                    "组序": i,
                    "分组": p["zone"],
                    "照片": Path(p[s]).name,
                    "影像": "红外" if s == "t" else "可见光",
                    "分类编号": title(d, a),
                    "类别": cat(d, a["k"])["name"],
                    "类别标识": a["k"],
                    "图内方位": grid(a, (sz.width(), sz.height())) if sz.isValid() else "缺少原图",
                    "状态": a["status"],
                    "病害编号": a["case"] or "—",
                    "观测编号": a["id"],
                    "来源": a["src"],
                    "置信度": confidence,
                    "形状": SHAPES[a["shape"]],
                    "图形面积 px²": round(area, 2) if area is not None else "",
                    "毫米每像素": scale or "",
                    "投影面积 m²": value,
                    "定位": pt["method"] if pt else a.get("locreason") or "未定位",
                    "局部坐标": str(pt["xyz"]) if pt else "",
                    "原图": p[s],
                    "模型版本": a.get("runmodel", ""),
                    "批次": a.get("batch", ""),
                }
            )
    return rows


def counts(rows):
    confirmed = len({r["病害编号"] for r in rows if r["状态"] == "已确认"})
    return (
        confirmed,
        sum(r["状态"] in ["待核查", "待复核"] for r in rows),
        sum(r["状态"] == "已排除" for r in rows),
    )


def summary(d, rows):
    n, q, x = counts(rows)
    return f"{len(d['photos'])} 组照片     /     {len(rows)} 条观测     /     确认 {n} 处     /     待核查 {q} 条     /     排除 {x} 条"


def safe_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: (
                        "'" + v
                        if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r"))
                        else v
                    )
                    for k, v in row.items()
                }
            )


def draw(d, p, s, target):
    from PIL import Image, ImageDraw, ImageFont

    with Image.open(p[s]) as im:
        w, h = im.size
        im.thumbnail((1080, 840))
        im = im.convert("RGB")
    W, H = im.size
    q = ImageDraw.Draw(im)
    font = None
    for file in ("C:/Windows/Fonts/msyh.ttc", "/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if Path(file).is_file():
            try:
                font = ImageFont.truetype(file, max(12,W//48))
                break
            except OSError:
                pass
    if font is None:
        font = ImageFont.load_default(size=max(12,W//48))
    for a in p["obs"]:
        if a["s"] != s or a["status"] == "已排除":
            continue
        col = cat(d, a["k"])["color"]
        points = [(round(x * W / w), round(y * H / h)) for x, y in a["pts"]]
        if a["shape"] == "rectangle":
            l, t, r, b = box(a)
            q.rectangle((l * W / w, t * H / h, r * W / w, b * H / h), outline=col, width=3)
        else:
            q.line(points + ([points[0]] if a["shape"] == "polygon" else []), fill=col, width=3)
        tag = title(d, a)
        x, y = min(k[0] for k in points), min(k[1] for k in points)
        tw = q.textlength(tag, font=font) + 10
        th = font.size + 11
        x = max(0, min(W - tw, x))
        y = max(0, y - th)
        q.rectangle((x, y, x + tw, y + th), fill=col)
        q.text((x + 5, y + 2), tag, font=font, fill="white", stroke_width=1, stroke_fill="#243644")
    im.save(target, quality=90)


def export(d):
    import tempfile
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.oxml.ns import qn
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import simpleSplit

    folder = home(d) / "成果" / stamp()
    folder.mkdir(parents=True)
    rows = entries(d)
    save(folder / "项目快照.json", d)
    safe_csv(
        folder / "病害明细.csv",
        rows,
        list(rows[0]) if rows else ["组序", "分组", "照片", "分类编号", "状态"],
    )
    by = defaultdict(list)
    for r in rows:
        by[r["组序"]].append(r)
    gs = []
    zones = defaultdict(list)
    photos = []
    for i, p in enumerate(d["photos"], 1):
        zones[p["zone"]].extend(by[i])
        photos.append(
            {
                "组序": i,
                "分组": p["zone"],
                "可见光": p["v"],
                "红外": p["t"],
                "标记数": len(by[i]),
                "复核完成": "是" if p["verified"] else "否",
                "已配准": "是" if p["hom"] else "否",
            }
        )
    for zone, rr in zones.items():
        n, z, f = counts(rr)
        gs.append({"分组": zone, "确认病害数": n, "待核查观测": z, "排除观测": f, "总观测数": len(rr)})
    if photos:
        safe_csv(folder / "照片索引.csv", photos, list(photos[0]))
    if gs:
        safe_csv(folder / "分组统计.csv", gs, list(gs[0]))
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.0)
    sec.top_margin = sec.bottom_margin = Cm(1.9)
    for key, east, size in [("Normal", "宋体", 11), ("Heading 1", "黑体", 17), ("Heading 2", "黑体", 14)]:
        style = doc.styles[key]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style._element.rPr.rFonts.set(qn("w:eastAsia"), east)
        if key != "Normal":
            style.font.color.rgb = RGBColor.from_string("15394A")
    if Path("C:/Windows/Fonts/simhei.ttf").is_file():
        pdfmetrics.registerFont(TTFont("CN", "C:/Windows/Fonts/simhei.ttf"))
        cn = "CN"
    else:
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        cn = "STSong-Light"
        pdfmetrics.registerFont(UnicodeCIDFont(cn))
    pdf = canvas.Canvas(str(folder / "巡检复核报告.pdf"), pagesize=A4)
    pdf.setTitle(d["name"] + " 巡检复核报告")
    bottom = 0

    def page():
        nonlocal bottom
        if bottom:
            pdf.showPage()
        pdf.setFillColorRGB(0.04, 0.39, 0.38)
        pdf.setFont(cn, 10)
        pdf.drawString(46, 801, "无人机巡检工作站    /    " + TYPES[d["kind"]] + "    /    科研复核")
        pdf.drawRightString(548, 801, f"{pdf.getPageNumber():02d}")
        pdf.setStrokeColorRGB(0.68, 0.79, 0.8)
        pdf.line(46, 788, 548, 788)
        pdf.setFont(cn, 9)
        pdf.drawString(46, 30, "数据基于影像观测和人工记录，未核实项不作为现场鉴定结论。")
        bottom = 760

    def line(t, sz=11):
        nonlocal bottom
        from reportlab.lib.utils import simpleSplit
        from reportlab.lib.textsplit import wordSplit

        t = t.replace("px²", "平方像素").replace("m²", "平方米")
        for _, text in wordSplit(t, 495, cn, sz):
            if bottom < 63:
                page()
            pdf.setFont(cn, sz)
            pdf.setFillColorRGB(0.09, 0.22, 0.30)
            pdf.drawString(47, bottom, text)
            bottom -= sz + 7

    def paragraph(t):
        doc.add_paragraph(t)
        line(t)

    def heading(t):
        doc.add_heading(t, 1)
        line(t, 17)

    page()
    heading(d["name"] + "  |  巡检复核报告")
    paragraph(TYPES[d["kind"]] + "    " + dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
    paragraph(summary(d, rows))
    paragraph(
        "已确认病害按合并后的编号统计。待核查数为影像观测条数。零标记照片仍需复核，无法据此判定没有病害。"
    )
    paragraph(
        "矩形面积仅代表框选范围，多边形面积按轮廓计算。标定由人工填写，换算结果为投影估算。不同照片可能重复覆盖，不直接相加。裂缝折线不用于计算面积。"
    )
    paragraph(
        "坐标为模型局部坐标，人工点仅作位置参考。置信度仅针对原始模型输出。详见病害明细和照片索引。"
    )
    if d.get("bci"):
        paragraph("历史计算参考 CJJ 99-2003。" + d["bci"]["brief"])
    heading("分组统计")
    for g in gs:
        paragraph(
            g["分组"]
            + "    确认 %s 处    待核查 %s 条    排除 %s 条"
            % (g["确认病害数"], g["待核查观测"], g["排除观测"])
        )
    with tempfile.TemporaryDirectory(dir=WORK / "temp") as tmp:
        for i, p in enumerate(d["photos"], 1):
            doc.add_page_break()
            page()
            heading(f"{i:03d}   {p['zone']}")
            paragraph(
                ("已复核" if p["verified"] else "待复核")
                + "    "
                + ("已配准" if p["hom"] else "未配准或单图")
            )
            pics = []
            for s in "vt":
                if not p[s]:
                    continue
                path = Path(tmp) / (s + ".jpg")
                try:
                    draw(d, p, s, path)
                except (OSError, ValueError):
                    paragraph("原图不可读  " + p[s])
                    continue
                pics.append((s, str(path)))
            if pics:
                table = doc.add_table(rows=1, cols=len(pics))
                y = bottom - 161
                for j, (s, path) in enumerate(pics):
                    label = ("可见光" if s == "v" else "红外") + "   " + Path(p[s]).name
                    c = table.cell(0, j)
                    c.paragraphs[0].add_run().add_picture(path, width=Cm(7.8))
                    c.add_paragraph(label)
                    x = 47 + 253 * j
                    pdf.drawImage(
                        path, x, y, width=240, height=156, preserveAspectRatio=True, anchor="sw"
                    )
                    pdf.setFont(cn, 9)
                    pdf.drawString(x, y - 16, label[:45])
                bottom = y - 48
            if not by[i]:
                paragraph("此组没有标记。")
            for r in by[i]:
                info = "    ".join(str(r[k]) for k in ("影像", "分类编号", "图内方位", "状态", "定位"))
                paragraph(info + "    " + r["来源"] + "    置信度 " + str(r["置信度"]))
                details = "观测 " + r["观测编号"][:12] + "    病害 " + r["病害编号"][:12]
                if r["图形面积 px²"] != "":
                    details += f"    {r['形状']} {r['图形面积 px²']} px²"
                if r["投影面积 m²"] != "":
                    details += f"    约 {r['投影面积 m²']} m²"
                paragraph(details)
    doc.save(folder / "巡检复核报告.docx")
    pdf.save()
    return folder
