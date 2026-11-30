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

    def test_arena_blocks_upper_wall_during_combat_and_opens_doorway_on_clear(self):
        for index in range(15):
            g = CampaignGame('.cache/unused-bounds-test.json')
            g.start_trial(index)
            arena = g.combat.arena
            self.assertTrue(arena.valid(g.combat.player.pos, g.combat.player.radius), index)
            self.assertFalse(arena.valid(Vec(560, 560), 16), index)
            self.assertFalse(arena.valid(Vec(200, 560), 16), index)
        g = CampaignGame('.cache/unused-bounds-test.json')
        g.start_trial(0)
        g.combat.enemies = []
        g.wave_index = len(g.stage['waves'])
        g.update(.02)
        self.assertTrue(g.gate_open)
        self.assertTrue(g.combat.arena.exit_open)
        self.assertTrue(g.combat.arena.valid(Vec(560, 560), g.combat.player.radius))
        self.assertFalse(g.combat.arena.valid(Vec(200, 560), g.combat.player.radius))


if __name__ == '__main__':
    unittest.main()
