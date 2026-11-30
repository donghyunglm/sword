"""방의 환경 장치와 다음 방에 남기는 공략 결과."""
from geometry import Vec


class RoomMechanics:
    def __init__(self, game):
        self.controls = []
        self.flames = []
        if game.index == 5:
            for i, (control, vent) in enumerate(((Vec(320, 300), Vec(430, 350)),
                                                (Vec(830, 450), Vec(710, 430)))):
                marker = f'2-3:vent:{i}'
                if marker not in game.collected:
                    device = game.combat.spawn_device('terminal', control)
                    self.controls.append((marker, device, vent))

    def interact(self, game):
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
