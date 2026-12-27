// 课堂精华包数据骨架。字段说明见 references/pack-schema.md。
// 所有 HTML 字符串里的公式用 KaTeX 分隔符 \( \) 与 \[ \]；用 String.raw 免去反斜杠转义。
// 时间一律是原片秒数；跳转从该时间前 2 秒开始播。
window.PACK = (() => {
const SEGMENTS = [ // [开始秒, 结束秒, main|extra|next|admin, 标签]，首尾相接，覆盖整段原片
  [0, 120, "admin", "课前事务"],
  [120, 480, "main", "p1 定理 1"],
  [480, 600, "next", "下节预告"],
];

const PAGES = [ // [课堂页, PDF 页（没有写 "—"）, 内容, 停留秒数, deep|light|flash, 跳转秒, 标签（可空）]
  ["1", "3", "定理 1", 360, "deep", 120, "结论重要"],
];

const CARDS = [
{ title: "定理 1", t: [120], tags: ["结论重要"],
  slide: String.raw`课件上的结论，公式写成 \(X\sim N_p(\mu,V)\)。`,
  pre: "",            // 可选：前置知识及其所在页
  board: "", boardT: null, // 可选：板书内容与板书出现的时间
  oral: "ORAL_T1",    // 指向下面 ORAL 的键；没有口述就留空
  ai: "",             // 可选：AI 补充（核算、记忆钩子、和旧知识的联系）
  imgs: [],           // "pNN" = img/ppt/pNN.jpg；[路径不含 .jpg, 说明] = 其他图片
},
];

const QUIZ = [
{ q: String.raw`题目`, a: String.raw`答案与理由`, t: 120 },
];

const ORAL = { // 键 -> [[秒, "「整理后的老师原话」"], ...]
  ORAL_T1: [[150, "「这个结论很重要，证明不要求。」"]],
};

return {
  meta: {
    pageTitle: "课程名第N周精华包",
    title: "课程名 · 第 N 周<br>本节主题",
    subtitle: "原片 0:10:00 · 课件第 1–1 页 · 预计阅读 5 分钟",
    duration: 600,              // lp.py probe 给出的秒数
    video: "../lecture.mp4",    // 相对 index.html 的路径
    videoHint: "视频读取上一级目录的 lecture.mp4，只在本机可用。",
    pdfLabel: "课件 PDF",
    kindLabels: { main: "本章课件", extra: "课件之外", next: "下一章", admin: "事务" },
  },
  overview: { lead: "一句话说清这节课在做什么。", lines: [{ label: "主线 1", html: "……", t: [120] }] },
  signals: [{ html: "<strong>考试信号</strong>老师原话整理", t: [150] }],
  segments: SEGMENTS, pages: PAGES,
  pageLegend: "",               // 可选：页码表下方说明
  unshown: null,                // 可选：{ title, rows: [{label, html}], imgs: [...] }
  board: null,                  // 可选：{ img: "board_final", caption, rows: [html] }
  cards: CARDS, quiz: QUIZ, oral: ORAL,
  sections: [],                 // 可选：{ id, after: overview|coverage|cards|quiz, nav, title, lead, html }
};
})();
