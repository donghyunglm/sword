"""외부 오디오 우선 로더 + 합성 BGM/효과음 폴백.

assets/sounds/ 폴더에 외부 오디오 파일(.ogg/.mp3/.wav)을 넣으면 자동으로 우선 재생하고,
없는 항목은 .cache/sounds/v2/에 합성 WAV를 생성해 사용한다.
"""

from array import array
import math
from pathlib import Path
import random
import wave

ROOT = Path(__file__).resolve().parent
EXTERNAL_DIR = ROOT / "assets" / "sounds"
CACHE_DIR = ROOT / ".cache" / "sounds" / "v2"

BGM_NAMES = ("bgm_hub", "bgm_battle", "bgm_boss")
CHAIN_NOTES = (523.25, 587.33, 659.25, 783.99, 1046.50)

# (시작 주파수, 끝 주파수, 길이(초), 노이즈 비율, 배음 강도)
SFX_SPECS = {
    "dash": (580, 210, 0.09, 0.35, 0.2),
    "slash": (920, 220, 0.11, 0.45, 0.25),
    "combo_finish": (1180, 180, 0.18, 0.5, 0.45),
    "burst_slash": (1620, 140, 0.36, 0.55, 0.6),
    "parry_success": (1320, 1980, 0.22, 0.15, 0.5),
    "parry_ready": (680, 1040, 0.06, 0.1, 0.2),
    "shield_break": (1240, 150, 0.26, 0.4, 0.45),
    "shield_hit": (980, 620, 0.08, 0.2, 0.3),
    "backstab": (880, 110, 0.19, 0.3, 0.45),
    "rear_break": (1100, 1560, 0.18, 0.25, 0.45),
    "boar_stun": (220, 72, 0.24, 0.35, 0.4),
    "forge_hit": (1950, 520, 0.09, 0.2, 0.5),
    "chest_open": (260, 520, 0.14, 0.15, 0.25),
    "pickup": (740, 1380, 0.13, 0.05, 0.3),
    "element_fire": (420, 140, 0.14, 0.55, 0.2),
    "fire_blast": (260, 68, 0.19, 0.6, 0.35),
    "melt_burst": (640, 1320, 0.24, 0.35, 0.5),
    "element_ice": (1480, 920, 0.13, 0.2, 0.4),
    "gate_melt": (360, 740, 0.28, 0.35, 0.25),
    "production": (160, 360, 0.16, 0.1, 0.25),
    "beacon_hit": (210, 90, 0.14, 0.2, 0.25),
    "frost": (980, 540, 0.13, 0.2, 0.35),
    "weapon_switch": (480, 820, 0.11, 0.05, 0.25),
    "hit": (280, 95, 0.075, 0.35, 0.25),
    "kill": (360, 720, 0.13, 0.25, 0.35),
    "hurt": (145, 58, 0.19, 0.3, 0.35),
    "recharge": (587, 1175, 0.18, 0.05, 0.4),
    "open": (440, 880, 0.32, 0.05, 0.35),
    "boss_impact": (125, 42, 0.26, 0.45, 0.35),
    "hazard_detonate_violet": (150, 48, 0.24, 0.5, 0.4),
    "hazard_detonate_fire": (240, 62, 0.22, 0.65, 0.35),
    "hazard_detonate_ice": (1280, 420, 0.2, 0.35, 0.5),
    "boss_phase2": (180, 520, 0.42, 0.35, 0.55),
    "boss_breath": (200, 78, 0.34, 0.6, 0.25),
    "boss_hit": (400, 110, 0.21, 0.3, 0.4),
}


def find_external(name, extensions=(".ogg", ".mp3", ".wav")):
    for ext in extensions:
        path = EXTERNAL_DIR / (name + ext)
        if path.exists():
            return path
    return None


def _write_wav(path, samples, rate):
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(samples.tobytes())


def _synth_sfx(path, start, end, length, noise=0.0, overtone=0.0):
    rate = 22050
    count = max(1, int(rate * length))
    samples = array("h")
    rng = random.Random(int(start * 13 + end * 7))
    phase = 0.0
    for i in range(count):
        t = i / count
        freq = start + (end - start) * t
        phase += math.tau * freq / rate
        env = min(1.0, i / 55.0) * ((1.0 - t) ** 1.45)
        tone = math.sin(phase) + overtone * 0.5 * math.sin(phase * 2.0)
        if noise > 0:
            tone = tone * (1.0 - noise * 0.55) + (rng.uniform(-1.0, 1.0) * noise)
        val = max(-1.0, min(1.0, tone * env))
        samples.append(int(val * 4400))
    _write_wav(path, samples, rate)


