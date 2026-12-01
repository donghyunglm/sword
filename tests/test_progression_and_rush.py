import unittest
from campaign import CampaignGame, BOSS_RUSH_STAGES
from campaign_save import validate
from geometry import Vec


class ProgressionAndBossRushTests(unittest.TestCase):
    def test_stage_rank_evaluation_echo_dust_and_replay_region(self):
        g = CampaignGame('.cache/unused-rank-test.json')
        g.new_game()
        g.load_stage(0, persist=False)
        g.combat.enemies = []
        g.combat.max_hits = 3
        g.combat.elapsed = 18.0
        g.gate_open = True
        self.assertTrue(g.enter_gate())
        self.assertEqual(g.stage_ranks['0'], 'S')
        self.assertGreaterEqual(g.bag.get('echo_dust', 0), 24)
        self.assertEqual(g.bag.get('echo_shard', 0), 1)
        # Complete region 1 and verify replay is allowed and respawns boss
        g.cleared = [0, 1, 2]
        g.collected.add('1-3:defeated')
        g.enter_hub()
        g.map_region = 0
        self.assertEqual(g.region_reason(0), '')
        self.assertTrue(g.is_region_cleared(0))
        self.assertTrue(g.launch_region())
        self.assertEqual(g.replaying_region, 0)
        self.assertEqual(g.index, 0)
        g.load_stage(2, persist=False)
        self.assertIsNotNone(g._boss)

    def test_forge_sword_upgrades_echo_seals_and_save_schema(self):
        g = CampaignGame('.cache/unused-forge-up.json')
        g.new_game()
        g.bag['echo_dust'] = 200
        self.assertTrue(g.upgrade_weapon('1'))
        self.assertEqual(g.weapon_levels['1'], 1)
        self.assertEqual(g.combat.player.max_hp, 110)
        self.assertTrue(g.toggle_or_unlock_seal('gale'))
        self.assertIn('gale', g.unlocked_seals)
        self.assertEqual(g.active_seal, 'gale')
        self.assertEqual(g.combat.active_seal, 'gale')
        # Nova seal triggers shockwave on chain slash finish
        self.assertTrue(g.toggle_or_unlock_seal('nova'))
        self.assertEqual(g.active_seal, 'nova')
        g.load_stage(0, persist=False)
        self.assertEqual(g.combat.player.max_hp, 110)
        e = g.combat.spawn('boar', Vec(560, 320))
        e.hp = 4
        self.assertTrue(g.combat.dash(Vec(0, 1)))
        for _ in range(30):
            g.combat.update(1 / 60)
        self.assertTrue(g.combat.slash())
        for _ in range(40):
            g.combat.update(1 / 60)
        self.assertTrue(any(ev[0] == 'fire_blast' for ev in g.combat.events))
        # Save schema validates all new progression fields
        snap = g.snapshot('hub')
        validate(snap)

    def test_boss_rush_five_boss_flow_boons_and_record_save(self):
        g = CampaignGame('.cache/unused-rush.json')
        g.new_game()
        orig_bag = dict(g.bag)
        self.assertTrue(g.start_boss_rush())
        self.assertTrue(g.rush_active)
        self.assertEqual(g.index, BOSS_RUSH_STAGES[0])
        self.assertEqual(g.available_weapons(g.index), (1, 2, 3))
        for step in range(len(BOSS_RUSH_STAGES)):
            g.combat.elapsed = 12.0
            g.combat.enemies = []
            g.gate_open = True
            self.assertTrue(g.enter_gate())
            if step + 1 < len(BOSS_RUSH_STAGES):
                self.assertEqual(g.mode, 'rush_rest')
                self.assertTrue(g.choose_rush_boon(step % 3))
                self.assertEqual(g.mode, 'play')
                self.assertEqual(g.index, BOSS_RUSH_STAGES[step + 1])
        self.assertEqual(g.mode, 'rush_victory')
        self.assertFalse(g.rush_active)
        self.assertEqual(g.boss_rush['clears'], 1)
        self.assertAlmostEqual(g.boss_rush['best_time'], 60.0)
        # Campaign bag preserved + victory rewards granted (without keeping temporary stones)
        self.assertNotIn('fire_stone', g.bag)
        self.assertEqual(g.bag.get('echo_dust', 0), orig_bag.get('echo_dust', 0) + 60)
        self.assertEqual(g.bag.get('echo_shard', 0), orig_bag.get('echo_shard', 0) + 2)
        validate(g.snapshot('hub'))


if __name__ == '__main__':
    unittest.main()
