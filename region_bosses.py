"""지역 수호자: 보스별 고유 패턴과 공통 패링 규칙을 조합한다."""
import math
from enemy import Enemy
from final_dragon import FinalDragon
from projectile import Projectile
from geometry import Vec


class BoarLord(Enemy):
    """1-3 숲의 길목 보스: 거대 보스 체격, 바위 충돌 시 긴 약점 창·충돌 피해, 체력 절반 이하 2페이즈 분노."""
    def __init__(self, uid, pos):
        super().__init__(uid, "boar", pos, hp=10, radius=34)
        self.max_hp = 10
        self.name = "마족화된 큰 멧돼지"
        self.is_boss = True
        self.render_scale = 2.15
        self.phase = 1
        self.phase_announce = False
        self.chain_charge = 0
        self.wall_stunned = False

    def _check_phase(self):
        if self.phase == 1 and self.hp <= self.max_hp // 2:
            self.phase = 2
            self.phase_announce = True

    def update(self, dt, player, arena, others=()):
        self._check_phase()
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
                self.state, self.timer = "recover", 1.8
                self.wall_stunned = True
                self.chain_charge = 0
                if self.hp > 1:
                    self.hp -= 1
                    self.flash = 0.22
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
        self._check_phase()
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
        self.volley_count = 0
        self.chain_lunge = 0
        self.move_speed = 110.0 if variant == "knight" else 74.0

    def _attack_pool(self):
        if self.sprite_key == "fire_guardian":
            return ["lunge", "nova", "eruption"] if self.phase == 2 else ["lunge", "nova"]
        if self.sprite_key == "ice_guardian":
            return ["lunge", "fan", "pillars"] if self.phase == 2 else ["lunge", "fan"]
        return ["lunge", "wave"]

    def _fire_nova(self, offset=0.0):
        for i in range(8):
            theta = i * math.tau / 8 + offset
            direction = Vec(math.cos(theta), math.sin(theta))
            self.shots.append(Projectile(self.pos + direction * (self.radius + 14), direction * 185,
                                          radius=11, kind="ember"))

    def _fire_ice_fan(self, player, spread_offset=0.0):
        aim = player.pos - self.pos
        base = (math.atan2(aim.y, aim.x) if aim.length() else -math.pi / 2) + spread_offset
        half = 3 if self.phase == 2 else 2
        for step in range(-half, half + 1):
            theta = base + step * 0.22
            direction = Vec(math.cos(theta), math.sin(theta))
            self.shots.append(Projectile(self.pos + direction * (self.radius + 14), direction * 220,
                                          radius=11, kind="frost"))

    def _fire_knight_wave(self, player):
        aim = player.pos - self.pos
        base = math.atan2(aim.y, aim.x) if aim.length() else -math.pi / 2
        half = 2 if self.phase == 2 else 1
        for step in range(-half, half + 1):
            theta = base + step * 0.18
            direction = Vec(math.cos(theta), math.sin(theta))
            self.shots.append(Projectile(self.pos + direction * (self.radius + 14), direction * 255,
                                          radius=11, kind="knight_wave"))

    def _spawn_zone_pattern(self, player, arena, kind, count):
        b = arena.bounds
        for i in range(count):
            if i == 0:
                target = player.pos
            else:
                angle = i * math.tau / max(1, count - 1) + (self.cycles * 0.4)
                raw = player.pos + Vec(math.cos(angle) * 115, math.sin(angle) * 115)
                target = Vec(max(b.x + 55, min(b.x + b.w - 55, raw.x)),
                             max(b.y + 55, min(b.y + b.h - 55, raw.y)))
            self.spawn_hazard(target, radius=54, warn=0.72, active=0.25, kind=kind, delay=i * 0.18)

    def update(self, dt, player, arena, others=()):
        previous = self.state
        super().update(dt, player, arena, others)
        if self.state in ("stunned", "weak"):
            self.chain_lunge = 0
        if self.state == "recover" and previous == "charge":
            if self.sprite_key == "fire_guardian" and self.phase == 2:
                self._fire_nova(0.2)
            elif self.sprite_key == "knight" and self.phase == 2 and self.chain_lunge == 0:
                self.chain_lunge = 1
                self.attack = "lunge"
                self.aim_locked = False
                self.state, self.timer = "tell", 0.42
                return
            else:
                self.chain_lunge = 0
        if self.state == "attack" and previous != "attack":
            self.volley_count = 1
            if self.sprite_key == "ice_guardian":
                if self.attack == "pillars":
                    self._spawn_zone_pattern(player, arena, "ice", 4)
                    self.timer = 0.95
                else:
                    self.attack = "fan"
                    self._fire_ice_fan(player)
            elif self.sprite_key == "knight":
                self.attack = "wave"
                self._fire_knight_wave(player)
            else:
                if self.attack == "eruption":
                    self._spawn_zone_pattern(player, arena, "fire", 3)
                    self.timer = 0.9
                else:
                    self.attack = "nova"
                    self._fire_nova((self.cycles % 2) * 0.22)
        elif self.state == "attack" and self.volley_count == 1 and self.attack_elapsed >= 0.32:
            self.volley_count = 2
            if self.sprite_key == "fire_guardian" and self.attack == "nova":
                self._fire_nova((self.cycles % 2) * 0.22 + 0.39)
            elif self.sprite_key == "ice_guardian" and self.attack == "fan":
                self._fire_ice_fan(player, 0.11)
            elif self.sprite_key == "knight" and self.attack == "wave":
                self._fire_knight_wave(player)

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
