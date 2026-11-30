"""방의 환경 장치와 다음 방에 남기는 공략 결과."""
from geometry import Vec, Rect
from region_bosses import FrozenGate


class RoomMechanics:
    def __init__(self, game):
        self.controls = []
        self.flames = []
        self.ice_wall = None
        self.shelters = [Vec(315, 390), Vec(690, 445)] if game.index == 9 else []
        self.blizzard = False
        if game.index == 8:
            self.ice_wall = FrozenGate(Vec(560, 470), game.combat.arena, '3-2:shortcut' in game.collected)
            if not self.ice_wall.opened:
                game.combat.arena.walls.remove(self.ice_wall.wall)
                self.ice_wall.wall = Rect(520, 350, 80, 240)
                game.combat.arena.walls.append(self.ice_wall.wall)
            game.combat.shot_targets.append(self.ice_wall)
        if game.index == 5:
            for i, (control, vent) in enumerate(((Vec(320, 300), Vec(430, 350)),
                                                (Vec(830, 450), Vec(710, 430)))):
                marker = f'2-3:vent:{i}'
                if marker not in game.collected:
                    device = game.combat.spawn_device('terminal', control)
                    self.controls.append((marker, device, vent))

    def interact(self, game):
        if (game.index == 7 and game.frozen_gate and not game.frozen_gate.opened
                and game.combat.player.pos.distance(Vec(360, 260)) < 90
                and game.bag.get('arrow_bundle', 0) < 6):
            game.bag['arrow_bundle'] = game.combat.arrows = 6
            game.tell('얼음문 공략용 화살 6발을 보충했습니다.', 3)
            game.persist()
            return True
        device = next((d for _, d, _ in self.controls if d.hp > 0 and d.pos.distance(game.combat.player.pos) < 65), None)
        if not device:
            return False
        device.hp = 0
        self.record(game)
        return True

    def record(self, game):
        for marker, device, _ in self.controls:
            if device.hp <= 0 and marker not in game.collected:
                game.collected.add(marker)
                game.tell('화염 장치 해제! 다음 보스의 화염 공격도 줄어듭니다.', 4)
                game.persist()
        game.combat.devices = [d for d in game.combat.devices if d.hp > 0]

    def update(self, game, dt):
        if self.ice_wall and self.ice_wall.opened and '3-2:shortcut' not in game.collected:
            game.collected.add('3-2:shortcut')
            game.tell('얼음 장벽이 녹아 계곡의 지름길이 열렸습니다.', 4)
            game.persist()
        self.record(game)
        self.flames = []
        for i, (_, device, vent) in enumerate(self.controls):
            phase = (game.combat.elapsed + i * 2.5) % 5
            if device.hp <= 0 or phase >= 1.6:
                continue
            active = phase >= .8
            self.flames.append((vent, active))
            if active and vent.distance(game.combat.player.pos) < 65:
                damage = 1 if 'heatproof_gloves' in game.equipped else 2
                if game.combat.player.hurt(damage):
                    game.combat.events.append(('hurt', vent))

    def prepare(self, game):
        if game.index != 9:
            return
        self.blizzard = game.combat.elapsed % 5 < 3
        sheltered = any(pos.distance(game.combat.player.pos) < 75 for pos in self.shelters)
        coat = 'fur_leather_coat' in game.equipped
        game.combat.player.environment_speed = (0.9 if coat else .6) if self.blizzard and not sheltered else 1.0
