# -*- coding: utf-8 -*-
"""Scenes 06-09: audio & atomic storage, model storage comparison, stability, outro."""
import math

import skia

from script_data import (FLASH, MODEL, PERF, STORAGE_MODE, STRESS_CONF, STRESS_RECORDS, STUDENT)
from theme import *  # noqa: F401,F403
from scenes_a import poster_pendant


def file_box(c, x, y, w, h, ext, color, alpha, size_label, name, sub, r=16):
    if alpha <= 0.004:
        return
    card(c, x, y, w, h, r, alpha=alpha, accent=color, fill_top="#11233F", fill_bot="#0A172C")
    c.drawRRect(rrect(x + 18, y + 18, 76, 32, 8), paint(color, 0.18 * alpha))
    c.drawRRect(rrect(x + 18, y + 18, 76, 32, 8), paint(color, 0.7 * alpha, stroke=1.0))
    text(c, ext, x + 56, y + 41, 16, color, alpha, "num", "center", embolden=True, tracking=1)
    text(c, name, x + 18, y + 82, 20, "text", alpha, "mono_b", max_width=w - 36)
    text(c, size_label, x + 18, y + h - 40, 26, color, alpha, "num", embolden=True)
    text(c, sub, x + 18, y + h - 16, 14, "muted", alpha, "cjk_r", max_width=w - 34)


