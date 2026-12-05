# drawing-practice-tools

Practice **logging and judging** tools for drawing — not an image generator.

[中文](README.md) | **English**

<table>
  <tr>
    <td align="center"><img src="examples/example_canvas.png" width="220"><br><sub>① input canvas (shapes)</sub></td>
    <td align="center"><img src="examples/example_outline.png" width="220"><br><sub>② outline.py → line art</sub></td>
    <td align="center"><img src="examples/example_result.png" width="220"><br><sub>③ ControlNet locks the shape</sub></td>
  </tr>
</table>

> Drawing 100 pictures is not the same as practicing. What this repo addresses: **how to use numbers to tell whether a given version actually moved you forward.**

---

## Three tools, three criteria

| File | What it does | Its criterion |
|---|---|---|
| `practice/art.py` | **practice**: one command records intent / problems / verdict per version | the version count from `pace` must equal how many you actually drew |
| `practice/learn.py` | **learning**: restate it in your own words + still answer days later | max 5 gradings per day; answering right is not enough — you must `apply` it to an output |
| `practice/outline.py` | **line art**: turn shapes into clean line art for ControlNet | line coverage / suspicious guide lines |

They do not replace each other: practice is measured by output volume, learning by delayed recall, line art by *whether someone else can reproduce the shape*.

## Why something like `pace` exists

After finishing, you can always write *"drew three versions today, very productive"*. Nothing can refute that sentence.

So every number here has to be checkable from outside:

```
version  one command per version: intent / at least one concrete problem / verdict
pace     versions today, critiques per version, minutes per version
         (< 1 min is stored as null — retroactive timestamps are fake)
streak   per-day counts of references / iterations / critiques / tutorials; gaps are visible
compare  how close to a reference image — "similarity", not "quality"
```

**The bar for "concrete" is enforced by the tool**: `looks bad` is rejected; `left eye sits ~6 px higher than the right` is accepted.
If you cannot say specifically what is wrong, you did not see it.

## Why learning needs "still correct days later"

Saved notes are not learning. There are only two criteria:

1. **You can say it in your own words** (`say` counts how many sentences you copied verbatim)
2. **You still answer correctly days later** (right → box 0→1→3→7→16→35 days; wrong → back to 0)

Plus a hard cap: **at most 5 gradings per day**. Cramming everything in one day measures short-term memory only.
And the step most often skipped: **after you can answer it, you must use it once in an output** (`apply`) — otherwise `status` will point out "correct in words is not correct in hand".

## Why the line art is "outlined", not "edge-detected"

Edge detection on a finished image treats **the seams between color blocks** as lines; the model then paints a divider along every seam.

`outline.py` traces the **geometric outline of each shape** — only the boundaries you actually drew.

It also **reports suspicious guide lines** (center axis, baselines) instead of deciding for you:

```
#3   line  vertical  130px  center axis line
suggested skip: --skip 3
```

**A guide line that leaks into the line art gets read as a hair part** — in a real case, all 5 test samples did exactly that.

## Example gallery: same style, different content

Six renders of **one style** — only pose, content and lighting change; the face and the grey palette stay.

> **Generated with Qwen-Image 2.1, purely to show how far a style can be pinned down.
> Not hand-drawn, and not the output of this repo.** This repo ships criteria (practice / learning / line art), not images.

<table>
  <tr>
    <td align="center"><img src="examples/style-gallery/g5_reaching.webp" width="200"><br><sub>① reaching</sub></td>
    <td align="center"><img src="examples/style-gallery/g1_standing.webp" width="200"><br><sub>② standing</sub></td>
    <td align="center"><img src="examples/style-gallery/g2_portrait.webp" width="200"><br><sub>③ profile</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="examples/style-gallery/g3_sitting.webp" width="200"><br><sub>④ sitting</sub></td>
    <td align="center"><img src="examples/style-gallery/g4_looking_back.webp" width="200"><br><sub>⑤ looking back</sub></td>
    <td align="center"><img src="examples/style-gallery/g6_hands_in_pockets.webp" width="200"><br><sub>⑥ full body</sub></td>
  </tr>
</table>

**Why these images**: what makes a training run worth it is never how good one image looks, but
**whether it is still the same style after the content changes**. Comparing inside one set beats
looking at ten individually impressive images.

## Quick start

```bash
pip install pillow

# 1) export the example canvas to line art
python -c "import json; from practice.outline import render_outline; \
c=json.load(open('examples/canvas.example.json',encoding='utf-8')); \
render_outline(c, width=2, size=512, skip_guides=False).save('outline.png')"

# 2) record one version (data goes to ~/.art-practice/art, or ART_HOME)
python -m practice.art version \
  --intent "this version only changes hair-tip brightness" \
  --issue "hair tips are one step brighter than the face and steal attention" \
  --verdict "back to the middle value, now it reads as hair tips"

python -m practice.art pace --days 7
python -m practice.art streak --days 7

# 3) learning progress (data goes to ~/.art-practice/learn, or LEARN_HOME)
python -m practice.learn status
```

**Test isolation**: `art.py` / `learn.py` honour `ART_HOME` / `LEARN_HOME`.
**Tests must use them** — both tools write state; never put fake records into your real data.
(`outline.py` has no state; `SKETCH_HOME` only affects the sibling sketch tool.)

## Hooking up ControlNet (optional)

The line art can be fed straight into SD1.5 + ControlNet lineart:

```bash
python t2i.py --prompt "1girl, ..." --lines outline.png --no-style --out result.png
```

Measured (512×512 / 28 steps): 6–35 s with the lock, 3–13 s without.
Two knobs: `--cn-strength 0.9` (how hard the lock is) and `--cn-end 0.85` (until which step; `1.0` locks fully but kills texture and flattens colour).

**Note**: the `--lines` wrapper is *not* in this repo — it depends on ComfyUI + sd-scripts, whose install cost is high.
This repo ships **the line-art half only**, because it is dependency-free and verifiable on its own.

## What is not included

- **No model weights.** No LoRA, no base model, no ControlNet file. To reproduce a style, train on your own material.
- **No private data** (diaries, prompt logs, account information).
- No derivative weights of third-party artwork.

## License

MIT — see [LICENSE](LICENSE).
