# -*- coding: utf-8 -*-
"""Scenes 01-03: intro, hardware architecture, boot & state machine."""
import math

import skia

from script_data import MEM, MODEL, STUDENT, PERF
from theme import *  # noqa: F401,F403


# ---------------------------------------------------------------------------
# 01 INTRO
# ---------------------------------------------------------------------------
def poster_pendant(c, cx, cy, s, t, accent=1.0):
    """Minimal pendant poster: glowing halo, capsule body, camera eye, mic grille."""
    pulse = 0.5 + 0.5 * math.sin(t * 1.6)
    # halo rings
    for i, rr in enumerate((250, 300, 360)):
        ring(c, cx, cy, rr * s, "cyan", (0.16 - i * 0.04) * accent * (0.7 + 0.3 * pulse), 1.4, dash=[3, 12], offset=t * 18 * (1 if i % 2 else -1))
    glow(c, cx, cy, 330 * s, "cyan", 0.22 * accent)
    glow(c, cx, cy, 180 * s, "blue", 0.28 * accent)
    # lanyard
    lp = paint("#C9A15B", 0.85 * accent, stroke=5 * s, cap="round")
    path = skia.Path()
    path.moveTo(cx - 14 * s, cy - 150 * s)
    path.cubicTo(cx - 30 * s, cy - 330 * s, cx - 120 * s, cy - 420 * s, cx - 40 * s, cy - 520 * s)
    c.drawPath(path, lp)
    path2 = skia.Path()
    path2.moveTo(cx + 14 * s, cy - 150 * s)
    path2.cubicTo(cx + 30 * s, cy - 330 * s, cx + 120 * s, cy - 420 * s, cx + 40 * s, cy - 520 * s)
    c.drawPath(path2, lp)
    # capsule body
    body = rrect(cx - 124 * s, cy - 160 * s, 248 * s, 320 * s, 92 * s)
    sh = skia.GradientShader.MakeLinear(
        [skia.Point(cx - 120 * s, cy - 160 * s), skia.Point(cx + 120 * s, cy + 160 * s)],
        [col("#1C3559", 0.98 * accent), col("#0B1830", 0.98 * accent), col("#122846", 0.98 * accent)],
        [0.0, 0.55, 1.0],
    )
    c.drawRRect(body, skia.Paint(AntiAlias=True, Shader=sh))
    c.drawRRect(body, paint("#8FE6FF", 0.55 * accent, stroke=2.2))
    # top highlight
    c.save()
    c.clipRRect(body, True)
    gloss = skia.GradientShader.MakeLinear(
        [skia.Point(cx - 124 * s, cy - 160 * s), skia.Point(cx + 40 * s, cy + 20 * s)],
        [col("#FFFFFF", 0.20 * accent), col("#FFFFFF", 0.0)],
    )
    c.drawRRect(rrect(cx - 124 * s, cy - 160 * s, 248 * s, 190 * s, 92 * s), skia.Paint(AntiAlias=True, Shader=gloss))
    c.restore()
    # camera lens
    lens_r = 54 * s
    c.drawCircle(cx, cy - 38 * s, lens_r + 10 * s, paint("#3DDCFF", 0.55 * accent, stroke=3.2 * s))
    c.drawCircle(cx, cy - 38 * s, lens_r, paint("#030914", 0.98))
    # iris
    ir = skia.GradientShader.MakeRadial(skia.Point(cx - 12 * s, cy - 52 * s), lens_r * 1.2, [col("#5CE6FF", 0.95), col("#1668B8", 0.9), col("#06142A", 0.98)])
    c.drawCircle(cx, cy - 38 * s, lens_r * 0.78, skia.Paint(AntiAlias=True, Shader=ir))
    c.drawCircle(cx - 14 * s, cy - 54 * s, lens_r * 0.22, paint("#E8FBFF", 0.85 * accent))
    # mic grille
    for i in range(5):
        for j in range(4):
            gx = cx - 40 * s + i * 20 * s
            gy = cy + 62 * s + j * 16 * s
            c.drawCircle(gx, gy, 3.4 * s, paint("#7FB6FF", 0.65 * accent))
    # status led
    c.drawCircle(cx, cy + 136 * s, 4.2 * s, paint("green", (0.55 + 0.45 * pulse) * accent))
    glow(c, cx, cy + 136 * s, 18 * s, "green", 0.5 * accent)


