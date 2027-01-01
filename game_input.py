"""The event loop: what a click, a key or the wheel does to the game."""


import pygame

import metagame
import profiles
import save_system
import sounds
import tutorial
import ui
from blocks import Block
from components import (
    Keyword,
    Mode,
)
from config import *
from items import (
    BlockItem,
)
from rolling import *


class InputMixin:
    """The event loop: what a click, a key or the wheel does to the game."""


    def handle_events(self):
        mouse_pos = pygame.mouse.get_pos()
        grid_x, grid_y = self.screen_to_cell(mouse_pos)
        _view = self.board_viewport()
        # The bar's panels float OVER the board, so the board under one is not
        # clickable: a press there belongs to the panel's own widgets (see
        # Game.hud_panel_at).
        inside_grid = (_view.collidepoint(mouse_pos)
                       and self.hud_panel_at(mouse_pos) is None)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                # Autosave the current game to its slot before closing.
                if self.save_slot is not None:
                    self._settle_finished_run()
                    save_system.save_game(self)
                self.running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
                # F2 works on every screen, and is handled before the per-screen
                # branches so it never also counts as a "post-run" keypress.
                self._toggle_crt_filter()
            elif (tutorial.is_active() and not self.profile_naming
                  and not self.profile_menu_open
                  and not (self.deck_open() and not self.title_screen)
                  and self.open_pack is None and not self.shop_open
                  and ((event.type == pygame.KEYDOWN
                        and event.key == pygame.K_RETURN)
                       or (event.type == pygame.MOUSEBUTTONDOWN
                           and event.button == 1
                           and ui.character_box_rect(self).collidepoint(
                               mouse_pos)))):
                # Pip's tutorial bubble can always be advanced with Enter or a
                # click on the character, on any screen.
                self._advance_tutorial()
                continue
            elif (self.deck_open() and not self.title_screen
                    and (not self.game_over or self.gameover_keep_picking())):
                # The DECK overlay is modal: any click closes it (its CLOSE
                # button, the DECK button again, or anywhere on the panel) and so
                # does Esc. Nothing underneath it takes the click (user request:
                # the button only SHOWS the deck).
                #
                # ...except while an EYEBALL pick is armed (see
                # Game.arm_deck_pick): then the overlay is a picker, a click on a
                # card draws it, and Esc keeps the action for later.
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.gameover_keep_picking():
                        self._click_deck_keep(event.pos)
                    elif self.deck_pick_armed():
                        self._click_deck_pick(event.pos)
                    else:
                        self.deck_shown = False
                elif (event.type == pygame.KEYDOWN
                        and event.key in (pygame.K_ESCAPE, pygame.K_d)):
                    if self.gameover_keep_picking():
                        self.close_gameover_keep_picker()
                    elif self.deck_pick_armed():
                        self.cancel_deck_pick()
                    else:
                        self.deck_shown = False
                continue
            elif self.title_screen:
                # The title screen only accepts clicks on a save slot, the
                # ACHIEVEMENTS / UPGRADES / COLLECTION buttons, the bottom-left
                # PROFILE switcher, or QUIT — plus typing while a new profile
                # name is being entered.
                if event.type == pygame.KEYDOWN and self.profile_naming:
                    if self.profile_delete_confirm or self.profile_unlock_confirm:
                        # The inline confirms ignore typing; Esc returns to the
                        # rename field.
                        if event.key == pygame.K_ESCAPE:
                            self.profile_delete_confirm = False
                            self.profile_unlock_confirm = False
                        continue
                    if event.key == pygame.K_RETURN:
                        self._confirm_profile_name()
                    elif event.key == pygame.K_ESCAPE:
                        self._cancel_profile_naming()
                    elif event.key == pygame.K_BACKSPACE:
                        self.profile_name_text = self.profile_name_text[:-1]
                    elif (event.unicode and event.unicode.isprintable()
                            and len(self.profile_name_text) < 40):
                        self.profile_name_text += event.unicode
                    continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.slot_confirm_index is not None:
                        # A slot's LOAD/WIPE panel is open; profile UI is hidden.
                        save_system.handle_slot_click(self, mouse_pos)
                        continue
                    if self.profile_naming:
                        # The edit prompt: Cancel (bottom-right, "Keep" while
                        # confirming), Delete / Unlock (bottom-left, rename mode
                        # only), and the Unlock-collection button (center).
                        if ui.profile_name_cancel_rect().collidepoint(mouse_pos):
                            if self.profile_delete_confirm:
                                self.profile_delete_confirm = False  # keep it
                            elif self.profile_unlock_confirm:
                                self.profile_unlock_confirm = False  # keep it
                            else:
                                self._cancel_profile_naming()
                        elif (self.profile_renaming
                                and ui.profile_name_delete_rect().collidepoint(mouse_pos)):
                            if self.profile_delete_confirm:
                                self._confirm_profile_delete()
                            elif self.profile_unlock_confirm:
                                self._confirm_profile_unlock()
                            else:
                                self._request_profile_delete()
                        elif (self.profile_renaming
                                and not self.profile_delete_confirm
                                and not self.profile_unlock_confirm
                                and ui.profile_name_unlock_rect().collidepoint(mouse_pos)):
                            self._request_profile_unlock()
                        elif PROFILE_BUTTON_RECT.collidepoint(mouse_pos):
                            self._toggle_profile_menu()
                        continue
                    if self.profile_menu_open:
                        _profile_names = profiles.list_profiles()
                        _panel, name_rows, plus = ui.profile_menu_geometry(
                            _profile_names)
                        if PROFILE_BUTTON_RECT.collidepoint(mouse_pos):
                            self._toggle_profile_menu()  # closes the list
                        elif plus.collidepoint(mouse_pos):
                            self._begin_profile_naming()
                        else:
                            picked = None
                            for i, row in enumerate(name_rows):
                                if row.collidepoint(mouse_pos):
                                    picked = i
                                    break
                            if picked is not None:
                                clicked_name = _profile_names[picked]
                                if clicked_name == profiles.current_profile():
                                    # Clicking the ACTIVE profile opens its
                                    # rename/delete popup (it is already
                                    # selected, so nothing to switch to).
                                    self._begin_profile_rename()
                                else:
                                    self._switch_profile(clicked_name)
                            else:
                                # Clicking anywhere else just closes the list.
                                self.profile_menu_open = False
                        continue
                    if PROFILE_BUTTON_RECT.collidepoint(mouse_pos):
                        self._toggle_profile_menu()
                        continue
                    if ACHIEVEMENTS_BUTTON_RECT.collidepoint(mouse_pos):
                        self.achievements_open = True
                        self.title_screen = False
                    elif UPGRADES_BUTTON_RECT.collidepoint(mouse_pos):
                        self.upgrades_open = True
                        self.title_screen = False
                    elif COLLECTION_BUTTON_RECT.collidepoint(mouse_pos):
                        self.collection_open = True
                        self.title_screen = False
                        self.collection_scroll = 0
                        self.collection_negative = False
                        self.collection_popup_entry = None
                    else:
                        save_system.handle_slot_click(self, mouse_pos)
                continue
            elif self.achievements_open:
                # The achievements tab only accepts its return button (or QUIT).
                if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                        and ACHIEVEMENTS_RETURN_BUTTON_RECT.collidepoint(mouse_pos)):
                    self.achievements_open = False
                    self.title_screen = True
                continue
            elif self.marble_selecting:
                # The new-save screen accepts a mode button, a difficulty
                # button, the START button (which begins the game with the
                # chosen mode and difficulty), the upgrade toggle, the optional
                # seed field, or the BACK button (or QUIT). There is no marble
                # to pick any more: a save is dealt a TRAY of marbles and a ball
                # pack every run (see Game.marbles_owned / _place_ball_pack).
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_BACKSPACE:
                        self.seed_text = self.seed_text[:-1]
                    else:
                        typed = getattr(event, "unicode", "")
                        if (isinstance(typed, str) and typed
                                and typed.isprintable()
                                and len(self.seed_text) < SEED_MAX_LENGTH):
                            self.seed_text += typed
                    continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if MARBLE_UPGRADES_TOGGLE_RECT.collidepoint(mouse_pos):
                        self.upgrades_enabled = not self.upgrades_enabled
                    elif MARBLE_MODE_ADVENTURE_RECT.collidepoint(mouse_pos):
                        self.mode = Mode.ADVENTURE
                    elif MARBLE_MODE_ENDLESS_RECT.collidepoint(mouse_pos):
                        self.mode = Mode.ENDLESS
                    elif MARBLE_BACK_BUTTON_RECT.collidepoint(mouse_pos):
                        self.marble_selecting = False
                        self.save_slot = None
                        self.title_screen = True
                    elif MARBLE_START_BUTTON_RECT.collidepoint(mouse_pos):
                        save_system.start_new_game_with_marble(
                            self, self.marble_type)
                    else:
                        level = self._difficulty_at(mouse_pos)
                        if level is not None:
                            self.difficulty = level
                continue
            elif self.upgrades_open:
                # The UPGRADES tab accepts buying an upgrade card or the return
                # button (or QUIT).
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if UPGRADES_BACK_BUTTON_RECT.collidepoint(mouse_pos):
                        self.upgrades_open = False
                        self.title_screen = True
                    else:
                        for i, upgrade in enumerate(metagame.UPGRADES):
                            if self.upgrade_card_rect(i).collidepoint(mouse_pos):
                                self._buy_metagame_upgrade(upgrade["id"])
                                break
                continue
            elif self.collection_open:
                # The COLLECTION tab accepts its return button, mouse-wheel
                # scrolling, the N key — which swaps every entry that has one for
                # its NEGATIVE version (user request: "when the collection is
                # open, allow the player to press "n" to show the negative
                # version of every entry in the collection (if applicable)") —
                # clicks on an entry (which open its pack-style info pop-up),
                # or QUIT.
                popup_entry = getattr(self, "collection_popup_entry", None)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if popup_entry is not None:
                        item = ui.collection_popup_display_item(
                            self, popup_entry, self.collection_negative)
                        if (item is None
                                or ui.collection_popup_close_rect(
                                    self, item).collidepoint(mouse_pos)
                                or not ui.collection_popup_panel_rect(
                                    self, item).collidepoint(mouse_pos)):
                            self.collection_popup_entry = None
                            self.info_box_pinned = None
                    elif COLLECTION_BACK_BUTTON_RECT.collidepoint(mouse_pos):
                        self.collection_open = False
                        self.title_screen = True
                        self.collection_popup_entry = None
                    else:
                        entry = self.collection_entry_at(mouse_pos)
                        if (entry is not None and entry[5]
                                and self._collection_entry_item(entry)
                                is not None):
                            self.collection_popup_entry = entry
                elif event.type == pygame.MOUSEWHEEL:
                    if popup_entry is None:
                        self.collection_scroll -= event.y * 40
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_n:
                    self.collection_negative = not self.collection_negative
                elif (event.type == pygame.KEYDOWN
                        and event.key == pygame.K_ESCAPE
                        and popup_entry is not None):
                    self.collection_popup_entry = None
                    self.info_box_pinned = None
                continue
            elif event.type == pygame.KEYDOWN:
                # The SHOP structure's counter is modal: ESC (or S) closes it and
                # nothing behind it takes the key while it is up (see
                # Game._click_shop_overlay for its clicks).
                if self.shop_open:
                    if event.key in (pygame.K_ESCAPE, pygame.K_s):
                        self.close_shop()
                    continue
                # No key undoes a finished run any more: a run's result is
                # COMMITTED the moment it settles, and Y is the only way past it
                # (user request: "Currently the player has some ways to restart
                # the level, for example by pressing y once and then r in endless
                # mode. Remove these mechanics and only allow the player to
                # restart the roll. The only thing r should do is restart the
                # roll, and the only thing y should do is move on to the next
                # level.").
                if event.key == pygame.K_a:
                    self.current_block_angle = (self.current_block_angle + 90) % 360
                    self._announce_rotation()
                elif event.key == pygame.K_SPACE:
                    self.paused = not self.paused
                elif event.key == pygame.K_r:
                    # R restarts the ROLL and nothing more (user request: "the
                    # only thing r should do is restart the roll"): the marble
                    # goes back to the front slot and the roll's damage is
                    # undone, while the trial, the build and the run's earlier
                    # rolls all stay (see reset_roll). A run that has already
                    # settled is past restarting — there is no roll to redo.
                    if self.reset_roll():
                        sounds.play_reset()
                elif event.key == pygame.K_t:
                    # T rolls the marble in the front slot — which is also what
                    # starts the run (see start_roll).
                    if self.start_roll():
                        sounds.play_run_start()
                elif event.key == pygame.K_v:
                    # Move every placed block back onto the board as a portable
                    # block instead of deleting it (erasing each cell refunds it
                    # as a block lying on its own square). The items that are not
                    # blocks are left where the player laid them out, and so is
                    # anything IMMOBILE — a prop or the Start block is not the
                    # player's to pick up (see Keyword.immobile).
                    for cell, item in list(self.grid.items()):
                        if (isinstance(item, Block)
                                and not self.is_level_enemy(item)
                                and not Keyword.immobile(item)):
                            self._erase_block_at(*cell)
                    self.marbles = []
                    self.run_active = False
                    self.run_complete = False
                    self.run_cleared = False
                elif event.key == pygame.K_b:
                    # B: sell the selected block or component.
                    self._sell_selected_item()
                elif event.key == pygame.K_g:
                    # G: Odyssey puts the selected block/component away for the
                    # run (it comes back, and pays, after the run is continued).
                    self._bank_selected_item()
                elif event.key == pygame.K_s:
                    # S is the context action, and it fires the selected item's
                    # ABILITY first (see components.Ability / Game._use_ability):
                    # an action on its targets, a tool on a structure, a pack
                    # opened, a Wasteful block thrown away with another item.
                    # With no ability to fire, S keeps its board-building
                    # meanings: assemble the assigned parts into a block (missing
                    # parts default to the free Rect shape / no effect / no
                    # scorer), disassemble a selected block, or -- with nothing
                    # selected at all -- open the shape pop-up for the plain
                    # block (user request: "when the player assembles a block
                    # with no scorer or effects by just pressing s with nothing
                    # selected, create a pop-up using the same code as that of a
                    # pack, and allow the player to assemble that block with any
                    # shape of their choice and with no effects or scorer").
                    if not self._use_ability():
                        if self.has_assigned_parts():
                            self._assemble_block()
                        elif isinstance(self.selected_toolbox_item,
                                        (Block, BlockItem)):
                            self._disassemble_block()
                        elif self.selected_toolbox_item is None:
                            self._open_shape_pick()
                        else:
                            self._disassemble_block()
                elif event.key == pygame.K_f:
                    # F takes the selected block apart — the one key the board's
                    # own messages promise ("F takes it apart", see
                    # _erase_block_at). It is the same door S reaches when no
                    # parts are assigned (see _disassemble_block), which is what
                    # makes an ENEMY's parts available: the level's cast has no
                    # ability to fire, so S on one lands here too (user report: "I
                    # can't disassemble enemies" — F was never bound).
                    self._disassemble_block()
                elif event.key == pygame.K_d:
                    # D pays cash to raise the selected block's trigger limit.
                    self._upgrade_trigger_limit()
                elif event.key == pygame.K_y:
                    # Y moves on to the NEXT LEVEL, and that is all it does
                    # (user request: "the only thing y should do is move on to
                    # the next level"). A run that has settled is continued, and
                    # a level still in play is given up on — which counts the
                    # level as lost (see _give_up_level) — and the next one is
                    # laid out in the same press.
                    #
                    # Giving up works BETWEEN the rolls too. A run is rolled more
                    # than once now (see start_roll), so after a roll comes home
                    # the level is still the same level but nothing is in flight —
                    # and a player who wants to move on must not have to roll
                    # another marble just to make Y wake up (user report: "I
                    # can't press y to continue to the next run").
                    if (not self.game_over
                            and (self.awaiting_after_run
                                 or self._give_up_level())):
                        self._continue_run()
                elif event.key == pygame.K_p:
                    # Save the current game to the active save slot.
                    self._settle_finished_run()
                    save_system.save_game(self)

            elif event.type == pygame.MOUSEWHEEL:
                # The wheel zooms the board in and out about the cursor (user
                # request: "allow the player to zoom in and out of the board"): a
                # notch up is one step in, a notch down one step out, and the
                # square under the pointer stays under it (see Game.zoom_by). A
                # modal overlay (a pack, the shop counter, the game-over screen)
                # owns the screen while it is up, so the board under it stays put.
                if (not self.game_over and self.open_pack is None
                        and not self.shop_open):
                    self.zoom_by(event.y, anchor=mouse_pos)

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    # A fresh press starts a fresh click: whatever the previous
                    # press began (a placement drag) is over. Only the branch
                    # that means "put the item down" below turns it back on.
                    self.drawing = False
                    if self.game_over:
                        if GAME_OVER_MENU_BUTTON_RECT.collidepoint(mouse_pos):
                            self._return_to_main_menu()
                        elif GAME_OVER_KEEP_BUTTON_RECT.collidepoint(mouse_pos):
                            self.open_gameover_keep_picker()
                        elif GAME_OVER_NEW_BUTTON_RECT.collidepoint(mouse_pos):
                            # New game acts like wiping the save: clear it and
                            # let the player pick a marble (and upgrade toggle).
                            self.game_over = False
                            self.game_won = False
                            self.game_perfect = False
                            self.deck_keep_picking = False
                            self.deck_shown = False
                            slot = self.save_slot if self.save_slot is not None else 1
                            save_system.begin_new_game_selection(self, slot)
                        elif GAME_OVER_CONTINUE_BUTTON_RECT.collidepoint(mouse_pos):
                            # Keep playing past the game over: the screen won't
                            # show again for this save, and the next run is set
                            # up here (the run that ended never advanced).
                            self._begin_endless_play()
                    else:
                        if RETURN_TO_MENU_BUTTON_RECT.collidepoint(mouse_pos):
                            # Leave the play screen and return to the title screen.
                            self._return_to_main_menu()
                            continue
                        if DECK_BUTTON_RECT.collidepoint(mouse_pos):
                            # The DECK button opens the overlay that shows every
                            # item the player owns (see Game.toggle_deck).
                            self.toggle_deck()
                            continue
                        if BOARD_UNIT_BUTTON_RECT.collidepoint(mouse_pos):
                            # The BUY button buys one unit (user request: "make
                            # board slots a button in the top bar instead of a
                            # shop item"), which a click on a locked square then
                            # spends.
                            self._buy_board_unit()
                            continue
                        if UNLOCK_BUTTON_RECT.collidepoint(mouse_pos):
                            # Its neighbour is the UNLOCK TOGGLE (user request:
                            # "split the board square button into 2 buttons: one
                            # that buys a board square, and the other that
                            # unlocks board squares when toggled"), and it is the
                            # player's switch for expanding at all: on, a click on
                            # a locked square opens it for a unit in hand (see
                            # _spend_board_unit_on).
                            self.toggle_board_unlock()
                            continue
                        if HOME_BUTTON_RECT.collidepoint(mouse_pos):
                            # The HOME button puts the board's view back where the
                            # save began — the camera and the zoom both (user
                            # request: "add a home button below the board square
                            # button that sets the position and zoom to what it
                            # was when the save was created").
                            self.go_home()
                            continue
                        if ROLL_SPEED_BUTTON_RECT.collidepoint(mouse_pos):
                            self.toggle_roll_speed()
                            continue
                        if self.open_pack is not None:
                            # An OPEN PACK owns the click: its overlay is what
                            # the player is looking at, so every click goes to
                            # picking an option, rerolling or skipping (see
                            # _click_pack) until the pack is closed — and a click
                            # that is not on the panel leaves the pack open.
                            self._click_pack(mouse_pos)
                            continue
                        if self.shop_open:
                            # The SHOP structure's counter owns the click for the
                            # same reason: its ten offers and its two buttons are
                            # what the player is looking at (see
                            # _click_shop_overlay).
                            self._click_shop_overlay(mouse_pos)
                            continue
                        if self.begin_marble_drag(mouse_pos):
                            # A press on the marble COLUMN picks that marble up
                            # (see Game.begin_marble_drag): the drag that follows
                            # changes the ORDER the marbles fall, and it owns the
                            # mouse until it is let go. Between rolls a marble
                            # can be carried along the row, so the player
                            # decides which marble the next T spends.
                            continue
                        # Every item on the board — the player's, and the shop's
                        # locked offers (see Game.ensure_board_cells) — is found
                        # by the square it lies on.
                        cell = (grid_x, grid_y) if inside_grid else None
                        board_item = self.item_at_cell(cell) if cell else None
                        # A level PROP is not an item: clicking one selects
                        # nothing (it counts as empty board, so it clears the
                        # selection like any other non-item square). An ENEMY is
                        # an item now — a block the player can pick up, move and
                        # take apart (user request) — so it is left in place here.
                        if getattr(board_item, "is_level_prop", False):
                            board_item = None
                        # A press on board space that holds no item starts a
                        # PAN: with the board infinitely large, dragging empty
                        # space is how the player travels across it (user
                        # request). The click itself still does what it did (a
                        # locked square unlocks, a held item is put down); the
                        # drag that follows scrolls the view instead of
                        # dragging the item along.
                        if inside_grid and board_item is None:
                            self.panning = True
                            self.pan_from = mouse_pos
                            self.pan_moved = False
                        else:
                            self.panning = False
                        keep_selection = False
                        if (self.run_complete and self.awaiting_after_run):
                            self._continue_run()
                        elif self._trial_half_at(mouse_pos) is not None:
                            # The trial display is bought from while building:
                            # its left half swaps the trial, its right half
                            # turns it off (see _click_trial_display).
                            keep_selection = True
                            self._click_trial_display(mouse_pos)
                        elif ACTION_UPGRADE_RECT.collidepoint(mouse_pos):
                            # The bar's upgrade tile: an ACTION's version, the
                            # selected PACK's size, or the selected BLOCK's
                            # trigger limit (see _upgrade_action /
                            # _upgrade_pack_size / _upgrade_trigger_limit).
                            keep_selection = True
                            if self.selected_action is not None:
                                self._upgrade_action()
                            elif isinstance(self.selected_toolbox_item,
                                            (Block, BlockItem)):
                                self._upgrade_trigger_limit()
                            else:
                                self._upgrade_pack_size()
                        elif (cell is not None and self.is_cell_locked(*cell)
                                and not self.in_hand_is_block()):
                            # A click on a locked square is the "expand" gesture
                            # and nothing else (user request: "split the board
                            # square button into 2 buttons: one that buys a board
                            # square, and the other that unlocks board squares
                            # when toggled"), and it deselects like any other
                            # click that is not on an item (user request). It
                            # opens the square only when the bar's UNLOCK toggle
                            # is ON and a Board Unit is in hand — with the toggle
                            # off it opens nothing at all, and a player holding no
                            # units is told to buy one (see
                            # _spend_board_unit_on). A BLOCK in hand is a build,
                            # not an expansion, so that case falls through to the
                            # deselect below.
                            keep_selection = False
                            self._spend_board_unit_on(cell)
                        elif board_item is not None:
                            # Clicking an item flips that item's own switch (see
                            # _toggle_item_selection): the first click turns it
                            # on, a second one turns it off, and no other item
                            # changes. The FIRST item switched on is the actor —
                            # the one that gets used up — and every item switched
                            # on after it is one of its targets.
                            keep_selection = True
                            if self._rotation_pending(board_item):
                                # ...unless the item in hand IS this block and
                                # the build tool has been turned since (A): the
                                # click then sets the block down again where it
                                # already stands, which is how a block is rotated
                                # in place (see _rotation_pending).
                                self.drawing = True
                            else:
                                self._toggle_item_selection(board_item)
                        elif cell is not None and not self.is_cell_locked(*cell):
                            # An empty UNLOCKED square is the "put it down"
                            # gesture: a block is built there, anything else is
                            # moved there (see _place_block_at).
                            self.drawing = True
                            keep_selection = inside_grid and self.in_hand
                        else:
                            # Anything else that is not an item — the void
                            # around the board, or a locked square while an item
                            # is selected — turns every switch off.
                            keep_selection = False
                        # A left-click on empty space is the one gesture that
                        # turns EVERY switch off at once (see
                        # _clear_toolbox_selection): the selected items and the
                        # one in hand. A click that flipped an item's switch
                        # leaves every other item alone.
                        if (not keep_selection
                                and (self.selection
                                     or self.selected_toolbox_item is not None)):
                            self._clear_toolbox_selection()
                # Right-click BUYS the shop offer under the cursor (user request:
                # "Buy a shop item by right-clicking on it"). Every offer is an
                # item lying on the board now, so this is a plain lookup: an
                # owned item (or empty space) does nothing.
                if (event.button == 3 and not self.game_over
                        and self.open_pack is None and inside_grid):
                    offer = self.shop.offer_at_cell((grid_x, grid_y))
                    if offer is not None:
                        self._buy_shop_item(offer)
                # Middle-click is the Hoard card's: it pins a structure so no card
                # pulls it down at random (see _toggle_shop_lock). Right-click is
                # the buy click now, so the pin needed a button of its own.
                elif (event.button == 2 and not self.game_over
                      and self.open_pack is None and inside_grid):
                    self._toggle_shop_lock(mouse_pos)

            elif event.type == pygame.MOUSEMOTION:
                # A marble being carried along the column reorders it as
                # the cursor goes (see Game.drag_marble_to), so the stack always
                # shows the order the player is building.
                if self.marble_drag_slot is not None:
                    self.drag_marble_to(mouse_pos)
                # Dragging the view: the board follows the cursor (see
                # Game.pan_board). Only a press that began on board space with
                # no item on it pans — pressing an item picks the item up
                # instead.
                if self.panning:
                    dx = mouse_pos[0] - self.pan_from[0]
                    dy = mouse_pos[1] - self.pan_from[1]
                    if abs(dx) >= PAN_THRESHOLD or abs(dy) >= PAN_THRESHOLD:
                        self.pan_moved = True
                    if self.pan_moved:
                        self.pan_board(dx, dy)
                        self.pan_from = mouse_pos
                        self.drawing = False

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.drawing = False
                self.panning = False
                # Letting a marble go ends its reorder: inside the column it
                # stays where it was dropped, anywhere else it goes back
                # where it was picked up from (see Game.end_marble_drag).
                if self.marble_drag_slot is not None:
                    self.end_marble_drag(mouse_pos)

        if (inside_grid and not self.pan_moved and self.drawing
                and self.in_hand
                and not self.is_cell_locked(grid_x, grid_y)):
            # Blocks can only be built on unlocked squares (see
            # _place_block_at); any other item simply moves to the square the
            # player dropped it on. The placement is a board edit, so IT resets
            # the roll (before it lands — see _reset_roll_for_edit); a release
            # that puts nothing down edits nothing either.
            self._place_block_at(grid_x, grid_y)
