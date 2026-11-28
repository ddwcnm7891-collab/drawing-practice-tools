#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""learn.py —— 学习循环（不是收集箱）

为什么单独做一个：`art.py` 管的是"画"，判据是 pace（一天几版 / 每版几条 critique）。
但"学"的判据不一样——**存了不代表学会**。学会的判据只有两个：
  ① 能用自己的话说一遍（复述）
  ② 隔几天还能答对（自测）

所以这里的三样东西是绑在一起的：
  笔记（note）→ 出题（quiz）→ 复习（due / ask / grade）→ 复述（say）

用法（每个动作一条命令）：

  learn.py topic  --title "体积感" --why "画不出立体"
  learn.py note   --title "体积感" --point "明暗交界线是一块面不是一条线" --src "知乎 阿牙"
  learn.py quiz   --title "体积感" --q "明暗交界线是一条线吗" --a "不是，是一块面"
  learn.py ask    [--title 体积感] [--n 3]        # 只给题目，不给答案
  learn.py grade  --id 7 --result right|half|wrong [--note "答成了一条线"]
  learn.py say    --title "体积感" --text "我自己的话……"
  learn.py due    [--days 0]                      # 今天到期该复习的
  learn.py status [--title 体积感]
  learn.py topics

数据默认在 ~/.art-practice/learn/state.json（LEARN_HOME 可覆盖，测试必须用）。
"""

import argparse
import json
import os
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOME = Path(os.environ.get("LEARN_HOME") or (Path.home() / ".art-practice" / "learn"))
STATE = HOME / "state.json"

# 盒子 0..5 对应的间隔（天）。答对升一格，答错退到 0。
BOX_DAYS = [0, 1, 3, 7, 16, 35]

# 硬约束：一天最多考 5 道（2026-11-15 主人定）。
# 为什么：一天刷完全部题只会变成短期记忆的假象，间隔复习必须隔时间。
DAILY_GRADE_CAP = 5


def load():
    if not STATE.exists():
        return {"topics": [], "cards": [], "says": [], "next_id": 1}
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {"topics": [], "cards": [], "says": [], "next_id": 1}


def save(st):
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE)


def today():
    return date.today()


def find_topic(st, title):
    for t in st["topics"]:
        if t["title"] == title:
            return t
    return None


def ensure_topic(st, title, why=""):
    t = find_topic(st, title)
    if t is None:
        t = {"title": title, "why": why, "created": today().isoformat(), "notes": []}
        st["topics"].append(t)
    elif why and not t.get("why"):
        t["why"] = why
    return t


def out(obj, ok=True):
    print(json.dumps({"ok": ok, **obj}, ensure_ascii=False))


# ---------------- 动作 ----------------
def cmd_topic(a, st):
    if len(a.title.strip()) < 2:
        return out({"error": "题目太短"}, ok=False)
    t = ensure_topic(st, a.title.strip(), a.why or "")
    save(st)
    return out({"topic": t["title"], "why": t.get("why", ""), "notes": len(t["notes"])})


def cmd_note(a, st):
    t = ensure_topic(st, a.title.strip())
    point = a.point.strip()
    if len(point) < 8:
        return out({"error": "要点太短——要写能直接拿去用的句子（≥8 字）"}, ok=False)
    t["notes"].append({"point": point, "src": (a.src or "").strip(),
                       "at": datetime.now().isoformat(timespec="seconds")})
    save(st)
    no_src = "" if a.src else "（没写来源：以后回不去核）"
    return out({"topic": t["title"], "notes": len(t["notes"]), "note": no_src})


def cmd_quiz(a, st):
    t = ensure_topic(st, a.title.strip())
    q, ans = a.q.strip(), a.a.strip()
    if len(q) < 6 or len(ans) < 2:
        return out({"error": "题要能问清、答案要有内容（q≥6 字，a≥2 字）"}, ok=False)
    cid = st["next_id"]
    st["next_id"] += 1
    st["cards"].append({"id": cid, "topic": t["title"], "q": q, "a": ans,
                        "box": 0, "due": today().isoformat(),
                        "right": 0, "wrong": 0, "asked": 0, "last": None})
    save(st)
    return out({"id": cid, "topic": t["title"], "cards": len([c for c in st["cards"] if c["topic"] == t["title"]])})


def cmd_ask(a, st):
    pool = [c for c in st["cards"] if (not a.title or c["topic"] == a.title)]
    if not pool:
        return out({"error": "这个主题还没有题——先 quiz 存几道"}, ok=False)
    pool.sort(key=lambda c: (c["due"] or "9999", c["box"], -c["wrong"]))
    picked = pool[: max(1, a.n)]
    for c in picked:
        c["asked"] = c.get("asked", 0) + 1
    save(st)
    return out({"count": len(picked),
                "cards": [{"id": c["id"], "q": c["q"]} for c in picked]})


def graded_today(st):
    d = today().isoformat()
    return sum(1 for c in st["cards"] if (c.get("last") or {}).get("at", "")[:10] == d)


def cmd_grade(a, st):
    n = graded_today(st)
    if n >= DAILY_GRADE_CAP:
        return out({"error": "今天已经考过 %d 道了——硬约束：一天最多 %d 道。"
                             "剩下的留到下一轮，间隔复习本来就要隔时间。" % (n, DAILY_GRADE_CAP),
                    "graded_today": n, "cap": DAILY_GRADE_CAP}, ok=False)
    card = next((c for c in st["cards"] if c["id"] == a.id), None)
    if card is None:
        return out({"error": f"没有 id={a.id} 的题"}, ok=False)
    if a.result == "right":
        card["box"] = min(len(BOX_DAYS) - 1, card["box"] + 1)
        card["right"] += 1
    elif a.result == "half":
        card["box"] = max(1, card["box"])
        card["wrong"] += 1
    else:
        card["box"] = 0
        card["wrong"] += 1
    days = BOX_DAYS[card["box"]]
    card["due"] = (today() + timedelta(days=days)).isoformat()
    card["last"] = {"at": datetime.now().isoformat(timespec="seconds"),
                    "result": a.result, "note": (a.note or "")[:200]}
    save(st)
    return out({"id": card["id"], "box": card["box"], "next_due": card["due"],
                "answer_was": card["a"]})


def cmd_say(a, st):
    t = ensure_topic(st, a.title.strip())
    text = a.text.strip()
    if len(text) < 20:
        return out({"error": "复述要 ≥20 字——一句「懂了」不算复述"}, ok=False)
    st["says"].append({"topic": t["title"], "text": text,
                       "at": datetime.now().isoformat(timespec="seconds")})
    save(st)
    same = sum(1 for n in t["notes"] if n["point"].strip() and n["point"].strip() in text)
    hint = ""
    if same:
        hint = f"（其中有 {same} 句和笔记原文一字不差：复述是自己的话，抄一遍就没检验作用）"
    return out({"topic": t["title"], "says": sum(1 for s in st["says"] if s["topic"] == t["title"]),
                "hint": hint})


def cmd_card(a, st):
    """一条命令 = 记要点 + 出题（把四步压成一步，见「超过 2 条命令会被跳过」）"""
    t = ensure_topic(st, a.title.strip())
    point = (a.point or "").strip()
    q, ans = a.q.strip(), a.a.strip()
    if len(q) < 6 or len(ans) < 2:
        return out({"error": "题要能问清、答案要有内容（q≥6 字，a≥2 字）"}, ok=False)
    if point:
        if len(point) < 8:
            return out({"error": "要点太短——要能直接拿去用（≥8 字）"}, ok=False)
        t["notes"].append({"point": point, "src": (a.src or "").strip(),
                           "at": datetime.now().isoformat(timespec="seconds")})
    cid = st["next_id"]
    st["next_id"] += 1
    st["cards"].append({"id": cid, "topic": t["title"], "q": q, "a": ans,
                        "by": (a.by or "self"), "box": 0, "due": today().isoformat(),
                        "right": 0, "wrong": 0, "asked": 0, "last": None})
    save(st)
    return out({"id": cid, "topic": t["title"],
                "notes": len(t["notes"]),
                "cards": len([c for c in st["cards"] if c["topic"] == t["title"]])})


def cmd_import(a, st):
    """批量灌题（助手读材料后出题用）：--file 指向 JSON 数组或 {"topic":..,"cards":[..]}"""
    raw = Path(a.file).read_text(encoding="utf-8") if a.file else a.json
    data = json.loads(raw)
    if isinstance(data, dict):
        title = data.get("topic") or a.title
        items = data.get("cards", [])
        src = data.get("src", "")
    else:
        title, items, src = a.title, data, a.src
    if not title:
        return out({"error": "缺 --title（或 JSON 里的 topic）"}, ok=False)
    t = ensure_topic(st, title.strip())
    added = 0
    for it in items:
        q, ans = str(it.get("q", "")).strip(), str(it.get("a", "")).strip()
        if len(q) < 6 or len(ans) < 2:
            continue
        point = str(it.get("point", "")).strip()
        if len(point) >= 8:
            t["notes"].append({"point": point, "src": str(it.get("src") or src),
                               "at": datetime.now().isoformat(timespec="seconds")})
        cid = st["next_id"]
        st["next_id"] += 1
        st["cards"].append({"id": cid, "topic": t["title"], "q": q, "a": ans,
                            "by": str(it.get("by") or a.by or "助手"), "box": 0,
                            "due": today().isoformat(), "right": 0, "wrong": 0,
                            "asked": 0, "last": None})
        added += 1
    save(st)
    return out({"topic": t["title"], "added": added,
                "notes": len(t["notes"]),
                "cards": len([c for c in st["cards"] if c["topic"] == t["title"]])})


def cmd_apply(a, st):
    """认领：学到的东西在产出里用了一次（没有这一步，学就停在嘴上）"""
    t = ensure_topic(st, a.title.strip())
    how = a.how.strip()
    if len(how) < 10:
        return out({"error": "要写清用在哪、怎么用的（≥10 字）"}, ok=False)
    t.setdefault("applies", []).append(
        {"how": how, "link": (a.link or "").strip(),
         "at": datetime.now().isoformat(timespec="seconds")})
    save(st)
    return out({"topic": t["title"], "applies": len(t["applies"])})


def cmd_due(a, st):
    cut = (today() + timedelta(days=a.days)).isoformat()
    due = [c for c in st["cards"] if c["due"] <= cut]
    due.sort(key=lambda c: (c["due"], -c["wrong"]))
    if not due:
        return out({"due": 0, "note": "今天没有到期的题"})
    return out({"due": len(due),
                "cards": [{"id": c["id"], "topic": c["topic"], "q": c["q"],
                           "box": c["box"], "due": c["due"]} for c in due[: a.n]]})


def cmd_status(a, st):
    rows = []
    for t in st["topics"]:
        if a.title and t["title"] != a.title:
            continue
        cards = [c for c in st["cards"] if c["topic"] == t["title"]]
        says = [s for s in st["says"] if s["topic"] == t["title"]]
        tried = [c for c in cards if c["last"]]
        right = sum(c["right"] for c in cards)
        wrong = sum(c["wrong"] for c in cards)
        rate = round(right / (right + wrong), 2) if (right + wrong) else None
        # 新题（没考过）不算到期没复习：它还没见过面，别一开库就满屏告警
        tried_due = [c["due"] for c in cards if c.get("last")]
        oldest = min(tried_due, default=None)
        rows.append({"topic": t["title"], "notes": len(t["notes"]), "cards": len(cards),
                     "tried": len(tried), "right": right, "wrong": wrong,
                     "accuracy": rate, "says": len(says), "next_due": oldest,
                     "applies": len(t.get("applies", [])),
                     "by_others": sum(1 for c in cards if c.get("by") == "助手")})
    if not rows:
        return out({"topics": 0, "note": "还没有开题"})

    issues = []
    for r in rows:
        if r["notes"] and not r["cards"]:
            issues.append(f"{r['topic']}：只有笔记没有题——存了不算学会")
        if r["cards"] and not r["tried"]:
            issues.append(f"{r['topic']}：题一道没考过——先 ask 再 grade")
        if r["tried"] and not r["says"]:
            issues.append(f"{r['topic']}：考过但没复述——用自己的话说一遍才算懂")
        if r["tried"] and not r["applies"]:
            issues.append(f"{r['topic']}：会答了但没在画上用到一次（apply）——嘴上会不算会用")
        if r["next_due"] and r["next_due"] < today().isoformat():
            issues.append(f"{r['topic']}：有到期没复习的题（{r['next_due']}）")
    verdict = "；".join(issues) if issues else "笔记、题、复述三样都有，接着按到期复习就行"
    # 2026-11-17：今天考过却一次没 apply —— 收工前必须做，直接把话放在 verdict 最前面
    d0 = today().isoformat()
    applies_today = sum(1 for t in st["topics"] for ap in t.get("applies", [])
                        if str(ap.get("at", ""))[:10] == d0)
    if graded_today(st) > 0 and applies_today == 0:
        verdict = "【收工前必做】今天考了 %d 道但一次都没 apply（学到的东西还没进手）——" % graded_today(st) + verdict
    return out({"topics": len(rows), "rows": rows, "verdict": verdict,
                "graded_today": graded_today(st), "cap": DAILY_GRADE_CAP})
    # 下面这行不会执行到（留着防止误改）
    return out({"topics": len(rows), "rows": rows, "verdict": verdict})


def cmd_topics(a, st):
    return out({"count": len(st["topics"]),
                "titles": [t["title"] for t in st["topics"]]})


def main():
    ap = argparse.ArgumentParser(description="学习循环：笔记 → 出题 → 复习 → 复述")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("topic"); p.add_argument("--title", required=True); p.add_argument("--why", default="")
    p = sub.add_parser("note"); p.add_argument("--title", required=True); p.add_argument("--point", required=True); p.add_argument("--src", default="")
    p = sub.add_parser("quiz"); p.add_argument("--title", required=True); p.add_argument("--q", required=True); p.add_argument("--a", required=True)
    p = sub.add_parser("card"); p.add_argument("--title", required=True); p.add_argument("--q", required=True); p.add_argument("--a", required=True); p.add_argument("--point", default=""); p.add_argument("--src", default=""); p.add_argument("--by", default="她")
    p = sub.add_parser("import"); p.add_argument("--title", default=""); p.add_argument("--json", default=""); p.add_argument("--file", default=""); p.add_argument("--src", default=""); p.add_argument("--by", default="助手")
    p = sub.add_parser("apply"); p.add_argument("--title", required=True); p.add_argument("--how", required=True); p.add_argument("--link", default="")
    p = sub.add_parser("ask"); p.add_argument("--title", default=""); p.add_argument("--n", type=int, default=3)
    p = sub.add_parser("grade"); p.add_argument("--id", type=int, required=True); p.add_argument("--result", required=True, choices=["right", "half", "wrong"]); p.add_argument("--note", default="")
    p = sub.add_parser("say"); p.add_argument("--title", required=True); p.add_argument("--text", required=True)
    p = sub.add_parser("due"); p.add_argument("--days", type=int, default=0); p.add_argument("--n", type=int, default=10)
    p = sub.add_parser("status"); p.add_argument("--title", default="")
    sub.add_parser("topics")

    a = ap.parse_args()
    st = load()
    fn = {"topic": cmd_topic, "note": cmd_note, "quiz": cmd_quiz, "ask": cmd_ask,
          "card": cmd_card, "import": cmd_import, "apply": cmd_apply,
          "grade": cmd_grade, "say": cmd_say, "due": cmd_due,
          "status": cmd_status, "topics": cmd_topics}[a.cmd]
    fn(a, st)


if __name__ == "__main__":
    main()
