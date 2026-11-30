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
