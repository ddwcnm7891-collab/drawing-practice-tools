# -*- coding: utf-8 -*-
"""outline.py —— 把"人画的形状"导成干净线稿（白线黑底），交给 ControlNet 锁形。

从 practice-loop 的上游工具里抽出来的核心（原文件 894 行，这里只保留线稿相关的部分）。

为什么不是"对成品图抽边缘"：
    抽边缘会把**色块之间的接缝**当成线，模型就会在接缝处画一道分界线。
    这里直接拿形状的**几何轮廓**描一遍，只有你真正画出来的边界。

输入格式（JSON）：
    {"size": 512, "shapes": [
        {"t": "ellipse", "v": [cx, cy, rx, ry, rot, r, g, b, a]},
        {"t": "poly",    "v": [[x1, y1], [x2, y2], ...], "c": [r, g, b, a]},
        {"t": "line",    "v": [x1, y1, x2, y2, w, r, g, b, a]},
        {"t": "blob",    "r0": 90, "harm": [[k, a, p], ...], "c": [r,g,b,a]},
        {"t": "path",    "d": "M ... C ...", "c": [r,g,b,a], "ws": [3, 26, 2],
                         "w": 6, "soft": 0, "fill": False}
    ]}

用法：
    from practice.outline import render_outline, find_guide_suspects
    img = render_outline(canvas, width=2, size=512)
    img.save("outline.png")

配套（可选，需要 ComfyUI + ControlNet lineart）：
    t2i --lines outline.png --no-style --prompt "..."
"""
import math
import re

from PIL import Image, ImageDraw

TOKEN = re.compile(r"[MLCQZ]|-?\d+(?:\.\d+)?")

def flatten_path(d, steps=18):
    """把 d 拍平成点序列；多段用 None 分隔。"""
    toks = TOKEN.findall(d)
    i = 0
    cur = (0.0, 0.0)
    start = None
    out = []

    def take(n):
        nonlocal i
        vals = [float(toks[i + k]) for k in range(n)]
        i += n
        return vals

    while i < len(toks):
        cmd = toks[i]
        if cmd not in "MLCQZ":
            i += 1
            continue
        i += 1
        if cmd == "Z":
            if start:
                out.append(None)
                out.append(start)
                cur = start
            continue
        if cmd == "M":
            x, y = take(2)
            if out and out[-1] is not None:
                out.append(None)
            out.append((x, y))
            cur = start = (x, y)
        elif cmd == "L":
            x, y = take(2)
            out.append((x, y))
            cur = (x, y)
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = take(6)
            p0 = cur
            for s in range(1, steps + 1):
                t = s / steps
                mt = 1 - t
                out.append((mt**3*p0[0] + 3*mt*mt*t*x1 + 3*mt*t*t*x2 + t**3*x3,
                            mt**3*p0[1] + 3*mt*mt*t*y1 + 3*mt*t*t*y2 + t**3*y3))
            cur = (x3, y3)
        elif cmd == "Q":
            x1, y1, x2, y2 = take(4)
            p0 = cur
            for s in range(1, steps + 1):
                t = s / steps
                mt = 1 - t
                out.append((mt*mt*p0[0] + 2*mt*t*x1 + t*t*x2,
                            mt*mt*p0[1] + 2*mt*t*y1 + t*t*y2))
            cur = (x2, y2)
    return out

def ellipse_points(cx, cy, rx, ry, rot, n=40):
    c, s = math.cos(rot), math.sin(rot)
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + x * c - y * s, cy + x * s + y * c))
    return pts

def blob_points(s, n=240):
    """把谐波采样成多边形顶点。"""
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        r = s["r0"]
        for k, amp, ph in s["harm"]:
            r += amp * math.cos(k * th + ph)
        r = max(0.5, r)
        pts.append((s["cx"] + r * math.cos(th), s["cy"] + r * math.sin(th)))
    return pts

def _split_none(pts):
    """把 flatten_path 那种用 None 分隔的点序列切成若干段。"""
    segs, cur = [], []
    for p in pts:
        if p is None:
            if len(cur) >= 2:
                segs.append(cur)
            cur = []
        else:
            cur.append(p)
    if len(cur) >= 2:
        segs.append(cur)
    return segs

