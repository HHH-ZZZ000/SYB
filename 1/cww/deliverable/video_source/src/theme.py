# -*- coding: utf-8 -*-
"""Design system helpers for the Memory Pendant film (Skia CPU renderer)."""
import math
from functools import lru_cache

import skia

W, H, FPS = 1920, 1080, 60

FONT_FILES = {
    "cjk": "C:/Windows/Fonts/msyhbd.ttc",
    "cjk_r": "C:/Windows/Fonts/msyh.ttc",
    "num": "C:/Windows/Fonts/bahnschrift.ttf",
    "mono": "C:/Windows/Fonts/consola.ttf",
    "mono_b": "C:/Windows/Fonts/consolab.ttf",
}

HEX = {
    "bg0": "#040814",
    "bg1": "#081428",
    "bg2": "#0C1D38",
    "cyan": "#3DDCFF",
    "cyan_d": "#1A8FB8",
    "blue": "#2D7BFF",
    "gold": "#FFB54A",
    "gold_d": "#C97F22",
    "text": "#EAF2FF",
    "muted": "#93A8CC",
    "dim": "#5B7196",
    "green": "#38E5A4",
    "red": "#FF6B6B",
    "violet": "#9B7BFF",
    "white": "#FFFFFF",
}


def col(name, a=1.0):
    if isinstance(name, str):
        h = HEX.get(name, name).lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    else:
        r, g, b = name
    return skia.Color(r, g, b, int(max(0.0, min(1.0, a)) * 255))


def mix(c1, c2, k):
    return (c1[0] + (c2[0] - c1[0]) * k, c1[1] + (c2[1] - c1[1]) * k, c1[2] + (c2[2] - c1[2]) * k)


@lru_cache(maxsize=256)
def typeface(kind: str):
    return skia.Typeface.MakeFromFile(FONT_FILES[kind])


@lru_cache(maxsize=512)
def font(size: int, kind: str = "cjk", embolden: bool = False):
    f = skia.Font(typeface(kind), size)
    f.setSubpixel(True)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setHinting(skia.FontHinting.kNone)
    if embolden:
        f.setEmbolden(True)
    return f


def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def seg(t, a, b):
    if b == a:
        return 1.0 if t >= b else 0.0
    return clamp01((t - a) / (b - a))


def ease_out(x):
    x = clamp01(x)
    return 1 - (1 - x) ** 3


def ease_in(x):
    x = clamp01(x)
    return x ** 3


def ease_io(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def ease_back(x, s=1.4):
    x = clamp01(x)
    x -= 1
    return 1 + x * x * ((s + 1) * x + s)


def pop(t, t0, d=0.5, ease=ease_out):
    """0->1 eased progress starting at t0 over d seconds."""
    return ease(seg(t, t0, t0 + d))


def fade_window(t, t0, t1, fin=0.25, fout=0.25):
    return min(seg(t, t0, t0 + fin), 1 - seg(t, t1 - fout, t1))


def paint(color, alpha=1.0, stroke=0, shader=None, blur=0.0, cap=None, effect=None):
    p = skia.Paint(AntiAlias=True)
    p.setColor(col(color, alpha))
    if stroke > 0:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap == "round":
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if shader is not None:
        p.setShader(shader)
        if isinstance(shader, tuple) and shader and shader[0] == "grad":
            pass
    if alpha < 1.0 and shader is not None:
        p.setAlphaf(alpha)
    if blur > 0:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if effect is not None:
        p.setPathEffect(effect)
    return p


def rect(x, y, w, h):
    return skia.Rect.MakeXYWH(x, y, w, h)


def rrect(x, y, w, h, r):
    return skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), r, r)


