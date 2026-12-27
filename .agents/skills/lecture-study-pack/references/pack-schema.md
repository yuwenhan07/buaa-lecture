# pack.js 字段与自由区块写法

维护旧式手写包时读本文件。新包使用 [study.md](study.md)。模板 `index.html` 只读 `window.PACK`，用 `lp.py check` 检查页面。旧时间只能当线索，题目讲解位置仍需核实。公开版提供虚构的[数据骨架](../assets/pack.example.js)。

## 顶层字段

| 字段 | 必需 | 形状 | 说明 |
|---|---|---|---|
| `meta` | 是 | `{pageTitle, title, subtitle, duration, video, videoHint, pdfLabel, kindLabels}` | `duration` 用 `lp.py probe` 的秒数；`video` 是相对 `index.html` 的路径；`pdfLabel` 用于图片说明「<pdfLabel> 第 N 页」；`kindLabels` 覆盖时间轴图例文字 |
| `overview` | 是 | `{lead, lines: [{label, html, t: [秒]}]}` | 一句话主旨 + 2–4 条主线 |
| `signals` | 否 | `[{html, t: [秒]}]` | 考试、作业、分值、往年考过、证明不考等老师原话；没有就给空数组 |
| `segments` | 是 | `[[开始, 结束, kind, 标签]]` | 首尾相接、从 0 覆盖到 `duration`；kind ∈ `main`（本章课件）`extra`（课件之外）`next`（下一章）`admin`（事务、点名） |
| `pages` | 是 | `[[课堂页, PDF 页, 内容, 停留秒, status, 跳转秒, 标签]]` | status ∈ `deep` `light` `flash`；PDF 里没有的页写 `"—"` |
| `pageLegend` | 否 | HTML | 说明课堂页与 PDF 页的关系、停留时长怎么估的 |
| `unshown` | 否 | `{title?, rows: [{label, html}], imgs}` | 完整版有、课上没放（或一闪而过）的页，并判断是否有意不讲 |
| `board` | 否 | `{img, caption, rows: [html]}` | `img` 相对 `img/`、不带 `.jpg` |
| `cards` | 是 | 见下 | 按讲课顺序 |
| `quiz` | 是 | `[{q, a, t}]` | `t` 指向对应讲解 |
| `oral` | 否 | `{KEY: [[秒, "「整理后的原话」"]]}` | 被卡片的 `oral` 字段引用 |
| `sections` | 否 | `[{id, after, nav, title, lead, html}]` | 课程特有的自由区块；`after` ∈ `overview` `coverage` `cards` `quiz` |

## 卡片

```js
{ title, t: [秒...], tags: ["结论重要"],
  slide: "课件内容（转写成 KaTeX）",
  pre: "前置知识及所在页",          // 可选
  board: "板书内容", boardT: 秒,      // 可选
  oral: "ORAL_KEY",                  // 可选
  ai: "AI 补充：核算、记忆钩子、与旧知识的联系", // 可选
  imgs: ["p36", ["video/p48_class", "课堂第 48 页（录像截图，PDF 里没有）"]] }
```

`imgs` 里 `"pNN"` 指 `img/ppt/pNN.jpg`（`lp.py pdf` 的输出文件名），数组形式指 `img/<路径>.jpg` 并自带说明。

## 自由区块的 HTML 约定

模板已有这些类，自由区块直接用：

- 时间跳转：`<span class="t" data-t="秒">m:ss</span>`
- 来源标签：`<span class="src slide|board|oral|ai|warn">文字</span>`
- 卡片 `<div class="card">`，行 `<div class="row">`，次要说明 `<div class="row muted">`
- 公式块使用 `<div class="mathblock">` 元素包裹，内容两侧使用各带一个反斜杠的左右方括号，窄屏可横向滚动。
- 推导步骤：`<div class="step"><div class="n">1</div><div>…<div class="why">为什么</div></div></div>`；AI 补出的步骤用 `class="step ai"`
- 表格放进 `<div class="tablewrap"><table>…</table></div>`
- 单张证据图 `<figure class="evid narrow"><img loading="lazy" src="img/ppt/p63.jpg" alt="…"><figcaption>…</figcaption></figure>`；并排两张（如 PDF 原页 vs 课堂投影）放进 `<div class="figs">`；多张缩略图放进 `<details><summary>…</summary><div class="pages">…</div></details>`

### 课件核对区块的结构

影响推导或计算结果的错误每条一张卡：标题写「课堂 pN / PDF pM：一句话问题」，下面依次是「课件写的」「应为」「依据（muted）」「老师口述（如果老师照念或纠正过）」、时间跳转、证据图。笔误和用词问题合并成一张表（位置 / 课件写的 → 应为 / 时间），表后用 `<details>` 收起原图。版本差异（截断、删改）单独一张卡，并排放两版图片。
