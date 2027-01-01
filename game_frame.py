"""The frame itself: update, autosave, achievements and pop-ups."""


import numpy as np

import achievements
import save_system
from components import (
    Effect,
    Trial,
)
from config import *
from marble import Marble, _configure_marble_type
from physics import UNBOUNDED
from rolling import *
from ui import Popup, TrailParticle


class FrameMixin:
    """The frame itself: update, autosave, achievements and pop-ups."""


    def _tick_autosave(self, dt):
        """Autosave to the current slot every AUTOSAVE_INTERVAL seconds.

        The game otherwise writes a save only when the player asks (P) or
        quits, so a long session — and a crash — can cost everything since the
        last one. The clock runs while the game is being PLAYED: update()
        returns early on the title screen and the full-screen tabs, and a game
        with no slot chosen (the title-screen game itself, a test's bare Game)
        is never written anywhere.

        The save is SILENT: the autosave is not something the player did, and a
        message every 30 seconds would sit over the shop. It is also only taken
        while no marble is FLYING and no finished run is waiting for its
        CONTINUE choice (see _autosave_ready) — but it never RESETS
        anything. A run is rolled more than once now (see Game.start_roll), so
        the phase between its rolls is the build phase and is exactly the state
        to save: its banked score, its damaged enemies, its spent marbles and its
        resource gains all ride through (user report: "when the game autosaves,
        it resets the run").
        """
        if self.save_slot is None:
            return
        self.autosave_timer += dt
        if self.autosave_timer < AUTOSAVE_INTERVAL:
            return
        if not self._autosave_ready():
            return
        self.autosave_timer = 0.0
        save_system.save_game(self, announce=False)

    def _autosave_ready(self):
        """True when the game is in a state an autosave may capture.

        The build phase between rolls and between runs: a marble in flight is
        being played, and a finished run awaiting CONTINUE holds a result
        the player has not committed yet — a timer must never take either away.
        A run that is merely BETWEEN its rolls is already in this state, and its
        progress is exactly what the save keeps (see _tick_autosave).
        """
        return not self.run_active and not self.awaiting_after_run

    def _roll_dt(self):
        """The simulation step for a roll at the selected roll speed."""
        speed = max(0.0, float(getattr(self, "roll_speed", DEFAULT_ROLL_SPEED)))
        return DT * speed

    def toggle_roll_speed(self):
        """Cycle the roll-speed toggle through ROLL_SPEED_VALUES."""
        speeds = ROLL_SPEED_VALUES
        try:
            index = speeds.index(float(self.roll_speed))
        except (AttributeError, ValueError):
            index = speeds.index(DEFAULT_ROLL_SPEED)
        self.roll_speed = speeds[(index + 1) % len(speeds)]
        self._set_shop_message(f"Roll speed {self.roll_speed:g}x")
        return self.roll_speed

    def update(self):
        if (self.title_screen or self.achievements_open or self.marble_selecting
                or self.upgrades_open or self.collection_open):
            return
        self._tick_autosave(DT)
        self._check_modifier_tutorial()
        # The board's drifting dust runs on the game's own clock (see
        # ui._draw_dust): a frame that was played moves it on, a redraw does
        # not.
        self.dust_time += DT
        # The top bar's marble COLUMN: it is a view of the tray, so it is
        # re-read every frame — that is also what makes the marbles behind a spent
        # one DROP into its place (see Game.sync_marble_column) — and there is
        # nothing to step: a column is a queue, not a pile.
        self.sync_marble_column()
        # Enemy movement: patrols slide along their row, cowards back away from
        # the marble (see enemies.Enemy.step). It only means anything while a run
        # is in flight, but the tiles animate either way.
        roll_active = self.run_active and not self.paused
        self._update_enemies(self._roll_dt() if roll_active else DT)
        # Achievement unlock conditions are checked every frame while playing.
        self._check_achievements()
        # Bottom popups (achievement unlocks, collection discoveries) animate
        # every frame: slide up from under the screen, hold, then slide down.
        for popup in self.popups:
            popup.update(DT)
        self.popups = [p for p in self.popups if not p.dead()]
        # Score popups float and fade every frame, even between runs.
        for particle in self.score_particles:
            particle.update(DT)
        self.score_particles = [p for p in self.score_particles if not p.dead()]
        # Marble trail dots shrink and fade every frame, even between runs.
        for particle in self.trail_particles:
            particle.update(DT)
        self.trail_particles = [p for p in self.trail_particles if not p.dead()]
        # The juice a score threw (sparks, rings and shards — see Game._emit_fx)
        # dies out on its own too, and so does the outline flash on the block
        # that just fired (see Game._decay_block_flashes).
        for particle in self.fx_particles:
            particle.update(DT)
        self.fx_particles = [p for p in self.fx_particles if not p.dead()]
        self._decay_block_flashes(DT)
        # The bar's three big score numbers roll up to what they really are
        # (a display only — see Game._tick_score_display).
        self._tick_score_display(DT)
        # The mouse parallax the next frame is drawn with (see
        # Game.parallax_target / view_camera): eased toward what the pointer
        # asks for, so the world GLIDES after the mouse instead of snapping.
        self._tick_parallax(DT)
        # The open pack's own clock: it starts at nothing when a pack opens,
        # deals its options in, and starts again when they are rerolled (see
        # ui.draw_pack_overlay).
        if self.open_pack is not None:
            if self._pack_anim_pack is not self.open_pack:
                self._pack_anim_pack = self.open_pack
                self.pack_anim = 0.0
            else:
                self.pack_anim += DT
        else:
            self._pack_anim_pack = None
            self.pack_anim = 0.0
        if self.shop_message_timer > 0:
            self.shop_message_timer -= 1
            if self.shop_message_timer <= 0:
                self.shop_message = ""
                self._sync_tutorial_message()
        if roll_active:
            step = self._roll_dt()
            self.run_time += step
            # The cable cars slide before the frame's block list is built, so
            # the marbles meet each gondola where it has just moved to.
            self._update_gondolas(step)
            # ...and a Yeetus block chases the marble that just touched it, by
            # the same rule and in the same place in the frame (see
            # _update_yeetus).
            self._update_yeetus(step)
            # Locked board squares act as solid walls this frame (they confine
            # the marbles to the unlocked region but never score or count as
            # block contacts) — for a marble still ON the board: a marble out
            # in the void meets none of them (see _marble_sim_blocks).
            sim_blocks = self._simulation_blocks()
            # The board is infinite, so what confines a marble is the region of
            # UNLOCKED squares it is walled into (see Game.board_pixel_bounds):
            # the hard clamp sits two squares outside it, so a marble that
            # squeezed or phased a little way into a wall is kept near the
            # board. Once it is out in the VOID there is no clamp at all (see
            # _marble_adrift).
            bounds = self.board_pixel_bounds(pad=2)
            for marble in self.marbles:
                adrift = self._marble_adrift(marble)
                # A marble that has left the board for the void is not clamped
                # at all: nothing out there can stop it, so it falls until the
                # player presses R (see _marble_adrift and
                # PhysicsEngine.keep_in_bounds). The frontier walls are dropped
                # for it too, so the border it fell through is a one-way gate
                # back onto the board (see _marble_sim_blocks).
                marble.bounds = UNBOUNDED if adrift else bounds
                marble.physics.update(
                    marble, step,
                    self._marble_sim_blocks(marble, sim_blocks, adrift=adrift))
                # The Singularity trial makes the marble gain mass, slowly and
                # linearly, so it falls ever faster as the run drags on.
                if self._has_trial(Trial.SINGULARITY):
                    marble.mass += SINGULARITY_MASS_GROWTH * step
                # The plane card grants chips for every second the marble is
                # in the air, so accumulate air time (no block contact) per run.
                # The airball scorer reads each marble's own airborne streak
                # (seconds since it last touched any block, incl. Shape.None).
                if not marble.collisions_this_tick:
                    marble.air_streak += step
                    self.air_time += step
                # The intangible card pays mult for every second a marble
                # spends inside a block, and much more for a second inside a
                # locked board unit, so accumulate both as the run plays.
                self._count_inside_time(marble, step)
                # The matrix card pays chips for every second a marble spends
                # inside a locked board unit WITHOUT the phase effect, so that
                # time is accumulated apart from the lock time above.
                self._count_locked_no_phase_time(marble, step)
                # Record the board units the marble's body is in: each unit the
                # ROLL reaches for the first time pays the Explorer card's mult,
                # and they are painted the title screen's colour while it is
                # owned (see Game._note_visited_cell / ui.draw_board).
                self._note_visited_cell(marble)
                # Leave a shrinking trail dot wherever the marble has moved. A
                # dot laid while the marble-box fire is burning carries that
                # fire — and the direction the marble is moving NOW — so the
                # marble's fire trail IS its own trail particles: each one burns
                # where the marble was and keeps pointing the way it was laid,
                # which is what stops the fire from swinging about when the
                # marble bounces off something (see ui.TrailParticle).
                moved = marble.distance - marble._last_trail_distance
                marble._last_trail_distance = marble.distance
                marble._trail_accum += moved
                while marble._trail_accum >= TRAIL_SPACING:
                    marble._trail_accum -= TRAIL_SPACING
                    self.trail_particles.append(TrailParticle(
                        marble.position[0], marble.position[1],
                        max(1.5, marble.radius * TRAIL_RADIUS_SCALE),
                        marble.color, fire=np.log(7*self.fire_intensity + 1),
                        velocity=marble.velocity))
            # Astronaut: every 0.1s, pays its mult if any marble was pulled by
            # a black hole during that window.
            self._check_astronaut(step)
            # bbaallll duplicates itself every 3 seconds (see
            # Game._update_marble_duplication).
            self._update_marble_duplication(step)
            # Split marbles share the board: separate any that overlap, so a
            # splitter's copy can collide with the marble it came from (a
            # phasing marble passes through the others too).
            if len(self.marbles) > 1:
                self.marbles[0].physics.resolve_marble_collisions(self.marbles)
            # A fragile block that shattered this frame grows the wrecking ball
            # card's permanent +mult bonus (handled once per break).
            for block in self.board_blocks():
                if getattr(block, "broke_fragile_this_frame", False):
                    block.broke_fragile_this_frame = False
                    self._on_fragile_broken(block)
            # A satanic block that a marble touched and then left this frame is
            # permanently destroyed: removed from the board for good (it never
            # comes back on later runs).
            for key, block in list(self.grid.items()):
                if getattr(block, "satanic_leave", False):
                    self.grid.pop(key, None)
                    # A Satanic block dying is a block destroyed this run (the
                    # Undertaker scorer counts them).
                    self.run_blocks_destroyed += 1
                    # A destruction the roll did is written down before it lands,
                    # so R puts the block and its item back and un-counts the
                    # break (see _undo_roll_changes).
                    self._note_roll_undone_block(block)
                    self._note_roll_undone_count()
                    # The item the block was built from is destroyed with it (see
                    # _release_block_item), so nothing is left to place twice.
                    self._release_block_item(block)
            self._update_directors_cut(step)
            self._handle_block_contacts(self.board_blocks())
            # Structures the MARBLE opens (the bellows) are struck by it as it
            # rolls over their square — edge-triggered, so one pass is one blow.
            self._update_marble_structures(step)
            # A marble that touched a block this frame is not airborne: its
            # air streak was read at the fresh contact above (block scorers /
            # Airball cards), so end it so the next air segment starts fresh.
            for marble in self.marbles:
                if marble.collisions_this_tick:
                    marble.air_streak = 0.0
            # Record where every marble ended this frame: the oldest snapshot in
            # each marble's history is one second back, which is exactly where
            # Procrastination sends a finished run (see _procrastination_rewind).
            for marble in self.marbles:
                marble.history.append(marble.motion_state())
        # The marble-box fire animates every frame (growing while the score
        # passes the run, dying down once it is over), and a bang's own screen
        # shake dies away alongside it.
        if not self.paused:
            self._update_fire(DT)
            self._update_shake(DT)

    def _update_directors_cut(self, dt):
        """Director's Cut: after its delay, send every rolling marble to a finish.

        User request: "add an unplayable card, 'Director's Cut' (rare):
        teleports all marbles to the nearest finish 1 second after starting the
        roll, where 1 is its magnitude (nonnegative, positive)." The delay is
        the card's own ``seconds`` magnitude, counted from the moment the roll
        started; when it elapses every marble still rolling is moved onto the
        Finish block nearest to it and treated as touching it, so the ordinary
        contact rules end that marble's roll. Fires once per roll.
        """
        self.directors_cut_timer += max(0.0, float(dt))
        if self.directors_cut_fired or not self._has_card(Card.DIRECTORS_CUT):
            return False
        delay = self.card_magnitude(Card.DIRECTORS_CUT, "seconds")
        if self.directors_cut_timer + 1e-9 < delay:
            return False
        finishes = [block for block in self.board_blocks()
                    if getattr(block, "scorer", None) == Scorer.FINISH]
        rolling = [marble for marble in self.marbles
                   if not getattr(marble, "finished", False)]
        if not finishes or not rolling:
            return False
        self.directors_cut_fired = True
        for marble in rolling:
            finish = min(
                finishes, key=lambda block: self._finish_distance(marble, block))
            self._teleport_marble_to_finish(marble, finish)
        return True

    @staticmethod
    def _finish_distance(marble, finish):
        """Squared distance from a marble to a Finish block's centre."""
        dx = float(marble.position[0]) - finish.rect.centerx
        dy = float(marble.position[1]) - finish.rect.centery
        return dx * dx + dy * dy

    @staticmethod
    def _teleport_marble_to_finish(marble, finish):
        """Move one marble onto a Finish block, as if it had just arrived."""
        marble.position = np.array([finish.rect.centerx, finish.rect.centery],
                                   dtype=float)
        marble.velocity = np.array([0.0, 0.0])
        marble.sticky_timer = 0.0
        marble.sticky_velocity = None
        if finish not in marble.collisions_this_tick:
            marble.collisions_this_tick.append(finish)

    def _decay_block_flashes(self, dt):
        """Count down every block's "I just fired" outline flash.

        The flash is SET where a block scores (see Game._spawn_block_particle)
        and DRAWN by ui._draw_block_flash; this only counts it away. Walking the
        grid rather than building ``board_blocks`` keeps this to one attribute
        read per occupied square — a card or an action has no flash and is
        skipped.
        """
        for item in self.grid.values():
            flash = getattr(item, "trigger_flash", 0.0)
            if flash > 0.0:
                item.trigger_flash = max(0.0, flash - dt)

    def _tick_score_display(self, dt):
        """Ease the bar's three big score numbers up to what they really are.

        User request: "Start on the juice sprint ..." A score that jumped
        straight to its new value reads as a number being replaced; one that
        rolls up to it reads as a hit landing. This only ever moves what the BAR
        draws (see ui._score_box_text): Game.score_chips, score_mult and
        score_total are what the game itself reads — the target, the fire, the
        save — and are never touched.

        The roll is exponential (SCORE_TICK_RATE), so it is quick at first and
        settles, about a fifth of a second to come home. It SNAPS instead of
        rolling whenever the real number went DOWN (a new roll, a reset) or the
        run is not being played (the end of a run), so the bar can never show a
        number the run no longer has.
        """
        for key, actual in (("chips", self.score_chips),
                            ("mult", self.score_mult),
                            ("total", self.score_total)):
            shown = self.score_display.get(key)
            if shown is None or actual <= shown or not self.run_active:
                self.score_display[key] = actual
                continue
            shown += (actual - shown) * min(1.0, dt * SCORE_TICK_RATE)
            # Within a hair of the real number: land on it rather than crawl.
            if actual - shown <= max(1e-9, abs(actual) * 0.002):
                shown = actual
            self.score_display[key] = shown

    def _tick_parallax(self, dt):
        """Ease the frame's mouse parallax toward what the pointer asks for.

        User request: "add a parallax effect that moves every element on the
        screen when the player's mouse is in different positions ..." The
        pointer's offset is read every frame (see Game.parallax_target) and the
        world follows it at PARALLAX_RESPONSE, so a mouse swept across the
        window slides the board after it instead of teleporting it. Within a
        tenth of a pixel of the target it SNAPS, so a pointer left alone at rest
        comes to rest at exactly what it asked for (and a pointer in the middle
        of the window comes back to exactly no shift at all).

        This runs in update() — not in the drawing code — so the parallax is
        game state like the dust clock: a frame that was played moves it on, a
        redraw of the same frame does not, and a Game that has never ticked (a
        test's, a screenshot's) draws at exactly (0, 0).
        """
        target = self.parallax_target()
        rate = min(1.0, max(0.0, dt * PARALLAX_RESPONSE))
        x, y = getattr(self, "parallax", (0.0, 0.0))
        x += (target[0] - x) * rate
        y += (target[1] - y) * rate
        if abs(target[0] - x) < PARALLAX_SNAP:
            x = target[0]
        if abs(target[1] - y) < PARALLAX_SNAP:
            y = target[1]
        self.parallax = (x, y)

    def _has_all_effects(self, item):
        """True when the item is a block holding every real effect in the game."""
        effects = getattr(item, "effects", None)
        return effects is not None and set(effects) >= set(Effect.REAL_ORDER)

    def _push_popup(self, title, description, color=(255, 215, 0)):
        """Queue a compact bottom popup that slides up, holds, then slides down."""
        self.popups.append(Popup(title, description, color))

    def _show_achievement_popup(self, achievement):
        """Queue the 'achievement unlocked' popup for a newly earned one.

        A secret's real description appears once it is unlocked (not "???").
        """
        self._push_popup(achievement.name, achievements.display_description(achievement),
                         (255, 215, 0))

    def _check_achievements(self):
        """Evaluate each achievement's unlock condition and pop up new ones.

        Achievements persist globally (achievements.json), so "in any run at
        any time" conditions stay unlocked across runs, games, and save slots.
        """
        if achievements.is_disabled():
            return  # the player unlocked the whole collection: no new unlocks
        newly = []
        # Rich: hold more than $1000 in cash at any point in a run.
        if self.cash > 1000 and achievements.unlock("rich"):
            newly.append(achievements.achievement_by_id("rich"))
        # How did we get here?: own a block with every effect in the game.
        for item in self.board_blocks() + list(self.toolbox.items):
            if self._has_all_effects(item):
                if achievements.unlock("how_did_we_get_here"):
                    newly.append(achievements.achievement_by_id("how_did_we_get_here"))
                break
        for achievement in newly:
            if achievement is not None:
                self._show_achievement_popup(achievement)

    def _release_doppelganger_marbles(self, start_block):
        """Release the extra marbles the Doppelganger card adds to a Start block.

        Its magnitude is the number of extra marbles every Start block releases
        (1 by default), so the card is a count of marbles rather than a drift
        speed. Rounded half away from zero and never negative; a Blueprint copy
        or a second copy stacks through Game.card_magnitude.
        """
        if not self._has_card(Card.DOPPELGANGER):
            return
        amount = self.card_magnitude(Card.DOPPELGANGER, "marbles")
        extra = max(0, int(float(amount) + 0.5)) if amount > 0 else 0
        for _ in range(extra):
            self._release_start_marble(start_block)

    def _release_start_marble(self, start_block, vx=0.0):
        """Release one marble from a Start block and return it.

        The marble starts at the Start block's centre with no velocity (or the
        given sideways drift, for callers that want one). The trial modifiers
        and the save's marble type are applied here so every marble a run
        releases is configured identically.
        """
        marble = Marble(start_block.rect.centerx, start_block.rect.centery)
        marble.set_history_frames(self._procrastination_history_frames())
        marble.velocity = np.array([vx, 0.0])
        marble.start_block = start_block
        # The marble starts worth the run's base score; every block it touches
        # from here moves ITS chips and mult, nobody else's (see
        # Game.score_chips).
        marble.chips = self._base_chips
        marble.mult = self._base_mult
        # The dead-zone trial doubles gravity below the START block's row (user
        # request: "double gravity's strength for the rows of the board below
        # the start block"), so the boundary is the block's own bottom edge.
        # Every one of these comes from _has_trial, so a game with the trial
        # system switched off plays no trial at all, however its id happens to
        # read — and a run playing TWO trials (difficulty 5) wears each one's
        # flags at once (see Game.active_trials).
        marble.dead_zone = self._has_trial(Trial.DEAD_ZONE)
        marble.dead_zone_row = start_block.rect.bottom
        # The bouncy-castle trial makes every solid block reflect the
        # marble like a bouncy block (physics.resolve_collision reads it).
        # The marble-weight trial scales how hard the DRIVING effects push the
        # marble (accelerators, pistons, rotating shapes, conveyors, black
        # holes, repulsors) by 1/effect_mass_mult (rolled in _apply_trial);
        # gravity, the marble's own bounce and every other move stay normal.
        marble.bouncy_castle = self._has_trial(Trial.BOUNCY_CASTLE)
        marble.effect_mass_mult = (self.trial_marble_weight
                                   if self._has_trial(Trial.MARBLE_WEIGHT)
                                   else 1.0)
        # The phantom trial starts the marble INSIDE the phase window a phase
        # block grants, so it passes through every block for the first 0.2
        # seconds (see PHANTOM_PHASE_SECONDS); the elephant trial starts it at
        # twice its size, which is what the one-cell gaps (and the Colossus
        # scorer) care about.
        marble.phase_timer = (PHANTOM_PHASE_SECONDS
                              if self._has_trial(Trial.PHANTOM) else 0.0)
        marble.size = (MARBLE_RADIUS * 2 if self._has_trial(Trial.ELEPHANT)
                       else MARBLE_RADIUS)
        # Growing starts over each run (see physics.update / GROW_MAX_TRIGGERS).
        marble.grow_triggers = 0
        # The vertigo trial pulls in the direction the run rolled (see
        # _apply_trial) for GRAVITY_CHANGE_SECONDS after the marble is released
        # — the same one-second window a GRAVITY block grants (user request:
        # "make the gravity effect and vertigo trial only their changes to
        # gravity for 1 second"). Every other trial — and no trial at all —
        # leaves the marble's gravity pointing straight down.
        if self._has_trial(Trial.VERTIGO) and self.trial_gravity_dir is not None:
            marble.gravity_dir_override = np.array(self.trial_gravity_dir,
                                                   dtype=float)
            marble.gravity_timer = GRAVITY_CHANGE_SECONDS
        # The marble the ROLL is using drives the marble's behavior and look:
        # the 8 ball retriggers block scorers, the rubber ball bounces (and
        # wears two random half-colors), the ping-pong ball is very light. It is
        # the one standing in the front slot (see Game.start_roll); a run
        # begun some other way falls back to the save's own marble type, which is
        # what every run used to use.
        _configure_marble_type(marble, self.roll_marble
                               if self.roll_marble is not None
                               else self.marble_type)
        if getattr(marble, "launch_speed", 0.0) and not marble.velocity.any():
            # Nothing is going to pull it, so it is THROWN: the Antigravity Ball
            # leaves the Start block at its own drift speed (see
            # components.MARBLE_STATS "launch") and flies until its field wears
            # off, instead of hanging where it was released.
            marble.velocity = np.array([0.0, marble.launch_speed])
        self.marbles.append(marble)
        return marble
