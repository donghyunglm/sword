import unittest
from campaign import CampaignGame
from cutscenes import OPENING_SCENES, ENDING_SCENES, CHAPTER_SCENES


class CutsceneTests(unittest.TestCase):
    def test_opening_cutscene_typewriter_advance_and_hub_transition(self):
        g = CampaignGame('.cache/unused-cutscene-test.json')
        g.trial = True
        g.new_game(show_opening=True)
        self.assertEqual(g.mode, 'opening')
        self.assertIsNotNone(g.cutscene)
        g.update(0.1)
        self.assertFalse(g.cutscene.fully_revealed)
        # 첫 입력은 현재 대사를 완성하고 장면은 유지한다.
        g.advance_cutscene()
        self.assertTrue(g.cutscene.fully_revealed)
        self.assertEqual(g.cutscene.index, 0)
        # 남은 장면을 모두 넘기면 거점으로 진입한다.
        for expected in range(1, len(OPENING_SCENES)):
            g.advance_cutscene()
            self.assertEqual(g.cutscene.index, expected)
            g.advance_cutscene()  # 대사 완성
        g.advance_cutscene()
        self.assertEqual(g.mode, 'hub')
        self.assertIsNone(g.cutscene)

    def test_opening_skip_goes_straight_to_hub(self):
        g = CampaignGame('.cache/unused-cutscene-test.json')
        g.new_game(show_opening=True)
        self.assertEqual(g.mode, 'opening')
        self.assertTrue(g.skip_cutscene())
        self.assertEqual(g.mode, 'hub')

    def test_clearing_final_stage_plays_ending_then_victory_summary(self):
        g = CampaignGame('.cache/unused-cutscene-test.json')
        g.start_trial(14)
        g.gate_open = True
        g.combat.enemies = []
        self.assertTrue(g.enter_gate())
        self.assertEqual(g.mode, 'ending')
        self.assertEqual(len(g.cutscene.scenes), len(ENDING_SCENES))
        self.assertTrue(g.skip_cutscene())
        self.assertEqual(g.mode, 'victory')
        self.assertIsNone(g.cutscene)

    def test_first_region_entry_plays_seasonal_battle_cutscene_once(self):
        g = CampaignGame('.cache/unused-chapter-cutscene.json')
        g.new_game()
        g.cleared = [0, 1, 2]
        g.map_region = 1
        self.assertTrue(g.launch_region())
        self.assertEqual(g.mode, 'chapter')
        self.assertEqual(g.cutscene.kind, 'chapter_2')
        self.assertEqual(len(g.cutscene.scenes), len(CHAPTER_SCENES['chapter_2']))
        self.assertTrue(g.skip_cutscene())
        self.assertEqual(g.mode, 'play')
        self.assertEqual(g.index, 3)
        # Re-entering the same region should go straight to play without replaying
        g.enter_hub()
        g.map_region = 1
        self.assertTrue(g.launch_region())
        self.assertEqual(g.mode, 'play')
        self.assertEqual(g.index, 3)


if __name__ == '__main__':
    unittest.main()
