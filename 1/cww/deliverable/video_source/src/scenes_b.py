# -*- coding: utf-8 -*-
"""Scenes 04-05: voice interaction and on-device vision AI."""
import math

import skia

from script_data import MODEL, MEM, PERF, STRESS_CONF, STRESS_RECORDS
from theme import *  # noqa: F401,F403


# ---------------------------------------------------------------------------
# 04 VOICE
# ---------------------------------------------------------------------------
def waveform(c, x, y, w, h, color, alpha, phase=0.0, seed=0.0, amp=0.6, bars=44, active_k=1.0):
    """Schematic waveform bars (原理示意)."""
    if alpha <= 0.004:
        return
    bw = w / bars
    for i in range(bars):
        k = i / (bars - 1)
        env = 0.25 + 0.75 * math.sin(math.pi * k) ** 0.8
        v = 0.35 + 0.65 * abs(math.sin(phase * 2.2 + i * 0.55 + seed))
        v2 = 0.3 + 0.7 * abs(math.sin(phase * 1.1 + i * 0.27 + seed * 1.7))
        hh = h * env * amp * (0.55 * v + 0.45 * v2) * active_k
        cx = x + i * bw + bw / 2
        rr = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(cx - bw * 0.26, y + h / 2 - hh / 2, bw * 0.52, max(2, hh)), bw * 0.26, bw * 0.26)
        c.drawRRect(rr, paint(color, alpha))


def command_chip(c, x, y, w, h, cid, zh, py, action, color, alpha, active=False, pulse=0.0):
    if alpha <= 0.004:
        return
    if active:
        glow_rect(c, x, y, w, h, color, (0.30 + 0.14 * pulse) * alpha, 22)
    card(c, x, y, w, h, 16, alpha=alpha, accent=color if active else None, fill_top="#11233F" if active else "#0D1A30")
    c.drawCircle(x + 34, y + h / 2, 18, paint(color, (0.95 if active else 0.22) * alpha))
    text(c, str(cid), x + 34, y + h / 2 + 7, 21, "bg0" if active else color, alpha, "num", "center", embolden=True)
    text(c, zh, x + 66, y + h / 2 + 2, 28, "text", alpha, "cjk")
    text(c, py, x + 66, y + h / 2 + 26, 15, "muted", 0.9 * alpha, "mono")
    text(c, action, x + w - 18, y + h / 2 + 6, 15, color, (0.95 if active else 0.65) * alpha, "cjk_r", "right")


