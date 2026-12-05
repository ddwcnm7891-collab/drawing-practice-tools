# drawing-practice-tools

画画的**练习记录与判据**工具 —— 不是生图工具。

**中文** | [English](README.en.md)

<table>
  <tr>
    <td align="center"><img src="examples/example_canvas.png" width="220"><br><sub>① 输入画布（形状）</sub></td>
    <td align="center"><img src="examples/example_outline.png" width="220"><br><sub>② outline.py 描出线稿</sub></td>
    <td align="center"><img src="examples/example_result.png" width="220"><br><sub>③ ControlNet 锁形填色</sub></td>
  </tr>
</table>

> 会画 100 张不等于在练。这个仓库解决的是：**怎么用数字判断「这一版到底练到没有」。**

---

## 三个工具，三条判据

| 文件 | 干什么 | 判据 |
|---|---|---|
| `practice/art.py` | 管「练」：一版一条命令记完意图 / 问题 / 判定 | `pace` 的版数应等于实际画的版数 |
| `practice/learn.py` | 管「学」：复述 + 隔几天还能答对 | 一天最多 5 道；会答还要 `apply` 到产出上 |
| `practice/outline.py` | 管「线稿」：把形状导成干净线稿，交给 ControlNet 锁形 | 线覆盖率 / 可疑辅助线 |

**三条互不替代**：练的成果是产出量，学的成果是延迟检验，线稿的成果是"形能被别人复现"。

## 为什么要有 `pace` 这种东西

画完写一句「今天画了三版，很有收获」——这句话没有任何判据能推翻它。

所以这里的每个数字都必须能被外部核对：

```
version  一版一条命令：意图 / 至少一条具体问题 / 判定
pace     今天几版、每版几条 critique、单版几分钟（<1 分钟记 null，因为补记的时间是假的）
streak   按天列 参考 / 迭代 / critique / 教程 四条线，断没断一眼看得出
compare  和一张参考图比"像不像"，不是"好不好"
```

**「具体」的标准写死在工具里**：`不好看` 会被拒收，`左眼比右眼高约 6 像素` 才收。
说不出具体差在哪，就等于没看见。

## 为什么学要用「隔几天还能答对」

存了笔记不算学会。学会只有两条：

1. **能用自己的话说一遍**（`say` 会数你抄了几句）
2. **隔几天还能答对**（答对升格 0→1→3→7→16→35 天；答错归零）

再加一条硬约束：**一天最多 5 道**。一天刷完测出来的只是短期记忆。
还有一条最容易漏的：**会答之后必须在产出上用出来一次**（`apply`），否则 `status` 会点你「嘴上会不算会用」。

## 为什么线稿要「描轮廓」而不是「抽边缘」

对成品图抽边缘，会把**色块之间的接缝**当成线；模型看到这些线，就会在接缝处画一道分界线。

`outline.py` 直接从形状的几何轮廓描——只有你真正画出来的边界。

而且它会**报出可疑的辅助线**（三庭中线、水平基准），而不是替你决定：

```
#3   line 竖  130px  中轴竖线
建议跳过：--skip 3
```

**辅助线进了线稿，模型会把它读成发缝**——这一点在真实用例里 5 张样图全中。

## 效果示例：同一个风格，换内容还是它

下面 6 张是同一套风格的出图对照——只换姿势、内容和光线，脸与调子保持一致。

> **这些图由 Qwen-Image 2.1 生成，仅用于演示「一个风格能被固定到什么程度」；
> 不是手绘，也不是本仓库的输出。** 本仓库产出的是判据，不产出图片。

<table>
  <tr>
    <td align="center"><img src="examples/style-gallery/g5_reaching.webp" width="200"><br><sub>① 伸手</sub></td>
    <td align="center"><img src="examples/style-gallery/g1_standing.webp" width="200"><br><sub>② 站姿</sub></td>
    <td align="center"><img src="examples/style-gallery/g2_portrait.webp" width="200"><br><sub>③ 侧脸</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="examples/style-gallery/g3_sitting.webp" width="200"><br><sub>④ 坐姿</sub></td>
    <td align="center"><img src="examples/style-gallery/g4_looking_back.webp" width="200"><br><sub>⑤ 回望</sub></td>
    <td align="center"><img src="examples/style-gallery/g6_hands_in_pockets.webp" width="200"><br><sub>⑥ 全身</sub></td>
  </tr>
</table>

**为什么放这几张**：判断一次训练值不值，靠的从来不是单张多好看，而是**换内容之后还是不是它**。
同一组里横向比对，比看十张单独"惊艳"的图有用得多。

## 快速开始

```bash
pip install pillow

# 1) 把示例画布导成线稿
python -c "import json; from practice.outline import render_outline; \
c=json.load(open('examples/canvas.example.json',encoding='utf-8')); \
render_outline(c, width=2, size=512, skip_guides=False).save('outline.png')"

# 2) 记一版（数据落在 ~/.art-practice/art，或 ART_HOME 指定的目录）
python -m practice.art version \
  --intent "这版只改发梢亮度" \
  --issue "发梢比脸亮一档，抢眼了" \
  --verdict "退回中间档，读成发梢了"

python -m practice.art pace --days 7
python -m practice.art streak --days 7

# 3) 看学习进度（数据落在 ~/.art-practice/learn，或 LEARN_HOME）
python -m practice.learn status
```

**测试隔离**：`art.py` / `learn.py` 都支持 `ART_HOME` / `LEARN_HOME` 环境变量。
**测试必须用它们**——这两个工具会写状态，别往自己的真数据里塞假记录。

## 接 ControlNet（可选）

线稿可以直接喂给 SD1.5 + ControlNet lineart：

```bash
python t2i.py --prompt "1girl, ..." --lines outline.png --no-style --out result.png
```

实测（512×512 / 28 步）：带锁线 6–35 秒，不带 3–13 秒。
两个参数：`--cn-strength 0.9`（锁多硬）、`--cn-end 0.85`（锁到第几步；1.0 会锁死、颜色发死）。

**注意**：`--lines` 的脚本不在本仓库（它绑 ComfyUI + sd-scripts，安装成本高）。
本仓库只提供**线稿这一半**——因为它零依赖、可独立验证。

## 我们不包含什么

- **任何模型权重**。没有 LoRA、没有底模、没有 ControlNet 文件。想复现某种画风，用你自己的素材训。
- **任何私人数据**（日记、prompt 记录、账号信息）。
- 任何第三方画作的衍生权重。

## License

MIT，见 [LICENSE](LICENSE)。
