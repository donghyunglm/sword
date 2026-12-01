from dataclasses import dataclass, field
import config as C
from geometry import Vec


@dataclass
class Player:
    pos: Vec = field(default_factory=lambda: Vec(560, 180))
    facing: Vec = field(default_factory=lambda: Vec(0, 1))
    radius: float = 14
    hp: int = C.MAX_HP
    max_hp: int = C.MAX_HP
    display_hp: float = -1.0
    invulnerable: float = 0
    dash_left: float = 0
    cooldown: float = 0
    moving: bool = False
    weapon: int = 1
    upgrades: dict = field(default_factory=lambda: dict.fromkeys(C.UPGRADES, 0))
    damage_taken: int = 0
    last_damage: int = 0
    haste_left: float = 0.0

    def __post_init__(self):
        if self.display_hp < 0:
            self.display_hp = float(self.hp)

    @property
    def speed(self):
        haste = 1.25 if self.haste_left > 0 else 1.0
        return (C.PLAYER_SPEED * (1 + self.upgrades["speed"] * 0.09)
                * getattr(self, "gear_speed_mult", 1.0)
                * haste
                * getattr(self, "environment_speed", 1))

    @property
    def slash_radius(self):
        return (C.SLASH_RADIUS + self.upgrades["range"] * 7
                + getattr(self, "gear_range_bonus", 0.0)
                + getattr(self, "weapon_range_bonus", 0.0))

    @property
    def trail_lifetime(self):
        return C.TRAIL_LIFETIME + self.upgrades["lifetime"] * 0.2

    def hurt(self, amount=15):
        if self.invulnerable > 0 or self.dash_left > 0:
            return False
        dmg = max(1, int(round(amount)))
        self.hp = max(0, self.hp - dmg)
        self.damage_taken += dmg
        self.last_damage = dmg
        self.invulnerable = 1.0
        return True

    def heal(self, amount):
        self.hp = min(self.max_hp, self.hp + int(round(amount)))
        self.display_hp = max(self.display_hp, float(self.hp))
