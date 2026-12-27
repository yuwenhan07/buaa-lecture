# Lecture Notes · Read a recording as a mind map

[中文说明](README.md) · [Download all three demos](https://github.com/yuwenhan07/buaa-lecture/raw/refs/heads/main/examples/lecture-demos.zip) · [Reader preview](docs/reader.png) · [Mobile preview](docs/podcast.png)

Start with the main question and its answer. Open any node for the explanation, the example and the assumptions behind it. When a detail matters, play the relevant part of the recording. These two Codex skills produce a Chinese reading experience, with offline HTML and editable Xmind notes.

![An illustrated example with seven linked topics about two delivery routes](docs/1366.png)

## Try it offline

Unzip the [demo pack](https://github.com/yuwenhan07/buaa-lecture/raw/refs/heads/main/examples/lecture-demos.zip) and open `index.html` in a browser. No account, server or Codex installation is needed. Keep the folder together. The [gallery](docs/gallery.png) contains three fictional examples.

| Example | Try this |
| --- | --- |
| 60-second delivery video | Open node 6. The player cues the chart at 00:42 without starting playback. Node 7 lets you change the mix of orders. |
| 56-second library podcast | Search for `铅笔` in the lesson and press Enter. Read the explanation or play the short clip. |
| Matrix powers | Expand the derivation, test a different exponent and check the counterexample. All timestamps are illustrative. No school replay is connected. |

The first two examples use original scripts and AI-generated English narration. Use the arrow keys to read in source order and Escape to return to the map. The cross-lesson index links to 16 nodes. The Xmind collection has an overview and three individual maps.

## Use your own material

Clone or [download this repository](https://github.com/yuwenhan07/buaa-lecture/archive/refs/heads/main.zip). Open the folder containing `.agents` in Codex and start a new conversation. To use one skill, copy its entire directory into your project's `.agents/skills/` folder. Both require Python 3.9 or later. Codex interprets the source and writes the explanations. The scripts prepare media, validate evidence and build the files.

| Source | Skill | Requirements |
| --- | --- | --- |
| Local video or audio, with optional transcript or slides | [lecture-study-pack](.agents/skills/lecture-study-pack/SKILL.md) | FFmpeg and a browser. No university account required. |
| Beihang classroom replay | [buaa-lecture](.agents/skills/buaa-lecture/SKILL.md) | A supported browser and your own authorized access to the class |

> $lecture-study-pack Turn episode.mp3 into a Chinese mind map. Give me a one-sentence answer, then the reasoning, examples and limitations in each node. Include clip playback and an editable Xmind file. Skip quizzes.

For local media, open the generated `index.html` or `lesson.xmind`. Preserve the relative path to the original recording for playback. See [local dependencies](.agents/skills/lecture-study-pack/references/production.md) for optional transcription and image tools.

For a replay, invoke `$buaa-lecture` and follow the local submission page. Sign in on the university site. Submit a replay you have permission to view. Manual mode requires an active Codex session. The optional macOS event listener requires explicit setup. This is an independent project.

## Privacy and verification

Keep personal recordings, login details, transcripts and generated notes out of Git. Share only authorized, de-identified excerpts with external services. Real notes may include local media references, classroom links or slide images. Verify consequential claims and uncertain transcript details against the source. A valid timestamp alone cannot establish what the speaker meant.

See [test and rebuild commands](docs/testing.md), [map export](.agents/skills/buaa-lecture/references/mindmaps.md) and the bundled [KaTeX license](.agents/skills/buaa-lecture/assets/katex/LICENSE).