def card(c, x, y, w, h, r=22, alpha=1.0, accent=None, border=0.10, fill_top="#10223F", fill_bot="#0A152A", accent_glow=True):
    """Glass card with soft vertical gradient, hairline border and optional accent."""
    if alpha <= 0.003:
        return
    sh = skia.GradientShader.MakeLinear(
        [skia.Point(0, y), skia.Point(0, y + h)],
        [col(fill_top, 0.92 * alpha), col(fill_bot, 0.92 * alpha)],
    )
    p = skia.Paint(AntiAlias=True, Shader=sh)
    c.drawRRect(rrect(x, y, w, h, r), p)
    if accent_glow and accent is not None:
        g = skia.GradientShader.MakeLinear(
            [skia.Point(x, y), skia.Point(x + w, y + h)],
            [col(accent, 0.55 * alpha), col(accent, 0.0)],
        )
        bp = skia.Paint(AntiAlias=True, Shader=g, Style=skia.Paint.kStroke_Style, StrokeWidth=1.8)
        c.drawRRect(rrect(x, y, w, h, r), bp)
    else:
        c.drawRRect(rrect(x, y, w, h, r), paint("#FFFFFF", border * alpha, stroke=1.2))
    # top highlight line
    hp = skia.Paint(AntiAlias=True, Shader=skia.GradientShader.MakeLinear(
        [skia.Point(x + r, 0), skia.Point(x + w - r, 0)],
        [col("#FFFFFF", 0.0), col("#FFFFFF", 0.16 * alpha), col("#FFFFFF", 0.0)],
    ))
    c.drawLine(x + r, y + 0.8, x + w - r, y + 0.8, hp)


def _is_cjk(ch):
    o = ord(ch)
    return o >= 0x2E80


def _mixed_metrics(s, size, kind, embolden):
    """Return per-char (char, font, width) using CJK fallback for CJK chars."""
    out = []
    for ch in s:
        if _is_cjk(ch):
            f = font(int(size * 0.96), "cjk" if embolden else "cjk_r")
        else:
            f = font(int(size), kind, embolden)
        out.append((ch, f, f.measureText(ch)))
    return out


def _draw_mixed(c, items, x, y, color, alpha, tracking, shadow):
    cx = x
    for ch, f, w in items:
        yy = y + (f.getSize() * 0.03 if _is_cjk(ch) else 0)
        if shadow:
            c.drawString(ch, cx + shadow[0], yy + shadow[1], f, paint("#000000", 0.55 * alpha))
        c.drawString(ch, cx, yy, f, paint(color, alpha))
        cx += w + tracking
    return cx - x - tracking if items else 0.0


def tracked_text(c, s, x, y, f, color, alpha, align="left", tracking=0.0, shadow=None):
    """Draw text with extra letter spacing. Supports left/center/right align."""
    widths = [f.measureText(ch) for ch in s]
    total = sum(widths) + tracking * max(0, len(s) - 1)
    if align == "center":
        x -= total / 2
    elif align == "right":
        x -= total
    cx = x
    for ch, w in zip(s, widths):
        if shadow:
            c.drawString(ch, cx + shadow[0], y + shadow[1], f, paint("#000000", 0.55 * alpha))
        c.drawString(ch, cx, y, f, paint(color, alpha))
        cx += w + tracking
    return total


def text(c, s, x, y, size, color="text", alpha=1.0, kind="cjk", align="left", embolden=False, tracking=0.0, shadow=None, max_width=None):
    """Draw one line of text. Falls back to a CJK font per glyph when a
    numeric/mono typeface is requested for a mixed string."""
    if not s or alpha <= 0.004:
        return 0.0
    mixed = kind not in ("cjk", "cjk_r") and any(_is_cjk(ch) for ch in s)
    if not mixed:
        f = font(int(size), kind, embolden)
        if tracking:
            return tracked_text(c, s, x, y, f, color, alpha, align, tracking, shadow)
        w = f.measureText(s)
        if max_width is not None and w > max_width:
            size2 = max(8, int(size * max_width / w))
            f = font(size2, kind, embolden)
            w = f.measureText(s)
        if align == "center":
            x -= w / 2
        elif align == "right":
            x -= w
        if shadow:
            c.drawString(s, x + shadow[0], y + shadow[1], f, paint("#000000", 0.55 * alpha))
        c.drawString(s, x, y, f, paint(color, alpha))
        return w
    # mixed script
    items = _mixed_metrics(s, size, kind, embolden)
    total = sum(w for _, _, w in items) + tracking * max(0, len(items) - 1)
    if max_width is not None and total > max_width:
        size2 = max(8, size * max_width / total)
        items = _mixed_metrics(s, size2, kind, embolden)
        total = sum(w for _, _, w in items) + tracking * max(0, len(items) - 1)
    if align == "center":
        x -= total / 2
    elif align == "right":
        x -= total
    _draw_mixed(c, items, x, y, color, alpha, tracking, shadow)
    return total


def text_w(s, size, kind="cjk", embolden=False, tracking=0.0):
    f = font(int(size), kind, embolden)
    if tracking:
        return sum(f.measureText(ch) for ch in s) + tracking * max(0, len(s) - 1)
    return f.measureText(s)


