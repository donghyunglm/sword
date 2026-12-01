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

    def test_stage_layouts_keep_props_valid_and_block_cliffs(self):
        for index in range(15):
            g = CampaignGame('.cache/unused-layout-test.json')
            g.start_trial(index)
            arena = g.combat.arena
            self.assertTrue(arena.valid(g.combat.player.pos, g.combat.player.radius), index)
            for box in g.chests:
                self.assertTrue(arena.valid(Vec(*box['pos']), 12), (index, box['id']))
            for shelter in g.room.shelters:
                self.assertTrue(arena.valid(shelter, 14), (index, shelter))
            for _, device, _ in g.room.controls:
                self.assertTrue(arena.valid(device.pos, 14), (index, device.pos))
        # 2-3 오른쪽 절벽과 왼쪽 바깥 회랑은 이동 불가
        g23 = CampaignGame('.cache/unused-layout-test.json'); g23.start_trial(5)
        self.assertFalse(g23.combat.arena.valid(Vec(930, 350), 14))
        self.assertFalse(g23.combat.arena.valid(Vec(150, 350), 14))
        # 3-2 중앙 상단 절벽은 이동 불가
        g32 = CampaignGame('.cache/unused-layout-test.json'); g32.start_trial(8)
        self.assertFalse(g32.combat.arena.valid(Vec(650, 480), 14))
        # 3-3 눈보라 길은 S자 흙길을 따라 이동 가능하고 북쪽 절벽은 불가
        g33 = CampaignGame('.cache/unused-layout-test.json'); g33.start_trial(9)
        self.assertTrue(g33.combat.arena.valid(Vec(295, 255), 14))
        self.assertTrue(g33.combat.arena.valid(Vec(815, 460), 14))
        self.assertFalse(g33.combat.arena.valid(Vec(500, 500), 14))
        # 2-2 무너진 병영은 서 있는 석벽을 대시로 관통할 수 없고 문틈 통로는 열려 있다
        g22 = CampaignGame('.cache/unused-layout-test.json'); g22.start_trial(4)
        g22.combat.player.pos = Vec(360, 380)
        self.assertTrue(g22.combat.dash(Vec(0, 1)))
        for _ in range(30):
            g22.combat.update(1 / 120)
        self.assertLess(g22.combat.player.pos.y, 414)
        self.assertTrue(g22.combat.arena.valid(Vec(395, 285), 14))  # 하단 좌측 문틈 개방


if __name__ == '__main__':
    unittest.main()
