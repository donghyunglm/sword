"""잔영을 소모하는 원소 원거리 공격: 불 광역 화염 폭발 · 얼음 관통창/서리 충격파 · 융해 콤보."""
from projectile import Projectile
from geometry import path_hits


class ElementSkill:
    def __init__(self):
        self.cooldown = 0.0
        self.pending = []
        self.timer = 0.0
        self.bolts = []

    def cast(self, combat, direction, target=None):
        bonus = combat.counter_active
        if (combat.action_lock > 0 or not combat.skill_element or not combat.trail or combat.player.dash_left
                or (self.cooldown > 0 and not bonus) or (self.pending and not bonus) or combat.player.hp <= 0):
            return False
        points = combat.trail.visible_points()
        if len(points) > 6:
            points = [points[round(i * (len(points) - 1) / 5)] for i in range(6)]
        # 얼음 잔상 발동 시 각 잔상 주변으로 즉시 서리 충격파가 퍼져 적을 묶는다.
        if combat.skill_element == "ice":
            for pos in points:
                combat.events.append(("frost", pos))
                for enemy in combat.enemies:
                    if (enemy.hp > 0 and enemy.kind not in ("guardian", "knight", "dragon")
                            and enemy.pos.distance(pos) <= 68 + enemy.radius):
                        enemy.freeze_left = max(enemy.freeze_left, 0.65)
                        enemy.slow_left = max(enemy.slow_left, 2.4)
        # 마우스 조준은 각 잔영의 위치에서 클릭한 지점으로 향한다.
        self.pending.extend((pos, (target - pos).normalized() if target is not None
                             and (target - pos).length() > 1 else direction.normalized(), combat.skill_element)
                            for pos in points)
        combat.trail = None
        combat.auto_echo_timer = None
        self.timer = 0.0
        fire_cd = max(1.6, 2.5 - getattr(combat, "fire_cd_bonus", 0.0))
        self.cooldown = fire_cd if combat.skill_element == "fire" else 3.0
        if bonus:
            combat.counter_charges -= 1
            combat.player.cooldown = 0
            if combat.counter_charges > 0:
                self.cooldown = 0
        return True

    def _trigger_melt(self, enemy, combat):
        if getattr(enemy, "freeze_left", 0) <= 0 and getattr(enemy, "slow_left", 0) <= 0:
            return False
        enemy.freeze_left = 0.0
        enemy.slow_left = 0.0
        if enemy.hp > 0:
            enemy.hp -= 2
            enemy.flash = 0.2
            combat.events.append(("melt_burst", enemy.pos))
            return True
        return False

    def _fire_splash(self, origin, primary_uid, combat):
        combat.events.append(("fire_blast", origin))
        for other in combat.enemies:
            if other.uid == primary_uid or other.hp <= 0:
                continue
            if other.pos.distance(origin) <= 56 + other.radius:
                landed = combat.hit_enemy(other, "fire", origin)
                melted = self._trigger_melt(other, combat)
                if landed or melted:
                    combat.events.append(("hit", other.pos))
                    if other.hp <= 0:
                        combat.kills += 1
                        combat.events.append(("kill", other.pos))

    def update(self, dt, combat):
        self.cooldown = max(0, self.cooldown - dt)
        self.timer -= dt
        while self.pending and self.timer <= 0:
            pos, direction, element = self.pending.pop(0)
            speed = 500 if element == "ice" else 440
            self.bolts.append(Projectile(pos, direction * speed, lifetime=1.8, radius=10,
                                         kind=element, pierce=(element == "ice")))
            combat.events.append(("element_" + element, pos))
            self.timer += 0.09
        survivors = []
        for bolt in self.bolts:
            old = bolt.pos
            destination = bolt.pos + bolt.velocity * dt
            gate = next((g for g in combat.shot_targets if not g.opened
                         and path_hits([old, destination], g.pos, g.radius + bolt.radius)), None)
            if gate is not None:
                if gate.receive(bolt.kind):
                    combat.events.append(("gate_melt", gate.pos))
                continue
            if not bolt.update(dt, combat.arena):
                if bolt.kind == "fire":
                    self._fire_splash(bolt.pos, -1, combat)
                combat.events.append(("element_" + bolt.kind, bolt.pos))
                continue
            hit_dev = next((d for d in combat.devices if d.kind == "crystal" and d.hp > 0
                            and path_hits([old, bolt.pos], d.pos, d.radius + bolt.radius)), None)
            if hit_dev is not None:
                hit_dev.receive_slash(2 if bolt.kind == "fire" and getattr(hit_dev, "tag", "") == "frost_pillar" else 1)
                combat.events.append(("element_" + bolt.kind, hit_dev.pos))
                if hit_dev.hp <= 0:
                    combat.kills += 1
                    combat.events.append(("crystal_break", hit_dev.pos))
                combat.devices = [d for d in combat.devices if d.hp > 0]
                if not bolt.pierce:
                    continue
            targets = [e for e in sorted(combat.enemies, key=lambda e: e.pos.distance(old))
                       if e.hp > 0 and e.uid not in bolt.hit_ids
                       and path_hits([old, bolt.pos], e.pos, e.radius + bolt.radius)]
            if not targets:
                survivors.append(bolt)
                continue
            if bolt.pierce:
                for target in targets:
                    bolt.hit_ids.add(target.uid)
                    landed = combat.hit_enemy(target, bolt.kind, old)
                    if landed and bolt.kind == "ice" and target.kind not in ("guardian", "knight", "dragon"):
                        target.freeze_left = max(target.freeze_left, 0.65)
                        target.slow_left = max(target.slow_left, 2.4)
                    combat.events.append(("element_" + bolt.kind, target.pos))
                    if landed:
                        combat.gain_burst(10)
                        combat.events.append(("hit", target.pos))
                        if target.hp <= 0:
                            combat.kills += 1
                            combat.gain_burst(14)
                            combat.events.append(("kill", target.pos))
                survivors.append(bolt)
            else:
                target = targets[0]
                bolt.hit_ids.add(target.uid)
                landed = combat.hit_enemy(target, bolt.kind, old)
                melted = False
                if bolt.kind == "fire":
                    melted = self._trigger_melt(target, combat)
                    self._fire_splash(bolt.pos, target.uid, combat)
                elif landed and bolt.kind == "ice" and target.kind not in ("guardian", "knight", "dragon"):
                    target.freeze_left = max(target.freeze_left, 0.55)
                    target.slow_left = max(target.slow_left, 2.2)
                combat.events.append(("element_" + bolt.kind, bolt.pos))
                if landed or melted:
                    combat.gain_burst(12 if melted else 10)
                    combat.events.append(("hit", target.pos))
                    if target.hp <= 0:
                        combat.kills += 1
                        combat.gain_burst(14)
                        combat.events.append(("kill", target.pos))
        self.bolts = survivors
        combat.enemies = [e for e in combat.enemies if e.hp > 0]