def glow(c, x, y, r, color, alpha=0.5, inner=0.0):
    if alpha <= 0.004 or r <= 0:
        return
    sh = skia.GradientShader.MakeRadial(
        skia.Point(x, y), r,
        [col(color, alpha), col(color, alpha * 0.35), col(color, 0.0)],
        [inner, 0.45, 1.0],
    )
    c.drawCircle(x, y, r, skia.Paint(AntiAlias=True, Shader=sh))


def glow_rect(c, x, y, w, h, color, alpha=0.4, blur=30):
    if alpha <= 0.004:
        return
    p = skia.Paint(AntiAlias=True, Color=col(color, alpha), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    c.drawRRect(rrect(x, y, w, h, 18), p)


def vline(c, x, y1, y2, color, alpha=0.25, w=1.0):
    c.drawLine(x, y1, x, y2, paint(color, alpha, stroke=w))


def hline(c, x1, x2, y, color, alpha=0.25, w=1.0):
    c.drawLine(x1, y, x2, y, paint(color, alpha, stroke=w))


def ring(c, x, y, r, color, alpha=0.5, w=2.0, dash=None, offset=0.0):
    p = paint(color, alpha, stroke=w, cap="round")
    if dash:
        p.setPathEffect(skia.DashPathEffect.Make(dash, offset))
    c.drawCircle(x, y, r, p)


def arc(c, x, y, r, a0, a1, color, alpha=0.8, w=4.0, cap="round"):
    c.drawArc(skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), a0, a1 - a0, False, paint(color, alpha, stroke=w, cap=cap))


def pill(c, x, y, w, h, color="cyan", fill=0.12, alpha=1.0, stroke=1.0, r=None, label=None, size=22, label_color=None, kind="cjk"):
    if alpha <= 0.004:
        return
    r = h / 2 if r is None else r
    c.drawRRect(rrect(x, y, w, h, r), paint(color, fill * alpha))
    if stroke > 0:
        c.drawRRect(rrect(x, y, w, h, r), paint(color, 0.55 * alpha, stroke=stroke))
    if label:
        # vertically centre using font metrics
        f = font(int(size), kind)
        m = f.getMetrics()
        cy = y + h / 2 + (m.fDescent - m.fAscent) / 2 - m.fDescent
        text(c, label, x + w / 2, cy, size, label_color or color, alpha, kind, "center")


def badge(c, x, y, s, color="gold", size=18, alpha=1.0, fill=0.14):
    w = text_w(s, size, "cjk") + 28
    pill(c, x, y, w, size + 16, color=color, fill=fill, alpha=alpha, stroke=1.0, label=s, size=size, kind="cjk")
    return w


def line(c, x1, y1, x2, y2, color="cyan", alpha=0.5, w=2.0, cap="round"):
    if alpha <= 0.004:
        return
    c.drawLine(x1, y1, x2, y2, paint(color, alpha, stroke=w, cap=cap))


def polyline(c, pts, color="cyan", alpha=0.6, w=2.0, progress=1.0, dash=None, offset=0.0):
    if len(pts) < 2 or alpha <= 0.004 or progress <= 0:
        return
    total = sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))
    remain = total * clamp01(progress)
    path = skia.Path()
    path.moveTo(*pts[0])
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        d = math.hypot(x2 - x1, y2 - y1)
        if remain >= d:
            path.lineTo(x2, y2)
            remain -= d
        else:
            k = remain / d if d else 0
            path.lineTo(x1 + (x2 - x1) * k, y1 + (y2 - y1) * k)
            break
    p = paint(color, alpha, stroke=w, cap="round")
    if dash:
        p.setPathEffect(skia.DashPathEffect.Make(dash, offset))
    c.drawPath(path, p)


def bezier_pts(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0]
        y = mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


def bezier(c, pts, color="cyan", alpha=0.6, w=2.0, progress=1.0, dash=None, offset=0.0):
    polyline(c, pts, color, alpha, w, progress, dash, offset)


def dot_on(pts, k):
    """Position along polyline at fraction k (0..1)."""
    if not pts:
        return (0, 0)
    lens = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
    total = sum(lens) or 1
    d = clamp01(k) * total
    for i, l in enumerate(lens):
        if d <= l or i == len(lens) - 1:
            q = d / l if l else 0
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * q, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * q)
        d -= l
    return pts[-1]


