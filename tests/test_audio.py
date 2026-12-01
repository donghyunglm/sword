import tempfile
import unittest
import wave
from pathlib import Path
from audio import Audio, BGM_NAMES, _synth_bgm


class FakeTrack:
    def __init__(self, name):
        self.name = name
        self.playing = False

    def repeat_play(self):
        self.playing = True

    def stop(self):
        self.playing = False


class AudioTests(unittest.TestCase):
    def test_choose_bgm_routes_each_biome_boss_and_chapter_distinctly(self):
        a = Audio(None, enabled=False)
        self.assertEqual(a.choose_bgm("hub"), "bgm_hub")
        self.assertEqual(a.choose_bgm("play", has_boss=False, theme="forest"), "bgm_forest")
        self.assertEqual(a.choose_bgm("play", has_boss=False, theme="fortress"), "bgm_fortress")
        self.assertEqual(a.choose_bgm("play", has_boss=False, theme="frozen"), "bgm_frozen")
        self.assertEqual(a.choose_bgm("play", has_boss=False, theme="sanctuary"), "bgm_sanctuary")
        self.assertEqual(a.choose_bgm("play", has_boss=True, theme="fortress", boss_kind="fire_guardian"), "bgm_boss")
        self.assertEqual(a.choose_bgm("play", has_boss=True, theme="sanctuary", boss_kind="final_dragon"), "bgm_dragon")
        self.assertEqual(a.choose_bgm("chapter", cutscene_kind="chapter_2"), "bgm_fortress")
        self.assertEqual(a.choose_bgm("chapter", cutscene_kind="chapter_3"), "bgm_frozen")
        self.assertEqual(a.choose_bgm("chapter", cutscene_kind="chapter_4"), "bgm_sanctuary")

    def test_sync_bgm_switches_cleanly_between_biomes(self):
        a = Audio(None, enabled=False)
        a.enabled = True
        a.music = {name: FakeTrack(name) for name in BGM_NAMES}
        a.sync_bgm("play", has_boss=False, theme="forest")
        self.assertEqual(a.current_bgm, "bgm_forest")
        self.assertTrue(a.music["bgm_forest"].playing)
        a.sync_bgm("play", has_boss=False, theme="frozen")
        self.assertEqual(a.current_bgm, "bgm_frozen")
        self.assertFalse(a.music["bgm_forest"].playing)
        self.assertTrue(a.music["bgm_frozen"].playing)
        a.sync_bgm("play", has_boss=True, theme="sanctuary", boss_kind="final_dragon")
        self.assertEqual(a.current_bgm, "bgm_dragon")
        self.assertFalse(a.music["bgm_frozen"].playing)
        self.assertTrue(a.music["bgm_dragon"].playing)

    def test_all_seven_biome_bgms_synthesize_distinct_valid_wavs(self):
        with tempfile.TemporaryDirectory() as tmp:
            signatures = set()
            for name in BGM_NAMES:
                out = Path(tmp) / f"{name}.wav"
                _synth_bgm(out, name)
                self.assertTrue(out.exists())
                with wave.open(str(out), "rb") as w:
                    self.assertEqual(w.getnchannels(), 1)
                    self.assertEqual(w.getframerate(), 22050)
                    frames = w.getnframes()
                    self.assertGreater(frames, 40000)
                    sample_slice = w.readframes(4000)
                signatures.add((frames, sample_slice[:256]))
            # All 7 tracks must be genuinely distinct audio waveforms
            self.assertEqual(len(signatures), len(BGM_NAMES))


if __name__ == "__main__":
    unittest.main()