def find_guide_suspects(st):
    """猜哪些形状像"辅助线"（三庭中线、水平基准、三点定位的十字）。

    判据（任一命中就算可疑，按 score 从高到低排）：
      · line 近似水平/垂直（偏差 < 8%）且长度 ≥ 画布 12%
      · line 正好压在画布中轴附近（x 或 y ≈ 中心 ±1.5%），分最高——中线最典型
      · path 描边类（有 w、无 fill）且整体细长（宽或高 < 6px、另一方向 > 12% 画布）
    返回 [{"index","kind","len","axis","center","score","why"}]，index 从 1 起（跟 list 一致）。
    """
    s0 = float(st["size"])
    out = []
    for i, s in enumerate(st["shapes"], 1):
        t = s["t"]
        if t == "line":
            x1, y1, x2, y2 = [float(v) for v in s["v"][:4]]
            dx, dy = abs(x2 - x1), abs(y2 - y1)
            length = math.hypot(dx, dy)
            if length < s0 * 0.12:
                continue
            axis_h = dy < length * 0.08
            axis_v = dx < length * 0.08
            if not (axis_h or axis_v):
                continue
            mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            center = (abs(mx - s0 / 2) < s0 * 0.015) or (abs(my - s0 / 2) < s0 * 0.015)
            score = 0.5 + (length / s0) * 0.5
            if center:
                score += 0.4
            out.append({"index": i, "kind": "line", "len": round(length),
                        "axis": "竖" if axis_v else "横", "center": bool(center),
                        "score": round(score, 2),
                        "why": ("中轴%s线" % ("竖" if axis_v else "横")) if center else ("长%s线" % ("竖" if axis_v else "横"))})
        elif t == "path" and not s.get("fill") and (s.get("w") or 0) > 0:
            pts = [p for p in flatten_path(s["d"]) if p]
            if len(pts) < 2:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            bw, bh = max(xs) - min(xs), max(ys) - min(ys)
            length = max(bw, bh)
            if length < s0 * 0.12:
                continue
            thin = (bw < 6 and bh > s0 * 0.12) or (bh < 6 and bw > s0 * 0.12)
            if not thin:
                continue
            out.append({"index": i, "kind": "path", "len": round(length),
                        "axis": "竖" if bh > bw else "横", "center": False,
                        "score": 0.5,
                        "why": "细长描边（可能是基准线）"})
    out.sort(key=lambda r: -r["score"])
    return out

def render_outline(st, width=2, size=None, invert_bg=True, skip_guides=True, skip_idx=None):
    """只画轮廓、白线黑底 —— 给 t2i.py --lines（ControlNet lineart）用。

    跟"对成品图抽边缘"的区别：这里直接拿形状的**几何轮廓**描一遍，
    不会把色块之间的接缝当成线（那种线会让模型把分界线画出来）。

    skip_guides=True 时跳过"辅助线"：长度接近画布边长、且近似水平或垂直的 line。
    那种线（三庭中线、水平基准）进了线稿会被模型当成头发或分界，5 张样图里都出现过。
    """
    s0 = st["size"]
    out = size or s0
    canvas = Image.new("RGB", (out, out), (0, 0, 0) if invert_bg else (255, 255, 255))
    d = ImageDraw.Draw(canvas)
    line = (255, 255, 255) if invert_bg else (0, 0, 0)
    w = max(1, int(round(width)))
    sc = out / float(s0)
    skipped = 0
    skip_idx = set(skip_idx or [])

    def P(pts):
        return [(x * sc, y * sc) for x, y in pts]

    def is_guide(x1, y1, x2, y2):
        """近似水平/垂直 + 够长（≥ 画布 70%）→ 认定为辅助线。"""
        length = math.hypot(x2 - x1, y2 - y1)
        if length < s0 * 0.7:
            return False
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        return dx < length * 0.08 or dy < length * 0.08

    for si, s in enumerate(st["shapes"], 1):
        if si in skip_idx:
            skipped += 1
            continue
        t = s["t"]
        if t == "ellipse":
            cx, cy, rx, ry, rot = s["v"][:5]
            d.polygon(P(ellipse_points(cx, cy, rx, ry, rot)), outline=line, width=w)
        elif t == "blob":
            d.polygon(P(blob_points(s)), outline=line, width=w)
        elif t == "poly":
            v = s["v"]
            if v and isinstance(v[0], (list, tuple)):
                pts = [(float(p[0]), float(p[1])) for p in v]
            else:
                pts = [(float(v[i]), float(v[i + 1])) for i in range(0, len(v) - 1, 2)]
            if len(pts) >= 2:
                d.polygon(P(pts), outline=line, width=w)
        elif t == "line":
            x1, y1, x2, y2 = s["v"][:4]
            if skip_guides and is_guide(x1, y1, x2, y2):
                skipped += 1
                continue
            d.line(P([(x1, y1), (x2, y2)]), fill=line, width=w)
        elif t == "path":
            raw = flatten_path(s["d"])
            # flatten_path 用 None 分隔多段子路径（M 指令），这里按段分别描
            for seg in _split_none(raw):
                pts = P(seg)
                if len(pts) >= 2:
                    d.line(pts, fill=line, width=w, joint="curve")
                if s.get("fill") and len(pts) >= 3:
                    d.line(pts + [pts[0]], fill=line, width=w, joint="curve")
    canvas.info["skipped_guides"] = skipped
    canvas.info["skipped_idx"] = sorted(skip_idx)
    return canvas