# ---------------------------------------------------------------------------
# 06 STORAGE
# ---------------------------------------------------------------------------
def scene_storage(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="16 kHz · 16-bit · mono · 10 s → WAV 320,044 B · 原子写卡三件套")
        return
    a = ease_out(seg(tl, 1.9, 2.7)) * out_a
    slide = (1 - ease_out(seg(tl, 1.9, 2.8))) * 36

    segs = ch["segs"]
    t_rec, t_files, t_atomic, t_final = [s["start"] for s in segs]

    text(c, "十秒声音 + 三件套：可回看的完整记忆", 110, 168 + slide, 40, "text", a, "cjk")
    text(c, "REAL I2S CAPTURE · ATOMIC SD WRITE · 每一步都可校验", 112, 202 + slide, 18, "muted", 0.9 * a, "cjk_r", tracking=1.4)
    draw_local_badge(c, 1560, 142, "WAV 波形图来自真实录音", 0.9 * a)

    # ---------------- top-left: WAV mini deck ----------------
    lx, ly, lw, lh = 110, 246, 840, 280
    la = ease_out(seg(tl, 2.0, 2.8)) * a
    card(c, lx, ly, lw, lh, 24, alpha=la, accent="cyan", fill_top="#0F2038", fill_bot="#081426")
    text(c, "WAV 文件结构", lx + 26, ly + 36, 16, "cyan", 0.9 * la, "cjk_r", tracking=1.2)
    text(c, "16 kHz · 16-bit · 单声道 · 10.0 s", lx + 26, ly + 70, 25, "text", la, "cjk")
    wx, wy, ww, wh = lx + 26, ly + 90, lw - 52, 92
    peaks = assets.get("wav_peaks") or []
    rv = clamp01((tl - (t_rec + 0.1)) / 5.5)
    if peaks:
        n = len(peaks)
        bw = ww / n
        for i, v in enumerate(peaks):
            k = (i / max(1, n - 1))
            alpha_v = la * (0.25 + 0.75 * clamp01((rv - k) * 14 + 0.35))
            hh = max(2.0, v * wh * 0.92)
            rr = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(wx + i * bw + bw * 0.15, wy + wh / 2 - hh / 2, max(1.4, bw * 0.7), hh), 1.4, 1.4)
            c.drawRRect(rr, paint("cyan" if k < 0.62 else "gold", alpha_v))
        px = wx + ww * rv
        if 0.01 < rv < 0.999:
            line(c, px, wy - 4, px, wy + wh + 4, "white", 0.95 * la, 2)
            glow(c, px, wy + wh / 2, 26, "cyan", 0.5 * la)
    hy = ly + 200
    xx = lx + 26
    for val, ac in ((44, "dim"), (320000, "cyan")):
        ww2 = max(4, (lw - 52) * val / (44 + 320000))
        c.drawRRect(rrect(xx, hy, ww2, 18, 5), paint(ac, 0.75 * la))
        xx += ww2 + 2
    text(c, "44 B 头 + 320,000 B PCM = 320,044 B", lx + 26, ly + lh - 22, 18, "text", la, "cjk_r")
    text(c, "160,000 samples", lx + lw - 26, ly + lh - 22, 18, "gold", la, "mono_b", "right")

    # ---------------- top-right: real metadata excerpt ----------------
    rx, ry, rw, rh = 990, 246, 820, 280
    ra = ease_out(seg(tl, 2.1, 2.9)) * a
    card(c, rx, ry, rw, rh, 24, alpha=ra, fill_top="#0B1A2E", fill_bot="#07111F")
    text(c, "memory_000025.txt 元数据（实测）", rx + 24, ry + 34, 15, "cyan", 0.9 * ra, "cjk_r", tracking=0.8)
    draw_local_badge(c, rx + rw - 182, ry + 18, "真实日志字段", 0.85 * ra, "dim")
    lines = [
        ("record_index", "000025"),
        ("session_id", "1"),
        ("label / confidence", "cat / 0.946597"),
        ("infer_elapsed_us", "3,147,160"),
        ("record_samples", "160000  (16k/16bit/mono)"),
        ("wav_bytes", "320044"),
        ("rgb565_bytes", "115200"),
        ("capture_sha256", "1aefb5e7…2f65ac51"),
    ]
    for i, (k, v) in enumerate(lines):
        la2 = ease_out(seg(tl, 2.4 + i * 0.07, 3.0 + i * 0.07)) * ra
        yy = ry + 68 + i * 25
        text(c, k, rx + 26, yy, 16, "muted", la2, "mono")
        text(c, v, rx + rw - 26, yy, 17, "text", la2, "mono_b", "right")

    # ---------------- middle: three files ----------------
    fa = ease_out(seg(tl, t_files - 0.4, t_files + 0.4)) * a
    if fa > 0:
        fy = 556
        text(c, "/sdcard/memory_pendant/  ·  三件套", 110, fy - 10, 18, "muted", 0.95 * fa, "mono")
        files = [
            (".rgb565", "cyan", "115,200 B", "memory_000025.rgb565", "240×240 原始帧"),
            (".wav", "gold", "320,044 B", "memory_000025.wav", "16 kHz / 16-bit / 10.0 s"),
            (".txt", "green", "975 B", "memory_000025.txt", "元数据 + SHA-256"),
        ]
        for i, (ext, ac, size, name, sub) in enumerate(files):
            k = ease_back(seg(tl, t_files - 0.4 + i * 0.16, t_files + 0.35 + i * 0.16), 1.1)
            x = 110 + i * 580
            ya = fy + 4 + (1 - k) * 12
            file_box(c, x, ya, 540, 156, ext, ac, fa * clamp01(k * 1.4), size, name, sub)

    # ---------------- bottom: atomic pipeline ----------------
    by = 746
    aa = ease_out(seg(tl, t_atomic - 0.3, t_atomic + 0.5)) * a
    if aa > 0:
        card(c, 110, by, 1700, 136, 20, alpha=aa, fill_top="#0D1D35", fill_bot="#091428", border=0.10)
        text(c, "原子写入协议", 134, by + 28, 15, "gold", 0.95 * aa, "cjk_r", tracking=1.2)
        steps = [(".tmp 临时文件", "同名 + 前缀"), ("fflush + fsync", "落盘到介质"), ("回读 + SHA-256", "逐字节校验"), ("rename 发布", ".txt 最后提交"), ("失败回滚", "只清理本次文件")]
        prog = clamp01((tl - (t_atomic + 0.1)) / 7.2)
        active = int(prog * len(steps) - 0.001)
        if tl > t_final:
            active = len(steps) - 1
        n = len(steps)
        segw = (1700 - 40) / n
        for i, (t1, t2) in enumerate(steps):
            act = (i == active)
            done = (i < active) or (tl > t_final)
            color = "green" if done or tl > t_final else ("gold" if act else "muted")
            cx = 132 + i * segw + 94
            cy = by + 66
            if i < n - 1:
                line(c, cx + 36, cy + 2, cx + segw - 36, cy + 2, "cyan" if done else "dim", (0.65 if done else 0.28) * aa, 2, "round")
                chevron(c, cx + segw - 42, cy + 2, 11, "cyan" if done else "dim", (0.8 if done else 0.45) * aa, 2)
            c.drawCircle(cx, cy + 2, 26, paint("#0B1930", 0.96 * aa))
            c.drawCircle(cx, cy + 2, 26, paint(color, (0.95 if act or done else 0.45) * aa, stroke=2.0))
            if done:
                check(c, cx, cy + 2, 13, color, aa, 2.6)
            else:
                text(c, str(i + 1), cx, cy + 8, 18, color, aa, "num", "center", embolden=True)
            text(c, t1, cx, cy + 48, 16, "text" if act else "muted", aa, "cjk", "center")
            text(c, t2, cx, cy + 70, 13, "dim", 0.95 * aa, "cjk_r", "center")

    na = ease_out(seg(tl, t_final + 0.2, t_final + 1.0)) * a
    if na > 0:
        text(c, "未格式化 · 未覆盖 · 编号自动取最大值 + 1", 1820, 896, 15, "gold", 0.92 * na, "cjk_r", "right")