def scene_intro(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    # --- opening identity card over an abstract backdrop (first segment) ---
    # left copy
    a1 = ease_out(seg(tl, 0.15, 0.95)) * out_a
    a2 = ease_out(seg(tl, 0.35, 1.15)) * out_a
    a3 = ease_out(seg(tl, 0.6, 1.4)) * out_a
    line(c, 150, 300, 150 + 96, 300, "gold", 0.95 * a1, 4)
    text(c, "FINAL PROJECT · 2026", 150, 264, 22, "gold", 0.9 * a1, "num", tracking=4.5)
    text(c, "Memory Pendant", 142, 410 + 14 * (1 - a1), 104, "text", a2, "num", embolden=True, shadow=(0, 6))
    # Chinese product name
    text(c, "记忆吊坠", 148, 518, 62, "cyan", a2, "cjk", tracking=14, shadow=(0, 4))
    text(c, "一枚会听、会看、会记忆的智能吊坠", 150, 590 + 10 * (1 - a3), 32, "text", 0.9 * a3, "cjk_r", tracking=2)

    # problem statement strip
    prob_a = ease_out(seg(tl, 1.0, 1.8)) * out_a
    pills = ["听见即记录", "端侧实时推理", "可回看的记忆"]
    px = 150
    for i, p in enumerate(pills):
        w = text_w(p, 26, "cjk") + 46
        pill(c, px, 648, w, 52, color="cyan" if i != 1 else "gold", fill=0.10, alpha=prob_a, stroke=1.2, label=p, size=26)
        px += w + 16

    # student credit (small, bottom-left but above schematic badge)
    sa = ease_out(seg(tl, 0.8, 1.5)) * out_a
    text(c, f"{STUDENT['name']}  ·  {STUDENT['college']}  ·  {STUDENT['class_name']}", 150, 760, 24, "muted", 0.95 * sa, "cjk_r")
    text(c, f"学号 {STUDENT['student_id']}", 150, 794, 22, "dim", 0.95 * sa, "cjk_r", tracking=1)

    # right poster
    pa = ease_out(seg(tl, 0.3, 1.3)) * out_a
    if pa > 0:
        poster_pendant(c, 1420, 560, 0.86, tl, pa)

    # subtle drifting labels around poster
    labels = [("WAKE", "Hi ESP"), ("VISION", "Cat / Dog"), ("AUDIO", "10 s · 16 kHz"), ("STORAGE", "SD · 3 files")]
    la = ease_out(seg(tl, 1.2, 2.0)) * out_a
    pos = [(1040, 240), (1600, 300), (1580, 720), (1010, 770)]
    for i, ((k, v), (x, y)) in enumerate(zip(labels, pos)):
        fl = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(tl * 1.3 + i * 1.7))
        c.drawCircle(x - 12, y - 6, 3.2, paint("cyan", 0.9 * la * fl))
        text(c, k, x, y, 16, "cyan", 0.75 * la, "num", tracking=2.2)
        text(c, v, x, y + 26, 21, "text", 0.85 * la, "cjk_r")

    # bottom progress hint
    text(c, "按章节推进 · 全程使用真实实测数据", 1856, 1032, 17, "dim", 0.85 * out_a, "cjk_r", "right")


# ---------------------------------------------------------------------------
# 02 HARDWARE ARCHITECTURE
# ---------------------------------------------------------------------------
def isometric_box(c, cx, cy, w, d, h, color_top, color_left, color_right, alpha=1.0, stroke_color="cyan", stroke_alpha=0.6, stroke_w=1.6):
    """Simple 3D-ish isometric chip/block."""
    def P(ix, iy, iz):
        # iso projection
        x = cx + (ix - iy) * 0.866 * w
        y = cy + (ix + iy) * 0.5 * w - iz * h + d
        return (x, y)

    top = [P(-0.5, -0.5, 1), P(0.5, -0.5, 1), P(0.5, 0.5, 1), P(-0.5, 0.5, 1)]
    left = [P(-0.5, 0.5, 1), P(0.5, 0.5, 1), P(0.5, 0.5, 0), P(-0.5, 0.5, 0)]
    right = [P(0.5, -0.5, 1), P(0.5, 0.5, 1), P(0.5, 0.5, 0), P(0.5, -0.5, 0)]

    def poly(pts, fill_color, a):
        path = skia.Path()
        path.moveTo(*pts[0])
        for p in pts[1:]:
            path.lineTo(*p)
        path.close()
        c.drawPath(path, paint(fill_color, a * alpha))
        c.drawPath(path, paint(stroke_color, stroke_alpha * alpha, stroke=stroke_w))

    poly(left, color_left, 0.95)
    poly(right, color_right, 0.95)
    poly(top, color_top, 0.98)
    return top