def scene_voice(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="WakeNet9 唤醒 + MultiNet7 中文命令 · 运行时注入三条命令")
        return
    a = ease_out(seg(tl, 1.9, 2.7)) * out_a
    slide = (1 - ease_out(seg(tl, 1.9, 2.8))) * 36

    text(c, "两级语音前端：先唤醒，再听命令", 110, 168 + slide, 40, "text", a, "cjk")
    text(c, "WAKE THEN COMMAND · 两条模型各司其职，串行交接", 112, 202 + slide, 18, "muted", 0.9 * a, "cjk_r", tracking=1.4)
    draw_local_badge(c, 1590, 142, "声波与模型流为原理示意", 0.9 * a)

    segs = ch["segs"]
    t_cmd = segs[1]["start"]
    t_cmp = segs[2]["start"]
    t_fix = segs[3]["start"]

    # ---------------- LEFT: WakeNet card ----------------
    lx, ly, lw, lh = 110, 244, 776, 286
    wa = ease_out(seg(tl, 2.0, 2.8)) * a
    wake_active = (tl < t_cmd + 1.0)
    card(c, lx, ly, lw, lh, 24, alpha=wa, accent="cyan" if wake_active else None, fill_top="#10233F", fill_bot="#091528")
    text(c, "① 唤醒级", lx + 28, ly + 42, 17, "cyan", 0.9 * wa, "cjk_r", tracking=1.2)
    text(c, "WakeNet9 · wn9_hiesp", lx + 28, ly + 84, 33, "text", wa, "num", embolden=True)
    text(c, "唤醒词", lx + 548, ly + 42, 16, "muted", 0.85 * wa, "cjk_r", "right")
    text(c, "「嗨 ESP」", lx + 548, ly + 84, 33, "gold", wa, "cjk", "right")

    wy = ly + 130
    phase = tl * 2.2
    amp = 0.35 + (0.65 if wake_active else 0.15) * (0.7 + 0.3 * math.sin(tl * 3.1))
    waveform(c, lx + 28, wy, lw - 56, 78, "cyan" if wake_active else "dim", 0.85 * wa, phase, 1.3, amp, bars=46)
    hline(c, lx + 28, lx + lw - 28, wy + 39, "cyan", 0.18 * wa, 1)
    draw_local_badge(c, lx + lw - 122, ly + 104, "原理示意", 0.85 * wa, "dim")

    st = "WAIT_WAKE · 持续监听" if tl < 4.9 else "wake=ESP_OK · 进入 LISTENING"
    st_col = "muted" if tl < 4.9 else "green"
    pill(c, lx + 28, ly + 226, 360, 40, color=st_col, fill=0.12, alpha=wa, stroke=1.0, label=st, size=17, kind="mono" if tl < 4.9 else "cjk")
    text(c, "volume ≈ -47 dBFS（空闲遥测）", lx + lw - 28, ly + 250, 16, "muted", 0.85 * wa, "cjk_r", "right")

    # ---------------- RIGHT: MultiNet card ----------------
    rx, ry, rw, rh = 940, 244, 870, 430
    ma = ease_out(seg(tl, 2.15, 2.95)) * a
    cmd_active = (t_cmd - 0.6 <= tl < t_fix)
    card(c, rx, ry, rw, rh, 24, alpha=ma, accent="gold" if cmd_active else None, fill_top="#10233F", fill_bot="#091528")
    text(c, "② 命令级", rx + 28, ry + 42, 17, "gold", 0.9 * ma, "cjk_r", tracking=1.2)
    text(c, "MultiNet7 · mn7_cn", rx + 28, ry + 84, 33, "text", ma, "num", embolden=True)
    pill(c, rx + rw - 240, ry + 24, 212, 36, color="gold", fill=0.12, alpha=ma, stroke=1.0, label="倾听窗口 8000 ms", size=16)

    inj_a = ease_out(seg(tl, t_cmd - 0.55, t_cmd + 0.25)) * ma
    steps = ["alloc", "clear", "add ×3", "update"]
    sx = rx + 28
    text(c, "运行时注入", rx + 28, ry + 126, 15, "muted", 0.9 * inj_a, "cjk_r")
    sx += 92
    for i, s in enumerate(steps):
        w = text_w(s, 15, "mono") + 24
        pill(c, sx, ry + 106, w, 30, color="cyan", fill=0.10, alpha=inj_a, stroke=0.9, label=s, size=15, kind="mono")
        if i < len(steps) - 1:
            chevron(c, sx + w + 13, ry + 121, 12, "dim", 0.9 * inj_a, 2)
        sx += w + 28

    cmds = [(1, "拍照", "pai zhao", "START_MEMORY_FLOW"),
            (2, "记录", "ji lu", "START_MEMORY_FLOW"),
            (3, "取消", "qu xiao", "CANCEL → IDLE")]
    active_i = 0
    if tl >= t_cmd + 1.1:
        u = tl - (t_cmd + 1.1)
        active_i = int(u / 1.55) % 3
    if tl < t_cmd:
        active_i = -1
    for i, (cid, zh, py, act) in enumerate(cmds):
        ca = ease_out(seg(tl, t_cmd - 0.3 + i * 0.14, t_cmd + 0.3 + i * 0.14)) * ma
        cy = ry + 152 + i * 82
        actv = (active_i == i) and cmd_active
        command_chip(c, rx + 28, cy, rw - 56, 70, cid, zh, py, act, "gold" if cid != 3 else "red", ca, actv, math.sin(tl * 6))

    la = ease_out(seg(tl, t_cmd + 0.9, t_cmd + 1.7)) * ma
    text(c, "[VOICE] commands_update=ESP_OK active=3", rx + 30, ry + rh - 18, 15, "green", 0.95 * la, "mono")
    text(c, "[VOICE] command=ESP_OK id=1 text=拍照", rx + rw - 28, ry + rh - 18, 15, "cyan", 0.95 * la, "mono", "right")

    # evidence note: acceptance marker format is in code/binary, real logs show VOICE lines only
    na = ease_out(seg(tl, 2.3, 3.1)) * ma
    if na > 0:
        text(c, "标记格式：[WAKE] / [COMMAND] DETECTED 已加入源码并编入正式固件（commit ee95098）", lx, ly + lh + 34, 14, "muted", 0.92 * na, "cjk_r")
        text(c, "现有实机日志样本：[VOICE] wake=ESP_OK / [VOICE] command=ESP_OK（指定标记格式暂无实机日志样本）", lx, ly + lh + 60, 14, "dim", 0.95 * na, "cjk_r")

    # handoff indicator above the gap between cards
    ha = ease_out(seg(tl, 4.8, 5.6)) * a
    arrow(c, 898, 388, 936, 388, "gold", 0.95 * ha, 3, 10, ease_out(seg(tl, 4.8, 5.4)))

    # ---------------- bottom band A: unified trigger paths (segment 3) ----------------
    by = 690
    fx = t_fix - 0.1
    out_ba = 1 - ease_io(seg(tl, fx - 0.25, fx + 0.15))
    cmp_t = t_cmp - 0.2
    ca = ease_out(seg(tl, cmp_t, cmp_t + 0.7)) * a * out_ba
    if ca > 0:
        card(c, lx, by, 1700, 172, 22, alpha=ca, fill_top="#0E1E38", fill_bot="#091428", border=0.10)
        text(c, "统一业务流程", lx + 28, by + 36, 17, "gold", 0.95 * ca, "cjk_r", tracking=1.2)
        pill(c, lx + 28, by + 56, 286, 48, color="cyan", fill=0.10, alpha=ca, stroke=1.1, label="语音：嗨 ESP → 拍照", size=18)
        pill(c, lx + 28, by + 114, 286, 38, color="violet", fill=0.10, alpha=ca, stroke=1.0, label="按键：GPIO0 电平触发", size=15)
        for i, yy in enumerate((by + 80, by + 133)):
            pr = ease_out(seg(tl, cmp_t + 0.5 + i * 0.15, cmp_t + 1.2 + i * 0.15))
            pts = bezier_pts((lx + 320, yy), (lx + 400, yy), (lx + 420, by + 98), (lx + 486, by + 98))
            bezier(c, pts, "cyan" if i == 0 else "violet", 0.8 * ca, 2.2, pr)
        ccx = lx + 500
        c.drawRRect(rrect(ccx, by + 56, 372, 84, 16), paint("#122B4D", 0.96 * ca))
        c.drawRRect(rrect(ccx, by + 56, 372, 84, 16), paint("cyan", 0.6 * ca, stroke=1.4))
        text(c, "mp_controller · 单控制器", ccx + 186, by + 92, 22, "text", ca, "cjk", "center")
        text(c, "post_event() → 同一事件队列", ccx + 186, by + 122, 16, "muted", ca, "cjk_r", "center")
        arrow(c, ccx + 382, by + 98, ccx + 446, by + 98, "gold", 0.9 * ca, 2.4, 10)
        pill(c, ccx + 460, by + 72, 330, 50, color="gold", fill=0.10, alpha=ca, stroke=1.1, label="CAPTURE→RECORD→INFER→SAVE", size=16, kind="mono")
        text(c, "同一状态机 · 同一动作实现", ccx + 625, by + 146, 15, "muted", 0.85 * ca, "cjk_r", "center")

    # ---------------- bottom band B: gain fix (segment 4) ----------------
    fa = ease_out(seg(tl, fx, fx + 0.7)) * a
    if fa > 0:
        card(c, lx, by, 1700, 172, 22, alpha=fa, accent="gold", fill_top="#141F33", fill_bot="#0B1424")
        text(c, "现场问题修复", lx + 28, by + 38, 17, "gold", 0.95 * fa, "cjk_r", tracking=1.2)
        text(c, "commit edac32c · 前端 +12 dB（MIC_GAIN = 4）+ 唤醒阈值 0.45", lx + 28, by + 78, 24, "text", fa, "cjk")
        text(c, "安静环境唤醒不稳（实测底噪约 -41 ～ -47 dBFS）→ 只在 AFE 识别前端加饱和增益，录音链路保持原始标定", lx + 28, by + 112, 17, "muted", 0.95 * fa, "cjk_r")
        bx = lx + 28
        text(c, "修复前", bx + 1020, by + 146, 15, "dim", 0.9 * fa, "cjk_r")
        progress_bar(c, bx + 1082, by + 136, 130, 10, 0.22, "dim", alpha=fa)
        text(c, "修复后", bx + 1226, by + 146, 15, "green", 0.95 * fa, "cjk_r")
        progress_bar(c, bx + 1288, by + 136, 130, 10, 0.92, "green", alpha=fa)
        text(c, "真实唤醒 volume -19.0", bx + 1432, by + 148, 16, "gold", 0.95 * fa, "mono")