# ---------------------------------------------------------------------------
# 07 MODEL STORAGE COMPARISON
# ---------------------------------------------------------------------------
def scene_models(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="partition vs embed vs SD Card · 同一模型，三套固件，实测对比")
        return
    a = ease_out(seg(tl, 1.9, 2.7)) * out_a
    slide = (1 - ease_out(seg(tl, 1.9, 2.8))) * 36
    segs = ch["segs"]
    t_intro, t_p_e, t_sd, t_concl = [s["start"] for s in segs]

    text(c, "模型放在哪里？用实测数据做取舍", 110, 168 + slide, 40, "text", a, "cjk")
    text(c, "MODEL STORAGE TRADEOFFS · Flash / PSRAM / 加载 / 推理 / 部署", 112, 202 + slide, 18, "muted", 0.9 * a, "cjk_r", tracking=1.2)
    draw_local_badge(c, 1580, 142, "柱状图为真实实测值", 0.9 * a)

    keys = ["partition", "embed", "sdcard"]
    accents = {"partition": "cyan", "embed": "blue", "sdcard": "gold"}
    cw, chh, gap = 548, 488, 28
    x0, y0 = 110, 246
    reveal = {k: ease_back(seg(tl, 2.0 + i * 0.18, 2.8 + i * 0.18), 1.05) for i, k in enumerate(keys)}

    focus_key = None
    if t_p_e <= tl < t_sd:
        focus_key = "embed"
    elif t_sd <= tl < t_concl:
        focus_key = "sdcard"
    elif tl >= t_concl:
        focus_key = "partition"

    for i, k in enumerate(keys):
        m = STORAGE_MODE[k]
        ac = accents[k]
        ra = a * clamp01(reveal[k])
        if ra <= 0:
            continue
        x = x0 + i * (cw + gap)
        y = y0 + (1 - clamp01(reveal[k])) * 24
        focused = (focus_key == k or focus_key is None)
        dimm = 1.0 if focused else 0.55
        if focused and focus_key is not None:
            glow_rect(c, x, y, cw, chh, ac, 0.30 * ra, 32)
        card(c, x, y, cw, chh, 24, alpha=ra * dimm, accent=ac if focused else None, fill_top="#10233F", fill_bot="#091528")
        tag_txt = {"partition": "Flash 分区", "embed": "Embed 嵌入", "sdcard": "SD Card"}[k]
        pill(c, x + 22, y + 18, 152, 32, color=ac, fill=0.14, alpha=ra * dimm, stroke=0.9, label=tag_txt, size=16)
        if k == "partition":
            pill(c, x + cw - 134, y + 18, 112, 32, color="gold", fill=0.16, alpha=ra, stroke=1.0, label="推荐", size=16)

        text(c, "加载 init_us", x + 24, y + 88, 15, "muted", ra * dimm, "cjk_r")
        val = f"{m['init_s']:.2f}"
        text(c, val, x + 22, y + 148, 62, ac, ra * dimm, "num", embolden=True)
        text(c, "s", x + 22 + text_w(val, 62, "num", True) + 8, y + 148, 27, "muted", ra * dimm, "num")

        metrics = [("Flash app", m["app_mb"], "cyan"),
                   ("模型 PSRAM", m["psram_mb"], "gold")]
        my = y + 180
        for j, (lab, v, cc) in enumerate(metrics):
            yy = my + j * 62
            text(c, lab, x + 24, yy + 10, 15, "muted", ra * dimm, "cjk_r")
            text(c, f"{v:.2f} MB", x + cw - 24, yy + 10, 19, "text", ra * dimm, "mono_b", "right")
            progress_bar(c, x + 24, yy + 24, cw - 48, 10, (v / 5.0) * ease_out(seg(tl, 2.4 + i * 0.2 + j * 0.15, 3.3 + i * 0.2 + j * 0.15)), cc, alpha=ra * dimm)

        fy = y + 312
        hline(c, x + 24, x + cw - 24, fy, "#FFFFFF", 0.08 * ra * dimm, 1)
        result_sz = 17 if text_w(m["result"], 17, "mono_b") <= (cw - 48) else 14
        facts = [("param_copy", str(m["param_copy"])), ("推理 model_us", f"{m['infer_s']:.2f} s"), ("实测结果", m["result"]), ("固件 app", f"{m['app_mb']:.2f} MB")]
        for j, (lab, v2) in enumerate(facts):
            yy = fy + 30 + j * 32
            text(c, lab, x + 24, yy, 15, "muted", ra * dimm, "cjk_r")
            colv = "gold" if (lab == "param_copy" and m["param_copy"] == 0) else "text"
            szv = result_sz if lab == "实测结果" else 17
            text(c, v2, x + cw - 24, yy, szv, colv, ra * dimm, "mono_b", "right")
        if m.get("result_note"):
            text(c, m["result_note"], x + cw - 24, fy + 30 + 4 * 32, 13, "muted", 0.92 * ra * dimm, "cjk_r", "right")

    # ---------------- bottom: reasoning strip ----------------
    by = 760
    ba = ease_out(seg(tl, t_p_e + 0.2, t_p_e + 1.0)) * a
    if ba > 0:
        card(c, 110, by, 1700, 118, 20, alpha=ba, fill_top="#0D1D35", fill_bot="#091428", border=0.10)
        notes = [
            ("Embed 不是零拷贝", "flatbuffer 在 Flash RODATA，esp-dl 仍 param_copy=1 拷贝 2.26 MB 到 PSRAM", 0.0),
            ("SD 卡最省 Flash，但最慢", "加载 2.09 s（多 1.64 s），PSRAM 多占 100 KB；4 次实测 cat 0.8808–0.9149", 0.5),
            ("推理速度三者一致", "3.131 / 3.141 / 3.138 s，差异 < 0.3%；存储位置只影响加载", 1.0),
        ]
        for i, (t1, t2, delay) in enumerate(notes):
            na = ease_out(seg(tl, t_p_e + 0.3 + delay, t_p_e + 0.9 + delay)) * ba
            if na <= 0:
                continue
            x = 136 + i * 560
            c.drawCircle(x + 6, by + 30, 4.5, paint("gold", 0.95 * na))
            text(c, t1, x + 20, by + 37, 20, "text", na, "cjk")
            text(c, t2, x + 20, by + 66, 14, "muted", na, "cjk_r", max_width=520)

    ca = ease_out(seg(tl, t_concl + 0.2, t_concl + 1.0)) * a
    if ca > 0:
        pill(c, 1372, 204, 438, 44, color="gold", fill=0.16, alpha=ca, stroke=1.2, label="结论：独立 Flash 分区（已采用）", size=19)
        text(c, "代价：8 MB Flash 已用约 99%，扩展余量极小", 1810, 900, 15, "muted", 0.92 * ca, "cjk_r", "right")


