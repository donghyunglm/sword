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


if __name__ == '__main__':
    unittest.main()
