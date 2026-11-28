#!/usr/bin/env python3
"""art.py —— 把画练好（参考库 + 自评迭代）

不是训练模型，这里提供三样东西：
  1. 参考库    看到好画面就存进来，并写清「好在哪」
  2. 迭代记录  每一版画了什么、自己挑出哪几个问题、怎么改的
  3. 复盘视图  下次动手前先看一眼「上几次我错在哪」

命令：
  art.py ref --image 图 --note "好在哪（一句，必须具体）" [--tag 头像] [--tag 配色]
  art.py refs [--tag xxx] [--n 20]          列出参考
  art.py ref-search 关键词                   在备注和标签里找
  art.py start --intent "这次想画什么"        开一次画
  art.py critique --issue "左眼比右眼高"      记一条具体问题（可重复）
  art.py snap                                把当前画布快照进这次记录
  art.py fix --note "把左眼降了 6 像素"       记一笔改动
  art.py done --verdict "这版比上版稳"        收尾这次
  art.py review [--days 7]                   最近几天的复盘（每次开工先看这个）
  art.py log [--n 20]                        原始流水

数据默认在 ~/.art-practice/art/（refs 存图，log.jsonl 存事件），纯文本，谁都能读。
"""

import argparse
import json
import os
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path(os.path.expanduser("~"))
ROOT = Path(os.environ.get("ART_HOME") or (HOME / ".art-practice" / "art"))
REFS = ROOT / "refs"
LOG = ROOT / "log.jsonl"
SKETCH = Path(os.environ.get("SKETCH_HOME") or (HOME / ".art-practice" / "sketch"))


def ensure():
    REFS.mkdir(parents=True, exist_ok=True)


def append(rec):
    ensure()
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_log():
    if not LOG.exists():
        return []
    out = []
    for line in LOG.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def now():
    return datetime.now().isoformat(timespec="seconds")


def slugify(s, n=18):
    keep = []
    for ch in s:
        if ch.isalnum() or ch in "-_":
            keep.append(ch)
        elif ch.strip():
            keep.append("_")
    return ("".join(keep)[:n] or "ref").strip("_")


def cmd_ref(a):
    ensure()
    src = Path(a.image)
    if not src.exists():
        print(json.dumps({"ok": False, "error": f"没有这张图: {src}"}, ensure_ascii=False))
        return
    note = (a.note or "").strip()
    if len(note) < 4:
        print(json.dumps({"ok": False,
                          "error": "备注太短。说不出「好在哪」就先别存——存了也长不出判断"},
                         ensure_ascii=False))
        return
    d = REFS / f"{datetime.now():%Y%m%d-%H%M%S}-{slugify(note)}"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, d / ("image" + src.suffix.lower()))
    (d / "note.md").write_text(note + "\n", encoding="utf-8")
    append({"at": now(), "kind": "ref", "dir": str(d), "note": note, "tags": a.tag or []})
    print(json.dumps({"ok": True, "dir": str(d), "note": note, "tags": a.tag or []},
                     ensure_ascii=False))


def cmd_refs(a):
    recs = [r for r in read_log() if r.get("kind") == "ref"]
    if a.tag:
        recs = [r for r in recs if set(a.tag) & set(r.get("tags") or [])]
    recs = recs[-a.n:]
    print(json.dumps({"ok": True, "count": len(recs),
                      "refs": [{"dir": r["dir"], "note": r["note"], "tags": r.get("tags") or []}
                               for r in recs]}, ensure_ascii=False))


def cmd_ref_search(a):
    q = a.q.lower()
    recs = [r for r in read_log() if r.get("kind") == "ref"]
    hit = []
    for r in recs:
        hay = (r.get("note", "") + " " + " ".join(r.get("tags") or [])).lower()
        if q in hay:
            hit.append({"dir": r["dir"], "note": r["note"], "tags": r.get("tags") or []})
    print(json.dumps({"ok": True, "count": len(hit), "refs": hit[-a.n:]}, ensure_ascii=False))