def _midi_hz(note):
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def _synth_bgm(path, kind):
    """외부 BGM이 없을 때 사용할 짧은 다크 판타지 칩튠 루프."""
    rate = 16000
    if kind == "bgm_hub":
        step = 0.28
        chords = ((57, 60, 64, 69), (53, 57, 60, 65), (55, 59, 62, 67), (52, 56, 59, 64))
        bass = (45, 41, 43, 40)
        gain, bright = 2400, 0.25
    elif kind == "bgm_boss":
        step = 0.14
        chords = ((57, 60, 64, 69), (58, 62, 65, 70), (55, 58, 62, 67), (52, 56, 59, 64))
        bass = (45, 46, 43, 40)
        gain, bright = 2800, 0.55
    else:  # bgm_battle
        step = 0.18
        chords = ((57, 60, 64, 67), (50, 53, 57, 62), (53, 57, 60, 64), (52, 56, 59, 64))
        bass = (45, 38, 41, 40)
        gain, bright = 2500, 0.38

    samples = array("h")
    step_frames = int(rate * step)
    for bar, chord in enumerate(chords):
        bass_hz = _midi_hz(bass[bar])
        pattern = (chord[0], chord[1], chord[2], chord[3], chord[2], chord[1], chord[3], chord[2])
        for beat, note in enumerate(pattern):
            mel_hz = _midi_hz(note)
            for i in range(step_frames):
                t = i / rate
                frac = i / step_frames
                m_env = min(1.0, i / 45.0) * ((1.0 - frac) ** 1.2)
                b_env = min(1.0, i / 40.0) * (0.85 if beat % 2 == 0 else 0.45)
                mel = math.sin(math.tau * mel_hz * t) + bright * 0.35 * math.sin(math.tau * mel_hz * 2 * t)
                bas = math.sin(math.tau * bass_hz * t) * 0.55
                val = max(-1.0, min(1.0, (mel * m_env * 0.65 + bas * b_env * 0.6)))
                samples.append(int(val * gain))
    _write_wav(path, samples, rate)


class Audio:
    def __init__(self, pico, enabled=True):
        self.pico = pico
        self.enabled = enabled
        self.sounds = {}
        self.music = {}
        self.current_bgm = None
        self.chain_step = 0
        if not enabled:
            return
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            for name, spec in SFX_SPECS.items():
                path = find_external(name, (".wav", ".ogg"))
                if path is None:
                    path = CACHE_DIR / (name + ".wav")
                    if not path.exists():
                        _synth_sfx(path, *spec)
                self.sounds[name] = pico.load_wav(str(path))
                self.sounds[name].set_volume(34)
            # 잔상 연쇄 타격음은 5단계 상승 음정으로 준비 (외부 chain_hit 파일이 있으면 그것을 우선 사용)
            external_chain = find_external("chain_hit", (".wav", ".ogg"))
            for i, freq in enumerate(CHAIN_NOTES):
                key = f"chain_hit_{i}"
                path = external_chain
                if path is None:
                    path = CACHE_DIR / (key + ".wav")
                    if not path.exists():
                        _synth_sfx(path, freq * 1.12, freq * 0.96, 0.07, 0.18, 0.4)
                self.sounds[key] = pico.load_wav(str(path))
                self.sounds[key].set_volume(38)
            for bgm in BGM_NAMES:
                path = find_external(bgm, (".ogg", ".mp3", ".wav"))
                if path is None:
                    path = CACHE_DIR / (bgm + ".wav")
                    if not path.exists():
                        _synth_bgm(path, bgm)
                track = pico.load_music(str(path))
                track.set_volume(26)
                self.music[bgm] = track
        except (OSError, ValueError):
            self.enabled = False

    def play(self, name):
        if not self.enabled:
            return
        if name in ("dash", "slash"):
            self.chain_step = 0
        if name == "chain_hit":
            key = f"chain_hit_{min(self.chain_step, len(CHAIN_NOTES) - 1)}"
            self.chain_step += 1
            if key in self.sounds:
                self.sounds[key].play()
            return
        if name in self.sounds:
            self.sounds[name].play()

    def sync_bgm(self, mode, has_boss=False):
        if not self.enabled or not self.music:
            return
        if mode == "chapter":
            desired = "bgm_boss"
        elif mode in ("title", "opening", "ending", "hub", "forge", "map", "select", "victory", "rush_rest", "rush_victory"):
            desired = "bgm_hub"
        elif mode == "play":
            desired = "bgm_boss" if has_boss else "bgm_battle"
        else:
            return
        if desired == self.current_bgm or desired not in self.music:
            return
        self.stop_bgm()
        self.music[desired].repeat_play()
        self.current_bgm = desired

    def stop_bgm(self):
        if self.current_bgm and self.current_bgm in self.music:
            self.music[self.current_bgm].stop()
        self.current_bgm = None

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            self.stop_bgm()
        return self.enabled
