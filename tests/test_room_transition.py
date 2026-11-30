import unittest
from campaign import CampaignGame
from geometry import Vec


class RoomTransitionTests(unittest.TestCase):
    def game(self, index):
        g = CampaignGame('.cache/unused-room-test.json')
        g.start_trial(index)
        g.gate_open = True
        g.combat.enemies = []
        g.wave_index = len(g.stage['waves'])
        return g

    def test_exit_loads_next_room_without_holding_forward(self):
        g = self.game(0)
        self.assertTrue(g.enter_gate())
        self.assertEqual(g.mode, 'transit')
        g.update(.2, Vec(0, -1))
        self.assertEqual(g.index, 0)
        g.update(.16)
        self.assertEqual((g.mode, g.index), ('play', 1))
        self.assertEqual(g.combat.player.pos, Vec(*g.stage['start']))

    def test_region_boss_returns_to_hub(self):
        g = self.game(2)
        self.assertTrue(g.enter_gate())
        self.assertEqual(g.mode, 'hub')
        self.assertEqual(g.next_stage, 3)

    def test_transition_does_not_interrupt_pickup(self):
        g = self.game(0)
        g.begin_pickup({'id': 'test', 'pos': g.combat.player.pos, 'loot': {'healing_potion': 1}, 'group': 'test', 'keys': ['healing_potion']})
        self.assertFalse(g.enter_gate())

    def test_every_nonfinal_room_enters_valid_next_room(self):
        for index in range(14):
            if index in (2, 6, 10): continue
            g = self.game(index)
            g.enter_gate(); g.update(.36)
            self.assertEqual(g.index, index + 1)
            self.assertEqual(g.mode, 'play')


if __name__ == '__main__':
    unittest.main()
