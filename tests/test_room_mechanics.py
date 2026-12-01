import unittest
from campaign import CampaignGame


class RoomMechanicsTests(unittest.TestCase):
    def game(self, index):
        g = CampaignGame('.cache/unused-mechanics.json');g.start_trial(index)
        return g

    def test_vents_can_be_disabled_and_weaken_next_boss(self):
        g = self.game(5)
        self.assertEqual(len(g.room.controls), 2)
        self.assertEqual(len(g.room.vent_states), 2)
        # 점화 예고 → 화염 분출 전환 시 fire_blast 이벤트와 화염 피해 확인
        g.combat.elapsed = 0.4
        g.room.update(g, 0.016)
        self.assertEqual(g.room.vent_states[0]['state'], 'warn')
        g.combat.events.clear()
        g.combat.player.pos = g.room.vent_states[0]['pos']
        hp_before = g.combat.player.hp
        g.combat.elapsed = 1.1
        g.room.update(g, 0.016)
        self.assertEqual(g.room.vent_states[0]['state'], 'active')
        self.assertTrue(any(ev == 'fire_blast' for ev, _ in g.combat.events))
        self.assertLess(g.combat.player.hp, hp_before)
        for marker, device, vent in g.room.controls:
            g.combat.player.pos = device.pos
            self.assertTrue(g.interact())
            self.assertIn(marker, g.collected)
        self.assertTrue(all(vs['state'] == 'disabled' for vs in g.room.vent_states))
        g.load_stage(6, persist=False)
        self.assertEqual(g.hazard_period, 7.5)
        g.load_stage(5, persist=False)
        self.assertFalse(g.room.controls)

    def test_new_normal_game_does_not_skip_material_collection(self):
        g = self.game(0);g.new_game()
        self.assertEqual(g.bag.get('ember_fragment', 0), 0)
        self.assertEqual(g.bag.get('flame_core', 0), 0)

    def test_ice_shortcut_is_optional_and_persists(self):
        g = self.game(8)
        wall = g.room.ice_wall
        self.assertFalse(wall.receive('ice'))
        self.assertTrue(wall.receive('fire'))
        g.room.update(g, .01)
        self.assertIn('3-2:shortcut', g.collected)
        g.load_stage(8, persist=False)
        self.assertTrue(g.room.ice_wall.opened)
        self.assertTrue(g.combat.arena.valid(g.room.ice_wall.pos, 14))

    def test_fire_stone_casts_without_arrows_and_melts_frozen_gate(self):
        from geometry import Vec
        g = self.game(7)
        self.assertEqual(g.bag.get('arrow_bundle', 0), 0)
        g.combat.player.pos = Vec(560, 260)
        self.assertTrue(g.combat.dash(Vec(1, 0)))
        for _ in range(10):
            g.combat.update(0.05)
        self.assertTrue(g.combat.element_skill.cast(g.combat, Vec(0, 1), g.frozen_gate.pos))
        for _ in range(40):
            g.combat.update(0.05)
        self.assertTrue(g.frozen_gate.opened)

    def test_blizzard_shelter_and_coat_reduce_slow(self):
        from geometry import Vec
        g=self.game(9);g.combat.player.pos=Vec(500,480)
        g.room.prepare(g);self.assertEqual(g.combat.player.environment_speed,.6)
        g.equipped.add('fur_leather_coat');g.room.prepare(g)
        self.assertEqual(g.combat.player.environment_speed,.9)
        g.combat.player.pos=g.room.shelters[0];g.room.prepare(g)
        self.assertEqual(g.combat.player.environment_speed,1)