def scene_hardware(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    # chapter slate for first 1.9 s
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="ESP32-S3-EYE · 四层总线与五个外设")

    a = ease_out(seg(tl, 1.3, 2.2)) * out_a
    slide = (1 - ease_out(seg(tl, 1.3, 2.3))) * 40

    # Header at top of content
    text(c, "以 ESP32-S3-EYE 为核心的串行硬件架构", 120, 170 + slide, 40, "text", a, "cjk", embolden=False)
    text(c, "SERIAL BY DESIGN · 不并行争抢，每一步独占资源", 122, 204 + slide, 18, "muted", 0.9 * a, "cjk_r", tracking=1.6)
    draw_local_badge(c, 1560, 146, "三维结构原理示意", 0.9 * a)

    # ---------- 3D SoC board center ----------
    bx, by = 960, 500 + slide * 0.4
    # board base plane shadow
    c.drawOval(skia.Rect.MakeXYWH(bx - 300, by + 150, 600, 90), skia.Paint(AntiAlias=True, Color=col("cyan", 0.10 * a), MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 30)))
    # PCB surface
    pcb = skia.Path()
    pcb_pts = [(bx - 210, by + 60), (bx + 60, by - 30), (bx + 250, by + 50), (bx - 20, by + 150)]
    pcb.moveTo(*pcb_pts[0])
    for p in pcb_pts[1:]:
        pcb.lineTo(*p)
    pcb.close()
    c.drawPath(pcb, paint("#0E2B3A", 0.92 * a))
    c.drawPath(pcb, paint("#3DDCFF", 0.35 * a, stroke=1.4))

    # ---- connector nodes around, with data flow ----
    nodes = [
        # key, title, subtitle, x, y, w, accent
        ("camera", "OV2640 摄像头", "240×240 · RGB565 · 115,200 B", 235, 300, "cyan"),
        ("lcd", "板载 LCD 显示", "状态反馈 · 实时刷新", 1500, 290, "cyan"),
        ("voice", "I2S 数字麦克风", "WakeNet9 + MultiNet7", 235, 690, "gold"),
        ("sd", "microSD 存储", "SDMMC 1-bit · FATFS", 1480, 700, "gold"),
        ("button", "GPIO0 按键", "备用触发 · 与语音同路径", 810, 786, "violet"),
    ]
    # draw connectors first so cards sit above
    cx, cy = 960, 470
    focus = int((tl - 2.2) / 2.2) % 5 if tl > 2.4 else -1
    for i, (key, title, sub, x, y, accent) in enumerate(nodes):
        nx = x + (0 if x < 960 else 0)
        ny = y
        # compute anchor near card edge toward center
        tx = 960 if abs(x - 960) > 100 else 960
        ty = 470
        # animated data pulse along connection
        if not (tl > 3.4):
            prog = 0
        else:
            prog = 1.0
        if key == "button":
            pts = [(960, 786 - 46), (cx, cy)]
        else:
            pts = [(x + 210 if x < 960 else x - 10, ny + 45), (cx, cy)]
        active = (focus == i)
        ca = (0.54 if active else 0.28) * a
        line(c, pts[0][0], pts[0][1], pts[1][0], pts[1][1], accent, ca * prog, 2.4 if active else 1.4)
        if tl > 3.4:
            # travelling dot
            k = ((tl * 0.55 + i * 0.21) % 1.0)
            px = pts[0][0] + (pts[1][0] - pts[0][0]) * k
            py = pts[0][1] + (pts[1][1] - pts[0][1]) * k
            c.drawCircle(px, py, 5 if active else 3.4, paint(accent, (0.95 if active else 0.7) * a))
            glow(c, px, py, 20 if active else 12, accent, (0.55 if active else 0.3) * a)

    # central chip: isometric layered SoC
    isometric_box(c, bx, by + 40, 150, 0, 84, "#1B4D7A", "#0D2A47", "#123C61", alpha=a, stroke_color="#5CE6FF", stroke_alpha=0.75)
    # inner die on top
    isometric_box(c, bx, by + 40, 134, 0, 18, "#2B6EA8", "#164A78", "#1D5A8C", alpha=a, stroke_color="#B9F3FF", stroke_alpha=0.8)
    # Label on chip face (centred on the top die plane, kept clear of the die edges)
    text(c, "ESP32-S3", bx, by + 16, 22, "text", 0.95 * a, "num", embolden=True, tracking=0.8, align="center", shadow=(0, 2))
    text(c, "DUAL-CORE · 240 MHz", bx, by + 35, 11, "cyan", 0.92 * a, "num", "center", tracking=0.6, shadow=(0, 1))

    # memory callouts under chip
    mem = [("8 MB Flash", "app · srmodels · catdog", 620, 686), ("8 MB PSRAM", "模型 / 语音 / 图像缓冲", 1140, 686)]
    for i, (t1, t2, x, y) in enumerate(mem):
        ma = ease_out(seg(tl, 2.4 + i * 0.3, 3.2 + i * 0.3)) * a
        card(c, x, y, 300, 76, 16, alpha=0.95 * ma, accent="cyan" if i == 0 else "gold")
        text(c, t1, x + 26, y + 32, 24, "text", ma, "num", embolden=True)
        text(c, t2, x + 26, y + 58, 15, "muted", ma, "cjk_r")
        c.drawCircle(x + 15, y + 20, 3, paint("cyan" if i == 0 else "gold", ma))

    # side nodes
    for i, (key, title, sub, x, y, accent) in enumerate(nodes):
        na = ease_out(seg(tl, 1.7 + i * 0.18, 2.5 + i * 0.18)) * a
        if na <= 0:
            continue
        w, h = 300, 92
        active = (focus == i)
        bump = 6 * math.sin(clamp01(seg(tl, 2.2 + i * 2.2, 2.5 + i * 2.2)) * math.pi)
        yy = y + (0 if key != "button" else 0) - bump
        glow_rect(c, x, yy, w, h, accent, (0.30 if active else 0.10) * na, 22)
        card(c, x, yy, w, h, 18, alpha=na, accent=accent if active else None)
        # icon chip
        c.drawRRect(rrect(x + 16, yy + 22, 44, 44, 12), paint(accent, 0.16 * na))
        c.drawRRect(rrect(x + 16, yy + 22, 44, 44, 12), paint(accent, 0.65 * na, stroke=1.3))
        draw_node_icon(c, key, x + 38, yy + 44, accent, na)
        text(c, title, x + 74, yy + 42, 24, "text", na, "cjk", embolden=False)
        text(c, sub, x + 74, yy + 68, 15, "muted", na, "cjk_r")

    # chapter 2 source note (kept above the subtitle band)
    text(c, "硬件引脚以工程源码为准 · 视觉为架构原理示意", 1856, 898, 14, "dim", 0.75 * a, "cjk_r", "right")


