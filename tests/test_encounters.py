import unittest
from collections import Counter
from campaign_data import STAGES
from campaign import CampaignGame
from encounters import GROUPS


class EncounterTests(unittest.TestCase):
    def test_proposal_has_sixty_normal_enemies(self):
        self.assertEqual(sum(len(g) for waves in GROUPS.values() for g in waves), 60)
        self.assertTrue(all(max(map(len, groups)) <= 4 for groups in GROUPS.values()))

    def test_all_waves_respect_cap_warn_and_wait_until_clear(self):
        g = CampaignGame('.cache/unused-encounter.json')
        for index in GROUPS:
            g.start_trial(index)
            g.update(.01)
            self.assertTrue(g.pending_wave)
            self.assertFalse(g.combat.enemies)
            g.update(.9)
            self.assertLessEqual(len(g.combat.enemies), g.stage['wave_cap'])
            self.assertEqual(g.wave_index, 1)
            g.update(.1)
            self.assertEqual(g.wave_index, 1)
            for enemy in g.combat.enemies:
                self.assertTrue(g.combat.arena.valid(enemy.pos, enemy.radius), index)
            g.combat.enemies.clear()
            g.update(.01);g.update(.9)
            self.assertEqual(g.wave_index, 2)
