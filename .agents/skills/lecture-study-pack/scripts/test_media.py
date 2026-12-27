"""Behavior tests for audio, transcript provenance and coverage. No external media required."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lp
import study


class RecordingTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "听 · 片段 #1.mp3"
        self.source.touch()
        self.work = self.root / "work"
        self.out = self.root / "notes"
        study.start(self.work, self.source, 20, "访谈", None, "audio")
        self.lesson = study.read(self.work, "lesson")
        self.line = dict(source="asr", text="先数一数真正到场的人。", refs=["a"])
        self.lesson.update(segments=[[0, 8, "main", "开场"], [8, 20, "main", "回应"]],
                           lead="怎样确认有人到场？", events=[self.line])
        self.evidence = [dict(id="a", topics=["t"], label="来宾", verified=True, kind="asr",
                              t=4, end=10, basis="internal-only")]
        self.card = dict(id="t", title="到场", rows=[self.line],
                         node=dict(branch="统计什么？", term="人数", point="统计实际到场人数"))
        self.learning = dict(mindmap="如何统计？", answer="签到", takeaways={"统计什么？":"数人数"},
                             cards=[self.card], quiz=[])

    def compile(self):
        for key in ("lesson", "evidence", "learning"):
            (self.work/(key + ".json")).write_text(json.dumps(getattr(self, key)), encoding="utf-8")
        return study.compile_pack(self.work, self.out)

    def test_attached_cover_is_not_video(self):
        picture = dict(codec_type="video", codec_name="mjpeg", width=400, height=400,
                       disposition=dict(attached_pic=1))
        streams = [picture, dict(codec_type="audio", codec_name="mp3")]
        def probe():
            info = dict(format=dict(duration="20.0"), streams=streams)
            with patch.object(lp, "need"), patch.object(lp, "run", return_value=json.dumps(info)):
                return lp.probe(self.source)
        self.assertEqual(probe()["mediaKind"], "audio")
        streams.append(dict(codec_type="video", codec_name="h264", width=900, height=600))
        self.assertEqual(probe()["width"], 900)

    def test_untested_speech_is_attributed_to_transcript(self):
        data, _, warnings = self.compile()
        self.assertFalse(warnings)
        self.assertEqual(data["segmentTopics"], [["t"], ["t"]])
        self.assertEqual(data["meta"]["mediaKind"], "audio")
        self.assertIn("%231.mp3", data["meta"]["video"])
        self.assertEqual(data["cards"][0]["primary"], "a")
        self.assertIn("语音识别", data["tree"])
        self.assertNotIn("internal-only", json.dumps(data))
        self.line["source"] = "oral"
        with self.assertRaisesRegex(ValueError, "source does not match"):
            self.compile()

    def test_cannot_ground_audio_in_timed_images_or_ai(self):
        for kind in ("slide", "board"):
            self.evidence[0]["kind"] = self.line["source"] = kind
            with self.assertRaisesRegex(ValueError, "visual timestamps"):
                self.compile()
        self.evidence[0]["kind"] = "asr"
        self.line["source"] = "ai"
        with self.assertRaisesRegex(ValueError, "needs a speech"):
            self.compile()

    def test_primary_reference_and_gaps(self):
        self.evidence.append(dict(self.evidence[0], id="b", t=6, end=8))
        self.card["rows"] = [dict(self.line, refs=["a", "b"])]
        self.evidence[0]["end"] = 6
        self.card["node"]["ref"] = "b"
        data, _, warnings = self.compile()
        self.assertEqual(data["cards"][0]["primary"], "b")
        self.assertIn("00:00:06", data["tree"])
        self.assertEqual(data["segmentTopics"], [["t"], []])
        self.assertTrue(any("8–20" in x for x in warnings))
        self.card["node"]["ref"] = "missing"
        with self.assertRaises(ValueError):
            self.compile()

    def test_bad_intervals_and_administrative_overlap(self):
        for end in (4, 0, 21, None):
            self.evidence[0]["end"] = end
            with self.assertRaisesRegex(ValueError, "interval"):
                self.compile()
        self.evidence[0]["end"] = 10
        self.lesson["segments"][1][2] = "admin"
        with self.assertRaisesRegex(ValueError, "overlap"):
            self.compile()

    def test_old_video_records(self):
        del self.lesson["mediaKind"]
        self.evidence[0]["kind"] = self.line["source"] = "oral"
        self.assertEqual(self.compile()[0]["meta"]["mediaKind"], "video")


if __name__ == "__main__":
    unittest.main()
