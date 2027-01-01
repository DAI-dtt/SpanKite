"""Procedural fixtures only. No field observations or trained weights."""
from core import *


def make_demo():
    from PIL import Image, ImageDraw
    demo = newproject("SpanKite · 合成桥梁练习", 0)
    demo.update(demo=True, mode=1)
    folder = home(demo) / "Synthetic"
    folder.mkdir(parents=True, exist_ok=True)
    for k, category_ in demo["cats"].items():
        category_["train"] = k == "surface_stain"
    for i, (x, y) in enumerate([(150,180),(260,225),(335,164),(436,248),(235,140)]):
        files = []
        for thermal in [False, True]:
            name = folder / ("Kite_%02d_%s.png" % (i+1, "T" if thermal else "V"))
            colors = ("#26184b", "#70468e", "#ca7194", "#ffcf55") if thermal else ("#b5d9e3", "#879ca8", "#cdd6d9", "#674638")
            sky,steel,slab,mark = colors
            canvas = Image.new("RGB",(640,384),sky)
            pen = ImageDraw.Draw(canvas)
            for column in (58,475):
                pen.rectangle((column,235,column+96,384),steel)
            pen.rectangle((0,96,640,315),slab)
            for h in (95,108,300,315):
                pen.line((0,h,640,h),fill=steel,width=5)
            for u in range(12,640,64):
                pen.rectangle((u,55,u+4,96),steel)
                pen.ellipse((u,119,u+6,125),steel)
            pen.rectangle((0,48,640,55),steel)
            pen.rectangle((x,y,x+78,y+40),mark)
            pen.text((12,13),f"SYNTHETIC   /   {i+1:02d}    {'IR' if thermal else 'RGB'}",fill="white")
            canvas.save(name)
            files.append(name)
        if i == 4:
            continue  # held outside the project, for a new-photo prediction
        p = picture(*files, zone="A" if i < 2 else "B")
        p["hom"] = [[1,0,0],[0,1,0],[0,0,1]]
        for side in "vt":
            add_obs(demo,p,side,"surface_stain",[[x,y],[x+78,y+40]],source="合成示例",status="待复核")
        p["verified"] = False
        demo["photos"].append(p)
    return demo


if __name__=="__main__":
    from PIL import Image, ImageDraw
    # Draw an original kite over an arch. The icon and OBJ are reproducible.
    icon=Image.new("RGBA",(256,256))
    pen=ImageDraw.Draw(icon)
    pen.rounded_rectangle((4,4,252,252),radius=54,fill="#102e40")
    pen.polygon([(61,87),(128,28),(195,87),(128,169)],fill="#32c9ad")
    pen.polygon([(128,28),(195,87),(128,75)],fill="#dbfcf5")
    pen.polygon([(61,87),(128,75),(128,169)],fill="#13978f")
    pen.arc((24,155,232,274),180,360,fill="white",width=13)
    pen.line((26,210,230,210),fill="#f5bd68",width=12)
    icon.save(ROOT/"inspect.ico",sizes=[(s,s) for s in (16,32,48,64,128,256)])
    icon.resize((112,112)).save(ROOT/"docs/kite.png")
    with (ROOT/'examples/bridge.obj').open("w",encoding="ascii") as out:
        for j,(x,y,z,w,h,d) in enumerate([(-5,-1,2,10,2,0.5),(-4,-.7,0,1.4,1.4,2),(2.6,-.7,0,1.4,1.4,2),(-5,-1,2.5,10,.12,.3),(-5,.88,2.5,10,.12,.3)]):
            for i in range(8):
                print("v",x+(i&1)*w,y+((i>>1)&1)*h,z+((i>>2)&1)*d,file=out)
            for a,b,c,e in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]:
                for tri in [(a,b,c),(a,c,e)]:
                    print("f",*(j*8+n+1 for n in tri),file=out)
