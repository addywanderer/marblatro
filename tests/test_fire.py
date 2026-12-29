"""The marble-box fire: a heat-field simulation drawn in flat solid colours.

The fire is a low-resolution heat field carried upward by a divergence-free
curl flow and cooled as it rises (see fire.py). Its pixels are always the same
two solid, opaque colours as the game's other fire — the orange body and the
yellow core — and its waves/flow run at a faster flicker tempo.
"""

from tests.game_test_case import *


class FirePaletteTests(unittest.TestCase):
    def test_the_palette_uses_only_the_games_two_solid_fire_colours(self):
        palette = main.fire.PALETTE_RGBA
        self.assertEqual(palette.shape, (256, 4))
        self.assertEqual(int(palette[0, 3]), 0)
        body = tuple(main.FIRE_BODY_COLOR)
        core = tuple(main.FIRE_CORE_COLOR)
        visible = {tuple(int(channel) for channel in row[:3])
                   for row in palette if int(row[3]) > 0}
        self.assertEqual(visible, {body, core})
        for row in palette:
            self.assertIn(int(row[3]), (0, 255))
        self.assertEqual(
            tuple(int(channel) for channel in palette[24, :3]), body)
        self.assertEqual(
            tuple(int(channel) for channel in palette[200, :3]), core)


class FireSimulationTests(GameTestCase):
    def _lit(self, frames=30, intensity=2.0):
        self.game.fire_intensity = intensity
        for _ in range(frames):
            main.fire.update(self.game, main.DT)
        return self.game._fire_sim

    def _draw_band(self, rect):
        old_screen = self.game.screen
        surface = pygame.Surface(old_screen.get_size())
        surface.fill((0, 0, 0))
        self.game.screen = surface
        try:
            main.fire.draw(self.game)
            return [[tuple(surface.get_at((x, y)))[:3]
                     for x in range(rect.left, rect.right)]
                    for y in range(rect.top, rect.bottom)]
        finally:
            self.game.screen = old_screen

    def test_the_bottom_seeds_a_rising_heat_field(self):
        sim = self._lit()
        self.assertIsNotNone(sim)
        self.assertEqual(sim.heat.shape[1], sim.cols)
        self.assertTrue(sim.is_active())
        self.assertGreater(float(sim.heat[-1].max()), 0.25)
        above_source = sim.heat[:-1].max(axis=1)
        self.assertGreater(float(above_source[-10:].max()), 0.05)
        self.assertGreaterEqual(float(sim.heat.min()), 0.0)
        self.assertLessEqual(float(sim.heat.max()), 1.0)
        self.assertGreaterEqual(float(sim.heat[-1].max()),
                                float(sim.heat[0].max()))

    def test_the_fire_is_animated_by_its_fixed_step_and_uses_its_own_rng(self):
        sim = self._lit(frames=5)
        first = sim.heat.copy()
        state = random.getstate()
        main.fire.update(self.game, main.DT)
        self.assertEqual(random.getstate(), state)
        self.assertFalse(np.array_equal(first, sim.heat))

    def test_a_redraw_does_not_advance_the_simulation(self):
        sim = self._lit(frames=20)
        before = sim.heat.copy()
        old_screen = self.game.screen
        surface = pygame.Surface(old_screen.get_size())
        surface.fill((0, 0, 0))
        self.game.screen = surface
        try:
            main.fire.draw(self.game)
            first = pygame.image.tobytes(surface, "RGB")
            surface.fill((0, 0, 0))
            main.fire.draw(self.game)
            second = pygame.image.tobytes(surface, "RGB")
        finally:
            self.game.screen = old_screen
        self.assertTrue(np.array_equal(sim.heat, before))
        self.assertEqual(first, second)

    def test_painted_pixels_are_only_the_two_solid_fire_colours(self):
        self._lit()
        view = self.game.render_rect()
        band = self._draw_band(pygame.Rect(view.left, view.bottom - 60,
                                          view.width, 60))
        colours = {pixel for row in band for pixel in row}
        self.assertIn(tuple(main.FIRE_BODY_COLOR), colours)
        self.assertIn(tuple(main.FIRE_CORE_COLOR), colours)
        self.assertLessEqual(
            colours, {(0, 0, 0), tuple(main.FIRE_BODY_COLOR),
                      tuple(main.FIRE_CORE_COLOR)})

    def test_the_fire_flickers_faster_than_the_old_realistic_simulation(self):
        self.assertGreater(main.fire.FIRE_FLICKER_SPEED, 1.0)
        self._lit(frames=10)
        view = self.game.render_rect()
        rect = pygame.Rect(view.left, view.bottom - 60, view.width, 60)
        first = self._draw_band(rect)
        main.fire.update(self.game, 0.05)
        second = self._draw_band(rect)
        self.assertNotEqual(first, second)

    def test_the_fire_stays_on_the_bottom_and_cools_to_nothing(self):
        self.game.fire_intensity = 2.0
        for _ in range(20):
            main.fire.update(self.game, main.DT)
        old_screen = self.game.screen
        surface = pygame.Surface(old_screen.get_size())
        surface.fill((10, 10, 10))
        self.game.screen = surface
        try:
            main.fire.draw(self.game)
            self.assertEqual(surface.get_at((600, 100))[:3], (10, 10, 10))
            bottom = surface.subsurface(
                pygame.Rect(0, surface.get_height() - 30,
                            surface.get_width(), 30))
            self.assertNotEqual(
                pygame.image.tobytes(bottom, "RGB"),
                bytes((10, 10, 10)) * (bottom.get_width() * bottom.get_height()))
        finally:
            self.game.screen = old_screen

        self.game.fire_intensity = 0.0
        for _ in range(80):
            main.fire.update(self.game, 0.05)
        sim = self.game._fire_sim
        self.assertFalse(sim.is_active())
        self.assertLess(float(sim.heat.max()), 0.02)

    def test_update_fire_drives_the_simulation_from_the_score(self):
        self.game.run_active = True
        self.game.required_score = 1000
        self.game.score_total = 2000
        self.game.fire_intensity = 0.0
        self.game._fire_sim = None
        self.game._update_fire(0.05)
        self.assertGreater(self.game.fire_intensity, 0.0)
        self.assertIsNotNone(self.game._fire_sim)
        self.assertGreater(float(self.game._fire_sim.heat.max()), 0.0)