# ---------------------------------------------------------------------------
# 08 STABILITY & PERFORMANCE
# ---------------------------------------------------------------------------
def scene_stability(c, tl, ch, S, assets):
    dur = ch["dur"]
    out_a = 1 - ease_io(seg(tl, dur - 0.5, dur))
    if tl < 2.0:
        chapter_header(c, ch, tl, 2.0, alpha=1.0, sub="10/10 压力测试 · 35 分钟长稳 · 3 类边界场景 · 完整流程 ≈ 15.7 s")
        return
    a = ease_out(seg(tl, 1.9, 2.7)) * out_a
    slide = (1 - ease_out(seg(tl, 1.9, 2.8))) * 36
    segs = ch["segs"]
    t_stress, t_soak, t_edge = [s["start"] for s in segs]

    text(c, "真实台架上的稳定性证据", 110, 168 + slide, 40, "text", a, "cjk")
    text(c, "STRESS · SOAK · FAILURE RECOVERY · 单固件、单次启动、全程日志", 112, 202 + slide, 18, "muted", 0.9 * a, "cjk_r", tracking=1.3)
    draw_local_badge(c, 1590, 142, "图表为实测数据可视化", 0.9 * a)

    # ---------------- left card: 10-flow stress ----------------
    lx, ly, lw, lh = 110, 246, 840, 496
    la = ease_out(seg(tl, 2.0, 2.8)) * a
    card(c, lx, ly, lw, lh, 24, alpha=la, accent="green", fill_top="#0F2038", fill_bot="#081426")
    text(c, "连续 10 次完整流程", lx + 26, ly + 38, 17, "muted", 0.95 * la, "cjk_r", tracking=0.8)
    text(c, "10 / 10", lx + 26, ly + 94, 56, "green", la, "num", embolden=True)
    text(c, "PASS", lx + 208, ly + 92, 32, "text", la, "num", embolden=True)
    pill(c, lx + lw - 258, ly + 52, 232, 38, color="green", fill=0.12, alpha=la, stroke=1.0, label="失败 0 次 · 未重启", size=16)

    gx0, gy0 = lx + 26, ly + 122
    tw, th = 74, 88
    for i in range(10):
        k = ease_out(seg(tl, t_stress - 0.2 + i * 0.13, t_stress + 0.5 + i * 0.13))
        if k <= 0:
            continue
        x = gx0 + i * (tw + 2.2)
        y = gy0 + (1 - k) * 12
        c.drawRRect(rrect(x, y, tw, th, 10), paint("#0C1E36", 0.95 * la * k))
        c.drawRRect(rrect(x, y, tw, th, 10), paint("green", 0.55 * la * k, stroke=1.0))
        frac = (STRESS_CONF[i] - 0.94) / 0.06
        gh = 32 * frac * k
        c.drawRRect(rrect(x + 22, y + 58 - gh, tw - 44, gh, 3), paint("cyan" if i % 2 == 0 else "green", 0.9 * la * k))
        text(c, f"{i + 1}", x + 11, y + 20, 13, "dim", la * k, "num")
        check(c, x + tw - 14, y + 13, 9, "green", la * k, 2.2)
        text(c, f"{STRESS_CONF[i]:.3f}", x + tw / 2, y + 80, 13, "text", la * k, "mono", "center")

    fy = ly + 230
    stats = [("保存编号", "000010 → 000019"), ("推理标签", "cat × 10"), ("置信度区间", "0.9497 – 0.9809"), ("最慢录音", "10,816 ms")]
    for i, (k2, v2) in enumerate(stats):
        col_i = i % 2
        row_i = i // 2
        x = lx + 26 + col_i * 398
        y = fy + 26 + row_i * 66
        text(c, k2, x, y, 14, "muted", 0.9 * la, "cjk_r")
        text(c, v2, x, y + 26, 21, "text" if i != 0 else "gold", la, "cjk")

    ty = ly + 390
    hline(c, lx + 26, lx + lw - 26, ty - 22, "#FFFFFF", 0.10 * la, 1)
    text(c, "单次完整流程阶段耗时（均值，ms）", lx + 26, ty, 15, "muted", 0.9 * la, "cjk_r")
    total_ms = PERF["stress_avg"]["total"]
    parts = [("拍照", 369.9, "cyan"), ("录音", 10643.9, "gold"), ("推理", 3145.7, "blue"), ("存卡", 1590.0, "green")]
    bx = lx + 26
    bw_total = lw - 52
    for i, (lab, val, ac) in enumerate(parts):
        w = bw_total * (val / total_ms)
        ka = ease_out(seg(tl, 3.6 + i * 0.12, 4.3 + i * 0.12)) * la
        ww = max(4, w * ka)
        c.drawRRect(rrect(bx, ty + 12, ww, 19, 5), paint(ac, 0.85 * la))
        if w > 96 and ka > 0.3:
            text(c, f"{val / 1000:.2f} s", bx + 8, ty + 26.5, 14, "bg0", la, "num", embolden=True)
        bx += w + 3
    text(c, "拍照 0.37 s · 录音 10.64 s · 推理 3.15 s · 存卡 1.59 s", lx + 26, ty + 62, 14, "muted", 0.92 * la, "cjk_r")
    text(c, "总时长 15.75 s", lx + lw - 26, ty + 62, 17, "text", la, "cjk", "right")

    # ---------------- right card: 35-min soak ----------------
    rx, ry, rw, rh = 980, 246, 830, 260
    ra = ease_out(seg(tl, 2.15, 2.95)) * a
    card(c, rx, ry, rw, rh, 24, alpha=ra, accent="cyan", fill_top="#10213D", fill_bot="#091528")
    text(c, "35 分钟长稳运行", rx + 26, ry + 34, 17, "muted", 0.95 * ra, "cjk_r", tracking=0.8)
    text(c, "35:00", rx + 24, ry + 92, 56, "cyan", ra, "num", embolden=True)
    text(c, "单次启动 · 0 panic · 0 WDT", rx + 218, ry + 88, 21, "text", ra, "cjk_r")

    gx, gy, gw, gh = rx + 26, ry + 112, rw - 52, 74
    lx_line = gx + 182
    series = [
        ("内部 free 108,495", "cyan", 0.0),
        ("内部 largest 31,744", "blue", 1 / 3),
        ("PSRAM free 201,052", "gold", 2 / 3),
        ("PSRAM largest 108,544", "green", 1.0),
    ]
    for i, (lab, ac, k) in enumerate(series):
        yy = gy + 8 + gh * k - 9
        hline(c, lx_line, gx + gw, yy, ac, 0.70 * ra, 2)
        text(c, lab, gx, yy + 4, 13, ac, 0.9 * ra, "mono")
    for i in range(5):
        tx = lx_line + (gx + gw - lx_line) * (i / 4)
        vline(c, tx, gy, gy + gh + 6, "#FFFFFF", 0.08 * ra, 1)
        if i in (0, 4):
            lab = "0" if i == 0 else "35 min"
            text(c, lab, tx, gy + gh + 18, 12, "dim", 0.85 * ra, "mono", "left" if i == 0 else "right")
    text(c, "头 107,615 / 31,744 / 201,052 / 108,544", rx + 26, ry + rh - 30, 12, "muted", 0.9 * ra, "mono")
    text(c, "尾 108,495 / 31,744 / 201,052 / 108,544", rx + 26, ry + rh - 12, 12, "muted", 0.9 * ra, "mono")

    # ---------------- right lower card: edge cases ----------------
    ex, ey, ew, eh = 980, 522, 830, 226
    ea = ease_out(seg(tl, 2.3, 3.1)) * a
    card(c, ex, ey, ew, eh, 24, alpha=ea, fill_top="#10213D", fill_bot="#091528")
    text(c, "三类边界场景 · 全部自动回到 IDLE", ex + 26, ey + 38, 17, "gold", 0.95 * ea, "cjk_r", tracking=0.8)
    cases = [
        ("命令超时", "唤醒后 8 s 无命令 → TIMEOUT → FEEDBACK → IDLE"),
        ("语音取消", "「取消」→ ESP_ERR_NOT_FINISHED，下一句可继续"),
        ("忙时连发", "流程中 5 次触发 → 拒绝 3 次 INVALID_STATE，当前流程完成"),
    ]
    for i, (n, d) in enumerate(cases):
        ca2 = ease_out(seg(tl, 2.6 + i * 0.2, 3.3 + i * 0.2)) * ea
        if ca2 <= 0:
            continue
        y = ey + 68 + i * 50
        c.drawCircle(ex + 40, y + 6, 15, paint("green", 0.18 * ca2))
        check(c, ex + 40, y + 6, 10, "green", ca2, 2.2)
        text(c, n, ex + 70, y + 12, 20, "text", ca2, "cjk")
        text(c, d, ex + 204, y + 12, 16, "muted", ca2, "cjk_r")

    text(c, "证据：evidence/P7/stress-10flows-*.json · evidence/P8/soak-35min.log · boundary-rapid-trigger.log", 1856, 894, 13, "dim", 0.8 * a, "mono", "right")


