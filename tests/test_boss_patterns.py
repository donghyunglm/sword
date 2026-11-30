import unittest
from combat import Combat
from final_dragon import FinalDragon
from geometry import Arena, Rect, Vec
from region_bosses import BoarLord, RegionBoss


class BossPatternTests(unittest.TestCase):
    def test_boar_lord_stuns_on_rock_collision_and_chains_charge_at_half_hp(self):
        arena = Arena([Rect(460, 320, 80, 80)])
        c = Combat(arena)
        boar = BoarLord(1, Vec(400, 360))
        boar.state, boar.timer, boar.direction = "charge", 0.6, Vec(1, 0)
        boar.update(0.2, c.player, arena)
        self.assertEqual(boar.state, "recover")
        self.assertTrue(boar.wall_stunned)
        self.assertGreaterEqual(boar.timer, 1.4)

        boar2 = BoarLord(2, Vec(300, 260))
        boar2.hp = 5
        boar2.state, boar2.timer, boar2.direction = "charge", 0.05, Vec(1, 0)
        boar2.update(0.06, c.player, Arena())
        self.assertEqual(boar2.state, "tell")
        self.assertEqual(boar2.chain_charge, 1)

    def test_ice_guardian_fires_five_shot_fan_and_knight_fires_three_shot_wave(self):
        c = Combat()
        c.player.pos = Vec(560, 220)
        ice = RegionBoss(1, Vec(560, 440), "ice_guardian")
        ice.state, ice.timer, ice.attack = "tell", 0.01, "breath"
        ice.update(0.02, c.player, c.arena)
        self.assertEqual(ice.state, "attack")
        self.assertEqual(len(ice.shots), 5)

        knight = RegionBoss(2, Vec(560, 440), "knight")
        knight.state, knight.timer, knight.attack = "tell", 0.01, "breath"
        knight.update(0.02, c.player, c.arena)
        self.assertEqual(knight.state, "attack")
        self.assertEqual(len(knight.shots), 3)

    def test_knight_rear_afterimage_shreds_shield_double(self):
        c = Combat()
        knight = RegionBoss(1, Vec(560, 400), "knight")
        knight.direction = Vec(0, -1)
        c.enemies = [knight]
        # Rear origin (above knight who faces down) deals 2 shield damage and emits callout
        c.hit_enemy(knight, "soul", Vec(560, 490))
        self.assertEqual(knight.shield_hp, 6)
        self.assertTrue(any(kind == "rear_break" for kind, _ in c.events))

    def test_final_dragon_never_repeats_same_attack_three_times(self):
        boss = FinalDragon(1, Vec(560, 460))
        boss.rng.seed(7)
        history = [boss._choose_attack() for _ in range(40)]
        for a, b, c in zip(history, history[1:], history[2:]):
            self.assertFalse(a == b == c)

    def test_tutorial_progression_and_stats_tracking(self):
        from campaign import CampaignGame
        g = CampaignGame('.cache/unused-tutorial-test.json')
        g.start_trial(0)
        self.assertEqual(g.tutorial_step, 0)
        g.combat.dash(Vec(1, 0))
        g.update(0.25)
        self.assertEqual(g.tutorial_step, 1)
        g.combat.slash()
        g.update(0.05)
        self.assertEqual(g.tutorial_step, 2)
        g.combat.max_hits = 3
        g.update(0.05)
        self.assertEqual(g.tutorial_step, 3)
        self.assertEqual(g.stats["max_chain"], 3)
        self.assertGreater(g.stats["play_time"], 0)


if __name__ == "__main__":
    unittest.main()
