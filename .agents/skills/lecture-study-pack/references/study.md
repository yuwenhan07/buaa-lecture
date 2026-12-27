# 结构化工作目录与交付

在技能根目录运行下列命令。Python 3.9+，start 使用 ffprobe，build 仅用标准库，check 使用 Chrome/Chromium、Node 和 Playwright（支持项目依赖、NODE_PATH 或 Codex 自带的 Node 依赖）。缺依赖时可用现有本地浏览器等效检查，说明未验证项。无需上传原片。

~~~sh
python3 scripts/lp.py probe "$MEDIA"
python3 scripts/lp.py start "$MEDIA" "$WORK" --title "材料标题"
# 局部精讲在 start 后加 --span 358 1520，单位为原片秒
# 填写下述四个 JSON 文件，图片放在 WORK/img
python3 scripts/lp.py build "$WORK" "$OUT"
python3 scripts/lp.py check "$OUT/index.html" --shots "$WORK/shots"
python3 scripts/mapbook.py check "$OUT/lesson.xmind"
~~~

MEDIA 是本地音频或视频。probe 忽略音频内嵌的封面。start 创建空工作目录的骨架。续作直接修改本地 JSON。build 需要独立的新成品目录，同时生成 index.html、lesson.xmind、pack.js、img/ 和 katex/。只拷贝引用过的图片，原片以相对路径引用，移动时保持相对位置。不要在成品目录保存转写、未审图片或工作 JSON。旧版 init 用于手写包，勿对已有成果使用 --force。

## 工作文件

使用 UTF-8 JSON。文字字段用纯文本，行内公式使用圆括号，独立公式使用方括号，左右括号前各加一个反斜杠，写入 JSON 时将每个反斜杠转义为两个。不用 HTML。所有时间用原片秒。工作目录以外的图片先脱敏再复制到 img/。

- **lesson.json** 保留 start 写入的 video（音频也沿用此字段）、mediaKind（audio 或 video）、duration、span、title。旧记录缺 mediaKind 时默认 video。填写 lead 主旨、events 教学事件行、signals 考试作业行（无则空数组）。segments 元素为 `[起,止,"main|extra|next|admin","主题"]`，第三项四选一，首尾相接覆盖 span 或全片。pages 元素为 `["课堂页","PDF页","标题",停留秒,"deep|light|flash",开始秒,"备注"]`，状态仅反映停留，回看另列，无课件可空。事务区间使用 admin，不带身份信息。
- **evidence.json** 是证据数组。每项含唯一 id、topics 知识卡 ID 数组、kind（slide/board/oral/asr）、label、verified。只有核过证据才填 true。画面跳转到 t，口述在 t 到 end 播放并自动暂停。t 为这次可读画面或口述起点。口述还要有 end 和私有 basis（核听依据），不得用页首时间替代。投影或板书可加 img（相对 img/ 的图片路径，含后缀），只有 PDF 时省略 t 且附图。未核项留在工作区，禁止引用。
- **learning.json** 含 mindmap、answer、takeaways、cards 和 quiz。卡片含稳定 id、title、rows 行数组和可选 steps 行数组。每步增加 why。所有行统一为 `{"source":"slide","text":"内容","refs":["v1"]}`，可增加 label 如“前置知识”。source 取 slide、board、oral、asr、ai。课堂行须有同类证据，AI 行可无引用，推导依据可引用已核画面。试题字段见下面示例。题目只引用能帮助解题的证据，没有合适证据则 refs 为空，仅链接卡片。无需练习时写 quiz 空数组。卡片与题目引用的证据 topics 必须包含该卡 ID。行和题目不手填 t。
- **review.json** 含 blockers 与 notes 两个数组。未解决的关键冲突写入 blockers 并阻止构建。notes 仅写学生要知道的限制、订正与不确定性。核对日志可留在单独工作文件，不能以清空 blockers 代替解决问题。

## 音频与口述

纯音频保留 pages 为空数组，不使用带时间的投影或板书。每张卡至少有一条关联到原声的非 AI 行。引用随附文档时可用不带 t 的 slide 图片，不能替代口述。讲者身份确认后才写入 label，可使用“主持人追问”“受访者回应”等匿名标注。

- 已听原声并确认语义的行用 oral。只核对了带时间的转写时用 asr，页面会显示“自动转写”。两种证据都要写起止秒数 t、end 和仅用于工作记录的 basis。verified 表示核过对应类型的依据，不能把转写当作已经听过的原声。示例为虚构转写。
- 主节点默认使用本卡首条非 AI 行引用的有时间依据，必要时用 node.ref 指定。进入节点后静默定位，点击“播放本段”才播放。对于画面证据仅定位起点。无法还原原意时保留缺口，避免给猜测配上精确时间。