def cmd_start(a):
    append({"at": now(), "kind": "iteration-start", "intent": a.intent, "issues": [], "fixes": [], "snaps": []})
    print(json.dumps({"ok": True, "intent": a.intent,
                      "hint": "画几步就 critique 一次（必须具体：哪里、差多少、怎么改）"},
                     ensure_ascii=False))


def cmd_critique(a):
    issue = (a.issue or "").strip()
    if len(issue) < 4:
        print(json.dumps({"ok": False, "error": "问题要具体。'不好看'不算，'左眼比右眼高 8 像素'才算"},
                         ensure_ascii=False))
        return
    append({"at": now(), "kind": "critique", "issue": issue})
    print(json.dumps({"ok": True, "issue": issue}, ensure_ascii=False))


def cmd_fix(a):
    append({"at": now(), "kind": "fix", "note": (a.note or "").strip()})
    print(json.dumps({"ok": True}, ensure_ascii=False))


def cmd_snap(a):
    src = SKETCH / "preview-512.png"
    if not src.exists():
        print(json.dumps({"ok": False, "error": "还没有画布快照，先跑 sketch.py render"},
                         ensure_ascii=False))
        return
    d = ROOT / "snaps"
    d.mkdir(parents=True, exist_ok=True)
    dst = d / f"{datetime.now():%Y%m%d-%H%M%S}.png"
    shutil.copyfile(src, dst)
    append({"at": now(), "kind": "snap", "path": str(dst)})
    print(json.dumps({"ok": True, "path": str(dst)}, ensure_ascii=False))


def cmd_done(a):
    append({"at": now(), "kind": "iteration-done", "verdict": (a.verdict or "").strip()})
    print(json.dumps({"ok": True}, ensure_ascii=False))


def cmd_version(a):
    """一版一条命令记完：start + 若干 critique + snap + done。
    2026-11-13 加：一天画四版却一条都没记——四步命令太碎，改一处就懒得记。
    这一条把四步压成一步，选项没减（意图/问题/判定都还在）。"""
    issues = [i.strip() for i in (a.issue or []) if i and i.strip()]
    good = [i for i in issues if len(i) >= 4]
    if not good:
        print(json.dumps({"ok": False,
                          "error": "一版至少写一条具体问题。'不好看'不算，'发梢比脸亮一档，抢眼了'才算"},
                         ensure_ascii=False))
        return
    intent = (a.intent or "").strip() or "（没写意图：这版改的是哪一处）"
    append({"at": now(), "kind": "iteration-start", "intent": intent, "issues": [], "fixes": [], "snaps": []})
    for i in good:
        append({"at": now(), "kind": "critique", "issue": i})
    snap_path = None
    src = SKETCH / "preview-512.png"
    if src.exists():
        d = ROOT / "snaps"
        d.mkdir(parents=True, exist_ok=True)
        dst = d / f"{datetime.now():%Y%m%d-%H%M%S}.png"
        shutil.copyfile(src, dst)
        snap_path = str(dst)
        append({"at": now(), "kind": "snap", "path": snap_path})
    verdict = (a.verdict or "").strip()
    append({"at": now(), "kind": "iteration-done", "verdict": verdict})
    print(json.dumps({"ok": True, "intent": intent, "issues": good, "snap": snap_path, "verdict": verdict,
                      "hint": "这一版记完了；跑 art.py pace 应当能看到它"}, ensure_ascii=False))


def cmd_log(a):
    recs = read_log()[-a.n:]
    for r in recs:
        brief = r.get("note") or r.get("issue") or r.get("intent") or r.get("verdict") or r.get("path") or ""
        print(f'  {r.get("at","")[5:16]}  {r.get("kind",""):16}  {brief}')


