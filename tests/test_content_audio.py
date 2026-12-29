import sys
import types

import numpy as np
import pytest

from core import config, content, tts_stt, video_info
from ui import audio


@pytest.mark.parametrize("kind, groups", [("email", content.EMAIL_SITUATIONS), ("essay", content.ESSAY_THEMES)])
def test_ready_task_for_every_level_and_group(kind, groups):
    for level in content.LEVELS:
        for group in groups:
            task = content.ready_task(kind, level, group)
            assert task["group"] == group and task["level"] == level
            assert len(task["phrases"]) == 5 and len(task["points"]) >= 3


def test_ready_listening_is_consistent():
    for level in content.LEVELS:
        task = content.ready_task("listening", level, "")
        assert 3 <= len(task["questions"]) <= 4
        assert all(0 <= q["correct"] < len(q["options"]) == 3 for q in task["questions"])
        voices = {phrase.voice for phrase in tts_stt.dialogue_phrases(task["lines"], 0.75)}
        assert len(voices) == len({line["speaker"] for line in task["lines"]})
        assert {phrase.rate for phrase in tts_stt.dialogue_phrases(task["lines"], 0.75)} == {"-25%"}


def test_six_tutors_look_and_sound_different():
    data = config.tutors()
    tutors = [data["tutors"][tutor_id] for tutor_id in data["order"]]
    assert len(tutors) == 6 and len({tutor["name"] for tutor in tutors}) == 6
    assert [tutor["gender"] for tutor in tutors].count("female") == 3
    for tutor_id, tutor in zip(data["order"], tutors):
        assert (config.PROMPTS_DIR / f"persona_{tutor['persona']}.md").exists() and tutor["alarm"]
        assert set(tutor["voices"]) == set(content.LANGUAGES)
        assert all((config.AVATARS_DIR / tutor_id / f"{state}.png").exists() for state in ("idle", "talking", "thinking"))
        names = ("Sardor", "Madina")
        assert names[tutor["gender"] == "female"] in tutor["voices"]["uz"]  # ayol ustoz ayol ovozida gapiradi
    assert len({tutor["voices"]["de"] for tutor in tutors}) == 6
    for lang in content.LANGUAGES:  # bitta umumiy ovoz bo‘lsa ham tembr yoki balandlik farq qiladi
        phrases = [tts_stt.tutor_phrase("salom", tutor_id, lang) for tutor_id in data["order"]]
        assert len({(phrase.voice, phrase.timbre) for phrase in phrases}) == 6


def test_timbre_changes_pitch_but_not_total_time():
    phrase = tts_stt.tutor_phrase("salom", "coach_m", "uz")
    spoken_rate = 1 + int(phrase.rate.rstrip("%")) / 100
    assert phrase.timbre < 0.95 and abs(spoken_rate * phrase.timbre - 1.15) < 0.02  # coach 15% tez gapiradi
    wave = np.sin(2 * np.pi * 200 * np.arange(44_100) / 44_100).astype(np.float32)
    deeper = audio.change_timbre(wave, 0.8)
    crossings = np.count_nonzero(np.diff(np.signbit(deeper))) / 2 / (deeper.size / 44_100)
    assert abs(crossings - 160) < 2


@pytest.mark.parametrize("raw", [
    "https://www.youtube.com/watch?v=abcdefghijk&t=10s", "youtu.be/abcdefghijk?si=1", "https://m.youtube.com/shorts/abcdefghijk"])
def test_youtube_links(raw):
    assert video_info.normalize_url(raw) == "https://www.youtube.com/watch?v=abcdefghijk"


@pytest.mark.parametrize("raw", ["", "https://example.com/watch?v=abcdefghijk", "https://youtube.com/", "javascript:alert(1)"])
def test_bad_links(raw):
    with pytest.raises(ValueError):
        video_info.normalize_url(raw)


class FakeStream:
    """16 kHz rad etiladigan, 48 kHz ishlaydigan mikrofon."""
    sound = np.sin(np.linspace(0, 2000, 48_000, dtype=np.float32)) * 0.3

    def __init__(self, samplerate, callback, **_options):
        if samplerate == 16_000:
            raise RuntimeError("16 kHz qo‘llanmaydi")
        self.callback = callback

    def start(self):
        self.callback(self.sound.reshape(-1, 1), len(self.sound), None, None)

    def stop(self):
        self.stopped = True

    def close(self):
        self.closed = True


def fake_sounddevice(monkeypatch, stream):
    module = types.SimpleNamespace(InputStream=stream, query_devices=lambda *_args: {"default_samplerate": 48_000.0})
    monkeypatch.setitem(sys.modules, "sounddevice", module)


def test_recorder_falls_back_to_native_rate(monkeypatch):
    fake_sounddevice(monkeypatch, FakeStream)
    recorder = audio.Recorder()
    recorder.start()
    wav = recorder.stop()
    assert wav[:4] == b"RIFF" and abs(len(wav) - 44 - 32_000) < 10  # 1 soniya, 16 kHz, 16 bit


def test_recorder_reports_silence(monkeypatch):
    silent = type("Silent", (FakeStream,), {"sound": np.zeros(48_000, dtype=np.float32)})
    fake_sounddevice(monkeypatch, silent)
    recorder = audio.Recorder()
    recorder.start()
    with pytest.raises(tts_stt.AudioError, match="eshitilmadi"):
        recorder.stop()


def test_sound_device_is_opened_before_play_is_called(monkeypatch):
    player, opened = audio.Player(), []
    monkeypatch.setattr(player, "open", lambda: opened.append("ochildi"))
    monkeypatch.setattr(audio, "synthesize_parts", lambda phrases: [phrase.text.encode() for phrase in phrases])
    assert player.prepare([tts_stt.Phrase("Guten ", "x"), tts_stt.Phrase("Tag", "x")]) == b"Guten Tag"
    assert opened == ["ochildi"]
