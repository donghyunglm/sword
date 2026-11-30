"""최종 마룡 및 보스 공통 기반: 능동 이동, 2페이즈 분노, 바닥 장판, 속성 방어막, 패링 반격."""
import math
import random
from late_bosses import Dragon
from geometry import Vec


class FinalDragon(Dragon):
    PARRY_WINDOW = 0.25
    STUN_TIME = 3.0

    def __init__(self, uid, pos):
        super().__init__(uid, pos)
        self.hp = self.max_hp = 36
        self.shield_element = "soul"
        self.next_element = "soul"
        self.shield_hp = 8
        self.shield_timer = 4.0
        self.elements = ["soul"]
        self.rng = random.Random()
        self.attack = "lunge"
        self.recent_attacks = []
        self.aim_locked = False
        self.phase = 1
        self.phase_announce = False
        self.hazards = []
        self.pending_hazards = []
        self.attack_elapsed = 0.0
        self.move_speed = 62.0

    def _attack_pool(self):
        return ["lunge", "breath", "meteor"]

    def _choose_attack(self):
        options = list(self._attack_pool())
        if len(self.recent_attacks) >= 2 and self.recent_attacks[-1] == self.recent_attacks[-2]:
            filtered = [a for a in options if a != self.recent_attacks[-1]]
            if filtered:
                options = filtered
        choice = self.rng.choice(options)
        self.recent_attacks.append(choice)
        if len(self.recent_attacks) > 4:
            self.recent_attacks.pop(0)
        return choice

    def spawn_hazard(self, pos, radius=54, warn=0.75, active=0.25, kind="violet", delay=0.0):
        entry = {"pos": pos, "radius": radius, "warn": warn, "max_warn": warn,
                 "active": active, "max_active": active, "kind": kind,
                 "hit": False, "detonated": False, "delay": delay}
        if delay > 0:
            self.pending_hazards.append(entry)
        else:
            self.hazards.append(entry)

    def _check_phase(self):
        if self.phase == 1 and self.hp <= self.max_hp // 2:
            self.phase = 2
            self.phase_announce = True

    def break_shield(self, parried=False):
        self.shield_hp = 0
        self.state, self.timer = ("stunned", self.STUN_TIME) if parried else ("weak", 2.0)
        self.hazard_time = self.breath_reach = 0
        self.weak_used = False
        if parried:
            self.hazards.clear()
            self.pending_hazards.clear()

    def _step_approach_move(self, dt, player, arena):
        delta = player.pos - self.pos
        dist = delta.length()
        if dist < 1:
            return
        toward = delta.normalized()
        side = Vec(-toward.y, toward.x) * (1 if self.cycles % 2 == 0 else -1)
        speed = self.move_speed * (1.35 if self.phase == 2 else 1.0)
        desired = toward if dist > 260 else (toward * -0.5 + side * 0.85) if dist < 150 else (side * 0.85 + toward * 0.35)
        self.pos, _ = arena.move(self.pos, desired.normalized() * (speed * dt), self.radius)

    def _start_meteor(self, player, arena):
        count = 6 if self.phase == 2 else 4
        b = arena.bounds
        for i in range(count):
            if i == 0:
                target = player.pos
            else:
                angle = self.rng.uniform(0, math.tau)
                r = self.rng.uniform(75, 195)
                raw = player.pos + Vec(math.cos(angle) * r, math.sin(angle) * r)
                target = Vec(max(b.x + 55, min(b.x + b.w - 55, raw.x)),
                             max(b.y + 55, min(b.y + b.h - 55, raw.y)))
            self.spawn_hazard(target, radius=56, warn=0.72, active=0.24, kind="violet", delay=i * 0.14)

    def update(self, dt, player, arena, others=()):
        self.flash = max(0, self.flash - dt)
        self._check_phase()
        # 지연 예약 장판 및 활성 장판 갱신
        still_pending = []
        for h in self.pending_hazards:
            h["delay"] -= dt
            if h["delay"] <= 0:
                self.hazards.append(h)
            else:
                still_pending.append(h)
        self.pending_hazards = still_pending
        alive_hazards = []
        for h in self.hazards:
            if h["warn"] > 0:
                h["warn"] = max(0, h["warn"] - dt)
                alive_hazards.append(h)
            elif h["active"] > 0:
                h["active"] = max(0, h["active"] - dt)
                if h["active"] > 0:
                    alive_hazards.append(h)
        self.hazards = alive_hazards

        if self.shield_hp > 0:
            self.shield_timer -= dt
            options = [e for e in self.elements if e != self.shield_element]
            if self.shield_timer <= 0.7 and self.next_element == self.shield_element and options:
                self.next_element = self.rng.choice(options)
            if self.shield_timer <= 0:
                self.shield_element = self.next_element
                self.shield_timer = 3.4 if self.phase == 2 else 4.0
        self.timer -= dt
        if self.state in ("stunned", "weak"):
            if self.timer <= 0:
                self.shield_hp, self.shield_timer = 8, (3.4 if self.phase == 2 else 4.0)
                self.state, self.timer = "recover", 0.5
            return
        if self.state == "recover":
            if self.timer <= 0:
                self.cycles += 1
                self.state, self.timer = "approach", 0.52 if self.phase == 2 else 0.65
            return
        if self.state == "approach":
            self.direction = (player.pos - self.pos).normalized()
            self._step_approach_move(dt, player, arena)
            if self.timer <= 0:
                self.attack = self._choose_attack()
                self.state, self.timer = "tell", (0.72 if self.phase == 2 else 0.85)
                self.aim_locked = False
                self.breath_reach = 0
                self.attack_elapsed = 0.0
            return
        if self.state == "tell":
            # 돌진 시작 순간의 실제 플레이어 위치를 향한다.
            aim = player.pos - self.pos
            if aim.length():
                self.direction = aim.normalized()
            if self.timer <= 0:
                self.aim_locked = True
                self.attack_elapsed = 0.0
                if self.attack == "lunge":
                    self.state, self.timer = "charge", 0.65
                elif self.attack == "meteor":
                    self.state, self.timer = "attack", (1.05 if self.phase == 2 else 0.85)
                    self._start_meteor(player, arena)
                else:
                    self.state, self.timer = "attack", (0.82 if self.phase == 2 else 0.72)
            return
        if self.state == "charge":
            speed = 535 if self.phase == 2 else 480
            self.pos, blocked = arena.move(self.pos, self.direction * (speed * dt), self.radius, False)
            if blocked or self.timer <= 0:
                self.state, self.timer = "recover", 0.65 if self.phase == 2 else 0.8
            return
        if self.state == "attack":
            self.attack_elapsed += dt
            if self.attack == "breath":
                self.breath_reach = min(440, self.breath_reach + 920 * dt)
                # 브레스 중 플레이어 방향으로 천천히 각도를 훑어 대시 회피를 유도한다.
                aim = player.pos - self.pos
                if aim.length() > 1:
                    cur = math.atan2(self.direction.y, self.direction.x)
                    tgt = math.atan2(aim.y, aim.x)
                    diff = (tgt - cur + math.pi) % math.tau - math.pi
                    turn = (0.85 if self.phase == 2 else 0.52) * dt
                    cur += max(-turn, min(turn, diff))
                    self.direction = Vec(math.cos(cur), math.sin(cur))
            if self.timer <= 0:
                self.state, self.timer = "recover", 0.65 if self.phase == 2 else 0.8

    def threatens(self, pos):
        return self.state == "attack" and self.attack == "breath" and super().threatens(pos)

    def receive_attack(self, element):
        if self.shield_hp > 0:
            if element != self.shield_element:
                return False
            self.shield_hp -= 1
            self.flash = 0.12
            if self.shield_hp <= 0:
                self.break_shield()
            return False
        if self.state not in ("weak", "stunned"):
            return False
        self.hp -= 1
        self.flash = 0.15
        self._check_phase()
        return True

    def receive_slash(self):
        return self.receive_attack("soul")