def cmd_review(a):
    since = datetime.now() - timedelta(days=a.days)
    recs = []
    for r in read_log():
        try:
            if datetime.fromisoformat(r["at"]) >= since:
                recs.append(r)
        except Exception:
            pass
    if not recs:
        print(json.dumps({"ok": True, "empty": True, "note": "这几天没有记录"}, ensure_ascii=False))
        return

    iters, cur = [], None
    for r in recs:
        k = r.get("kind")
        if k == "iteration-start":
            cur = {"intent": r.get("intent", ""), "at": r.get("at"), "issues": [], "fixes": [], "snaps": [], "verdict": ""}
            iters.append(cur)
        elif cur is None:
            continue
        elif k == "critique":
            cur["issues"].append(r.get("issue", ""))
        elif k == "fix":
            cur["fixes"].append(r.get("note", ""))
        elif k == "snap":
            cur["snaps"].append(r.get("path", ""))
        elif k == "iteration-done":
            cur["verdict"] = r.get("verdict", "")

    refs = [r for r in recs if r.get("kind") == "ref"]
    print(json.dumps({
        "ok": True,
        "days": a.days,
        "iterations": iters[-6:],
        "refs_added": len(refs),
        "ref_notes": [r.get("note") for r in refs[-8:]],
        "hint": "先看上一轮列的 issue 有没有再犯——重复犯的那个才是真短板",
    }, ensure_ascii=False))


