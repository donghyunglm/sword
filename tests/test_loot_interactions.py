import unittest
from campaign import CampaignGame
from geometry import Vec
from loot import display_position, landed, visible
from interactions import forge_hit_count, forge_spark_age


class LootTests(unittest.TestCase):
    def game(self, index=3):
        g = CampaignGame('.cache/unused-loot-test.json')
        g.start_trial(index)
        g.combat.enemies = []
        g.wave_index = len(g.stage['waves'])
        g._boss = None
        return g

    def open_box(self, g):
        box = g.chests[0]
        g.combat.player.pos = Vec(*box['pos'])
        self.assertTrue(g.interact())
        return box

    def test_opening_does_not_grant_items_and_flight_cannot_be_picked(self):
        g = self.game()
        before = dict(g.bag)
        self.open_box(g)
        self.assertEqual(g.bag, before)
        self.assertEqual(len(g.drops), 2)
        drop = g.drops[0]
        self.assertFalse(visible(drop))
        g.update(.4)
        self.assertTrue(visible(drop))
        self.assertFalse(landed(drop))
        self.assertNotEqual(display_position(drop), drop['pos'])
        self.assertIsNone(g.pickup)
        self.assertFalse(g.interact())
        g.update(.4)
        self.assertTrue(landed(drop))
        self.assertEqual(display_position(drop), drop['pos'])
        self.assertTrue(g.combat.arena.valid(drop['pos'], 10))

    def test_pickup_contact_grants_once_and_blocks_walk_dash_attack(self):
        g = self.game()
        self.open_box(g)
        g.update(.8)
        drop = g.drops[0]
        g.combat.player.pos = drop['pos']
        key, count = next(iter(drop['loot'].items()))
        old = g.bag.get(key, 0)
        self.assertTrue(g.interact())
        self.assertFalse(g.interact())
        self.assertFalse(g.combat.dash(Vec(1, 0)))
        self.assertFalse(g.combat.basic_attack())
        origin = g.combat.player.pos
        g.update(.1, Vec(1, 0))
        self.assertEqual(g.combat.player.pos, origin)
        self.assertEqual(g.bag.get(key, 0), old)
        g.update(.15)
        self.assertEqual(g.bag[key], old + count)
        g.update(.3)
        self.assertIsNone(g.pickup)
        self.assertEqual(g.bag[key], old + count)

    def test_partial_pickup_restores_only_remaining_items(self):
        g = self.game()
        box = self.open_box(g)
        g.update(.8)
        g.combat.player.pos = g.drops[0]['pos']
        g.interact(); g.update(.5)
        remaining = g.drops[0]['id']
        data = g.snapshot()
        restored = self.game()
        restored._restore_bag(data)
        restored.load_stage(data['stage'], persist=False)
        self.assertEqual([d['id'] for d in restored.drops], [remaining])
        self.assertIn(box['id'], restored.opened)
        restored.combat.player.pos = restored.drops[0]['pos']
        restored.interact(); restored.update(.5)
        self.assertIn(box['id'], restored.collected)
        self.assertFalse(restored.drops)

    def test_boss_does_not_respawn_when_unclaimed_loot_is_restored(self):
        g = self.game(6)
        g.load_stage(6, persist=False)
        g._boss.hp = 0
        g.update(.01)
        self.assertTrue(g.drops)
        data = g.snapshot()
        restored = self.game(6)
        restored._restore_bag(data)
        restored.load_stage(6, persist=False)
        self.assertIsNone(restored._boss)
        self.assertEqual(len(restored.drops), 1)
        self.assertIn('flame_core', restored.drops[0]['loot'])

    def test_legacy_opened_and_collected_chest_stays_empty(self):
        g = self.game()
        box = g.chests[0]
        g.opened.add(box['id']); g.collected.add(box['id'])
        g.load_stage(3, persist=False)
        self.assertFalse(g.drops)

    def test_forge_impact_matches_sheet_frame_and_sparks_expire(self):
        self.assertEqual(forge_hit_count(.39), 0)
        self.assertEqual(forge_hit_count(.4), 1)
        self.assertEqual(forge_hit_count(1.2), 2)
        self.assertAlmostEqual(forge_spark_age(1.23), .03)
        self.assertGreater(forge_spark_age(.75), .3)


if __name__ == '__main__':
    unittest.main()
