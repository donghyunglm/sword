"""프로토타입용 짧은 합성 효과음. 오디오 장치가 없으면 조용히 비활성화."""

from array import array
import math
from pathlib import Path
import wave


class Audio:
    def __init__(self, pico, enabled=True):
        self.enabled = enabled
        self.sounds = {}
        directory = Path(__file__).resolve().parent / ".cache" / "sounds"
        tones = {"dash": (520, 220, 0.08), "slash": (850, 190, 0.10),
                 "parry_success": (1600, 700, 0.18), "parry_ready": (680, 1000, 0.06),
                 "shield_break": (1200, 140, 0.24), "shield_hit": (1000, 650, 0.07),
                 "backstab": (900, 90, 0.16),
                 "forge_hit": (1800, 450, 0.08),
                 "chest_open": (180, 360, 0.13), "pickup": (700, 1300, 0.12),
                 "chain_hit": (720, 420, 0.055),
                 "production": (160, 360, 0.16),
                 "beacon_hit": (210, 90, 0.14),
                 "frost": (820, 470, 0.12), "weapon_switch": (460, 780, 0.12),
                 "hit": (240, 80, 0.07), "hurt": (130, 60, 0.18),
                 "recharge": (540, 1100, 0.16), "open": (440, 880, 0.35),
                 "boss_impact": (110, 42, 0.24), "boss_breath": (180, 80, 0.32),
                 "boss_hit": (360, 95, 0.2)}
        if not enabled:
            return
        try:
            directory.mkdir(parents=True, exist_ok=True)
            for name, (start, end, length) in tones.items():
                path = directory / (name + ".wav")
                if not path.exists():
                    samples = array("h")
                    phase, rate = 0.0, 22050
                    count = int(rate * length)
                    for i in range(count):
                        phase += math.tau * (start + (end - start) * i / count) / rate
                        envelope = min(1, i / 70) * (1 - i / count) ** 1.5
                        samples.append(int(math.sin(phase) * 4200 * envelope))
                    with wave.open(str(path), "wb") as wav:
                        wav.setnchannels(1)
                        wav.setsampwidth(2)
                        wav.setframerate(rate)
                        wav.writeframes(samples.tobytes())
                self.sounds[name] = pico.load_wav(str(path))
                self.sounds[name].set_volume(32)
        except (OSError, ValueError):
            self.enabled = False

    def play(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()