def cmd_streak(a):
    """最近 N 天：每天存了几条参考、画了几版、写了几条 critique。

    存在的意义：让「每天一条参考」变成能查的事，而不是文档里一句话。
    断掉的日子会明确标出来 —— 断一天不可怕，断三天就是停了。
    """
    from datetime import date, timedelta
    per = {}
    for r in read_log():
        try:
            day = r["at"][:10]
        except Exception:
            continue
        d = per.setdefault(day, {"ref": 0, "iteration": 0, "critique": 0})
        k = r.get("kind")
        if k == "ref":
            d["ref"] += 1
        elif k == "iteration-start":
            d["iteration"] += 1
        elif k == "critique":
            d["critique"] += 1
        elif k == "tutorial":
            d.setdefault("tutorial", 0)
            d["tutorial"] += 1

    today = datetime.now().date()
    rows = []
    for i in range(a.days - 1, -1, -1):
        day = (today - timedelta(days=i)).isoformat()
        d = per.get(day, {"ref": 0, "iteration": 0, "critique": 0})
        rows.append({"day": day, "ref": d["ref"], "iter": d["iteration"], "crit": d["critique"], "tut": d.get("tutorial", 0)})

    ref_days = sum(1 for r in rows if r["ref"] > 0)
    learn_days = sum(1 for r in rows if r["ref"] > 0 or r.get("tut", 0) > 0)
    # 连续存参考的天数（截至今天、允许今天还没存）
    streak = 0
    for r in reversed(rows):
        if r["ref"] > 0:
            streak += 1
        elif r["day"] == rows[-1]["day"]:
            continue
        else:
            break
    gaps = [r["day"] for r in rows[:-1] if r["ref"] == 0 and r["iter"] == 0 and r["crit"] == 0]

    print(json.dumps({
        "ok": True,
        "days": a.days,
        "rows": rows,
        "ref_days": ref_days,
        "ref_streak": streak,
        "idle_days": gaps,
        "verdict": ("只有教程没有参考图——教程给构造规则，参考给感觉，两样都要" if (ref_days == 0 and learn_days > 0) else
                    "参考/教程都在长" if learn_days >= max(1, a.days * 2 // 3) else
                    "参考存得太少，眼练不动" if ref_days > 0 else
                    "一条参考都没有——今天先存一条，写清好在哪"),
    }, ensure_ascii=False))


def cmd_pace(a):
    """今天（或最近 N 天）的作画节奏：几版、每版几条 critique、每版花了多久。

    为什么要量这个：**耐久长跑画不出好画**。一版磨一小时，只会把同一个错误
    磨得更圆滑；分成两版、每版改一个变量，才会真的往前走。
    """
    from collections import OrderedDict
    recs = read_log()

    # 按天分组，组内按时间顺序还原每一次迭代
    days = OrderedDict()
    for r in recs:
        try:
            day = r["at"][:10]
            ts = datetime.fromisoformat(r["at"])
        except Exception:
            continue
        d = days.setdefault(day, {"iters": [], "ref": 0})
        k = r.get("kind")
        if k == "iteration-start":
            d["iters"].append({"start": ts, "end": None, "crit": 0, "intent": r.get("intent", "")})
        elif k == "critique" and d["iters"]:
            d["iters"][-1]["crit"] += 1
        elif k == "iteration-done" and d["iters"]:
            d["iters"][-1]["end"] = ts
        elif k == "ref":
            d["ref"] += 1

    today = datetime.now().date()
    out = []
    for i in range(a.days - 1, -1, -1):
        day = (today - __import__("datetime").timedelta(days=i)).isoformat()
        d = days.get(day)
        if not d:
            out.append({"day": day, "versions": 0, "crit_per_version": 0, "minutes": 0, "issue": "没画"})
            continue
        iters = d["iters"]
        # 没写 done 的按下一条 start 或现在估
        for idx, it in enumerate(iters):
            if it["end"] is None:
                nxt = iters[idx + 1]["start"] if idx + 1 < len(iters) else None
                it["end"] = nxt or (datetime.now() if day == today.isoformat() else it["start"])
        mins = []
        for it in iters:
            m = (it["end"] - it["start"]).total_seconds() / 60
            # 不到 1 分钟 = 画完才补记的，这个数不能拿来判断节奏
            mins.append(round(m) if m >= 1 else None)
        crits = [it["crit"] for it in iters]
        issue = []
        if len(iters) == 0:
            issue.append("没画")
        else:
            if len(iters) < 2:
                issue.append("只有一版——再来一版只改一个变量")
            if crits and min(crits) < 3:
                issue.append("有版本 critique 少于 3 条")
            timed = [m for m in mins if m is not None]
            if timed and max(timed) > 25:
                issue.append("单版超过 25 分钟，耐久长跑")
            if any(m is None for m in mins):
                issue.append("有版次没记准起止时间（画完才补记）")
        out.append({
            "day": day, "versions": len(iters),
            "crit_per_version": crits, "minutes": mins,
            "issue": "；".join(issue) if issue else "节奏正常",
        })

    good = sum(1 for r in out if r["issue"] == "节奏正常")
    print(json.dumps({
        "ok": True,
        "days": a.days,
        "rows": out,
        "good_days": good,
        "verdict": ("节奏稳" if good >= a.days else
                    "节奏不稳：两版、每版三条、单版别超 25 分钟" if a.days == 1 else
                    "大部分日子节奏不对，看 rows 里的 issue"),
    }, ensure_ascii=False))


def cmd_compare(a):
    """把当前画布和一张参考图做客观比对：像素差、轮廓差、墨量差，给一个分。

    说清楚它量的是什么：**像不像，不是好不好**。
    分高只说明"和这张参考接近"，不说明"这张画好"。
    用途是给一个刻度 —— 改完眼睛降 3 像素，分会动，就不用靠感觉判断。
    """
    import numpy as np
    from PIL import Image

    try:
        import sketch  # 同目录
    except Exception as e:
        print(json.dumps({"ok": False, "error": "导入 sketch 失败：%s" % e}, ensure_ascii=False))
        return

    st = sketch.load()
    if not st or not st.get("shapes"):
        print(json.dumps({"ok": False, "error": "画布是空的，先画几笔再比"}, ensure_ascii=False))
        return

    mine = sketch.render(st).convert("RGB")
    ref_path = Path(a.ref)
    if not ref_path.exists():
        print(json.dumps({"ok": False, "error": "参考图不存在：%s" % ref_path}, ensure_ascii=False))
        return
    ref = Image.open(ref_path).convert("RGB")

    S = a.size
    mine_r = mine.resize((S, S), Image.LANCZOS)
    ref_r = ref.resize((S, S), Image.LANCZOS)

    A = np.asarray(mine_r).astype(np.float32) / 255.0
    B = np.asarray(ref_r).astype(np.float32) / 255.0

    def background(x, band=4):
        """四条边带的中位数当背景色——白底图和白底一回事，照片也行。"""
        strips = np.concatenate([
            x[:band].reshape(-1, 3), x[-band:].reshape(-1, 3),
            x[:, :band].reshape(-1, 3), x[:, -band:].reshape(-1, 3),
        ])
        return np.median(strips, axis=0)

    def foreground(x):
        bg = background(x)
        return np.abs(x - bg).max(axis=2) > (24 / 255.0)

    fa, fb = foreground(A), foreground(B)
    ink_a, ink_b = float(fa.mean()), float(fb.mean())
    if ink_b < 0.005:
        print(json.dumps({"ok": False,
                          "error": "参考图几乎是空白（前景占比 %.3f），没法比" % ink_b,
                          "hint": "换一张有内容的图，或者确认参考图没选错"}, ensure_ascii=False))
        return

    union = float((fa | fb).sum())
    iou = float((fa & fb).sum()) / union if union > 0 else 0.0

    # 轮廓差：灰度梯度幅值（结构像不像）
    def edges(x):
        g = x.mean(axis=2)
        gy, gx = np.gradient(g)
        return np.sqrt(gx * gx + gy * gy)

    ea, eb = edges(A), edges(B)
    edge_mae = float(np.abs(ea - eb).mean())
    edge_norm = min(1.0, edge_mae / 0.12)

    both = fa & fb
    color_mae = float(np.abs(A[both] - B[both]).mean()) if both.sum() > 50 else None

    # 一半看形状重叠、一半看轮廓：都跟背景色无关
    score = max(0, min(100, round(100 * (0.5 * iou + 0.5 * (1 - edge_norm)))))

    hint = []
    if ink_b > 0 and ink_a < ink_b * 0.5:
        hint.append("前景面积只有参考一半不到——轮廓和暗部还不够")
    elif ink_b > 0 and ink_a > ink_b * 2.0:
        hint.append("前景面积是参考的两倍——别拿色块盖住结构")
    if iou < 0.35:
        hint.append("形状位置/大小对不上（重叠 %d%%）" % round(iou * 100))
    if edge_mae > 0.05:
        hint.append("轮廓差得多：边线位置或走向不一致")
    if color_mae is not None and color_mae > 0.25:
        hint.append("重叠区的颜色/明暗差得远")
    if not hint:
        hint.append("这个尺度下已经很接近了")

    print(json.dumps({
        "ok": True,
        "score": score,
        "shape_overlap": round(iou, 3),
        "edge_mae": round(edge_mae, 4),
        "color_mae_in_overlap": round(color_mae, 4) if color_mae is not None else None,
        "ink_mine": round(ink_a, 3),
        "ink_ref": round(ink_b, 3),
        "shapes": len(st["shapes"]),
        "hints": hint,
        "note": "这是「像不像」，不是「好不好」——分数高只说明贴近这张参考",
    }, ensure_ascii=False))


def cmd_tutorial(a):
    """存一份**教程**：不是"这张画好看"，而是"这样画就长这样"。

    为什么教程比成品图有用：成品图只给结果，教程给**构造规则**。
    「先画一个圆当颅顶、中线定五官、再把刘海分成三绺」——照这个能重画一遍；
    「这张画得真好」什么也留不下。
    """
    steps = [s.strip() for s in (a.step or []) if s and s.strip()]
    if not steps:
        print(json.dumps({"ok": False, "error": "教程至少要一条 --step（可重复）"}, ensure_ascii=False))
        return
    if len("".join(steps)) < 8:
        print(json.dumps({"ok": False, "error": "步骤太短，写成能照着做的样子"}, ensure_ascii=False))
        return
    append({"at": now(), "kind": "tutorial", "title": a.title.strip(),
            "steps": steps, "source": a.source or "", "tags": a.tag or []})
    print(json.dumps({"ok": True, "title": a.title, "steps": len(steps),
                      "hint": "下次画之前 tut-search 一下，照着步骤走一遍再动手"}, ensure_ascii=False))


def cmd_tutorials(a):
    recs = [r for r in read_log() if r.get("kind") == "tutorial"]
    if a.tag:
        recs = [r for r in recs if set(a.tag) & set(r.get("tags") or [])]
    print(json.dumps({"ok": True, "count": len(recs),
                      "tutorials": [{"title": r.get("title"), "steps": r.get("steps"),
                                     "tags": r.get("tags") or []} for r in recs[-a.n:]]},
                     ensure_ascii=False))


def cmd_tut_search(a):
    q = a.q.lower()
    hits = []
    for r in read_log():
        if r.get("kind") != "tutorial":
            continue
        hay = (r.get("title", "") + " " + " ".join(r.get("steps") or []) + " " +
               " ".join(r.get("tags") or [])).lower()
        if q in hay:
            hits.append({"title": r.get("title"), "steps": r.get("steps")})
    print(json.dumps({"ok": True, "count": len(hits), "tutorials": hits[-3:]}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ref"); p.add_argument("--image", required=True)
    p.add_argument("--note", required=True); p.add_argument("--tag", action="append")

    p = sub.add_parser("refs"); p.add_argument("--tag", action="append"); p.add_argument("--n", type=int, default=20)
    p = sub.add_parser("ref-search"); p.add_argument("q"); p.add_argument("--n", type=int, default=10)
    p = sub.add_parser("start"); p.add_argument("--intent", required=True)
    p = sub.add_parser("critique"); p.add_argument("--issue", required=True)
    p = sub.add_parser("fix"); p.add_argument("--note", required=True)
    sub.add_parser("snap")
    p = sub.add_parser("done"); p.add_argument("--verdict", default="")
    p = sub.add_parser("version"); p.add_argument("--intent", default="")
    p.add_argument("--issue", action="append", default=[])
    p.add_argument("--verdict", default="")
    p = sub.add_parser("log"); p.add_argument("--n", type=int, default=20)
    p = sub.add_parser("review"); p.add_argument("--days", type=int, default=7)
    p = sub.add_parser("streak"); p.add_argument("--days", type=int, default=14)
    p = sub.add_parser("pace"); p.add_argument("--days", type=int, default=1)
    p = sub.add_parser("tutorial"); p.add_argument("--title", required=True)
    p.add_argument("--step", action="append"); p.add_argument("--source", default="")
    p.add_argument("--tag", action="append")
    p = sub.add_parser("tutorials"); p.add_argument("--tag", action="append"); p.add_argument("--n", type=int, default=20)
    p = sub.add_parser("tut-search"); p.add_argument("q")
    p = sub.add_parser("compare"); p.add_argument("--ref", required=True)
    p.add_argument("--size", type=int, default=256)

    a = ap.parse_args()
    fn = {
        "ref": cmd_ref, "refs": cmd_refs, "ref-search": cmd_ref_search,
        "start": cmd_start, "critique": cmd_critique, "fix": cmd_fix,
        "snap": cmd_snap, "done": cmd_done, "version": cmd_version, "log": cmd_log, "review": cmd_review, "streak": cmd_streak, "pace": cmd_pace, "compare": cmd_compare,
        "tutorial": cmd_tutorial, "tutorials": cmd_tutorials, "tut-search": cmd_tut_search,
    }[a.cmd]
    fn(a)


if __name__ == "__main__":
    main()
