import unittest
from afterimage import Trail
from combat import Combat
from final_dragon import FinalDragon
from geometry import Vec


class CombatSkillsTests(unittest.TestCase):
    def test_three_hit_basic_combo_escalates_and_finisher_deals_bonus_damage(self):
        c = Combat()
        c.player.pos = Vec(500, 320)
        c.player.facing = Vec(1, 0)
        boar = c.spawn("boar", Vec(565, 320))
        boar.hp = 6
        boar.attack_wait = 20

        self.assertTrue(c.basic_attack())
        self.assertEqual(c.combo_step, 1)
        for _ in range(36):
            c.update(1 / 120)
        c.player.cooldown = 0

        self.assertTrue(c.basic_attack())
        self.assertEqual(c.combo_step, 2)
        for _ in range(36):
            c.update(1 / 120)
        c.player.cooldown = 0

        hp_before = boar.hp
        self.assertTrue(c.basic_attack())
        self.assertEqual(c.combo_step, 3)
        self.assertTrue(any(k == "combo_finish" for k, _ in c.events))
        for _ in range(12):
            c.update(1 / 120)
        self.assertEqual(boar.hp, hp_before - 2)

    def test_ice_shockwave_piercing_spear_and_fire_melt_explosion(self):
        c = Combat()
        c.element = "ice"
        w1 = c.spawn("boar", Vec(450, 360))
        w2 = c.spawn("boar", Vec(450, 440))
        w1.hp = w2.hp = 5
        w1.attack_wait = w2.attack_wait = 20

        c.trail = Trail(Vec(450, 260), Vec(1, 0), 3.0, "ice")
        c.trail.record(Vec(500, 260))
        self.assertTrue(c.element_skill.cast(c, Vec(0, 1), Vec(450, 500)))
        for _ in range(60):
            c.update(1 / 120)
        # Ice spear pierced both aligned enemies and froze them
        self.assertLess(w1.hp, 5)
        self.assertLess(w2.hp, 5)
        self.assertGreater(w1.slow_left, 0)

        # Follow up with Fire to trigger Melt (+2) + fire splash!
        c.element = "fire"
        c.element_skill.cooldown = 0
        c.element_skill.pending.clear()
        c.element_skill.bolts.clear()
        c.trail = Trail(Vec(450, 260), Vec(1, 0), 3.0, "fire")
        c.trail.record(Vec(455, 260))
        hp_w1 = w1.hp
        self.assertTrue(c.element_skill.cast(c, Vec(0, 1), w1.pos))
        for _ in range(50):
            c.update(1 / 120)
        self.assertTrue(any(k == "melt_burst" for k, _ in c.events))
        self.assertTrue(any(k == "fire_blast" for k, _ in c.events))
        self.assertLessEqual(w1.hp, hp_w1 - 3)

    def test_q_afterimage_burst_requires_full_gauge_cleaves_and_shreds_boss_shield(self):
        c = Combat()
        c.player.pos = Vec(360, 340)
        self.assertFalse(c.afterimage_burst(Vec(1, 0)))

        wolf = c.spawn("wolf", Vec(460, 340))
        dragon = FinalDragon(99, Vec(560, 340))
        c.enemies.append(dragon)
        c.burst_gauge = 100.0
        self.assertTrue(c.afterimage_burst(Vec(1, 0)))
        self.assertEqual(c.burst_gauge, 0.0)
        self.assertNotIn(wolf, c.enemies)
        self.assertEqual(dragon.shield_hp, 4)
        self.assertTrue(c.burst_lines)
        self.assertTrue(any(k == "burst_slash" for k, _ in c.events))


if __name__ == "__main__":
    unittest.main()
