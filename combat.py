"""순수 게임 로직: pico2d 없이 단위 테스트할 수 있다."""

import config as C
from geometry import Arena, Vec, path_hits
from player import Player
from afterimage import Trail, Slash
from enemy import Enemy
from device import Device
from projectile import Projectile
from types import SimpleNamespace
from element_skill import ElementSkill
from final_dragon import FinalDragon


class Combat:
    def __init__(self, arena=None, player=None, dual_mode=False, purification=True, seal_break=False,
                 auto_echo=False):
        self.arena = arena or Arena()
        self.player = player or Player()
        self.trail = None
        self.dual_mode = dual_mode
        self.auto_echo = auto_echo
        self.auto_echo_timer = None
        self.purification = purification
        self.seal_break = seal_break
        self.echo_pos = None
        self.echo_remaining = 0.0
        self.slashes = []
        self.enemies = []
        self.devices = []
        self.projectiles = []
        self.events = []
        self.elapsed = 0.0
        self.kills = 0
        self.max_hits = 0
        self.prism = False
        self.last_hits = 0
        self.uid = 0
        self.defend_pos = None
        self.element = None
        self.element_skill = ElementSkill()
        self.aim_target = None
        self.movement_facing = False
        self.action_lock = 0.0
        self.dash_direction = None
        self.arrows = None  # 기존 전투 테스트는 무제한, 새 모험은 화살 수량을 설정한다.
        self.shot_targets = []
        self.magic_damage = 20
        self.parry_left = self.parry_cooldown = 0.0
        self.parry_count = 0
        self.combo_step = 0
        self.combo_timer = 0.0
        self.burst_gauge = 0.0
        self.burst_gain_mult = 1.0
        self.fire_cd_bonus = 0.0
        self.weapon_levels = {"1": 0, "2": 0, "3": 0}
        self.active_seal = None
        self.biome_theme = "forest"
        self.burst_lines = []
        self.burst_ghosts = []
        self.counter_left = 0.0
        self.counter_charges = 0
        self.counter_element = None
        self.backstab_ready = False

    def gain_burst(self, amount):
        self.burst_gauge = min(100.0, self.burst_gauge + amount * self.burst_gain_mult)

    @property
    def counter_active(self):
        return self.counter_left > 0 and self.counter_charges > 0

    def aim_at(self, target):
        """조준은 물리 업데이트를 기다리지 않고 입력 즉시 반영한다."""
        self.aim_target = target
        offset = target - self.player.pos
        if offset.length() and not self.movement_facing:
            self.player.facing = offset.normalized()

    @property
    def skill_element(self):
        if self.counter_active:
            return self.counter_element
        return self.element

    def parry(self):
        if (not any(isinstance(e, FinalDragon) for e in self.enemies) or self.player.hp <= 0
                or self.player.dash_left or self.parry_cooldown > 0 or self.action_lock > 0):
            return False
        bonus = 0.08 if self.active_seal == "parry" else 0.0
        self.parry_left, self.parry_cooldown = FinalDragon.PARRY_WINDOW + bonus, 0.75
        self.events.append(("parry_ready", self.player.pos))
        return True

    def hit_enemy(self, enemy, element, origin, direct=False):
        if not isinstance(enemy, FinalDragon):
            if enemy.kind == "bulwark":
                offset = (origin - enemy.pos).normalized()
                dot = offset.x * enemy.direction.x + offset.y * enemy.direction.y
                guarding = enemy.state == "chase" and enemy.freeze_left <= 0
                if guarding and dot > 0.22 and self.player.weapon != 3 and element not in ("fire", "ice"):
                    enemy.flash = 0.12
                    self.events.append(("shield_hit", enemy.pos))
                    return False
                if dot < -0.25 or self.player.weapon == 3:
                    enemy.hp -= 2
                    enemy.flash = 0.16
                    if enemy.state == "chase":
                        enemy.state, enemy.timer = "recover", 1.0
                    self.events.append(("rear_break", enemy.pos))
                    return True
            return enemy.receive_slash()
        old_shield = enemy.shield_hp
        offset = (origin - enemy.pos).normalized()
        from_behind = offset.x * enemy.direction.x + offset.y * enemy.direction.y < -0.3
        # 성문 수호기사는 정면 방패를 넘겨 배후에 남긴 잔상·검격으로 방패를 두 배로 깎는다.
        if getattr(enemy, "sprite_key", "") == "knight" and enemy.shield_hp > 0 and from_behind:
            enemy.shield_hp = max(0, enemy.shield_hp - 2)
            enemy.flash = 0.14
            self.events.append(("rear_break", enemy.pos))
            if enemy.shield_hp == 0:
                enemy.break_shield()
            landed = False
        else:
            landed = enemy.receive_attack(element or "soul")
        if old_shield > enemy.shield_hp:
            self.events.append(("shield_break" if enemy.shield_hp == 0 else "shield_hit", enemy.pos))
        if (landed and direct and self.backstab_ready and self.counter_left > 0
                and enemy.state == "stunned"):
            if from_behind:
                enemy.hp -= 3
                self.backstab_ready = False
                self.events.append(("backstab", enemy.pos))
        return landed

    @property
    def ready(self):
        p = self.player
        return (p.hp > 0 and not p.dash_left and self.action_lock <= 0 and (p.cooldown <= 0 or self.counter_active)
                and (self.echo_pos is None if self.dual_mode else self.trail is None)
                and not any(not s.resolved for s in self.slashes))

    def spawn(self, kind, pos):
        self.uid += 1
        e = Enemy.make(self.uid, kind, pos)
        self.enemies.append(e)
        return e

    def spawn_device(self, kind, pos, link=""):
        self.uid += 1
        device = Device.make(self.uid, kind, pos, link)
        self.devices.append(device)
        return device

    def dash(self, direction=None):
        if not self.ready:
            return False
        p = self.player
        if self.counter_active:
            p.cooldown = 0
        self.dash_direction = (direction if direction is not None and direction.length() else p.facing).normalized()
        if self.movement_facing:
            p.facing = self.dash_direction
        p.dash_left = C.DASH_TIME
        if self.dual_mode:
            self.echo_pos, self.echo_remaining = p.pos, p.trail_lifetime
        else:
            self.trail = Trail(p.pos, self.dash_direction, max(3.0, p.trail_lifetime) if self.skill_element else p.trail_lifetime,
                               self.skill_element, p.weapon)
        self.events.append(("dash", p.pos))
        return True

    def basic_attack(self):
        """좌클릭/F 직접 검격 3연타 콤보. 남아 있는 잔영은 보존한다."""
        if (self.action_lock > 0 or self.player.hp <= 0 or self.player.dash_left > 0 or self.player.cooldown > 0
                or any(not s.resolved and s.style == "direct" for s in self.slashes)):
            return False
        self.combo_step = (self.combo_step % 3) + 1 if self.combo_timer > 0 else 1
        self.combo_timer = 0.95
        step = self.combo_step
        facing = self.player.facing.normalized()
        if step == 3 and facing.length():
            # 3타 피니시는 살짝 앞으로 파고들며 넓은 마무리 참격을 날린다.
            self.player.pos, _ = self.arena.move(self.player.pos, facing * 18, self.player.radius)
        radius = (55 if step == 1 else 63 if step == 2 else 86) + self.player.upgrades["range"] * 7
        self.slashes.append(Slash([self.player.pos], facing, radius,
                                  boosted=(step == 3), style="direct",
                                  weapon=self.player.weapon, combo_step=step))
        self.events.append(("combo_finish" if step == 3 else "slash", self.player.pos))
        return True

    def slash(self):
        if self.action_lock > 0:
            return False
        if self.auto_echo or self.element or self.counter_left > 0:
            return self.basic_attack()
        if self.dual_mode:
            if (self.player.hp <= 0 or self.player.dash_left > 0 or self.player.cooldown > 0
                    or any(not s.resolved for s in self.slashes)):
                return False
            points = [self.player.pos]
            if self.echo_pos is not None:
                points.append(self.echo_pos)
            boosted = len(points) > 1
            self.slashes.append(Slash(points, self.player.facing.normalized(),
                                      55 + self.player.upgrades["range"] * 7,
                                      boosted, style="dual", weapon=self.player.weapon, element=self.element))
            self.echo_pos, self.echo_remaining = None, 0
            self.events.append(("slash", self.player.pos))
            return True
        if self.player.dash_left > 0 or self.player.cooldown > 0 or any(not s.resolved for s in self.slashes):
            return False
        if self.trail is None:
            self.slashes.append(Slash([self.player.pos], self.player.facing.normalized(),
                                      55 + self.player.upgrades["range"] * 7, style="direct",
                                      weapon=self.player.weapon, element=self.element))
            self.events.append(("slash", self.player.pos))
            return True
        t = self.trail
        # 대시 경로를 약 6~9개의 공격 잔상으로 압축한다. 오래된 잔상부터 차례로 벤다.
        stride = max(1, (len(t.points) - 1) // 7)
        points = t.points[::stride]
        if points[-1] != t.points[-1]:
            points.append(t.points[-1])
        self.slashes.append(Slash(points, t.direction,
                                  self.player.slash_radius * (1.3 if self.prism else 1),
                                  self.prism, style="chain", weapon=self.player.weapon,
                                  element=t.element))
        self.prism = False
        self.trail = None
        self.events.append(("slash", self.player.pos))
        return True

    def release_auto_echo(self):
        if not self.trail:
            return
        trail = self.trail
        stride = max(1, (len(trail.points) - 1) // 7)
        points = trail.points[::stride]
        if points[-1] != trail.points[-1]:
            points.append(trail.points[-1])
        self.slashes.append(Slash(points, trail.direction, self.player.slash_radius,
                                  style="chain", weapon=trail.weapon, element=trail.element))
        self.trail = None
        self.auto_echo_timer = None
        self.events.append(("slash", points[0]))

    def resolve(self, slash):
        hits, dead, weak = 0, 0, False
        def touches(pos, radius):
            if slash.style not in ("dual", "direct", "chain"):
                return path_hits(slash.points, pos, slash.radius + radius)
            if slash.style == "chain":
                return any(origin.distance(pos) <= slash.radius + radius for origin in slash.points)
            for origin in slash.points:
                delta = pos - origin
                distance = delta.length()
                if distance <= radius + 12 or (distance <= slash.radius + radius
                                                and delta.normalized().x * slash.direction.x
                                                + delta.normalized().y * slash.direction.y >= 0.35):
                    return True
            return False
        # 대상 객체당 한 번만 검사하므로 여러 경로 점에 겹쳐도 중복 피해가 없다.
        for enemy in self.enemies:
            boss_target = enemy.kind in ("guardian", "knight", "dragon")
            chain_boss = boss_target and slash.style == "chain" and not isinstance(enemy, FinalDragon)
            if (enemy.hp <= 0 or (enemy.uid in slash.hit_ids and not chain_boss)
                    or not touches(enemy.pos, enemy.radius)):
                continue
            if slash.weapon == 2 and enemy.uid not in slash.frost_ids and not isinstance(enemy, FinalDragon):
                lv2 = self.weapon_levels.get("2", 0)
                f_dur = 0.55 + lv2 * 0.25
                s_dur = 2.2 + lv2 * 0.25
                if boss_target:
                    if enemy.state in ("approach", "tell"):
                        enemy.timer += 0.45 + lv2 * 0.12
                else:
                    enemy.freeze_left = max(enemy.freeze_left, f_dur)
                    enemy.slow_left = max(enemy.slow_left, s_dur)
                    # 한 마리를 베더라도 근처의 무리를 묶어 대시 경로를 다시 설계할 시간을 준다.
                    for nearby in self.enemies:
                        if (nearby.uid != enemy.uid and nearby.hp > 0
                                and nearby.kind not in ("guardian", "knight", "dragon")
                                and nearby.pos.distance(enemy.pos) <= 105):
                            nearby.freeze_left = max(nearby.freeze_left, f_dur)
                            nearby.slow_left = max(nearby.slow_left, s_dur)
                            self.events.append(("frost", nearby.pos))
                slash.frost_ids.add(enemy.uid)
                self.events.append(("frost", enemy.pos))
            landed = False
            if chain_boss and 0 < slash.boss_hits.get(enemy.uid, 0) < 3 and enemy.state == "weak":
                enemy.hp -= 1
                enemy.flash = 0.14
                landed = True
            elif enemy.uid not in slash.hit_ids:
                element = slash.element or ("ice" if slash.weapon == 2 else "soul")
                landed = self.hit_enemy(enemy, element, slash.points[0], slash.style == "direct")
            if landed:
                lv1 = self.weapon_levels.get("1", 0)
                lv3 = self.weapon_levels.get("3", 0)
                if slash.weapon == 1 and lv1 > 0 and enemy.hp > 0 and (slash.style == "chain" or slash.combo_step == 3):
                    if not isinstance(enemy, FinalDragon) or enemy.state in ("weak", "stunned"):
                        enemy.hp -= lv1
                if slash.weapon == 3 and enemy.uid not in slash.hit_ids:
                    if not isinstance(enemy, FinalDragon) and (boss_target or enemy.kind in ("boar", "sentinel")):
                        enemy.hp -= 1 + lv3
                    elif isinstance(enemy, FinalDragon) and lv3 > 0 and enemy.state in ("weak", "stunned"):
                        enemy.hp -= lv3
                if slash.style == "direct" and slash.combo_step == 3 and enemy.hp > 0:
                    if not isinstance(enemy, FinalDragon) or enemy.state in ("weak", "stunned"):
                        enemy.hp -= 1
                slash.hit_ids.add(enemy.uid)
                if chain_boss:
                    slash.boss_hits[enemy.uid] = slash.boss_hits.get(enemy.uid, 0) + 1
                hits += 1
                self.gain_burst(14)
                weak = weak or boss_target
                self.events.append(("boss_hit" if boss_target else "hit", enemy.pos))
                if enemy.hp <= 0:
                    dead += 1
                    self.gain_burst(16)
                    self.events.append(("kill", enemy.pos))
                elif not boss_target:
                    knock = (enemy.pos - slash.points[0]).normalized() * 14
                    if knock.length():
                        enemy.pos, _ = self.arena.move(enemy.pos, knock, enemy.radius)
        # 연결 단자는 같은 참격 경로에 두 개가 함께 놓여야 반응한다.
        touched = [d for d in self.devices if d.uid not in slash.hit_ids and touches(d.pos, d.radius)]
        slash.pending_links.update(d.uid for d in touched if d.link)
        for device in touched:
            if device.link:
                continue
            if device.kind == "crystal" and not self.purification:
                continue
            device.receive_slash(2 if device.kind == "crystal" and self.seal_break
                                 and slash.weapon == 3 else 1)
            slash.hit_ids.add(device.uid)
            hits += 1
            self.events.append(("hit", device.pos))
            if device.hp <= 0:
                dead += 1
                self.events.append(("crystal_break" if device.kind == "crystal" else "terminal_on", device.pos))
        self.devices = [d for d in self.devices if d.hp > 0]
        removed = [b for b in self.projectiles if self.purification and touches(b.pos, b.radius)]
        if removed:
            self.projectiles = [b for b in self.projectiles if b not in removed]
            hits += len(removed)
            self.events.extend(("hit", b.pos) for b in removed)
        self.kills += dead
        slash.boosted = slash.boosted or weak
        slash.total_hits = getattr(slash, "total_hits", 0) + hits
        self.last_hits = slash.total_hits
        self.max_hits = max(self.max_hits, self.last_hits)
        if slash.style != "chain":
            self.finish_slash(slash)
        self.enemies = [e for e in self.enemies if e.hp > 0]

    def finish_slash(self, slash):
        # 연결 단자는 한 차례의 연속 공격이 둘을 모두 지나야 켜진다.
        linked = {d.link for d in self.devices if d.link and
                  sum(other.link == d.link and other.uid in slash.pending_links for other in self.devices) >= 2}
        for device in self.devices:
            if device.link in linked and device.uid in slash.pending_links and device.uid not in slash.hit_ids:
                device.receive_slash()
                slash.hit_ids.add(device.uid)
                slash.total_hits = getattr(slash, "total_hits", 0) + 1
                self.kills += 1
                self.events.append(("terminal_on", device.pos))
        self.devices = [d for d in self.devices if d.hp > 0]
        hits = getattr(slash, "total_hits", 0)
        self.last_hits = hits
        self.max_hits = max(self.max_hits, hits)
        self.player.cooldown = (0.12 if slash.boosted else 0.34) if slash.style == "dual" else (
            0 if hits >= 2 or slash.boosted else C.SINGLE_COOLDOWN if hits else C.MISS_COOLDOWN)
        if self.auto_echo and slash.style == "direct":
            self.player.cooldown = 0 if hits >= 2 else 0.20 if hits else 0.27
        if slash.weapon == 3:
            floor_cd = max(0.42, 0.70 - self.weapon_levels.get("3", 0) * 0.08)
            self.player.cooldown = max(self.player.cooldown, floor_cd)
        if self.active_seal == "nova" and slash.style == "chain" and slash.points:
            origin = slash.points[-1]
            self.events.append(("fire_blast", origin))
            for other in self.enemies:
                if other.hp > 0 and other.pos.distance(origin) <= 72 + other.radius:
                    if not isinstance(other, FinalDragon) or other.state in ("weak", "stunned"):
                        other.hp -= 1
                        other.flash = 0.15
                        if other.hp <= 0:
                            self.kills += 1
                            self.events.append(("kill", other.pos))
            self.enemies = [e for e in self.enemies if e.hp > 0]
        if hits >= 2 or slash.boosted:
            self.gain_burst(20)
            if self.active_seal == "gale":
                self.player.haste_left = max(self.player.haste_left, 2.0)
            self.events.append(("recharge", self.player.pos))
        if hits >= 3:
            self.prism = True

    def afterimage_burst(self, direction=None):
        """Q 필살기: 잔영 게이지 100% 시 무적 고속 관통 돌진 + 교차 잔영 일섬."""
        if self.burst_gauge < 100.0 or self.player.hp <= 0 or self.action_lock > 0:
            return False
        p = self.player
        dir_vec = (direction if direction is not None and direction.length() else p.facing).normalized()
        if not dir_vec.length():
            dir_vec = Vec(0, 1)
        self.burst_gauge = 0.0
        p.facing = dir_vec
        p.invulnerable = max(p.invulnerable, 0.65)
        p.cooldown = 0.0
        p.dash_left = 0.0
        start = p.pos
        end, _ = self.arena.move(start, dir_vec * 265, p.radius, False)
        p.pos = end
        lines = [(start, end)]
        side = Vec(-dir_vec.y, dir_vec.x)
        mid = (start + end) * 0.5
        # 교차 검기 2줄 + 기존 잔상이 있으면 그 잔상에서도 도착점으로 교차 일섬!
        lines.append((mid - side * 125 - dir_vec * 55, mid + side * 125 + dir_vec * 55))
        lines.append((mid + side * 125 - dir_vec * 55, mid - side * 125 + dir_vec * 55))
        if self.trail:
            for pt in self.trail.visible_points()[:4]:
                lines.append((pt, end))
                self.burst_ghosts.append({"pos": pt, "dir": (end - pt).normalized(), "age": 0.0})
            self.trail = None
        for i in range(6):
            t = i / 5.0
            self.burst_ghosts.append({"pos": start * (1 - t) + end * t, "dir": dir_vec, "age": 0.0})
        for a, b in lines:
            self.burst_lines.append({"a": a, "b": b, "age": 0.0})
        # 모든 적 탄환 소거 + 경로 위 적·결정 광역 절단
        self.projectiles.clear()
        hit_uids = set()
        for enemy in self.enemies:
            if enemy.hp <= 0:
                continue
            if any(path_hits([a, b], enemy.pos, 74 + enemy.radius) for a, b in lines):
                hit_uids.add(enemy.uid)
                if isinstance(enemy, FinalDragon):
                    if enemy.shield_hp > 0:
                        enemy.shield_hp = max(0, enemy.shield_hp - 4)
                        enemy.flash = 0.18
                        if enemy.shield_hp == 0:
                            enemy.break_shield()
                            self.events.append(("shield_break", enemy.pos))
                        else:
                            self.events.append(("shield_hit", enemy.pos))
                    else:
                        enemy.hp = max(0, enemy.hp - 3)
                        enemy.flash = 0.2
                        self.events.append(("boss_hit", enemy.pos))
                else:
                    enemy.hp = max(0, enemy.hp - 3)
                    enemy.flash = 0.2
                    self.events.append(("hit", enemy.pos))
                if enemy.hp <= 0:
                    self.kills += 1
                    self.events.append(("kill", enemy.pos))
        for device in self.devices:
            if device.kind == "crystal" and any(path_hits([a, b], device.pos, 74 + device.radius) for a, b in lines):
                device.hp = 0
                self.kills += 1
                self.events.append(("crystal_break", device.pos))
        self.devices = [d for d in self.devices if d.hp > 0]
        self.enemies = [e for e in self.enemies if e.hp > 0]
        self.max_hits = max(self.max_hits, len(hit_uids))
        self.events.append(("burst_slash", mid))
        return True

    def update(self, dt, movement=Vec()):
        if self.action_lock > 0:
            movement = Vec()
        self.action_lock = max(0, self.action_lock - dt)
        self.elapsed += dt
        p = self.player
        if self.movement_facing:
            if p.dash_left > 0 and self.dash_direction is not None:
                p.facing = self.dash_direction
            elif movement.length():
                p.facing = movement.normalized()
        elif self.aim_target is not None and (self.aim_target - p.pos).length():
            p.facing = (self.aim_target - p.pos).normalized()
        p.cooldown = max(0, p.cooldown - dt)
        self.combo_timer = max(0, self.combo_timer - dt)
        if self.combo_timer == 0:
            self.combo_step = 0
        for item in self.burst_lines:
            item["age"] += dt
        self.burst_lines = [b for b in self.burst_lines if b["age"] < 0.5]
        for g in self.burst_ghosts:
            g["age"] += dt
        self.burst_ghosts = [g for g in self.burst_ghosts if g["age"] < 0.5]
        self.parry_cooldown = max(0, self.parry_cooldown - dt)
        self.counter_left = max(0, self.counter_left - dt)
        if self.counter_left == 0:
            self.counter_charges = 0
            self.backstab_ready = False
        p.invulnerable = max(0, p.invulnerable - dt)
        p.haste_left = max(0.0, p.haste_left - dt)
        p.moving = movement.length() > 0 or p.dash_left > 0
        if p.dash_left > 0:
            active = min(dt, p.dash_left)
            dash_mult = 1.18 if self.active_seal == "gale" else 1.0
            p.pos, blocked = self.arena.move(p.pos, (self.dash_direction or p.facing) * (C.DASH_SPEED * dash_mult * active), p.radius, False)
            if self.trail:
                self.trail.record(p.pos)
            p.dash_left = max(0, p.dash_left - dt)
            if blocked:
                p.dash_left = 0
            if p.dash_left == 0 and self.trail:
                self.trail.finish()
                if self.auto_echo and not self.skill_element:
                    self.auto_echo_timer = 0.35
        else:
            if movement.length():
                if self.aim_target is None:
                    p.facing = movement.normalized()
                p.pos, _ = self.arena.move(p.pos, movement.normalized() * (p.speed * dt), p.radius)
            if self.trail:
                if self.auto_echo and self.auto_echo_timer is not None:
                    self.auto_echo_timer -= dt
                    if self.auto_echo_timer <= 0:
                        self.release_auto_echo()
                if self.trail:
                    self.trail.remaining -= dt
                    if self.trail.remaining <= 0:
                        self.trail = None
                        p.cooldown = C.MISS_COOLDOWN
                        self.events.append(("expire", p.pos))
            if self.dual_mode and self.echo_pos is not None:
                self.echo_remaining = max(0, self.echo_remaining - dt)
                if self.echo_remaining == 0:
                    self.echo_pos = None
        for enemy in self.enemies:
            previous_state = enemy.state
            target = SimpleNamespace(pos=self.defend_pos) if self.defend_pos is not None and enemy.kind == "wolf" else p
            enemy.update(dt, target, self.arena, self.enemies)
            if getattr(enemy, "shots", None):
                self.projectiles.extend(enemy.shots)
                enemy.shots.clear()
            if getattr(enemy, "phase_announce", False):
                enemy.phase_announce = False
                self.events.append(("boss_phase2", enemy.pos))
                # 최종 마룡 2페이즈: 좌·우 지원 주술 결정 2개 소환
                if type(enemy) is FinalDragon and not any(d.kind == "crystal" for d in self.devices):
                    self.spawn_device("crystal", Vec(270, 405))
                    self.spawn_device("crystal", Vec(850, 405))
            if previous_state == "charge" and getattr(enemy, "wall_stunned", False):
                self.events.append(("boar_stun", enemy.pos))
            if enemy.kind in ("guardian", "knight", "dragon") and enemy.state != previous_state:
                if enemy.kind == "dragon" and enemy.state == "attack" and enemy.attack == "breath":
                    self.events.append(("boss_breath", enemy.pos))
                elif enemy.kind == "dragon" and previous_state == "attack" and enemy.attack == "stomp":
                    self.events.append(("boss_impact", enemy.marker))
                elif previous_state == "charge" and enemy.state == "weak":
                    self.events.append(("boss_impact", enemy.pos))
            if getattr(enemy, "projectile_request", False):
                direction = enemy.direction.normalized()
                p_kind = enemy.kind
                if enemy.kind == "mage":
                    p_kind = {"fortress": "ember", "frozen": "frost", "sanctuary": "dragon"}.get(self.biome_theme, "mage")
                self.projectiles.append(Projectile(enemy.pos + direction * (enemy.radius + 12), direction * 240,
                                                   kind=p_kind))
                enemy.projectile_request = False
        self.projectiles = [b for b in self.projectiles if b.update(dt, self.arena)]
        self.element_skill.update(dt, self)
        for device in self.devices:
            device.flash = max(0, device.flash - dt)
        for slash in self.slashes:
            slash.age += dt
            if slash.style == "chain" and not slash.resolved:
                interval = 0.06 if slash.weapon == 3 else 0.045
                while slash.next_point < len(slash.points) and slash.age >= C.SLASH_HIT_TIME + slash.next_point * interval:
                    point = slash.points[slash.next_point]
                    slash.points, original = [point], slash.points
                    self.resolve(slash)
                    slash.points = original
                    self.events.append(("chain_hit", point))
                    slash.next_point += 1
                if slash.next_point == len(slash.points):
                    slash.resolved = True
                    self.finish_slash(slash)
            elif not slash.resolved and slash.age >= C.SLASH_HIT_TIME:
                slash.resolved = True
                self.resolve(slash)
        self.slashes = [s for s in self.slashes if s.alive]
        for enemy in self.enemies:
            if (isinstance(enemy, FinalDragon) and enemy.state == "charge" and self.parry_left > 0
                    and p.dash_left <= 0 and p.pos.distance(enemy.pos) <= p.radius + enemy.radius + 8):
                self.counter_element = enemy.shield_element
                enemy.break_shield(parried=True)
                enemy.pos, _ = self.arena.move(enemy.pos, enemy.direction * -32, enemy.radius)
                self.counter_left, self.counter_charges = FinalDragon.STUN_TIME, 2
                self.backstab_ready = True
                self.parry_left = 0
                p.cooldown = 0
                p.invulnerable = max(p.invulnerable, 0.3)
                self.element_skill.cooldown = 0
                self.trail = None
                self.parry_count += 1
                self.gain_burst(90 if self.active_seal == "parry" else 45)
                if self.active_seal == "parry":
                    p.heal(15)
                self.events.append(("parry_success", enemy.pos))
                continue
            if isinstance(enemy, FinalDragon) and enemy.state == "stunned":
                continue
            contact_dmg = (32 if type(enemy) is FinalDragon else
                           28 if isinstance(enemy, FinalDragon) or enemy.kind in ("guardian", "knight", "dragon") else
                           24 if getattr(enemy, "is_boss", False) else
                           16 if enemy.kind in ("boar", "sentinel") else 12)
            if p.pos.distance(enemy.pos) < p.radius + enemy.radius and p.hurt(contact_dmg):
                self.events.append(("hurt", p.pos))
                knock = (p.pos - enemy.pos).normalized() * 35
                p.pos, _ = self.arena.move(p.pos, knock, p.radius)
            breath_dmg = 22 if getattr(p, "magic_resistant", False) else 30
            if getattr(enemy, "kind", "") == "dragon" and enemy.threatens(p.pos) and p.hurt(breath_dmg):
                self.events.append(("hurt", p.pos))
            for hazard in getattr(enemy, "hazards", ()):
                if hazard["warn"] <= 0 and hazard["active"] > 0:
                    if not hazard.get("detonated"):
                        hazard["detonated"] = True
                        self.events.append(("hazard_detonate_" + hazard["kind"], hazard["pos"]))
                    if not hazard["hit"] and p.pos.distance(hazard["pos"]) <= hazard["radius"] + p.radius * 0.5:
                        hkind = hazard["kind"]
                        if hkind == "fire":
                            hdmg = 14 if getattr(p, "fire_resistant", False) else 28
                        elif hkind == "ice":
                            hdmg = 19 if getattr(p, "cold_resistant", False) else 26
                        else:
                            hdmg = 14 if getattr(p, "magic_resistant", False) else 28
                        if p.hurt(hdmg):
                            hazard["hit"] = True
                            self.events.append(("hurt", p.pos))
        self.parry_left = max(0, self.parry_left - dt)
        for bullet in self.projectiles[:]:
            if p.pos.distance(bullet.pos) < p.radius + bullet.radius:
                if bullet.kind == "fire":
                    bdmg = 10 if getattr(p, "fire_resistant", False) else 20
                else:
                    bdmg = max(1, self.magic_damage // 2) if getattr(p, "magic_resistant", False) else self.magic_damage
                if p.hurt(bdmg):
                    self.events.append(("hurt", p.pos))
                self.projectiles.remove(bullet)
        if p.display_hp > p.hp:
            p.display_hp = max(float(p.hp), p.display_hp - max(36.0, (p.display_hp - p.hp) * 4.5) * dt)
        else:
            p.display_hp = float(p.hp)
