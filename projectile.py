"""마법사의 느린 구체 및 플레이어 원소 투사체(불 화염탄·얼음 관통창)."""

from dataclasses import dataclass, field
from geometry import Vec


@dataclass
class Projectile:
    pos: Vec
    velocity: Vec
    lifetime: float = 3.2
    radius: float = 9
    kind: str = "mage"
    pierce: bool = False
    hit_ids: set = field(default_factory=set)

    def update(self, dt, arena):
        self.pos = self.pos + self.velocity * dt
        self.lifetime -= dt
        return self.lifetime > 0 and arena.valid(self.pos, self.radius)
