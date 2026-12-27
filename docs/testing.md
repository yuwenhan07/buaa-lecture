# 开发与验收

从仓库根目录运行，以下命令使用 macOS 或 Linux shell。修改前先阅读 [Skill 的证据要求和数据格式](../.agents/skills/buaa-lecture/SKILL.md)。

## 重建并验收三篇离线示例

安装 Python 3.9+、FFmpeg（需 ffprobe）、Node.js、Playwright 和 Chrome。Playwright 可以安装到临时目录，见下文。脚本只取 [视频](../examples/media/routes.mp4) 和 [音频](../examples/media/rooms.mp3) 两个原创素材，以及 examples 下的三份虚构 JSON。两份媒体均配有合成英文旁白。矩阵示例只显示模拟时间。

```sh
D=$(mktemp -d)
python3 -B examples/showcase.py "$D/notes" --zip "$D/lecture-demos.zip"
node examples/check-showcase.cjs "$D/notes" "$D/screens"
L=.agents/skills/lecture-study-pack/scripts
python3 -B "$L/lp.py" check "$D/notes/routes/index.html" --shots "$D/video"
python3 -B "$L/lp.py" check "$D/notes/rooms/index.html" --shots "$D/audio"
python3 -B "$L/mapbook.py" check "$D/notes/collection.xmind"
```

在浏览器中打开 `$D/notes/index.html`。打开网页无需安装上述开发工具。需要更新仓库中的预制包时，先解压出新目录复测，确认无个人文件与绝对路径，再更新 `examples/lecture-demos.zip` 和文档截图。不要从私人课程目录打包。

- 390 和 1366 像素下应能依次访问 7 个视频节点、6 个播客节点和 3 个矩阵节点。检查 13 次静默定位、全文搜索“铅笔”、跨篇搜索“公交”、回到原节点、自测、手机收起画面与无外部请求。
- 桌面模式下静音加速播放 13 个片段，逐个检查结束后是否暂停。独立的 `lp.py check` 还检查 500 和 1400 像素、折叠与遮盖、下载、练习、播放器时长、抽样起点与一个片段的自动暂停。
- [视频记录](../examples/routes.json)和[音频记录](../examples/rooms.json)是编辑过的教学输入，分别含 lesson、evidence、learning、review。脚本从媒体探测时长，填入新工作目录，再调用与真实任务相同的编译器。它们演示数据格式，不能替代对新音视频的理解。
- 只有原始矩阵课示例时，可用 `python3 -B examples/demo.py --output "$D/matrix.html"` 独立构建。用 `online.py build` 构建的测试页会保留模拟回放网址，仅用于拦截网络的测试，示例包则会去掉这些入口。

## 不需要学校账号

```sh
S=.agents/skills/buaa-lecture/scripts
python3 -B "$S/test_mindmap.py"
python3 -B "$S/test_portal.py"
L=.agents/skills/lecture-study-pack/scripts
python3 -B "$L/test_mindmap.py"
python3 -B "$L/test_media.py"
python3 -B "$S/portal.py" list
python3 -B "$S/portal.py" serve --port 0
```

单元测试在临时目录中运行，覆盖提交校验、PPTX 顺序、逐段计时、导图备注与内部链接、单讲和分段结果下载、原文件保护。最后一条命令会打印本机网址，按 Ctrl+C 停止。单独启动服务时没有 Agent 接单。不要同时在不同项目复用同一服务。

## 可选的页面自动检查

需要 Node.js、npm 和 Google Chrome。在仓库根目录执行。临时目录用于安装 Playwright 和保存截图，无需全局安装。

```sh
S=.agents/skills/buaa-lecture/scripts
D=$(mktemp -d)
npm install --prefix "$D" --no-audit --no-fund playwright
python3 -B "$S/online.py" build examples/lesson.json "$D/index.html"
NODE_PATH="$D/node_modules" node "$S/check.cjs" "$D/index.html" examples/lesson.json "$D/shots"
```

查看 390 和 1366 像素截图。检查脚本拦截外部请求，验证公式、自测、溢出、链接与手动定位参数。虚构样例预计有 9 个时间按钮、4 个不同时间。没有自动化工具时，可运行 README 中的离线演示手动查看。

## 导图与分段

用虚构示例分别检查单讲和总览。用 online.py start-parts 配合 --durations 逐段指定时长，段内证据均从零算起。用 check.cjs 依次检查总入口、分图链接、回忆、自测和下载。即使两段时间相同，也应指向各自的讲义，原课链接不得擅自用整课秒数定位。对真实数据只按授权范围测试。

运行 `python3 -B "$S/mapbook.py" check "$D/index.xmind"` 验证结构。若有桌面版 Xmind，在副本上检查中文换行、主题备注、跨画布双向跳转和另存。跨讲专题还应验证原编号、术语、讲义出处、原有时间与串讲内容，故意更换一个术语应阻止构建。汇总与复用见[逐段导图说明](../.agents/skills/buaa-lecture/references/mindmaps.md)。

## 真实课堂验收

1. 在空项目中打开提交页，提交本人有权限的单片段课堂。记录任务号，确认接单后仍是同一任务。
2. 如需登录，确认任务显示登录提示。本人登录后按任务号恢复。检查课名、课次、时长、语音识别首尾和时间空缺。
3. 核对至少一条推导和一道自测的依据，确认 AI 补推有明确标记。若附课件，另核对引用页。
4. 检查任务页自动跳转。分别抽查开头、中间及跨小时位置（如有）。记录实际播放器进度与对应讲解是否吻合，排除历史续播。
5. 从同一目录重启服务，检查历史记录与离线 HTML。反馈问题时仅提供脱敏复现步骤、环境版本和错误现象。

## macOS 事件模式验收

在已授权启用自动接单的项目中，使用 `launchctl print gui/$(id -u)/local.buaa-lecture.wake` 查看进程运行次数。反复访问首页、任务页、查询状态及拒绝无效上传后，次数应不变。提交有效任务后，确认通知程序被唤醒、任务先显示已通知，再由绑定会话领取。若会话正在工作，应分别记录通知与实际领取，不把 CLI 退出码当作接单凭据。第二条任务应在第一条处理结束后收到通知。验证「登录后继续」保留原课件，并检查页面自动跳转。测试脚本使用临时目录和模拟通知，不调用模型。


## 自己的本地视频或音频

准备一段自行制作的测试视频或音频和一个新的输出目录。按[结构化制作说明](../.agents/skills/lecture-study-pack/references/study.md)建立时间轴、证据、自测及复核记录。以下命令适用于已完成复核的工作目录。

```sh
L=.agents/skills/lecture-study-pack/scripts
python3 -B "$L/lp.py" build demo-output/work demo-output/notes
python3 -B "$L/mapbook.py" check demo-output/notes/lesson.xmind
python3 -B "$L/lp.py" check demo-output/notes/index.html --shots demo-output/shots
```

网页检查需要 Chrome 或 Chromium、Node.js 和 Playwright。核对播放器时长、点击后的时间、不同屏宽的溢出和图片加载。最后回看录像，核对所选时刻有没有讲到对应步骤。