def draw_node_icon(c, key, x, y, color, a=1.0):
    p = paint(color, 0.95 * a, stroke=2.2, cap="round")
    if key == "camera":
        c.drawRRect(rrect(x - 12, y - 9, 24, 18, 4), p)
        c.drawCircle(x, y, 5.2, p)
        c.drawCircle(x, y, 1.6, paint(color, 0.95 * a))
    elif key == "lcd":
        c.drawRRect(rrect(x - 13, y - 9, 26, 18, 3), p)
        c.drawLine(x - 8, y + 12, x + 8, y + 12, p)
        c.drawLine(x, y + 9, x, y + 12, p)
    elif key == "voice":
        c.drawRRect(rrect(x - 6, y - 13, 12, 16, 6), p)
        c.drawArc(skia.Rect.MakeXYWH(x - 10, y - 10, 20, 20), 20, 140, False, p)
        c.drawLine(x, y + 10, x, y + 14, p)
    elif key == "sd":
        path = skia.Path()
        path.moveTo(x - 10, y - 12)
        path.lineTo(x + 4, y - 12)
        path.lineTo(x + 11, y - 5)
        path.lineTo(x + 11, y + 12)
        path.lineTo(x - 10, y + 12)
        path.close()
        c.drawPath(path, p)
        c.drawLine(x - 4, y - 7, x + 3, y - 7, p)
    elif key == "button":
        c.drawCircle(x, y, 12, p)
        c.drawCircle(x, y, 4.5, p)


