import unittest
from campaign import CampaignGame
from campaign_renderer import CampaignRenderer
from geometry import Vec
from items import ITEMS, WEAPONS, describe
from quickbar import GEAR_SLOT_POSITIONS


class GearAndTooltipTests(unittest.TestCase):
    def test_every_weapon_and_item_has_complete_tooltip_metadata(self):
        for w in WEAPONS:
            info = describe("weapon:" + w)
            self.assertIsNotNone(info)
            self.assertTrue(info["stats"])
        for k in ITEMS:
            info = describe("item:" + k, equipped=True)
            self.assertIsNotNone(info)
            self.assertTrue(info["stats"])
            self.assertIn("착용 중", info["category"])

    def test_gear_auto_equips_on_pickup_and_boosts_real_stats(self):
        g = CampaignGame('.cache/unused-gear-test.json')
        g.new_game()
        base_speed = g.combat.player.speed
        base_range = g.combat.player.slash_radius
        self.assertIn('item:healing_potion', g.quickslots)

        g.give({'heatproof_gloves': 1, 'fur_leather_coat': 1, 'magic_resist_amulet': 1}, 'gear-pack')
        self.assertEqual(g.equipped, {'heatproof_gloves', 'fur_leather_coat', 'magic_resist_amulet'})
        self.assertAlmostEqual(g.combat.player.speed, base_speed * 1.10)
        self.assertEqual(g.combat.player.slash_radius, base_range + 6.0)
        self.assertEqual(g.combat.fire_cd_bonus, 0.4)
        self.assertEqual(g.combat.burst_gain_mult, 1.25)

        # Clicking the dedicated gear slot toggles unequip -> re-equip cleanly
        g.toggle_inventory()
        r = CampaignRenderer.__new__(CampaignRenderer)
        r.click(g, GEAR_SLOT_POSITIONS[1], 1)  # fur_leather_coat
        self.assertNotIn('fur_leather_coat', g.equipped)
        self.assertAlmostEqual(g.combat.player.speed, base_speed)
        r.click(g, GEAR_SLOT_POSITIONS[1], 1)
        self.assertIn('fur_leather_coat', g.equipped)

    def test_hover_detection_finds_gear_slot_and_quickslot(self):
        g = CampaignGame('.cache/unused-hover-test.json')
        g.start_trial(14)
        g.toggle_inventory()
        r = CampaignRenderer.__new__(CampaignRenderer)
        g.pointer_pos = GEAR_SLOT_POSITIONS[0]
        self.assertEqual(r.hovered_token(g), 'item:heatproof_gloves')
        g.pointer_pos = Vec(64, 608)
        self.assertEqual(r.hovered_token(g), g.quickslots[0])

    def test_echo_shard_charges_burst_empowers_afterimage_and_skips_wheel_cycle(self):
        g = CampaignGame('.cache/unused-echo-test.json')
        g.new_game()
        g.give({'echo_shard': 2}, 'echo-reward')
        self.assertIn('item:echo_shard', g.quickslots)
        slot = g.quickslots.index('item:echo_shard')
        # Wheel cycling should not trigger consumables
        g.cycle_item(1)
        self.assertEqual(g.bag['echo_shard'], 2)
        self.assertEqual(g.combat.burst_gauge, 0.0)
        # Using echo_shard via quickslot charges Q gauge +50% and enables prism
        self.assertTrue(g.select_item(slot))
        self.assertEqual(g.bag['echo_shard'], 1)
        self.assertEqual(g.combat.burst_gauge, 50.0)
        self.assertTrue(g.combat.prism)
        # Wearing magic_resist_amulet boosts shard charge by +25% (capped at 100)
        g.give({'magic_resist_amulet': 1}, 'amulet-reward')
        self.assertTrue(g.use_echo_shard())
        self.assertEqual(g.bag['echo_shard'], 0)
        self.assertEqual(g.combat.burst_gauge, 100.0)

    def test_hp_100_damage_scaling_drain_bar_and_legacy_save_migration(self):
        import json
        from pathlib import Path
        from campaign_save import read
        g = CampaignGame('.cache/unused-hp100.json')
        g.new_game()
        p = g.combat.player
        self.assertEqual(p.hp, 100)
        self.assertEqual(p.max_hp, 100)
        self.assertTrue(p.hurt(28))
        self.assertEqual(p.hp, 72)
        self.assertEqual(p.display_hp, 100.0)
        g.combat.update(0.2)
        self.assertLess(p.display_hp, 100.0)
        self.assertGreater(p.display_hp, 72.0)
        # Legacy 6-heart save (hp=3 without hp_scale) migrates cleanly to hp=50
        snap = g.snapshot('hub')
        snap.pop('hp_scale', None)
        snap['hp'] = 3
        path = Path('.cache/legacy-hp6-test.json')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(snap, ensure_ascii=False), encoding='utf-8')
        loaded, notice = read(path)
        self.assertEqual(notice, '')
        self.assertEqual(loaded['hp'], 50)
        self.assertEqual(loaded['hp_scale'], 100)


if __name__ == '__main__':
    unittest.main()
