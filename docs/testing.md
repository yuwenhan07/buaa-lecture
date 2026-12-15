# 开发与验收

从仓库根目录运行，以下命令使用 macOS 或 Linux shell。修改前先阅读 [Skill 的证据要求和数据格式](../.agents/skills/buaa-lecture/SKILL.md)。

## 不需要学校账号

```sh
S=.agents/skills/buaa-lecture/scripts
python3 -B "$S/test_portal.py"
python3 -B "$S/portal.py" list
python3 -B "$S/portal.py" serve --port 0
```

单元测试在临时目录中运行，覆盖提交校验、PPTX 顺序、结果生成和重复提交保护。最后一条命令会打印本机网址，按 Ctrl+C 停止。单独启动服务时没有 Agent 接单。不要同时在不同项目复用同一服务。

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

## 真实课堂验收

1. 在空项目中打开提交页，提交本人有权限的单片段课堂。记录任务号，确认接单后仍是同一任务。
2. 如需登录，确认任务显示登录提示。本人登录后按任务号恢复。检查课名、课次、时长、语音识别首尾和时间空缺。
3. 核对至少一条推导和一道自测的依据，确认 AI 补推有明确标记。若附课件，另核对引用页。
4. 检查任务页自动跳转。分别抽查开头、中间及跨小时位置（如有）。记录实际播放器进度与对应讲解是否吻合，排除历史续播。
5. 从同一目录重启服务，检查历史记录与离线 HTML。反馈问题时仅提供脱敏复现步骤、环境版本和错误现象。
