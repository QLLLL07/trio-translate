"""Cancellable, on-demand pronunciation. Text and MP3 data travel through pipes."""

from pathlib import Path
import sys

from gi.repository import Gio, GLib

VOICES = {
    "en": "en-US-JennyNeural",
    "ja": "ja-JP-NanamiNeural",
    "zh-CN": "zh-CN-XiaoxiaoNeural",
}
PLAYER = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "error", "-f", "mp3", "pipe:0"]


async def synthesize(text, language, proxy):
    import edge_tts

    request = edge_tts.Communicate(text, VOICES[language], proxy=proxy or None,
                                   connect_timeout=8, receive_timeout=15, max_retries=1)
    return b"".join([part["data"] async for part in request.stream() if part["type"] == "audio"])


class Speaker:
    """One active request or player. Retain at most one recording per visible row."""

    def __init__(self, changed):
        self.changed = changed
        self.process = None
        self.active = None
        self.cache = {}

    def stop(self, error=None):
        if self.process is not None:
            self.process.force_exit()
            self.process = None
        if self.active is not None:
            self.active = None
            self.changed(None, "idle", error)

    def reset(self):
        self.stop()
        self.cache.clear()

    def toggle(self, row, language, text):
        same = self.active == row
        self.stop()
        if same or not text.strip():
            return
        self.active = row
        key = (language, text)
        cached = self.cache.get(row)
        if cached and cached[0] == key:
            self.play(cached[1])
        else:
            self.changed(row, "loading", None)
            cmd = [sys.executable, str(Path(__file__).resolve()), language]
            self.run(cmd, GLib.Bytes.new(text.encode()), key)

    def play(self, audio):
        self.changed(self.active, "playing", None)
        self.run(PLAYER, audio, None)

    def run(self, command, data, key):
        flags = Gio.SubprocessFlags
        try:
            self.process = Gio.Subprocess.new(command, flags.STDIN_PIPE | flags.STDOUT_PIPE |
                                              flags.STDERR_SILENCE)
            self.process.communicate_async(data, None, self.finished, key)
        except GLib.Error:
            self.stop("Couldn’t start the speech helper or audio player.")

    def finished(self, process, task, key):
        try:
            ok, audio, _ = process.communicate_finish(task)
            ok = ok and process.get_successful()
        except GLib.Error:
            ok = False
        if self.process is not process:
            return  # Cancelled, or another button has already started.
        self.process = None
        if key is None:
            self.stop(None if ok else "Couldn’t play audio. Check the audio output.")
        elif not ok or not audio.get_size():
            self.stop("Couldn’t load pronunciation. Check your connection and proxy.")
        else:
            self.cache[self.active] = (key, audio)
            self.play(audio)


if __name__ == "__main__":
    import asyncio
    from translator import settings

    # This process can be stopped immediately while the network is still busy.
    phrase = sys.stdin.buffer.read().decode("utf-8")
    if not phrase.strip():
        raise SystemExit(1)
    sys.stdout.buffer.write(asyncio.run(synthesize(phrase, sys.argv[1], settings().proxy)))
