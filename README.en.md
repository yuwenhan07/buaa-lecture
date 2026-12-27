# Lecture Notes for Codex

[中文说明](README.md) · [Download the offline demo](https://github.com/yuwenhan07/buaa-lecture/releases/download/v2026.12.27/lecture-demo.zip) · [Mobile preview](docs/390.png)

When I lose the thread of a derivation, I want to replay the step I missed. These two Codex skills organize a lecture into a map of questions, worked steps and self-tests. Each time link returns to the relevant explanation. Export a lecture as an editable Xmind file or combine several into a searchable course outline.

![Fictional example of a matrix powers lesson with a mind map and a worked question](docs/1366.png)

| Source | Skill | Requirements |
| --- | --- | --- |
| A Beihang classroom replay | [buaa-lecture](.agents/skills/buaa-lecture/SKILL.md) | Codex, Python 3.9+, a supported browser and your own authorized access to that class |
| A local recording with optional slides | [lecture-study-pack](.agents/skills/lecture-study-pack/SKILL.md) | Codex, Python, FFmpeg and a browser. No university account required. |

The interface and study materials are in Chinese. This is an independent project.

## Try a fictional lesson

Unzip the [demo](https://github.com/yuwenhan07/buaa-lecture/releases/download/v2026.12.27/lecture-demo.zip) and open `demo.html` in a browser or `demo.xmind` in Xmind. Expand a topic, hide a result and work through the exercise. The example uses invented timestamps. Replay links return to the top of the page. No login or Codex installation is needed.

To generate the same example from the source, run this command in the repository root with a fresh output path.

```sh
python3 -B examples/demo.py --output demo-output/demo.html
```

## Use your own material

1. Clone or [download the repository](https://github.com/yuwenhan07/buaa-lecture/archive/refs/heads/main.zip). Open the folder containing `.agents` in Codex and start a new conversation. To use just one skill, copy its entire directory into your project's `.agents/skills/` folder.
2. For a recording, invoke `$lecture-study-pack` with a local file, any slides and a review question. Ask for the sources of each step, a short self-test and links back to the recording. See [local dependencies](.agents/skills/lecture-study-pack/references/production.md) for optional transcription and image tools.
3. For a replay, invoke `$buaa-lecture` and follow the local submission page. Sign in directly on the university site. Submit a replay you have permission to view. Manual mode requires an active Codex session. The optional macOS event listener is separate and requires explicit setup.
4. Open the generated HTML or Xmind file. Online replay requires account access. Local replay requires the recording to stay available. Verify important steps against the video, especially formulas or timestamps derived from speech recognition.

## Privacy and verification

Keep recordings, login details, transcripts and generated notes out of Git. Review your model provider's data settings before using course material. Share only authorized, de-identified excerpts with external services. Real notes may contain local file references, classroom links or slide images. This repository includes only a fictional demonstration.

See [test commands](docs/testing.md), [map export](.agents/skills/buaa-lecture/references/mindmaps.md) and the bundled [KaTeX license](.agents/skills/buaa-lecture/assets/katex/LICENSE).
