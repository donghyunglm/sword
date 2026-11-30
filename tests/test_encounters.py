import unittest
from campaign import CampaignGame
from encounters import GROUPS


class EncounterTests(unittest.TestCase):
    def test_expanded_waves_support_multihit_chains_within_cap(self):
        total = sum(len(g) for waves in GROUPS.values() for g in waves)
        self.assertGreaterEqual(total, 100)
        self.assertTrue(all(len(g) >= 4 for waves in GROUPS.values() for g in waves))
        self.assertTrue(all(max(map(len, groups)) <= 5 for groups in GROUPS.values()))

    def test_all_waves_respect_cap_warn_and_reinforce_when_one_left(self):
        g = CampaignGame('.cache/unused-encounter.json')
        for index in GROUPS:
            g.start_trial(index)
            g.update(.01)
            self.assertTrue(g.pending_wave)
            self.assertFalse(g.combat.enemies)
            g.update(.6)
            self.assertLessEqual(len(g.combat.enemies), g.stage['wave_cap'])
            self.assertEqual(g.wave_index, 1)
            g.update(.1)
            self.assertEqual(g.wave_index, 1)
            for enemy in g.combat.enemies:
                self.assertTrue(g.combat.arena.valid(enemy.pos, enemy.radius), index)
            # 1마리만 남으면 다음 무리가 자연스럽게 이어서 진입한다.
            g.combat.enemies = g.combat.enemies[:1]
            g.update(.01)
            self.assertTrue(g.pending_wave)
            g.update(.7)
            self.assertEqual(g.wave_index, 2)


if __name__ == '__main__':
    unittest.main()
