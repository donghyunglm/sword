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

    def test_bulwark_deflects_frontal_hit_and_breaks_from_behind(self):
        from geometry import Vec
        from enemy import Enemy
        g = CampaignGame('.cache/unused-bulwark.json')
        g.start_trial(8)
        g.combat.enemies.clear()
        b = Enemy.make(99, 'bulwark', Vec(560, 360))
        b.direction = Vec(0, -1)
        g.combat.enemies.append(b)
        # 정면 공격은 방패에 막혀 피해 0 + shield_hit
        self.assertFalse(g.combat.hit_enemy(b, None, Vec(560, 260)))
        self.assertEqual(b.hp, 4)
        self.assertTrue(any(ev == 'shield_hit' for ev, _ in g.combat.events))
        # 배후 공격은 방패 파쇄 + 2피해 + 경직(recover)
        g.combat.events.clear()
        self.assertTrue(g.combat.hit_enemy(b, None, Vec(560, 460)))
        self.assertEqual(b.hp, 2)
        self.assertEqual(b.state, 'recover')
        self.assertTrue(any(ev == 'rear_break' for ev, _ in g.combat.events))

    def test_audio_volume_adjust_and_no_em_dash_in_cutscenes(self):
        from audio import Audio
        import cutscenes
        a = Audio(None, enabled=False)
        self.assertEqual(a.adjust_volume(-0.2), 0.55)
        self.assertTrue(a.enabled)
        self.assertEqual(a.adjust_volume(1.0), 1.0)
        self.assertEqual(a.adjust_volume(-2.0), 0.0)
        for group in (cutscenes.OPENING_SCENES, cutscenes.ENDING_SCENES, *cutscenes.CHAPTER_SCENES.values()):
            for scene in group:
                self.assertNotIn('\u2014', scene['title'])
                for line in scene['lines']:
                    self.assertNotIn('\u2014', line)


if __name__ == '__main__':
    unittest.main()
