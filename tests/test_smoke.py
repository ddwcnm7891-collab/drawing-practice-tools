"""最小冒烟：三个模块能 import、能跑、能出结果。"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def test_outline_renders():
    from practice.outline import find_guide_suspects, render_outline
    canvas = json.loads((ROOT / "examples" / "canvas.example.json").read_text(encoding="utf-8"))
    img = render_outline(canvas, width=2, size=256, skip_guides=False)
    assert img.size == (256, 256)
    # 示例画布里那条中轴竖线应当被报出来
    suspects = find_guide_suspects(canvas)
    assert any(s["kind"] == "line" and s["center"] for s in suspects), suspects


def test_art_records_one_version():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, ART_HOME=tmp, PYTHONIOENCODING="utf-8")
        r = subprocess.run(
            [sys.executable, "-m", "practice.art", "version",
             "--intent", "只改发梢亮度",
             "--issue", "发梢比脸亮一档",
             "--verdict", "退回中间档"],
            cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        out = json.loads([l for l in r.stdout.splitlines() if l.strip().startswith("{")][-1])
        assert out.get("ok") is True, out


def test_learn_status_runs():
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, LEARN_HOME=tmp, PYTHONIOENCODING="utf-8")
        r = subprocess.run([sys.executable, "-m", "practice.learn", "status"],
                           cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr
        assert r.stdout.strip().startswith("{"), r.stdout[:200]