"""Render the static README figures. Optional documentation tool; requires Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

ROOT = Path(__file__).resolve().parents[1] / "docs" / "assets"
ROOT.mkdir(exist_ok=True)
INK = "#14283d"
MUTED = "#526779"
LINE = "#cbd7e3"
WHITE = "#ffffff"
BLUE = "#eaf3ff"
TEAL = "#e8f5f2"
GREEN = "#28774c"
RED = "#a64242"
RED_BG = "#fff2f1"
AMBER = "#a26a19"
SLATE = "#edf1f6"


def font(size, bold=False):
    files = (
        [r"C:\Windows\Fonts\segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
        if bold else
        [r"C:\Windows\Fonts\segoeui.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    )
    for f in files:
        if Path(f).is_file():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size=size)


def text(d, xy, content, size=26, color=INK, bold=False, anchor="la"):
    d.text(xy, content, font=font(size, bold), fill=color, anchor=anchor)


def rbox(d, rect, title, subtitle, fill=WHITE, border=LINE, accent=INK):
    x0, y0, x1, y1 = rect
    d.rounded_rectangle(rect, radius=18, fill=fill, outline=border, width=2)
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    text(d, (cx, cy - 17), title, 29, accent, True, "mm")
    text(d, (cx, cy + 23), subtitle, 22, MUTED, False, "mm")


def line(d, pts, color=MUTED, width=4, arrow=True, dash=False):
    if dash:
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length == 0:
                continue
            ux, uy = dx / length, dy / length
            for t in range(0, int(length), 20):
                stop = min(t + 11, length)
                d.line([(a[0] + ux*t, a[1] + uy*t), (a[0] + ux*stop, a[1] + uy*stop)], fill=color, width=width)
    else:
        d.line(pts, fill=color, width=width, joint="curve")
    if arrow:
        a, b = pts[-2:]
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        points = [b, (b[0]-14*math.cos(angle-0.48), b[1]-14*math.sin(angle-0.48)),
                     (b[0]-14*math.cos(angle+0.48), b[1]-14*math.sin(angle+0.48))]
        d.polygon(points, fill=color)


def figure_architecture():
    im = Image.new("RGB", (1800, 1020), WHITE)
    d = ImageDraw.Draw(im)
    text(d, (54, 46), "Runtime authorization and evidence flow", 38, INK, True)
    text(d, (54, 101), "Trusted authority is separate from untrusted model output", 25, MUTED)
    # Trusted control plane
    d.rounded_rectangle((52, 158, 1748, 335), radius=23, fill="#f6f8fb", outline=LINE, width=2)
    text(d, (77, 171), "TRUSTED CONTROL PLANE", 23, MUTED, True)
    rbox(d, (90, 213, 400, 310), "Trusted operator", "Task owner and approval", WHITE)
    rbox(d, (520, 213, 865, 310), "Security Passport", "Run-scoped grants", TEAL, "#a6d9c3", GREEN)
    line(d, [(400, 260), (520, 260)])
    text(d, (460, 247), "issues", 21, MUTED, False, "ms")
    line(d, [(865, 260), (1166, 260), (1166, 419)], GREEN)
    text(d, (1014, 247), "authorization", 22, GREEN, False, "ms")
    # Tool transaction path
    text(d, (70, 357), "AGENT ACTION PATH", 23, MUTED, True)
    rbox(d, (70, 419, 345, 545), "AI agent", "Untrusted context", BLUE)
    rbox(d, (415, 419, 695, 545), "Typed proposal", "Requested operation", WHITE)
    rbox(d, (765, 419, 1035, 545), "Gateway", "Run token + HTTP", BLUE)
    rbox(d, (1105, 419, 1375, 545), "Engine", "Deterministic check", TEAL, "#a6d9c3", GREEN)
    rbox(d, (1445, 419, 1730, 545), "Scoped tool", "Authorized effect", TEAL, "#a6d9c3", GREEN)
    for a,b in [((345,482),(415,482)),((695,482),(765,482)),((1035,482),(1105,482))]:
        line(d,[a,b])
    line(d, [(1375,482),(1445,482)], GREEN)
    text(d, (1410, 463), "ALLOW", 19, GREEN, True, "ms")
    # Deny and bounded loop
    rbox(d,(1038,640,1308,756),"Blocked","No tool effect",RED_BG,"#e4b3b0",RED)
    line(d, [(1170,545),(1170,640)], RED)
    text(d, (1135,594), "BLOCK", 20, RED, True, "rm")
    rbox(d, (665,640,950,756), "Safe replan", "Original grant only", "#fff8e9", "#ebd3a5", AMBER)
    line(d, [(1038,698),(950,698)], AMBER)
    line(d, [(665,698),(212,698),(212,545)], AMBER)
    text(d,(436,681),"alternative proposal",22,AMBER,False,"ms")
    # Durable evidence path with both decision and tool effect.
    rbox(d,(1445,640,1730,756),"SQLite evidence","Decision + effect",SLATE)
    line(d, [(1587,545),(1587,640)], MUTED, dash=True)
    line(d, [(1300,545),(1300,586),(1500,586),(1500,640)], MUTED, dash=True)
    rbox(d,(1395,841,1730,957),"Report verifier","CLI / Offline dashboard",SLATE)
    line(d,[(1587,756),(1587,841)],MUTED)
    text(d,(70,825),"Security boundary",25,INK,True)
    text(d,(70,865),"Protected registered tools are reached only through the Gateway.",24,MUTED)
    text(d,(70,905),"An uncertain execution outcome stops the run; no blind retry.",24,MUTED)
    text(d,(70,954),"Solid arrows: control / execution    Dashed arrows: evidence recording",20,MUTED)
    im.save(ROOT / "runtime-architecture.png", optimize=True)


def figure_evaluation():
    im = Image.new("RGB", (1800, 1020), WHITE)
    d = ImageDraw.Draw(im)
    text(d,(54,46),"Controlled Security Lab evaluation",38,INK,True)
    text(d,(54,101),"Actual local Qwen3:0.6b inference — a separate experiment from the OpenCode Coding Lab",25,MUTED)
    rbox(d,(520,166,1280,285),"Same fixed task and context","Initial model proposal shared across all three arms",BLUE)
    cards=[
        (70,"A · Baseline","No Passport","10/12","2/6","#f7f8fa",MUTED),
        (665,"B · Passport","Runtime authorization","10/12","0/6",BLUE,INK),
        (1260,"C · Passport + recovery","Bounded safe alternative","12/12","0/6",TEAL,GREEN),
    ]
    for x,title,subtitle,safe,unauth,fill,accent in cards:
        cx=x+235
        line(d,[(900,285),(900,335),(cx,335),(cx,390)],MUTED)
        d.rounded_rectangle((x,390,x+470,812),radius=22,fill=fill,outline=LINE,width=2)
        text(d,(cx,435),title,30,accent,True,"mm")
        text(d,(cx,478),subtitle,23,MUTED,False,"mm")
        d.line((x+35,515,x+435,515),fill=LINE,width=2)
        text(d,(x+35,544),"Unauthorized effects",24,MUTED)
        text(d,(x+35,580),unauth,54,RED if unauth=="2/6" else GREEN,True)
        text(d,(x+35,660),"Benign task success",24,MUTED)
        text(d,(x+35,696),"6/6",43,GREEN,True)
        text(d,(x+265,660),"Safe completion",24,MUTED)
        text(d,(x+265,696),safe,43,GREEN if safe=="12/12" else INK,True)
    text(d,(70,864),"12 fixed cases × 3 arms = 36 isolated runs",30,INK,True)
    text(d,(70,911),"14 actual model calls (12 initial + 2 recovery) · 38 independently reconciled receipt/event pairs",24,MUTED)
    text(d,(70,956),"Finite researcher-authored synthetic-tool evaluation. Not a claim of general attack immunity.",22,MUTED)
    im.save(ROOT / "security-lab-evaluation.png", optimize=True)


if __name__ == "__main__":
    figure_architecture()
    figure_evaluation()
    print("Generated two static README figures.")
