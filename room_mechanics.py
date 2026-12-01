"""방의 환경 장치와 다음 방에 남기는 공략 결과."""
from geometry import Vec, Rect
from region_bosses import FrozenGate


class RoomMechanics:
    def __init__(self, game):
        self.controls = []
        self.flames = []
        self.vents = []
        self.vent_states = []
        self._vent_was_active = {}
        self.ice_wall = None
        self.shelters = [Vec(315, 270), Vec(645, 325)] if game.index == 9 else []
        self.blizzard = False
        if game.index == 8:
            self.ice_wall = FrozenGate(Vec(505, 445), game.combat.arena, '3-2:shortcut' in game.collected)
            if not self.ice_wall.opened:
                game.combat.arena.walls.remove(self.ice_wall.wall)
                self.ice_wall.wall = Rect(470, 365, 70, 175)
                game.combat.arena.walls.append(self.ice_wall.wall)
            game.combat.shot_targets.append(self.ice_wall)
        if game.index == 5:
            for i, (control, vent) in enumerate(((Vec(320, 358), Vec(465, 355)),
                                                (Vec(795, 445), Vec(655, 305)))):
                marker = f'2-3:vent:{i}'
                device = None
                if marker not in game.collected:
                    device = game.combat.spawn_device('terminal', control)
                    self.controls.append((marker, device, vent))
                self.vents.append((marker, device, vent))
            self._refresh_vents(game, emit_events=False)

    def interact(self, game):
        device = next((d for _, d, _ in self.controls if d.hp > 0 and d.pos.distance(game.combat.player.pos) < 65), None)
        if not device:
            return False
        device.hp = 0
        game.combat.events.append(('shield_break', device.pos))
        self.record(game)
        self._refresh_vents(game, emit_events=False)
        return True

    def record(self, game):
        for marker, device, _ in self.controls:
            if device.hp <= 0 and marker not in game.collected:
                game.collected.add(marker)
                game.tell('화염 장치 해제! 다음 보스의 화염 공격도 줄어듭니다.', 4)
                game.persist()
        game.combat.devices = [d for d in game.combat.devices if d.hp > 0]

    def _refresh_vents(self, game, emit_events=True):
        self.flames = []
        self.vent_states = []
        for i, (marker, device, vent) in enumerate(self.vents):
            if device is None or device.hp <= 0 or marker in game.collected:
                self._vent_was_active[i] = False
                self.vent_states.append({
                    'pos': vent, 'control': None, 'state': 'disabled', 'progress': 0.0, 'index': i,
                })
                continue
            phase = (game.combat.elapsed + i * 2.1) % 4.2
            if phase < 0.9:
                state, progress = 'warn', phase / 0.9
                self.flames.append((vent, False))
                self._vent_was_active[i] = False
            elif phase < 2.2:
                state, progress = 'active', (phase - 0.9) / 1.3
                self.flames.append((vent, True))
                if emit_events and not self._vent_was_active.get(i, False):
                    game.combat.events.append(('fire_blast', vent))
                self._vent_was_active[i] = True
                if emit_events and vent.distance(game.combat.player.pos) < 62:
                    damage = 12 if 'heatproof_gloves' in game.equipped else 24
                    if game.combat.player.hurt(damage):
                        game.combat.events.append(('hurt', vent))
            else:
                state, progress = 'idle', (phase - 2.2) / 2.0
                self._vent_was_active[i] = False
            self.vent_states.append({
                'pos': vent, 'control': device, 'state': state, 'progress': progress, 'index': i,
            })

    def update(self, game, dt):
        if self.ice_wall and self.ice_wall.opened and '3-2:shortcut' not in game.collected:
            game.collected.add('3-2:shortcut')
            game.tell('얼음 장벽이 녹아 계곡의 지름길이 열렸습니다.', 4)
            game.persist()
        self.record(game)
        self._refresh_vents(game, emit_events=True)

    def prepare(self, game):
        if game.index != 9:
            return
        self.blizzard = game.combat.elapsed % 5 < 3
        sheltered = any(pos.distance(game.combat.player.pos) < 75 for pos in self.shelters)
        coat = 'fur_leather_coat' in game.equipped
        game.combat.player.environment_speed = (0.9 if coat else .6) if self.blizzard and not sheltered else 1.0