# ---------------------------------------------------------------------------
# 05 VISION
# ---------------------------------------------------------------------------
def scene_vision(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="OV2640 → RGB565 → ESP-DL MobileNetV2 → cat / dog")
        return
    a = ease_out(seg(tl, 1.9, 2.7)) * out_a
    slide = (1 - ease_out(seg(tl, 1.9, 2.8))) * 36

    segs = ch["segs"]
    t_cap, t_pipe, t_model, t_res, t_stress = [s["start"] for s in segs[:5]]

    text(c, "从 240×240 像素到 cat / dog 分类", 110, 168 + slide, 40, "text", a, "cjk")
    text(c, "ON-DEVICE INFERENCE · ESP-DL · 无云端往返", 112, 202 + slide, 18, "muted", 0.9 * a, "cjk_r", tracking=1.4)
    draw_local_badge(c, 1580, 142, "流程与图表为原理可视化", 0.9 * a)

    cat_img = assets["cat"]
    dog_img = assets["dog"]

    # ---------------- LEFT: real camera frame viewport ----------------
    fx, fy, fw = 110, 250, 430
    fa = ease_out(seg(tl, 2.0, 2.8)) * a
    card(c, fx, fy, fw, 494, 24, alpha=fa, accent="cyan", fill_top="#0F2038", fill_bot="#081426")
    text(c, "真实采集帧", fx + 26, fy + 38, 16, "cyan", 0.9 * fa, "cjk_r", tracking=1.2)

    vx, vy, vw = fx + 50, fy + 58, 330
    show_dog = (t_res <= tl < t_stress)
    cur_img = dog_img if show_dog else cat_img
    c.drawRRect(rrect(vx - 10, vy - 10, vw + 20, vw + 20, 16), paint("#02060F", 0.98 * fa))
    c.drawRRect(rrect(vx - 10, vy - 10, vw + 20, vw + 20, 16), paint("cyan", 0.45 * fa, stroke=1.4))
    draw_img(c, cur_img, vx, vy, vw, vw, fa, r=10)
    if tl < t_cap + 6.0:
        scan = ((tl - 2.2) % 2.4) / 2.4
        sy = vy + scan * (vw - 4)
        c.save()
        clip = skia.Path()
        clip.addRRect(rrect(vx, vy, vw, vw, 10))
        c.clipPath(clip, True)
        c.drawRect(rect(vx, sy, vw, 3), paint("cyan", 0.85 * fa))
        glow_rect(c, vx, sy - 14, vw, 28, "cyan", 0.35 * fa, 14)
        c.restore()
    for (bx, by, sx, sy) in ((vx - 14, vy - 14, 1, 1), (vx + vw + 14, vy - 14, -1, 1), (vx - 14, vy + vw + 14, 1, -1), (vx + vw + 14, vy + vw + 14, -1, -1)):
        line(c, bx, by, bx + 22 * sx, by, "cyan", 0.9 * fa, 2.4)
        line(c, bx, by, bx, by + 22 * sy, "cyan", 0.9 * fa, 2.4)

    my = fy + 404
    text(c, "240 × 240 · RGB565", fx + 26, my, 21, "text", fa, "num")
    text(c, "115,200 B", fx + fw - 26, my, 21, "gold", fa, "num", "right", embolden=True)
    text(c, "240 × 240 × 2 B", fx + 26, my + 28, 15, "muted", fa, "mono")
    text(c, "dog frame" if show_dog else "cat frame", fx + fw - 26, my + 28, 15, "cyan", 0.9 * fa, "mono", "right")

    # ---------------- RIGHT: pipeline ----------------
    px, py, pw = 590, 250, 1220
    pa = ease_out(seg(tl, 2.1, 2.9)) * a
    card(c, px, py, pw, 218, 24, alpha=pa, fill_top="#0E2038", fill_bot="#081426")
    text(c, "推理流水线", px + 26, py + 36, 16, "cyan", 0.9 * pa, "cjk_r", tracking=1.2)
    stages = [
        ("OV2640", "RGB565 帧", "240×240×2", "cyan"),
        ("预处理", "缩放 / 归一化", "[1,224,224,3]", "blue"),
        ("ESP-DL", "MobileNetV2", "int8 量化模型", "gold"),
        ("Softmax", "cat / dog", "[1,2] 概率", "green"),
    ]
    prog = 0.10
    if tl >= t_cap + 1.5:
        prog = min(1.0, 0.10 + (tl - t_cap - 1.5) / 9.0)
    if tl > t_pipe:
        prog = 1.0
    sw, gap = 250, 58
    sy = py + 74
    for i, (t1, t2, t3, accent) in enumerate(stages):
        x = px + 34 + i * (sw + gap)
        reached = prog >= (i + 0.35) / 4.0
        act = reached and prog < (i + 1.2) / 4.0
        if act:
            glow_rect(c, x, sy, sw, 104, accent, 0.28 * pa, 22)
        c.drawRRect(rrect(x, sy, sw, 104, 16), paint("#0F2440", 0.96 * pa))
        c.drawRRect(rrect(x, sy, sw, 104, 16), paint(accent, (0.85 if reached else 0.35) * pa, stroke=2.0 if reached else 1.2))
        text(c, t1, x + 18, sy + 34, 22, "text" if reached else "muted", pa, "num", embolden=True)
        text(c, t2, x + 18, sy + 62, 17, "muted", pa, "cjk_r")
        text(c, t3, x + 18, sy + 88, 15, accent, (0.95 if reached else 0.5) * pa, "mono")
        if i < 3:
            ax1, ax2 = x + sw + 8, x + sw + gap - 8
            arrow(c, ax1, sy + 52, ax2, sy + 52, "cyan", 0.65 * pa, 2.2, 9, ease_out(seg(prog * 4, i + 0.6, i + 0.9)))
            k = ((tl * 0.8 + i * 0.3) % 1.0)
            c.drawCircle(ax1 + (ax2 - ax1) * k, sy + 52, 4.2, paint("cyan", 0.9 * pa))
            glow(c, ax1 + (ax2 - ax1) * k, sy + 52, 16, "cyan", 0.5 * pa)

    # ---------------- Model spec panel (middle) ----------------
    mx, my2, mw, mh = 590, 486, 590, 250
    ma = ease_out(seg(tl, t_model - 0.2, t_model + 0.6)) * a
    card(c, mx, my2, mw, mh, 24, alpha=ma, accent="gold", fill_top="#10213D", fill_bot="#091528")
    text(c, "模型与耗时", mx + 26, my2 + 36, 16, "gold", 0.9 * ma, "cjk_r", tracking=1.2)
    text(c, MODEL["name"], mx + 26, my2 + 72, 24, "text", ma, "num", embolden=True)
    text(c, "2,372,224 B · 与课程模型 SHA-256 一致", mx + 26, my2 + 98, 15, "muted", ma, "cjk_r")
    rows = [("模型加载", "456.8 ms", "cyan", 0.46 / 3.2),
            ("单次推理", "3,131.2 ms", "gold", 1.0)]
    ry0 = my2 + 124
    for i, (lab, txt, accent, frac) in enumerate(rows):
        yy = ry0 + i * 38
        text(c, lab, mx + 26, yy + 10, 16, "muted", 0.95 * ma, "cjk_r")
        progress_bar(c, mx + 132, yy, 320, 10, frac * ease_out(seg(tl, t_model + i * 0.15, t_model + 0.9 + i * 0.15)), accent, alpha=ma)
        text(c, txt, mx + mw - 26, yy + 10, 17, "text", ma, "mono_b", "right")
    text(c, "init_us 456,837 · model_us 3,131,196", mx + 26, my2 + 200, 14, "dim", 0.9 * ma, "mono")
    text(c, "预处理 15.3 ms · 后处理 0.6 ms · 端到端 3.147 s", mx + 26, my2 + 228, 14, "muted", 0.9 * ma, "cjk_r")

    # ---------------- right of model panel: real results ----------------
    rx, ry, rw, rh = 1204, 486, 606, 250
    if t_res - 0.4 <= tl < t_stress - 0.2:
        ra = ease_out(seg(tl, t_res - 0.4, t_res + 0.4)) * a
        card(c, rx, ry, rw, rh, 24, alpha=ra, accent="cyan", fill_top="#10213D", fill_bot="#091528")
        text(c, "真实推理输出", rx + 26, ry + 36, 16, "cyan", 0.9 * ra, "cjk_r", tracking=1.2)
        draw_local_badge(c, rx + rw - 196, ry + 20, "非实时回放", 0.85 * ra, "dim")
        items = [("cat", 0.946597, "memory_000025 · 正式固件", "cat", "cyan"),
                 ("dog", 0.899121, "P6 语音流程 dog2", "dog", "gold")]
        for i, (lab, conf, src, im_k, accent) in enumerate(items):
            yy = ry + 62 + i * 88
            thumb = cat_img if im_k == "cat" else dog_img
            draw_img(c, thumb, rx + 24, yy, 64, 64, ra, r=10)
            c.drawRRect(rrect(rx + 24, yy, 64, 64, 10), paint(accent, 0.7 * ra, stroke=1.2))
            text(c, lab, rx + 106, yy + 24, 25, "text", ra, "num", embolden=True)
            text(c, f"{conf:.6f}", rx + rw - 26, yy + 26, 25, accent, ra, "num", "right", embolden=True)
            progress_bar(c, rx + 106, yy + 36, rw - 132, 9, conf, accent, alpha=ra)
            text(c, src, rx + 106, yy + 60, 14, "muted", ra, "cjk_r")
    else:
        ra = ease_out(seg(tl, t_stress - 0.3, t_stress + 0.4)) * a
        card(c, rx, ry, rw, rh, 24, alpha=ra, accent="green", fill_top="#10213D", fill_bot="#091528")
        text(c, "10 次连续流程置信度", rx + 26, ry + 36, 16, "green", 0.9 * ra, "cjk_r", tracking=1.2)
        draw_local_badge(c, rx + rw - 176, ry + 20, "实测数据", 0.85 * ra, "dim")
        cx0, cy0, cw, chh = rx + 56, ry + 58, rw - 92, 140
        lo, hi = 0.90, 1.0
        for gv in (0.90, 0.95, 1.00):
            gy = cy0 + chh - (gv - lo) / (hi - lo) * chh
            hline(c, cx0, cx0 + cw, gy, "#FFFFFF", 0.10 * ra, 1)
            text(c, f"{gv:.2f}", cx0 - 8, gy + 5, 13, "dim", 0.9 * ra, "mono", "right")
        bw = cw / 10
        for i, v in enumerate(STRESS_CONF):
            k = ease_out(seg(tl, t_stress + 0.2 + i * 0.07, t_stress + 0.8 + i * 0.07))
            bh = (v - lo) / (hi - lo) * chh * k
            x = cx0 + i * bw + bw * 0.22
            w = bw * 0.56
            c.drawRRect(rrect(x, cy0 + chh - bh, w, bh, 4), paint("cyan" if i % 2 == 0 else "gold", 0.88 * ra))
            text(c, f"{i + 1}", x + w / 2, cy0 + chh + 16, 12, "dim", 0.9 * ra, "mono", "center")
        text(c, "min 0.9497", rx + 56, ry + 236, 16, "muted", ra, "mono")
        text(c, "max 0.9809", rx + rw - 26, ry + 236, 16, "green", ra, "mono_b", "right")
        text(c, "10 / 10 PASS", rx + rw / 2, ry + 236, 17, "green", ra, "num", "center", embolden=True)

    # ---------------- bottom strip: storage modes quick bar ----------------
    by = 760
    ba = ease_out(seg(tl, 2.3, 3.1)) * a
    card(c, 110, by, 1700, 112, 22, alpha=ba, fill_top="#0C1B33", fill_bot="#091428", border=0.09)
    text(c, "模型存储对照", 136, by + 34, 15, "muted", 0.9 * ba, "cjk_r", tracking=1.2)
    modes = [("Flash 分区", "2.92 MB app · 0.46 s 加载", "cyan"),
             ("Embed", "4.81 MB app · param_copy=1", "blue"),
             ("SD Card", "2.09 s 加载 · +100 KB PSRAM", "gold")]
    mx0 = 136
    for i, (n, d, accent) in enumerate(modes):
        x = mx0 + i * 545
        c.drawCircle(x + 8, by + 68, 5, paint(accent, 0.95 * ba))
        text(c, n, x + 22, by + 66, 22, "text", ba, "cjk")
        text(c, d, x + 22, by + 94, 17, "muted", ba, "cjk_r")
    text(c, "三者推理速度一致：约 3.13 s / 次", 1784, by + 34, 15, "muted", 0.9 * ba, "cjk_r", "right")