~~~json
{"id":"a2","kind":"asr","topics":["wait"],"label":"店主的解释","t":27,"end":36,"basis":"带时间转写明确提到新增收银台，尚未核听","verified":true}
~~~

## 课堂思维导图

按[逐段导图与课程汇总](mindmaps.md)写根问题、整段回答、小结及节点。分支用具体子问题，term 写概念，point 写含前提的短结论。node.trap 可写一个具体易错点。卡片先复习旧内容时，用 node.ref 明确该概念的已核课堂引用。按来源核验所有行和自测。分段工作时为每段使用独立工作目录和输出目录。多个输出用同一份清单生成总图，按课程、周次和段号排序。

## 最小示例

假设制作 0–60 秒片段，lesson 的 segments 填 `[[0,60,"main","向量的方差"]]`，lead 填“用投影判断协方差阵的性质”，events 用下例 rows 的第一行。以下是虚构格式示例，秒数不可照搬。

evidence.json

~~~json
[{"id":"v1","kind":"slide","label":"投影第 3 页","topics":["cov"],"verified":true,"t":14},
 {"id":"a1","kind":"oral","label":"方差的符号","topics":["cov"],"verified":true,"t":21,"end":30,"basis":"核听确认这一句解释方差非负"}]
~~~

learning.json

~~~json
{
  "mindmap":"如何判断协方差阵的性质？",
  "answer":"把二次型写成线性组合的方差，就能判断它非负。",
  "takeaways":{"怎样判断二次型的符号？":"检查任意方向投影的方差。"},
  "cards":[{"id":"cov","title":"为什么协方差阵非负定？",
    "node":{"branch":"怎样判断二次型的符号？","term":"半正定性","point":"任意线性组合的方差非负，所以协方差阵半正定"},
    "rows":[{"source":"slide","text":"协方差阵非负定。","refs":["v1"]},
            {"source":"oral","text":"用方差的符号判断。","refs":["a1"]}],
    "steps":[{"source":"ai","text":"任取向量 a，得到线性组合的方差。","why":"协方差的线性变换公式","refs":["v1"]},
             {"source":"ai","text":"这个方差非负。","why":"平方的期望非负。","refs":["a1"]}]}],
  "quiz":[{"topic":"cov","q":"协方差可以为负吗？","hint":"想一想两个相反的变量。",
    "a":"可以。取非退化且方差有限的 X 和 −X。","refs":["a1"],
    "options":[{"text":"可以","correct":true,"feedback":"非负定约束二次型。"},
               {"text":"不可以","correct":false,"feedback":"区分协方差和方差。"}]}]
}
~~~

hint 和 options 可省略。使用 options 时只有一个正确选项，每个选项都给反馈。检查学生能否先做再看答案、错误反馈是否指向具体误区。核对语义时务必检查例题与原片是否对应，工具只能检查结构、引用、一致性和播放功能。

## 验收

build 会合并提示相邻的无节点引用区间。核实这些区间是略讲、翻页、事务还是缺失。确有新内容就补卡片或依据，原片跳过的部分保持原状。时间轴覆盖和有引用都不能证明语义完整。

check 离线打开页面，检查导图往返、折叠与遮盖、下载文件和练习切换，还检查 500px 和 1400px 渲染、坏图、数学公式、横向溢出、媒体时长与最多五个不同时间的播放。有口述区间时还会跳到一段的末尾附近，抽查自动暂停。查看 shots 中两张图，实际检查首屏、推导、答题和回放。旧版依赖 CDN 或录像路径失效会报错。若制作范围只含 PDF 证据，说明没有可测的回放目标。对重复起点和只匹配画面的警告逐项判断，不伪造口述。语义回放另按 [workflow.md](workflow.md) 抽查。

需要比较不同参数时，可在卡片上添加一个 experiment 对象。参数和结果用字符串，结果可以含公式。先请学生预测，再切换预先核算的不同条件，说明为什么变化。真实测量和模拟明确区分，不运行来自课件的脚本。

~~~json
{"question":"两变量的方差均为 1，相关性如何改变差的方差？","parameter":"相关系数","cases":[{"value":"0","result":"差的方差为 2。"},{"value":"1","result":"差的方差为 0，两个变量之差几乎处处为常量。"}]}
~~~
