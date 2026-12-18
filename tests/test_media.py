"""Trio media tests use synthetic images and mock the speech network and player."""

import asyncio
from io import BytesIO
from pathlib import Path
from subprocess import CompletedProcess
from unittest import TestCase
from unittest.mock import Mock, patch

from gi.repository import GLib
from PIL import Image, ImageDraw, ImageFont

import capture
import install
import speech


def png(text, dark=False):
    bg, fg = ("#101828", "white") if dark else ("white", "#152432")
    page = Image.new("RGB", (450, 74), bg)
    font = ImageFont.truetype("/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc", 28)
    ImageDraw.Draw(page).text((12, 8), text, font=font, fill=fg)
    buf = BytesIO()
    page.save(buf, format="PNG")
    return buf.getvalue()


class CaptureTests(TestCase):
    def test_local_models_three_languages(self):
        for text in ["明日は東京へ行きます。", "我每天都在学习日语。", "Where is the library?"]:
            with self.subTest(text=text):
                self.assertEqual(capture.recognize(png(text, dark="学习" in text)), text)

    def test_no_invented_text_on_empty_image(self):
        with self.assertRaisesRegex(capture.CaptureError, "No text"):
            capture.recognize(png(""))

    @patch("capture.subprocess.run")
    def test_cancel_never_grabs_an_image(self, run):
        run.return_value = CompletedProcess([], 1, "", "selection cancelled\n")
        self.assertIsNone(capture.grab_region())
        run.assert_called_once()

    @patch("capture.subprocess.run")
    def test_grab_only_requested_region_via_stdout(self, run):
        data = png("Hello")
        run.side_effect = [CompletedProcess([], 0, "-10,50 450x74\n", ""),
                           CompletedProcess([], 0, data, b"")]
        self.assertEqual(capture.grab_region(), data)
        cmd = run.call_args.args[0]
        self.assertEqual(Path(cmd[0]).name, "grim")
        self.assertEqual(cmd[cmd.index("-g") + 1], "-10,50 450x74")
        self.assertEqual(cmd[-1], "-")

    @patch("capture.subprocess.run")
    def test_picker_failure_is_not_a_full_screen_grab(self, run):
        run.return_value = CompletedProcess([], 1, "", "failed to create display")
        with self.assertRaises(capture.CaptureError):
            capture.grab_region()
        run.assert_called_once()

    def test_upgrade_preserves_existing_shortcut(self):
        original = 'binds {\n    Print { screenshot; }\n}\n'
        old = install.RULE + original.replace("binds {\n", "binds {\n" + install.BIND)
        # Real config files have a preceding settings block.
        before = "// settings\n" + old
        after = install.patch_niri(before, False)
        for key in ["Super+Shift+T", "Super+Shift+S"]:
            self.assertEqual(after.count(key), 1)
        self.assertEqual(install.patch_niri(after, False), after)
        self.assertEqual(install.patch_niri(after, True), "// settings\n" + original)


class SpeechTests(TestCase):
    @patch("edge_tts.Communicate")
    def test_voices_use_requested_text_and_proxy_only(self, communicate):
        async def stream():
            yield {"type": "WordBoundary"}
            yield {"type": "audio", "data": b"aa"}
            yield {"type": "audio", "data": b"bb"}

        communicate.return_value.stream.side_effect = stream
        for lang, phrase, locale in [("en", "Tokyo", "en-US"), ("ja", "東京", "ja-JP"),
                                      ("zh-CN", "东京", "zh-CN")]:
            data = asyncio.run(speech.synthesize(phrase, lang, "http://localhost:10808"))
            self.assertEqual(data, b"aabb")
            self.assertEqual(communicate.call_args.args[0], phrase)
            self.assertTrue(communicate.call_args.args[1].startswith(locale))
            self.assertEqual(communicate.call_args.kwargs["proxy"], "http://localhost:10808")

    def test_replay_and_reset(self):
        player = speech.Speaker(Mock())
        player.run = Mock()
        player.toggle(1, "ja", "今日")
        request = Mock()
        mp3 = GLib.Bytes.new(b"sound")
        request.communicate_finish.return_value = True, mp3, None
        player.process = request
        player.finished(request, None, ("ja", "今日"))
        self.assertEqual(player.run.call_args.args, (speech.PLAYER, mp3, None))
        player.stop()
        player.toggle(1, "ja", "今日")
        self.assertEqual(player.run.call_args.args, (speech.PLAYER, mp3, None))
        player.reset()
        self.assertEqual(player.cache, {})
        self.assertIsNone(player.active)

    def test_stop_and_ignore_late_audio(self):
        player = speech.Speaker(Mock())
        player.run = Mock()
        player.toggle(2, "en", "library")
        job = player.process = Mock()
        job.communicate_finish.return_value = True, GLib.Bytes.new(b"audio"), None
        player.toggle(2, "en", "library")
        job.force_exit.assert_called_once()
        player.finished(job, None, ("en", "library"))
        self.assertIsNone(player.active)
        self.assertEqual(player.cache, {})
        player.run.assert_called_once()