def arrow(c, x1, y1, x2, y2, color="cyan", alpha=0.6, w=2.0, head=10, progress=1.0):
    if progress <= 0 or alpha <= 0.004:
        return
    ex = x1 + (x2 - x1) * clamp01(progress)
    ey = y1 + (y2 - y1) * clamp01(progress)
    line(c, x1, y1, ex, ey, color, alpha, w)
    ang = math.atan2(y2 - y1, x2 - x1)
    for s in (-0.5, 0.5):
        c.drawLine(ex, ey, ex - head * math.cos(ang + s), ey - head * math.sin(ang + s), paint(color, alpha, stroke=w, cap="round"))


def chevron(c, x, y, size, color="cyan", alpha=0.6, w=2.2, angle=0.0):
    p = skia.Path()
    p.moveTo(-size * 0.5, -size * 0.5)
    p.lineTo(size * 0.3, 0)
    p.lineTo(-size * 0.5, size * 0.5)
    c.save()
    c.translate(x, y)
    c.rotate(angle)
    c.drawPath(p, paint(color, alpha, stroke=w, cap="round"))
    c.restore()


def check(c, x, y, s, color="green", alpha=1.0, w=3.0):
    if alpha <= 0.004:
        return
    p = skia.Path()
    p.moveTo(x - s * 0.5, y)
    p.lineTo(x - s * 0.1, y + s * 0.38)
    p.lineTo(x + s * 0.55, y - s * 0.4)
    c.drawPath(p, paint(color, alpha, stroke=w, cap="round"))


def cross(c, x, y, s, color="red", alpha=1.0, w=3.0):
    line(c, x - s * 0.4, y - s * 0.4, x + s * 0.4, y + s * 0.4, color, alpha, w)
    line(c, x + s * 0.4, y - s * 0.4, x - s * 0.4, y + s * 0.4, color, alpha, w)


def progress_bar(c, x, y, w, h, k, color="cyan", bg="#FFFFFF", alpha=1.0, r=None):
    r = h / 2 if r is None else r
    c.drawRRect(rrect(x, y, w, h, r), paint(bg, 0.08 * alpha))
    kk = clamp01(k)
    if kk > 0.002:
        c.drawRRect(rrect(x, y, max(h, w * kk), h, r), paint(color, 0.95 * alpha))
        if kk * w > h * 2:
            glow(c, x + w * kk - h, y + h / 2, h * 2.2, color, 0.35 * alpha)


def draw_img(c, img, x, y, w, h, alpha=1.0, r=0, sampling=True):
    if img is None or alpha <= 0.004:
        return
    op = skia.SamplingOptions(skia.FilterMode.kLinear) if sampling else skia.SamplingOptions()
    p = skia.Paint(AntiAlias=True)
    p.setAlphaf(clamp01(alpha))
    src = skia.Rect.MakeWH(img.width(), img.height())
    dst = skia.Rect.MakeXYWH(x, y, w, h)
    if r > 0:
        c.save()
        cp = skia.Path()
        cp.addRRect(rrect(x, y, w, h, r))
        c.clipPath(cp, True)
        c.drawImageRect(img, src, dst, op, p)
        c.restore()
    else:
        c.drawImageRect(img, src, dst, op, p)


def hex_grid_bg(c, alpha=0.035):
    p = paint("#9ED8FF", alpha, stroke=1.0)
    for x in range(-H, W + H, 120):
        c.drawLine(x, 0, x + H, H, p)
    for x in range(0, W + H, 120):
        c.drawLine(x, 0, x - H, H, p)


def make_background():
    """Static pre-rendered background (deep navy gradient + subtle grid + vignette)."""
    s = skia.Surface.MakeRasterN32Premul(W, H)
    c = s.getCanvas()
    sh = skia.GradientShader.MakeLinear(
        [skia.Point(0, 0), skia.Point(W * 0.9, H)],
        [col("#060D1D"), col("#081528"), col("#050B18")],
        [0.0, 0.55, 1.0],
    )
    c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=sh))
    # faint grid
    gp = skia.Paint(AntiAlias=True, Color=col("#7FB6FF", 0.045), StrokeWidth=1)
    for x in range(0, W + 1, 60):
        c.drawLine(x, 0, x, H, gp)
    for y in range(0, H + 1, 60):
        c.drawLine(0, y, W, y, gp)
    # fixed radial accents
    glow(c, 260, 180, 650, "blue", 0.16)
    glow(c, 1750, 880, 720, "cyan", 0.10)
    glow(c, 960, 1150, 800, "blue", 0.10)
    # vignette
    v = skia.GradientShader.MakeRadial(
        skia.Point(W * 0.5, H * 0.48), 1150,
        [skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 0), skia.Color(0, 0, 0, 165)],
        [0.0, 0.62, 1.0],
    )
    c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Shader=v))
    return s.makeImageSnapshot()


