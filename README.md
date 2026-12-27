# 听课助手 · Lecture Notes

[English](README.en.md) · [下载免登录示例](https://github.com/yuwenhan07/buaa-lecture/releases/download/v2026.12.27/lecture-demo.zip) · [快速开始](#快速开始) · [开发与验收](docs/testing.md)

复习时，推导中间跳过了一步，怎么找到老师当时的解释？这两套 Codex 技能把课堂整理成交互式思维导图。展开知识点看推导和自测，点时间回到原课，还能导出可编辑的 Xmind，或把多讲汇成可检索的课程总图。

| 手头的材料 | 在 Codex 里调用 | 怎么回看 |
| --- | --- | --- |
| 智学北航的课堂回放链接，可附课件 | [`$buaa-lecture`](.agents/skills/buaa-lecture/SKILL.md) | 跳转到有权观看的在线课堂 |
| 本地录像，可附课件 | [`$lecture-study-pack`](.agents/skills/lecture-study-pack/SKILL.md) | 在离线笔记中回放原片，无需北航账号 |

![矩阵高次幂示例，含可折叠思维导图、推导、自测与 Xmind 下载](docs/1366.png)

上图使用虚构课次与时间。[查看手机效果](docs/390.png)

## 快速开始

只想看看笔记效果，可以直接打开[免登录演示](#免登录演示)。使用自己的材料时，需要 Codex 和 Python 3.9 或更新版本。

1. 在 GitHub 选择 **Code → Download ZIP**，解压后用 Codex 打开包含本 README 的目录。也可以克隆仓库。
   ```sh
   git clone https://github.com/yuwenhan07/buaa-lecture.git
   cd buaa-lecture
   ```
2. 在项目里新建对话，按下方说明选择一种材料。已有项目也可以只复制所需的整个技能目录到项目的 `.agents/skills/` 下。macOS 访达可按 ⌘⇧. 显示隐藏目录。

### 本地录像

准备 FFmpeg 和浏览器，提供你有权使用的录像与可选课件。把下面的文件名替换成自己的材料。

> $lecture-study-pack 请用本地的 lecture.mp4 和 slides.pdf 整理这一讲。把老师讲的步骤和补充推导分开写，给每个知识点配一道自测题，保留原片回放时间，导出网页和 Xmind。

完成后打开成品目录的 `index.html` 或 `lesson.xmind`。回放依赖原片，请保留对应文件。图像和课件处理按需使用 Pillow、NumPy、PyMuPDF，本地转写可选 FunASR，网页验收需要 Node.js、Playwright 和 Chrome 或 Chromium。详见[本地工具](.agents/skills/lecture-study-pack/references/production.md)和[制作说明](.agents/skills/lecture-study-pack/references/study.md)。

### 智学北航回放

需要有该课次访问权限的北航账号和 Codex 可读取的浏览器。

1. 输入 `$buaa-lecture`。打开 Codex 返回的本机地址，默认使用手动模式。macOS 用户也可在首次使用时明确告诉 Codex「为本项目开启网页事件自动接单」，然后收藏本机提交页。
2. 点击右上角的 **登录智学北航**，在学校认证页自行登录。进入你要复习的具体课次，复制浏览器地址栏中的回放网址。请使用 Codex 能操作的同一个浏览器。
3. 回到提交页，粘贴网址，按需选择课件，点击 **提交课堂**。手动模式需要保持对话运行。自动模式下可关闭网页，稍后从最近的课堂找回。任务完成后，页面会自动跳转到笔记。

### 网页事件自动接单（macOS，可选）

需要已登录的 Codex CLI 支持 `queue --resume`，并让项目会话能读取智学北航。首次安装请在本项目的 Codex 会话内明确要求启用，确认没有其他项目占用 58608。安装器使用当前会话 ID，写入当前用户的两个 LaunchAgent，分别维护本机提交页和响应队列事件。不要在共享设备启用。网页模式只在 127.0.0.1 提供服务。

- 提交成功、重试、上一任务结束时触发事件。登录时也会尝试恢复未通知的排队任务。浏览页面、刷新进度、无效提交都不会发起模型调用。
- 服务通过本机 Codex CLI 向绑定会话发送固定任务指令和任务号，必要时启动本机 app-server daemon。每次只处理一节。网页有进度刷新，空闲时无定时 Agent 巡检。
- 「已通知」表示消息已排队，等到「正在读取课堂」才表示已接单。会话被占用、电脑休眠、登录过期或浏览器不可用可能延迟处理。超过两分钟未接单，可在任务页重新排队。确认处理已中断后再重试。
- 暂停事件监听用 `launchctl bootout gui/$(id -u)/local.buaa-lecture.wake`，停止网页用 `launchctl bootout gui/$(id -u)/local.buaa-lecture.portal`。要在下次登录后仍停用，可将这两项对应的 plist 移出 ~/Library/LaunchAgents。任务和课件保留在项目目录。

### 在线课堂的两种提交方式

| 场景 | 怎么做 |
| --- | --- |
| 已有回放链接 | 直接在项目对话里粘贴完整的 `https://classroom.msa.buaa.edu.cn/livingroom?…` 网址。可同时说明复习重点。 |
| 想附带课件 | 输入 `$buaa-lecture` 打开提交页，选择一份同课 PPTX、PDF 或 PPT，最大 64 MB。 |

例如，期末复习时可以这样提问，把最后一行替换成实际网址。

> $buaa-lecture 请按课堂顺序整理这节课。重点写清楚每一步用了什么条件，把补充推导标出来，每个知识点给一道自测题。
> 这里粘贴完整的回放网址

**怎样复习**　收起分支看主线，再遮住结论尝试回忆。点知识点看详解、换条件做练习，再点时间回到原课。页面会标明定位依据，如语音识别、投影或板书。「补推」表示 AI 补充的推理，链接指向相关课堂讲解。

**怎样找回**　点击左上角「新课堂」查看历史。也可以直接打开项目中的 `在线课堂/任务/<任务号>/index.html`。离线阅读不需要服务，回看原课需要联网和相应权限。

**怎样汇总**　单讲网页上的「↓ Xmind」会下载原生文件，也可直接打开网页旁的同名 .xmind。在 Xmind 里，点课次的链接进入单张图，点中心主题的链接返回总览。要围绕一道题跨讲复习，可以指定概念并生成专题导图，每个节点都能找到原讲义。跨课次汇总、专题和另存个人修改见[导图说明](.agents/skills/buaa-lecture/references/mindmaps.md)。

## 免登录演示

[下载示例压缩包](https://github.com/yuwenhan07/buaa-lecture/releases/download/v2026.12.27/lecture-demo.zip)，解压后用浏览器打开 `demo.html`，或用 Xmind 打开 `demo.xmind`。也可在仓库根目录运行以下命令自行生成。

```sh
python3 -B examples/demo.py --output "课堂示例/demo.html"
```

演示使用虚构的矩阵高次幂例题。可以体验可折叠导图、遮住结论、逐步推导、变式练习和自测，时间链接仅返回页首。重复运行会保护已有文件。Windows 可将命令中的 `python3` 换成 `py -3`。

## 使用边界

- 支持已知各段时长且能核实段内讲解时间的回放。单段链接使用课程时间，多段按段号与段内时间手动定位。只有摘要时只能生成段落导读，无法可靠定位时会说明缺口。自动转写可能误认术语、数字和符号，重要结论请回看核对。
- PPTX 文本由 Python 标准库读取。PDF 需要 Poppler 的 `pdftotext`，旧 PPT 需要 LibreOffice 的 `soffice` 或 `catppt`。扫描页和复杂公式可能需要另外看图。课件用于核对，时间以课堂为准。
- 手动模式只负责接收、保存和展示任务。自动模式还会通知绑定的 Codex 会话，模型使用量按实际任务计算。

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 找不到 Skill | 确认打开的是含 `.agents` 的项目根目录，并检查 [SKILL.md](.agents/skills/buaa-lecture/SKILL.md) 是否存在。 |
| 一直等待接单 | 自动模式在任务页查看状态并重试。手动模式等待窗口约 15 分钟。回到同一项目输入 `$buaa-lecture 处理已提交的课堂`，无需重复提交。 |
| 已经登录，页面仍提示登录 | 检查是否在同一浏览器、同一配置中打开了具体回放。确认能看见课堂内容后，自动模式点击「登录后继续」，手动模式告诉 Codex「已登录，请继续任务 <任务号>」。任务号在任务页网址末尾。 |
| 关闭后网址打不开 | 从原项目重新调用 Skill，使用新返回的本机地址。端口可能变化。 |
| 回放从上次进度开始 | 平台续播可能影响自动定位。按卡片上的时间手动拖动播放器，或输入时分秒重新定位。 |

## 隐私与声明

非北航官方项目，仅供有权限的个人学习使用。请在本人可信设备上操作，遵守学校和课程材料的使用要求。请勿在对话或 Issue 中提供密码、验证码、Cookie、真实课堂链接或带身份信息的截图。

本地录像请保留在可信设备上。使用外部模型前，请确认材料允许分享，并仅提供已脱敏的必要片段。生成的笔记、课件、转写和原始文件请勿提交到公开仓库。

在线课堂的提交服务仅监听 `127.0.0.1`。任务、课件和结果保存在本项目的 `在线课堂/任务/`。在线课堂技能不下载课堂音视频，不向平台写入笔记。在线播放可能更新续播记录。Agent 读取的转写和课件内容受所选模型与服务的数据设置约束。生成的 HTML 可能包含课次链接和引用的课件图片，请勿随意转发。

## 致谢

感谢 [buaa-api](https://github.com/fontlos/buaa-api)、[UBAA](https://github.com/BUAASubnet/UBAA) 和 [duaa](https://github.com/singledog957/duaa) 提供的北航校园工具实践与文档示例。公式由 [KaTeX](https://github.com/KaTeX/KaTeX) 渲染，随包保留[第三方许可](.agents/skills/buaa-lecture/assets/katex/LICENSE)。
