"""외부 오디오 우선 로더 + 맵·보스 테마별 멀티 악기 합성 BGM/효과음 폴백.

assets/sounds/ 폴더에 외부 오디오 파일(.ogg/.mp3/.wav)을 넣으면 자동으로 우선 재생하고,
없는 항목은 .cache/sounds/v3/에 맵 특성에 맞춘 합성 WAV를 생성해 사용한다.
"""

from array import array
import math
from pathlib import Path
import random
import wave

ROOT = Path(__file__).resolve().parent
EXTERNAL_DIR = ROOT / "assets" / "sounds"
CACHE_DIR = ROOT / ".cache" / "sounds" / "v4"

BGM_NAMES = (
    "bgm_hub",
    "bgm_forest",
    "bgm_fortress",
    "bgm_frozen",
    "bgm_sanctuary",
    "bgm_boss",
    "bgm_dragon",
)
THEME_TO_BGM = {
    "forest": "bgm_forest",
    "fortress": "bgm_fortress",
    "frozen": "bgm_frozen",
    "sanctuary": "bgm_sanctuary",
}
CHAIN_NOTES = (523.25, 587.33, 659.25, 783.99, 1046.50)

# (시작 주파수, 끝 주파수, 길이(초), 노이즈 비율, 배음 강도)
SFX_SPECS = {
    "dash": (580, 210, 0.09, 0.35, 0.2),
    "slash": (920, 220, 0.11, 0.45, 0.25),
    "combo_finish": (1180, 180, 0.18, 0.5, 0.45),
    "burst_slash": (1620, 140, 0.36, 0.55, 0.6),
    "burst": (1440, 220, 0.32, 0.45, 0.55),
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


def _tri(phase):
    return (2.0 / math.pi) * math.asin(math.sin(phase))


def _saw_soft(phase):
    return math.sin(phase) + 0.45 * math.sin(phase * 2.0) + 0.22 * math.sin(phase * 3.0)


def _organ(phase):
    return (0.55 * math.sin(phase) + 0.32 * math.sin(phase * 2.0)
            + 0.20 * math.sin(phase * 3.0) + 0.14 * math.sin(phase * 4.0)
            + 0.18 * math.sin(phase * 0.5))


def _crystal_bell(t, hz):
    # FM 크리스탈 차임(혹한의 땅 얼음 종소리)
    mod = math.sin(math.tau * hz * 2.756 * t) * 1.4 * math.exp(-t * 4.8)
    return math.sin(math.tau * hz * t + mod) * 0.72 + 0.28 * math.sin(math.tau * hz * 2.0 * t)


def _synth_bgm(path, kind):
    """맵·보스 특성에 맞춰 악기·조성·리듬·환경음이 완전히 다른 루프 WAV를 합성한다."""
    rate = 22050
    specs = {
        # 거점: 따뜻한 하프·류트 + 깊은 첼로 + 은은한 모닥불
        "bgm_hub": dict(
            step=0.32, gain=2800, inst="harp", amb="hearth", drum="none",
            chords=((57, 60, 64, 69), (53, 57, 60, 65), (55, 59, 62, 67), (52, 56, 59, 64)),
            bass=(45, 41, 43, 40),
            mel=((0, 2, 3, 2, 1, 2, 0, -1), (0, 2, 3, 2, 1, 0, 2, -1)),
        ),
        # 1지역 마족화된 숲: 신비로운 D Dorian 플루트 + 우드 퍼커션 + 숲 바람
        "bgm_forest": dict(
            step=0.23, gain=2700, inst="flute", amb="wind", drum="wood",
            chords=((62, 65, 69, 72), (60, 64, 67, 71), (58, 62, 65, 69), (60, 64, 69, 72)),
            bass=(50, 48, 46, 45),
            mel=((0, 1, 2, 3, 2, 1, 0, 2), (3, 2, 1, 0, 1, 2, 3, 1)),
        ),
        # 2지역 불타는 요새: 8마디 다크 공성전 (저음 첼로·호른 + 현악 리드 + 타이코 전쟁북 + 부드러운 화염 웅웅거림)
        "bgm_fortress": dict(
            step=0.19, gain=3000, inst="siege", amb="fire", drum="taiko",
            chords=(
                (62, 65, 69, 74), (62, 65, 70, 74), (64, 67, 72, 76), (61, 64, 69, 73),
                (65, 69, 74, 77), (67, 70, 74, 79), (65, 70, 74, 77), (64, 69, 73, 76),
            ),
            bass=(38, 34, 36, 33, 38, 31, 34, 33),
            mel=((0, 2, -1, 3, 2, 1, 2, -1), (3, 2, 1, -1, 2, 1, 0, -1)),
        ),
        # 3지역 혹한의 땅: 투명한 얼음 크리스탈 벨 + 차가운 패드 + 눈보라 바람
        "bgm_frozen": dict(
            step=0.26, gain=2750, inst="bell", amb="blizzard", drum="frost",
            chords=((66, 69, 73, 78), (62, 66, 69, 74), (64, 68, 71, 76), (61, 65, 68, 73)),
            bass=(42, 38, 40, 37),
            mel=((3, 2, 1, 0, 2, 3, 1, -1), (3, 1, 2, 0, 3, 2, 0, -1)),
        ),
        # 4지역 용의 성: 웅장한 C Harmonic Minor 파이프 오르간 + 팀파니
        "bgm_sanctuary": dict(
            step=0.21, gain=3000, inst="organ", amb="storm", drum="timpani",
            chords=((60, 63, 67, 72), (56, 60, 63, 68), (58, 62, 65, 70), (55, 59, 62, 67)),
            bass=(36, 32, 34, 31),
            mel=((0, 2, 3, 2, 1, 3, 2, 0), (3, 2, 1, 0, 2, 1, 3, 2)),
        ),
        # 지역 보스전 & 보스 러시: 148 BPM 질주형 스트링·신스 + 더블 킥
        "bgm_boss": dict(
            step=0.145, gain=3200, inst="lead", amb="none", drum="boss",
            chords=((62, 65, 69, 74), (63, 67, 70, 75), (60, 63, 67, 72), (57, 61, 64, 69)),
            bass=(38, 39, 36, 33),
            mel=((0, 2, 3, 2, 1, 2, 3, 1), (3, 2, 3, 1, 2, 0, 1, 2)),
        ),
        # 4-4 최종 마룡전: 고딕 오르간 + 포효 브라스 + 초고속 드럼 클라이맥스
        "bgm_dragon": dict(
            step=0.13, gain=3350, inst="dragon", amb="storm", drum="dragon",
            chords=((60, 63, 67, 72), (61, 65, 68, 73), (58, 62, 65, 70), (55, 59, 62, 67)),
            bass=(36, 37, 34, 31),
            mel=((0, 3, 2, 3, 1, 3, 2, 1), (3, 2, 1, 3, 2, 0, 2, 3)),
        ),
    }
    cfg = specs.get(kind, specs["bgm_forest"])
    step_frames = int(rate * cfg["step"])
    total_steps = len(cfg["chords"]) * 8
    total_frames = total_steps * step_frames
    buf = [0.0] * total_frames
    rng = random.Random(sum(ord(c) * (idx + 1) for idx, c in enumerate(kind)))

    # 1) 환경음(앰비언스) 레이어: 맵마다 체감되는 공기감을 부드럽게 깐다.
    amb = cfg["amb"]
    lp = 0.0
    lp2 = 0.0
    for n in range(total_frames):
        t = n / rate
        white = rng.uniform(-1.0, 1.0)
        if amb == "wind":
            lp += 0.035 * (white - lp)
            swirl = 0.55 + 0.45 * math.sin(math.tau * 0.25 * t)
            buf[n] += lp * 0.14 * swirl
        elif amb == "blizzard":
            lp += 0.09 * (white - lp)
            howl = math.sin(math.tau * (340 + 75 * math.sin(math.tau * 0.32 * t)) * t) * 0.04
            gust = 0.55 + 0.45 * math.sin(math.tau * 0.42 * t)
            buf[n] += (lp * 0.22 + howl) * gust
        elif amb == "fire":
            lp += 0.028 * (white - lp)
            lp2 += 0.012 * (lp - lp2)
            swell = 0.7 + 0.3 * math.sin(math.tau * 0.38 * t)
            buf[n] += lp2 * 0.24 * swell
        elif amb == "hearth":
            lp += 0.022 * (white - lp)
            lp2 += 0.01 * (lp - lp2)
            buf[n] += lp2 * 0.14
        elif amb == "storm":
            lp += 0.02 * (white - lp)
            lp2 += 0.008 * (lp - lp2)
            buf[n] += lp2 * 0.28

    # 2) 멜로디 · 화음 패드 · 베이스 · 리듬 타악기
    inst = cfg["inst"]
    drum = cfg["drum"]
    for bar, chord in enumerate(cfg["chords"]):
        bass_hz = _midi_hz(cfg["bass"][bar])
        pad_hzs = (_midi_hz(chord[0] - 12), _midi_hz(chord[1] - 12), _midi_hz(chord[2] - 12))
        pat = cfg["mel"][bar % len(cfg["mel"])]
        for beat in range(8):
            idx_note = pat[beat]
            mel_hz = _midi_hz(chord[idx_note]) if idx_note >= 0 else 0.0
            base_offset = (bar * 8 + beat) * step_frames
            for i in range(step_frames):
                t = i / rate
                frac = i / step_frames
                g_t = (base_offset + i) / rate
                val = 0.0

                # 패드 / 베이스
                if inst == "harp":
                    b_env = math.exp(-t * 2.2) * (0.9 if beat % 4 == 0 else 0.35)
                    val += _tri(math.tau * bass_hz * g_t) * 0.42 * b_env
                    val += 0.14 * math.sin(math.tau * pad_hzs[0] * g_t)
                elif inst == "flute":
                    b_env = min(1.0, i / 80.0) * (0.65 if beat % 2 == 0 else 0.35)
                    val += _tri(math.tau * bass_hz * g_t) * 0.34 * b_env
                    val += 0.11 * (math.sin(math.tau * pad_hzs[0] * g_t) + math.sin(math.tau * pad_hzs[2] * g_t))
                elif inst == "siege":
                    # 따뜻한 저음 첼로·호른 화음 + 묵직한 행진 베이스
                    cello = (0.55 * math.sin(math.tau * pad_hzs[0] * g_t)
                             + 0.30 * _tri(math.tau * pad_hzs[1] * g_t)
                             + 0.22 * math.sin(math.tau * pad_hzs[2] * g_t)) * 0.24
                    b_env = min(1.0, i / 50.0) * (0.9 if beat in (0, 3, 4, 6) else 0.42)
                    bass_wave = 0.65 * math.sin(math.tau * bass_hz * g_t) + 0.35 * _tri(math.tau * bass_hz * 2 * g_t)
                    val += cello + bass_wave * 0.42 * b_env
                elif inst == "bell":
                    pad = (math.sin(math.tau * pad_hzs[0] * g_t)
                           + 0.7 * math.sin(math.tau * pad_hzs[1] * g_t)
                           + 0.6 * math.sin(math.tau * pad_hzs[2] * g_t)) * 0.14
                    val += pad + math.sin(math.tau * bass_hz * g_t) * 0.28 * math.exp(-frac * 1.4)
                elif inst in ("organ", "dragon"):
                    org_pad = (_organ(math.tau * pad_hzs[0] * g_t)
                               + 0.75 * _organ(math.tau * pad_hzs[1] * g_t)
                               + 0.75 * _organ(math.tau * pad_hzs[2] * g_t)) * 0.16
                    b_env = 0.85 if beat % 2 == 0 else 0.55
                    val += org_pad + _organ(math.tau * bass_hz * g_t) * 0.32 * b_env
                else:  # boss lead
                    b_env = min(1.0, i / 30.0) * (0.95 if beat % 2 == 0 else 0.6)
                    val += math.tanh(_saw_soft(math.tau * bass_hz * g_t) * 1.2) * 0.38 * b_env

                # 주선율 악기
                if mel_hz > 0:
                    if inst == "harp":
                        env = min(1.0, i / 35.0) * math.exp(-t * 5.2)
                        val += (_tri(math.tau * mel_hz * g_t) + 0.25 * math.sin(math.tau * mel_hz * 2 * g_t)) * 0.52 * env
                    elif inst == "flute":
                        vib = 1.0 + 0.008 * math.sin(math.tau * 5.5 * g_t)
                        env = min(1.0, i / 280.0) * ((1.0 - frac) ** 0.75)
                        val += (math.sin(math.tau * mel_hz * vib * t) + 0.18 * math.sin(math.tau * mel_hz * 2 * t)) * 0.44 * env
                    elif inst == "siege":
                        # 맑고 강렬한 스틸 현악 플럭 리드 + 약한 비브라토
                        env = min(1.0, i / 40.0) * math.exp(-t * 3.8)
                        vib = 1.0 + 0.004 * math.sin(math.tau * 5.0 * g_t)
                        lead_w = (0.58 * _tri(math.tau * mel_hz * vib * g_t)
                                  + 0.28 * math.sin(math.tau * mel_hz * 2.0 * g_t)
                                  + 0.14 * math.sin(math.tau * mel_hz * 3.0 * g_t) * math.exp(-t * 8.0))
                        val += lead_w * 0.48 * env
                    elif inst == "bell":
                        env = min(1.0, i / 25.0) * math.exp(-t * 4.4)
                        val += _crystal_bell(t, mel_hz) * 0.50 * env
                    elif inst == "organ":
                        env = min(1.0, i / 120.0) * ((1.0 - frac * 0.55))
                        val += _organ(math.tau * mel_hz * g_t) * 0.38 * env
                    elif inst == "dragon":
                        env = min(1.0, i / 45.0) * ((1.0 - frac) ** 0.65)
                        val += (0.55 * _organ(math.tau * mel_hz * g_t)
                                + 0.45 * math.tanh(_saw_soft(math.tau * mel_hz * 2.0 * g_t))) * 0.42 * env
                    else:  # boss lead
                        env = min(1.0, i / 40.0) * ((1.0 - frac) ** 0.85)
                        val += _saw_soft(math.tau * mel_hz * g_t) * 0.38 * env

                # 리듬 타악기
                if drum == "wood" and beat in (0, 3, 6):
                    if t < 0.045:
                        val += math.sin(math.tau * (420 - 180 * (t / 0.045)) * t) * math.exp(-t * 65) * 0.32
                elif drum == "frost" and beat in (0, 4):
                    if t < 0.06:
                        val += math.sin(math.tau * 2640 * t) * math.exp(-t * 50) * 0.14
                elif drum == "timpani" and beat in (0, 4, 6):
                    if t < 0.16:
                        val += math.sin(math.tau * (98 - 32 * (t / 0.16)) * t) * math.exp(-t * 18) * 0.48
                elif drum == "taiko":
                    # 묵직한 타이코 전쟁북 + 따뜻한 톰(날카로운 금속 핑 제거)
                    if beat in (0, 3, 4) and t < 0.14:
                        val += math.sin(math.tau * (104 - 58 * (t / 0.14)) * t) * math.exp(-t * 22) * 0.56
                    if beat in (2, 6) and t < 0.10:
                        val += math.sin(math.tau * (172 - 74 * (t / 0.10)) * t) * math.exp(-t * 30) * 0.36
                    if bar % 4 == 3 and beat == 7 and t < 0.08:
                        val += math.sin(math.tau * (195 - 75 * (t / 0.08)) * t) * math.exp(-t * 34) * 0.34
                elif drum in ("boss", "dragon"):
                    kick_beats = (0, 2, 4, 6) if drum == "dragon" else (0, 3, 4)
                    if beat in kick_beats and t < 0.095:
                        val += math.sin(math.tau * (135 - 80 * (t / 0.095)) * t) * math.exp(-t * 32) * 0.55
                    if beat in (2, 6) and t < 0.07:
                        val += rng.uniform(-1.0, 1.0) * math.exp(-t * 42) * 0.32
                    elif beat % 2 == 1 and t < 0.025:
                        val += rng.uniform(-1.0, 1.0) * math.exp(-t * 90) * 0.12

                buf[base_offset + i] += val

    # 3) 루프 이음새 팝 잡음 방지용 120ms 크로스페이드
    xfade = min(int(rate * 0.12), total_frames // 8)
    for i in range(xfade):
        w = i / xfade
        buf[i] = buf[i] * w + buf[total_frames - xfade + i] * (1.0 - w)

    samples = array("h")
    gain = cfg["gain"]
    for v in buf:
        clamped = max(-1.0, min(1.0, v))
        samples.append(int(clamped * gain))
    _write_wav(path, samples, rate)


class Audio:
    def __init__(self, pico, enabled=True):
        self.pico = pico
        self.enabled = enabled
        self.volume = 0.75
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
                track.set_volume(28)
                self.music[bgm] = track
            self._apply_volume()
        except (OSError, ValueError):
            self.enabled = False

    def _apply_volume(self):
        v = max(0.0, min(1.0, self.volume))
        sfx_v = int(round(46 * v))
        chain_v = int(round(50 * v))
        bgm_v = int(round(38 * v))
        for key, snd in self.sounds.items():
            try:
                snd.set_volume(chain_v if key.startswith("chain_hit_") else sfx_v)
            except Exception:
                pass
        for track in self.music.values():
            try:
                track.set_volume(bgm_v)
            except Exception:
                pass

    def adjust_volume(self, delta):
        self.volume = round(max(0.0, min(1.0, self.volume + delta)), 2)
        if self.volume > 0 and not self.enabled:
            self.enabled = True
        self._apply_volume()
        return self.volume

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

    def choose_bgm(self, mode, has_boss=False, theme=None, boss_kind=None, cutscene_kind=None):
        if mode == "chapter":
            chapter_map = {"chapter_2": "bgm_fortress", "chapter_3": "bgm_frozen", "chapter_4": "bgm_sanctuary"}
            return chapter_map.get(cutscene_kind, "bgm_boss")
        if mode in ("title", "opening", "ending", "hub", "forge", "map", "select", "victory", "rush_rest", "rush_victory"):
            return "bgm_hub"
        if mode == "play":
            if has_boss:
                return "bgm_dragon" if boss_kind == "final_dragon" else "bgm_boss"
            return THEME_TO_BGM.get(theme, "bgm_forest")
        return None

    def sync_bgm(self, mode, has_boss=False, theme=None, boss_kind=None, cutscene_kind=None):
        if not self.enabled or not self.music:
            return
        desired = self.choose_bgm(mode, has_boss, theme, boss_kind, cutscene_kind)
        if not desired or desired == self.current_bgm or desired not in self.music:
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