# ---------------------------------------------------------------------------
# 09 OUTRO
# ---------------------------------------------------------------------------
def scene_outro(c, tl, ch, S, assets):
    dur = ch["dur"]
    a = ease_io(seg(tl, 0.0, 0.5))
    end_fade = 1 - ease_io(seg(tl, dur - 0.8, dur - 0.05))

    cx, cy = 960, 372
    for i, rr in enumerate((230, 310, 400)):
        ring(c, cx, cy, rr, "cyan", 0.12 * a * end_fade, 1.4, dash=[3, 12], offset=tl * 14 * (1 if i % 2 else -1))
    glow(c, cx, cy, 380, "cyan", 0.20 * a * end_fade)
    poster_pendant(c, cx, cy, 0.62, tl, a * end_fade)

    ta = ease_out(seg(tl, 0.25, 1.0)) * end_fade
    text(c, "从一句话，到一段可回看的记忆", 960, 712 + 8 * (1 - ta), 44, "text", ta, "cjk", "center", shadow=(0, 4))
    text(c, "Memory Pendant · 语音触发的嵌入式多模态记忆系统", 960, 758, 24, "cyan", 0.9 * ta, "cjk_r", "center", tracking=1.2)
    line(c, 960 - 160 * ta, 794, 960 + 160 * ta, 794, "gold", 0.85 * ta, 2)
    text(c, f"{STUDENT['name']}  ·  {STUDENT['college']}  ·  {STUDENT['class_name']}", 960, 848, 26, "text", 0.95 * ta, "cjk", "center")
    text(c, f"学号 {STUDENT['student_id']}  ·  ESP32-S3-EYE · ESP-IDF v5.4.4", 960, 886, 19, "muted", 0.9 * ta, "cjk_r", "center", tracking=0.8)
    text(c, "本片为程序化技术演示，数据来自真实工程日志与实测报告；动画为原理可视化，不代表实机录像", 960, 976, 16, "dim", 0.9 * ta, "cjk_r", "center")