# ---------------------------------------------------------------------------
# 03 BOOT & STATE MACHINE
# ---------------------------------------------------------------------------
STATES = [
    ("IDLE", "待机"), ("LISTENING", "倾听"), ("COMMAND", "命令"), ("CAPTURE", "拍照"),
    ("RECORD", "录音"), ("INFER", "推理"), ("SAVE", "存卡"), ("FEEDBACK", "反馈"),
]


def scene_boot(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="上电 3.2 秒 · 八个子系统 · 单控制器状态机")

    a = ease_out(seg(tl, 1.2, 2.1)) * out_a
    slide = (1 - ease_out(seg(tl, 1.2, 2.2))) * 40

    # ---------------- left: boot sequence ----------------
    lx, ly, lw = 110, 185 + slide, 760
    ba = ease_out(seg(tl, 1.4, 2.2)) * a
    text(c, "启动阶段标记", lx, ly, 28, "text", ba, "cjk")
    text(c, "evidence/P8/final-boot.log · p6_ready=1", lx, ly + 30, 16, "muted", 0.85 * ba, "mono")
    subs = [("display", "LCD 显示"), ("camera_task", "相机任务"), ("camera_ready", "相机就绪"),
            ("recorder", "录音器"), ("storage", "SD 存储"), ("classifier", "分类器"),
            ("voice", "语音前端"), ("button", "GPIO0 按键")]
    sx0 = 140
    row_y = ly + 86
    # progressive check list appears 2.0..5.2s
    base = 2.25
    step = 0.32
    for i, (k, label) in enumerate(subs):
        ra = ease_out(seg(tl, base + i * step, base + i * step + 0.3)) * ba
        if ra <= 0:
            continue
        yy = row_y + i * 50
        # row pill
        card(c, lx, yy - 20, lw, 42, 12, alpha=0.88 * ra, fill_top="#0F213C", fill_bot="#0B192F", border=0.08)
        c.drawRRect(rrect(lx + 14, yy - 9, 18, 18, 5), paint("green", 0.28 * ra))
        check(c, lx + 23, yy, 11, "green", ra, 2.4)
        text(c, k, lx + 48, yy + 6, 19, "text", 0.95 * ra, "mono")
        text(c, label, lx + 290, yy + 6, 18, "muted", ra, "cjk_r")
        text(c, "ESP_OK", lx + lw - 22, yy + 6, 18, "green", ra, "mono_b", "right")

    # boot summary bottom
    sm = ease_out(seg(tl, 2.5 + 8 * step, 3.6 + 8 * step)) * ba
    text(c, "11 / 11", lx, ly + 86 + 8 * 50 + 26, 44, "cyan", sm, "num", embolden=True)
    text(c, "项启动字段均为 ESP_OK", lx + 150, ly + 86 + 8 * 50 + 22, 22, "muted", sm, "cjk_r")
    text(c, "耗时 3.18 s（约 3.2 s）", lx + 470, ly + 86 + 8 * 50 + 22, 22, "gold", sm, "cjk_r")

    # ---------------- right: state machine ----------------
    rx0, ry0 = 980, 200 + slide * 0.3
    ra = ease_out(seg(tl, 1.8, 2.6)) * a
    text(c, "单控制器状态机", 990, ry0, 30, "text", ra, "cjk")
    text(c, "每次状态迁移写入日志 · 唯一写者串行推进", 990, ry0 + 32, 17, "muted", 0.85 * ra, "cjk_r")
    draw_local_badge(c, 1640, ry0 - 30, "流程可视化", 0.9 * ra)

    # circular arrangement of 8 states
    cx, cy = 1420, 512 + slide * 0.3
    R = 242
    pos = []
    for i in range(8):
        ang = -math.pi / 2 + i * (2 * math.pi / 8)
        pos.append((cx + R * math.cos(ang), cy + R * math.sin(ang)))

    # progress: simulate full cycle from 2.6s -> 14s (once), then hold
    cyc_start, cyc_end = 2.7, 11.9
    if tl < cyc_start:
        cur_node = 0
        frac = 0.0
    else:
        u = (tl - cyc_start) / (cyc_end - cyc_start)
        u = min(u, 1.0)
        cur_node = min(7, int(u * 8))
        frac = (u * 8) % 1.0 if u < 1 else 1.0

    # base ring
    ring(c, cx, cy, R, "cyan", 0.13 * ra, 1.4)
    ring(c, cx, cy, R - 26, "cyan", 0.07 * ra, 1.0, dash=[4, 10], offset=-tl * 10)

    # state nodes + arrows
    for i, (name, zh) in enumerate(STATES):
        x, y = pos[i]
        na = ease_out(seg(tl, 2.0 + i * 0.09, 2.6 + i * 0.09)) * ra
        nxt = pos[(i + 1) % 8]
        # curved arrow along ring
        ang0 = -math.pi / 2 + i * (2 * math.pi / 8)
        ang1 = ang0 + 2 * math.pi / 8
        steps = 16
        apts = []
        for k in range(steps + 1):
            aa = ang0 + (ang1 - ang0) * k / steps
            apts.append((cx + R * math.cos(aa), cy + R * math.sin(aa)))
        # skip arc near nodes
        ca = 0.42 * na
        done = (u := max(0.0, min(1.0, (tl - cyc_start) / (cyc_end - cyc_start)))) * 8 if tl >= cyc_start else 0
        if i < done:
            ca = 0.95
        polyline(c, apts, "cyan" if i < 7 else "gold", ca * ra, 2.6 if i < done else 1.6, 0.70, prog=None) if False else None
        polyline(c, apts[1:-1], "cyan" if i < 7 else "gold", ca * ra, 2.8 if i < done else 1.6)
        # arrow head at end
        ex, ey = apts[-3]
        ang = math.atan2(apts[-2][1] - apts[-4][1], apts[-2][0] - apts[-4][0])
        for s in (-0.52, 0.52):
            c.drawLine(ex, ey, ex - 11 * math.cos(ang + s), ey - 11 * math.sin(ang + s), paint("cyan" if i < 7 else "gold", ca * ra, stroke=2.4, cap="round"))

        active = (i == cur_node) and tl >= cyc_start
        # node glow + circle
        if active:
            glow(c, x, y, 86, "gold" if i == 2 else "cyan", 0.55 * ra)
            glow(c, x, y, 60, "gold", 0.30 * ra * (0.6 + 0.4 * math.sin(tl * 7)))
        c.drawCircle(x, y, 46, paint("#0A1730", 0.97 * na))
        c.drawCircle(x, y, 46, paint("gold" if i == 2 and active else "cyan", (0.95 if active else 0.55) * na, stroke=3.0 if active else 1.8))
        if active:
            ring(c, x, y, 54 + 4 * math.sin(tl * 6), "cyan", 0.35 * ra, 1.2)
        # index
        text(c, f"{i + 1}", x, y - 6, 15, "gold" if active else "dim", na, "num", "center", tracking=1)
        text(c, name, x, y + 14, 14 if len(name) > 7 else 15, "text" if active else "muted", na, "num", "center", tracking=0.6)
        text(c, zh, x, y + 66, 16, "cyan" if active else "dim", na, "cjk_r", "center")

    # center info
    c.drawCircle(cx, cy, 108, paint("#08152B", 0.94 * ra))
    c.drawCircle(cx, cy, 108, paint("cyan", 0.28 * ra, stroke=1.6))
    if tl < cyc_start:
        text(c, "READY", cx, cy - 6, 30, "cyan", ra, "num", "center", tracking=2)
        text(c, "等待触发", cx, cy + 26, 18, "muted", ra, "cjk_r", "center")
    else:
        label = "TRIGGER" if cur_node < 2 else ("CAPTURE" if cur_node == 3 else "")
        text(c, "STATE", cx, cy - 38, 14, "dim", ra, "num", "center", tracking=2.4)
        nm = STATES[cur_node][0] if cur_node != 2 else "COMMAND"
        text(c, nm if len(nm) <= 9 else nm[:9], cx, cy + 4, 26, "text", ra, "num", "center", embolden=True)
        text(c, STATES[cur_node][1], cx, cy + 36, 22, "gold", ra, "cjk", "center")
        text(c, "session 1", cx, cy + 66, 14, "dim", ra, "mono", "center")

    # timeline footer inside right panel (kept above the subtitle band at y≈896)
    text(c, "IDLE → LISTENING → COMMAND → CAPTURE → RECORD → INFER → SAVE → FEEDBACK → IDLE", 960, 840, 21, "muted", 0.9 * ra, "mono", "center")
    fa = ease_out(seg(tl, 2.6, 3.6)) * ra
    pill(c, 1090, 850, 440, 36, color="gold", fill=0.10, alpha=fa, stroke=1.0, label="超时 / 取消 / 错误 → FEEDBACK → IDLE", size=15, kind="cjk")
