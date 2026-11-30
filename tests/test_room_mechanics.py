import unittest
from campaign import CampaignGame


class RoomMechanicsTests(unittest.TestCase):
    def game(self, index):
        g = CampaignGame('.cache/unused-mechanics.json');g.start_trial(index)
        return g

    def test_vents_can_be_disabled_and_weaken_next_boss(self):
        g = self.game(5)
        self.assertEqual(len(g.room.controls), 2)
        for marker, device, vent in g.room.controls:
            g.combat.player.pos = device.pos
            self.assertTrue(g.interact())
            self.assertIn(marker, g.collected)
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

    def test_gate_ammo_can_refill_only_to_six_before_gate_opens(self):
        from geometry import Vec
        g = self.game(7);g.bag['arrow_bundle']=g.combat.arrows=0
        g.combat.player.pos=Vec(360,260)
        self.assertTrue(g.interact())
        self.assertEqual(g.combat.arrows,6)
        g.frozen_gate.receive('fire');g.bag['arrow_bundle']=g.combat.arrows=0
        self.assertFalse(g.room.interact(g))

    def test_blizzard_shelter_and_coat_reduce_slow(self):
        from geometry import Vec
        g=self.game(9);g.combat.player.pos=Vec(500,480)
        g.room.prepare(g);self.assertEqual(g.combat.player.environment_speed,.6)
        g.equipped.add('fur_leather_coat');g.room.prepare(g)
        self.assertEqual(g.combat.player.environment_speed,.9)
        g.combat.player.pos=g.room.shelters[0];g.room.prepare(g)
        self.assertEqual(g.combat.player.environment_speed,1)
