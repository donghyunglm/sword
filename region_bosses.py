"""지역 수호자: 보스별 고유 패턴과 공통 패링 규칙을 조합한다."""
import math
from enemy import Enemy
from final_dragon import FinalDragon
from projectile import Projectile
from geometry import Vec


class BoarLord(Enemy):
    """1-3 숲의 길목 보스: 바위 충돌 시 긴 약점 창, 체력 절반 이하 2연속 돌진."""
    def __init__(self, uid, pos):
        super().__init__(uid, "boar", pos, hp=10, radius=28)
        self.max_hp = 10
        self.name = "마족화된 큰 멧돼지"
        self.chain_charge = 0
        self.wall_stunned = False

    def update(self, dt, player, arena, others=()):
        if self.state == "charge":
            self.flash = max(0, self.flash - dt)
            if self.freeze_left > 0:
                self.freeze_left = max(0, self.freeze_left - dt)
                return
            slow = 0.35 if self.slow_left > 0 else 1.0
            self.slow_left = max(0, self.slow_left - dt)
            self.pos, blocked = arena.move(self.pos, self.direction * (510 * slow * dt), self.radius, False)
            self.timer -= dt
            if blocked:
                self.state, self.timer = "recover", 1.6
                self.wall_stunned = True
                self.chain_charge = 0
                return
            if self.timer <= 0:
                if self.hp <= self.max_hp // 2 and self.chain_charge == 0:
                    delta = player.pos - self.pos
                    self.direction = delta.normalized() if delta.length() else self.direction
                    self.state, self.timer = "tell", 0.45
                    self.chain_charge = 1
                else:
                    self.state, self.timer = "recover", 0.9
                    self.wall_stunned = False
                    self.chain_charge = 0
            return
        if self.state != "recover":
            self.wall_stunned = False
        super().update(dt, player, arena, others)

    def receive_slash(self):
        damage = 2 if self.state in ("charge", "recover") else 1
        self.hp -= damage
        self.flash = 0.16
        return True


class RegionBoss(FinalDragon):
    def __init__(self, uid, pos, variant):
        super().__init__(uid, pos)
        self.sprite_key = variant
        self.name = {"fire_guardian": "불타는 지킴이", "ice_guardian": "얼음 수호수", "knight": "성문 수호기사"}[variant]
        self.hp = self.max_hp = {"fire_guardian": 18, "ice_guardian": 22, "knight": 20}[variant]
        self.shield_element = "fire" if variant == "ice_guardian" else "soul"
        self.next_element = self.shield_element
        self.elements = [self.shield_element]
        self.shots = []

    def update(self, dt, player, arena, others=()):
        previous = self.state
        super().update(dt, player, arena, others)
        if self.state == "attack" and previous != "attack":
            if self.sprite_key == "ice_guardian":
                self.attack = "fan"
                aim = player.pos - self.pos
                base = math.atan2(aim.y, aim.x) if aim.length() else -math.pi / 2
                for step in (-2, -1, 0, 1, 2):
                    theta = base + step * 0.24
                    direction = Vec(math.cos(theta), math.sin(theta))
                    self.shots.append(Projectile(self.pos + direction * (self.radius + 14), direction * 215,
                                                  radius=11, kind="frost"))
            elif self.sprite_key == "knight":
                self.attack = "wave"
                aim = player.pos - self.pos
                base = math.atan2(aim.y, aim.x) if aim.length() else -math.pi / 2
                for step in (-1, 0, 1):
                    theta = base + step * 0.18
                    direction = Vec(math.cos(theta), math.sin(theta))
                    self.shots.append(Projectile(self.pos + direction * (self.radius + 14), direction * 250,
                                                  radius=11, kind="ember"))
            else:
                self.attack = "nova"
                for i in range(8):
                    theta = i * math.tau / 8 + (self.cycles % 2) * 0.22
                    direction = Vec(math.cos(theta), math.sin(theta))
                    self.shots.append(Projectile(self.pos + direction * (self.radius + 14), direction * 175,
                                                  radius=11, kind="ember"))

    def threatens(self, pos):
        return False


class FrozenGate:
    def __init__(self, pos, arena, opened=False):
        from geometry import Rect
        self.pos, self.opened, self.arena = pos, opened, arena
        self.radius = 47
        self.wall = Rect(pos.x - 60, pos.y - 16, 120, 32)
        if not opened:
            arena.walls.append(self.wall)

    def receive(self, element):
        if self.opened or element != "fire":
            return False
        self.opened = True
        if self.wall in self.arena.walls:
            self.arena.walls.remove(self.wall)
        return True