def draw_top_marks(c, ch, t_abs, chapter_alpha=1.0, total_chapters=9):
    """Persistent editorial header: brand left, chapter right, schematic badge."""
    # brand
    c.drawRRect(rrect(64, 44, 38, 38, 10), paint("cyan", 0.16 * chapter_alpha))
    c.drawRRect(rrect(64, 44, 38, 38, 10), paint("cyan", 0.7 * chapter_alpha, stroke=1.4))
    text(c, "MP", 83, 72, 20, "cyan", chapter_alpha, "num", "center", embolden=True)
    text(c, "MEMORY PENDANT", 116, 63, 17, "text", 0.82 * chapter_alpha, "num", tracking=2.4)
    text(c, "语音触发的多模态记忆系统", 116, 85, 14, "muted", 0.75 * chapter_alpha, "cjk_r", tracking=1.2)
    # chapter tag
    text(c, f"{ch['no']} / 0{total_chapters}", 1856, 62, 20, "cyan", chapter_alpha, "num", "right", tracking=1.5)
    text(c, ch["title"], 1856, 88, 15, "muted", 0.8 * chapter_alpha, "cjk_r", "right", tracking=1.2)
    # rule
    line(c, 64, 104, 1856, 104, "#FFFFFF", 0.10 * chapter_alpha, 1)
    # schematic badge (honesty marker)
    txt = "程序化技术演示 · 数据源自真实实测日志"
    w = text_w(txt, 15, "cjk_r") + 30
    pill(c, 64, 1016, w, 30, color="muted", fill=0.10, alpha=0.8 * chapter_alpha, stroke=0.8, label=txt, size=15, kind="cjk_r")


def draw_local_badge(c, x, y, s, alpha=0.9, color="gold"):
    """Small '原理示意' / '流程可视化' authenticity tag."""
    if alpha <= 0.004:
        return
    w = text_w(s, 15, "cjk") + 26
    c.drawRRect(rrect(x, y, w, 28, 8), paint("#0A152A", 0.85 * alpha))
    c.drawRRect(rrect(x, y, w, 28, 8), paint(color, 0.55 * alpha, stroke=1.1))
    c.drawCircle(x + 14, y + 14, 3.2, paint(color, 0.9 * alpha))
    m = font(15, "cjk").getMetrics()
    text(c, s, x + 24, y + 14 + (m.fDescent - m.fAscent) / 2 - m.fDescent, 15, color, 0.92 * alpha, "cjk")


def chapter_header(c, ch, tl, total, alpha=1.0, sub=None):
    """Opening slate for each chapter: big index, title, English label, thin rules."""
    k = ease_out(seg(tl, 0.0, 0.75)) * alpha
    out = 1 - ease_io(seg(tl, total - 0.45, total)) if total else 1.0
    a = k * out
    # ghost number
    text(c, ch["no"], 150, 640, 430, "cyan", 0.055 * a, "num", embolden=True)
    line(c, 150, 500, 150 + 120 * a, 500, "gold", 0.9 * a, 3)
    text(c, f"CHAPTER {ch['no']}", 150, 330, 22, "gold", 0.95 * a, "num", tracking=4.0)
    text(c, ch["title"], 150, 442, 86, "text", a, "cjk", embolden=False, tracking=2)
    text(c, ch["en"], 152, 482, 22, "muted", 0.85 * a, "num", tracking=3.2)
    if sub:
        text(c, sub, 152, 560, 24, "muted", 0.85 * a, "cjk_r")
    # slide-out wipe line
    line(c, 150, 618, 150 + 520 * ease_out(seg(tl, 0.15, 1.1)), 618, "#FFFFFF", 0.22 * a, 1)


def scene_fade(c, tl, dur, fin=0.35, fout=0.3):
    """Global fade envelope for a chapter."""
    return min(ease_io(seg(tl, 0, fin)), 1 - ease_io(seg(tl, dur - fout, dur)))
