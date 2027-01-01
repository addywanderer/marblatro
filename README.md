# Marblatro

A physics-driven deck-builder: you build a board out of blocks (each one a
**shape** × **effect** × **scorer**), release a marble at the Start block, and
watch it score as it falls, bounces and triggers everything it touches. Between
runs each **level** opens its own shape of board and puts its own **structures**
— a pit, a mirror, a quarry — on it, which the player's **tools** open into
actions or packs of components, pre-built blocks and cards, and every run plays
under exactly one **trial**.

## Quick start

```powershell
conda activate game          # Python 3.13 + pygame + numpy
python main.py               # play
```

Dependencies are just `pygame` (2.6+) and `numpy`; there is no build step:

```powershell
pip install pygame numpy
```

## The screen

The game's furniture **floats over the board** as separate plates, each holding a
`PANEL_GAP` (10 px) of board between itself and the screen's edges (user request:
"Make each part of the top bar an overlay over the board instead of a separate
section, so each part of the top bar should have a gap between it and the edge of
the screen"): the player's five stat boxes on the top left, the run's nine-box
score display in the middle, and the trial box with the MAIN MENU, DECK and
board-square buttons (the last row being two: BUY and UNLOCK) on the top right,
with the tile that upgrades an action just under that plate. The **marble
column** is no plate of the bar at all: it hangs in the screen's **bottom-right
corner**, standing VERTICAL with the marble the next `T` rolls at its bottom
(user request: "Move the marble area to the bottom-right of the screen, and make
it vertical instead of horizontal with the marble about to be used at the
bottom"), and the count (`9/15`) reads to its left. The **round box is gone** —
the level's number is the last stat box — and so is the `BOARD` label that used
to sit over the board's corner (user requests: "Remove the 'round' box ui",
"Remove the board's label"). The score panel used to drop in from above the
screen while a marble was rolling; that mechanic is gone (user request: "Remove
the scoring display dropping-down mechanic"), so all three plates are simply
there, all the time.

The **fire** burns along the screen's **bottom edge** (user request: "Move the
fire, which is currently on the top edge of the screen, to the bottom edge of the
screen"): when a run's score passes its target, a heat-field fire simulation
(fire.py, a DOOM-fire-inspired bottom-fed temperature grid advected through a
divergence-free curl flow, drawn in the same two flat solid colours as every
other fire in the game with a faster flicker tempo) rises from the last row of
the window and burns up into the board, sized by `Game.fire_intensity`, and
fades away once the run is over.
While they burn the whole **screen shakes**, by
`ui.shake_amount(fire_intensity)` pixels — nothing at a cold board, up to
`SHAKE_MAX_PIXELS` at `FIRE_MAX_INTENSITY` (user request: "Add screen shake with
a shake amount proportional to fire intensity"): `ui.shake_offset` jitters that
throw with the clock, and `Game._present` blits the finished frame at it. A
bomb's blast throws the screen on its own account (user request: "add screen
shake when a bomb goes off"), through `Game._shake_burst` and
`ui.burst_amount`: `SHAKE_BURST_PIXELS` at the flash, gone in
`SHAKE_BURST_SECONDS`, and the shake takes whichever of the two throws is
bigger.

A press that lands on a plate belongs to that plate and to nothing else
(`Game.hud_panel_at`): the board underneath it is not the player's to click, which
is why every test that clicks a square picks one the plates leave clear.

The **board** is the whole screen behind those plates, and it is
**infinitely large** — a square is any integer coordinate, and the camera decides
which part of it you are looking at. Locked squares are not board at all:
they wear the background's own pattern, so the playable region reads as
a platform floating in the void.

The shop sells **nothing** any more (user request: "add structures as part of
the level. remove the remaining shop items"): the shelf is empty, and the
structures a run offers are the ones its LEVEL put on the board, standing on the
level's own squares. They are **free** — no padlock, no price, a tool simply
opens one where it lies — and every item the player owns comes from their deck
instead. The buying, pinning and pack-opening code is kept so a save written
before the change still works; Hoard now protects one of the player's items
per copy from being destroyed or discarded for the current level rather than
holding a shelf offer across a reroll.

A structure is scenery until a **tool** is used on it: the player starts with four
tools — **Shovel** (dig), **Flashlight** (reveal), **Screwdriver** (fix) and
**Hammer** (break) — one per verb, and using one spends it. A pit is dug into a
part pack or revealed into a **Tool Pack**, and a mirror is fixed into
Recognition or broken into Strength (`components.Structure`). The reward takes
the structure's square. The
tools are ordinary items, so the run's draw is what deals them:
`HAND_SIZE` (6) items a run, tools included.

Every structure is also drawn as an **icon** of its own (user request: "give each
structure an icon"): `ui._draw_structure_icon` paints all fourteen by hand from
pygame primitives — a hole with a stone falling into it for the pit, a bar of
water with two crystals for the pool, a silvered oval for the mirror, a clay
figure for the golem, a crate for the depot, a coin for the mint — so a board
full of them reads at a glance and no two share a look. The letter glyph is only
the fallback for a value with no art, which is how a save from an older build
still draws.

Every item says what it does in one word apiece (`components.Keyword`): **dig**,
**reveal**, **fix** and **break** are the verbs a tool offers a structure,
**consume** means the item leaves your hand and is destroyed when it is used,
whatever kind of item it is, **reusable** means using it
does *not* discard or destroy it, **draw N** means it refills
the square it left behind, **persistent** means it is *not* discarded after each
roll — a block stays where it is while the hand is re-dealt, and so does every
card — **temporary** means
it is destroyed when its time is up (an item at the end of the run it was made
for, a structure when the level is left), and **unplayable** means the item
cannot be used at all —
either it is passive (it works by being owned) or it simply does nothing, like a
lump of dirt. The sidebar prints those words under
every item — each word a chip that says its own rule when hovered — so a tool's
reach and a passive's payoff read at a glance:
**Concrete** is unplayable and pays +30 chips when a run starts
(`components.Passive`), **Brick** breaks or digs for **no energy** and says
`consume`, and **Match** reveals for 1 energy, draws an item and is spent too —
though its tile is only its verbs and its draw, because the word `consume` is
kept for the free cards (see below).
All of them arrive in a **Tool Pack**, the one a revealed pit or shed hands over.

**Using an item discards it — unless it is reusable.** That is the whole rule
(user request: "items that are not reusable should be discarded after use. this is
what the 'reusable' keyword does: items with this keyword are not discarded after
use"), and the fate is asked of the modifier alone: `Keyword.survives` reads
`Modifier.REUSABLE` and nothing else, and it is the one question
`Game._use_up_tool`, `_consume_action` and `_discard_used_card` ask. So the energy
a card or a tool asks for buys the USE, never a second one: a shovel opens one
pit, a match reveals one structure and draws its item on the way out, and the four
the player starts with are four openings.

**DISCARD means back into the deck; destroy means delete.** A used
TOOL is not destroyed — it is DISCARDED back into the DECK, and a later hand (or
anything that draws an item) can deal it onto the board again
(`Game._use_up_tool` -> `_discard_to_deck`; user request: "when tools are used,
they should be DISCARDED, not destroyed. discarded means they go back into the
deck and can be used again from there"). A CONSUME tool is the exception: it is
destroyed. A Mime block and a Lantern are DISCARDED back into the deck too (user
request: "make mime, lantern, trashcan, discard instead of destroying"), and the
run's Trash Can counts every item actually discarded this run (`_discard_to_deck`
-> `_count_discard`), while a destroyed item does not count. A tool's own "draw N"
leaves the tool out of the pool it deals from — otherwise the match would deal
itself back onto the square it just gave up. A used Reroll or other spent ACTION
(except a Lantern or an exhausted card) is DESTROYED for good
(`_discard_used_card` -> `_discard_item`).

The tile prints **consume** on the cards a use simply spends for nothing
(user request: "the ONLY cards that should have this keyword are cards that were
originally actions, and tools that cost 0 energy"): a **free action** and a
**free tool** wear it, and a card that charges energy writes no fate word at all
— its energy already says what a use costs it (`components.Action.states_fate` /
`Tool.states_fate`). The word says what USING it costs — the item leaves your
hand and is destroyed, whatever kind of item it is. Two
free tools stay quiet: the **Excavator**, whose own line says what a use costs it
(a lump of Dirt in the deck), and **Sheer Luck**, which carries no fate word at all
(user request: "remove the 'consume' keyword from the sheer luck card") — a tool
is only ever sent back to the deck, so the word told the player nothing. A lump of
Dirt itself reads `unplayable`, because it can never be used and so is never spent.
An item carrying the reusable modifier prints **reusable** instead (the Lacquer
action pours it) and is the only thing that stays in hand — and only an item that
charges energy can carry it (see below).

**A used card is discarded unless it is reusable** (user request: "when a card
is used, discard it unless it has the keyword reusable"). Every spent card goes
through one fate door, `Game._discard_used_card`: a spent action
(`_consume_action`) and a Reroll turning a structure over. A Lantern and an
exhausted card are DISCARDED back into the deck (counted for the Trash Can); any
other spent action is destroyed. A card carrying the reusable modifier simply
stays in hand — used, not used up.

**A free item can never be made reusable** (user request: "make all current items
not able to make 0-energy items reusable"). Reusability buys a second USE, and a
second use of a free item costs the run nothing at all — so the rule is closed at
the source rather than at the modifier: `components.can_be_reusable` says an item
is eligible only while `item_energy_cost` is above zero, and the three readers of
the modifier all ask it. `Modifier.can_apply` refuses to pour it on,
`Keyword.survives` spends the card anyway and `Keyword.of` prints no word for it,
so a free item that somehow carries the modifier (a save from before the rule, or
a **DeepSeek** discount that made a priced card free) simply behaves as if it were
not there. The Lacquer and the Reusable graft say why by name — `"{name} costs no
energy — a free item can never be made reusable — {action} kept"` — and keep
themselves. **Sheer Luck** also carries no fate word at all (user request:
"remove the 'consume' keyword from the sheer luck card"): a tool is only ever sent
back to the deck, so the word was saying nothing it did not already do.

An ACTION plays by the same fate rule as a tool: every one is a one-shot and says
**consume**, so Death, Cleansweep, Lantern, Eyeball, Deep Pockets, Dynamite,
Horseshoe, Stormcloud, Floor plans, Toad juice and Lacquer all go up in the using,
each costing its own point or two of energy while it does. An action a PACK dealt
never joined the hand, so one that carries the modifier is adopted into the action
area at that moment. An item that CHARGES energy can be made reusable with the
`Modifier.REUSABLE` modifier, which prints the word and makes the rule leave it
alone (and takes the `consume` word off, since the two are opposites) — a free one
cannot, see "a free item can never be made reusable" below.

Two different fates are named apart here. A DISCARD puts an item back into the
**deck** (`_discard_to_deck`): a used TOOL (unless it is a CONSUME tool, which is
destroyed), a Mime block, a Lantern, an exhausted card on the use after its
protected uses, and anything Smelly Socks or a **Horseshoe**/Jug sweep sends
back. The run counts every such discard for the Trash Can. A DESTRUCTION deletes
the item (`_discard_item`): Wasteful's pair, Toad juice, a CONSUME tool and a
spent non-Lantern action. Destruction does not count as a discard.

The tool catalogue is twenty-four (`components.Tool`), and the twenty beyond the
starters are one per gap the starters leave plus the six former modifier items
that are tools now. Every one of them is discarded to the
deck by its opening — the "Spent?" column says so for the record, not to tell them
apart — so what separates them is the energy they charge and what they do to the
reward:

| Tool | Verbs | Energy | Spent? | What it adds |
|---|---|---|---|---|
| **Glowstick** | reveal | 0 | to the deck | the free one-shot for the reveal half: a no-energy way into the card, action and tool packs |
| **Pry Bar** | dig + break | 2 | to the deck | the two-verb tool — answers 9 of the 14 structures in one swing, at two of a run's three energy |
| **Chisel** | fix | 1 | to the deck | **shapes the reward**: the pack comes out `amount` rungs up the size ladder (Normal → Big → Jumbo → Mega → Giga) — and a door that holds no pack gives up a COPY of its item per rung instead |
| **Gilding Cloth** | fix + reveal | 2 | to the deck | **shapes the reward**: it arrives `amount` QUALITY tiers higher, so what is kept is worth double |
| **Wrecking Bar** | break | 1 | to the deck | **sweeps**: opens the target *and* every structure standing in the four squares around it that answers break, for one swing |
| **Multi-Tool** | all four | 1 | to the deck | answers any door there is, for one energy — the breadth is what the energy buys (user request: "make multitool cost 1 energy") |
| **Excavator** | all four | 0 | to the deck | answers any door free, and packs a lump of **Dirt** into the deck each time (`Tool.MAKES`). The *tool* is an Excavator now; the SCORER of the same name is still the Drill |
| **Pickaxe** | dig | 1 | to the deck | digs, and strikes a **Spark** onto your board, where it is a click and an S away (see the "a card that makes an item" rule) |
| **Spark** | reveal | 0 | to the deck | the cheapest opening there is — and **temporary**, so it is gone at the end of the run |
| **Vodka** | — | 1 | to the deck | **modifies a card**: 3 stacks of *forgotten*, so it cannot be drawn until they wear off (`Ability.MODIFY`) |
| **Sheer Luck** | break + fix | 0 | to the deck | the **Epic** free opening: the break-and-fix half of the two starters for nothing, which is why it costs what an Epic costs ($46) and not what its energy does (user request: "add a tool, 'sheer luck' (epic). break or fix for 0 energy"). It wears no fate word — and, being free, it can never be made reusable |
| **Golden** | — | 1 | to the deck | pours *golden* onto one of your own items, doubling its magnitudes and raising its tier |
| **Diamond** | — | 1 | to the deck | pours *diamond* onto one of your own golden items, doubling it again |
| **Negative** | — | 1 | to the deck | makes one of your own items negative |
| **Version 2** | — | 1 | to the deck | upgrades one of your own upgradeable tool cards to its v2 |
| **Reusable** | — | 1 | to the deck | makes one of your own tools reusable |
| **Token** | — | 1 | to the deck | turns one of your own blocks into a token that fires for 1 run |
| **Dirt** | — | — | never used | does nothing at all: `unplayable`, and the price of the Excavator |

The two that shape a reward carry an **amount** (`Tool.AMOUNTS`), so a golem can
fold two of them together: a golden Chisel pushes two sizes, and the sidebar
prints what the number means (`Tool.AMOUNT_LABELS`). A step of shaping means
"more of the same" either way: a PACK grows a size, while a door that holds a
single item — the mirror's Recognition, say — hands over one more COPY of it per
step, since there is no pack to grow (user request: "for structures that do not
give packs, make tools that push a structure's pack size higher just add another
copy of whatever that structure gives"). `Game._structure_rewards` builds what a
door hands over and `Game._adopt_rewards` seats the first on the square the
structure gave up and deals the rest their own (`2x Recognition` in the report).

Every tool in that table is SPENT by its use — "Spent?" is the rule, and only the
Reusable modifier changes it — but the WORD **consume** is printed on the free
ones alone: the Glowstick, the Spark and the Brick say it, the Excavator's Dirt
says what a use costs it instead, and a tool that charges energy writes no fate
word at all (user request: "the ONLY cards that should have this keyword are cards
that were originally actions, and tools that cost 0 energy").

**An item a card MAKES lands on the board** (user request: "when a card creates
another item, that item should be on the board unless stated otherwise. For
example, when I use the 'pickaxe' card on a structure, it should create a spark
on the board that I can use immediately."). It is the same door everything the
player GAINS goes through — `Toolbox.add` -> `Game._on_item_gained` — so the
Spark a Pickaxe strikes takes a free square and is a click and an S from the next
door, rather than something the player has to wait for a draw to see again
(`Game._make_tool_leftovers`). The stated exception is the by-product that can
never be used at all: a lump of Dirt takes deck space rather than a board square,
which is what the Excavator's own line says it does, and
`components.can_be_used` is the one question that tells the two apart (the item's
own `unplayable` word).

Every item carries an **amount** — its magnitude (`items`: a block's is its
scorer's, a card's or an action's is its own, a Concrete's is the 30 chips it
adds) — so one number means the same thing wherever an item is read: the sidebar
prints it, a golem folds it, and the save file writes it down without asking
whether an item has one. A structure and a pack carry 0: what they hand over is a
fixed reward, not a number of their own.

Tools run on **energy**: the bar in the top bar holds `MAX_ENERGY` (3) pips, every
opening spends the tool's own cost (`Tool.ENERGY` — 1 for a starter, 0 for a
brick), and the bar is SET back to the player's max whenever a **roll** or a
**level** changes — so every build phase opens on a whole bar and can open three
energy's worth of structures (user request: "When the roll or level changes, set
the player's current energy to its 'max energy', which starts at 3 in the game").
The bar is allowed to hold MORE than the max (user request: "The player can have a
higher current energy than their max energy"): what GRANTS energy — the Packed
scorer, an action that pays for eating a card — is applied on top of the refill,
and the extra point draws as its own pip in the bonus colour (`ENERGY_BONUS_COLOR`)
beside an `ENERGY 4/3` label. Hovering it says so.

Everything the player owns lives in their **deck**, and the board shows only the
**hand** drawn from it: the player's **hand size** of random items — `HAND_SIZE`
(6) to begin with — dealt onto the board whenever a run is committed, and a
brand-new game deals them at once, so its first hand is the four tools it owns (a
draw deals what there is). After all of a run's marbles reach the finish, the
hand's NON-BLOCKS are put back in the deck and a fresh hand is drawn, while the
blocks the player built stay standing where they put them (user request: "after
all marbles reach the finish, discard all items that are not blocks and draw new
items equal to the player's hand size, which starts at 6"). Every
**Foresight** the player has used widens that hand by one item for good (user
request: "after using the card 'foresight', make the player draw 1 extra item
each run"): `Game.hand_size` is
`HAND_SIZE + foresight_draws + Dealer`, and it is what the draw, the saved-hand
restore and the DECK button's report all read. The two role blocks — the
**Start** and **Finish** blocks — are never dealt; they stay on the board so a
run can always be built. The **DECK** button in the bar opens an overlay listing
the whole deck, with the items currently drawn framed green, and says how many
this run drew. Under it, the **BUY** half of the board-square row buys a unit for
`$7`, and with the **UNLOCK** toggle beside it thrown on, a click on a locked
square spends one to open it.

## Controls

The board is the hand: the items drawn from the deck lie on board squares (six of
them to begin with — the player's hand size), and the rest of the deck waits
behind them. The blocks you build stay where you put them from run to run. The
tools are items like the rest, so a run that draws one can open structures and a
run that does not cannot.

| Input | What it does |
|---|---|
| Click an item on the board | Flip its switch — every item is selected by the same toggle: on highlights it, a second click turns it off, and no other item changes. Any number can be on at once. **The first item switched on is the actor** — the one that gets used up — and every item switched on after it is one of its targets. Selected items are colour-coded: green for the actor about to be used, red for targets, and yellow for an independent use with no targets (`Game.selection_color`). A second click on a BLOCK that has been turned since it was selected (see **A**) sets it down again where it stands instead of switching it off (see `Game._rotation_pending`) |
| Click anything that is not an item | Turn every switch off: the void around the board, a locked square (even with a Board Unit in hand — though with the bar's UNLOCK toggle **on** that click opens the square instead, see `Game._spend_board_unit_on`), the bar |
| Left-click an empty unlocked square | Put the selected item down: a block is built on that square, anything else — a component, a card, an action, a structure, a tool — is moved there |
| Drag from an empty square | Grab the board and drag it: the board (and the background pattern behind it) moves with the cursor, so you can travel anywhere on the infinite board. A press that never moves is still a click |
| Right-click a shop offer (a save from before the change) | Buy it: that very tile is unlocked where it lies and the locked shop item disappears, so it can be used this run; a pack becomes a pack item you open with `S`. A structure is FREE and is not bought at all — arm a tool on it and press `S` |
| Middle-click one of your items on the board | Hoard: protect it for the current level so it cannot be destroyed or discarded — one item per copy of the Hoard card. Blocked: Death, Recycling, Spirit, Toad Juice, Wasteful, Horseshoe/Jug sweeps, and the roll boundary (a hoarded item stays where it is through the next roll). Protection ends at the level boundary |
| Right-click anywhere else | Nothing |
| Hover anything | The sidebar describes it, in a box in the screen's **bottom-left corner** (10px from both edges): shape, effects, scorer, trigger limit; for a structure, what opens it; for the cash and energy readouts, what they are made of. An open **pack**'s options and the **shop counter**'s offers are read out the same way, each priced as the place prices it. Its **tier** is a tag beside its card face (or under its name when it has none), the box's top-right corner shows what a use costs — the number of **targets**, then the **energy** — and its **keywords** are chips: hover a word to read that word's rule, or hover the box under the name to read what the item's **group** is for (the box stays put while the cursor is inside it, and an item standing under it still wins). No suggestion line is printed at the bottom |
| **A** | Rotate the block being placed by 90°. A block standing on the board turns too: select it, press A as many times as you like, then click the block to set it down where it stands (user request: "the player should be able to select a block, rotate it, and then place it back down in the same place"; see `Game._rotation_pending`). The ghost under the cursor shows the angle the block will be built at, and it stands in for the block at that square |
| **S** | The context action: use the selected action on its targets, use the selected **tool** on the selected structure, open the selected pack, use a **Wasteful** block with one other item selected, use a **Mime** block to deal a tool for 1 energy, assemble the selected parts into a block, disassemble a selected block — with nothing selected it opens the shape pop-up for a plain block (the pack overlay, one option per shape; keeping one builds the block with that shape, no effects and no scorer, and CANCEL builds nothing). The first five are the ABILITIES (`components.Ability`) and fire through one dispatcher; an action or a tool needs exactly the number of targets it asks for, and nothing happens without them |
| **B** | Sell the selected item (the actor): half its price, or — for a STRUCTURE, which is free — half of what its opening would have paid (see `Structure.worth`). A BLOCK standing on the board is the player's item like any other, so it sells where it stands for half of what the item it was built from cost (a wall assembled out of nothing is worth $0 and still comes off the board). Only a Start or Finish block, an enemy and a prop are refused (user request: "I should be able to sell everything on the board except for the start and finish blocks, enemies, and props"), and an item the player does not own is not for sale |
| **D** | Pay cash to raise the selected block's trigger limit |
| **G** | Odyssey: put the selected block/component away for the level; when it returns it pays 7x its sell price in cash. Odyssey cannot put itself away |
| Click a locked square (UNLOCK toggle **off**) | Nothing opens: the toggle is what turns the player's ability to unlock on and off (user request: "If the player tries to unlock a board unit and unlock is off, then do not unlock that board unit. The toggle for unlocking being on/off turns the player's ability to unlock board units on and off"). The click still turns every switch off, and a message says which switch to throw |
| Click a locked square (UNLOCK toggle **on**) | Unlock it for one Board Unit you are holding (the marble can travel there, and items can be laid out on it); without a unit, a hint to buy one — a click never buys one (user request: "Make the player only able to unlock board units when they own board units") |
| Click the BOARD UNIT button in the bar | Buy one Board Unit ($7), then throw the UNLOCK toggle on and click a locked square to open it. The button shows the price and how many you have |
| Click the DECK button in the bar | Open the deck overlay: every item you own, the ones drawn onto the board framed green. Any click (or Esc) closes it |
| Click the HOME button under the board-square row | Put the board's view back where the save began — the camera and the zoom both (`Game.go_home`) |
| Click the roll-speed toggle under HOME | Cycle the roll simulation speed through `0.25x / 0.5x / 1x / 2x / 3x` (`Game.toggle_roll_speed`, `ROLL_SPEED_VALUES`) |
| Turn the mouse wheel over the board | Zoom the board in and out, `ZOOM_STEP` a notch, about the cursor (`Game.zoom_by`) |
| **T** | Roll the marble at the BOTTOM of the **column** in the screen's bottom-right corner. The run's FIRST roll starts the run (it rolls the trial and releases the marble); every later roll in the same run just launches another marble, so the damage the earlier rolls did stands. A roll SPENDS its marble when it ends, and the marbles above it **drop into its place**, so T releases the next marble the moment the last one reaches the finish — the run keeps going while it has marbles (in BOTH modes: an adventure level rolls again for as long as it owes a foe, exactly as an endless wave does), and each marble's score is added to the ones before it (see `Game.start_roll` / `_end_roll` / `_compute_total_score`). With the run over, T says so instead of doing nothing — Y is what moves on |
| Drag a marble along the **column** | Change the order the marbles fall: the marble follows the cursor and the ones it passes move back a slot, so dropping it in the front (left) slot makes it the next one T rolls. Letting go outside the column puts it back where it was picked up (see `Game.begin_marble_drag`) |
| **R** | Reset the last ROLL, and nothing else: the marble used for it comes back to the **front slot**, the damage it did is undone, every enemy goes back to where the roll found it, every block gets its **full trigger count** back, the items the roll's end discarded and redrew come back too — the hand is exactly the one the roll was played with, not the redraw's — and the trial, the build and the run's earlier rolls all stay (user request: "the only thing r should do is restart the roll" ...and "when the player presses r, undo the items that were discarded and redrawn: the player should have the same items as in the previous roll, instead of new ones", and "on restarting a roll by pressing r, refill all block triggers"). Reaching the end of that roll again draws the same hand it did the first time, so R is never a way to reroll it (see `Game._roll_hand_rng`). A run that has not rolled yet, or one whose result has already settled, has nothing to reset — R then only says so, and never restarts a level. Nor does a roll that has ENDED with something the player changed that the marble cannot undo in — a pack opened, a tool or an action used, a purchase or an upgrade made (see `Game.reset_roll` / `_block_roll_undo`). While the marble is STILL ROLLING R never refuses: anything the player does to the board then resets the roll first and stands (user request: "the player should always be able to reset when the marble is still rolling. if the marble is rolling and the player does anything at all to modify the board, then reset the run"; see `Game._player_changed`) |
| **V** | Turn every placed block back into a loose block |
| **SPACE** | Pause |
| **Y** | Move on to the next level, and nothing else: after a level it banks the cash and advances the round; **during** a level it gives up on it — which counts the level as lost, unless the level's score has already cleared it, which it records as CLEARED instead (see `Game._give_up_level`) — and lays the next one out **in the same press**. It answers at any point of the level, between a run's rolls too, so a player who wants to move on never has to roll another marble first (user request: "the only thing y should do is move on to the next level") |
| Click the bar's UPGRADE tile with a pack selected | Buy one step up the pack's size ladder for cash: an item pack walks Normal → Giga, and a ball pack walks 4 → 5 marble options, still keeping one (see `Game.pack_upgrade_cost`) |
| Any other key after a level | Nothing: a finished run is committed the moment it settles, so no key and no click takes a level back (user request: "Currently the player has some ways to restart the level, for example by pressing y once and then r in endless mode. Remove these mechanics and only allow the player to restart the roll") |
| **P** | Save to the active slot. The game also autosaves to it every 30 seconds — writing the run exactly as it stands, between its rolls: banked score, damaged foes and the marbles it has spent all survive, and the save is not a level start, so it deals no extra pack. A FINISHED run is moved on before the slot is written, so a save never holds one (see `Game._settle_finished_run` / `_tick_autosave`). Each save replaces the slot atomically and leaves the save before it as `saveN.bak`, which is what a slot reads when its own file is damaged or turns up older (see the save-integrity rules) |
| **F2** | Toggle the CRT screen filter |
| **ESC** | Back out of menus |

## How the code is laid out

| File | Role |
|---|---|
| `components.py` | **The source of truth for game data.** Enums for shapes, effects, scorers, conditions, cards, actions, packs, structures, tools and trials, plus their `NAMES` / `DESCRIPTIONS` / `PRICES` / `COLORS` / `GLYPHS` / `ORDER` tables, the price helpers, the magnitude roll (see `MAGNITUDE_SPREAD`), the `Ability` table (what an item needs, what it costs, and the method that does it), the `Keyword` vocabulary, the `Group` families every item belongs to, the `Modifier` table and `Modifiable` mixin every item's mutable state lives on (golden, forgotten, temporary, token, …) and the `Quality` tiers a golem leaves (see `_draw_quality_mark` in `ui.py`). |
| `main.py` | The **entry point** and the game's single namespace. The pieces below are re-exported from here, because the code and the tests refer to them as `main.Block`, `main.Game`, `main.SHOP_COORDS`, …; it also wires the drawing helpers onto the classes (`Game.draw = ui.draw`) and runs `python main.py`. **It contains zero drawing code and almost no logic.** |
| `config.py` | Every tunable: the colours, the layout geometry (every rect and panel coordinate), the prices, and the score scales. |
| `rolling.py` | The rolls and prices an item is built and valued with: magnitudes (every slot an item declares, around the catalogue average — `roll_item_magnitudes` / `catalogue_magnitude`), the cards and match groups the shop offers, the key/portal numbers, resale prices. |
| `blocks.py` | `Block`: one square of the board, with its shape, effects, scorer and rolled magnitudes. |
| `enemies.py` | `Enemy`: a `Block` the marble fights instead of scoring, built from an enemy TYPE's parts (shape + effects + an enemy scorer — see `components.ENEMY_PARTS`). What makes it an enemy is its SCORER (`Block.is_enemy`); the behaviours that must not be strippable (munching the marble, the armoured three-hit limit, the coward's flight) are read from that scorer, and its slide as a drifter is the ordinary gondola effect. A marble's hit deals its `chips x mult` as damage and then HALVES both, so the marble keeps half of what it built and its next blow lands for a quarter. `plan_index` is the level plan entry it belongs to — what lets the layout pass find it after the player MOVES it, and what tells it apart from an enemy the player rebuilt (which has none and is handled like any of their blocks). The numbers and the roster live in `components.py` (`EnemyType`, `ENEMY_PARTS`, `ENEMY_HP_SHARE`, ...), and a level's enemies share out the run's old required score between them by scorer (`components.split_enemy_health`). |
| `items.py` | What the player owns: `BlockItem`, `CardItem`, `ActionItem`, `ItemPack`, `StructureItem`, `ToolItem`, `PassiveItem`, `ResourceOption`, `ScorerToken`, `CashBreakdown`. |
| `shop.py` | The `Shop`: the offers standing on the board -- an empty shelf now, since the LEVEL owns the structures -- plus the buying paths a save from before the change can still use, and the roller every pack's options still go through. Hoard's pins live in `Shop.locked` as item uids (see `Game.hold_key`). |
| `toolbox.py` | `Toolbox`: the player's portable items (loose blocks and components). Ownership only — where an item stands is the game's business, and an item with no square is in the deck (see `game_deck.py`). |
| `game_deck.py` | The deck: which items are drawn into the hand, the draw at the end of a run, and returning a purchase to the deck. |
| `marble.py` | `Marble`: the ball's physics state and its trail — and `MarbleColumn`, the top bar's column of marbles: a ROW of `MARBLE_COLUMN_CAPACITY` roomy slots drawn left to right, its front (left) slot holding the run's next marble (see `Game.sync_marble_column`). `_configure_marble_type` puts a type's `components.MARBLE_STATS` row on a marble, so a marble carries its own rules and the hooks only ask it what it is. |
| `game.py` | `Game`, assembled from the feature mixins below — one object, but its ~300 methods live in the module that owns their subject. |
| `game_*.py` | The mixins: `game_core` (setup, locked squares, profiles), `game_input` (the event loop), `game_build` (placing and assembling), `game_store` (purchases and packs), `game_slots` (cards, actions, slots), `game_actions` (the one-shot actions and `_use_ability`, the single dispatcher behind `S`), `game_inventory` (Spirit tokens, banking and selling), `game_economy` (money and resource points), `game_describe` (info-box text), `game_frame` (update, autosave, achievements), `game_runs` (runs, trials, score, gondolas), `game_contact` (what touching a block does), `game_payoffs` (xMult, Procrastination, block scoring), `game_ending` (cash out, continuing, the main loop). |
| `ui.py` | **All drawing.** Screens (`draw`, `draw_title_screen`, `draw_collection`, …), the board and marble rendering, the sidebar and every info box, the icon art, and the shared font table. Functions take the object they draw as their first argument; `main.py` keeps thin delegating wrappers (`Game.draw`, `Block.draw`, …). |
| `scaled_canvas.py` | `ScaledCanvas`: the stand-in for the window the zoomed board is drawn through, which turns the board's world-pixel drawing into window pixels at the zoom — scaling every patched `pygame.draw` primitive, blitting pictures at that resolution, and holding `CrispText` (glyphs rendered at window resolution but measured in world pixels). |
| `physics.py` | The marble simulation: per-frame integration, every collision shape, effects like portals, magnets and black holes. |
| `cards.py` | The card hooks that fire on collisions, run start/end and sales. |
| `sounds.py` | Every sound effect, synthesized as waveforms at import time (no audio files). |
| `crt.py` | The optional CRT post-process (barrel warp, scanlines, vignette) applied by `Game._present`, and the icon filter (`apply_icon`) a NEGATIVE item's icon wears. |
| `juice.py` | The juice: the sparks, rings and shards a score (or a destroyed block, or the finish) throws — `Spark`, `Ring`, `Shard`, the per-kind `BURSTS` table, `BLOCK_FLASH_SECONDS` and the bounded screen `SHAKE_KICKS` (see `Game._emit_fx`). |
| `save_system.py` | Serialising a game to `profiles/<profile>/saves/saveN.txt` and reading it back — atomically, with the previous save kept beside it as `saveN.bak` (see the save-integrity rules below). |
| `profiles.py`, `player_paths.py` | Profiles (each with its own saves, achievements, collection, metagame and tutorial progress) and the one place that decides where player data lives. |
| `character.py`, `tutorial.py` | Pip, the character who speaks the bottom-left helper text (portrait, name, colour and story placeholder in `character.py`), and the first-profile tutorial Pip tells when a new profile is created (`tutorial.py`, persisted per profile as `tutorial.json`). |
| `metagame.py`, `achievements.py`, `collection.py` | The persistent extras: dice and permanent upgrades, achievements, and what the player has discovered. |
| `fonts/` | `garet-heavy.otf` (all UI text) and `MARBLERUN.ttf` (the title face). |

Conventions worth knowing before editing:

* **A save plays one of two MODES.** User request: "make saves have 2 different
  modes: endless and adventure. adventure mode is the current game. Endless mode
  has no levels: unlocked board squares are the same and conserved across runs.
  all structures are random, and all enemies are random." `components.Mode` holds
  the two, `Game.mode` carries the save's own and the new-save screen picks it
  (`MARBLE_MODE_ADVENTURE_RECT` / `MARBLE_MODE_ENDLESS_RECT`); a save written
  before the picker existed reads as adventure (`DEFAULT_MODE`). ADVENTURE is
  everything below — the authored levels. ENDLESS has no level: `current_level()`
  returns an `EndlessLevel` whose `cells` are the squares the player already
  unlocked (so laying a wave out opens nothing and the board is conserved), whose
  `props` are empty, and whose structures are ROLLED per run by
  `Game._roll_endless_plan` — four random kinds on random free squares. An
  endless wave deals NO ENEMIES for now (user request: "in endless mode, remove
  enemies for now and just add up the score when all marbles reach the finish:
  the player passes if that score exceeds the requirement"), so its run is
  passed on its settled score rather than by clearing a cast; `ENDLESS_ENEMY_COUNT`
  and the roll that uses it are kept for when the foes come back. The wave is
  rolled ONCE per run and kept
  in `Game.endless_plan` (saved), so a roll reset (R) and a load deal the same one;
  only advancing to a new run rolls a new one. Everything downstream — the tools,
  the debt of enemies owed (zero, with no foe in the wave), Picky's structures
  (any kind, since the wave is random anyway) — reads an `EndlessLevel` exactly
  as it reads an authored `Level`, so there is no second copy of any of it.
* **A run is a LEVEL, and its goal is its enemies.** `components.LEVELS`
  holds the 24 levels (one per run), and every level opens about the same
  NUMBER of board squares in a different SHAPE: a plain arena, a field with
  pits punched in it, two tiers joined by a neck, an hourglass, a tower with
  shelves and an accelerator, a cross, two rooms and a corridor, a ring, four
  corner rooms joined by thin corridors, detached islands. Levels also place
  their own PROPS (`components.PROP_PARTS`): wall pillars, bouncers, ice,
  accelerators to climb with, pistons, phase blocks, slopes, shelves, a cable
  car, and a key with its lock. Props are level furniture, not the player's:
  they cannot be selected, sold, taken up or built over.
* **Every level's cast gives up one foe.** User request: "remove 1 enemy from
  each level for both adventure and endless." `components.LEVEL_ENEMY_CUT` (1)
  is the difficulty dial over the authored casts: `_level_enemies` drops a
  level's last foe standing on one of its own opened squares, so a level that
  BURIES a foe in its wall (a Board Unit decision, see `Level.is_buried`) always
  keeps it, and a level that authors a single foe keeps that one — a run is never
  dealt nothing to fight. The cut applies to an `EndlessLevel`'s rolled cast too
  (when its wave deals one — it deals none for now), which is why an endless wave
  used to deal 1-3 foes for `ENDLESS_ENEMY_COUNT` (2-4).
* **An enemy IS a scorer.** User request: "make enemies a scorer ... the idea of
  'enemies' are parts that must be destroyed for the level to be passed ... they
  cannot be destroyed by cards that can destroy the player's own items. different
  types of enemies are embodied by different ways they are combined with shapes
  and effects." So an enemy is an ordinary `Block` whose scorer is one of
  `components.Scorer.ENEMY_SCORERS` — `ENEMY` (the plain foe), `COWARD`,
  `ARMOURED`, `MUNCHER` — and `Block.is_enemy` is a PROPERTY derived from that
  scorer, so there is no flag to lose: a block wearing an enemy scorer IS the
  level's, and swapping its scorer stops it being one. The TYPE is the
  combination: `components.ENEMY_PARTS` builds each roster entry from parts the
  game already has, which is the user's own example in data — **Drifter = rect +
  GONDOLA + the plain foe scorer** (its slide is the ordinary cable-car pass, see
  `Game._update_gondolas`), **Slime = rect + the plain foe scorer**, **Coward /
  Beetle / Maw = rect + the coward / armoured / muncher scorer**. Each type keeps
  its name, description, tile colour (`ENEMY_COLORS`) and share of the level's
  health. A block that wears an enemy scorer without being a roster `Enemy` —
  the build PREVIEW of an enemy in hand, a loose part on the board — is still
  drawn (in its scorer's colour, with no health bar, and as a ghost when it is a
  preview) rather than read for a roster colour it does not have (user report: a
  crash on clicking an enemy).
* **What makes an enemy HARD lives in its scorer, not in an effect.** User
  request: "Behaviors that are integral to an enemy's behavior and that would
  greatly reduce the enemy's power when removed should be incorporated into the
  enemy scorer; this is so players can't cheese a hard enemy by disassembling it
  and removing the parts of it that make it difficult." The muncher's munch, the
  armoured beetle's three-hit limit (`ARMOURED_HITS`) and the coward's flight are
  all read from `Scorer.is_muncher` / `is_armoured` / `is_coward` in
  `enemies.Enemy` and `Game._damage_enemy`, so there is nothing on the block to
  take off — and the player never gets the chance anyway (next bullet). The
  enemy's info box names its scorer and prints that rule
  (`Scorer.ENEMY_RULES`).
* **Nothing that destroys the player's OWN items can destroy an enemy.** User
  request: "they cannot be destroyed by cards that can destroy the player's own
  items." `Game.is_enemy_item` asks the SCORER, so it answers for a block on the
  board and for a loose `BlockItem` that carries one, and every door that sells,
  throws away, duplicates or destroys an item asks it first:
  `_unsellable` (the plain sale AND the Death action),
  `_discard_item` (Wasteful), `_action_spirit`, `_action_recognition` (a copy
  would be a block with an enemy scorer in the player's deck) and the Bomb blast
  (`_blast_bomb` — the scorer's immediate detonation and the cell a bomb CARD
  primes alike). Only the marble can defeat one. `_action_anointment`'s v2 sweep also leaves the cast
  alone: handing a Slime a gondola would quietly make it a Drifter. Taking one
  APART (F) is a different door and is allowed — see the next bullet.
* **The player may select, move and take apart an enemy — but only a marble's
  blow pays the level's debt.** User request: "the player should be able to
  select enemies just like normal blocks and disassemble them or move them at
  will", with the rule that keeps that from being a way to win: "you can only win
  if the enemy is destroyed, not if it is disassembled. this can only happen when
  a marble deals damage to it. disassembled enemies can only be reassembled for
  the player to be able to win the level." So an enemy is no longer filtered out
  of `board_item` — it is selected like a block, moved AS ITSELF
  (`Game._move_enemy` keeps its type, health and plan entry) and taken apart for
  its parts, enemy scorer included (`_disassemble_block`, on **F** — the key the
  board's own messages promise; S still takes a block apart too when no parts are
  assigned to the next block). What a level is owed
  is therefore a KILL COUNT, not the heads left on the board:
  `level_enemies_required` is fixed when the level is laid out,
  `Game.enemies_owed()` is that minus the kills a marble has landed, and only
  `_defeat_enemy` (called from `_damage_enemy`) counts. A disassembled or
  defeated plan entry is marked settled in `Game.spent_enemies` so no layout pass
  deals it again, and a rebuilt enemy (`_place_block_at` builds an `Enemy` from a
  chosen enemy scorer, at the health `_enemy_health_for` says that scorer is
  worth on this level) has no plan index: it cycles with the hand, counts as the
  player's own square, and can be taken up — killing it is what settles the debt.
  Both halves ride through a save (`level_enemies_required`, `spent_enemies`,
  and a rebuilt enemy as a block with `enemy_type`). So does the DAMAGE already
  done to the level's own cast: the layout pass heals every foe it deals, so
  `_level_enemy_hp` writes each standing foe's health into the save by plan
  index and `_restore_level_enemy_hp` puts it back on load — a run is saved
  between its rolls, so a load has to resume a half-fought level (user report:
  "when the game autosaves, it resets the run").
* **A kill belongs to the attempt, so R puts the cast back.** User request:
  "enemies should reappear when the run is reset (when the player presses r)."
  `Game._restore_enemy_cast` runs inside `reset_run`, before the `_begin_level`
  that follows it: every foe a marble KILLED stops being settled and the layout
  deals it again on its own square at full health, so the debt is whole for the
  new attempt. Two things are deliberately left alone. A foe the player took
  APART is not dealt again — its parts are in their hands, so `stripped_enemies`
  remembers which settled entries were stripped rather than killed, and dealing
  the foe too would hand out its scorer twice (the distinction rides through a
  save, and an older save with no `stripped_enemies` key is read as "all
  settled = stripped"). A kill of a foe the player REBUILT is not undone either,
  because the parts it was built from went with it: there would be nothing to
  rebuild a second time, so an R would strand the level. A foe the player DID
  rebuild is healed and put back on its own square by the same reset — it is not
  a plan entry, so the level's layout never touched it and it used to keep the
  damage, the armour and the drift it had when the attempt ended (user report:
  "foes that are disassembled and then reassembled are not reset when the run is
  reset"). And a foe whose square
  the player has since built over is not owed again — the level never owes a foe
  the board cannot hold.
* **Enemies stand where their level puts them**, usually at opposite ends, so
  the marble has to be driven up as well as down. An enemy placed on a square
  its level does NOT open is BURIED in the wall: it is drawn inside the wall
  and can only be reached once the player buys that square with a Board Unit,
  which is exactly what those Deep Pits levels are asking about. A moving
  enemy keeps to the playfield and turns round at the edge of its room — a
  coward at the edge of the unlocked board (see `Enemy.can_stand`), a drifter at
  the end of its cable-car lane (`Game._gondola_lane`).
* **A level asks for the score its run used to require.** The enemies' health
  IS that number (user request: "make the sum of all enemies' health equal to
  the total required score that was originally there before the system was
  changed to enemies"): `Game._level_health_budget` reads the run's
  `required_score` -- still computed for every run, still doubled by Sky High
  and zeroed by Grace v2 -- and `components.split_enemy_health` divides it
  between the enemies that reach the board, whole numbers summing to it
  EXACTLY, in the proportions `components.ENEMY_HP_SHARE` gives each enemy
  SCORER (the scorer is what an enemy is). So the old difficulty curve is back:
  level 1 asks the schedule's opening target — `REQUIRED_SCORE_START`, 1,000:
  every required score is ten times what it was (user request: "multiply all
  required scores by 10") — the last level asks what the doubling carries it
  to, and a level never holds a fixed per-kind HP again. `ENEMY_HP_SHARE` is only the
  SHAPE of the split (a Maw is worth about two plain foes); the level decides the
  total.
* **An ENDLESS run is passed on that score itself.** User request: "in endless
  mode, remove enemies for now and just add up the score when all marbles reach
  the finish: the player passes if that score exceeds the requirement." An
  endless wave lays no foes out, so there is no health to spend the budget on and
  no cast to clear: the run's moves are its MARBLES, and every roll that comes
  home hands the column's next marble to T instead of ending the run (user
  request: "when the marble reaches the finish, the player should be able to
  press t to release a new marble"). Each marble's payoff is added to the ones
  before it (`_compute_total_score` is the roll's own worth plus `score_banked`,
  user request: "preserve the score of the previous marbles: if one scores 100
  pts and this one scores 200, the total score should be 300"), so the run
  settles when the COLUMN RUNS OUT — or when the player gives up with Y — and
  `Game._handle_block_contacts` passes it when that score reaches the run's
  `required_score` (it fails otherwise — still a LOST run, still one of the three
  that ends a game). The top bar says so instead of counting foes:
  `ui.draw_score_display` prints the wave's name and "`<target>` TO PASS" in
  green once the score is there and red until it is.
* **A level is laid out BEFOREHAND, and starting a run only puts it back.** A
  level becomes current when a brand-new game opens (`_reset_board_to_start`), on
  the CONTINUE between runs (`_continue_run`), after the game-over screen
  (`_begin_endless_play`) and when a save is loaded (`_load_save_data`), and it is
  laid out then — its squares opened, its props, structures and cast standing on
  their own squares — long before the player presses T (user request: "load the
  level beforehand instead of when the game updates so that the level does not
  appear to change randomly"). Laying it out again (`Game._begin_level`) never
  RE-DECIDES anything for the same level: the props go back on the level's own
  offsets (`_place_level_props`), an enemy is found by its PLAN ENTRY
  (`Enemy.plan_index`) rather than by its square — so one the player moved stays
  where they left it — and is `reset` at full health, an entry the player has
  already settled is not dealt again (`Game.spent_enemies`), a structure keeps
  the square it stands on and only a square a player's BLOCK occupies can move
  one (`_place_level_structures` / `_player_block_cells`), and the level's own
  blocks are never counted as "taken" — which is what used to make the second
  layout shuffle everything. A DIFFERENT level replaces what the old one laid
  out (`keep=False`).
* **A marble exists only while its roll is being played.** `reset_run` releases
  it (that IS starting a roll), and every path that puts the board back into the
  build phase throws it away — a run laid out from the top clears it in
  `reset_run`, the roll's own end point (`_end_roll`) clears it when the marble
  comes home, and a roll reset (R, or the edit that invalidates a roll in
  flight) clears it in `_restore_roll` — so
  the build
  phase never shows a marble nobody is playing with (user request: "create a
  marble only when the player presses t to start the run. delete the marble when
  the run is reset"). A roll that has FINISHED hands its marble back to the
  front slot (see `_restore_roll`) or spends it (`_end_roll`), and a run that has finished
  keeps its last marble until the next run replaces it, so the results screen
  still shows where it ended.
* **A save, the autosave and the quit path touch nothing but the slot.** User
  report: "when the game autosaves, it resets the run." All three write the game
  exactly as it stands, and that used to undo the run unconditionally —
  fine when a game had one build phase, but a run is rolled more than once now,
  so the phase BETWEEN its rolls is also a build phase: the 30-second timer
  fired there, handed the spent marbles back, healed the level, zeroed
  `score_banked` and wiped the run's resource gains, and dealt a spare BALL PACK
  as well. A finished run is the one thing a save never holds now: the save path
  moves it on first (`_settle_finished_run`, which is what Y does), so
  `_autosave_ready` (nothing rolling, nothing awaiting) saves as it stands.
* **A run's result is COMMITTED the moment it settles, so nothing restarts a
  level.** User request: "Currently the player has some ways to restart the
  level, for example by pressing y once and then r in endless mode. Remove these
  mechanics and only allow the player to restart the roll. The only thing r
  should do is restart the roll, and the only thing y should do is move on to the
  next level." The retry is gone (`_retry_run` and E's `restart_run` with it),
  no key or click takes a settled run back, `reset_roll` refuses once the run is
  over (its snapshot is cleared by `_continue_run` anyway), and Y gives the level
  up AND lays the next one out in one press. The save, quit and MAIN MENU paths
  no longer rewind a finished run either — they move it on
  (`_settle_finished_run`), which is the one door out of the post-run state.
* **A save file can never rewind to an older one.** User report: "every so often
  some of my save files are replaced with older save files." A slot used to be
  written IN PLACE, in a folder a cloud client is watching, so a write that was
  interrupted — a crash, a value `json` cannot serialize — left a truncated file
  where the run was, and a file the client replaced with a version it still had
  is a run that rewinds with no warning. Hence four rules, all in
  `save_system.py`:
  * `_write_slot` builds the JSON first (so a value that will not serialize
    fails BEFORE the disk is touched), writes `saveN.txt.tmp`, `flush`es and
    `fsync`s it, and `os.replace`s it onto the slot — the file the game reads is
    always a whole save. A `PermissionError` is retried (`_replace_file`), because
    Windows and the sync client hold files open for a moment.
  * The save being replaced becomes `saveN.bak`, and the slot's stamp
    (`saved_at`) is what decides which of the two is the NEWEST: `_read_slot`
    answers a reverted, truncated or vanished `saveN.txt` with the backup. A save
    from before the stamp existed counts as the oldest, so it never beats one.
  * A file that is PRESENT but will not parse is `SLOT_DAMAGED`, never empty
    (`_slot_status`). Clicking a slot that reads as empty starts a new game over
    it — it used to DELETE the file — so a damaged slot opens its panel instead,
    its box says so, and `load_slot` refuses rather than starting a fresh game
    over a file the player may still be able to rescue.
  * `save_game` writes nothing at all when the game has no slot (it used to fall
    back to slot 1 — a run the player never chose to overwrite) and SAYS so when
    a write fails, autosave included. Being quiet is how a player loses an
    evening without noticing.
  * The slot files are read through a small cache keyed on each file's
    `(path, mtime, size)` (`_slot_files`): the title screen reads all six slots
    every frame, and it must not re-open (or re-parse) twelve files to do it.
* **A launch never moves the profile pointer, and the legacy layout migrates
  once.** The other half of "replaced with older save files" is the profile: a
  read of `profiles/current.txt` that failed for a moment used to fall back to
  the DEFAULT profile (`profile_1`) — whose saves are some other, older, run —
  and `main.py` then called `switch_to`, which WROTE that fallback down as if the
  player had chosen it. So `current_profile` retries the read and prefers the
  last profile this session opened, falling back to the most recently active
  EXISTING profile rather than a nonexistent default, and
  `profiles.activate_saved_profile` (`main`) gives the pointer extra patient
  retries at launch and points the modules at it without writing the pointer —
  only `switch_to`, which is the player's own choice, moves it. A launch never
  creates a stray empty `profile_1` beside real profiles (user report: "when I
  closed the window and then opened it again, profile_1 was created between the
  closing and opening"). `migrate_legacy` now runs only while the
  player has NO profile at all: the legacy root `saves/` never goes away, so a
  later migration (after `profile_1` was renamed or deleted) would move
  months-old saves in as a brand-new profile and point the game at them.
* **The total score is `(chips * mult) ** exponent`, and a slow run pays a
  HALVED time penalty.** `Game._compute_total_score` raises the run's base to
  `0.5 + (time + distance + uniqueness) / 2`, each factor normalized to 0..1 by
  its own scale (`TIME_SCALE`, `DISTANCE_SCALE`, `UNIQUE_SCALE`). When the
  chips × mult product is negative it cannot be raised to a fractional power,
  so the score keeps its sign and raises its magnitude instead:
  `-|chips * mult| ** exponent`. The distance
  scale is the original 5000 shrunk by a third (user request: "make the distance
  exponent increase 50% faster"), so the same trip is worth 1.5x the exponent it
  used to be and the factor's 1/2 point falls at 3333 px instead of 5000 —
  Infinity's straight line reads the same scale and moves with it. Time is the one
  factor the run itself can push NEGATIVE: anything at or under `TIME_IDEAL`
  earns the lot, and past it the factor pays
  `1 - TIME_PENALTY_SHARE * (run_time - ideal) ** 2 / TIME_SCALE` — half of the
  bare quadratic (user request: "halve the penalty for having time longer than
  the threshold"), so a run ten seconds past the threshold reads a factor of 0.0
  where the bare curve put it at -1.0. The Watch card multiplies that penalty by
  its own magnitude `MAGNITUDES.WATCH_TIME_PENALTY` (0.2 — user request: "make
  watch's magnitude 0.2 (that is, time penalties are multiplied by 0.2)"), so a
  long run pays a fifth of the penalty it would; it used to pin the factor at
  `TIME_GOOD_MAX` instead.
* **A run is rolled once per MARBLE, and the marbles stand in a COLUMN.** User
  request: "instead of the player choosing one marble and sticking with it for the
  entire game, replace it with a new system. give each marble a rarity ... these
  marbles are added to an area in the top bar. players can drag marbles into a
  hole, then press t to start the 'roll' with the marble that is in the hole. once
  the roll ends, the marble is consumed." So `Game.marbles_owned` is what stands
  behind the front slot, the save owns every marble in the column (`column_marbles`,
  the rarity ladder's types live in
  `components.MARBLE_POOLS`, its pack sizes and copies in `MARBLE_PACK_OPTIONS` /
  `MARBLE_PACK_COPIES`), `hole_marble` is the marble in the FRONT slot — the one
  loaded for the next roll — and
  `start_roll` (T) takes it out and launches it. `_end_roll` is where a roll that
  comes home is settled: the marble is spent, its score is banked in
  `score_banked`, the marble behind it slides up into the front slot, and
  the run CARRIES ON — its enemies keep the damage the roll
  did — until the roll that finishes the level's last enemy (that one ends the
  run as a win) or the player has no marble left to roll (that one ends it as a
  loss). R resets the last ROLL, not the run: `_roll_snapshot` captures the board
  — every block's counters AND the pixel it stands on — and `_restore_roll` puts
  it all back and hands the marble to the front slot (user request: "the only
  thing r should do is restart the roll"); no key restarts a level any more, and a
  board edit resets the ROLL it invalidates
  (`_reset_roll_for_edit`) — but only one still IN FLIGHT: once the marble has
  reached the finish the roll is over, its marble is spent and its score stands,
  so an edit in the build phase that follows is just an edit (user request:
  "When I press 't' and the marble reaches the finish, and then I move an item,
  do not reset the roll"). Assembling or disassembling a block and selling
  anything are board edits too (user request: "when the player assembles or
  disassembles a block or sells anything, reset the roll"): `_assemble_block`,
  `_disassemble_block`, every sale branch of `_sell_selected_item`,
  `_sell_selected_action` and the Death action's sale all reset the roll in
  flight before the edit lands, and a refused one resets nothing. A roll reset puts the whole board back, the ENEMIES
  included: a drifter returns up its lane and a fleeing Coward back to the spot
  it fled from, so R hands back the roll's damage, its score AND the ground it
  gave away (user request: "when the player presses r, reset the positions of all
  enemies") — the snapshot carries `rect`, `gondola_travel`/`gondola_dir` and
  `float_x`/`float_y` (`ROLL_PLACE_FIELDS`) for every block. A foe the PLAYER
  moves is a board edit rather than a roll, so it stays where they put it, and a
  run reset (`reset_run`, which E goes through) still lays the level's whole cast
  out again. The ANGLE a ROTATE block turned to is the roll's too (user request:
  "on resetting a roll, reset all blocks' angles after they have been rotated by
  the 'rotate' effect"): the snapshot carries each block's `spin` and
  `_restore_roll` puts it back with `_refresh_geometry`, so the effective angle,
  the oriented hitbox and the drawn shape all return to the angle the roll found
  the block on — its base `angle` (an A-key rotation) is the player's and stays. The TRIGGERS are the one thing a reset does not simply put back:
  `_refill_block_triggers` hands every block its full count (`_trigger_limit`,
  Concert's bonus and Hands tied's penalty included), so the triggers EARLIER
  rolls of the run spent come back too — a restart is a fresh start (user
  request: "on restarting a roll by pressing r, refill all block triggers"). The WALLET is not part of the snapshot (user report: "after I opened
  a chest, I gained $20. then, after moving on to a different roll, my cash reset
  from $80 back to $60, which was what I started with"): `_restore_roll` takes
  back only what the discarded roll PAID — the difference between the live
  `run_cash_gained` and the snapshot's — so a chest opened between two rolls, a
  purchase made in the build phase or a structure's own opening cost all stay
  exactly as they were (spending is never refunded either).
  The HAND comes back too (user request: "when the player presses r, undo the
  items that were discarded and redrawn: the player should have the same items as
  in the previous roll, instead of new ones"): a roll's end re-deals the hand
  (`_return_hand_cards_to_deck` above), so the snapshot records every owned
  item's square in `hand` and the drawn ones in `drawn`, and `_restore_hand`
  puts the discarded cards back on the squares they were drawn to and the
  redraw's cards back into the deck, in the order they came from. It only moves
  what is still OWNED: an item the roll spent stays spent, and an item the roll
  won keeps whatever square it arrived on.
* **A roll reset undoes everything the MARBLE did, not just what it scored.**
  User request: "When the player resets the run, make sure to reset EVERYTHING
  that the marble affected. fragile blocks broken by the marble should revert to
  their unbroken state, the 'gallows' structure that was unlocked by the marble
  and turned into a random pack should turn back into its structure, etc." Two
  halves, because what a roll changes lives in two places:
  * **On the board** — `_take_roll_marble_state` now carries `shape`,
    `_fragile_shape` and `locked` for every block, so a fragile block the
    marble rolled over comes back solid (physics turned it into a pass-through
    field, see `physics`), and a LOCK the marble's Key opened closes again.
  * **In the player's items** — a destruction the rewind cannot carry, because
    the item is out of the inventory by the time R comes round (the rewind is
    not a resurrection, see `_restore_hand`), and a reward the roll WON, which
    was never in the snapshot at all. So the roll writes each one down as it
    happens in `Game.roll_undone` — `_note_roll_undone_block` (a BOMB going off
    and a SATANIC block dying, both of which take the item they were built from
    with them), `_note_roll_undone_structure` (a door the marble opened: which
    list it lived in, the shelf slot it held, the `spent_structures` record that
    keeps the layout pass from dealing it again), `_note_roll_granted` (what a
    marble-opened door paid — the pack — and the Reroll cards a Fresh hit dealt
    for the run) and `_note_roll_undone_count` (a break the Undertaker and the
    Wrecking Ball had counted) — and `_undo_roll_changes` walks that ledger in
    reverse: the reward comes off the board before the door goes back on its
    square. An item the player has already used or opened is not there to take
    back: spending is never un-spent.
* **The rewind closes the moment the player changes something the marble cannot
  undo — once the roll has ENDED.** User request: "when anything that the marble
  cannot affect is changed (ex opening a pack, using a tool), then don't allow
  the player to reset the roll." R puts the BOARD back (`_roll_snapshot`), and it
  can only mean anything while the roll is the last thing that happened: a pack
  the player opened (`_open_owned_pack`, `_open_pack`, `_keep_pack_option`), a
  tool, an action, a modifier, a Mime or a Wasteful block they used (`_apply_tool`,
  `_apply_action`, `_apply_modifier_tool`, `_apply_modifier_item`, `_use_mime`,
  `_use_wasteful`), anything they bought or upgraded (`_unlock_offer`, the
  ERR 404 branch of `_buy_shop_item`, `_buy_board_unit`, `_upgrade_action`,
  `_upgrade_trigger_limit`, `_upgrade_pack_size`) and any reroll they paid for
  (`_pay_for_reroll`, `_reroll_with_card`) all change the player's OWN things —
  items, packs, the shop, the wallet — which no snapshot carries, so
  `_block_roll_undo` writes the change down in `Game.roll_undo_blocked` and R
  refuses, saying which change closed the door ("Nothing to reset — a tool was
  used: the marble cannot undo that"). A REFUSED use blocks nothing (nothing
  happened), a fresh roll clears it (`_roll_snapshot` is a roll beginning), and
  the three things that are the roll's own business still work: a BOARD EDIT
  resets the roll it invalidates (`_reset_roll_for_edit`), a square the player
  BOUGHT with a Board Unit is folded into the snapshot (`_keep_open_cell`), and
  the snapshot's own ledger still hands back what the MARBLE destroyed or won.
* **While the marble is STILL ROLLING, the roll gives way instead.** User
  request: "the player should always be able to reset when the marble is still
  rolling. if the marble is rolling and the player does anything at all to modify
  the board, then reset the run." So the door above is never closed while a
  marble is in flight: every one of those changes goes through
  `Game._player_changed(what)`, which — with the marble rolling — resets the roll
  THERE AND THEN, before the change lands, exactly as a board edit does
  (`_reset_roll_for_edit`): the marble returns to the front slot, the roll's
  damage and score are undone, and the change the player made is applied to the
  board the reset handed back. The action cards are the one place the hook sits
  before the card does anything (`_apply_action`, with the Eyeball's pick at
  `_click_deck_pick`, because arming it changes nothing); the tool, modifier,
  Mime, Wasteful, purchase, upgrade, pack and reroll paths each call it after
  their own checks and before the first thing they change, so a REFUSED use
  still resets nothing. `reset_roll` only refuses on `roll_undo_blocked` when the
  roll has ENDED (`not self.run_active`, user request: "the player should always
  be able to reset when the marble is still rolling"), and `_block_roll_undo`
  writes nothing once the roll is already back at its start
  (`_roll_undo_done`), so a change made after the roll gave way cannot turn R
  into a refusal.
* **The marble area is a COLUMN of fifteen marbles, and its front marble is the
  run's.** User request: "turn the marble area into just a column of marbles,
  where the bottom one is used for the run and the other marbles drop to fill its
  space. the column should be 15 marbles high, which is its capacity" — and then
  "Move the marble area to the bottom-right of the screen, and make it vertical
  instead of horizontal with the marble about to be used at the bottom": the tube
  hangs on the screen's bottom-right corner, its slots `MARBLE_COLUMN_SLOT` (24px)
  tall and `MARBLE_COLUMN_PAD` apart, so a marble is drawn big enough to tell from
  its neighbours. It draws `marble.MarbleColumn`: 15 sockets bottom to top (the
  empty ones dark), the FRONT (bottom) slot ringed in gold because its marble is
  the one T rolls, its `T` prompt to the left of the slot and a `n/15` caption
  beyond that. It is a pure VIEW of the record — no physics and nothing to
  carry: the column is exactly `column_marbles()`, i.e. the front slot's
  `hole_marble` (the name the save format keeps) followed by `marbles_owned`,
  front-first. `Game.sync_marble_column` is what keeps the queue moving: a
  roll takes the front marble out, and the marbles above it DROP INTO ITS
  PLACE the moment the roll ends, so T is always one keypress away.
* **The ORDER is the player's: drag a marble along the column.** User
  request: "make the player able to change the order that the marbles fall." A
  press on a marble picks it up (`Game.begin_marble_drag`), the motions carry it
  a slot at a time and the column shuffles under it live
  (`Game.drag_marble_to` → `_move_column_marble`, which rewrites the record's
  order rather than the view), and the release puts it down
  (`Game.end_marble_drag`): inside the column the order the drag built is kept,
  anywhere else the marble goes back where it was picked up from, so a drag that
  goes wrong costs nothing. The marble being carried wears a white ring instead
  of the front slot's gold one, and dropping a marble in the FRONT slot is how
  the player chooses what the next T rolls. A drag needs a run that is not
  rolling — the marbles a roll is between are the ones it will spend — and a
  reorder only ever PERMUTES, so the count never drifts.
* **The column is the CAPACITY: a marble that will not fit is not handed over.**
  User answer: extras are withheld rather than allowed to overflow.
  `Game.marble_column_free()` is capacity minus what the player holds, and every
  path that hands marbles over respects it — a marble pack's option stops being
  keepable once the column is full, and `ui.marble_pick_loss` warns on each option
  how many copies the column would have to leave behind ("Kept 2 of 4 — the column
  is full (2 lost)"). `_deal_marble_bag` and the Marble Bag are capped the same
  way, so a full column refuses the extra instead of silently dropping it.
* **One marble is in exactly one place.** The tray (`marbles_owned`), the front
  slot (`hole_marble`) and the run's spent list (`roll_marbles_spent`) always add
  up to what the player owns — inside a run, because committing a run (Y) spends
  its marbles for good. Only these three write it: `_receive_pack_item` grows
  the tray (a pack's copies), `start_roll` → `_spend_roll_marble` takes the front
  marble out for a roll, `reset_roll` hands that roll's marble back INTO THE FRONT
  SLOT (and returns whatever was waiting there to the tray; user request: "when
  either the run or roll is reset, keep the marble that was used for that roll in
  the hole"). `_continue_run` (Y) hands
  nothing back: it drops the run's spent list AND its do-over snapshot
  (`_roll_undo`), since the run it belonged to is committed and the next run's R
  has nothing of its own to undo (user report: "when I finish a run, then press y,
  then press r, the marble I used is refunded even though I used it on the last
  run"). `reset_run` itself spends NOTHING
  (a run begun by a reset_run or a test passes no marble and spends none), the
  snapshot deliberately does not carry the marbles, and a roll that has already
  been reset is not reset again (`_roll_undo_done`) — those three were what let
  the count drift: double-counting a reset marble into the front slot *and* the
  spent list, and burning tray marbles on every board edit.
* **A ball pack per run is the supply of marbles, and a pack's SIZE is its
  ladder.** `Game._place_ball_pack` deals one whenever a level is laid out (so a
  roll reset cannot reroll it and a load does not deal a second), and it is not a
  shelf pack — it is an `items.OfferPack`, whose `pack_type` is the marker string
  `"ball"` or `"marble"`. A ball pack gives **marbles directly**, of any rarity:
  its options are `MarbleItem`s drawn uniformly from every `MarbleType` (rarity
  does not weight the draw), its base pack size is **4, keep 1**, and each pick
  hands over `MARBLE_PACK_COPIES[tier]` copies of that marble straight to the
  tray (user request: "make ball packs give marbles of any marble rarity as
  options, with marble rarities not affecting their frequency, instead of having
  marble packs as options. the ball pack should have a pack size of 4, keep 1").
  In an ENDLESS save a pick hands over **half as many marbles, rounded up** (user
  request: "In endless mode, make marble packs give half as many marbles, rounded
  up"): one door, `Game.marble_pack_grant`, turns the tier's 5/4/3/2/1 into
  3/2/2/1/1, and the pick, the pack's rule line, the pack's and the marble's
  `Copies` rows and the overlay's lost-marble warning all read it, so the figure
  shown is the figure handed over (Satoru Gojo's doubling is applied to the
  halved figure, since the card doubles what is OBTAINED). What halves is the
  copies a pick is worth, not the picks: a ball pack always keeps one. Anything
  that asks "what kind of pack is this?" must test `isinstance(pack_type, str)`
  before reading the `components.Pack` tables (see `ui.pack_rule_text`,
  `Game._stays_out_of_the_deck`, and the save's pack branch).

  A BALL pack is an ordinary item once it is dealt (user request: "Currently,
  ball packs are never discarded. remove this mechanic."): one the player leaves
  a roll or a level without opening is discarded into the deck like any other
  item, and a later draw can deal it back to be opened. A MARBLE pack is a legacy
  item now (the ball pack no longer hands one over): one kept from an old save
  still stands where it was kept until the player opens it (see
  `Game._stays_out_of_the_deck`).

  A marble pack's options are a **DRAW from its tier's pool** (`items.roll_marble_pack`,
  without replacement while the pool is longer than the pack, and repeating a
  type at random when it is shorter). They used to be the pool's first few types
  in table order, which made a Common pack — 3 options out of a pool of 4 — deal
  the same three kinds for ever and leave the fourth unobtainable (user report:
  "I cannot obtain the antigravity ball through common marble packs").

  User request: "the player can upgrade any pack's size for a certain price. (for
  ball packs, make all marble packs the player can get from a ball pack have the
  same number of options. the higher the ball pack size, the more options it has,
  from 3-5. upgrading a ball pack with 5 options allows the player to choose 2
  marble types instead of 1, and this is a ball pack's max level)". So a pack's
  SIZE is a ladder the player can BUY up:
  * an ITEM pack walks `components.Pack.SIZE_ORDER` (Normal → Giga), and a step
    costs exactly what the bigger pack's own price costs extra
    (`Game.pack_upgrade_cost`, see `items.pack_price`), so the upgrade is priced
    like the goods it widens;
  * a BALL pack walks its own ladder, `BALL_PACK_MIN_SIZE` (4) →
    `BALL_PACK_MAX_SIZE` (5), priced by `BALL_PACK_UPGRADE_COSTS` ($80 from the
    base). Each step adds one more marble option to the ball pack, and it still
    keeps one; at the top the upgrade tile stops appearing.
  The purchase is the bar's UPGRADE tile (`ACTION_UPGRADE_RECT`, shared with the
  action upgrade): it is drawn while a pack the player OWNS is selected and has a
  step left, and `Game._upgrade_pack_size` re-deals the pack's options at the new
  size in place, so an upgraded pack reads exactly like one dealt that size. The
  pack's sidebar row says its size and what the next step costs.
* **Twenty marbles, and a type is one ROW per table.** User request: "add
  splitter ball (epic), gumball (rare), ghost ball (uncommon), steel ball
  (common), feather ball (epic), glass ball (rare), blunt ball (epic), loaded
  ball (rare), super ball (legendary), and boulder (common) ... antigravity
  ball: gravity does not affect this ball (common)", and "make each marble have
  different art that matches its name and is unique from each marble's art
  today". A marble type is now three one-row tables and nothing else:
  `components.MARBLE_STATS` (the rules it plays by), `config.MARBLE_PALETTE` (its
  colours) and `ui.MARBLE_ART` (its look — a base body plus the feature painted
  over it, both rolling with the marble). Every painted feature is drawn on BOTH
  opposite sides of the ball (user request: "make marble designs be on both sides
  of a marble instead of just 1 side (ex. instead of 8-ball having an 8 on only
  one side, make the 8 be on both opposite sides of the ball.)"): while one copy
  rolls around the back, the antipodal copy rolls into view, so the 8 ball always
  shows its 8. `marble._configure_marble_type` reads
  the row onto the marble (mass, restitution, `radius * scale`, and the flags
  below) and the hooks only ask the marble what it is — `_apply_marble_touch`
  for gum and the splitter, `_damage_enemy` for glass, blunt and ghost, the
  scoring branch for the retriggers, `physics.update` and `_release_start_marble`
  for the antigravity field. A PLAYED marble picks its colours from its palette
  at random, so a pile of one type wears several coats; a DISPLAYED one (a codex
  cell, a pack's option, the column's slots) must not,
  because it is redrawn every frame and a fresh draw each frame read as flicker
  (user report: "when marbles are displayed, they flicker because their color
  changes each frame. instead, make them rotate slowly when displayed, with a
  fixed color"). So `marble.display_marble` keeps ONE body per type wearing
  `marble_display_colors` — the head of its palette, the same pair a two-shade
  art like the steel ball's is built around — and drives its `spin_angle` from
  the clock, one full turn per `config.MARBLE_DISPLAY_TURN_SECONDS` (6 s): a
  marble on show turns slowly instead of flickering. `ui.draw_marble_icon` and
  `Game._marble_preview` both draw that shared body:
  * **Steel Ball** (common): heavy and dead — fast to fall, shrugs off pushes,
    keeps nothing off a bounce.
  * **Boulder** (common): `scale` 1.5, so it is half again a marble across and
    fills a one-cell gap.
  * **Antigravity Ball** (common): `gravity` off for `float` seconds — it is
    THROWN out of the Start block at `launch` speed (nothing else would ever get
    it moving) and flies until the field wears off, then falls like any other
    marble.
  * **Ghost Ball** (uncommon): starts phased, passes through the board's blocks
    for its first second and again for a moment after every blow it lands — but
    the Finish and its enemies stay solid, so a phased roll can still fight and
    still come home.
  * **Moneyball** (unusual): gains $1 any time it collides with a block (user
    request: "add a marble, 'moneyball' (unusual): gain $1 any time this marble
    collides with a block."). `MARBLE_STATS` "collision_cash" is the figure;
    `_apply_marble_touch` pays it on each fresh block contact through the run's
    cash ledger, so R takes the roll's dollars back with the rest of it.
  * **Gum Ball** (rare): sticks to the first block it scores off, once, then
    springs off slower than it arrived.
  * **Glass Ball** (rare): pays `GLASS_BALL_DAMAGE_FACTOR` (triple) on its first
    blow on an enemy, then shatters — the marble is gone from that roll.
  * **Loaded Ball** (rare): every third block it scores off pays twice — by
    COUNT, so a replay is exact (unlike the 8 Ball's coin flip, which draws from
    the run's own RNG).
  * **Bbaallll** (rare): duplicates itself every 3 seconds. `MARBLE_STATS`
    "duplicate_period" drives it; every copy carries the same clock and starts
    its own 3-second cycle, and `Game._update_marble_duplication` spawns each
    copy through `Game._spawn_marble_copy` (the Splitter's clone door) up to
    `MAX_MARBLES`.
  * **Splitter Ball** (epic): half of itself comes off the first block it scores
    off, once.
  * **Feather Ball** (epic): light and floaty — hangs in the air, and effect
    pushes blow it about.
  * **Blunt Ball** (epic): its blows only shave its own chips and mult — they are
    multiplied by 0.9 after each enemy blow instead of being halved (user
    request: "Make the 'blunt' marble multiply the chips and mult by 0.9 instead
    of 1"; see `MARBLE_STATS` "keeps" and `Game._damage_enemy`).
  * **Midas Ball** (epic): every 5th block it touches becomes temporarily golden
    for the rest of the LEVEL (user request: "add an epic ball, 'midas ball':
    every 5th block the marble touches becomes temporarily golden for that LEVEL
    (if this marble touches a block that is about to be golden, the golden effect
    is applied on that touch.)"). `MARBLE_STATS` "gild_period" counts fresh
    touches on the marble; `Game._gild_block_for_level` doubles the block's
    magnitudes and marks it golden before that touch's scoring, so the gilding
    touch already pays golden. `Game._end_midas_golden` restores the block at the
    level boundary (and `_refund_block` when it is lifted off the board), while
    the roll snapshot and save keep the level-scoped state intact.
  * **Super Ball** (legendary): gains speed on every bounce (`restitution` above
    1, up to `MAX_MARBLE_SPEED`).
  * **Mimic Ball** (legendary): copies ALL effects of the first block it touches
    for the rest of the roll (user request: "add 1. **Mimic Ball** *(Legendary)*
    — copies ALL effects of the first block it touches for the rest of the roll,
    e.g. becoming bouncy after touching a Bouncy block or phasing after a Ghost
    block."). `Game._mimic_block_effects` records every effect id in
    `marble.mimic_effects` and its rolled value in `marble.mimic_magnitudes`;
    Bouncy makes the marble bouncy, Phase keeps it phasing for the whole roll,
    and the other marble-facing effects (Gravity, Sticky, Piston, Rotate,
    Slippery, Accelerator, Conveyor, Growing, Shrinking and Splitter) ride the
    copied values through `physics.py` and the contact hooks.
  * **Hex Ball** (legendary): every second block it hits has every magnitude on
    it (its scorer and all its effects) multiplied by -1.5 (user request: "add a
    legendary marble, 'hex ball': every second hit block, the magnitudes of all
    parts of that block (effects and scorer) are multiplied by -1.5."). Counted
    by `MARBLE_STATS` "hex_period"; `Game._hex_block_magnitudes` makes the raw
    multiply through every magnitude slot, and the roll snapshot restores the
    block on R.

  A type dealt in two tiers belongs to the one it enters at (the Ping Pong is an
  EPIC marble that a legendary pack may also deal, which is what gives a
  legendary pack more than one option), and a pool shorter than its pack's
  option count repeats. Each of the twenty is a COLLECTION entry of its own,
  revealed the first time the player HOLDS one — see the collection section for
  the door. A roll that empties the board — the last marble eaten by
  a muncher, or a Glass Ball breaking — settles like a marble coming home, so a
  run can never sit there active with nothing flying in it.
* **A level is won by killing its cast — or by its score reaching the
  required score**. What the level is owed is the number of enemies it laid out
  (`Game.enemies_owed`), and only a marble's blow pays it down — so a run's
  `run_cleared` asks the debt, never "is an enemy still standing". A score that
  REACHES the run's target clears the level just as surely (user request: "when
  the big number that shows the score the player has achieved on a level is
  greater than the required score, the level should be treated as cleared, and
  the run dot ui should show a green dot"): `Game.score_beats_target` is that
  rule, the same comparison an endless wave passes on and the marble-box fire
  lights on. That score is the level's RESULT, though, not its LENGTH (user
  report: "In endless mode, the player can repeatedly press t to release
  marbles. In adventure mode, there is no way to release multiple marbles and
  have multiple rolls in one level"): a level rolls again for as long as it
  owes a foe — exactly as an endless wave rolls again while its column holds a
  marble — and the score it passed is what the level is recorded with when it
  ends. It used to stop rolling the moment its score cleared it, which, with the
  run's own base pair already past the first level's target, ended every level
  on its first marble. The dot the run used to leave behind is gone with the
  run/round display (the bar's FAILED and ROUND boxes say where the game stands
  now), so what the record reads is `run_results` itself, and the score panel's
  headline reads CLEARED as soon as the big number underneath it has done it.
  Resetting the
  run hands the kills back (the debt is owed again, apart from a foe taken apart
  or rebuilt — see the bullet above), and the next level's cast is its own. A
  level is never lost by playing -- it only becomes impossible -- so **Y** gives
  up on it at any time and counts it as lost, and three lost levels end the game.
  A level its score has already cleared is never given up as a loss: a marble
  still in flight keeps Y waiting ("let the marble finish"), and BETWEEN rolls —
  a state only an ENDLESS wave reaches, since an ADVENTURE level ends the moment
  its score clears it — Y moves on and records the level as CLEARED, with the
  run's cash award and its trial, exactly as the wave's own last marble would
  have (user report: "I released a marble and it scored 608 points on that roll.
  the required score was 200, but the game showed that I did not pass that
  level").
* **An enemy halves the marble that hits it.** `Game._damage_enemy` deals the
  marble's whole `chips x mult` as damage, then halves BOTH its chips and its
  mult (user request: "make the score halve chips and halve score on collision
  with an enemy instead of setting both to 0"). A hit used to wipe the score, so
  the marble was left scoring nothing; now it keeps half of what it built, which
  means its SECOND blow lands for a quarter of the first — a fight wears a marble
  down instead of disarming it. The enemy's own sidebar row says so ("...as
  damage, and both are then halved"), and a devourer still eats the marble
  whatever the arithmetic.
* **The score lives on the marbles.** Every marble carries its own `chips`
  and `mult`, seeded from the run's base when it is released, so a block's
  scorer only moves the score of the marble that collided with it (a split
  copy inherits its parent's). `Game.score_chips` / `score_mult` are
  properties over "the marble being scored", which is what lets cards,
  tokens, the HUD and saves keep reading "the score" unchanged.
* **A scorer can pay in something other than score.** The Whistle (user request:
  "add a new scorer, 'whistle': collision -> gives adjacent blocks +1 trigger")
  adds nothing to the score itself: the collision hands each block beside it
  (up/down/left/right only, the same neighbours Cluster counts) one more trigger
  to SPEND this run (`Game._whistle_neighbours`), so a whistle parked next to a
  big scorer makes that scorer fire again. The grant is for the run it happened
  in — the neighbour's own LIMIT is left alone, because a limit raised on every
  touch would grow without bound, and a permanent upgrade is what Deja Vu and the
  paid trigger upgrade are for. A run role or a bare block is skipped (neither has
  a payoff to trigger again), and so is an enemy (its scorer pays the player
  nothing). It is a RARE part ($40 — see `Rarity.BANDS`), and, like every scorer,
  it has no verbs and no energy cost: those belong to cards in the Cards group. As
  with every scorer, it also gets a (match group x Whistle) card, which hands the
  same triggers to the blocks around the one the marble collided with.
* **Data lives in `components.py`.** Adding a shape/effect/scorer/card/trial
  means adding its id and its table rows there; the UI, the shop and the
  collection pick it up automatically.
* **`ui.py` never includes logic, the game modules never draw.** Keep it that way.
* **`Game` is one class but many files.** A method belongs in the `game_*.py`
  mixin that owns its subject; every mixin shares the attributes `__init__` (in
  `game_core.py`) creates, so a method in one calls a method in another freely.
* **Fonts are built once**, in `Game.__init__` (see `FONT_SIZES`), and handed to
  the UI with `ui.bind_fonts` — nothing anywhere else builds a font.
* **Magnitudes** (a scorer's amount, a piston's speed) are rolled around their
  average with a continuous Cauchy whose tail is set by
  `components.MAGNITUDE_SPREAD` (4/9, scale 2/3 — three times as strict as
  the old scale of 2). A roll changes
  what an item DOES, never what it costs. Every number an item carries is a
  MAGNITUDE, and `components.MAGNITUDES` is the one table they live in: effects,
  scorers, cards (`CARD_RATIOS`, `TRASH_CAN_CHIPS`, `SMELLY_SOCKS_CHIPS`/_MULT)
  and ACTIONS (`LANTERN_DRAWS`, `EYEBALL_DRAWS`, `DEEP_POCKETS_PACKS`,
  `COCKTAIL_ENERGY_PER_MODIFIER`, `DYNAMITE_SQUARES`,
  `HORSESHOE_EXTRA_DRAWS`, `RECYCLING_DRAWS`, `STORMCLOUD_DESTROYS`,
  `FLOOR_PLANS_BLOCKS`, bound onto
  `Action.MAGNITUDE`). An
  action with
  a magnitude
  carries it on the item (`ActionItem.amount`), which is why its text, its
  sidebar row, its upgrade and a golem's doubling all read the same number: two
  Lanterns combined draw four items, and nothing in the code types "4".
* **Every magnitude an item declares is rolled**, not only a scorer's amount.
  User request: "randomize the magnitudes of all items using the same
  distribution as is already implemented." `rolling.roll_item_magnitudes` walks
  the item's own slots (`components.item_magnitude_slots`) and takes one draw of
  the same Cauchy each of them for
  `rolling.catalogue_magnitude` — the average a FRESH item comes with, so a
  re-roll of a strong item can land low again and the same seed rolls the same
  number twice. A card's ratio (Painting's 0.7 chips a dollar), an action's
  draws, a tool's steps, a passive's chips, the odds a scorer rolls with (Lucky's
  four numbers, Sharp's break chance), the clock an effect runs for (Yeetus's
  0.5 s) and a block's scorer and effects are all rolled exactly as a scorer's
  amount always was, around the catalogue's average and with the same
  distribution, so they can land far off it — or below nothing. It is called
  once per item, at the door the item is made: `Shop._offer_of` (every shelf
  offer, pack option and generated structure), `Shop._tool_offer` /
  `_roll_tool_option` (the loose tool and the tool pack's options, which are not
  dealt through `_offer_of`), `items.make_card_item` (a card), the conversion
  grants (`_grant_random_component` / `_grant_random_block` /
  `_grant_random_tool`), a door's reward (`_structure_rewards`) and a Spirit
  token's block. An item with nothing to roll — a shape, a structure, a pack, a
  slot whose average is 0 — draws nothing at all. Earthquake's factor is handed
  to the same roll (`Shop._quake_factor`), so "every magnitude a pack deals rolls
  10% higher" now covers the numbers that never rolled before. A magnitude a
  mechanic reads as a count is still read as one (`int()` where the game always
  did), and `Game._resource_cost` keeps the whole point when a rolled Factory
  factor lands at nothing — a conversion that cost no points would convert the
  run's points for ever.
* **Magnitudes are UNCAPPED and may be NEGATIVE, and 3% of items are born
  NEGATIVE.** User request: "remove the cap on magnitudes and allow them to be
  negative. Then, make all items have a 3% chance to have the "negative"
  modifier: all of that item's magnitudes are multiplied by -2, unless it would
  break that item ... The idea of this is that if the player has both negative
  chips and mult, they will multiply to a positive number and the game will
  still function, creating tension because the player needs either both or
  neither of them to be negative." Two halves, and they are independent:
  * **The roll has no cap and no floor** — `rolling.roll_magnitude_deviation`
    draws the angle all the way to ±90° and the tangent to the whole real line,
    so a magnitude can land far above its average and, about 2.12% of the time
    (`½ − atan(10 / MAGNITUDE_SCALE) / π`, with `MAGNITUDE_SCALE = 2/3`),
    BELOW zero. `magnitude_floor`,
    `scorer_magnitude_floor` and `effect_magnitude_floor` are gone: a multiplier
    may roll under 1 (or under nothing at all). What still holds is the
    ROUNDING (`magnitude_precision`) and `magnitude_deviation`'s token, which is
    now written at that same precision rather than with `%g` (which keeps six
    significant digits and no more). A PRICE keeps the old ±8-step cap and its
    $1 floor (`roll_price`): a price is not a magnitude.
  * **The NEGATIVE modifier** (`Modifier.NEGATIVE`, a curse — a codex entry, no
    pack deals it) is rolled ONCE per item, when the item is made: `rolling.roll_negative_modifier`
    is called at `Shop._offer_of` (every shelf offer and pack option) and at
    `Game._on_item_gained` (anything the player is granted some other way), and
    only for an item that HAS a magnitude to turn round. A hit writes the
    modifier and rewrites every magnitude via `components.negate_item_magnitudes`.
  * **The curse stacks with every OTHER modifier and never with ITSELF** (user
    request: "make sure that stacking different modifiers (ex. having a scorer
    with both the golden and negative modifiers) makes that item work as
    intended, and still show each stage of calculation as mentioned above"). A
    golden item that is also negative doubles and then flips (or flips and then
    doubles, if the curse landed first) and a Strength on top of either keeps
    working, because every one of them walks the same slots
    (`components.item_magnitude_slots`) and each writes its own stage. A SECOND
    curse is refused outright: `roll_negative_modifier` answers False for an item
    that already carries `Modifier.NEGATIVE`, because a second ×-6 on a number
    that is already negative would pay it back the right way round and quietly
    un-curse the item. The flag that says an item has taken its one roll
    (`negative_rolled`) rides the save with it, so a loaded item is never rolled
    again — and a granted item never picks up a fresh 3% chance on the way back
    into the inventory. A modifier put on a block STANDING on the board is not
    lost either: `_restore_item_from_block` hands the block's scorer amount, its
    effect strengths, its own slot values and its calculation back to the item
    when the block is erased, so a Strength poured onto a placed block and the
    block picked back up carry the same numbers (and the same chain) out.
  * **What it does to a number** is `components.magnitude_is_signed`: a SCORE
    PAYOFF is paid the other way (`NEGATIVE_FACTOR`, × -6) and everything else
    is DOUBLED (`NEGATIVE_DOUBLE_FACTOR`, × 2) —
    "unless it would break that item". A payoff is a magnitude whose unit is
    chips, mult, xMult, cash or a `ratio` rate, or a scorer whose amount PAYS
    score (`Scorer.NEGATIVE_SIGNED`), or a passive's amount (Concrete's chips).
    Everything else doubles instead: an effect's strength (a -3000 px/s piston
    is not a weaker piston), a chance (Lucky's 0.33 → 0.66), a count (Parts,
    Fresh, Drill, Packed, Whistle), and the cards whose unit only reads like a
    payoff (`Card.NEGATIVE_UNSIGNED`: Satoru Gojo's marble multiplier, Garden's
    Seed multiplier, Compound Interest, Mineshaft's price factor, Inferno's
    exponent). An INVERSE slot (Watch, Infinity, Blunt Instrument, Factory,
    Challenger, Mineshaft, Recognition) is DIVIDED by the doubling instead, so
    the negative modifier still improves it and never crosses zero.
  * **Why six** (user request: "set NEGATIVE_FACTOR to -6, keep
    NEGATIVE_DOUBLE_FACTOR the same"): the run's score is the PRODUCT of its
    chips and its mult, so a pivot to two negatives is all-or-nothing — one axis
    negative sinks the run with a negative score (`-|chips * mult|^exponent`,
    see `Game._compute_total_score`) — and the pivot only beats playing the same
    items positive once the flipped magnitudes have cancelled the base (30
    chips / 4 mult, which is exactly one standard block per axis) with
    something left over. That break-even is `2 / (|f| - 1)` negative items per
    axis: at ×2 it took two per axis just to draw level and three or four to
    gain, which at the 3% the curse is dealt at never happens; at ×6 ONE per
    axis already pays (150 chips and 20 mult, 3000, where the same two blocks
    played positive pay 480), so a negative payoff item is worth committing to
    — and a single one on its own still sinks the run, so taking it stays a
    gamble rather than a free upgrade.
  * **The tension is the product** — a negative +Chips block and a negative
    +Mult block multiply back to a positive score, while either one alone drives
    the product negative and `Game._compute_total_score` gives
    `-|chips * mult|^exponent` (keeping the sign while raising the magnitude,
    since a negative number has no real fractional power). A negative chance
    simply never fires (`random() < negative` is false) and a negative count is
    a count of none (every grant door clamps at 0), which is what "the game will
    still function" means here.
  * **The look** (user request: "make negative items have inverted colors, and
    crt on their icon so that they can be easily differentiated from normal
    items") — a NEGATIVE item's tile is the ordinary tile with every colour
    turned over, and the square its own art sits in is run through the CRT
    filter. `ui.draw_item_tile` is the one gate: the item's own drawer paints
    into a scratch surface the tile's size, `ui._invert_tile` turns the pixels
    over (alpha untouched), and `crt.apply_icon` bowes, scanlines and vignettes
    the icon's square (the screen filter's own three ingredients at icon
    scale — `ICON_CURVATURE`, `ICON_SCANLINE`, `ICON_VIGNETTE`). The icon
    squares are the drawers' own geometry (`ui.card_icon_rect`, `action_icon_rect`,
    `tool_icon_rect`, `passive_icon_rect`, `scorer_icon_rect`, `block_icon_rect`),
    so the CRT covers the art and nothing else. A component piece is a
    `Modifiable` item like every other now, so a scorer or effect piece the
    roll pays the wrong way round has somewhere to keep the curse — and wears
    the look with it.
  * **The pop-up states the numbers it really has** (user request: "for
    negative items, show the final magnitude of the item in its info pop-up
    after the negative modifier's effects are applied") — the modifier rewrites
    the item's magnitudes as it is rolled (`components.negate_item_magnitudes`),
    so every description reads THOSE, never the catalogue's:
    `components.scorer_number` feeds a block's Scorer row and its
    `(collision -> …)` pair the item's own Lucky/Random/Sharp numbers
    (`scorer_description` / `_lucky_effect_text` / `_random_effect_text`, all of
    them honouring an `item=`), and `components.card_text` renders a whole
    card's own sentence from `Card.TEXT_TEMPLATES` — the catalogue text is that
    same sentence filled at the slots' bases, so an untouched card still reads
    exactly what the codex says (a test pins the two together) and a negative
    Bounty reads "Gives $-72 for every foe …". Signs are kept in the words
    (`signed_amount`: "-0.6 xMult", never "+-0.6"), and `payoff_text` keeps
    them too.
* **Packs and structures are born NEGATIVE, GOLDEN or DIAMOND too.** User
  request: "make packs and structures able to be negative, golden, and diamond
  ... unlocking a structure with a modifier creates a pack with the same
  modifier. Opening a negative pack makes all of its contents negative, opening
  a golden pack makes all of its contents golden, etc. there is a 3% chance for
  a pack/structure to be negative, 3% for golden, and 1% for diamond." A pack or
  structure has no magnitude of its own, so `rolling.roll_pack_structure_modifiers`
  rolls separately when one is dealt (`Shop._roll_pack`, `Shop._random_offer`,
  `items.roll_ball_pack`, `items.roll_marble_pack`, and
  `Game._place_level_structures` / `_place_bonus_structures`): 3% NEGATIVE
  (which stacks with a tier), and one shared tier roll of 1% DIAMOND / 3% GOLDEN
  so the two can never both be on the item (`Modifiable.set_modifier_stacks`
  also clears the other tier, and `.quality` remains the single view). A
  structure's modifier is copied onto the reward pack it opens
  (`Game._apply_container_modifier`; a modified structure creates a pack with
  exactly those modifiers) and a pack's modifier is given to every option when
  it opens (`Game._apply_pack_modifiers`: golden/diamond raises the option's
  tier and scales its magnitudes, negative marks it and turns its numbers over,
  and a modified option that is itself a pack propagates again when opened).
  Non-pack structures whose rewards are not items follow the same idea (user
  request: "make negative structures that do not give packs (ex. chest, dice
  tower) give negative versions of what they normally give, or 2x what they
  normally give. ex. a negative chest would give 2 x 30$ = 60$, and a negative
  dice tower would give negative rerolls"): a negative Chest doubles its cash
  payout, a negative Survey Stone doubles the squares it opens, and a negative
  Dice Tower deals negative Reroll cards (`Game._spawn_reroll_cards(...,
  negative=True)`, the same NEGATIVE-modified item the normal curse produces).
  Action and marble-pack rewards already inherit the structure's modifier via
  `Game._apply_container_modifier`.
  The pack/structure drawers use `draw_item_tile`, and `Game._item_name` prefixes
  the tier as it does for every other item; the collection's N view gives packs
  and structures negative copies too.
* **Classic actions carry magnitudes too, and a v2 keeps the scaling.**
  Death 1.5, Recognition 0.5 (its price factor, inverse so improving modifiers
  divide it), Deja Vu 1, Anointment 2, Strength 1.5, Spirit 2, Expansion 4,
  Brainstorm 2, Mass production 3, Grace 1, Inaction 0.5, Foresight 1 and
  DeepSeek 1 all live in `Action.MAGNITUDE` / `MAGNITUDES`. An upgrade turns
  the v1 magnitude into the v2 one through `Action.V2_MAGNITUDE_RATIO` (Death
  x4, Deja Vu x100, Anointment x0.5, Mass production x2/3, Inaction x2) or by
  halving/doubling for inverse/plain actions, so Strength or a golem fold on
  the item raises the v2 behaviour along with the v1. Recognition now duplicates
  ANY item for its price times its magnitude (never its sell value), and copies
  every magnitude, modifier, version and tier; Strength may target any owned
  item with a magnitude. `Game.max_energy` banks Inaction's magnitude directly
  into the permanent energy budget (`inaction_used` is the banked amount).
  Cleansweep, Toad juice and Lacquer are the explicit exceptions to the
  no-magnitude rule: golden or negative grants one free use (diamond three), a
  use that costs no energy and leaves the card unspent
  (`Game._free_uses_left`, `_apply_action`). The four verb +tools (+Break,
  +Fix, +Dig, +Reveal) have the same behaviour at every tier because a verb is
  binary, so they carry the `special` keyword and use the same free-use rule;
  the payoff +tools (+Chips, +Mult, +xMult, +Reroll, +Cash) still scale their
  magnitude and are ordinary sized items. Every `special` item's info box
  states what golden, diamond and negative do to it
  (`Keyword.special_rule`).
* **Items with no magnitude cannot be golden, diamond or negative.** User
  request: "Make items without a magnitude unable to be golden, diamond, or
  negative unless otherwise specified." `components.can_take_quality_or_curse`
  admits packs, structures, the three free-use actions and anything with a
  nonzero magnitude; `Modifier.can_apply`, `Game._raise_item_quality` and
  `Game._make_negative` all read it, so a golden/negative pack leaves a shape
  or a zero-number card untouched.
* **The pop-up shows the WHOLE calculation of every magnitude it carries.**
  User request: "in any item's info pop-up, show each stage of calculation for
  an item's magnitude: [base], +[rolled magnitude], *[modifiers ex
  golden/diamond, negative, strength, etc.] so that the process for how that
  item got the magnitude it has is perfectly clear." Each stage a number goes
  through is written down as it happens, in order, on the item itself:
  `components.record_magnitude_stage` appends a `(op, operand, label)` to the
  item's `_magnitude_steps` bag (`Modifiable._magnitude_steps`, created on first
  use like `_magnitudes`, so an item nothing has happened to stores nothing),
  and the two operations are the two numbers may really take —
  `MAGNITUDE_STAGE_ADD` (the ROLL's own deviation from the catalogue average,
  `rolling.roll_item_magnitudes`, which starts the chain over on a re-roll; and
  the copy a golem fold or the anvil swallows, `Game._add_item_magnitudes`,
  labelled `golden` / `diamond`) and `MAGNITUDE_STAGE_SCALE` (a whole-number
  multiplier: Strength's x1.5 or x3, `Game.scale_item_magnitudes`, and the
  NEGATIVE curse's x-6 / x2, `components.negate_item_magnitudes`, labelled
  `negative`). `components.magnitude_calculation` reads the chain back as one
  line:

      Mult  20 -4.31 rolled x1.5 Strength x-6 negative = -141.21

  — the base from `components.magnitude_base` (the catalogue average the slot is
  built from, the one place the roller's average lives now, with
  `rolling.catalogue_magnitude` delegating to it), every stage in the order it
  was applied, and the number the item holds NOW, which is what the chain's own
  arithmetic lands on. **And the arithmetic on the page has to be the arithmetic
  the item was given** (user report: "in your example, (30 + 6.6) * 1.5 is not
  36.6"): a stage keeps nine places — `components.MAGNITUDE_DUST`, enough for a
  product to still be a product (0.006569 x1.5 is 0.0098535) and no more, which
  is only float dust — instead of the two a scaled fraction used to keep (0.402
  x1.5 came out as 0.6, a chain no calculator agrees with). Both
  `components.scale_magnitude` and `Game._clean_amount` round there (whole
  numbers staying whole, half away from zero), `components._stage_number` prints
  that many places, and the chain's FIRST number is
  `components.magnitude_chain_base` — the average at the very precision the slot
  rolls at — so a repeating average reads "0.02333 -0.00296 rolled = 0.02037"
  and the roll's own deviation (`rolling.roll_item_magnitudes`) is measured from
  the number printed beside it. `Game._describe_item`'s Magnitudes row is that line, on
  EVERY kind of item that declares a magnitude (a placed block and a block in
  hand, a card, an action, a tool, a passive, a scorer piece, an effect piece, a
  Spirit token's block), named by its slot when the item carries more than one
  and bare when it carries one — and a slot that is nothing and stays nothing
  (a Lucky block's zero scorer amount) is left out. A shape or effect match-group
  card declares its scorer half as its own `amount` slot too, so a modified one
  states the final magnitude in its first section and the full golden/diamond/
  negative calculation in the Magnitudes row. A slot an item has been
  changed on without a recorded stage (a bare `set_magnitude`, an older save)
  still states its value and deviation, and a slot nothing has happened to shows
  no row: the item's own line already says it. A measured card's RATIO slot is
  written in its PAYOFF units instead: the first number is the base magnitude
  its line states (24 mult for a Glitch, 0.7 chips for a Painting, 2 mult for a
  Pillar) and a rolled deviation is printed as the relative factor it makes —
  `24 × (1 + 0.02 rolled (+)) = 24.48` (user request: "when showing magnitude
  calculations in an item's info box, make the starting number that item's base
  magnitude instead of just 1 ... 24 * (1 + 0.02 rolled) = 24.48").
  `components.ratio_display_magnitude` is that mapping; later stages multiply
  that payoff (Strength, negative) or add the payoff of a swallowed copy.
  The chain is CARRIED wherever the
  numbers are: onto the block a placed item builds and back into the item a
  block is taken up as (`_place_block_at` / `_refund_block`), onto an assembled
  block from each part (`_assemble_block`, a scorer piece's `amount` becoming
  the block's and an effect piece's its `effect:<id>`), onto a Recognition copy
  and through the save (`magnitude_steps`, one `[op, value, label]` list per
  slot, absent for a plain item).
* **Roll grade signs.** Every rolled option shows its roll at a glance: pack
  cells and the shop counter's cells paint a run of GREEN `+` or RED `-` signs
  in their top-right corner (`ui.draw_option_roll_signs`), with one sign for any
  non-zero deviation and another for each whole further step (capped at
  `components.MAGNITUDE_SIGN_LIMIT`, see `roll_signs_text` / `item_roll_signs`).
  A resource option's rolled amount is graded too. The same grade follows the
  `rolled` word in the info box's `Magnitudes` calculation — `+1.0 rolled (++)`
  — and `ui._description_word_colors` paints the operand, `rolled` and its grade
  the same green or red (`ui._roll_sign_color`). A slot that never rolled, or a
  structure/pack with no magnitudes, shows no signs.
* **The description rows state the FINAL magnitude and nothing beside it.** User
  request: "in the first, topmost entry of an item's info pop-up (where each
  entry is separated by a green-colored header), only show an item's FINAL
  magnitude that it actually gives when triggered, after all modifiers to the
  magnitude have been applied." Every entry the info box prints — the item's own
  top line, a block's `Effect - …` and `Scorer - …` rows, the `(trigger -> …)`
  pair, a card's own sentence and a match-group card's — now reads the number
  the item really gives and stops there: the roll-deviation token the text used
  to wear right after a magnitude (`(+2)`, `(-1)`, `(0)` — `magnitude_deviation`
  / `scorer_magnitude_deviation` / `effect_magnitude_deviation` /
  `resource_points_deviation`) is gone from `components.effect_description`,
  `components.scorer_description` and `components._match_group_description`
  (and so from the codex, whose catalogue entries read the same functions). How
  the number was arrived at is the `Magnitudes` row's business (the calculation
  bullet above), which is NOT touched: it still spells out the base, the roll
  and every modifier. `components.magnitude_deviation` and the colour rule that
  reads a token when one is present (`ui._deviation_color`) stay — a slot
  changed without a recorded stage still gets the old value-and-deviation line
  in the `Magnitudes` row, and a PRICE keeps its own separate deviation token
  (see `Game.offer_price_deviation`, a price is not a magnitude).
* **Scorer pieces have VERSIONS like blocks** (user request: "Allow scorers to
  also be v2/v3/v4 and so on using the same probability function as blocks ...
  when a scorer (with v3, for example) is assembled, the daughter block should
  have the same tier (ex. also v3)"). A scorer piece's version IS its
  `trigger_limit` (`Modifier.RETRIGGERABLE` stacks + 1), exactly as a block's
  is, and `rolling.random_scorer_extra_triggers` delegates to
  `rolling.random_block_extra_triggers` so the odds are the same roll. Every
  scorer piece that is dealt rolls it — `Shop._scorer_offer` (scorer packs and
  the counter), `Game._grant_random_component` (resource conversions) — and a
  versioned piece shows `v2+` in its item name, its info box's `Trigger` row and
  its tile. `_assemble_block` carries the piece's trigger limit onto every
  BlockItem it builds (plain, Portal pair and Key/Lock pair), so a v3 piece
  makes a v3 block that scores three times per run; disassembling a block back
  into parts (`_block_parts`) hands the same version back with its scorer piece,
  and the version rides through saves with the piece's modifiers. A
  `retriggerable` graft can also be poured onto a scorer piece to raise its
  tier.
* **Rule 1: a block's EFFECTS scale its SCORER** (user request: "make effects
  scale the scorers of the block they are on based on their magnitude"). One
  conversion, in the payoff door (`Game._apply_block_score_effect` ->
  `_effect_resonance`):

      factor = 1 + RESONANCE_SHARE * sum(rolled / average - 1)

  summed over the block's SCALABLE effects (the ones in
  `components.Effect.MAGNITUDE` — a piston's launch, a conveyor's belt, a black
  hole's pull, a rotate's spin, a portal's reach …). `config.RESONANCE_SHARE`
  (0.5) is the dial and
  `config.RESONANCE_MIN` (0.25) the floor. An effect rolled at its average
  contributes exactly 0, so a block built with plain parts pays precisely what
  its Scorer row says — and so does every block that predates magnitudes, whose
  effects read the average (`Block.effect_magnitude`), which is what makes the
  rule safe to switch on over old saves. A strong roll pays more, a weak one
  less, and several strong effects ADD UP: that is the point. The
  `shape x effect x scorer` cube stops being additive, two blocks with the same
  scorer stop being worth the same, and stacking effects on one block becomes a
  build instead of decoration — the missing link between the physics half of the
  catalogue and the scoring half.

  What it scales is the scorer's OWN MAGNITUDE, and only for the scorers whose
  payoff IS that magnitude (`Scorer.RESONANT`): a Parts block still banks one
  component and a Fresh block still deals one card however strong its effects
  are, because a count is not a magnitude (`Game._resonant_amount` says so once,
  and every magnitude-paying branch reads it). The info box says when it is
  happening (`Game._resonance_row`: "Resonance — x1.25 — its own effects scale
  the payoff (30 -> 37.5)"), and an average-rolled block gets no row at all,
  because there is nothing to explain.
* **An Echo's magnitude is the FACTOR on the block it copies.** User request:
  "for echo blocks, make their magnitude affect how much the magnitude the
  scorer they are copying is multiplied by. For example, if I use strength on an
  echo block and it copies a +mult block that gives 4 mult, the echo block should
  give 1.5 x 4 = 6 mult. make the echo's magnitude an underlined 1, which means
  it multiplies the magnitude of the scorer it is copying by 1". An Echo re-fires
  the scorer of the block the marble touched just before it, and that copy is
  paid at the echo's own magnitude: `Scorer.DEFAULT_AMOUNT[ECHO]` is 1 (so a
  plain echo pays exactly the block's payoff), a Strength on the echo makes it
  1.5 (1.5 × 4 = 6 mult), and a Strength v2 makes it 3. It rides the ordinary
  magnitude rules, so nothing new had to be built for it: a Strength scales it
  because it is a magnitude slot (`item_magnitude_slots`), it is in
  `Scorer.MULTIPLIER_MAGNITUDE` so a rolled echo is never dealt under 1 (an echo
  that paid less than the block it echoes would be a penalty for playing it), a
  block written before echoes carried a factor (an old save) has no amount and
  echoes at 1 (`block.scorer_amount or 1`), and the box states it with the
  number underlined — "Re-fires the previous block's scorer, multiplied by 1",
  and the same in its `(collision -> …)` pair. The factor goes on the
  MAGNITUDE only: an echoed COUNT is untouched, so a copied Parts block still
  banks its one component a trigger (`Game._apply_block_score_effect` takes the
  scale as an argument and `Game._resonant_amount` is the only thing it moves).
  The echo half of a match-group CARD reads its own magnitude the same way (see
  `cards._fire_flat_scorer`).
* **A fraction an item states is a decimal MAGNITUDE.** User request: "for
  all fractions that an item contains (ex. swashbuckler converts 1/5 of the
  sum of cards' sell values into mult), convert that fraction into a decimal
  and make that decimal a magnitude (ex. convert 1/5 to 0.2 and make 0.2
  swashbuckler's magnitude)". Every item whose rule was written as a fraction
  now carries the decimal instead, as a magnitude (so Strength, a golem fold
  and the info box's underlined number all reach it), exactly as Gilded's 0.2
  does (see the bullet below):
  * **Swashbuckler** — 1/5 of the card area's sell value is its own "fraction"
    slot now, `MAGNITUDES.SWASHBUCKLER_FRACTION` (0.2), and the card pays
    `fraction x card_sell_total` at the start of the run (see
    `cards._apply_swashbuckler`). It is no longer a measured card
    (`Card.NAMED` / `Card.CARD_RATIOS`): the ratio 1/20 was only ever the 0.2
    written the long way round.
  * **Brain Loop** — its "chance" slot is `MAGNITUDES.BRAIN_LOOP_CHANCE`
    (0.33, was 1/3), which `config.BRAIN_LOOP_ACTION_CHANCE` and
    `Game._brain_loop_roll` both read; its line states the 0.33.
  * **Multicard** — `MAGNITUDES.MULTICARD_VERB_CHANCE` is the chance itself
    (0.33) instead of the "1 in 3" count it used to be, so
    `Game._action_multicard` rolls against it directly and the line reads "0.33
    each".
  * **Sharp** — the 1/4 self-destruction chance is the scorer's own "chance"
    magnitude (`MAGNITUDES.SHARP_BREAK_CHANCE`, 0.25; see `Scorer.MAGNITUDES`,
    which `item_magnitude_slots` hands to every Sharp block), read by
    `Game._continue_run` and `Game._advance_tokens`.
  * **Lucky** — its 1/3 and 1/9 are two chance magnitudes (0.33 and 0.11),
    read off the block by `Game._roll_random_output`.
  * **The 8 Ball** states its retrigger chance as 0.25 (it already rolled
    0.25). A marble TYPE carries no magnitude, so the number is its row in
    `MARBLE_STATS` and the line reads the decimal.
  A TRIAL is not an item and carries no magnitude, so the three trials that
  share "a random 1/4 of..." (Hands tied, All finishes, Crumbling) keep it.
* **Gilded's magnitude is the RATE it gilds at.** User request: "make 'gilded''s
  proportion of converting 1/6 of chips into mult 0.2 instead, and make 0.2 its
  magnitude". The conversion used to be a fraction of the chips banked so far,
  written into the code (`GILDED_DIVISOR`); the fraction is the item's magnitude
  now (`Scorer.DEFAULT_AMOUNT[GILDED] = 0.2`, the average a Gilded block rolls
  around), so the block pays `score_chips * amount` (see
  `Game._apply_block_score_effect`, and `cards._fire_flat_scorer` for the flat
  match-group card, which reads the same rate). Two things follow from it being a
  magnitude rather than a constant: a Strength on a Gilded block now raises the
  share it gilds (a plain block still pays exactly 0.2), and Gilded joined
  `Scorer.RESONANT`, because the number it pays IS its magnitude — an effect
  stacked on the same block scales the rate it converts at, which Rule 1 could
  never reach while the divisor was fixed. The box quotes the rolled rate
  ("Gives 0.2 of your current chips as mult when touched"), and the payoff
  row reads it back against the chips it read: "Gives +12 mult (0.2 of 60
  chips)".
* **A portal pair only reaches as far as its own magnitude.** User request: "add
  a restriction to portals: they don't work if they are more than 10 rows apart,
  where 10 is a magnitude". `MAGNITUDES.EFFECTS[PORTAL]` is 10 — the ROWS apart
  (`Effect.MAGNITUDE_UNIT[PORTAL]`) a pair still works at — so the number rolls
  like a piston's launch speed: a pair can come out narrower or wider, and a
  `Strength` can widen one on purpose. `PhysicsEngine._portal_range` reads
  `Block.effective_effect_magnitude` on both halves — the height bonus
  multiplies it like every other magnitude — and the TIGHTER of the two governs,
  because a pair can only reach as far as its weaker end (a bought or assembled
  pair is built with one roll, so both halves normally agree). Two portals
  further apart than that are INERT: the plain block is unchanged — still a pass
  through field, still no hitbox — but the teleport simply does not happen, and
  the pair's travel budget is untouched by a travel that never occurred. The box
  states the rule with the number it rolled: "Teleports marbles to its matching
  numbered portal within 10 rows, 10 times a roll; further apart it is
  inert". A block written before portals had a magnitude (an old save) has no
  roll and reads the average, exactly as the fixed distance was.

  A portal's **triggers are its own, and its partner is the nearest one** (user
  report: "In save 1, I duplicated a portal twice. When the marble passes through
  one of them, the marble is not teleported, and the other two duplicates are
  triggered even though the marble didn't touch them"). Three things were wrong
  with a group of copies, and all three are fixed:

  * A portal whose pairing number was **missing** (a save that reads it back as
    0) could never teleport, so the marble fell through every copy in the group
    and scored each one on the way. `Game._pair_unnumbered_portals` repairs such
    a save as it loads: every portal without a number is given ONE fresh number,
    because the copies were one set when they were made.
  * With more than two doors, `PhysicsEngine._paired_portal` now sends the marble
    to the **nearest** partner that is in range and still has travels left,
    instead of the first one in the board's list — which could be the far side of
    the board, putting the "pair" out of range so nothing teleported at all.
  * A portal spends **its own** trigger when the marble passes through it, and
    shares that count only with the partner it actually travelled to
    (`marble.last_portal_partner`, written by `_portal_teleport`, read by
    `Game._sync_portal_pair_triggers`). The rest of a group keeps its triggers:
    only the door the marble used and the door it came out of are spent. A
    portal being PUT DOWN still takes its nearest partner's count, so a spent
    doorway hands its exhaustion on.
  * **Selling one copy leaves the rest of a group standing** (user report: "when
    I sold one of the 3 duplicate portals I told you about, it sold the other two
    duplicates too"): `Game._delete_pairing_partners` only removes the copies a
    sale would STRAND. Two doors left are still a pair, so a group of three loses
    just the one that was sold (`Game._portal_copies_of` counts existences, so a
    placed block and the item it was built from count once); selling one of two
    takes the lone half with it, because a portal with no partner can never
    teleport. `Game._delete_paired_portal` is still the blunt door that clears a
    whole set, and that is what a stranded copy goes through.

  Inside a pair the two halves still share their travel budget
  (`PhysicsEngine._portal_teleport` writes both), and the
  count rides through a save like the rest of a block's state. **Those travels
  are per ROLL, not per level** (user request: "portals should be able to
  teleport a marble 100 times per roll, not per level"):
  `Game._refill_portal_uses` hands the budget back at every point a roll begins
  — the level's first roll (`reset_run`), each later marble of that level
  (`start_roll`), and the restart of a roll (`reset_roll`) — so one drained roll
  does not lock the pair for the rest of the level. The budget is
  `PORTAL_MAX_ACTIVATIONS`, which is **10** travels (user request: "make the
  "portal" effect have a max of 10 uses instead of 100"): the number lives in
  `components` and `config` re-exports it, so the effect's own line and the
  physics that spends it can never disagree.

  A portal is **Rare** (user request: "Make portals have the 'rare' rarity"):
  `COMPONENT_PRICES[(Component.EFFECT, Effect.PORTAL)]` is $42, which is in the
  Rare band (see Rarity.BANDS) — one purchase is two linked blocks, so it is
  priced like Mime rather than like a single-block effect, and it is drawn at the
  Rare tier's weight. A **duplicate keeps the key it can use** (user request:
  "when duplicating a portal, make the duplicate have the same key as the
  original (so the original and the duplicate are linked and teleport marbles to
  each other) unless there is already another portal with that key"):
  `Game._copy_pair_number` hands Recognition's copy the original's number when
  that key is the original's alone — a lone portal gains the partner it was
  missing — and a `next_portal_number()` of its own when another portal already
  wears it, so a pair never quietly becomes a trio. The board counts as well as
  the inventory, since a placed block and its item are one existence (see
  `Game._other_portal_with_key`). Every paired block wears its number in its
  **bottom-left corner** (user request: "For keys, locks, and portals, show their
  id in their bottom left corner"): `ui._draw_block_pair_number` blits a portal's
  `portal_number`, or a Key/Lock's `key_number`, two pixels in from that corner
  and clear of the shape's art and the effect icon at the centre.
* **Every item has a RARITY, and the tier is its price.** `components.Rarity`
  answers for any item (`Rarity.of(item)`, `Rarity.of_kind(kind, value)`): a
  card, an action, a tool, a passive, a part (a shape, an effect, a scorer), a
  pack and a structure all carry a tier, a block reads the tier of the parts it
  is built from (`block_price_for`) and a Spirit token the tier of the block it
  keeps (user request: "give all items a rarity"). The rule is `Rarity.BANDS` —
  up to $28 Common, $29-$38 Unusual, $39-$44 Rare, $45-$47 Epic, $48+ Legendary
  — which is exactly the band `Card.RARITIES` was already authored on. The kinds
  that are not priced one item at a time say so themselves: a structure is
  free (`Structure.RARITIES`), a pack is priced by its size (`Pack.RARITIES`) and
  a TRIAL has no price at all (`components.TRIAL_RARITIES`, user request: "give
  each trial a rarity").
  **The tier is the frequency of everything, everywhere it is drawn**: every
  entry of every pool is drawn by its own `Rarity.WEIGHTS` row (1 : 0.7 : 0.5 :
  0.3 : 0.2 from Common up to Legendary, see `rolling.rarity_weighted_choice`),
  so a Common item comes up five times as often as a Legendary one, ITEM for item
  (user requests: "make the frequency of finding an item in a pack higher if it
  has a lower rarity" and "make the frequency of everything in the collection
  change based on its rarity, including in the shop, in the same way that rarity
  affects frequency in packs today") — a shape pack deals the Key or the Lock
  about 1% of the time and any plain shape about 5.5%. That is now the rule for
  a pack's options, the shop counter's KINDS (`Pack.SHELF_KINDS` by
  `Pack.RARITIES`, so plain effects and blocks come up most and cards least),
  the packs and
  structures the counter deals (`Pack.DEALABLE`, `Structure.RARITIES`), the parts
  inside a random block and a token (`component_weight` / `effect_sample`), a
  conversion's grant (Shreds, Rubble, the 404 card), every pack's option
  pool — and the TRIAL a run is given (`Game._roll_trial`), so a doubled target
  is a Legendary find and a longer run is everyday. It holds for a PART handed
  over on its own too: the scorer half of a card offer
  (`rolling._random_card_scorer`, so the Rare Whistle half is a rarer find than
  +Chips) and the effects a random blessing adds to a block
  (`Game._random_new_effects`) were both drawn flat until this sweep — a
  Legendary effect came up at four times the share its tier allows — and now
  follow the part's own tier (user request: "for everything that has a rarity,
  make things with higher rarities occur less frequently. These include but are
  not limited to trials, structures, etc.", using "existing rules that relate
  rarity to frequency that are already implemented in items").
  `tests/test_rarity_frequency.py` is the inventory of those draws, so a pool
  that falls back to a flat `random.choice` fails there instead of in play.
  A structure can also carry a FREQUENCY on top of its tier: `Structure.FREQUENCY`
  multiplies the tier's weight, and every draw over `Structure.ORDER` passes it
  (`rolling.rarity_weights(..., frequency_of)`). The Library is dealt three times
  as often and the Shop twice as often as their tier alone would give them (user
  request: "make the 'library' structure 3x more common. make the 'shop'
  structure 2x more common"); every other structure is the plain 1.0.
  Two hand-written odds tables
  went with it (`Pack.SHELF_WEIGHTS`, `Structure.OFFER_WEIGHTS`); a stripe and an
  odds number can no longer disagree. An item's tier is shown where it is read —
  A random BLOCK is the one item a pool cannot draw from a catalogue — every
  block is GENERATED — so its own tier is applied to the roll instead: the roll
  is kept with its tier's weight (`Shop._random_block_offer`, up to
  `BLOCK_OFFER_TRIES` rolls), so a Legendary block comes up five times less often
  than an equally likely Common one (user request: "make items in packs with
  higher rarities occur less frequently in those packs, using the same frequency
  rule that has already been implemented in card rarities"). Without it a block
  pack dealt a Legendary block about half the time — any block carrying two
  effects is a dear one — and now deals one about a fifth of the time. An item's tier is shown where it is read —
  a tag beside the item's card face in the
  info box, or right under its name when it has no face
  (`ui.rarity_tag_rect`), written in the tier's colour — and to the RIGHT of that
  tag, what a sale of the item would refund (user request: "to the right of any
  item's rarity displayed in its info box, show its sell value"): a second pill
  reading `sells $N` in the bar's money colour (`ui.sell_tag` /
  `sell_tag_rect`), sharing the tier tag's row so it costs the box no line. Its
  number is the one the sale charges through (`Game._sell_price` — half the
  item's worth, three quarters with Market, a structure's worth being what its
  opening would pay, a block's the price of the item it was built from), and it
  is left off an item with nothing to sell: the four
  FREE starting tools, a marble option, a graft, a block assembled out of
  nothing, and anything `_unsellable`
  refuses — a Start or Finish block, a prop and the level's enemies. A
  collection cell itself is icon-only (see the collection section below), so
  the tier tag is read in the info box and in the pack-style pop-up a clicked
  entry opens. A trial's tier is
  also named along the bottom of the trial box in the top bar
  (`ui.draw_trial_box`), so the run's rule and how rare it is read together.
  The level's own things (a foe, its furniture) and the bar's readouts are not
  items and have no tier.
* **An ACTION can ask for the roll's energy.** Energy is the player's budget
  (`MAX_ENERGY`, set back to their max at every roll and every level — see
  `Game._refill_energy`), which the tools spend to open structures — and the
  newest actions spend it too (`Action.ENERGY`: Eyeball and Deep Pockets 1, the
  Nasty Cocktail 0). `Game._apply_action` charges it before anything fires and
  spends nothing on a refusal, the same rule `_apply_tool` follows, and the box
  states the price in its top-right corner (see `ui.info_badges`) instead of
  spending a row of the description on it (user request: "remove redundant parts
  of the info pop-up about the item's energy or targets") — the card spending
  ITSELF is its own keyword (see the card-family note below). An action that only
  ARMS something (Eyeball's pick, below) is charged when the thing it armed
  happens, so backing out of it costs nothing.
* **A BLOCK can ask for it too, and only one does.** A Mime block's `S` deals a
  tool out of the deck for one energy (user request: "on use, draw a tool (0
  targets, 1 energy)"), which no other block pays for — a block is built and
  placed, not played. The price lives in `components.Ability.ENERGY` (the one
  place an ability prices a use its item kind would never charge for),
  `Game._use_mime` refuses when the budget is short or the deck holds no tool —
  spending nothing either way — and the corner boxes read `0` targets and `1`
  energy like any other use (see `ui.info_badges`). The block is then THROWN
  AWAY (user request: "When a block with the 'mime' effect is used to draw a
  tool, discard that block"), so one use buys one draw: `_use_mime` remembers
  the square the block stood on, discards it through the same
  `Game._discard_item` every other destroy uses, and deals the tool onto that
  square (`Game._draw_one_item`, `Game.deck_tools`), so the square a Mime stood
  on is the square its tool takes.
* **The board is infinite, and the camera is the window onto it.** A square is
  any pair of integers, so there is no edge, no `GRID_WIDTH` bound and nothing
  to fall off: `Game.cell_to_screen` / `screen_to_cell` convert between a square
  and the screen through `Game.camera`, and `Game.pan_board` drags the board (the
  flat `GRID_WIDTH x GRID_HEIGHT` count is only how many squares fit on screen at
  once). The board is GRABBED, not scrolled: dragging right pulls the board right
  with the cursor, which moves the camera the other way. Pressing on board space
  that holds no item starts the drag; a press that never moves is still a click.
  The trial tessellation behind the board scrolls with it (`ui.background_scroll`),
  so the pattern and the squares move as one.
  **The board ZOOMS** (user request: "allow the player to zoom in and out of the
  board"): the mouse wheel MULTIPLIES `Game.zoom` by `config.ZOOM_STEP` a notch —
  the zoom is CONTINUOUS (user request: "make zoom continuous instead of
  discrete") and has NO zoom-in or zoom-out limit (user request: "remove the
  zoom in/out limits (infinite zoom in or out)"): there is no ladder of levels to
  snap to and no end to stop at, and `Game.zoom_by` refuses only a value that is
  no longer a positive number at all (`ZOOM_FLOOR`/`ZOOM_CEIL` are that
  numerical safety net, not stops). The zoom keeps the world point under the
  cursor still (`Game.set_zoom`, which also holds the number to six significant
  figures so a save's view cannot drift). **The board is drawn at the size it is
  shown at**, not rendered at 1:1 and resized afterwards (user request: "instead
  of rendering the board at a normal size and then resizing it, render the board
  at the intended size so that the board does not look grainy and made of pixels
  when zoomed in, or blurry when zoomed out"): while the board is zoomed
  `ui._draw_world` draws it through `scaled_canvas.ScaledCanvas`, a stand-in for
  the window that converts the board's WORLD-pixel drawing to window pixels at
  the zoom. Every `pygame.draw` primitive is rasterised at the window's own
  resolution (lines stay lines, circles stay round — `scaled_canvas` patches
  pygame.draw with scaling wrappers), the icons are rebuilt at the size they are
  shown at (`ui._icon_art_at`, the art builders take a scale), the shared fonts
  render at the zoom's pixel size (`ui._WorldFont` / `CrispText`, still measured
  in world pixels for layout), the trial background is built from a tile the
  zoom's size (`ui._draw_scaled_tiles`), the fire is drawn at window pixels
  (`fire.draw`) and scratch layers — negative tiles, the ghost block, turned
  cards, blocks' flashes, lock doors, pipe bends, marble features and the juice
  rings — are painted at the zoom's resolution too. Every block, marble, shadow,
  particle, the fire and the background therefore zoom TOGETHER, while the HUD
  (`ui._draw_hud`: the bar, the marble column, the info box) keeps its own size
  and its own screen pixels; the mouse is converted into the board's pixels for
  the ghost of the block in hand, and `cell_to_screen` / `screen_to_cell` /
  `pan_board` all know the zoom, so a click and a drag land where the zoomed
  board shows them. `Game.render_size()` is the board's own (world-pixel) size
  across the window, and `Game.visible_cells` lists the OPENED squares the view
  shows — the opened region is finite, so it stays cheap however far out the
  zoom is. A new game (or a reset) puts the zoom back with the camera
  (`Game.reset_camera`).
  **HOME puts the board's view back where the save began** (user request: "add a
  home button below the board square button that sets the position and zoom to
  what it was when the save was created"): `save_system.start_new_game_in_slot`
  records `Game.home_camera` / `Game.home_zoom` (saved with the save, read as the
  default view by an older save), `Game.go_home` restores both, and
  `ui.draw_home_button` draws the button under the board-square row
  (`HOME_BUTTON_RECT`, outside the bar's panel — the action-upgrade tile moved
  left out of its column). It reads gold while the view is away from home and
  grey at it, and prints the zoom it goes back to (`HOME 1.25x`). Directly under
  it is the **roll-speed toggle** (`ROLL_SPEED_BUTTON_RECT`), which cycles
  `ROLL_SPEED_VALUES` (`0.25, 0.5, 1, 2, 3`) and scales the roll simulation step
  (`Game._roll_dt`) for physics, roll timers and enemy movement during an active
  roll; `ui.roll_speed_label` prints `SPEED 0.25x`, `SPEED 1x`, and so on, and
  non-default speeds light the button gold.
  **A block's ART moves with it, not just its rect** (user report: "some blocks do
  not move to the position they are supposed to be in when the player moves the
  board around"): a block bakes the points it is drawn from when it is built
  (`Block._refresh_geometry` — the slope's triangle, the drain's walls, the
  corner's legs …), and the drawing code draws those cached points rather than
  the rect, so `ui._draw_block_camera` moves BOTH for the length of the draw —
  the rect and the cache (`Block.translate_geometry`), then puts them back. A
  shift is exactly a rebuild at the moved rect (rotating about the rect's centre
  commutes with translating it) and costs a fraction of one, which the drawer
  can afford every frame for every block. The normals and directions a block
  caches are places it does not have, so they never move.
* **Locked squares are the void, not board.** They are painted with the
  background's own pattern (the run's tessellation, or the flat background
  colour), so the playable region floats in it, and they are solid: only the
  FRONTIER of locked squares around the unlocked region needs a wall, because a
  marble can only reach a locked square through one (`Game._board_wall_blocks`).
  The pattern is drawn from the same scroll offset as the screen behind it (see
  `ui.background_scroll`), so it stays in phase across the boundary and moves
  with the board.
  The marble's hard clamp is the unlocked region plus two squares, which leaves
  room for a marble that squeezed or phased into a wall to be kept near the
  board. A marble whose CENTRE has reached a locked square is out in the void
  though, and is not clamped at all (user report: "When the marble has the phase
  effect and is falling through locked board squares, it stops at a certain
  point, even though it isn't colliding with anything. It shouldn't do this"):
  `Game._marble_adrift` tells `Game.update` to hand it `physics.UNBOUNDED`
  instead of the region's rect, and `PhysicsEngine.keep_in_bounds` then leaves it
  completely alone — there is nothing out there to meet, so it keeps its velocity
  and falls for as long as the roll lasts, and R is what brings the roll back
  (user's rule: "Nothing should happen. it should keep falling into the void
  indefinitely until the player presses 'r' to restart the roll").
  **The border is a ONE-WAY GATE.** A marble already out in the void is let back
  in through the frontier wall (user request: "When a marble is in a locked board
  square and touches the border between a locked and unlocked board square, allow
  it through as if there was nothing there, like a one-way gate: the marble can go
  into an unlocked board square, but cannot go from an unlocked board square to
  inside a locked board square (unless it has the phase effect)"):
  `Game._marble_sim_blocks` is the per-marble collision list — the same
  `_simulation_blocks` but with the `is_board_wall` blocks left out while
  `_marble_adrift` says the marble is out in the void — and `Game.update` hands
  that list to `PhysicsEngine.update`. The wall is dropped for that marble and
  that frame only, so the frame its centre lands in an unlocked square the walls
  are solid again and push it back out onto the board; a marble still on the
  unlocked side meets them exactly as before, and a phased one still passes both
  the wall and every other block but a Finish or an enemy.
  **The thin grid covers the playable region and stops there.** An edge is
  drawn when at least one of the two squares it separates is unlocked — so every
  square of the region stays readable, its outer edge against the void included
  — and no line at all is drawn between two locked squares, where the void should
  read as one unbroken stretch (user request: "remove grid lines that are between
  locked board squares"). The lines are also FAINT (user request: "make the grid
  lines more faint"): `ui.grid_line_color` is the board's own fill darkened by
  `GRID_LINE_FADE` (18%), so the grid follows a trial's tint instead of staying
  the near-black it used to be. `ui._draw_grid_lines` draws each row and column
  as RUNS of squares, so a screenful is a couple of dozen draws rather than one
  per square.
* **Everything on the board is LIT from the top-left, so it casts a shadow.**
  `ui.draw_item_shadows` gives each item — and each locked square, so the
  playable region reads as a platform sunk into the void — a shadow down and to
  its right (user request: "add a shadow under and on the right sides of each
  item and locked square if there is an empty, unlocked board square there. if
  there is a shadow on both the bottom and right edges of an item, the
  bottom-right corner of the item should have a shadow too to connect the
  shadows on the two sides"). The shadow falls ON THE OPEN BOARD and never over
  another item: it is only laid on the squares the light reaches, and only while
  they are unlocked and empty, which is also what keeps two items standing side
  by side from shading each other. It is simple and geometric —
  `SHADOW_LAYERS` (5) flat steps of `SHADOW_STEP` px each, the darkest against
  the item and each one past it lighter, so the fade is BANDED rather than a
  gradient (user request: "make the shadow simple, geometric, and composed of 5
  shade layers instead of continuous gradient"). For a full square that comes
  out as the old two bands plus the corner staircase that joins them by taking
  the darker of the two (`max(i, j)`). The whole pass is clipped to the frame,
  so the window's border stays one flat colour, and it is painted straight after
  the board so the items sit on top of it. A BLOCK's shadow follows the pixel
  rect it is drawn at rather than its square — a cable car's shadow rides along
  the lane with it.
* **What casts is the ITEM, not the square it stands in.** A shadow is the
  item's own silhouette SWEPT down and to the right: its art is drawn once into
  a square of its own, bloomed two pixels along each way it travels, then
  stamped once per step, each `SHADOW_STEP` px further out and a shade lighter,
  and the item's own art is cut out of the result (`_drop_shadow` /
  `_shadow_overlay`) (user requests: "make the shadows of items be based on the
  item's shape, not the edges of the unit it is in", "make sure the bottom and
  right edges or curved surfaces of an item with any shape have a shadow, and
  are not just reflected over the edges of the unit they are in", and
  "continuous straight edges should have a continuous shadow. for example, two
  rects adjacent to each other should have 1 shadow"). It is swept along both
  AXES as well as diagonally, so a straight edge casts one unbroken band that
  starts flush at its own corner — two blocks standing side by side throw a
  single shadow under them, with no seam where they meet — while the diagonal
  sweep fills the corner between the two bands with the `max(i, j)` staircase.
  So a circle casts a crescent round its arc, a shelf casts a band only level
  with the shelf, a spike's right-hand shadow sits down at its base where the
  hypotenuse is, and a peg — which never reaches its square's edge — still casts
  its own small shadow in the corner of its cell. Because the item stands on its
  shadow, the shadow shows in its OWN square too, wherever its art leaves a gap
  (down and right of the art, never up-light of it); an item whose art fills its
  square (a plain block, a card, a structure) shows nothing there, and its
  shadow is the plain band it always had. A locked square, an enemy, a
  START/FINISH tile and a dotted `Shape.NONE` outline have no silhouette to cast,
  so they cast the whole square — on the board around them and never on
  themselves. Shadows are cut once and cached by the face they belong to
  (`_silhouette_key`: a shape plus a 15-degree step of its spin, or an item's
  kind and value, plus the block-border toggle that makes a bordered block a few
  pixels fatter), so a spinning block reuses a couple of dozen masks instead of
  drawing one a frame.
* **The board is the HAND; the deck holds everything else.** There is no
  inventory panel, card tray or action row, and the board no longer shows
  everything the player owns: it shows the items *drawn* from the
  deck (`Game.deck_items` / `hand_items`), each standing on a board square and
  drawn, clicked and selected there. `Game.ensure_board_cells` keeps the hand on
  UNLOCKED squares only (an item never stands on a locked one) and no longer
  deals a square to everything: an item with no square is simply in the deck. A
  block that is placed owns its square and hides its item. Two boundaries re-deal
  the hand, and they are deliberately different (user request: "Between each
  roll, discard all items except for blocks and draw new ones equal to hand size.
  After each level, discard all items INCLUDING blocks and draw new ones equal to
  hand size"):
  * a **ROLL** — one marble (`Game.start_roll` / `_end_roll`; a different marble
    is the next roll) — re-deals the hand's NON-BLOCKS and leaves the BUILD
    standing exactly as the roll left it, spent triggers and damaged foes
    included (`Game._cycle_hand_between_rolls`, called at the end of `_end_roll`).
    The hand this boundary deals is FIXED for the roll (user request: "make the
    items that the player draws after the end of a roll be fixed, so that if the
    player resets the roll and reaches the end of it again, the same items will
    be drawn, preventing the player from being able to draw any item they
    want"): it is drawn on the roll's own dice, `Game._roll_hand_rng` —
    `random.Random` seeded from the run's `run_seed` and WHICH roll of the run
    this is (`len(roll_marbles_spent)`, which a reset hands back) — rather than
    the global `random`, and Smelly Socks picks its victim off the same dice
    (see `draw_deck_hand(rng=…)` / `_settle_drawn_cards`). So R and a second
    roll home deals the very same hand, and every later roll is a fresh one;
  * a **LEVEL** — one trial, any number of rolls, ended by Y — takes the build
    with it: `Game._cycle_deck` sweeps the board (`Game._sweep_board_into_deck`)
    so every block comes off it and back into the deck beside the rest of the
    hand, and then deals a fresh hand. What still stands afterwards is the START
    and FINISH blocks and the level's own furniture, and the next level rebuilds
    that furniture for itself (see `_begin_level`).
  The START and FINISH
  blocks, Spirit tokens and the MARBLE packs a ball pack deals are never dealt at
  all (see `Game._stays_out_of_the_deck`), and the shop's offers are laid out
  beside the hand. The BALL pack a run is dealt is an ORDINARY item (user
  request: "Currently, ball packs are never discarded. remove this
  mechanic."): leaving a roll or a level with it unopened discards it into the
  deck with everything else, where a later draw can deal it back and the player
  can open it — so the pack a new run is dealt (see `_place_ball_pack`) no longer
  piles up beside one that never leaves the board. It is handed over AFTER the
  opening draw rather than dealt by it (see `Game._reset_board_to_start`), so a
  run's ball pack is a supply on the board even for a brand-new save. A
  STRUCTURE is one of the player's items too (user request:
  "make structures also a kind of item that the player owns as part of their
  deck, but with the keywords 'persistent', and 'temporary': destroyed after
  moving on to the next level"): it is in `Game.owned_items` (see
  `Game.owned_structures`, which is what `hand_items` now includes) wearing
  `persistent` + `temporary`, but it is never DRAWN — `_stays_out_of_the_deck`
  keeps it out of the deck, and `_place_level_structures` is what puts it back on
  the board, so its square is the LEVEL's rather than one the draw deals. It is
  the keyword boundary that sees them off: `_cycle_deck` calls
  `_end_structures`, which destroys the TEMPORARY ones when the level is left.
  A structure is a FULL item in the player's hands (user request: "treat
  structures as if the player owns them, with no exceptions. The player should be
  able to discard structures, destroy structures, and sell structures"): `B`
  sells one for half of what its opening would have paid (`Structure.worth`
  prices a door from the reward it hands over — a pack at the size it deals, an
  action at its catalogue price, a chest's cash, a survey stone's squares), a
  Toad juice destroys one and Wasteful discards one (both through
  `_discard_item`), Death sells one at 1.5x/6x, Recycling sends one back to the
  level, and a +buff card can be grafted onto one (`Action.ANY_TARGET` and
  `is_action_target` take any of the player's items, a door included). Every one
  of those doors SPENDS the structure for the level visit (see
  `_consume_structure`), so the next layout pass cannot deal it back. The draw is
  `Game.hand_size` items
  (`Game.draw_deck_hand`, remembered in `deck_drawn`), and that is the number the
  DECK button reports — the role blocks and whatever the run bought or was
  granted stand on the board without being drawn. `hand_size` is
  `HAND_SIZE` (6) plus the items Foresight has won (see below) plus the Dealer
  card's own extra item, so a player who has used it deals a wider hand every
  run. The four TOOLS are dealt like
  anything else (user request: "shovel, flashlight, screwdriver, hammer all count
  as items, meaning they are part of the condition that only 4 items can be
  drawn"), and a brand-new game draws its opening hand at once (a new game owns
  four items, so that is what its first draw deals). **The hand is
  always `min(hand_size, the deck)` items, with START and FINISH beside them
  and never among them** (user request: "make sure the player always draws 4
  items, besides the start and finish" — six a run now, see `HAND_SIZE`):
  `Game._return_hand_to_deck` hands the WHOLE hand back — everything but the role
  blocks and the tokens — and `_reset_board_to_start` (a brand-new game) and the
  Horseshoe's mid-run discard use it, so a new game's opening hand is a real DRAW
  rather than whatever happened to be standing on the board. `_return_hand_cards_to_deck`
  is the ROLL boundary's half of it: it takes only the hand's non-blocks, so the
  build — and the BlockItems the placed blocks stand for — keeps its squares from
  roll to roll.
  **A brand-new save opens with its START and FINISH blocks built** (user report:
  "when I first create a new save and try to press t to start a roll, nothing
  happens"). They used to arrive as two loose BlockItems waiting to be placed, so
  until the player worked out that a marble needs a Start block, T found nothing
  to release from — and `reset_run` refused in silence. `Game._stand_role_blocks`
  now seats both (`_role_block_cells`; "free" excludes every block and every item,
  the level's structures included), then builds each with the same door a player's
  placement uses. **Where the Start goes is the LEVEL's decision, not the
  layout's** (user request: "In endless mode, make the board start with a 5x5 grid
  of unlocked board units, and make the start block start in the center of this
  square. In adventure, make the start block be fixed in a different part of the
  level map for each level"): an endless save opens a 5x5 patch
  (`ENDLESS_BOARD_START`) centred on the board's centre square and stands the
  Start block ON that centre square, while an adventure level names an ANCHOR
  (`Level.start_offset`, one of eight corners/edges/middles taken by the level
  number) and `Game._level_start_cell` snaps it to the nearest square of the
  level's own map — and `_fix_start_block` moves a standing Start block there when
  a NEW level is laid out, so advancing begins the run somewhere else. An R and a
  load re-lay the SAME level and leave it exactly where it stands. The
  Finish takes the free square FARTHEST from the Start, so the opening course is
  always two ends of the level rather than two blocks side by side.
  It is a BRAND-NEW GAME's only: a save restores the board it holds, so a Start
  block the player took up does not come back on load — and a T that still finds
  no Start block now says so ("A run needs a Start block — select the Start Block
  item, place it on the board, then press T") instead of doing nothing.
* **An unplayable card only acts while it is ON THE BOARD.** User request:
  "make the effects of unplayable cards only apply when they are on the board."
  A whole card and a passive item both read `unplayable`: they are never played,
  they pay on their own — and what lets them pay is being one of the hand's
  items, lying on a board square, rather than waiting in the deck. One predicate
  answers for all of it: `Game._card_live(card)` is "on the board AND not cut by
  the Card-cutter trial", and every effect site reads it — `_has_card`,
  `_card_count`, `card_magnitude`, `_card_activations` and the card loops in
  `cards.py` (`_card_live` there, Blueprint's copied neighbour included), plus
  the same board test in `_apply_passive_items` (a passive in the deck pays
  nothing) and `_buff_carriers` (a graft is its item's effect, so a graft on a
  decked card pays nothing either). Ownership is untouched: a card in the deck
  is still the player's (`_owns_card`, the duplicate rules and the deck overlay
  all read it), it just does not pay. A card is PERSISTENT (user request: "make
  all cards with the unplayable keyword also have the persistent keyword"), so
  the ROLL boundary leaves it standing on the square the hand dealt it — a card
  the draw has dealt is in play for the rest of the level, not just for that one
  roll — while the LEVEL boundary still sweeps it into the deck with the rest of
  the hand (see `_return_hand_cards_to_deck` / `_cycle_deck`). The one card that
  shapes the DRAW (the Dealer's extra item) is
  read while the hand being replaced is still on the board — `_cycle_deck` and
  `_cycle_hand_between_rolls` take `Game.hand_size` before sweeping the hand into
  the deck and hand it to `draw_deck_hand(size)`, so a Dealer the hand holds
  widens the hand that replaces it instead of widening nothing.
* **An xMult a card gives applies at the END of the run.** User request: "make all
  unplayable cards that give xmult apply their xmult at the end of the run." Every
  unplayable card's xMult goes through the one door a card's xMult always had —
  `Game._apply_xmult`, whose product `_flush_run_xmult` multiplies into the score
  once, when the level settles — so the whole factor is computed on the score
  the run ACTUALLY built instead of on the base mult the run starts with. All
  five measured xMult cards are END phase (`Card.NAMED`: Skater, Island,
  Fountain — and now Stencil and Connoisseur, which used to measure at "start"),
  and the two xMult an unplayable card grows for itself are paid at the end of
  the level rather than multiplied on the spot: **Tesseract**'s saved reroll
  factor (`cards._apply_tesseract_bonus`, called from
  `cards.apply_cards_on_finish`, its line reading "applied at the end of each
  level") and the legacy Wrecking Ball xMult key
  (`cards._apply_wrecking_bonus`). A card's line, its
  sidebar "Now" row (`game_describe._card_payoff_row`, which reads the phase) and
  the particle the payoff pops all follow the card's own phase, so none of them
  can promise a timing the payoff does not keep.
* **A level is what Y ends; a roll is one marble.** User request: "Define a
  'level' to be separated by when the player presses y. There is one trial per
  level, for example. Define a 'roll' to be separated by each marble rolled. When
  a new, different marble is rolled, that counts as a separation between a
  previous roll and a new one." The words were already the game's (a `run` IS a
  level), so what changed is what RESETS where: a level's FIRST roll lays the
  level out and hands back everything a level owns — its trial, its layout, the
  per-level counters and every standing block's triggers (`Game.reset_run`,
  reached from `start_roll`) — and a ROLL boundary resets none of it (user
  request: "do not reset blocks each ROLL"). `_continue_run` and
  `_begin_endless_play` clear `run_started` as they advance, so the next level's
  first T really is a first roll; without that the second level onwards skipped
  `reset_run` entirely and played on the last level's banked score.
* **The ENERGY bar is the one thing both boundaries set.** User request: "When
  the roll or level changes, set the player's current energy to its 'max energy',
  which starts at 3 in the game. The player can have a higher current energy than
  their max energy." `Game._refill_energy` SETS the bar to `Game.max_energy` (so
  a build phase's leftovers do not carry over) at the roll boundary
  (`Game._end_roll`, right before Packed's bank is paid) and at the level
  boundary (`Game._continue_run`, and `reset_run` when a run is laid out), which
  is why a whole bar is what every build phase is planned with. Energy ABOVE the
  max is legal and is never clipped — by the refill, or by a save — because what
  grants energy is applied on top of the refill (user request: "items that give
  the player extra energy (such as the Packed scorer) should be applied after
  the player's current energy is set to its max energy").
* **A save plays one of five DIFFICULTIES, and difficulty 5 plays TWO trials a
  level.** User request: "add a difficulty, difficulty 5, which has 2 trials per
  level. For their backgrounds, combine the background of each one such that the
  tile's background color is the average of the two trials, and each trial's
  shapes are included in the new background so that the player can see each of
  the individual shapes and be able to tell which trials the new background tile
  originated from." `components.Difficulty` holds the ladder the new-save screen's
  picker lists (`Game.difficulty_button_rect`): `TRIALS_PER_ROUND` says how many
  of a round's LAST runs play a trial (1 on levels 1-2, 2 on level 3, all three on
  levels 4-5), `TRIALS_PER_RUN` how many trials a run plays AT ONCE (2 on level 5,
  one everywhere else) and `SCORE_GROWTH` how fast the required score climbs (1.6x
  on level 1, doubling after). `Game._choose_trial` sets `current_trial` and, on a
  difficulty-5 run, `second_trial` as well — drawn by rarity beside the first and
  never the same trial twice — and `Game.active_trials` is the pair every rule
  reads: `Game._has_trial` answers for either of them, `_roll_trial_decision`
  decides one set of picks per trial (the second under the decision's `second`
  key, which the save carries too) and `_apply_trial` applies them one after the
  other. A run playing two trials wears ONE merged tile (`Game.tile_source` hands
  back the pair): its field is the average of the two colours
  (`TileArt.base_color`) and both trials' shapes are drawn on it as a 2x2
  checkerboard in that averaged palette (see `ui._build_combined_tile`), so the
  player can tell which two trials the tile came from. The trial box names both,
  each in its own tier's colour (`ui._draw_trial_pair`), and buying a change deals
  a whole new pair while buying the trial away clears both. A brand-new save
  deals its opening run's trials AT the level the new-save screen picked
  (user request: "the first level on difficulty 5 has 1 trial, not 2 so fix
  that"): `start_new_game_in_slot` hands the difficulty to `Game.reset_game`,
  which drew them before the pick was put back and so opened a difficulty-5
  save on one trial (and a difficulty-3 one on a trial where the clean opening
  run belongs).
* **Seeded runs: the new-save screen takes an optional SEED.** User request:
  "implement seeded runs. allow the player to input a seed in the 'new save'
  screen, and leaving it blank gives a random seed." The field
  (`MARBLE_SEED_INPUT_RECT`, drawn by `ui._draw_seed_input`, typed into through
  `InputMixin.handle_events` while `marble_selecting`) stores `Game.seed_text`;
  pressing START calls `save_system.start_new_game_in_slot`, which resolves the
  typed text (trimmed, capped at `SEED_MAX_LENGTH`) or generates a random
  numeric seed when blank (`_resolve_seed_text` / `_random_seed_text`), stores
  it on `Game.seed`, and calls `random.seed(seed)` so the whole save's global
  random stream — trials, packs, shops, discoveries — is reproducible. Each run
  derives its `run_seed` deterministically from `seed` plus `run_number`
  (`Game._choose_trial`), and a save carries `seed`, `run_seed`, and the exact
  `rng_state` / `run_rng_state` snapshots so a load continues the same stream.
  Older saves without a seed keep their original random-on-load behaviour.
* **Four trials that act on the LEVEL and its prices.** User request: "Make the
  'dead zone' trial do the following: double gravity's strength for the rows of
  the board below the start block. make the 'all finishes' trial convert a random
  1/4 of locked board squares on the frontier into finish blocks that have the
  'immobile' keyword, are not sellable or destroyable, and are converted back to
  locked board squares after the level. make the 'slim pickings' trial cause the
  game to give the player 1 less structure on that level. Make sure the
  'inflation' trial increases shop prices."
  * **Vertigo** pulls the marble in the direction the run rolled for
    `GRAVITY_CHANGE_SECONDS` — one second — and no longer for the whole roll
    (user request: "make the gravity effect and vertigo trial only their
    changes to gravity for 1 second"): `_release_start_marble` arms the
    marble's gravity change (`gravity_dir_override` + `gravity_timer`, the
    same window a GRAVITY block grants) and `physics.update` lets it run out,
    after which the marble falls straight down again.
  * **Dead zone** doubles gravity in the rows BELOW the Start block:
    `_release_start_marble` writes the block's own bottom edge onto the marble as
    `Marble.dead_zone_row`, and `physics.update` multiplies the gravity force by
    2 from that line down (the old rule was the bottom third of the box, tripled).
    A level that fixes its Start elsewhere therefore moves its own dead zone.
  * **All finishes** stands FINISH blocks on a random quarter of the board's
    locked FRONTIER — the only locked ring a marble can reach (see
    `Game._locked_adjacent_cells`). `Game._place_trial_finishes` reads its squares
    from the run's trial decision (`finish_cells`, so a replay, a restart and a
    load put the same goals back, and the save carries them), clears whatever the
    last application stood, and skips a square the player has since bought. Each
    block is a `Scorer.FINISH` block flagged `trial_finish` and `is_level_prop`,
    so it ends a roll exactly as the player's own Finish does, wears `immobile`
    (see `Keyword.immobile`) and is refused by every door that moves, sells or
    destroys. It is NOT counted as one of the player's role blocks
    (`Game._role_blocks_owned`), so the trial cannot make their real Finish look
    sellable, and it is never `unique`. The wall cache skips those squares so the
    block the player sees is the surface the marble meets
    (`Game._board_wall_blocks`), and unlocking one takes its block away — the
    square becomes ordinary floor. "Converted back after the level" is
    `Game._clear_trial_finishes`, run by every layout pass and by any trial
    change: the squares were never unlocked, so removing the blocks puts the wall
    back. The marble no longer finishes on the box's border, so the
    `finish_on_border` flag and the gold frame the trial used to paint are gone.
  * **Slim pickings** takes one structure off the level: the plan is cut by one
    as it is laid out, and a trial bought mid-level bites the board on screen
    (see the structures bullet above). The cut falls on an entry the level has
    NOT already dealt, so a structure standing on the board is never the one it
    takes away — laying the level out again (which a save and load does) used to
    drop the structure standing on the cut entry, losing one the player could
    see (`tests/test_trials.py`).
  * **Inflation** marks up EVERY cash price the game charges, through the one
    `_inflated` door reading `_inflation_factor` (which now asks `active_trial`,
    so a game with trials switched off never pays for an id it is not playing):
    counter offers (`_buy_price`), a pack's size step, an action's upgrade, a
    reroll, a disassembly, a door's opening (`Game._structure_cost`) and a Board
    Unit (`Game._board_unit_price`). Its description says so: "Every price is 50%
    higher: offers, upgrades, openings."
* **A change to a marble's GRAVITY lasts one second.** User request: "make the
  gravity effect and vertigo trial only their changes to gravity for 1
  second". Both go through one window, `GRAVITY_CHANGE_SECONDS` (1.0, typed in
  `components` so the Gravity effect's own line can state it):
  * **the Gravity effect** — touching a GRAVITY block points the marble's
    gravity the way the arrow faces and arms `marble.gravity_timer`
    (`PhysicsEngine.update`); the marble keeps that direction after it leaves
    the block, as it always did, and falls straight down again when the second
    is up (the timer counts down in `PhysicsEngine.update`, which clears
    `Marble.gravity_dir_override`). Its line reads "Redirects gravity to the
    direction of its arrow for 1 second."
  * **the Vertigo trial** — `_release_start_marble` arms the same override and
    timer with the direction the run rolled (`trial_gravity_dir`), so the pull
    is one second per marble rather than the whole roll. Its line reads
    "Gravity pulls in a random direction for 1 second."
  `Marble.base_gravity_dir` is gone: there is one place a change lives, the
  override plus its timer, whether a trial or a block gave it.
* **A block from a block pack carries 60% as many effects.** User request:
  "make blocks from block packs have 60% as many effects on average".
  `rolling.random_effect_count` reads two chances from `components`:
  `RANDOM_BLOCK_PLAIN_CHANCE` (0.25 — a quarter of blocks are plain walls, as
  before) and `RANDOM_BLOCK_EXTRA_EFFECT_CHANCE` (1/6 — each further effect is
  rolled at that), which averages `AVERAGE_BLOCK_EFFECTS` = 0.9 instead of
  1.5: mostly one effect, rarely two, a Legendary multi-effect block much
  rarer. The average is also what a block pack is priced on (see
  `pack_base_price(Pack.BLOCK)`), so a block pack got cheaper with it.
* **Phantom starts the marble phased, and the phase window is 0.3 seconds.**
  User requests: "make the 'phantom' trial give the marble the phase effect for
  0.2 seconds" and then "Make the 'phantom' trial give 0.3 seconds of phase, and
  make the 'phase' scorer give the same amount." The length lives in ONE place,
  `components.MAGNITUDES.EFFECTS[Effect.PHASE]` (0.3), because
  `config.PHASE_DURATION` — what a phase block's average grants — and
  `config.PHANTOM_PHASE_SECONDS` both read it, so the block and the trial can
  never drift apart. Eighteen frames of `DT` either way: `_release_start_marble`
  gives every marble the run releases `marble.phase_timer =
  PHANTOM_PHASE_SECONDS`, so it passes through every block for that window and is
  solid again after it. The trial's own rule says so: "The marble starts phasing
  for the first 0.3 seconds of the run." A phase BLOCK rolls its own magnitude
  around that average and its description states the number it rolled.
* **The card area holds ANY NUMBER of cards — and so does the action area.**
  User requests: "make the player able to have any number of cards. after using 2
  of the 'inaction' card, make the player gain 1 max energy. after using the card
  'foresight', make the player draw 1 extra item each run" and "make the player
  able to have infinitely many actions".
  `Game.max_cards` and `Game.max_actions` are both `SLOTS_UNLIMITED`, so every
  path that adds a card or an action — a purchase, a pack's pick, a random grant,
  a Brain Loop roll, a Recognition copy, a 1000-handed action — passes the same
  check it always did (`_card_capacity_for` / `max_actions`) and always has room.
  Both kinds lie on board squares (see `Game._on_item_gained`), so the board is
  the only thing that bounds either, and an item the board has no room for waits
  in the stash. Essence's old
  "-1 slot" has nothing left to trade, so the card is just its $50 a run and its
  two Spirit tokens when sold. The one card whose RULE was written against the
  old five-slot area reads `MAX_CARDS` directly rather than the live area:
  `cards.stencil_units` counts its empty slots (a Stencil against an endless area
  would multiply the score by an endless number), and since the player may hold
  any number of cards the POP-UP says so too (user request: "make the player able
  to have unlimited cards. and update the 'stencil' info pop-up to match"):
  Stencil's line reads "for each of the 5 card slots no other card fills, counting
  its own" and its sidebar "Now" row reports "N of 5 card slots free". Cleansweep's
  sweep is its own rule now — it fills the board's empty squares
  (`_action_cleansweep`, see below). Foresight no longer widens the action area (there is no cap
  on it any more — see `Game.max_actions`): each use banks
  `FORESIGHT_EXTRA_DRAWS` in
  `Game.foresight_draws`, which `Game.hand_size` adds to the hand — a v2 use
  hands over two. Inaction banks a use in `Game.inaction_used`, and every
  `INACTION_USES_PER_ENERGY` (2) uses buy `MAGNITUDES.INACTION_ENERGY` (1) point
  on `Game.max_energy`, which is derived, so the bigger budget is simply what
  every roll and every level starts with from then on (a v2 use buys the point
  outright). Both
  gifts are saved (`inaction_used`, `foresight_draws`) and both are permanent for
  the game, exactly like the tokens and cash they sit beside.
* **An action kept from a pack is a card in HAND, not a card used on the spot.**
  User request: "make action packs not need their actions to be used on the
  spot." `Game._receive_pack_item` hands an action from ANY pack — a Random
  pack's, the one pack that may still deal one now the Action Pack is gone —
  through the door a bought one takes (`_adopt_action` + `_discover_action`), so
  it joins the action area and waits for the player: a targeted action is
  clicked and fired with S like any other, a target-free one fires only when S
  says so, and the area holds any number of them (a pick is never refused for
  want of a slot — see `Game.max_actions`).
  The short-lived "packed action" machinery went with the rule it served —
  `Game.pending_pack_action`, `_keep_action_from_pack`, the save field that
  carried an armed action through a load, and the selection guards that stopped
  anything else taking the selection from it.
* **The newest cards reach outside the score: the deck, the energy budget and the
  level.** Each does it through a door the game already had:
  * **Eyeball** (an action, 1 energy) arms a PICK and opens the DECK overlay
    (`Game.arm_deck_pick`): the overlay becomes a picker, every card the action
    could draw wears a yellow frame, and clicking one draws it
    (`Game._draw_deck_card` — the same `_on_item_gained` a run's draw uses). The
    action's magnitude is how many picks it grants, so a golem-folded Eyeball
    takes two. Nothing is spent until a card is actually drawn — a look that is
    backed out of with Esc keeps both the action and its energy — and a run that
    starts drops a stale pick (`reset_run`).
  * **Deep Pockets** (an action, 1 energy) rolls a pack with the shop's own
    roller and hands it over as an item on the board, and pulls down a random
    level structure in exchange: the structure is taken off the level through
    `_consume_structure` with `discover=False`, so its square is marked SPENT
    (it cannot come back there) but the codex does not learn it — a structure is
    revealed by OPENING it, and this one was never opened. Its magnitude is the
    number of packs, and of structures, one use deals with.
  * **Smelly Socks** (a whole card, unplayable) pays `SMELLY_SOCKS_CHIPS` and
    `SMELLY_SOCKS_MULT` at the start of every run — two currencies at once, which
    a measured `Card.NAMED` row cannot express, so it is a fixed payoff read in
    `cards._apply_smelly_socks` (Blueprint copies it; the Card cutter trial stops
    it) — and charges for it: a card drawn into the same hand goes back INTO THE
    DECK (`Game._settle_smelly_socks` -> `_to_deck`), not out of the game (user's
    answer: "the card goes back into the deck and is not destroyed. The player
    could draw it again using cards that draw more cards"), so any draw can deal
    it again on a later run or through an Eyeball.
  * **Nasty Cocktail** (an action, 0 energy) gains
    `MAGNITUDES.COCKTAIL_ENERGY_PER_MODIFIER` — 2 energy, user request: "make the
    'nasty cocktail' card give 2 energy per modifier instead of 1" — for
    every KIND of modifier riding on it (`Modifier.of`: golden, diamond,
    forgotten, temporary, token, retriggerable, v2, flipped, disabled, reusable,
    exhaust, discount, the two buff payoffs, and the four verbs a card has
    LEARNED — see the Multicard and the +BUFF cards) — so a plain one gives
    nothing and is refused (and kept), while an upgraded (v2) or golem-gilded one
    is a real drink. The number is the card's own MAGNITUDE, so a golem-folded
    cocktail (twice the amount) pays 4 a modifier and the description follows.
  * **Reroll** (an action, 0 energy) is what a reroll IS now: the card is aimed
    at a STRUCTURE (`Action.STRUCTURE_TARGET`, the one kind an action may be
    pointed at besides blocks/cards), turns it into another random structure
    where it stands, discards itself through the ordinary discard door and draws
    a card into the square it gave up (`Game._action_reroll`). Its magnitude is
    the cards it draws, so a golem-folded one draws two. Used with NOTHING
    selected it instead refreshes whatever the player has open — the SHOP
    structure's counter, an open pack, or both — for free, no cash and no draw
    (`Game._refresh_what_is_open`; user request: "make the item 'reroll' also
    able to be used to refresh the shop and packs for free, but destroy the
    item"), and with nothing open at all it is refused and kept. Either use
    spends it, unless it is REUSABLE.
  * **Dynamite** (an action, 2 energy) is the one card pointed at the BOARD
    itself. With nothing selected it blows open `MAGNITUDES.DYNAMITE_SQUARES`
    (10) random squares on the locked frontier — no unit click needed, which is
    why it is one of the items that states squares — and with a single structure
    selected it digs or reveals it (`Game._action_dynamite`), the reward taking
    the structure's square exactly as a tool's would, and the card being
    discarded through the same door. It is the first OPTIONAL_TARGET action:
    `Action.optional_target` makes `_apply_action` accept zero targets or one
    (two is refused), and a pack that deals it leaves it owned and unspent like
    any other action (`Game._adopt_action`), so it is never fired blind; its
    targets badge reads "0-1" (`Ability.NEEDS` via `ui.info_target_count`). A
    golem and a structure that answers neither dig nor reveal (a mirror) are
    refused and keep the card and the energy.
  * **Horseshoe** (an action, 1 energy) is the deck's own card (user request:
    "add a card: 'horseshoe' (discard all items on the board that you own, draw
    the same number plus 3 new items. costs 1 energy)"). It throws the HAND back
    and deals a bigger one: everything the player owns on the board goes back
    into the DECK, and the card then draws that many items plus
    `MAGNITUDES.HORSESHOE_EXTRA_DRAWS` (3) — a mulligan with a bonus, never a
    sacrifice, because a discard in this game puts an item back in the deck (the
    answer Smelly Socks' discard gave is the rule for all of them). The sweep is
    `Game._sweep_board_into_deck`, the very rule the LEVEL boundary uses
    (`Game._cycle_deck`), so the two cannot drift: placed blocks come off the
    board with their items, the START and FINISH blocks stay where the player put
    them and a Spirit token stays for its run (see `_stays_out_of_the_deck`), and
    the level's own props and enemies are not the player's to throw away. The
    card sits out its own sweep, so a REUSABLE Horseshoe is used rather than
    thrown, and it stops drawing when the deck runs out.
  * **Recycling** (an action, 0 energy) is the same idea aimed at ONE item (user
    request: "add a card, 'recycling' (discard selected item, draw 2 items for 0
    energy)"). It is the first action pointed at any of the player's items —
    `Action.ANY_TARGET` widens `Game.is_action_target` for it alone, so a tool, a
    passive, a shape or a whole card can all be recycled, while an action still
    never can — and the target goes back into the DECK (`Game._to_deck`, the same
    "a discard is not a destruction" rule the Horseshoe follows) before the card
    draws `MAGNITUDES.RECYCLING_DRAWS` (2) out of that deck
    (`Game._action_recycling`). The first draw takes the square the recycled item
    gave up, so the board does not shuffle; the recycled item is a deck item
    again, so a draw may deal it straight back. A placed BLOCK is recycled as the
    item it was built from (it comes off the board first), and the level's own
    props and enemies and an unbought offer are refused, as is an empty deck. A
    STRUCTURE is recycled too (user request: "treat structures as if the player
    owns them, with no exceptions"): a door's square is the LEVEL's rather than
    the deck's, so it is spent for the level visit instead of dealt back, and the
    message says it went "back to the level".
  * **Jug of Infinite Liquids** (an action, 1 energy, 2 uses) is the same sweep
    at twice the rate, and the first card with the **EXHAUST** keyword (user
    request: "add a card, 'Jug of Infinite Liquids' (legendary): 'Discard all
    items on the board, including blocks. Draw items equal to twice the number of
    items discarded.' (Exhaust 2, 0 targets, 1 energy)... The keyword 'exhaust
    [number]' means that after it is used [number] amount of times, this card
    cannot be redrawn or used again"). It pours the whole board back through
    `Game._sweep_board_into_deck` — the Horseshoe's rule, placed blocks coming
    off with their items and the START/FINISH blocks, tokens, props and enemies
    staying — and then draws `MAGNITUDES.JUG_DRAWS_PER_DISCARD` (2) for each item
    it poured, stopping when the deck runs out (`Game._action_jug_of_infinite_liquids`);
    it is refused, keeping the card and its use, when the board and the deck are
    both empty. Its magnitude IS that draws-per-discard number, so its v2 draws
    four for each one.
    Exhaust is a number of PROTECTED uses, not a destruction: `Action.EXHAUST`
    is the one table that gives an item a number of uses, a fresh `ActionItem`
    starts with that many stacks of `Modifier.EXHAUST`, `Keyword.exhaust_left`
    reads what is left from those stacks, and `Keyword.tokens` prints it
    ("exhaust 2", then "exhaust 1"), so the chip, the sidebar and the save all
    read one number. `Game._spend_exhaust_use` spends one use per activation, and
    `Keyword.survives` asks the keyword first: a card with protected uses left is
    kept, while the NEXT use after those run out discards it back into the deck
    (user request: "exhaust 1 means that that item can be used once and not
    discarded, but if it is used again after that, then it will be discarded").
    That discard counts for the Trash Can, and even a REUSABLE Jug is discarded
    on the use after its protected uses. The exhausted card stays owned and in the
    deck, so a later draw can deal it again.
  * **Multicard** (an action, 1 energy, 1 target — reusable out of the box) is the
    deck's own engine and the first card that EATS keywords (user request: "add a
    card, 'Multicard' (epic): 'discard selected card, draw 1 card, gain 1 energy.
    1/3 chance to gain "break", "fix", "reveal", or "dig" when used if target card
    contains that keyword.' (1 target, costs 1 energy. reusable)", and then "when
    multitool gains a keyword from a card with break, fix, reveal, dig, remove
    that keyword from the card that multitool copied from"). It is the one card
    aimed at EITHER a card or a structure (`Action.EITHER_TARGET`, which
    `Game.is_action_target` asks before either other table), and which one the
    player points it at decides which half of `Game._action_multicard` runs:
    * a CARD is cycled: it goes back into the DECK (the Recycling's rule — a
      discard is not a destruction), `MAGNITUDES.MULTICARD_DRAWS` (1) comes out of
      that same deck, and the use hands back the energy it charged
      (`MAGNITUDES.MULTICARD_ENERGY`), so the card is a 1-energy loop that costs
      the run nothing but the energy it returns;
    * every verb the eaten card carried is then rolled for at 1 in
      `MAGNITUDES.MULTICARD_VERB_CHANCE` (3). Won, the card LEARNS the verb and
      the card it learned it from LOSES it (`Game._take_verb`): a tool's verbs
      live on the ITEM (`items.ToolItem.verbs`) and that is what its opening, its
      word line and its ability all read (`Game._tool_verbs` / `Verb.of` /
      `Tool.keywords`), so the theft is real — a brick that lost "break" digs but
      no longer breaks, and one left with no verb reads "unplayable" and cannot be
      used at all, like the dirt it has become. The stolen verbs ride through a
      save with the tool (see `_serialize_item_fields`);
    * a STRUCTURE is opened with the first verb the card has LEARNED that the door
      answers (`Game._multicard_opens`), exactly as the Stormcloud opens one and
      with nothing torn down; a card that has learned none yet is refused and KEPT.
    The verbs are stored as MODIFIERS, one kind per verb (`Modifier.VERB_DIG` …
    `Modifier.VERB_BREAK`, read back by `Modifier.verbs`), so a learned verb
    prints as its keyword on the tile ("dig, break, reusable"), saves with every
    other modifier, and a card can only ever learn each one once. It is
    a one-version card (it carries no magnitude, so `Action.can_upgrade` is False
    and no UPGRADE tile is shown), and `Action.REUSABLE` is the table that seeds
    its REUSABLE modifier, so a use leaves it in hand (see `Keyword.survives`).
  * **Lightning in a Bottle** (an action, 3 energy, one structure) is the storm
    with a payout (user request: "add a card, 'lightning in a bottle': (gain 4
    energy, draw cards equal to the amount of energy this card gives you. break,
    dig. 1 target, 3 energy). Epic. Comment: 'Makes your hair stand up when you
    hold it.'"). It opens the structure it is aimed at with the first of its two
    verbs the door answers (`Action.OPENS` = break, dig — so a pit is dug and a
    mirror broken, and a shrine that wants FIX is refused), the reward replacing
    the structure on its square exactly as every opening's does, and nothing else
    comes down. Then it empties: the run gains `MAGNITUDES.LIGHTNING_ENERGY` (4)
    and draws `MAGNITUDES.LIGHTNING_ENERGY` cards, because the card's own wording
    ties the two together ("draw cards equal to the amount of energy this card
    gives you") — one number, read twice, so a golem-folded or upgraded one gives
    (and draws) 8. It charges 3 to use, so a use leaves the run one energy up and
    four cards ahead; the deck running out simply deals fewer, and the message
    says so (see `Game._action_lightning_in_a_bottle`).
  * **DeepSeek** (an action, 0 energy, one card) makes a card CHEAPER for good
    (user request: "add a card, 'DeepSeek': 'make target card cost 1 less energy
    (1 target, 0 energy). Uncommon. Comment: 'Gives Sam Altman a run for his
    money.'"). It is aimed at one of the player's ACTIONS or TOOLS
    (`Action.USED_TARGET`, exactly as the Lacquer is) and pours
    `Modifier.DISCOUNT` onto it — `MAGNITUDES.DEEPSEEK_DISCOUNT` (1) stack a use,
    so a card can be made free but never cheaper than free. ONE place meets a
    catalogue price with that discount (`components.item_energy_cost`), and the
    info box's energy badge (`ui.info_energy_cost`), the "out of energy" refusal
    (`Game._apply_action`) and the tool spend (`ToolItem.energy` ->
    `_tool_energy_cost` / `_spend_tool_energy`) all read it, so a discounted card
    cannot be priced one way and charged another. The keyword fate does NOT read
    the discount (user request: "when deepseek makes an item cost 0 energy, don't
    give the 'consume' keyword to it"): `Tool.states_fate` / `Action.states_fate`
    follow the catalogue price, so a DeepSeek-discounted card does not gain
    "consume". It still loses any `reusable` it was wearing, because a free item
    can never be reusable (see below).
    **One copy may only do it once to a given card**: user request, "a single
    DeepSeek card can only be used once on the same target card, but multiple
    copies of this card can be used on the same target card. For example, you
    can't make a card cost 3 less energy than normal using just 1 DeepSeek card,
    but with 3 you can." So the card remembers the ids of the cards it has
    already cheapened (`Game._deepseek_taught`, read by `components.item_uid` —
    the first place the game needs to tell two copies of one kind apart), and a
    second use is refused and KEPT. The ids ride through a save with the item, a
    duplicated DeepSeek starts with none (see `items.owned_copy`), and a card
    that already costs nothing is refused rather than wasted.
  * **The nine "+BUFF" cards** (an action each, 0 energy, one target — +Chips,
    +Mult, +Break, +Fix, +Dig, +Reveal, and the three that finish the family,
    +xMult, +Reroll and +Cash) are one FAMILY: each pours a permanent gift onto a
    single item the player owns (user request: "add a bunch of new cards that
    cost 0 energy and require 1 target, which gives the target certain buffs. Ex
    '+mult': gives target block or card 'run start -> +4 mult'. '+chips': gives
    target block or card 'run start -> +30 chips'. Add one buff for each keyword
    break, fix, dig, reveal."). A buff is a MODIFIER, so it saves with the item
    and shows in its box (`Action.BUFFS` is the one table saying which card pours
    which):
    * **+Chips** and **+Mult** graft a START-OF-RUN payoff (`Modifier.BUFF_CHIPS`
      / `BUFF_MULT`, `MAGNITUDES.BUFF_CHIPS` = 30 and `BUFF_MULT` = 4 a stack).
      Any item can carry one — a block in the deck, a whole card, a tool — and it
      pays at the same moment a passive item's payoff does
      (`Game._apply_item_buffs`, called from `reset_run` beside
      `_apply_passive_items`). A block that is STANDING on the board is a block
      built FROM its item, so a graft is written on both (`Game._add_item_modifier`,
      the same "one existence" rule a golem's tier follows in `_set_quality`) and
      paid once: the ITEM is what pays, and a block pays for itself only when no
      owned item stands behind it (`Game._buff_carriers`, which is what a Mime's
      copy is). User report: "the action '+mult' don't work. I tried using it on a
      pipe splitter +mult block and it had no effect of that block when used on
      it" — the graft was landing on the block alone, so the payoff, which walks
      the items the player owns, never saw it;
    * **+Break**, **+Fix**, **+Dig** and **+Reveal** teach a VERB, and a taught
      verb is a real one: `Verb.of` reads an item's own verbs PLUS the ones its
      modifiers hold, `Ability.of` gives any verb-carrying item the OPEN ability,
      `Keyword.of` prints the word on the tile, and `Game._apply_tool` opens the
      door with it — a BLOCK included (user request: "a real verb on ANY item,
      blocks included: a buffed block also becomes aimable at structures and
      opens them"). A block that opens a door STAYS where it stands, since only
      a tool is spent by its opening (`Game._is_player_opener` tells the player's
      own things from the level's), and `Game._open_with_verb` is the shared door
      for ANY card that carries a verb — the Multicard's stolen one included,
      which is why `Action.EITHER_TARGET` is gone: a card that carries a verb is
      simply aimed at a structure as well as at whatever its own use takes, and
      its targets badge reads "0-1" when its own use needs none. A whole card and
      a passive item are refused a verb — they are never played, so they have
      nothing to open a door with — and the family's magnitude is the STACKS it
      pours, so a golem-folded or upgraded card pours two.
    * **+xMult**, **+Reroll** and **+Cash** FINISH the family (user request:
      "finish the payoff family. These are +xMult, +reroll, and +cash"), one per
      unit a run can pay in, and each pays where its unit BELONGS rather than all
      of them at run start: an **+xMult** graft (`Modifier.BUFF_XMULT`,
      `MAGNITUDES.BUFF_XMULT` = 0.25 a stack) BANKS ×1.25 a stack at the start of
      every run, through `Game._apply_xmult`, so it lands with every other start
      multiplier when the run settles — and two grafts on two items compound like
      two xMult cards (1.25 × 1.25) while two stacks on one item read as one ×1.5
      graft; an **+Reroll** graft (`BUFF_REROLL`, one card a stack) really deals
      the Reroll card at the start of every run through `Game._spawn_reroll_cards`
      — run-granted like a Fresh hit's, so a roll reset takes it back — which is what
      feeds The One Die, the Compulsive Gambler and the Tesseract; and a
      **+Cash** graft (`BUFF_CASH`, $20 a stack — user request: "make the +cash
      action and modifier give the chosen item 20 cash instead of 2") pays at the
      END of every run, in
      `Game._award_cash`, because a run's money is counted when the run settles
      (it has its own `+Cash buffs` row in the cash breakdown, inside the run's
      award). One sentence describes any of them —
      `components.buff_payoff_text` — so the card's line, the tile's box and the
      message a use prints cannot disagree. They are priced into the bands their
      rarity wants (`Rarity.BANDS`): +Cash is Unusual, +Reroll Rare, and the
      permanent slice of the multiplier Epic.
  * **Stormcloud** (an action, 1 energy) is the one ACTION with a tool's reach
    (user request: "add a card, 'stormcloud' (break, fix, dig, or reveal, and
    destroy 1 random structure. costs 1 energy)"). It is aimed at a structure
    (`Action.STRUCTURE_TARGET`, like the Reroll and the Dynamite) and uses the
    first of its four verbs that structure answers, so any door but the golem
    opens — the golem is refused because it wants a tool and two of the player's
    items, not weather. The reward replaces the structure on its square, exactly
    as a tool's opening does, and then the storm brings down
    `MAGNITUDES.STORMCLOUD_DESTROYS` (1) random structure still standing, through
    `_consume_structure(discover=False)` like Deep Pockets — a structure is
    revealed by OPENING it, so a wrecked one teaches nothing. The one just
    opened is already off the board, so a card can never open and destroy the
    same door; with nothing else standing the opening still happens and says so.
    Its **v2 gives up the wreckage**: it opens the door it was aimed at and tears
    nothing else down, whatever number it is holding (user request: "for the v2
    upgrade of the action 'stormcloud', make it instead not destroy a structure
    when used"). That is the one v2 that is a different RULE rather than a bigger
    number, so `Action.upgraded_amount` leaves `STORMCLOUD_DESTROYS` alone,
    `Action.states_magnitude` drops the info box's Magnitude row at v2 (there is
    no number left to read out) and the handler reads the version rather than the
    magnitude — while `V2_DESCRIPTIONS` states the new line, templated with the
    energy it costs so that figure is still typed once.
  * **Modifier Pack and Reliquary** are gone (user request: "remove modifier
    pack and reliquary. convert golden, diamond, negative, version 2, reusable,
    token into tools and comment out all other modifier items. update the
    collection accordingly"). The six kept modifiers are Tool items now
    (`Tool.GOLDEN`, `Tool.DIAMOND`, `Tool.NEGATIVE`, `Tool.VERSION_2`,
    `Tool.REUSABLE`, `Tool.TOKEN`) and pour themselves onto one of your own
    items through `Ability.MODIFY` / `Game._apply_modifier_tool`. All other
    modifier items are commented out; the modifier STATES stay because cards,
    trials and the tools still write them, but the collection has no Modifier
    section. Modifier Pack, Reliquary and their retired numbers 10 and 24 are
    out of every table and level.
  * **Floor plans** (an action, 1 energy) deals the BLOCKS a run is built from
    (user request: "add a new card, 'floor plans' (draw 5 blocks. costs 1
    energy)"). It is the Lantern's narrower cousin: where the Lantern draws any
    item at all, this one draws only what `Game.deck_blocks` names — the
    ready-made blocks waiting in the deck, never the parts, cards, actions or
    tools it also holds — and it draws `MAGNITUDES.FLOOR_PLANS_BLOCKS` (5) of
    them, so a golem-folded one deals ten. The draw goes through the ordinary
    door with its own pool (`Game._draw_one_item(pool=...)`), so every block
    takes an unlocked square of its own and a FORGOTTEN block stays where it is;
    a deck with no block at all refuses the use and keeps the card and the
    energy, and a deck with fewer than five deals what it has.
  * **Toad juice** (an action, 1 energy) is the removal card (user request: "add
    a card, 'toad juice': destroy selected item. costs 1 energy"). Unlike
    Recycling it is a DESTRUCTION: the target — one of the level's structures included — leaves the game
    for good through the destruction door (`Game._discard_item`, the same one
    Wasteful goes through), so a placed block comes off the board and takes the
    item it was built from with it, and a Portal or Key/Lock block takes its
    partner along. A destruction is not a discard and does not count for the
    Trash Can. It is aimed at any of the player's items for the same reason
    Recycling is — `Action.ANY_TARGET` (`Game._action_toad_juice`) — so a tool, a
    passive, a part, a whole card or one of the level's STRUCTURES can all be
    destroyed, while an action still never can (user request: "treat structures
    as if the player owns them, with no exceptions. The player should be able to
    discard structures, destroy structures, and sell structures"). The level's own
    things are refused (a foe is immune to everything
    but a marble, and its props are not the player's), as is any
    Start or Finish block (`_unsellable`), which a run cannot do without; every
    refusal keeps the card and the energy.
  * **Explorer** (a whole card, $32) pays `MAGNITUDES.EXPLORER_MULT` — 0.2
    mult — each time ANY marble enters a board unit no marble has been in yet
    THIS ROLL (user request: "Make the 'explorer' card give +0.2 mult when any
    marble visits a board unit that no marble has been in for that roll, where
    0.2 is a magnitude"). The map of units (`Game.visited_cells`) is the ROLL's:
    `Game._forget_visited_cells` starts it over at every roll boundary — a new
    marble (`start_roll`), an R restart (`reset_roll`) and a fresh level
    (`reset_run`) — and `Game._note_visited_cell` hands the units its frame ADDS
    to `Game._pay_explorer_visits`, so one unit is one payment however long a
    marble sits in it and whichever marble reached it first. The mult lands
    mid-roll with a floating "+0.2" on the unit, not at the run's end, because a
    run's score is the roll's. The card is no longer a measured `Card.NAMED` row
    (it has no start/end phase and no payoff row), while `ui.draw_board` still
    paints the units it has paid for; its magnitude slot ("mult", base
    `MAGNITUDES.EXPLORER_MULT` = 0.2) is what `_pay_explorer_visits` reads, and
    the card's own line is generated from it.
  * **Astronaut** (a whole card, $27) checks every `MAGNITUDES.ASTRONAUT_CHECK_INTERVAL`
    (0.1s): if any marble was pulled by a black hole in that window, it adds its
    `MAGNITUDES.ASTRONAUT_MULT` (2) mult. `Game._check_astronaut` runs each
    frame (`astronaut_timer` / `astronaut_pulled` are per-roll state in
    `ROLL_STATE_FIELDS`), and the payout reads the live copies' `"mult"` slot
    (`Game._pay_astronaut`), so Strength, Golden/Diamond and Negative work on it.
    Astronaut is no longer a measured `Card.NAMED` row.
  * **Showman** (a whole card, $48, Legendary) deals the player their OWN goods:
  `MAGNITUDES.SHOWMAN_CHANCE` (0.1) of shop-counter offers and pack options is
  not rolled at all but replaced with a COPY of a random item the player owns
  (user request: "Make the 'showman' card do the following: 1 in 10 shop or pack
  options are replaced with a random item you own", and later "for showman,
  instead of 1 in 10, make it 0.1 and make 0.1 its magnitude"). That chance is
  the card's magnitude slot ("chance"), read through `Game.card_magnitude`. Both
  rollers ask first —
  `Shop.roll_shelf_offer` for the counter and `Shop._roll_pack_option` for a
  pack's every option (see `Shop._showman_option`) — and a hit goes to
  `Game._showman_copy`, which picks uniformly from the player's PORTABLE goods
  (`Game._showman_pool`: no level furniture, no Spirit token, nothing UNIQUE,
  which has no second copy to own at all) and duplicates it through
  `items.owned_copy`, the game's own "a second copy of this offer" door. The
  copy earns its own item id and takes no board square, so the shelf or the pack
  seats it exactly like any other offer, and a bought or kept copy really is a
  second item. A card the run's trial cut (`_has_card`) swaps nothing, and a
  player who owns nothing the shelf could hold gets the ordinary option.
  **The one-copy rule it used to lift is gone** (user request: "remove the
  one-copy rule"): `Shop.owned_cards` / `Shop.owned_actions` and the three
  duplicate gates in `Game._buy_shop_item` / `_receive_pack_item` are deleted, so
  cards and actions the player already holds are offered and taken like any other
  goods (a Cleansweep still keeps its own cards apart — see
  `Game._draw_random_card_value`).
* **A destroyed item leaves a RANDOM PACK behind, centred on the Start
    block.** User request: "If an item is destroyed (which is different from
    being sold) then create a pack, centered around the start block like drawn
    items and structures." Selling pays cash (`Game._sell_selected_item`) and
    spending does a job, but destroying used to pay nothing at all — so the one
    door that pays for it, `Game._pack_from_destruction`, hands over the pack
    Deep Pockets makes: the shop's own roller picks the TYPE by rarity out of the
    types the game still deals and the SIZE flat (`Pack.DEALABLE`), and the pack
    joins the player's items through the ordinary door, so it is seated in rings
    around the Start block exactly as a drawn item or a dealt structure is
    (`Game._on_item_gained` / `_free_board_cell`). It is paid once per thing
    destroyed, by the three items whose whole purpose is destruction — Toad
    juice, a Wasteful block, and a v1 Stormcloud (one pack per structure it tears
    down; its v2 tears nothing down, so it leaves none). What counts as a
    destroyer is the tables', not the box's (`components.destroys_other_items`,
    `DESTROYING_ACTIONS` / `DESTROYING_EFFECTS`), and every one of them says so
    in its info box: user request: "for all items that can destroy other items,
    add this to their info pop-ups" (see `Game._destroy_rows`, which adds the
    "Destroying" row). The TEMPERS modifier (a spark, and every other item on
    that clock) is the ONE destruction that pays nothing: it destroys its own
    item at the end of the run and leaves no pack in its place (user request:
    "when a temporary item is destroyed because it has the temporary keyword
    (destroyed after the level), don't create a pack in its place") — neither
    the modifier's line nor the `temporary` keyword promises one.
* **A card only wears a version tag if it HAS one.** User request: "only show the
  'v1' UI on a card if that card can be upgraded. otherwise, don't show it." —
  and, again: "some actions have a 'v2' ui that shows that they can be upgraded
  to have more abilities. if they cannot be upgraded, then the ui is lying. if
  so, remove that ui for that action."
  `Action.can_upgrade` is the one answer about the CARD — an upgrade either swaps
  in a stronger `V2_DESCRIPTIONS` entry or DOUBLES the action's `MAGNITUDE` (a
  Horseshoe drawing six; the Stormcloud's v2 is the one entry that is a different
  RULE rather than a bigger number, so `Action.upgraded_amount` leaves its count
  alone) — and it gates the places the version shows: the mini
  card's corner tag (`ui._draw_version_tag`), the info box's Version row, the
  tile/prompt wording (`Game._action_label`, so a one-version card is never
  announced as "Toad juice (v1)"), the UPGRADE button
  (`ui.draw_action_upgrade_button`) and the upgrade itself
  (`Game._upgrade_action`, which refuses and spends nothing).
  `random_action_version(value)` never rolls a v2 for such a card either, and
  `ActionItem` CLAMPS the version to 1 on one-version cards (an old save cannot
  hand out a version that changes nothing, or a gold "v2" frame with nothing
  behind it). The tile asks the narrower question —
  `Game.can_buy_action_upgrade`, the same one the purchase asks: owned, and not
  already v2 — so a v2 card, a single-version card and an action still packed
  and unspent wear no button at all, exactly as a pack at the top of its size
  ladder gets no UPGRADE PACK tile. Toad juice is the card this was written for:
  one energy, one version.
* **Every action's upgrade is priced by that action — the Expansion's v2 is 20x.**
  User request: "make upgrading to the v2 version of the 'expansion' action cost
  20x more." `Game._action_upgrade_cost` is the ONE reader of the price:
  `ACTION_UPGRADE_COST` ($200) times `Action.upgrade_cost_multiplier`, whose table
  (`Action.UPGRADE_COST_MULTIPLIER`) has one row — `EXPANSION: 20`, $4,000, because
  its v2 opens every locked square at once rather than four. The purchase
  (`_upgrade_action`), the tile's colour and price (`ui.draw_action_upgrade_button`),
  the card's own `Version` row and the "already upgraded" note a shelf appends
  (`_v2_shelf_note`, whose windfall is worth that same price — $4,000 for a
  rolled-v2 Expansion) all read it, so no two surfaces can disagree, and Inflation
  still marks the total up once.
* **An upgradable card says what v2 would do, in its box.** User request: "if an
  action has a v2 upgrade, say what that upgraded version does in its info
  pop-up." A v1 card's info box carries an `Upgrade` row —
  `Action.upgrade_text(value, amount)`, which is the v2 description quoted at the
  magnitude the upgrade would leave (a Lantern holding 2 would draw 4; a
  golem-folded one holding 4 would draw 8) — directly under the `Version` row
  that prices it. The card's own line then states only the version in hand:
  the catalogue's terse `(v2: 6x)` teaser is dropped there
  (`components._without_version_clause(..., keep_period=True)`), so the box never
  states the upgrade twice. A v2 card gets no `Upgrade` row (its own line IS the
  v2 text) and a one-version card gets neither. The `(use -> ...)` pair above
  reads the copy's OWN version and magnitude too, so a v2 Death reads "sells a
  chosen block or card for 6x its price" instead of sitting under the v1 rule.
* **Five cards now reach the systems the catalogue never touched** (user
  request: "what cards should I add?"). Each fills a gap that was checked, not
  guessed, and each number lives in `components.MAGNITUDES`:
  * **Bounty** (whole card, $40) is the first card-side word on ENEMIES: every foe
    a marble destroys pays `MAGNITUDES.BOUNTY_CASH` ($12) per copy, through the
    run's own cash ledger in `Game._defeat_enemy`, so a roll reset takes
    it back with the rest of the run's winnings.
  * **Blunt Instrument** (whole card, $44) softens the HALVING rule: a marble's
    blow on a foe still deals `chips x mult`, then the marble loses
    `MAGNITUDES.BLUNT_INSTRUMENT_LOSS` (0.1x of its chips and mult — each is
    multiplied by 0.9) instead of losing half (`Game._damage_enemy`). The share
    is an inverse magnitude (see the magnitude bullet), so Strength or a golden
    fold makes it lose less, and a Blunt Ball holding the card also keeps 0.9x.
  * **Battery** (whole card, $46) is a card that raises the ENERGY budget:
    `Game.max_energy` is DERIVED (base `MAX_ENERGY`, plus
    `MAGNITUDES.BATTERY_ENERGY` per copy, plus every point two Inaction uses buy
    — see below). A save stores only the energy left, and the budget is re-read
    once its cards are back (see `save_system._load_save_data`).
  * **Bulk Order** (whole card, $36) widens PACKS: `Game.pack_keep` adds
    `MAGNITUDES.BULK_ORDER_KEEP` per copy to a pack's `Pack.keep` size, and
    `Game.pack_remaining` is what the pick messages, the hover row and the
    overlay's "left to keep" line all read, so the pack closes after the extra
    pick is spent rather than early.
  * **Lacquer** (an action, 1 energy, $44) is the only card that grants a
    KEYWORD: it pours `Modifier.REUSABLE` onto one of the player's actions or
    tools (`Action.USED_TARGET` — the two kinds whose use spends them), and the
    rules already obey it — `_discard_used_card` keeps a reusable card and
    `_use_up_tool` leaves a reusable tool alone, because `Keyword.of` prints the
    word from that same modifier. It has one version, so it wears no tag.
* **Ten more cards reach the systems the catalogue still had nothing for** (user
  request: "what cards should I add?" → "All ten listed cards"). Every number is
  in `components.MAGNITUDES`, and the two measured ones pay through
  `MAGNITUDES.CARD_RATIOS` like every other measured card:
  * **Prospector** ($40, Rare) — the ball pack a run deals is dealt
    `MAGNITUDES.PROSPECTOR_SIZE_BONUS` rung up its ladder
    (`Game._place_ball_pack` clamps it to `BALL_PACK_MAX_SIZE`), so the run starts
    with a four-option ball pack and reaches the two-pick top a level sooner.
  * **Dealer** ($34, Unusual) — the first card-side item the hand has ever had:
    `Game.hand_size` adds `MAGNITUDES.DEALER_DRAWS`, which the draw, the
    saved-hand restore and the DECK button all already read, so the hand widens
    everywhere at once (Foresight's extra item still stacks on top).
  * **Contractor** ($42, Rare) — one more structure a run. It is one more ENTRY OF
    THE LEVEL'S PLAN (`Game._contractor_spawn`, keyed by a plan index of its own),
    derived from the level's own kinds and squares rather than rolled, so an R, a
    board edit and a load all land it in the same place and nothing about
    it needs saving.
  * **Marble Bag** ($26, Common) — `MAGNITUDES.MARBLE_BAG_COPIES` marbles of the
    rarest type the player owns, handed over in `_begin_level`'s once-per-level
    block next to the ball pack (`Game._deal_marble_bag`), through the column's one
    writer, so a reset cannot mint them.
  * **Attrition** ($36, Unusual, measured — end) — `MAGNITUDES.ATTRITION_MULT` a
    marble for what the run has BURNED, read from `Game.roll_marbles_spent` (the
    one record of the run's spend, so a reset roll's marble is not counted).
  * **Tinkerer** ($28, Common) — the first tool use of a run is free. Both the
    "out of energy" refusal and the spend read `Game._tool_energy_cost`, and the
    single `Game._spend_tool_energy` sets `Game.tinkerer_used`; the flag refills
    with the bar in `reset_run` and rides through a save, so a board edit, an R
    and a load cannot hand the free use back (the same rule the energy bug
    taught).
  * **Wholesaler** ($32, Unusual) — `MAGNITUDES.WHOLESALER_DISCOUNT` off every
    pack size upgrade, item pack or ball pack (`Game._upgrade_price`, applied
    before Inflation).
  * **Shopkeeper** ($46, Epic) — the Shop structure's counter deals
    `MAGNITUDES.SHOPKEEPER_OFFERS` extra offers and its first reroll each run is
    free (a credit in `free_rerolls` counted in `free_rerolls_run_gain`, so the
    next run does not inherit it). The overlay's panel is measured from the
    offers that were DEALT, so a twelve-offer counter grows a third row instead
    of spilling out of a ten-offer panel.
  * **Connoisseur** ($46, Epic, measured — end) — `MAGNITUDES.CONNOISSEUR_XMULT`
    of xMult for each marble RARITY TIER the player holds
    (`cards.marble_rarity_count`: every marble in the column), so a collection that
    covers the ladder multiplies the run without spending a card slot.
  * **Anchor** ($30, Unusual) — enemies cannot move at all: `_update_gondolas`
    returns early and `_update_enemies` never calls `Enemy.step`, so a Drifter
    keeps its lane position and a Coward cannot back away from the marble.
  * **Satoru Gojo** ($56, Legendary — the dearest card in the game) is the one
    card that touches the marble SUPPLY itself (user request: "add a card,
    'Satoru Gojo' (legendary): you can have infinite marbles. Double quantity of
    all marbles obtained." (unplayable), comment "DOMAIN EXPANSION: INFINITE
    MARBLES!!!"). Two questions on the game carry both rules, so no marble door
    can be left out of either: `Game.marble_column_free` answers
    `MARBLE_COLUMN_UNLIMITED` while the card is held (so nothing is withheld and
    a marble pick is never refused — the withholding, the refusal and the
    pack overlay's "loses N" warning all read that one number), and
    `Game.marble_grant_count` multiplies what a door hands over by
    `MAGNITUDES.GOJO_MARBLE_MULTIPLIER` (a marble pack's pick and the Marble
    Bag's copies). The strip stays `MARBLE_COLUMN_CAPACITY` sockets wide — that
    is the top bar's room, not the tray's limit — so its caption counts the whole
    tray and reads "27/inf"; the marbles behind the last visible socket slide up
    as the run spends the ones in front. A Card cutter trial that silences the
    card closes the column again with it (`_has_card`).
* **Compulsive Gambler** ($46, Epic) is the first card that pays on the DRAW
  itself (user request: "add a card, 'Compulsive Gambler' (epic): when this card
  is drawn, create rerolls equal to energy you have. (unplayable)", comment
  "AGAIN! AGAIN! AGAIN!"). It wears its own trigger — `Trigger.DRAWN` /
  `Card.DRAWN` — so its info-box pair reads "(drawn -> …)" instead of the
  "(always -> …)" every other utility card wears, and every draw door (the run's
  hand, a mid-run draw, an Eyeball pick) goes through one hook,
  `Game._settle_drawn_cards`, which also holds Smelly Socks. The count is the
  run's ENERGY budget (`Game.max_energy`, so a Battery raises it) rather than
  `Game.energy`: the hand is dealt between runs, where the finished run's
  leftovers are still in the bar and the next run has not refilled it, so the bar
  is the number a player recognises as "the energy you have". How many cards a
  point of energy buys is its own magnitude
  (`MAGNITUDES.COMPULSIVE_GAMBLER_REROLLS`, 1 — user request: "make compulsive
  gambler give 1 reroll per point of energy you have, where 1 is its magnitude"),
  read per drawn copy. What it deals is run-granted like a Fresh trigger's, so a
  roll reset takes the last draw's cards back instead of dealing a second helping.
* **The One Die** ($47, Epic) answers the rerolls themselves (user request: "add
  a card, 'The One Die' (epic): 'When you gain a reroll, lose two rerolls. When
  you lose a reroll, gain two rerolls if you have 10 rerolls or less. At run
  start, gain +1 mult for each reroll you have.' (unplayable)", comment
  "rerolling dice since 13,800,000,000 BCE."). Its four numbers are the
  `MAGNITUDES.ONE_DIE_*` figures, and each rule hangs on a door every reroll
  already goes through:
  * **gaining** — `Game._adopt_action`, the one method every action joins the
    player through (a reroll mechanic's deal, a pack's pick, a shelf's sale), so
    no gain door can miss it. One DEAL is one gain, however many cards it deals:
    `_spawn_reroll_cards` silences that per-card door while its loop runs and
    reports the whole deal once, so a Fresh block handing over three costs two
    rather than six.
  * **losing** — `Game._discard_item`, the one door an item leaves the player
    for good through (a Reroll card used up, thrown away or folded away). It
    answers after the card is gone, so the `ONE_DIE_REROLL_CAP` question is
    asked of the count the player is left holding. A roll reset taking a run's own
    rerolls back is not a loss (it forgets them without discarding, see
    `_take_back_run_rerolls`), and neither is a sale (`_sell_selected_action`
    trades the card for cash) — otherwise either would mint rerolls.
  * **the die does not answer itself** (`Game._one_die_answers`): its own
    two-card swings go through those same doors, so they are made with
    `one_die_busy` set and both hooks skip them. Without that the rules would
    answer each other for ever (a gain loses two, the loss gains two, and so on)
    and the loss rule would net to nothing at all.
  * **the payoff** — `Game.reroll_card_count` is the one count of "the rerolls
    you have" (the owned Reroll actions, whether they are in hand or waiting in
    the deck), and `cards._apply_one_die` pays `ONE_DIE_MULT_PER_REROLL` mult for
    each of them where every other start-of-run card pays — so a Blueprint
    copies it and a Card cutter trial silences it. Every figure stacks per copy,
    exactly as Joker's or Battery's does: two dice take four back, hand four
    over, and pay twice at the start of a run.
* **Time Machine** ($42, Rare) lets the game-over screen keep one more item for
  the next game in the same save slot (user request: "add a card, 'time
  machine' (rare): keep another item for the next game"). Each copy adds one
  slot to `Game.gameover_keep_limit`, which starts at one.
* **Director's Cut** ($42, Rare, unplayable) teleports every rolling marble to
  the Finish block nearest to it one second after the roll starts (user request:
  "add an unplayable card, 'Director's Cut' (rare): teleports all marbles to the
  nearest finish 1 second after starting the roll, where 1 is its magnitude
  (nonnegative, positive)"). The delay is the card's own `seconds` magnitude
  (`MAGNITUDES.DIRECTORS_CUT_SECONDS`, 1, positive and nonnegative).
  `Game._update_directors_cut` counts the roll's own `directors_cut_timer`
  (reset at roll start, saved and restored with the roll), fires once per roll
  (`directors_cut_fired`), and moves each unfinished marble onto its nearest
  Finish block via `_teleport_marble_to_finish`, appending that block to
  `marble.collisions_this_tick` so the ordinary finish handling ends the roll.
* **|** ($50, Legendary, unplayable) rewrites the total score as `|x| ^ 1.11`
  (user request: "add an unplayable card, '|' (legendary): '|x| ^ |.||'. The
  total score is taken the absolute value of and then raised to the power of
  1.11, where 1.11 is NOT a magnitude."). `Game._compute_total_score` takes the
  absolute value of the finished total and raises it to the plain rule constant
  `config.ABS_CARD_EXPONENT`; it has no `Card.MAGNITUDES` slot, so 1.11 is not a
  magnitude and the card cannot be scaled, rolled or made negative/golden.
* **Every card and every scorer carries a MAGNITUDE.** User request: "Give all
  cards and scorers a magnitude. All quantities of a card/scorer that can be
  changed without affecting the functionality of that item should be converted
  into a magnitude. The item can have multiple numbers that are magnitudes. Make
  the 'strength' and 'cleansing' cards affect these magnitudes. The magnitudes
  of effects should also be affected by strength and cleansing ... I plan to add
  more of these modifier cards that affect item magnitude like this."
  * **What a magnitude is** — a number the item PAYS WITH (+4 mult, a One Die's
    "lose 2", a Battery's point of energy) rather than a rule it obeys (its
    energy cost, its targets, its uses). One record per slot,
    `components.ItemMagnitude` (key, label, base, unit), and one table per kind:
    `Card.MAGNITUDES` (every measured card's RATIO, plus every utility card's
    numbers) and `Action.MAGNITUDES` (every action's own magnitude, and
    Multicard's second one). Every base is read from `MAGNITUDES`, so a number is
    still typed once.
  * **Where the values live** — on the item, in `items.Modifiable._magnitudes`
    (created on first use, exactly like `_modifiers`), with the item's existing
    primary fields serving as two slots of their own: `amount` (a block's
    scorer, an action's magnitude, a passive's payoff) and `effect:<n>` (a
    block's strength for one effect, see `effect_amounts`). So two copies of one
    card can carry different numbers, and a save writes only the slots that
    differ (`save_system._serialize_item`).
  * **One reader, one scaler** — `components.item_magnitude(item, key)` reads a
    slot, `Game.card_magnitude(value, key)` sums the live copies of a card (the
    door every card payoff now reads its numbers through, so a second copy still
    stacks and a Card cutter still silences one), and
    `Game.scale_item_magnitudes(item, factor)` multiplies every slot an item
    declares (whole numbers staying whole: 4 -> 6, 10 -> 15).
  * **Strength is the magnifier** — `Game._magnify_target` is the one body: it
    scales EVERY slot on the target (a card's numbers, a block's scorer AND its
    effect strengths, an action's magnitude, an effect or scorer component's
    own), at x1.5 / x3. (Cleansing — the gentler x1.5 / x2.5 twin — came out of
    the game with the crystal pool that handed it over: user request "remove the
    "crystal pool" structure and the "cleansing" tool".) It accepts a whole CARD
    as a target (`is_action_target` already allowed one), and a target with no
    magnitude at all (a shape, a structure, a card that pays nothing like
    Anchor) is refused by name rather than silently doing nothing. An ACTION is
    still never a target — that is Lacquer's rule alone — even though its number
    is a magnitude like any other.
  * **The box tells the truth** — a slot that still reads its catalogue base
    needs no row (the item's own line states it), while a slot a card has CHANGED
    gets a `Magnitudes` row with its deviation ("Rerolls the loss rule covers
    15 (+5)"). And in ANY item's info box the numbers that ARE its magnitudes are
    UNDERLINED (user request: "in any item's info box, underline that item's
    magnitude number") — `components.magnitude_number_texts` gives the words the
    item's current values are written as (a measured card's ratio is written as
    the payoff it buys, so a Joker underlines its "4"), and
    `ui._draw_description_line` rules a line under each.
  * **Fractions are written as decimals** (user request: "convert all fractions
    (ex factory's 50%) into decimals in their info boxes"): a `"percent"` slot
    prints its stored fraction directly (Factory reads `0.5`), and a `"%"` slot
    (Bouncy's whole percent points) prints `value / 100` (its base 100 reads
    `1`), so every description row and the `Magnitudes` chain states a decimal
    (`0.5`, `0.75`, `0.25`, `0.1`) and no info box uses a percentage.
  * **The first description row states the FINAL magnitude** (user request:
    "for unplayable cards, their first section of their info pop-up that
    contains their full description contains that card's underlined, final
    magnitude after all calculations, instead of the base magnitude"): every
    whole card that declares a magnitude slot has a `Card.TEXT_TEMPLATES`
    sentence, so its `Card - <name>` row is filled from the item's current
    values — rolled, strengthened, folded or negative — and those final words
    are the ones `magnitude_number_texts` underlines.
  * **Covered now** — every block scorer and effect (they always were per-item),
    every action, and every whole card whose numbers live in `MAGNITUDES`
    (the 22 measured cards plus Explorer's `EXPLORER_MULT`, Smelly Socks, Bounty,
    Battery, Bulk Order,
    Prospector, Dealer, Contractor, Marble Bag, Tinkerer, Wholesaler, Shopkeeper,
    Satoru Gojo, Tesseract, Gate, Essence, Conquistador, Inferno, Odyssey,
    The One Die, Mineshaft, Market, Challenger, Doppelganger, Concert, Hoard,
    1000-handed, Compound Interest, Coupon, Factory, Brain Loop, Earthquake,
    Garden, Rigged Casino, Pedestal, Explorer, Showman, Watch, Infinity,
    Procrastination, Compulsive Gambler and Blunt Instrument).
  * **Inverse magnitudes** — Watch (`WATCH_TIME_PENALTY` 0.2), Blunt Instrument
    (`BLUNT_INSTRUMENT_LOSS` 0.1), Infinity (`INFINITY_ANCHOR` 0.75), Factory
    (`FACTORY_FACTOR` 0.5), Challenger (`CHALLENGER_FACTOR` 0.5), Mineshaft
    (`MINESHAFT_PRICE_FACTOR` 0.6) and Recognition's price factor are numbers
    whose SMALLER value is the better card. They are marked `inverse` on their
    `ItemMagnitude` slot, so a magnitude modifier that raises a normal card
    (Strength, a golden/diamond fold) DIVIDES them instead of multiplying them:
    0.2 / 1.5 = 0.1333 for Watch, 0.75 / 1.5 = 0.5 for Infinity (user request:
    "make magnitude modifiers improve the magnitude without making it cross the
    threshold ... 0.75*1.5 = 1.125 which would make it a worse card"). A second
    copy of an inverse card takes the best (smallest) copy's value rather than
    summing them.
  * **The `inverted` and `positive` keywords** (user request: "add a keyword:
    inverted ... add a keyword: positive. this item's magnitude must be
    positive. Watch and infinity also have this keyword. give these keywords to
    all appropriate items"): `Keyword.INVERTED` names an item whose magnitude is
    divided when it would be multiplied, and `Keyword.POSITIVE` names one whose
    magnitude must stay above zero. Every inverse slot is automatically positive
    (`ItemMagnitude.positive`), and Mineshaft's price factor is both. A roll that
    lands on nothing or below is lifted to the smallest value the slot's
    precision can hold (`components.positive_magnitude_floor`), and scaling or
    folding clamps to the same floor, so Watch, Infinity, Blunt Instrument,
    Factory, Challenger, Mineshaft and Recognition can never go non-positive.
  * **The `nonnegative` keyword** (user request: "add a keyword, 'nonnegative':
    when it is negative, its magnitude is multiplied by 2 instead of -6. give
    this keyword to all appropriate items"): `Keyword.NONNEGATIVE` names an
    item whose magnitudes are all nonnegative quantities — counts, chances,
    percentages, effect strengths, inverse factors and other numbers where a
    negative value would be nonsense — rather than score payoffs. It is decided
    by the same `magnitude_is_signed` test the NEGATIVE modifier obeys, so an
    item with any signed payoff (Bounty, Concrete, and the mixed Essence and The
    One Die) does not wear the word. When NEGATIVE lands on a nonnegative item,
    `negate_item_magnitudes` multiplies each magnitude by
    `NEGATIVE_DOUBLE_FACTOR` (2) instead of `NEGATIVE_FACTOR` (-6), and an inverse
    slot is divided by 2 as it would be by any improving factor.
  * **The `adventurous` keyword** (user request: "add a keyword, 'adventurous':
    only obtainable in adventure mode. add this keyword to the appropriate
    items (ex. bounty)"): `Keyword.ADVENTUROUS` names an item whose rules reach
    Adventure's fight, so Endless's card pools leave it out. `Card.ADVENTUROUS`
    holds Bounty, Blunt Instrument and Anchor, and `Card.obtainable(value,
    endless)` gates every random card door: the shop counter and card packs
    (`card_offer_entries` / `random_card_option_value`), random grants and
    Cleansweep (`_card_grant_pool`), and the ERR 404 replacement (including its
    shop purchase).
  * **Ripped Card, Doppelganger and Mineshaft** (user requests: "make sure
    ripped card does what it says it does: if there are 5 blocks on the board,
    it should give 120 chips"; "rework [Doppelganger] to make it give 1 extra
    marble, where 1 is its magnitude"; "make mineshaft set the price of a board
    unit to 0.6 of its original price, where 0.6 is its magnitude"): Ripped Card
    counts the player's built blocks (`cards.few_blocks_count`, so role blocks,
    level props and enemies do not crowd its "5 or fewer" gate) and pays 120
    chips at its base ratio; Doppelganger's `marbles` magnitude (1) is the number
    of extra marbles each Start block releases (no more x-velocity drift);
    Mineshaft's `price` magnitude is now 0.6 (written "0.6 of their original
    price") and `_board_unit_price` multiplies the base price by it ($7 x 0.6
    -> $4), rounded to whole dollars.
  * **Trigger-limit upgrades and Coupon** (user request: "make raising a block's
    trigger limit cost 100$. make the 'coupon' card multiply this cost by 0.75,
    where 0.75 is a magnitude and 'coupon' is inverted and positive keywords"):
    `_trigger_upgrade_cost` is a flat `TRIGGER_UPGRADE_COST` ($100) for every
    block, no longer priced off its scorer; the inflation trial still marks it up
    and Coupon multiplies it by its `multiplier` magnitude (0.75, inverse and
    positive, so Strength/folds divide it and it can never reach zero). Coupon
    also multiplies shop option prices by the same magnitude, as it did before.
* **Every reroll mechanic deals the Reroll card** (user request: "make all
  reroll mechanics spawn this card on the board when triggered"). Free shop
  rerolls had nothing to spend them on once the shelf stopped selling, so:
  * **Fresh** deals one Reroll card per `amount` when it triggers
    (`Game._spawn_reroll_cards`), a block or a card alike, and the run OWES it:
    the dealt cards are kept in `Game.reroll_cards_run_gain`, and a roll reset
    takes back exactly what the discarded run dealt
    (`Game._take_back_run_rerolls`) — a card already used is simply not
    un-spent, and a CONTINUE clears the ledger without taking anything.
  * **Brainstorm** deals `BRAINSTORM_REROLLS` (v1) or `BRAINSTORM_REROLLS_V2`
    (v2) cards. They were bought, not earned by a run, so replays keep them.
  * **Tesseract** counts these: using a Reroll is what grows its permanent xMult
    (`Game._grow_tesseract`).
  * A reroll is written into the LEVEL's PLAN (`Game.structure_rerolls`:
    plan entry -> value, carried in saves), so no later layout pass — an R, a
    board edit, a run start, a load — deals the structure the level authored
    over the top of it.
* **The level owns its structures; tools open them.** Each level declares the
  kinds it puts on its own squares (`components.Level.structures` ->
  `structure_spawns`) and the game lays them out every run, spread through the
  level's shape (`Game._place_level_structures`). **Every run puts out four**
  (user request: "have 4 structures each run instead of 1"): a level authors the
  kinds that suit it and `Level._plan_structures` repeats them up to
  `components.STRUCTURES_PER_RUN`, so a pit level deals four pits and the last
  level deals pit, pool, mirror, pit. Four is deliberately one more than the
  three energy a run is given -- the offer is a choice, not a shopping list. The
  shop deals nothing at all
  any more (user request: "add structures as part of the level. remove the
  remaining shop items (packs generated each run)"). Structures are **FREE**: a
  structure wears no padlock and shows no price, a right-click only says so, and
  a tool opens it where it lies -- the spent structure leaves the board with its
  reward in its square (`Game._apply_tool` / `_consume_structure`). A structure
  answers only to the verbs it is built for (`Structure.RESULTS`): a pit is dug
  -- never broken -- into a part pack, a mirror is fixed into Recognition or
  broken into Strength, and a wrong tool changes nothing at all
  (`Game._apply_tool`). The reward REPLACES
  the structure: it takes the very square the structure was standing on, and the
  item is seated there before it is adopted so the square is claimed first; the
  structure itself is spent, and the tool is not: the player owns all four (one
  per `Verb`) and keeps them. The tools are ordinary ITEMS, though, so they are
  drawn with the rest of the deck (user request: "shovel, flashlight,
  screwdriver, hammer all count as items, meaning they are part of the condition
  that only 4 items can be drawn") -- a run that does not draw one simply opens
  no structures. A spawn square never holds one of the level's own props or
  enemies (`Level._structure_spawns` skips them), and a square the PLAYER has
  built on does not shrink the offer: the structure moves to the free level
  square nearest the one its level picked (`Game._free_level_cell`), so a run is
  always dealt four openings -- though the ones it has already opened stay opened
  for the level visit, so what is left is the count of them. **A structure stands
  on the square its LEVEL chose, and those squares are the rings around its START
  block** (user request: "Make structures that spawn in also centered around the
  start block"): `Level._structure_spawns` reads the level's free squares in
  rings around `Level._start_cell` — the square the level's Start block stands on,
  which the plan keeps clear for it — nearest first by the CHEBYSHEV distance the
  game's own seating uses, so the four gather around the block the marble is
  released from. (They used to be sliced across the level's whole shape, the way
  "make structures be placed in different areas of the level, instead of always
  at the top" asked before this.) `_place_level_structures` seats each one with
  `set_item_cell`, because an item with no BOARD square is dealt one by the
  next layout pass in rings around the Start block, and where that is has
  nothing to do with where the level wanted it (`col`/`row` are the shelf's
  drawing cells and mean nothing to the board). Picky's own structures and the
  CONTRACTOR's extra one are laid on the same rings (see `_place_bonus_structures`
  / `_contractor_spawn`), and an endless wave rolls its KINDS but takes the free
  squares nearest the board's centre, which is where its own Start stands.

  **Everything the player GAINS is seated around the START block** (user request:
  "Make anything, including items, packs, and structures, the player gets or
  draws, be centered around the start block (instead of the top row from left to
  right)"): `Game._free_board_cell` reads the unlocked squares in RINGS around the
  Start block — `Game._layout_origin`, the lowest Start block, or the board's
  centre square when there is none — nearest first, and reading order only inside
  one ring, so a hand dealt onto the board, a pack bought, a structure Picky puts
  out and a reward a door pays all gather where the run is released from instead
  of filling the top row of the level. A ring is the CHEBYSHEV distance, so the
  squares it gathers are a solid block around the Start rather than a diamond.
  The squares the level's own furniture is planned for (`Game._level_planned_cells`
  — its props, its cast, its structures) are skipped while anything else is free,
  and `Game._claim_level_square` moves an ITEM aside when one is standing there
  anyway, so the level always gets its cast: a BLOCK of the player's is still
  theirs to keep, and a foe planned for a square the player has built over is not
  dealt at all.

  **They can always be moved** (user request): a structure is an offer standing
  on the board, so clicking it picks it up and the next click on an empty
  unlocked square puts it down there (`Game._place_block_at`), which is how a
  player opens one where it suits the marble. A reroll (`Shop.refresh`) still
  leaves the level's own structures alone: they are scenery the LEVEL put out,
  not shelf stock — while the SLIM PICKINGS trial takes exactly one of them away
  (user request: "make the 'slim pickings' trial cause the game to give the
  player 1 less structure on that level"): `Game._structures_taken_by_trial`
  cuts the level's own plan by one as it is laid out, and
  `Game._trim_structures_for_trial` takes the same one off a board already on
  screen when the trial is bought, measured against the plan so it can never
  whittle the level down further than one. The CONTRACTOR card's extra structure
  and Picky's are never what the trial takes.
  **A door says what opens it on the board itself** (user request: "in the top
  left corner of any structure, put an icon that shows whether fixing,
  revealing, digging, or breaking will unlock it. if there are multiple varbs,
  put multiple icons"): every structure wears one small chip per verb it answers
  to in its top-left corner (`ui.draw_structure_verbs`, reading
  `Structure.verbs`), laid out left to right in `Verb.ORDER` — a pit wears dig
  then reveal, a mirror fix then break, a one-verb door a single chip, and a
  Bellows, which the marble opens rather than a tool, none at all. Each chip is
  a light plate carrying the verb's own letter and colour, the pair a `+dig` /
  `+reveal` / `+fix` / `+break` card already wears (`Modifier.VERB_MODIFIERS` ->
  `Modifier.GLYPHS` / `TILE_COLORS`), so a board reads against the cards in hand;
  the chips shrink to fit a tile that has to hold all four (the Golem and the
  Rift) and are skipped entirely on a rect too small to hold a legible one.
  **A selected verb tool previews the doors it can open** (user request: "when
  a tool that can break, fix, dig, or reveal is selected, change the icon of all
  structures that can be unlocked with that tool to the icon of the pack that
  they give when that tool is used on them, and box them in a blue color. ex.
  when 'flashlight' is selected and there is a 'pit' structure on the board,
  then, while flashlight is selected, change the pit's icon to a normal-sized
  tool pack and outline it in blue"): `Game.selected_verb_opener` reads the
  verbs of the selected actor (`Verb.of`, so multi-verb tools like the brick
  and any buff-taught item work too), `Game.structure_reward_preview` resolves
  the first verb `_apply_tool` would use on a structure, and the board's draw
  pass swaps that structure's face for the reward's normal icon
  (`ui.draw_structure_reward_preview` — `draw_pack_bundle` for a pack, ball,
  marble or trade opening, the action's card face for an action or rerolls,
  the structure face for everything else) and draws a `BLUE` outline over the
  ordinary role frame once the selection frames are painted.
* **An opened structure stays opened for as long as its level is in play.** User
  report: "if the player unlocks a structure using a tool, and then moves the
  tool, the structure will revert itself back into a locked state" — and the same
  cause made "when the player presses t, the level sometimes resets". Laying a
  level out again kept FILLING IN a structure the player had already opened,
  because "there is a structure of this kind missing" was read as "a structure
  was destroyed, put it back". Opening one now records it in
  `Game.spent_structures` (`_consume_structure` -> `_spent_structure_entry`), and
  `_place_level_structures` reads that record before it decides what the level
  still owes (`_spent_structure_entries`). The record names the PLAN ENTRY, not
  the square it happened on (user report: "when I opened a chest and then began a
  roll, the chest reappeared on the board"): a structure is the player's to MOVE
  before it is opened, so a square-keyed record matched nothing and the level
  dealt the entry again at the square it authored — and, when the level planned
  two of that kind, dealt a phantom one beside the one still standing. Matching
  the entry keeps a used structure gone wherever it was spent, and the square is
  still recorded so an old save's `[value, x, y]` entry (which names no entry)
  reads the way it always did. The set belongs to the level VISIT: it
  is emptied only when the level number changes (`_begin_level`) or on a new game,
  so a board edit, R and T all leave the opened ones opened, and a save
  carries the set (`save_system`) so a load cannot re-deal them.
* **A structure the player opens TURNS INTO its reward and is gone.** User
  request: "when any structure is unlocked, it should turn into its reward (a
  pack, money, etc.) and should not remain in the deck or on the board as a
  structure." `_consume_structure` is the one door: the door leaves the shelf, the
  toolbox and the player's items, its square is given up before the reward is
  built, and the reward is seated there (`_pay_structure_reward` ->
  `_adopt_rewards`). A reward that is not an item — the chest's cash, the survey
  stone's Board Units, the dice tower's Reroll cards — simply leaves the square
  empty. Nothing of the door stays: it is not in `Game.owned_items` (so the DECK
  overlay does not list it), not in `deck_items`, not in `hand_items`, and not on
  the board.
* **Picky's reward is a PERMANENT structure, and every run rolls a new one.**
  User request: "make the 'picky' scorer reward a permanent new random structure
  generated every run instead of a new 'shop slot'". A whole structure point buys
  one structure for good (`Game.bonus_structures`, converted in
  `_convert_banked_points`), and the structure itself is re-rolled at the start of
  every run (`_reroll_bonus_structures`, called from `reset_run` BEFORE the level
  is laid out, so the roll is part of the board the player then builds against).
  `bonus_structure_values` holds this run's roll and
  `_place_bonus_structures` seats each one on a free square of the level, beside
  the level's own four: they are marked `is_level_structure` (free, opened with a
  tool, never refunded or sold) AND `is_bonus_structure` (so the level's plan never
  counts them against its own four, and a re-roll can replace them). One that
  already stands keeps its square through an unlock, a board edit, an R or a load,
  and one the player OPENED stays gone for the level visit
  (`Game.spent_bonus_structures`, recorded by `_consume_structure`) — the level
  number changing is what deals them again. A point that converts mid-run tops the
  board up at once (`_refresh_bonus_structures`). Its readout under the cash line
  and its scorer text both say "structure point"; a save that still counts "bonus
  shop slots" reads them as structures (`save_system`).
* **Placing one item on another SWAPS them; nothing is ever knocked into the
  deck.** User report: "tools can sometimes disappear if the player places a
  structure on a tool". Moving an item onto an occupied square used to set the
  occupant's square to `None` — and `ensure_board_cells` only re-seats the role
  blocks, the stash and the shelf, so the occupant slid into the deck and left the
  player's hand. `Game._move_item_to` now trades the two squares, and when the
  mover has no square to give, `_seat_aside` seats the occupant on the first
  square nobody claims — refusing the move only when the board is genuinely full.
  `_place_block_at` seats an item a block is built over the same way, and so does
  `_place_level_structures` when the level claims a square one of the player's own
  items is standing on — which is what a load looks like, since a save does not
  store the level's structures. Building a block on a tool keeps the tool.
* **One structure per pack: every item in the game is obtainable.** User
  request: "make all items in the game obtainable through structures. For
  example, add a new 'tool pack' that gives tools. for each pack, create a new
  structure." Each `components.Pack` type has a structure of its own in
  `Structure.RESULTS`, so nothing in the game is out of reach:

  | Structure | Opens with | Hands over |
  |---|---|---|
  | **Quarry** | dig | Block Pack (fresh-cut ready-made blocks) |
  | **Shrine** | fix | Effect Pack |
  | **Vault** | break | Scorer Pack |
  | **Workbench** | fix | Part Pack (effects and scorers mixed) |
  | **Library** | reveal | Card Pack |
  | **Mint** | dig | Resource Pack |
  | **Rift** | any tool | Random Pack |
  | **Shed** | reveal | Tool Pack (actions, every tool that is not starting kit, and the passive items) |
  | **Shop** | reveal | its COUNTER: ten offers to buy for cash, a paid reroll and a free one for a Reroll card (see below) |

  SHAPES are the one thing no structure hands over (user request: "make shapes
  not obtainable through structures"): a block rolls its own shape when it is
  created (see below), so a Shape Pack is not in any structure's wares, not in
  a part or random pack's sources, and not on the shop counter. The type itself
  stays in the catalogue so a save that already holds one still opens it.

  The CABINET, the ACTION PACK, the MODIFIER PACK and the RELIQUARY are gone
  (user requests: "remove the cabinet structure and action pack", "remove
  modifier pack and reliquary"): `Pack.ACTION` and `Structure.CABINET` (6 and
  10) and `Pack.MODIFIER` / `Structure.RELIQUARY` (10 and 24) are out of every
  table and level; the six kept modifier items are tools. The CRYSTAL POOL and
  the CLEANSING action went with them (user request: "remove the "crystal
  pool" structure and the "cleansing" tool"): 1 is retired as a structure
  number and 13 as an action one, the Mirror is the one door left that hands an
  action over, and Strength is the one magnifier.

  A loose TOOL is one of the SHOP counter's kinds (`Pack.TOOL_KIND`, weighted at
  the Rare tier the action pack had — see `Pack.kind_rarity`), a RANDOM pack may
  deal one (`Pack.RANDOM_SOURCES`), and it is what an item that used to give an
  action gives now (user request: "make sure all items that give "actions"
  instead give tools (which is the combined group of the old actions, plus the
  old tools)"): the pool is `components.tool_grant_pool()` — every old action
  and every old tool the player is not handed at the start — drawn by each
  entry's own tier, and a grant lands as the item it is (a `Game._adopt_action`
  action, or a tool in the toolbox). 1000-handed's after-run gift, Brain Loop's
  sticky roll, the counter's loose shelf and a random pack's offer all go through
  it (`Game._grant_random_tool` / `Shop._tool_offer`). What a door hands over by
  NAME (the Mirror's Recognition and Strength, a Fresh Reroll card) is
  unchanged.

  The DEPOT is gone as well (user request: "remove the "depot" structure"): its
  number (8) is retired and the QUARRY is the one door blocks dig out of the
  rock. To keep blocks coming at the same rate, the Quarry is dealt **50% more
  often** than its tier alone says — `Structure.FREQUENCY[QUARRY] = 1.5`, beside
  the Library's 3x and the Shop's 2x (user request: "make the "quarry" structure
  occur 50% more frequently").

  The pit, pool, mirror and golem keep their own rewards, so several routes
  reach the same goods. Each opens with ONE verb (so a level's board asks for a
  particular tool) except the rift, which answers to anything; `Structure.PRICES`
  keeps every one of them free, `Structure.RARITIES` decides how often one comes
  up (the plain doors are Common and the rift the Epic, so a shelf's odds and its
  stripes are one number — see the rarity note above), and the levels author them
  so every structure turns up in play — the last
  level authors all twenty-four, which is what lets its plan deal any of them
  (`Shop._level_structures` reads the level's AUTHORED kinds).
* **Nine more doors, one per reward the game had none of.** User request (the
  structure design pass): "add all of them. Make dice tower give 3-4 rerolls and
  survey stone give 5-10 board units." Everything above paid in an ITEM, was
  free and was opened in the build phase, which left four currencies with no door
  (a marble, a reroll, cash, board squares), no door that ever ASKED the player
  for something, almost no door that cared which verb opened it, and nothing on
  the board for the marble to do. The new rows in `Structure.RESULTS` close those
  gaps, and every number lives in `MAGNITUDES`:

  | Structure | Opens with | Hands over | Tier |
  |---|---|---|---|
  | **Spring** | dig | a **ball pack** — the run's fuel, and the one reward `Pack.RANDOM_SOURCES` cannot reach | Unusual |
  | **Dice Tower** | reveal | **3-4 Reroll cards** (`DICE_TOWER_REROLLS_MIN..MAX`) | Unusual |
  | **Chest** | break | **$20-30** (`CHEST_CASH_MIN..MAX`), the player's to keep — no reset hands it back | Common |
  | **Survey Stone** | reveal | **5-10 unlocked board squares** (`SURVEY_STONE_SQUARES_MIN..MAX`), random off the frontier and opened on the spot (user request: "Make the 'survey stone' structure unlock random board squares off the frontier, on the spot") | Unusual |
  | **Wishing Well** | dig | a **Giga Random pack**, but it asks for **$25** first (`Structure.COSTS` / `PACK_SIZES`) | Rare |
  | **Sinkhole** | dig | a **Random pack** for **one of your own items** (a `"trade"` result: the item is discarded, and it must be WORTH SELLING — a $0 item is refused and kept, user request: "Make the 'sinkhole' structure not able to destroy items with a sell value of 0") | Rare |
  | **Oracle** | reveal / break | reveal = **Card pack**; break = **2 Scorer packs** and **one of your blocks shatters** (`PACK_COUNTS` / `SHATTERS`) | Unusual |
  | **Anvil** | fix | **one of your items rises a quality tier** (a `"gild"` result: magnitudes double, exactly as a golem fold does) | Epic |
  | **Bellows** | **the marble** | a **Random pack** after **3 strikes on one roll** (`MARBLE_OPENS`) | Unusual |

  Three rules come with them. **A price is for the OPENING, not the tile**:
  `Structure.PRICES` is still all zeroes, and `Game._structure_ready` checks the
  wallet before a single point of energy is spent, so a refused bargain costs
  nothing. **A bargain is not a reward**: `Game._structure_subject` asks the
  player to bring the one item a trade or a gild works on, exactly as the golem
  asks for its pair, and `Game._sweep_structures` passes such a door by rather
  than opening it unasked (the Sinkhole also refuses an item worth nothing —
  `Game._sell_price(item) <= 0` means it is kept, because a door that swallows a
  $0 item trades nothing for something). **The marble gets a door**: a bellows
  answers no VERB at all (`Structure.verbs` is empty for it, so every tool is
  refused), `Game._update_marble_structures` counts a strike each time a marble
  comes into its square — edge-triggered, so one pass is one blow, and decided by
  the PATH the marble took between two frames rather than by the single point it
  ended on
  (user report: "bellows can't collide with the marble" — a fast marble covers up
  to 100 px, two and a half squares, in a frame, so it used to fly straight
  through a door without a blow; the square is also grown by the marble's radius,
  so a grazing hit counts). The square it tests is the BOARD's square in world
  pixels, the space the marble and the blocks live in (`Game._board_cell_rect`),
  not the window rect an item is DRAWN in — that one has the camera taken off it,
  so dragging the board used to slide the door's square out from under the marble
  and a blow could go uncounted (user report: "it still works inconsistently, not
  recognizing collision with the bellows every time") — and the last blow pays
  through the same `Game._pay_structure_reward` every other door uses. The three
  blows are the ROLL's, not the level's (user request: "make the 'bellows'
  structure only give its reward when the marble touches it 3 times on the same
  roll"): every roll start hands the count back — the level's first roll
  (`Game.reset_run`), every later marble of it (`Game.start_roll`) and an R
  restart (`Game.reset_roll`) all call `Game._refill_marble_strikes`, which is
  the same boundary the portal budget and the block triggers are refilled on, so
  two blows and then a new roll leaves a bellows on nought rather than one blow
  short of opening.
  Its box says "the marble (3 strikes in one roll)", shows the count "of 3 on
  this roll", and wears no
  (trigger -> effect) pair, because USE would be a lie. That shared payout is
  also what makes a verb-carrying CARD, a wrecking bar's sweep and a marble blow
  all pay out identically: one function reads the door's row and hands over an
  item, cash, units, rerolls, a marble pack, a trade or a gild.
* **The SHOP structure puts the game's old shelf back up.** User request: "add a
  new structure, the 'shop'. when the right tool is used on it, it shows a
  pop-up with the original shop from before the game restructure: 10 items plus a
  reroll button." It is a COMMON structure (user request: "make shops have the
  rarity common"), so a counter is dealt as often as the plainest doors — a door
  that sells what the other doors hand over is the ordinary way to spend cash.
  Revealing one spends the tool's energy and the structure, then opens
  `Game.shop_open` — a modal overlay (`ui.draw_shop_overlay`) dealing
  `SHOP_STRUCTURE_OFFERS` (10) offers: `SHOP_STRUCTURE_ITEMS` (7) loose ones from
  the shelf's ORIGINAL roller (`Shop.roll_shelf_offer`, whose KIND is drawn by its
  pack type's rarity — a block is Unusual and a card Rare and least: see
  `components.Pack.SHELF_KINDS`; a bare shape is not sold any more) and
  `SHOP_STRUCTURE_PACKS` (3) item packs (`Shop.roll_pack_offer`, whose type is
  drawn by `Pack.RARITIES`). Buying goes
  through the shelf's own `Game._buy_shop_item`, so prices (rolled around their
  catalogue values per deal — see the price bullet below), the Coupon discount,
  the hand-over and the uniqueness refusal all behave exactly as they
  did; a bought offer leaves the counter. The one-copy rule is gone (user
  request: "remove the one-copy rule"), so a card or action the player already
  holds is offered and bought like any other, and the Showman card can swap 0.1
  of those offers for a copy of one of the player's own items (see the
  Showman bullet). REROLL deals ten fresh ones for
  `Game.refresh_cost()` (this counter's own rolled price, see below; or spends a
  free reroll, and grows the Tesseract bonus), REROLL (CARD) does the same for
  nothing by spending a Reroll card the player has in hand (the button only
  exists while one is held — see `Game.can_reroll_with_card`), and a click off
  the panel — or ESC — closes it.
  It is a BUILD-phase shop (it refuses to open mid-roll, when the overlay would
  take the keyboard away from a flying marble), the counter is not saved (a load
  comes back with it shut), and it is not the board's shelf: the level's own
  structures stay exactly where they are.
* **A reroll is one price and one word, in a pack or at the counter.** User
  request: "add rerolls to packs for the same price as in the shop. make the item
  'reroll' also able to be used to refresh the shop and packs for free, but
  destroy the item." So `Game.refresh_cost()` is THE price of a reroll: the
  counter's REROLL button (`Game._reroll_shop_overlay`) and an open pack's
  (`Game._reroll_open_pack`) both deal their offers again for it, both spend a
  banked free reroll (Fresh, the Shopkeeper's credit) before the cash, and both
  grow the Tesseract's xMult (`Game._pay_for_reroll` is the one place that
  charges). A PACK keeps everything that identifies it — its type, its size, its
  name, its price and the picks already made (`Game._reroll_pack`: a ball pack
  re-deals at its own rung, a marble pack from its own tier at the option count
  it was dealt with, an item pack through `Shop._roll_pack`) — because a reroll
  replaces what is still on the table, not what was taken from it. Each
  overlay's footer is one centred ROW (`ui.pack_footer_rects`,
  `ui.shop_footer_rects`), so the buttons can never overlap however many there
  are: REROLL / REROLL (CARD) / SKIP THE REST in a pack, CLOSE (ESC) /
  REROLL (CARD) / REROLL $n at the counter. REROLL (CARD) is the free route
  (`Game._reroll_with_card`, `Game._reroll_open_pack_with_card`,
  `Game._reroll_shop_with_card`): it spends a REROLL card the player is HOLDING
  (`Game.reroll_card_item` asks `item_cell`, so a card still in the deck is never
  spent behind the player's back), charges nothing, draws nothing, and the button
  only exists while one is held (`Game.can_reroll_with_card`). The same free
  refresh is reachable from the card itself — used with no target it refreshes
  whatever is open (`Game._refresh_what_is_open`) — which is the only route
  while a pack is open, since the overlay owns every click and the player cannot
  select a card behind it.
* **Every shop prices itself, and shows by how much.** User request: "for each
  shop, make each offer have a randomized price in the same way that effect
  magnitudes are randomized. Also make that shop's reroll cost random in the
  same way. The reroll cost should stay the same for an individual shop, but may
  change across shops. Display the increase/decrease of the cost of an item or
  reroll below the item/reroll's original cost in the same way an effect does:
  red if it increases, green if it is lower than normal."
  * **The draw** — `rolling.roll_price(average)` is `roll_magnitude` applied to
    whole dollars: one step is a tenth of the price, deviations thin out as
    `1/(x^2 + MAGNITUDE_SPREAD)`, and the result is rounded to the nearest dollar
    and never below $1 (a free thing stays free). So a $20 offer is as likely to
    be $18 as $23, and now and then much dearer or much cheaper — the same
    distribution the effects on the blocks are rolled with, which is what the
    request asked for.
  * **Each offer** — `Game._roll_offer_prices` runs over every deal the counter
    makes (the first one, a paid reroll, a Reroll card's free refresh), so the
    offers are priced afresh each time. The first roll also records the
    catalogue price as `offer.base_price`, and every later roll is taken from
    that base rather than from the last roll, so repeated rerolls cannot compound
    into runaway prices. `base_price` rides through a save
    (`save_system._serialize_item`), so a bought item keeps the price it was sold
    at instead of being re-rolled on load.
  * **Each shop** — `Game.open_shop` rolls THIS counter's reroll price once,
    into `shop_reroll_cost`, and `Game.refresh_cost()` charges it for as long as
    the counter is open (before inflation and the legacy discount, which still
    apply on top). A pack opened away from the counter is charged the ordinary
    `SHOP_REFRESH_COST`, because only the counter carries a rolled one.
  * **Saying it** — `Game.offer_price_deviation(item)` and
    `Game.shop_reroll_deviation()` give the token ("(+3)" dearer, "(-4)"
    cheaper, "" on an exact roll), and the shop tile, the counter's REROLL
    button and the item's info box print it directly UNDER the price it belongs
    to (`ui.draw_shop_overlay`, `ui.draw_item_info` — whose layout reserves the
    extra line, see `ui.info_layout` / `ui.info_description_rows`). A price is
    coloured by the OPPOSITE rule to a magnitude: a dearer roll is worse, so
    `ui._price_deviation_color` paints an increase RED and a saving GREEN
    (`ui._deviation_color` keeps green-up for the magnitudes themselves). A
    banked free reroll says "REROLL (FREE)" and gets no token, and a free offer
    has nothing to compare.
* **The golem combines instead of paying out.** It is the one structure whose
  reward is not fixed in the table: `Structure.RESULTS[GOLEM]` says
  `("merge", 2)` for EVERY verb (it is a workbench, not a lock, so any tool
  wakes it), and the opening takes the two same items selected behind it and
  folds them into one with BOTH their magnitudes (`Game._golem_pair` ->
  `_combine_items`). Two Lanterns become a Lantern of 4, two +30 chip scorers a
  +60 one, two identical blocks a block with double its scorer amount and effect
  strengths; the combined item takes the golem's square and the one it was
  folded with is thrown away through `_discard_item`. Nothing is spent on a
  refused combine (one item, two different items, or items with no magnitude at
  all), and the count of items it takes is the table's `2`, not a constant in
  the handler. Levels 6, 9, 12, 16, 18, 21, 22, 23 and 24 put one out.
  **Two BLOCKS pair on their scorer alone** (user request: "Block combination for
  golems works as long as the scorers are the same"), and the block that survives
  takes the fold's PARTS as well as its numbers (user request: "If a golem
  combines two blocks, make the new block inherit a random shape from one of its
  parents, all effects from each one, and its scorer has the sum of the
  magnitudes of each parent"): `Game._same_item` compares the two scorers and
  nothing else, `Game._merge_block_parts` takes one parent's shape at random and
  wears every effect either had (its geometry rebuilt, and a Lock's lock put back,
  when a placed block changes shape), and `_add_item_magnitudes` adds the two
  scorer amounts — and a shared effect's two strengths — together. A +Chips and a
  +Mult block are still refused, and so is a pair at different tiers. The map a
  fold walks is the item's own magnitude slots (`Game._item_magnitudes` ->
  `components.item_magnitude_slots`), so BOTH halves of the fold read every number
  the item declares — a block's scorer, its effects, a card's own number, a Lucky
  piece's four odds — and the golden/diamond pour and the anvil's gild (which add
  the item to itself through `_add_item_magnitudes`) double those same slots. A
  magnitude with no declared slot but an `amount` of its own (a graft's stacks, a
  match-group card's scorer half) is still carried and doubled under "amount",
  and an item that holds no number at all (a shape, a structure, a 0-amount tool)
  answers nothing and is refused. What one fold adds is `_clean_amount`'s sum:
  whole numbers stay whole and fractions keep the arithmetic they were given
  (nine places, only enough to strip float dust — see
  `components.MAGNITUDE_DUST`), the same rounding every scaled magnitude uses.
* **A golem's work is a TIER, not just a number.** `components.Quality` holds
  the three tiers — plain, GOLDEN and DIAMOND — and everything said about one
  comes from its row: the word a name is prefixed with (`Quality.title`:
  "Golden Lantern", "Diamond Rect +Chips v2"), the multiplier it is worth (2x and
  4x), the colour its tile wears, and what it combines INTO (`COMBINES_INTO`;
  DIAMOND has no entry, which is what makes it final). So the first combine
  leaves a golden item, and folding two golden items into a diamond lands on 4x
  the original for free — one fold doubles, and the magnitude the pair already
  carries does the arithmetic. `_golem_pair` refuses a golden paired with a plain
  one and refuses a diamond outright, saying why (`_item_name` already shows the
  tiers, so the message reads "Golden Lantern and Lantern differ"). The tier
  rides the item through the board (`_place_block_at` builds a golden block,
  `_refund_block` carries it back), the sidebar explains it in a `Quality` row,
  `ui._draw_quality_mark` draws a coloured frame and a gem, and `save_system`
  stores it. The two tiers are also modifiers (`Modifier.GOLDEN`, `Modifier.DIAMOND`),
  so `item.quality` is a view over the item's modifier bag rather than a field of
  its own — one home for the state, one drawer, one save field.
* **The bar is three floating plates, not a strip.** User requests: "Reorganize
  the top bar into 3 sections: left, middle, and right", "the top bar should be at
  least 30% less tall after this change", and then "Make each part of the top bar
  an overlay over the board instead of a separate section, so each part of the top
  bar should have a gap between it and the edge of the screen". `PANEL_GAP` (10
  px) of board shows around every plate, the board itself runs to the screen's own
  edges (`MARBLE_BOX_COORDS` is the whole window), and no two plates overlap
  (`Game.hud_panel_at` answers which one a press landed on). The plates are 108 px
  tall — a third less than the 160 the old bar took — and read left to right as:

  * **LEFT** (`TOP_BAR_LEFT_RECT`): five equal stat boxes in one row
    (`STAT_BOX_RECTS`), reading CASH, LAST RUN, ENERGY ("now/max"), FAILED and
    LEVEL (user request: "In order from left to right the boxes should contain:
    current cash, last run cash gained, [current energy]/[max energy], number of
    runs failed so far, current level, current round" — the round box has since
    gone: "Remove the 'round' box ui"). The first four
    carry a bar of the box's own fraction (user request: "the leftmost four boxes
    should contain a bar ... divided by a different number, which in order are:
    (most cash ever held in this save, most last run cash gained in this save,
    max energy, and runs that the player can fail before losing)") — the caps are
    `Game.max_cash_held`, `Game.max_last_run_cash_gained`, `Game.max_energy` and
    `FAILURES_ALLOWED` (3: the third failed run ends the game, which
    `Game._finish_run` now reads instead of a bare 3). The marble COLUMN used to
    share this plate; it now hangs in the screen's bottom-right corner instead.
  * **MIDDLE** (`TOP_BAR_MIDDLE_RECT`): the score display, broken into nine equal
    boxes — the top row DISTANCE, REQUIRED, TIME; the middle row CHIPS, TOTAL,
    MULT; the bottom row DIST SCORE, TIME SCORE, UNIQUE (user requests:
    "separate each part of the display into organized boxes: these are distance,
    time, chips, mult, total score, required score, distance score, time score,
    and uniqueness score", then "Make the top row of the middle section in the
    top bar have the following order: distance, required score, time. the middle
    row should have the following order: chips, total score, mult."). CHIPS,
    MULT and TOTAL turn to scientific notation past a billion (user request: "If
    the player's total score, chips, and/or mult cannot fit in its box and is
    over 1 billion, convert it to scientific notation" — 2.5 billion reads
    "2.50e+09", and 999,999,999 still reads plainly). The panel used to drop in
    from above the screen while a marble was rolling and climb away again when
    the roll ended; that mechanic is gone (user request: "Remove the scoring
    display dropping-down mechanic"), so the run's numbers are on screen between
    rolls as well. The level/run
    headline, the energy bar and the run dots that used to share this space are
    gone as redundant (user request: "remove the current run (aka current level)
    display, the energy bar, and the run dots display, as they are redundant") —
    the level is the last of the left plate's boxes.
  * **RIGHT** (`TOP_BAR_RIGHT_RECT`): the trial box in its left half, and three
    button rows stacked in its right half from the top — MAIN MENU, DECK, and
    the board-square row (user request: "In its right half, from the top, it
    contains the main menu button, the deck view button, and the board square
    button, in that order"). That last row is TWO buttons (user request: "split
    the board square button into 2 buttons: one that buys a board square, and the
    other that unlocks board squares when toggled"): `BOARD_UNIT_BUTTON_RECT`
    BUYS a unit — "BUY" over its price, red when the purse cannot reach it — and
    `UNLOCK_BUTTON_RECT` is a TOGGLE, gold and gold-framed while it is on ("x2"
    beneath it being the units in hand, "OFF" when there are none). The toggle is
    the player's switch for expanding the board at all (user request: "The toggle
    for unlocking being on/off turns the player's ability to unlock board units
    on and off"): on, a click on any locked square opens it, spending a unit in
    hand — never buying one (see `Game._spend_board_unit_on`), so expanding a row
    is one click a square; off, no locked square opens, however many units are in
    hand, and the message says to throw the switch. The toggle is a way of
    using the bar rather than saved state, so a new game starts with it off.

  The two records the bars measure against are kept by the doors that write the
  numbers: `Game.cash` is a property whose setter raises `max_cash_held`
  (so no way of earning cash can miss it), and `Game.note_last_run_cash` — the
  door `_award_cash` pays through — does the same for
  `max_last_run_cash_gained`. Both are saved, and a save from before them reads
  them as what the game holds now. Numbers that outgrow a box shrink to the tiny
  font rather than being clipped (`ui._fit_font`), and the score's three big
  numbers switch to scientific notation past a billion (`ui._fmt_score`). The
  message line the bar used to carry now sits in the bottom-left corner of the
  screen (`CHARACTER_BOX_RECT`) as a speech bubble from **Pip**, the game's
  marble-guide character: a portrait, nameplate and yellow dialogue line (see
  `character.py`). Pip also delivers the first-profile tutorial when a new
  profile is created (`tutorial.py`; Enter or clicking Pip advances it, and its
  progress is saved per profile). The tutorial covers rolling, tools, levels,
  how score is evaluated, and every box in the top info bar. Golden, Diamond
  and Negative are taught outside that linear sequence: Pip introduces one only
  when the player obtains an item carrying that modifier, queueing the lessons
  so all three are never introduced at once (`tutorial.MODIFIER_LESSONS`,
  `tutorial.note_modifier_obtained`). The bar is a set of floating plates, not a strip:
  each keeps `PANEL_GAP` of board from the screen's edges and from its
  neighbours, the round box is gone (five stat boxes), the board wears no
  `BOARD` label, and the marble column hangs in the bottom-right corner as a
  VERTICAL tube with the marble the next `T` rolls at its bottom. The score panel
  no longer comes and goes — the drop-down animation is gone (user request:
  "Remove the scoring display dropping-down mechanic"), so all three plates are
  simply drawn, and every one of them takes the clicks over the board beneath it
  (`Game.hud_panel_at`, `tests/test_board_camera.ScorePanelTests`). No two
  pieces overlap (`tests/test_board_camera.TopBarTests`,
  `tests/test_board_camera.CompactTopBarTests`). The shelf's logical grid
  (`SHOP_COORDS`) is a slot count for the shop to deal into (10 x 5 cells, see
  `Shop.reseat`) and no longer follows the bar's height.
* **The flames burn along the screen's bottom edge, and the screen shakes with
  them.** User requests: "Move the fire, which is currently on the top edge of
  the screen, to the bottom edge of the screen" and "Add screen shake with a
  shake amount proportional to fire intensity". The board fire is a heat-field
  simulation in `fire.py`: a low-resolution heat grid is fed by a waving fuel
  bed at the bottom, carried upward by semi-Lagrangian advection through a
  divergence-free curl-noise flow (so flames sway, stretch and curl), and cooled
  with per-cell variation. Its rendering stays flat like the rest of the art:
  the heat grid is thresholded into only the same two solid opaque colours a
  burning marble uses (`config.FIRE_BODY_COLOR` and `config.FIRE_CORE_COLOR`),
  nearest-neighbour scaled so no gradient or blended pixel appears, with no
  translucent bloom; embers are solid dots in those same colours. The
  simulation advances on a fixed 60Hz step in `Game._update_fire` (never during
  drawing, so a redraw is pixel-stable) with its waves and flow rotated at
  `fire.FIRE_FLICKER_SPEED` times the old tempo so the solid flames flicker
  faster. `ui.draw_fire` remains the UI entry point and draws BEFORE the HUD,
  so the plates, the marble column and the message line read cleanly over it.
  `Game.fire_intensity` (0..`FIRE_MAX_INTENSITY`) is the same
  number that lights the marbles, and it is what the shake listens to:
  `ui.shake_amount` turns it into a throw of up to `SHAKE_MAX_PIXELS` in a
  straight line (nothing at a cold board, half of it at half the fire),
  `ui.shake_offset` jitters that throw with the clock at `SHAKE_RATE`, and
  `Game._present` clears the window and blits the finished frame that far
  off-centre — so the gap the shake leaves is black, not the last frame's pixels.
  A bomb's blast is the shake's SECOND source (user request: "add screen shake
  when a bomb goes off"): fire follows the score, but a blast must be felt on a
  cold board too, so `Game._shake_burst` arms `shake_burst_timer` for
  `SHAKE_BURST_SECONDS` (ticked down by `Game._update_shake`) and
  `ui.burst_amount` turns it into a throw that starts at
  `SHAKE_BURST_PIXELS` — deliberately further than the fire's own cap — and
  decays to nothing. `ui.shake_offset` takes the larger of the two.
* **The marble column hangs in the bottom-right corner.** User requests: "Move
  the marble area to the bottom-right of the screen, and make it vertical instead
  of horizontal with the marble about to be used at the bottom".
  `MARBLE_COLUMN_RECT` is a VERTICAL tube (`MARBLE_COLUMN_SLOT` a slot,
  `MARBLE_COLUMN_PAD` of wall) standing on the screen's bottom-right corner, so
  `MarbleColumn.slot_center` counts DOWN the tube: slot 0 — the marble the next
  `T` rolls, ringed in `MARBLE_LOADED_COLOR` — is the bottom one, and the count
  ("9/15") is painted to its left
  (`tests/test_marbles.MarbleColumnTests`).
* **Energy is the run's budget for the tools.** `MAX_ENERGY` (3) is the base of
  the bar's ENERGY stat box (`ui.draw_stat_boxes`, which reads "2/3" over a bar of
  the same fraction), every opening spends the tool's own cost
  (`Tool.ENERGY`, spent in `Game._apply_tool`), and a run that starts is back to
  full (`Game.reset_run`) — so a run opens three energy's worth of structures, and
  nothing is spent on a use that was refused (a pit cannot be
  broken, and a tool with no structure selected has nothing to open). Laying the
  run out again hands the same budget back, and the count is saved with
  the run (`save_system`), so a load is not a refill. A BOARD EDIT is not a new
  run — it resets the ROLL it invalidated and nothing else
  (`Game._reset_roll_for_edit`, and only while that roll is still in flight):
  placing, dragging, assembling, disassembling, selling or unlocking only re-arms
  the board, so the energy the build phase has spent stays spent — otherwise
  every nudge of an item minted a pip back
  (`tests/test_structures.EnergyTests`).
  Hovering the box explains it (`Game._energy_rows`).
* **A pack is an item** (kept for saves from before the change). Selecting one
  and pressing `S` deals its options (`Game._open_owned_pack` ->
  `Shop._roll_pack`), and what is not kept is gone. The options are shapes,
  effects, scorers, blocks, cards, actions and resource points, all rolled by the
  one roller, `Shop._offer_of`. Packs are no longer generated each run, so the
  only packs in a game are the ones a level's structures hand over.
  The overlay `Game._click_pack` draws is MODAL and only a pick, REROLL or SKIP
  gets out of it: a click that is not on the panel — the board, the bar, the
  dimmed backdrop around it — does nothing at all (user request: "when clicking
  outside of the pack option pop-up, don't close the pop-up"), so a stray click
  can no longer throw the rest of a paid pack away. SKIP THE REST is what leaves
  the options behind.
* **Every item kind has a branch of its own in the save file.** `save_system`
  serializes a shop/toolbox/grid item by its `kind` — block, card, action,
  structure, tool, passive, resource, pack — and anything else falls through to
  the Component shape. That fallthrough is safe because **EVERY item carries an
  `amount`** (`items`: a block's is its scorer's magnitude, a passive's is the
  number it pays, a structure's, a tool's and a pack's are 0), so the shape reads
  `item.amount` without asking whether it is there. It used to fall back on a
  default there, which only hid the real gap: a Passive had no amount at all, and
  the autosave died with "AttributeError: 'PassiveItem' object has no attribute
  'amount'" while the player was choosing from a Tool Pack that held a Concrete.
  Now the amount is part of what an item IS — Concrete's is
  `MAGNITUDES.CONCRETE_CHIPS` (30), a golem folds two of them into one of 60, the
  run pays whatever the item carries, and the save writes the number down (a test
  walks every kind the shop can offer through
  `_serialize_item`/`_deserialize_item` and checks the amount survives).
* **One ABILITY table says what every item can do.** `components.Ability` is a
  table of six rows — OPEN (a tool on a structure), APPLY (an action on its
  targets), OPEN_PACK (a pack), DISCARD (a Wasteful block with one other item),
  MODIFY (a tool laying a modifier on a card, as vodka does) and DRAW_TOOL (a
  Mime block dealing a tool out of the deck) —
  and each row is the whole contract: what it needs (`NEEDS`, which the info
  box's targets box reads), what it does (`USAGE`, printed by `usage`), and which
  method carries it out (`HANDLERS`, e.g. `_apply_tool`). An item's ability is
  DERIVED
  from what it is (`Ability.of`: an item's `kind` and effects), never stored, so
  an item cannot be created with an ability no one can fire. `S` is one
  dispatcher, `Game._use_ability`, which walks the selection, finds the ability,
  checks the signature (`_ability_is_ready`) and calls the handler — the old
  if/elif chain is gone, and adding DRAW, DAMAGE, BUFF or GROW later means one
  row plus one handler. The sidebar prints the same row
  (`Game._describe_item` -> "Ability - Open: Use it on a structure with S."), so
  the sentence and the behaviour cannot drift, and an item with no ability simply
  prints no row and leaves `S` to assembly. The row is only the HOW: the energy
  and the targets it takes are the two boxes in the box's corner (see
  `ui.info_badges`), never restated in words (user request: "remove redundant
  parts of the info pop-up about the item's energy or targets"). Energy is the
  item KIND's own price wherever the kind has one (`Tool.ENERGY`,
  `Action.ENERGY`, both read by `ui.info_energy_cost`), so `Ability.ENERGY` is
  the only home for a use its kind would never charge for — a BLOCK's: a Mime's
  `S` reads `(0 targets, 1 energy)` and `_use_mime` pays the run's budget for it
  (user request: "on use, draw a tool (0 targets, 1 energy)").
* **One vocabulary describes every item.** `components.Keyword` holds the thirteen
  words an item can carry — DIG, REVEAL, FIX, BREAK (the verbs, `VERB_KEYWORDS`),
  CONSUME and REUSABLE (what happens to the item when it is used — it is thrown
  away, or it is not), DRAW (it refills the square it left), UNPLAYABLE (it is
  never used: it acts on its own), PERSISTENT (user request: "add a keyword,
  'persistent': not discarded after each roll. give all blocks this keyword,
  because that is how they behave" — the roll boundary keeps it where it is
  rather than sweeping it back into the deck: `Game._return_hand_cards_to_deck`
  keeps every `Keyword.has(item, Keyword.PERSISTENT)` item), IMMOBILE (user
  request: "add a keyword, 'immobile': cannot be moved by the player" — the Start
  block and every level prop wear it, `Keyword.immobile`, and the build doors
  refuse to carry one: `_place_block_at` and `_move_item_to` say so and leave it
  where it stands), UNIQUE (user request: "add a keyword, 'unique': the player can
  only obtain one copy of this item" — the Start and Finish roles wear it, and
  `Game._unique_refusal` turns away a second one at the shop, in a pack and from a
  Recognition copy), TEMPORARY (it dies
  with its time — a structure when the level is left, see `Game._end_structures`)
  and EXHAUST (it can be used N times without being discarded, then the next use
  discards it — see `Action.EXHAUST` and `Keyword.exhaust_left`)
  — each with a one-line meaning the sidebar reprints (`Keyword.line`), so "can a
  brick break this?" is answered by the same table that decides what pressing `S`
  does.
  Keywords are DERIVED, never stored
  (`Keyword.of`: a tool reads `Tool.keywords` — its verbs, plus `consume` when it
  is free — a whole card and a passive are unplayable, a FREE action reads
  `consume` while one that charges energy reads no fate word (see
  `Action.states_fate` / `Tool.states_fate`), a block reads its verbs plus
  `persistent` and, when it is immobile or unique, those words too, and a
  structure reads `Structure.verbs` plus `persistent, temporary`), and a
  tool may offer several (`Tool.VERBS` is a tuple) — `S` uses the first its
  structure answers, so a brick breaks a mirror and digs a pit. A tool carrying
  the CONSUME keyword is thrown away (`Game._discard_item`), while a priced tool
  without it goes back in the deck (`Game._to_deck`); spent actions are thrown
  away too.
  **Every card is a card, and says so with keywords** (user request: "make all
  cards homogenous, and treat them the same way"). The Cards family's three
  kinds are read out by ONE info box, labelled "Card - <name>" whether it is a
  whole card, an action or a tool, and told apart by their words rather than by
  the noun their kind carries: a whole card reads **unplayable** (it is never
  used — Joker, Explorer, Inferno, a match-group card and a Concrete alike pay on
  their own), a free action reads **consume** (using it costs the run nothing and
  spends the card), an action that costs energy reads **no fate word at all**
  (user request: "the ONLY cards that should have this keyword are cards that were
  originally actions, and tools that cost 0 energy"), a reusable card reads
  **reusable** instead, and a tool reads its verbs plus `consume` when it is free.
  What a used card spends of itself is therefore its keyword, so no row repeats
  the price: the corner boxes state the targets and the energy (see
  `ui.info_badges`), and the Ability row only says HOW to use it. The box states
  everything a card does. The pop-up no longer prints the **(trigger -> effect)
  pair** under a `Triggers` header (user request: "remove the 'triggers'
  header"), and a tool no longer prints an `Energy` row restating the bar
  (user request: "items that cost energy have a header, 'energy' which shows
  the current energy the player has, which is redundant, so remove that too").
  `components.Trigger` still builds the pair for tooling and tests: the trigger
  is the item's KIND (a block, a loose part and a marble fire on **collision**;
  an action, a tool, a pack and a structure on **use**; a passive item and a
  start-of-run card at **start**; an end-of-run card and a token that settles
  with the run's xMult at **end**; a fragile-break card on **break**; every
  other whole card is **always** on) and the effect half comes from the item's
  own tables (`components._card_effect` for a whole card's text without its
  timing clause). The
  keywords are CHIPS, not a spelled-out glossary (user request: "instead of
  including the entire description of each keyword for an item, show the
  description of a keyword when the player hovers over that keyword in the item's
  info pop-up"): each word is a small box (`ui.keyword_chip_layout`), and the one
  under the pointer has its rule drawn beneath it
  (`ui.keyword_tooltip_layout`), so the box stays short and the vocabulary is
  still one hover away — the words and their rules both come from
  `components.Keyword`, and `Keyword.tokens` is the one place the words are
  built. **unsized** marks an item with no magnitude that therefore cannot be
  negative, golden, or diamond, while **special** marks one whose
  golden/negative/diamond versions do something other than change a magnitude
  (Lacquer, DeepSeek, Toad juice, Cleansweep, the verb +tools +Break/+Fix/+Dig/
  +Reveal, packs and structures), and **nonnegative** marks one whose
  magnitudes double under NEGATIVE instead of flipping (-6); `Keyword.unsized` /
  `Keyword.special` / `Keyword.nonnegative` decide those words from the same
  magnitude test the modifier doors use, and the words appear
  on every item that carries them (`_keyword_rows` also covers shapes, components
  and packs). `Keyword.special_rule` supplies the info box's `Special` row,
  spelling out what golden, diamond and negative each do. Hovering a chip
  means the pointer has to be able to come INSIDE the box,
  so a drawn box is PINNED where it was (`Game.info_box_pinned`, read by
  `ui.draw_sidebar` and the collection screen): the pointer can leave the item
  and walk onto its box without the box running away.
  **The box lives in the screen's bottom-left corner** (`ui.info_box_rect`, 10px
  from both edges — `ui.INFO_BOX_MARGIN`, user request: "put the info pop-up in
  the bottom-left corner with a 10px margin"): it is measured to its content but
  always anchored there, so it never covers the item the pointer is reading and
  never chases the cursor. That puts it over board the player builds on, so what
  the pointer is over decides which box is drawn (`ui.info_box_hover`): a keyword
  chip or the group's box first (that is what pinning is for), then the ITEM
  under the pointer, and only then the pinned box itself — which is what keeps it
  up while the pointer crosses its blank space on the way to a chip.
  **An overlay owns the hover while it is open** (user request: "when hovering
  over a shop item, show that item's info pop-up"): an open pack's options and
  the SHOP structure's counter offers are read out exactly like an item on the
  board — named by their own kind, priced as the place prices them — because
  what an overlay shows is what the player is choosing between
  (`Game._info_target_at` asks `pack_option_at` / `shop_offer_at` first, under
  the sources `"pack"` and `"counter"`).
  **The two numbers a use costs are boxes in the box's top-right corner**: the
  number of TARGETS, and directly to its right the ENERGY (user request: "put an
  item's energy cost in the top-right corner of the info pop-up, and its number
  of targets directly to the left of its energy cost box"). `ui.info_badges`
  reads them from the same tables the rules do (`Ability.NEEDS`,
  `Tool.energy`/`Action.energy`, with "0-1" for an optional target), the energy
  box wears the energy stat box's own colour and bolt, and an item with no card face
  gives the pair a row of its own above the name.
  **A used item is spent unless it survives its use** (user request: "items that
  are not reusable should be discarded after use. this is what the 'reusable'
  keyword does: items with this keyword are not discarded after use"). A used
  tool with no CONSUME word, a Mime block and a Lantern are DISCARDED back into
  the deck (counted for the Trash Can); a CONSUME tool, a Reroll and other spent
  actions are destroyed. `Keyword.survives` keeps an item in hand when it is
  REUSABLE (or an exhausting card still has protected uses left), so the rule is
  one fact with two readings: the cards a use throws away for nothing print
  **consume** (a free action, a free tool — see `Action.states_fate` /
  `Tool.states_fate`), and an item carrying the reusable modifier prints
  **reusable** instead and is kept — which is what the Lacquer action is for. A
  card that charges energy writes no fate word: the energy is what its use costs.
  Only an item that CHARGES energy may carry the reusable modifier at all
  (`components.can_be_reusable`), because a free item reused buys a whole second
  use for nothing.
* **A MODIFIER is the state riding on an item, and one table holds them all.**
  `components.Modifier` lists the ten kinds — GOLDEN and DIAMOND (the golem's
  tiers), FORGOTTEN (cannot be drawn, one stack off per run), TEMPORARY
  (destroyed when its run ends), TOKEN (a kept block fires every run, once per
  stack), RETRIGGERABLE (one extra trigger per stack), V2 (the upgraded action),
  FLIPPED and DISABLED (what a trial does to a card), REUSABLE (using it does not
  discard it) — and each row is a name, a
  one-line meaning, a colour, and whether its stacks COUNT DOWN. The item side is
  one mixin, `components.Modifiable`, whose whole state is a `{modifier: stacks}`
  bag: every piece of it the game already kept in a field of its own is now a
  view over that bag, so `item.quality`, `action.version`, `block.trigger_limit`,
  `card.flipped` and `token.runs_left` read and write modifiers while the golem,
  the trials, the sidebar and the save file carry on unchanged. One clock ages
  them (`Game._age_modifiers`, run when a finished run is committed — so replaying
  one costs nothing): a forgotten item loses a stack and is skipped by
  `drawable_deck_items` until they are gone, a temporary item is thrown away
  through the ordinary discard. A tool can also apply one (`Ability.MODIFY`:
  vodka puts 3 stacks of *forgotten* on a card and is spent for it), the sidebar
  prints a `Modifier - Forgotten x3` row per kind, `ui._draw_modifier_marks`
  puts the tier frame and an `F3`/`T` plate on the tile, and
  `save_system` writes the bag as `"modifiers"`. A placed block and the item it
  was built from are ONE existence, so a graft is written on both
  (`Game._add_item_modifier`) and the board-meaning ones ride onto the block when
  it is placed (`Modifier.BLOCK_TRANSFER`): a block built from a buffed item
  shows the gift and can open a door, while the item's own states (forgotten,
  flipped, a token) stay the item's.
* **Each FORGOTTEN stack in the deck pays a random item a run.** User request:
  "for the total amount of stacks of the 'forgotten' modifier in the deck, give
  the player a random item (a random selection of a Random Pack)". The stacks are
  counted BEFORE they wear off, in `Game._age_modifiers` (the run's commit), and
  `Game._grant_forgotten_items` deals one RANDOM Pack option per stack through
  the same roll and receipt a pack's pick uses (`Shop._roll_pack_option` /
  `Game._receive_pack_item`), skipping an option the player cannot take, and
  naming what it paid in the shop message. Vodka's own description says so
  (user request: "update 'vodka''s description to match").
* **Every item belongs to one GROUP, and wears it under its name.**
  `components.Group` is the family table — Block, Part, **Cards**, **Tools**,
  Structure, Pack, Passive, Token, Resource, plus the level's own Foe and Prop —
  and each row is the name the box prints, one line saying what the family is
  for, and the colour it wears. An ACTION and a TOOL are ONE family, Tools
  (user request: "merge actions and tools into one group, called tools"): both
  are something the player uses once and it is spent, and `Group.KINDS` lists
  the two kinds under the one row, while Cards holds the whole cards alone
  (they used to share a box with the actions and the tools — user request:
  "join together cards, tools, and actions into one group called 'cards'").
  A group is DERIVED from what the item is (`Group.of`, riding on the item's
  `kind`; a Block on the board has no `kind`, so it reads as a block), which is
  what stops an item existing in a family nobody can read. The description
  carries one `Group - Cards` (or `Group - Tools`) row (`Game._group_row`),
  and the info box lifts that row out and draws it as a
  highlighted box directly under the item's name (`ui.group_badge_rect` /
  `ui._draw_group_badge`): the family's colour on a dark tint of it, the group's
  NAME only — what the family is for is read by HOVERING the box, one hover box
  like a keyword's (user request: "only show the description of the item's group
  on hover"), so the box costs one line instead of three. `ui.info_layout` counts
  the box in the box's own height, and the description rows count every row the
  drawing puts above the box — the card face, the badges of an item with no face
  (`ui.info_badge_reserved_height`), the name, the comment and the tier tag —
  so a STRUCTURE's family box (a structure wears no card face, so its badges sit
  on a row of their own above the name) never lands on the first line of its rule
  (user report: "In a structure's info pop-up, its group label overlaps with some
  text"). `Group.ORDER` is the reading order the
  deck overlay lists a collection in (`Game.deck_overlay_items`), so the deck
  reads by family instead of by the order things were bought. The COLLECTION
  cells are icon-only (user request: "In the collection, make each collection
  entry only show the item's icon, nothing else. Move each entry closer
  together appropriately"): each compact 48x48 cell (`COLLECTION_CARD_W/H`,
  `COLLECTION_COLS = 18`, `COLLECTION_GAP = 6`) draws just the entry's icon,
  while the name, rarity, group and description are read in the hover/click
  info pop-up (a click opens the pack-style pop-up). A match-group entry reads
  as Cards (it stands for the cards built on it); a trial is a way to play a
  run, so it wears a family of its own (`Group.TRIAL`) and its own info pop-up
  too (`items.TrialItem`: its Trial row and description, tier tag and TRIAL
  group badge, both on hover and in the clicked pop-up — user request: "create
  info pop-ups for trials in the collection"). A MARBLE is its own
  family too (`Group.MARBLE`, user request: "In the collection, marbles are
  labelled as packs, so fix this"), so the Pack row keeps only the packs.
* **An item's COMMENT is the line under its name.** User request: "in an item's
  info box, put its comment italicized in quotes directly under its name", then
  "I mean move it there, so delete the instance of where it currently is". Every
  catalogue that carries a line of flavour keeps it in its own table
  (`Card` / `Action` / `Tool` / `Structure` / `Passive .comment`), and
  `Game._item_comment` is the one place the info box asks for it: the box draws
  it in the SLANTED face, in quotes the box adds itself, wrapped at its own width
  (`ui.info_comment_lines`) — and the rows it used to end with are gone (the
  card's and the action's `Comment` row, the structure's `Note` row). The italic
  is a font of its own (`FONT_SIZES["italic"]`, slanted once in `Game.__init__`):
  pygame's italics are a flag on the FONT INSTANCE, so slanting the shared small
  face would have slanted every line that uses it. The line is measured into the
  box like everything else (`ui.info_comment_height` feeds `info_layout`,
  `rarity_tag_rect`, `group_badge_rect` and `info_description_rows`), so the tier
  tag, the family's box and the rows all start below it. A block has no words of
  its own — it is built from parts — and a token keeps a block, so neither has
  anything to quote.
* **Every item is in the COLLECTION, and every item wears an icon.** User
  request: "make sure all items are in the collection, if they aren't already.
  give all items an icon if they don't already have one." A cell's icon for any
  of the three cards is a CARD (user request: "give them all the same ui style"):
  `ui._draw_card_frame` is the one face a whole card, an action and a tool wear
  — a rounded slab in the item's own colour inside a frame of its RARITY's
  colour (`Rarity.of_kind`) — so the family reads as one wherever it is drawn:
  the board, the hand, the action area, a pack's options, the deck and the codex.
  `collection.py` keeps one discovered set per STORED kind (`_empty` — kept
  apart even for the three kinds of CARD, whose values are ids from three
  overlapping tables), and `Game._collection_entries` prints one entry per value
  of every table, read in AREAS: the whole CARDS family first — whole cards, the
  26 match groups, the actions and the tools, one after another, because they are
  one group (user request: "move the combined group into the same area of the
  collection") — then the components a block is made of (shapes, effects,
  scorers), then packs, trials, the twenty MARBLES a run is rolled with and the
  remaining kinds that are items in their own right, PASSIVES and STRUCTURES.
  There is no Modifier section any more (user request: "convert golden,
  diamond, negative, version 2, reusable, token into tools and comment out all
  other modifier items. update the collection accordingly"): the six kept
  modifier items are Tools and appear with the other tools under Tools.
  Each is revealed by the thing that hands it over: a kept tool or passive from a
  Tool Pack (`_receive_pack_item` ->
  `_discover_tool_or_passive`), an opened structure (`_consume_structure` ->
  `_discover_structure`), a marble the player is HOLDING
  (`_discover_tray_marbles`, called from `sync_marble_column` — the column's one
  writer, so a marble pack, the Marble Bag and a loaded save are all the same
  door), and the four starters and the plain Vanilla are known from the first
  game the way the Start and Finish scorers are (`ALWAYS_DISCOVERED_TOOLS`,
  `ALWAYS_DISCOVERED_MARBLES` — every save is dealt three Vanillas). A kind
  with no section here could never be seen at all, which is what the request was
  about. Every DOOR that hands an item over reveals it, not only the shop's two
  (buying an offer, keeping a pack option): an action kept from any pack reveals
  itself where it is adopted (`_receive_pack_item` → `_adopt_action`, the same
  door a bought action goes through), a part a resource conversion makes
  in `_grant_random_component`, a structure's reward in `_adopt_reward`, a pack's
  TYPE in `_adopt_pack` however it arrived, and the parts an assembled block is
  made of in `_finish_assembly`. A door that skipped this looked exactly like a
  discovery that did not save: the entry stayed "???" however often the player
  used the thing (user report: "the unlocking of some items in the collection
  don't save"). Every value in every table also draws a picture of its own rather than
  a letter standing in for one: `ui._tool_art` (a spade, a torch, a screwdriver,
  a hammer, a brick, a lit match), `ui._passive_art` (a poured slab of concrete),
  `ui._pack_art` (what the bundle holds), `ui._scorer_art` (a mark per scorer —
  a coin, an arrow, a times sign, a blade, a bolt, a mountain, a gravestone),
  `ui.draw_marble_icon` (the bar's own sphere, on a tile of the marble's tier)
  and `ui._draw_structure_icon` (the fourteen). The letter is now only the fallback
  for a value with no art, so a save from an older build still draws, and
  `_scorer_art` returns None for NONE, START and FINISH on purpose: those three
  have faces of their own (a plain tile, a marble, a checkerboard).
* **The codex shows the very info box a game shows.** User request: "when
  hovering over an item in the collection, show the same pop-up info box as when
  the player hovers over the same item in a real game." Hovering a revealed cell
  draws the SAME box through the same door — `ui.draw_collection` asks
  `Game.collection_entry_at` (the hit test, scrolled with `collection_scroll`
  and blind to the heading and button bands) which entry is under the cursor,
  `Game._collection_entry_item` builds the ITEM that entry lists, and
  `Game._draw_item_info(item, "collection", pos)` draws it. Because the box is
  the item's, it can never disagree with the game's: a card's own text, its
  keywords, an action's version and magnitude, every item's price, rarity and
  group. Two entries are not items in
  their own right and each is turned into the closest thing that is: a MATCH
  GROUP reads as one of the cards built on it (its first card scorer, at the
  average magnitude), and a TRIAL has no box at all — its cell's own name and
  text are the whole of it. A locked cell draws nothing, so the box can never
  leak what the codex is hiding. Clicking a revealed item (`Game.collection_popup_entry`,
  set in `Game.handle_events`) opens `ui.draw_collection_popup`: a pack-style
  centred panel over a dimmed backdrop, with the item's info box inside and a
  pack-style CLOSE button; clicking outside or pressing Esc closes it, and the
  N negative view applies to the pop-up too.
* **N in the codex shows the NEGATIVE of every entry that has one.** User
  request: "when the collection is open, allow the player to press "n" to show
  the negative version of every entry in the collection (if applicable)."
  `Game.collection_negative` is the page's toggle — set false every time the
  collection is opened (`Game.handle_events`'s COLLECTION button) and swapped by
  N, which the codex's own branch of `handle_events` takes. What a cell shows is
  decided by `Game._collection_negative_item`: the entry is built into the item
  it lists (`_collection_entry_item`) and `components.negate_item_magnitudes`
  turns its magnitudes round exactly as the 3% roll does — an entry that changes
  nothing (a shape, a structure, a pack, a marble, a trial, a modifier, a
  match-group card) has NO negative version and answers None, while an EFFECT
  piece is first built at the catalogue's strength (`Effect.MAGNITUDE`) so the
  codex states the number it is showing doubled. A cell with a negative copy
  wears it: its icon goes through `ui.draw_item_tile`'s inverted + CRT look
  (`ui.draw_collection_icon`'s scorer and effect faces included), its sentence
  is `Game._collection_negative_description` at that copy's own numbers
  (`card_description`, `scorer_description`, `effect_description`,
  `Action.description`, `Passive.description`), and the hover box describes the
  copy the page is showing rather than the catalogue's. A cell with no negative
  version is drawn exactly as it was — the page says "NEGATIVE VIEW" in pink
  while the toggle is on and every description the catalogue writes still reads
  the catalogue's numbers on the ordinary page.
* **The level's blocks are never the player's.** Its props and enemies are
  blocks, but nothing refunds them: the level boundary's sweep skips them
  (`Game._cycle_deck`), `_unplace_block` refuses them, and a player's own
  key/portal pair cannot delete the level's (`_delete_paired_key` /
  `_delete_paired_portal`). Each new level builds its own anyway.
* **The board starts partly locked, and the player opens it.** A brand-new
  game unlocks a centered 4x4 patch (`BOARD_START_WIDTH x BOARD_START_HEIGHT`,
  user request: "make the size of the starting unlocked board squares just 4x4
  units") plus the shape the first level opens for itself (see
  `Game._open_level_region`); everything outside that is solid wall. An ENDLESS
  save opens a 5x5 patch instead (`ENDLESS_BOARD_START`, user request: "In endless
  mode, make the board start with a 5x5 grid of unlocked board units") centred on
  the board's centre square, which is where its Start block stands — an endless
  board is conserved across runs, so that patch is the whole floor it begins with.
  Clicking a
  locked square spends a Board Unit
  to unlock it — that click always means "unlock", whatever is in hand — and the
  bar's UNLOCK toggle is the switch that turns expanding on and off (user
  request: "If the player tries to unlock a board unit and unlock is off, then do
  not unlock that board unit. The toggle for unlocking being on/off turns the
  player's ability to unlock board units on and off"): off, no locked square
  opens at all, and on, a square opens only for a unit the player is HOLDING — a
  player with none is told to buy one (user request: "Make the player only able
  to unlock board units when they own board units"), so the click never buys one
  on the spot.
  Board Units come from the bar's BUY button (always buyable, `$7` —
  user request: "make board squares cost $7" — or `$7 x 0.6 = $4` with the
  Mineshaft card), the Drill scorer, Conquistador and Expansion. `MAGNITUDES.BOARD_UNIT_WORTH`
  is the same `$7`, because that is what one Board Unit is worth to the Survey
  Stone (`Structure.worth`), and a test keeps the two in step.
  Next to BUY is the UNLOCK toggle (user request: "split the board square button
  into 2 buttons: one that buys a board square, and the other that unlocks board
  squares when toggled"): on, every click on a locked square opens it for a unit
  in hand — expanding a row is then one click a square — and with none in hand
  the square stays shut and the message names the price of buying one.
  `Game._spend_board_unit_on` is the one place a click opens a square, so both
  the toggle and the unit rule are enforced there for every click. A BLOCK in
  hand is still a build, so the toggle leaves that click to the plain deselect.
  Unlocking a square re-lays the layout, so a stashed item takes it.
* **A block's HEIGHT is worth something.** User request: "If a block is located
  'n' units above the start block, where n can be negative, multiply all of its
  magnitudes (this includes its effect and scorer magnitudes, along with its
  modifiers' magnitudes) by (1 + n/HEIGHT_MAGNITUDE_MULTIPLIER), where
  HEIGHT_MAGNITUDE_MULTIPLIER starts at 0.04 at the beginning of the game."
  `Game.height_factor` reads it as a per-row RATE — 4% a row, one row up being
  x1.04 and one row below x0.96, floored at `MIN_HEIGHT_FACTOR` — measured from
  `Game.height_reference_row` (the LOWEST Start block's row, which is why the
  Start block is immobile). The factor is DERIVED (a reading of the board, never
  saved) and rides on the block as `Block.height_factor`, so it reaches all three
  magnitudes: the scorer through `Game._resonant_amount`, the effects physics
  pulls with through `Block.effective_effect_magnitude` (`effect_magnitude` stays
  the ROLLED number, which is what resonance and the item's own price read), and a
  modifier's magnitude through `Game._apply_item_buffs` /
  `Game.height_factor_for`. `_refresh_height_factors` re-derives every block
  wherever the Start's row can change or a block arrives on a new square (a
  placement, a new level, a run start, a load), and the sidebar states the factor
  in a `Height` row ("x1.04 — 2 rows above the Start"). Counts — a Parts
  component, a Reroll card, a Board Unit — are not magnitudes and stay unscaled.
* **Board-square items pay in Board Units; the ones that say otherwise keep
  opening squares** (user request: "make all items that unlock random board
  squares give board squares instead, unless otherwise stated"). A unit is the
  currency, not a square: it is spent on the square the PLAYER clicks, so an item
  that pays units hands the choice over. The Drill scorer now gives its own
  magnitude (2 at the average) in units after every run it was touched in
  (`MAGNITUDES.SCORERS[Scorer.DRILL]`, banked per touch in `drill_run_units`),
  Conquistador gives `MAGNITUDES.BOARD_UNITS_PER_CONQUISTADOR` (4) at the end of
  every run, and Expansion's first version gives `EXPANSION_SQUARES` (4) — all
  three through `Game._grant_board_units`. Expansion is the one that can be
  refused (and kept): a board that is already whole has nothing for its units to
  open. The ones that STATE squares keep opening squares, through
  `Game._grant_locked_units` on the locked frontier: a Bomb's blast (a BOMB
  SCORER now goes off the instant the marble touches it — user request: "make the
  'bomb' scorer detonate immediately when the marble touches it", see
  `Game._blast_bomb` — while the cell a BOMB CARD primes still blasts when the
  run finishes, `Game._detonate_bombs`; the scorer's magnitude 1 IS its Chebyshev
  blast radius, user request: "make the 'bomb' scorer's magnitude 1, where 1 is
  the bomb's blast radius", so rolls, modifiers, height/resonance and a Bomb
  card's own magnitude scale the radius `Scorer.blast_radius` rounds to whole
  cells), Expansion's
  v2 upgrade ("the whole board"), Dynamite, and the **Survey Stone** (user
  request: "Make the 'survey stone' structure unlock random board squares off the
  frontier, on the spot" — a door that used to hand over 5-10 units and now opens
  those squares itself as it opens). The squares a blast opens belong to the
  ROLL, not to the level, so `unlocked_cells` rides in `ROLL_STATE_FIELDS` and R
  puts them back (user request: "when a bomb has gone off and the player presses
  r, undo the board squares it unlocked") — the bomb that was standing there
  comes back with them. A square the player BOUGHT with a Board Unit is not the
  roll's: the unit is spent and cannot be handed back, so `Game._keep_open_cell`
  folds it into the roll's own snapshot and R leaves it open. `Game._announce_board_expansion`
  reports both currencies together — "Board expanded by 2 squares and 6 Board
  Units (2 from the bomb blast, 2 from the drill, 4 from Conquistador)".
  `Packed` reads NEITHER any more: it banks extra energy for the next roll (user
  request: "make the 'packed' scorer give the player 1 extra energy on the next
  roll", see `Game._pay_next_roll_energy`) — paid on top of the whole bar the
  roll boundary has just handed back, so the build phase opens one point above
  the player's max.
* **The tool called Drill is an Excavator now** (user request: "rename the
  'drill' card to 'excavator'"). `Tool.DRILL` keeps its value, its four verbs,
  its free use and its Dirt, but `Tool.NAMES[Tool.DRILL]` reads "Excavator" and
  its glyph is an E, so the tool and the SCORER of the same name no longer read
  alike. Nothing else moved: the scorer still says Drill and still pays units.
* **The board can fill up, and nothing is lost.** `Toolbox.stash` holds the
  items the board had no room for as they were gained; they are still owned and
  still sellable, and they take a square as soon as one opens up. (An item the
  player simply has not drawn is not stashed: it is in the deck.)
* **A placed block and its inventory item are one existence.** Placing does
  not consume the item: it records the square its block stands on
  (`BlockItem.placed_cell`), and the block points back at it
  (`Block.source_item`). `Game.item_cell` reads that square, so the item answers
  only where the block actually stands — never on the square it was laid out (or
  created) in. Clicking that square picks the block up to move it, and erasing
  the block makes the same item placeable again — one item can never field two
  blocks. A block in hand is what the build tool builds, so **A turns it** and a
  click on the block itself sets it down again where it stands: rotating is a
  move to the same square, which keeps its parts, its resale price, its rolled
  reward and the triggers it has left (user request: "the player should be able
  to select a block, rotate it, and then place it back down in the same place";
  see `Game._rotation_pending`). Anything that removes the item (selling,
  banking, sacrificing, disassembling) takes its block off the board with it.
* **A reserved square is not a wall.** The square a placed block's item came from
  stays free for it (so taking the block up has somewhere to put the item back —
  see `Game._item_home`), and nothing is ever laid out there
  (`_first_free_cell` counts it as taken, exactly as `ensure_board_cells` does).
  But the reservation is only the inventory's MEMORY of a square: it is invisible
  to the player, so it must never cost them an item. An item that is somehow
  standing on one — the player moved it there, or it landed there before — STEPS
  ASIDE to a free square; it is not knocked off the board into the deck. The deck
  is only for a square a BLOCK really stands on (or one that is not unlocked any
  more). User report: "when I selected the start block and a screwdriver at the
  same time, and tried to place them into a different square, the screwdriver was
  deleted" — it had been lying on the square the start block came from, and the
  layout pass after the move swallowed it into the deck.
* **A kept spot is the last claim, never a wall either.** The same reservation,
  met from the other side (user report: "when only one board unit is empty, I
  can't place items there, but I can place blocks there"). Nothing is drawn on a
  kept spot, so it looks exactly like an empty board unit — and it used to refuse
  everything but a block, and even then left two things keeping one square. It is
  now a PREFERENCE: `Game._free_seat` seats a waiting item on a genuinely free
  square while one exists and takes a kept spot (releasing it, see
  `_release_home`) when none does, so a gained item or a dealt hand never waits in
  the stash beside a square the board is visibly showing. What the player puts
  there WINS: an item moved onto a kept spot stays there and the block's item
  takes the square the mover left (`_take_home`), which is the same swap two
  items make; and a block built over the spot gives it up. A block's own square
  is still claimed absolutely — a seat is only ever handed out for an empty
  square. Asking which claimed squares are kept spots is ONE pass over the
  player's items (`Game._kept_spots`, which `_free_seat` reads), not a pass per
  square: the per-square answer walked the whole inventory each time, so a full
  board of owned items (a thousand Spirit tokens) made seating a single item take
  a minute.
* **Only blocks are physical.** The marble never meets anything that is not a
  `Block`: the simulation reads `Game.board_blocks()`, not `grid.values()`, so
  a card or a component lying on a square is scenery. A shop offer is scenery
  too, even when it is a BLOCK offer (`Game.in_hand_is_block`): it is moved
  around the board and bought by right-click, never built into a block, and the
  keys that spend cash on a block (sell, disassemble, upgrade) refuse it.
* **Two flush blocks make one surface.** A marble near the seam between two
  blocks used to touch the *corner* of one of them, whose closest-point normal
  points diagonally into the block next door — a phantom corner that threw it
  off sideways. A corner normal whose face is buried under a neighbouring solid
  block falls back to the face that really is exposed
  (`PhysicsEngine._unbury_normal`), one surface is answered once even when
  several blocks make it up (`SAME_SURFACE_DOT`), and one push separates the
  marble from it, so there is no sideways kick, no double bounce and no pop at
  a seam. A contact with no offset at all (centre exactly on a corner) is pushed
  back the way the marble came (`_arrival_direction`).
* **Every item is its own switch.** `Game._toggle_item_selection` is the only
  way an item is selected: a click turns that item's switch ON, another click
  turns it OFF, and no click ever changes any other item's switch — so the
  player can have any number of items on at once. Everything switched on wears a
  selection frame in its role's colour (see `Game.selection_color` / `ui.draw`)
  — blocks, components, cards, actions and tokens alike: green for the ACTOR
  about to be used, red for the targets selected behind it, and yellow for an
  independent use with no targets (a lone target-free action, pack, Mime block,
  or other item that acts as itself). The selection is a queue (`Game.actor` /
  `Game.selected_targets`): the FIRST item switched on is the actor — the one `B`
  sells, `D` upgrades, `G` banks and `S` uses — and every item switched on after
  it is one of its targets. A click on a square acts with the actor: a block is
  built there, anything else is moved there.
  * An action is used with `S` on the items selected behind it
    (`Game._apply_action`). It needs exactly the number of targets it asks for
    (`Game.required_targets`: one for a targeted action, none for the rest), so
    the wrong number of them makes nothing happen and the action is not spent.
  * A block has one shape and one scorer, so the newest switched-on piece of
    each kind is the one assembled (`Game._sync_assigned_parts`) — but both keep
    their switches, and turning the newest off hands the slot back.
  * A newly built block ROLLS its shape unless a shape piece is assigned (user
    request: "when the player creates a block, that block gets a random shape
    from among all shapes, with shapes that have a higher rarity being less
    likely to occur"). `rolling.roll_shape` draws from the whole catalogue by
    tier — the same roller a ready-made block uses (see
    `Shop._random_block_offer`) — so the plain shapes come up most and a Key or
    a Lock are a find; no structure hands a shape piece out any more (see
    `components.Structure`).
  * S with NOTHING selected opens the **shape pop-up** instead of building
    straight away (user request: "when the player assembles a block with no
    scorer or effects by just pressing s with nothing selected, create a pop-up
    using the same code as that of a pack, and allow the player to assemble that
    block with any shape of their choice and with no effects or scorer"). The
    pop-up IS a pack: `Game._open_shape_pick` puts `items.shape_pick_pack()` in
    `Game.open_pack`, an `OfferPack` with the `components.SHAPE_PICK_PACK`
    marker whose options are a shape component per `Shape.ORDER` entry — so
    `ui.draw_pack_overlay`, `_click_pack`, `pack_option_rects` and the save file
    all handle it unchanged. Its cells lay out in `PACK_SHAPE_OPTION_COLS` (7)
    so the whole catalogue fits on the screen, its footer is CANCEL alone (no
    reroll: every shape is on the table), it keeps 1 whatever Bulk Order says,
    and keeping a shape calls `Game._pick_block_shape` → `_assemble_block(shape=
    ...)`, which builds the plain block (no effects, no scorer, $0) with that
    shape — a Key or Lock still assembles its pair. A pack that is already open
    refuses a second one.
  * A block wearing the **Wasteful** effect is USED with `S` when one other item
    is selected behind it: both are discarded and one random item is drawn from
    the deck onto the block's square (`Game._use_wasteful`). With no
    target the block keeps its ordinary `S` meaning, and with two targets (or an
    empty deck) nothing happens at all. What it threw away leaves a **random
    pack** behind (see the destruction bullet below).
  * A block wearing the **Mime** effect pays twice, once for each trigger an item
    has (user request: "add an item, 'Mime': on collision, draw a block. on use,
    draw a tool (0 targets, 1 energy)"). The COLLISION — the marble hitting it —
    draws a block out of the deck (`Game._mime_draw_block`, fired from
    `_apply_block_score_effect`), so it costs a trigger like any other payoff and
    a Mime with a scorer pays both; the USE is `S` with nothing selected, which
    draws a tool out of the deck for one energy (`Game._use_mime`, priced by
    `components.Ability.ENERGY`). The block IS used up: the use discards it and
    the tool takes its square (user request: "When a block with the 'mime' effect
    is used to draw a tool, discard that block"), so one energy buys exactly one
    draw.
  * A block wearing the **Yeetus** effect runs the marble down (user request:
    "add an effect, "yeetus": when touched, moves towards the marble that
    touched it at 200 px/s for 0.5 seconds, where 200 and 0.5 are its
    magnitudes"). It is the second MOVING block, after the gondola — and the
    first that leaves its lane: a fresh touch ARMS it with the marble that made
    the touch and with the clock it has to catch it (`PhysicsEngine.update`
    writes `yeetus_timer` and `yeetus_target`), and `Game._update_yeetus` walks
    it straight at that marble once a frame, before the frame's block list is
    built, exactly where the cable cars move (see `_update_gondolas`). It never
    overshoots the marble, and it stops early at the geography a gondola's lane
    stops at — a solid block, a locked square's wall, the edge of the unlocked
    board (`Game._yeetus_blocked` over `_gondola_solids`) — or when the marble
    is gone (home, eaten, or out in the void). THE SPEED IS THE EFFECT'S ORDINARY
    MAGNITUDE (2000 px/s at the average, rolled per block and scaled by the
    height bonus) and the seconds are its SECOND one (`MAGNITUDES.YEETUS_TIME`
    in its own slot — see `Effect.MAGNITUDES` / `Block.effective_effect_time`),
    so a Strength on the block moves the speed and the clock together. The
    travel is a float pair from the block's own cell (`yeetus_dx`/`yeetus_dy`,
    floored into the rect like a car's — see `_yeetus_rect`), and all of it is
    undone by `Game._reset_yeetus` when a run is laid out and by the roll rewind
    (`ROLL_PLACE_FIELDS`), so R puts a chaser back on its square.
  * Putting an item down, selling, banking, erasing, destroying or consuming it
    turns that one switch off (`_forget_item`); the rest stay as they were.
  * A click that is not on an item — the void, the bar, a locked square even
    when a Board Unit is owned and the UNLOCK toggle is on — is the single
    "turn everything off" gesture.
* **Everything the player owns can be sold, from the board or from the hand.**
  User request: "I should be able to sell everything on the board except for the
  start and finish blocks, enemies, and props." `B` sells the selected item
  through `Game._sell_selected_item`, and a block STANDING ON THE BOARD is the
  player's item like any other: the sale takes it off the grid, takes the
  inventory copy it was built from with it (`Game._release_block_item`, so no
  ghost is left to be fielded twice) and pays half of what the item it came from
  cost — `Game._item_worth` reads a block's own `resale_price`
  (`rolling.block_resale_price`), never a recount of its parts, so a wall
  assembled out of nothing is worth $0 and still comes off the board. Only three
  things are refused (`Game._unsellable`, which the plain sale, the Death action
  and Toad Juice all read): a START or FINISH block, spare or not (a run needs
  both roles and the shop is not guaranteed to offer another — the matching role
  scorer COMPONENTS keep the narrower "a spare part may go" rule), an ENEMY, and
  a PROP (`is_level_prop`, the level's own furniture and a frontier finish the ALL
  FINISHES trial stands there). The info box's `sells $N` pill and the block's
  own hint report the same number the sale pays.
* **Two copies are two items.** A purchase hands over the OFFER ITSELF (see
  above), so a second copy of the same kind is a second offer on a later shelf —
  a separate item with its own square. Anything that DUPLICATES an offer instead
  (`items.owned_copy`) makes an independent item, and one object is never
  owned twice (`Game.owns_item`, `Toolbox.add`). A placed block and its
  item are the one exception, and they are one existence:
  whatever removes the block for good — selling it, disassembling it, sacrificing
  it to Spirit, a Bomb, Sharp or Satanic destroying it — removes the item too
  (`Game._release_block_item`), so no ghost is left behind to be fielded a
  second time. Counts that read both the board and the toolbox skip an item
  that is standing as its block, so one existence is never counted twice.
* **A spare START block stands beside the Start the board already has.** User
  request: "make start blocks that the player obtains be placed either to the
  left or right of an existing start block." `Game._start_block_seat` answers
  the square one to the LEFT of the reference Start block (the same lowest Start
  the layout centres on, see `Game._layout_origin`), or one to its RIGHT when
  that square is locked, holds a block, or is already spoken for — None when
  there is no Start block to stand beside, or when both neighbours are
  unusable. Every door that hands a Start block over reads it:
  `Game._on_item_gained` (a pack, a grant, a Recognition copy), `_unlock_offer`
  (a purchase moves the offer off the shelf square it was bought on, unless
  that square already IS the seat), `_assemble_block` (a Start block built by
  hand stands beside the Start rather than where its parts lay) and
  `ensure_board_cells` (a Start block that lost its square is re-seated beside
  the Start). A board with no Start block at all falls back to the ordinary ring
  seating (`Game._free_seat`).
* **The Joker raises the height bonus every block gets.** User request: "make
  the 'joker' card have the 'legendary' rarity and make it increase the buff per
  row above the start block that blocks get (which starts at 0.04) by 0.02. for
  example, a block that normally gives +4 mult that is placed 1 row above the
  start block will give 4 * 1.04 = 4.16 mult, but with 1 joker card, it will
  give 4 * (1 + 0.04 + 0.02) = 4.24 mult instead". The card is no longer a
  measured start card: it is a utility whole card (Legendary — and priced into
  the Legendary band at $48, since `Rarity.from_price` is still the one rarity
  rule) whose single magnitude is `MAGNITUDES.JOKER_HEIGHT_BONUS` (0.02, see
  `Card.MAGNITUDES[JOKER]`). `Game.height_factor` adds what the LIVE copies
  carry (`Game.card_magnitude`) to the rate before it multiplies a block's
  magnitudes, so one Joker makes a row above the Start x1.06 and two make x1.08.
  Because the factor is CACHED on the block for physics,
  `Game._refresh_height_factors` runs wherever the card's presence changes: a
  card adopted (`Game._adopt_card`), a hand dealt (`Game.draw_deck_hand`), a
  card returned to the deck (`Game._to_deck`), sold (`_sell_selected_item`,
  `_action_death`), discarded (`_discard_item`) or destroyed at the end of a run.
* **Lucky pays 20 mult, and all four of its numbers are magnitudes.** User
  request: "make the scorer, 'lucky', give 20 mult instead of 130 chips. make
  its 20 mult, 40 cash, and its 0.33/0.11 chance of each, respectively, all part
  of that scorer's magnitude." `MAGNITUDES.LUCKY_MULT` (20) and `LUCKY_CASH`
  (40) join the two chances in `Scorer.MAGNITUDES[Scorer.LUCKY]` (`mult`,
  `cash`, `chance_mult`, `chance_cash`), so a Strength aimed at a Lucky block
  raises the mult, the cash and both odds together. The block pays `score_mult`
  on a mult roll (a blue particle) and cash on the cash roll, reading its own
  magnitudes. Every Random and Lucky match-group card declares those scorer
  numbers as its own magnitude slots too, so its description and payoff read
  the card's rolled channels rather than the catalogue defaults. The
  pre-rolled outcome's first key is `mult` now (see
  `Game._roll_random_output`).
  User request: "make sure that the 'lucky' scorer which has a 0.33 chance of
  +20 mult and a 0.11 chance of +40$, has each number listed (0.33, 20, 0.11,
  40) counted as a magnitude." Every place the numbers are listed now says so:
  - **The scorer PIECE declares them.** `components.item_magnitude_slots` for a
    `Component.SCORER` item returns the scorer's `Scorer.MAGNITUDES` slots (and
    an `amount` slot only when the scorer HAS an amount — Sharp keeps
    `[amount, chance]`), so the Lucky piece bought in the shop declares its four
    numbers instead of a meaningless `amount` of 0: its box writes and underlines
    all four (`magnitude_number_texts`), a Magnitudes row lists them once they
    are raised, and Strength/Cleansing can raise them (they used to refuse it).
    Random's three rewards are declared the same way.
  - **They reach the block.** A block assembled from a piece carries the piece's
    `_magnitudes` (`Game._assemble_block`), and the selection carries them onto
    the placed block (`Game.selected_scorer_magnitudes`, stamped in
    `_place_block_at`, taken back up in `_refund_block`) — so a raised piece
    builds the block it promised and erasing the block does not drop the raise.
  - **The block's HEIGHT multiplies them**, like every other magnitude it
    carries (`Game._scorer_slot_amount`): a Lucky block two rows above the Start
    pays 20 x 1.08 mult and $40 x 1.08, and rolls its two chances at
    0.33 x 1.08 and 0.11 x 1.08 (`_roll_random_output`). Random's three rewards
    read through the same helper. Resonance does NOT reach them —
    `Scorer.RESONANT` leaves Lucky and Random out (a block's own effects scale
    one magnitude, and these are a set of fixed rewards).
* **Quick pays MULT at a rate of its own magnitude per px/s.** User request:
  "make the 'quick' scorer pay mult instead of chips, proportional to the speed
  of the marble when it hits the block (ex. +0.01 mult per px/s the marble is
  travelling when the marble hits it). Make that proportion (ex. 0.01) that
  block's magnitude". `MAGNITUDES.SCORERS[Scorer.QUICK]` is 0.01 a px/s (it was
  0, with the fixed `QUICK_CHIPS_PER_SPEED` beside it; a brief pass at 0.1 was
  reverted — user request: "scorers: quick: 0.01 mult instead of 0.1"), so a
  Quick block rolls the proportion as its `amount` and the payoff is
  `speed x amount` paid into `score_mult` (`Game._apply_block_score_effect`) —
  400 px/s at 0.01 is +4 mult, and the block's height, resonance and an Echo's
  factor scale the rate like any other magnitude. An armed Quick card pays the
  same way at the card's own rate
  (`Game._handle_block_contacts`, `cards._fire_quick_card`), with
  `config.QUICK_SCALE` as the catalogue rate it falls back to. The particle is
  blue.
* **A balance pass over eight cards and three scorers.** User request: "make the
  painting card give 0.7 chips per 1$ of board sell value instead of 3. reverse
  the intangibe card's values: 15 mult per second in a block, 0.5 mult per second
  in a locked board unit. Banker: 0.3 chips per $1 held, where 0.3 is its
  magnitude. attrition: +4 mult per marble spent instead of +2. Pillar: +2 mult
  instead of +1. wrecking ball: +10 mult instead of +3. astronaut: +20 instead
  of +4. scorers: quick: 0.01 mult instead of 0.1. voyager: 0.007 instead of
  0.01. roomy: 1 instead of 2." The numbers are `MAGNITUDES` constants —
  `PAINTING_CHIPS` (0.7), `BANKER_CHIPS` (0.3), `ASTRONAUT_MULT` (now 2, after
  its 0.1s check change),
  `PILLAR_MULT` (2), `WRECKING_BALL_MULT` (10), `ATTRITION_MULT` (4) and the
  Intangible pair `INTANGIBLE_MULT` (15) / `INTANGIBLE_LOCKED_MULT` (0.5) —
  and `Card.CARD_RATIOS` derives from them, so each card's PAYOFF is unchanged
  while its magnitude is the number the user named. Because `Card` is defined
  before `MAGNITUDES`, those lines are written as
  `Card.DESCRIPTIONS[Card.X] = f"..."` assignments after the table (the same
  pattern as Attrition's). Three things had to follow:
  - **Chip rates can be fractions.** `cards._apply_named_card` and
    `components.magnitude_payoff` round `CHIPS_PER_UNIT x ratio x units` to two
    decimals instead of to whole chips, so Painting pays 0.7 a $1 and Banker 0.3
    (a rate that IS whole still pays whole: Trash Can's 20 a discard is
    untouched). A fractional rate reads "+0.3 chips" in the payoff row.
  - **Intangible's two rates are separate magnitudes.** `Card.MAGNITUDES`
    gives Intangible a `locked` slot (0.5 mult a second, unit `mult`) beside
    its `ratio` block rate; `cards._named_card_units` counts only block seconds
    and `cards._apply_named_card` adds the locked rate times
    `inside_locked_time`. Both rates therefore roll, magnify and turn negative
    independently, and the info box states each one.
  - **Fountain's window slides and accepts repeats.** `Game._count_pipe_streak`
    keeps a sliding window of the newest `FOUNTAIN_STREAK_LENGTH - 1` pipe
    touches after each completed group, so touching 1, 2, 3, 4 pays +0.25
    xMult twice — (1, 2, 3) and (2, 3, 4) — and repeated touches of the same
    pipe block still count. Contact with any non-pipe block still breaks the
    streak.
  - **Banker counts dollars.** `cards._named_card_units` (`cash_held`) reads
    `max(0, int(game.cash))` — whole dollars, not tens — and its "Now" row reads
    "$N held".
  The three scorers changed in the catalogue (`MAGNITUDES.SCORERS`): `QUICK`
  0.01, `VOYAGER` 0.007 (so its roll steps are 0.0007, floor 0.0007, range
  0.0014-0.0126) and `ROOMY` 1.
* **Random's three rewards are magnitudes too.** User request: "make the
  "random" scorer's +35 chips, 5 mult or +0.3 xmult all magnitudes of that
  scorer." `Scorer.MAGNITUDES[Scorer.RANDOM]` carries `chips` (35), `mult` (5)
  and `xmult` (0.3), so the reward a Random block pre-rolled pays what the BLOCK
  carries rather than a fixed number: a block doubled by Strength pays 70 chips,
  +10 mult or x1.6. Every Random match-group card declares the same three slots
  and pays its own rolled numbers.
* **Cleansweep fills the board, not a five-slot card area.** User request: "make
  the 'cleansweep' tool, instead of creating 5 cards, fill every empty unlocked
  board square with a random card (item with the unplayable keyword)."
  `Game._clean_sweep_cells` is the one reader of "empty": every unlocked square
  nothing is laid out on (see `Game.ensure_board_cells` — no block, no item's own
  square, no kept spot, no shop offer), read in board order. v1 still spends the
  whole purse and v2 spares it, the cards come from `_draw_random_card_value`
  without repeats until the pool runs out, and the action is refused (nothing
  spent) when the board has no empty square to sweep.
* **The Effective scorer is Epic** (user request: "make the "effective" scorer
  have the "epic" rarity"), so its price sits in the Epic band
  (`COMPONENT_PRICES[(SCORER, EFFECTIVE)] = 46`) — the one rarity rule still
  holds.
* **The juice sprint: bursts, trigger flashes, a bounded screen kick, a rolling
  score and drifting dust.** User request: "Start on the juice sprint, but make
  sure ui effects don't get in the way of the player being able to understand
  where the marble is going and what is getting triggered. don't include
  hit-stop." Every scoring event in the game already comes through ONE door —
  `Game._spawn_score_particle` — so the juice hangs off that rather than off the
  hundreds of call sites: the floating number, then a burst of sparks, a ring
  (and shards, for a destroyed block) in the number's own colour, a short outline
  flash on the block that fired (`Block.trigger_flash`) and a small screen kick.
  The pieces:
  - **`juice.py`** holds the effects and their numbers (`Spark`, `Ring`,
    `Shard`, the per-kind `BURSTS` table, `BLOCK_FLASH_SECONDS`, `SHAKE_KICKS`)
    beside `crt.py`'s own — look-and-feel, not gameplay. `Game.fx_particles`
    holds the live ones (capped at `juice.MAX_PARTICLES`, oldest bursts dropped
    first) and `Game._emit_fx(kind, x, y, color)` throws them; the burst's own
    noise comes from a PRIVATE random stream, so it never shifts the game's
    draws (a seeded test or a replay is untouched).
  - **Which burst** is read off the floating number's colour
    (`Game._score_fx_kind`): green chips, blue mult, red xMult, yellow cash,
    orange points, anything else generic. All the existing spawn sites were
    already colour-coded, so none of them had to change. A bomb (`_blast_bomb`)
    and a fragile break (`_on_fragile_broken`) throw `destroy` (shards), and the
    marble reaching the finish throws `finish` (gold) once per marble.
  - **It stays out of the way, by construction**: `fx_particles` is drawn with
    the board, AFTER the blocks and the fire and BEFORE the ghost of the block in
    hand and the marble (`ui._draw_world_contents`), so the one moving thing on
    screen is always the top layer; a spark starts `SPARK_OFFSET` px from the hit
    (clear of the marble), a ring is an OUTLINE that is gone in a quarter of a
    second, the block's flash is an outline just inside its cell (the shape, the
    scorer colour and the effect icon all still read), and there is NO hit-stop.
    Two tests pin it: the frame with a full burst in the air is pixel-for-pixel
    the frame without one wherever the marble is, and it is NOT the same
    elsewhere.
  - **The kick is the third source on `ui.shake_offset`** (`Game._shake_kick` →
    `ui.kick_amount`), beside the fire and a bomb's bang: a straight line down
    from the hardest kick landed (`juice.SHAKE_KICKS`, at most
    `juice.SHAKE_KICK_MAX_PIXELS` = 3 px — half the fire's hardest throw), the
    hardest wins rather than the last, and a chips hit (or any kind not in the
    table) does not kick at all, so a streak of small hits can never become a
    rumble.
  - **The score number pops** (`ui.ScoreParticle.scale`): it swells to `SWELL`
    of its size in `POP` seconds and settles back in `SETTLE` — a quarter of a
    second all told, on top of its old rise and fade.
  - **The bar's three big numbers roll up** (`Game._tick_score_display`,
    `ui._score_box_text`): chips, mult and total are eased toward what they
    really are at `SCORE_TICK_RATE` (a DISPLAY only — `score_box_value` still
    answers the true number, which is what the target, the fire and the save
    read), and they SNAP whenever the real number went down or the run is not
    being played.
  - **Dust drifts over the board** (`ui._draw_dust`, `ui._dust_motes`): 26 faint
    motes folded out of their own index (nothing stored), drawn over the board's
    empty squares and under everything that stands on it, taking a quarter of the
    camera so panning has a depth. They run on the GAME's clock (`Game.dust_time`,
    counted up by `Game.update`), not the wall clock, so a screen that is merely
    redrawn is pixel-identical and only a played frame moves them on.
* **The juice sprint, part 2: the bar's buttons answer the pointer and a pack
  deals in.** User request: "add hover/press on bar buttons and pack opening
  animations."
  - **Hover and press on every bar button.** `ui.button_state(rect)` is the
    one reading — HOVERED is the pointer on the button, PRESSED is a click being
    HELD DOWN on it (`pygame.mouse.get_pressed`) — and `ui.draw_button`
    draws all three states from one call: the fill brightens under the pointer
    and darkens while held, the border thickens, and the label lifts a pixel on
    hover and sinks a pixel on press (`BUTTON_HOVER_LIFT` / `BUTTON_PRESS_DROP`).
    It never moves the button's rect, so what the pointer clicks stays what it
    sees. All five bar buttons go through it — MAIN MENU, DECK, BUY, UNLOCK and
    HOME — each keeping its own three fills (the green buy, the gold of the
    unlock switch and HOME), and the trial box's CHANGE/DISABLE halves and the
    open pack's footer buttons read the same states. Being a question about the
    mouse rather than remembered game state, nothing here can be left switched
    on by an event that never arrived.
  - **A pack deals its options in.** `Game.pack_anim` is seconds since the open
    pack appeared (`Game.update` resets it whenever `open_pack` changes, and
    `_reroll_pack` clears the token so a reroll deals again); `ui.pack_fade`
    fades the dimmed backdrop up over `PACK_FADE_SECONDS`, then
    `ui.pack_option_progress(game, index)` flips each option face-up in turn —
    one every `PACK_DEAL_STAGGER` seconds, `PACK_DEAL_SECONDS` each, rising
    `PACK_DEAL_RISE` px as it lands. Each option is built on a surface of its own
    cell (`ui._draw_pack_option_cell`, showing only the option's icon and name,
    in cell coordinates) so the deal is one `smoothscale` of it; an option that has
    not begun draws as an empty socket. Once every card has landed the overlay is
    pixel for pixel what it always was. `Game.pack_anim` starts at
    `ui.PACK_ANIM_DONE` so a pack nobody has ticked (a test filling one and
    drawing it) draws fully dealt.
* **The juice sprint, part 3: hover/press everywhere and the mouse parallax.**
  User request: "spread the button hover/press code to pack options, collection
  entries, and every button in the start menu. add a parallax effect that moves
  every element on the screen when the player's mouse is in different positions,
  as if the background, board, and its items are in the far back of the screen,
  with the top bar and marble area hovers over the background (meaning that they
  move less than the background as the player moves their mouse). If a pack is
  open, its pop-up should be shown as in the very front of the screen."
  - **One button reading, spread to everything clickable.** `ui.button_state` /
    `ui.button_fill` / `ui.button_lift` / `ui.draw_button` are the whole of it,
    and every clickable thing now asks them: the bar's five buttons and the
    trial box's halves, the open pack's options (`ui._draw_pack_option_cell`,
    which fills lighter under the pointer, darker while held, and lifts its art
    and lines a pixel), the pack's footer buttons, every collection cell
    (`ui.draw_collection` — hovering a cell brightens it and thickens its border,
    holding a click on it darkens it, and the icon rides a pixel with it; the
    bands the page paints over the top and the bottom are not cells, so the
    pointer over them lights nothing),
    the title screen's UPGRADES / ACHIEVEMENTS / COLLECTION buttons, the save
    slot boxes (`save_system._draw_slot_box`, LOAD / WIPE & NEW / BACK), the
    tab back buttons (MARBLE, UPGRADES, COLLECTION, ACHIEVEMENTS), the PROFILE
    button and its expandable rows (`ui._draw_profile_menu`, current row gold,
    other rows blue, the green `+` row), and the profile dialogs' Keep / Delete /
    Unlock / Cancel buttons. No rect ever moves, so what the pointer clicks stays
    what it sees.
  - **The world slides with the pointer, the bar a third as far, the pack not at
    all.** `Game.parallax_target()` reads the pointer's offset from the middle of
    the window as a fraction of half the window (clamped to -1..1) and scales it
    to `PARALLAX_WORLD_PIXELS`; `Game._tick_parallax` eases `Game.parallax`
    toward it at `PARALLAX_RESPONSE` in `Game.update` (landing inside
    `PARALLAX_SNAP`) so the world glides after the mouse instead of snapping, and
    because it is ticked in `update` rather than read in the drawing code, a
    redrawn frame is pixel-identical and a game that has never ticked sits at
    (0, 0). A pointer that is outside the window, or a window that is not
    focused, asks for nothing. `Game.view_camera()` is the camera everything in
    the world is drawn through — `cell_to_screen` / `screen_to_cell`, the
    background scroll, the blocks, the shadows, the dust, the cables and the
    marbles — and is `self.camera` minus the parallax, so the pan the save holds
    never changes. `Game.hud_parallax()` is that throw scaled by
    `PARALLAX_HUD_PIXELS / PARALLAX_WORLD_PIXELS` (a third of it), and the bar
    and marble column are drawn into a per-pixel-alpha layer of their own
    (`ui._hud_layer`) and blitted that far off centre so they read as hovering
    over the board. Everything that has to stay readable — the open pack's
    pop-up, the shop counter, the info box, the deck, the game-over screen and
    the bottom popups — is drawn on the screen itself and does not move at all.
  - **The game-over screen lists the save's run stats** in two columns
    (`ui.draw_game_over`): runs met/failed, best total, cash, highest score for
    one settled roll (`max_roll_score`), total rerolls used, most cash owned
    (`max_cash_held`), most last-run cash gained
    (`max_last_run_cash_gained`), most energy held (`max_energy_held`), new
    collection discoveries, blocks triggered, items obtained and sold, marbles
    spent, the highest row reached above the Start block, board squares
    unlocked, structures opened and any defeat dice. The records live on the
    save and ride through `save_system`.
  - **Keeping items for the next game**: the KEEP FOR NEXT GAME button opens the
    deck overlay as a picker (`Game.open_gameover_keep_picker`), where one owned
    item — never the free Start block every new game is given — can be chosen
    (`kept_for_next_game`) to carry into the next game in that same save slot.
    The choice rides through saves and starts the next game via
    `save_system.start_new_game_in_slot`, which restores the kept item(s) before
    laying the board out. The Rare **Time Machine** card adds one more kept item
    per copy.
* **The Crystal Pool, Cleansing and Ideas are gone, and an action grant is a
  TOOL grant now.** User request: "remove the "crystal pool" structure and the
  "cleansing" tool. remove the "ideas" scorer and make sure all items that give
  "actions" instead give tools (which is the combined group of the old actions,
  plus the old tools). make sure that the randomized rolls of the "lucky" and
  "random" scorers stay the same for each roll."
  * **`Structure.CRYSTAL_POOL` and `Action.CLEANSING`** are out of every table:
    their numbers (1 and 13) are retired so nothing is ever handed them again,
    the Mirror is the one door left that hands over an action, and Strength is
    the one magnifier (`scale_item_magnitudes` / `_magnify_target` keep working
    through it alone). The levels that authored the pool drop it from their
    lists, and the pool's art, its `_action_cleansing` handler and its codex
    entry went with them.
  * **`Scorer.IDEAS`** (number 12) is out too: it banked idea points that
    converted into a random action, and nothing banks them now
    (`Scorer.RESOURCE_RATE` is Shreds, Rubble and Picky; `Game.idea_points` /
    `idea_run_gain` and the save fields are gone, and a save that still carries
    `idea_points` simply ignores it).
  * **Every "gives an action" is a "gives a tool"**: `components.tool_grant_pool`
    is the combined family (`Action.ORDER` + every tool the player is not given
    at the start), each entry drawn by its own tier, and `Game._grant_random_tool`
    lands it as the item it is — an old action joins the action area
    (`_adopt_action`), an old tool the toolbox. 1000-handed's after-run gift and a
    Brain Loop roll call it; the SHOP counter's loose kind is `Pack.TOOL_KIND`
    (was the action kind) and a RANDOM pack's offer draws the same pool
    (`Shop._tool_offer`). Fixed rewards by name — the Mirror's Recognition and
    Strength, a Fresh Reroll card — are untouched.
  * **Lucky's and Random's dice are the run's own**: `_roll_random_output` draws
    from `Game.run_rng` (seeded from `run_seed`, re-seeded whenever the run is
    laid out again) instead of the global `random`, so their outcome is a
    function of the roll — the same rule Glitch, the 8 ball's retrigger and the
    trial's picks already followed. Replaying a roll (R) or laying the same run
    out again rolls the same luck instead of a fresh one.
* **Player data is local**: `profiles/<name>/…` (saves, `collection.json`,
  `achievements.json`, `metagame.json`, `tutorial.json`), with the active
  profile name in `profiles/current.txt`. The tests redirect all of it into a
  temp folder.

## Tests

```powershell
python -m unittest discover -s tests -q        # 2355 tests, ~75 s
python -m unittest discover -s tests -k concert -q     # just one topic
```

They run headless (`SDL_VIDEODRIVER=dummy`) against a real `Game`, asserting on
behaviour, on the pixels a screen draws, and on the numbers the simulation
produces.

| Test file | Covers |
|---|---|
| `game_test_case.py` | The shared `GameTestCase`: the per-test `Game`, its temp player-data paths, and every helper (clicking, key presses, placing blocks, flying a marble into a block, pixel probes). |
| `test_ui.py` | The HUD, sidebar, panels, info boxes, fonts, popups, particles and the CRT filter. A paired block wears its ID in its bottom-left corner — a portal's number, a Key's and a Lock's — and an unpaired block wears none (user request: "For keys, locks, and portals, show their id in their bottom left corner"). The bar's three plates: the five stat boxes reading cash, the last run's cash, energy, failures and level (the round box is gone — user request: "Remove the 'round' box ui"), the four bars measuring against their own caps (a purse of 300 of a 500 record is three fifths full), the cash and last-run records tracking the numbers they belong to, the nine score boxes (their top row distance, required and time, their middle row chips, total and mult), the big scores turning scientific past a billion while 999,999,999 still reads plainly, every box drawn, and the message line laid out in the screen's bottom-left corner. The FIRE burns up from the screen's bottom edge — flames on the last row and at flame height above it, nothing burning along the top edge any more (user request: "Move the fire, which is currently on the top edge of the screen, to the bottom edge of the screen") — and the SCREEN SHAKE follows it: no shake on a cold board, a throw in proportion to `fire_intensity` and capped at `SHAKE_MAX_PIXELS`, a stronger fire throwing the screen further, the offset jittering inside that throw rather than leaning, and `_present` blitting the finished frame off-centre with the exposed edge cleared (user request: "Add screen shake with a shake amount proportional to fire intensity"). A bomb's blast is the second source of that shake (user request: "add screen shake when a bomb goes off"): it throws a cold board further than the fire ever could, it decays to nothing, and a big fire still takes over once the burst has faded. A block's box states its shape, effects, scorer, its `Keywords` row (every block reads `persistent`) and its trigger limit, then its group. The block-icon test renders every shape, effect and scorer against a real partner of the other two rather than through the 16,000-tile product the three used to be multiplied into — each art branch reads one axis, so each axis is what it walks. The All finishes trial leaves the window's frame the plain board border: it puts finish blocks on the board now, so there is no gold edge to paint. A shop scorer piece's rolled amount is checked as a rolled magnitude, negative included. The ICON CRT filter (`crt.apply_icon`, which a NEGATIVE item's icon wears) scanlines and vignettes its square, leaves no pixel of it unpainted, and bulges a line drawn near the edge inwards at the top and bottom while the middle of the picture stays put. |
| `test_juice.py` | The juice sprint (user request: "Start on the juice sprint, but make sure ui effects don't get in the way of the player being able to understand where the marble is going and what is getting triggered. don't include hit-stop"). The BURST: a scored block throws sparks and a ring in the number's own colour and a block that scores nothing throws nothing; the score colours name their bursts (green chips, blue mult, red xMult, yellow cash, orange points, anything else generic); an xMult hit throws more than a chips hit; every burst dies on its own, a busy board never grows past `juice.MAX_PARTICLES`, and none of them draws from the global `random` stream. The FLASH: the block that fired wears `BLOCK_FLASH_SECONDS` of outline flash, counted down every frame and never below nothing. The ORDER: the frame with a whole burst in the air is pixel for pixel the frame without one where the marble is (and is NOT the same elsewhere), a spark starts clear of the marble, and a ring is an outline no bigger than a cell. The KICK: a scoring hit sets it, it is capped at `SHAKE_KICK_MAX_PIXELS` (below the fire's and a bomb's), a weaker kick never replaces a harder one, a chips hit does not kick at all, it is a straight line down to nothing, it dies with the other shakes, and a cold game with no hit still does not shake. The DESTROY and the FINISH: a bomb throws shards, the finish throws gold once per marble and not again while the marble rests on it. The ROLL: the bar eases chips, mult and total up to what they are while `score_box_value` keeps answering the true number, the other boxes are drawn as they are, a dropped score snaps rather than rolling down, a run not being played shows the true number, and a new game carries no stale roll. The POP: the number swells and settles inside its lifetime. The DUST: the motes are the same field every time, they drift and stay on screen, they take a quarter of the camera, and they run on the game's own clock so a redrawn board stands still. The BAR BUTTONS (user request: "add hover/press on bar buttons and pack opening animations"): a button reads idle, hovered and pressed (a click held down on it, and never on a button the mouse is only near), the three states are three different fills, the label lifts a pixel on hover and sinks one on press, all five bar buttons change their fill in each state, and the trial box's CHANGE/DISABLE halves answer the press too. The PACK: a pack nobody has ticked draws fully dealt, opening one starts the clock, the options deal in one after the next, a card is an empty socket before its turn and a card after, the last card waits for its turn, the overlay is identical once everything has landed, the backdrop fades up, a reroll deals the new options again, and closing the pack puts the clock back. The HOVER SPREAD (user request: "spread the button hover/press code to pack options, collection entries, and every button in the start menu"): a pack option's cell fills (46,46,54) idle, (60,60,72) hovered and (34,34,42) held; a collection entry's fill brightens on hover and darkens on press in both its discovered and locked colours; the title screen's UPGRADES / ACHIEVEMENTS / COLLECTION / PROFILE buttons and the save slot boxes, the ACHIEVEMENTS and COLLECTION back buttons, and (in `test_save_profiles.py`) the profile switcher's rows and `+` row each draw three different fills. The PARALLAX (user request quoted above): a fresh game sits at no parallax, the middle of the window asks for no shift, a corner asks for the whole throw, an unfocused window or a pointer outside it rests, the world slides while `Game.camera` itself does not move, the bar moves a third as far as the world, the parallax glides a step at a time after the pointer and lands on it, a redraw does not move it and draws the same pixels twice, the background scrolls with the world, the bar's own pixels land exactly `hud_parallax` off centre, and the open pack's panel is the same pixels at any parallax at all. |
| `test_shadows.py` | The board's shadows (user request: "add a shadow under and on the right sides of each item and locked square if there is an empty, unlocked board square there ... make the shadow simple, geometric, and composed of 5 shade layers instead of continuous gradient"). The SHAPE: five flat alphas getting lighter away from the item, the depth being five steps, and the cached bands. The CORNER: the staircase that joins the bottom and right bands (each step-square as dark as the darker band it continues, so it fades both ways). The BOARD: a block casting below and to its right (five distinct steps, darkest nearest, stopping after the depth), never shadowing its own square, two items standing together casting nothing on each other, nothing cast into a locked square, a LOCKED square casting onto the open board, an item that is not a block casting too, a block's shadow following the rect it is drawn at (a cable car rides its lane), the corner filled only when both edges are shadowed (one edge alone leaves the diagonal flat across), the window frame staying crisp, and the shadows really being drawn by `draw()` and lying UNDER the items. The SILHOUETTE (user requests: "make the shadows of items be based on the item's shape, not the edges of the unit it is in", "make sure the bottom and right edges or curved surfaces of an item with any shape have a shadow, and are not just reflected over the edges of the unit they are in" and "continuous straight edges should have a continuous shadow. for example, two rects adjacent to each other should have 1 shadow"): the art swept a step at a time and cut out of its own shadow, the fall following the light (never up or left) and stopping at its own depth, a straight edge's band starting flush at its own corner, two blocks side by side (and two stacked) sharing one unbroken band with no seam between them, a spinning block quantising to a 15-degree step, a bordered block cut again, a foe/START/FINISH/NONE face keeping its square, and — on the board — a square block keeping the plain band with nothing on its own square, a circle casting a crescent round its arc (in the corners of its own square and only where the arc reaches the square below, never over its face), a peg casting its own small shadow though it never touches its square's edge, a shelf shadowing level with itself, a spike shadowing down at its base, and a card casting its own face. |
| `test_shop.py` | The shop, prices and rarity, buying and selling (on a shelf a test stocks by hand, since the game deals nothing now), assembly/disassembly, the economy — and the FREQUENCY RULE (`component_weight` is a part's tier weight, a block's odds the product of its parts', a bonus slot's structure drawn by `Structure.RARITIES`, the counter's kinds by `Pack.RARITIES` and the packs it deals by theirs — one table, `Rarity.WEIGHTS`, behind every pool). Gilded's row is checked there too, description included: it quotes the rate it gilds at rather than a fraction (user request: "make 'gilded''s proportion of converting 1/6 of chips into mult 0.2 instead, and make 0.2 its magnitude"). Its action-price test also pins the two upgrade prices: a flat `ACTION_UPGRADE_COST` of $200, and the Expansion's twenty-times multiplier (user request: "make upgrading to the v2 version of the 'expansion' action cost 20x more") being the ONLY one that is not 1. Selling refuses a Start or Finish block outright — spare or not — while an ordinary block, one standing on the board included, sells for half the price of the item it came from (user request: "I should be able to sell everything on the board except for the start and finish blocks, enemies, and props"). And the one-copy rule is gone (user request: "remove the one-copy rule"): a second copy of a card is bought and paid for like any other, and every card and action of the catalogue is on offer whether or not the player holds one. The Lucky row states its 0.33 and 0.11 chances. S with nothing selected opens the shape pop-up — a pack of every shape (user request: "when the player assembles a block with no scorer or effects by just pressing s with nothing selected, create a pop-up using the same code as that of a pack, and allow the player to assemble that block with any shape of their choice and with no effects or scorer"): the pop-up is the open pack, its options are the whole `Shape.ORDER`, keeping Slope builds the plain Slope block (no effects, no scorer, $0), CANCEL builds nothing, its cells fit on the screen in the wide row, it has no reroll button, and it refuses to open over another pack. A rolled magnitude is asserted by what is still true of one (`assertRolledMagnitude`: finite, written at its own precision) rather than by a floor and a cap, and a repulsor rolled over and over never lands on exactly 0 but may land below it. |
| `test_shop_prices.py` | Randomized shop prices (user request: "for each shop, make each offer have a randomized price in the same way that effect magnitudes are randomized. Also make that shop's reroll cost random in the same way ... Display the increase/decrease of the cost of an item or reroll below the item/reroll's original cost ... red if it increases, green if it is lower than normal"). The DRAW: `rolling.roll_price` rolling around the catalogue price inside the documented band, never below $1, staying a whole number of dollars, and leaving a free thing free; every priced counter offer rolling and remembering its catalogue `base_price`, a re-roll taken from that base and never compounding, a free offer left at $0 with no token; the rolled price being what the tile shows AND what the till charges (with the inflation trial still on top). The TOKENS: "(+n)" dearer, "(-n)" cheaper, nothing on an exact or never-rolled offer, whole dollars. The REROLL COST: rolled once when the shop opens and held for the whole shop (the button's label and the cash charged), differing across shops and coming back to `SHOP_REFRESH_COST` when it shuts, a pack reroll charged the ordinary price, and the free reroll and the legacy discount still working. The COLOURS: red up and green down for a PRICE (`ui._price_deviation_color`) against green up and red down for a magnitude. The PAINT: the shop tile and the counter's REROLL button really drawing their token (and drawing none when nothing deviated or the reroll is free), and the info box growing by one line and painting the token under the price. The SAVE: a bought item keeping its rolled price and its base across a load. |
| `test_buff_payoffs.py` | The three payoff cards that FINISH the +BUFF family (user request: "finish the payoff family. These are +xMult, +reroll, and +cash"): their rows (names, comments, the Unusual/Rare/Epic tiers their prices band into, 0 energy, one target, the `consume` word, the stacks they pour, every line fitting the codex box, an icon each, and an action being a legal target); the figures (`0.25` / `1` / `2`) and the one sentence that quotes them; the xMult graft (×1.25 a stack banked at run start, ×1.5 for two stacks on one item, 1.25 × 1.25 across two grafts, landing on the multiplier only when the run settles, and riding a whole card); the Reroll graft (a card per stack, run-granted and taken back by a roll reset, and really dealt at a run's start from the deck); the cash graft (paid in the award and its own breakdown row); and all three riding through a save beside the six they join. The +Cash graft now pays `$20` a stack (user request: "make the +cash action and modifier give the chosen item 20 cash instead of 2"). |
| `test_deck.py` | The deck, the hand drawn from it, buying into the deck and the DECK overlay — including the two boundaries that re-deal: a ROLL keeps the build standing and takes only the hand's non-blocks (`_cycle_hand_between_rolls` / `_return_hand_cards_to_deck` — it keeps every `persistent` item, which is every block and now every card — user request: "make all cards with the unplayable keyword also have the persistent keyword", and a LEVEL sweeps the board but for the START and FINISH blocks (`_cycle_deck`), each drawing the player's `hand_size` (6 at the start, widened by Foresight and the Dealer card). What stands on the board without being DEALT — the role blocks, the run's ball pack and the level's structures — is the "leftovers" a new game starts beside its four tools, and a save carries the hand while the restored level lays its own structures out again. A card is persistent across a ROLL and not across a LEVEL (user request: "make all cards with the unplayable keyword also have the persistent keyword"): `_cycle_hand_between_rolls` leaves it standing on the square the hand dealt it, so its effect is still live for the next roll, while a tool the hand held goes back to the deck and `_cycle_deck` still sweeps the card away. The BALL pack is an ordinary item now (user request: "Currently, ball packs are never discarded. remove this mechanic."): both boundaries take an unopened one off the board and into the deck, where a draw can deal it back, the run is still supplied with a fresh one, and only the MARBLE pack it dealt keeps its square for ever. The SEATING of everything the player GAINS (user request: "Make anything, including items, packs, and structures, the player gets or draws, be centered around the start block (instead of the top row from left to right)."): a free square is the nearest one to the START block, read in rings around it, so a gained item lands in the first ring, the rings fill before the seat wanders, the whole opening hand stands within three rings of the Start (its nearest ring being the level's own structures', which gather round the Start too — user request: "Make structures that spawn in also centered around the start block"), and the level's own cast and furniture keep the squares their plan chose while a player's block or an item holds one. A spare START block stands beside the Start the board already has (user request: "make start blocks that the player obtains be placed either to the left or right of an existing start block"): a gained one takes the square to its left, a second takes the right, both sides taken falls back to the ordinary seating, a board with no Start block seats it the usual way, a BOUGHT one moves off the shelf square it was offered on, and one built by hand stands beside the Start rather than where its parts lay. |
| `test_rolls_and_levels.py` | The two nested boundaries (user request: "Define a 'level' to be separated by when the player presses y ... Define a 'roll' to be separated by each marble rolled ... Reset everything on the board, excluding the start and finish blocks, each level. Between each roll, discard all items except for blocks and draw new ones equal to hand size. After each level, discard all items INCLUDING blocks"): that a roll is one marble and a level is the Y press (the level number and its trial unchanged by a roll, changed by Y); that the build stands between rolls with its spent triggers still spent and a foe's damage kept (every card too, being persistent, while a tool the hand held goes back to the deck), while the hand is re-dealt to the hand size and neither duplicates nor loses an item; that the level boundary clears everything but the role blocks, puts every block's item back in the deck and can deal a block straight back; that a level plays one trial however many rolls it takes; that a rebuilt block starts a new level with its triggers (the level's `reset_run`), that the next level lays its cast out at full health — while an R (a roll reset) is a fresh start for the BUILD too and hands every block its full triggers back, earlier rolls' spending included (see `test_blocks`) |
| `test_new_structures.py` | The nine doors that pay in something other than an item (user request: "add all of them. Make dice tower give 3-4 rerolls and survey stone give 5-10 board units"): their rows (every table, a description and a codex line each, all still free, and each drawing an icon of its own); the currencies (a marble pack from the Spring, 3-4 Reroll cards from the Dice Tower, $20-30 from the Chest — the PLAYER's money, not the run's earnings, so a run start and a roll reset (R, or a board edit of a roll still in flight) both leave it in the wallet (user report: "after I opened a chest, I gained $20. then, after moving on to a different roll, my cash reset from $80 back to $60, which was what I started with") while a discarded roll still hands back the cash IT paid — 5-10 unlocked board squares random off the frontier from the Survey Stone,
opened on the spot with no Board Units handed over); the bargains (the Wishing Well charging its $25 and refusing a player who cannot pay without spending their energy, the Sinkhole swallowing exactly one of the player's items — and refusing one worth nothing, since a $0 item is kept (user request: "Make the 'sinkhole' structure not able to destroy items with a sell value of 0") — the Anvil doubling a block's magnitude and refusing a diamond); the Oracle's two halves (a Card pack for revealing, two Scorer packs and a shattered block for breaking, never the only Start or Finish block); and the Bellows (refused by every tool, opened on the third marble strike — of ONE ROLL, since every roll start hands the count back like the portal budget and the block triggers (user request: "make the 'bellows' structure only give its reward when the marble touches it 3 times on the same roll"): two blows and then a new roll leaves it on nought, and the third blow of a NEW roll does not open it), one pass counting once, a FAST marble that crosses its square in a single frame still striking — because the blow is decided by the path the marble took, not the point it ended on (user report: "bellows can't collide with the marble") — a marble whose body only clips the tile striking too, a marble that leaves and comes back striking again, and its box naming the marble and the count so far, plus the two-space rule a strike obeys: the door's square is the BOARD's, so a panned view leaves the strike zone on the square (and the square the door is merely DRAWN on is not a blow) (user report: "it still works inconsistently, not recognizing collision with the bellows every time")). R puts a bellows the marble opened back on its square as a structure, takes back the pack it dealt and starts the strike count over (user request: "the 'gallows' structure that was unlocked by the marble and turned into a random pack should turn back into its structure"; see `Game._undo_roll_changes`) ? and the door is not left in `spent_structures`, so the layout pass may deal it again. |
| `test_modifier_packs.py` | Modifier packs and the grafts inside them (user request: "add 'modifier packs', which have modifiers in them. add a structure that gives a modifier pack. add all modifiers, the pack, and the structure to the collection"): the tables (a title, a mark, a colour and a price for every modifier KIND, the dealt set being the kit kinds alone while the four curses, the two tiers AND the nine states a +BUFF card pours are not in it — user request: "if there is no difference between the dig gift, reveal gift, fix gift, break gift, chips buff, +mult buff, xmult buff, reroll buff, cash buff (which are all modifiers), and the +dig, +reveal, +fix, +break, +chips, +mult, +xmult, +reroll, +cash (all tools), then remove the modifiers I mentioned because they are duplicates" — each graft's rarity being its price's band, the pack joining `ORDER`/`DEALABLE`/`RANDOM_SOURCES` at Rare with a real base price, and the Reliquary being the pack's door and being offered by a level); the draw (a pack dealing graft items only, a Jumbo pack showing five different grafts out of five and a Giga one repeating, the shares matching `Rarity.WEIGHTS` with the Reusable beating the Version 2, and a Random pack able to hold a graft); keeping one (it joins the inventory, it is revealed in the codex once, and the Reliquary really deals a modifier pack); the pour (a payoff written onto the item and the graft spent, a two-stack graft pouring two, a verb making a block aimable at doors, Reusable/Discount/v2 landing where they mean something, Retrigger adding a trigger, every no-op refused and KEPT, the two tiers climbing the ladder and doubling magnitudes, exactly one target needed, the level's own furniture refused, and the ability/pair/box all naming it); the codex (every modifier of `Modifier.CODEX` is an entry, hidden until kept, with the pack and the door listed, and every entry drawing); and a graft riding through a save. |
| `test_structures.py` | Structures and the tools that open them (the pit, crystal pool, mirror and golem, plus the PACK structures: quarry, shrine, vault, workbench, library, mint, rift and shed — the cabinet and the action pack it dealt are gone, user request: "remove the cabinet structure and action pack", and so is the depot, user request: "remove the "depot" structure"; shovel, flashlight, screwdriver, hammer, brick, match), the wrong-verb refusals, one structure per pack handing over that pack's goods (so every item in the game is obtainable), the golem's combining and the tiers it leaves (golden, then diamond at 4x; two Lanterns make one that draws four and two Concretes one that pays 60 — every item carries an amount; two BLOCKS pair on their scorer alone and the survivor takes one parent's shape at random, both parents' effects and their two scorer magnitudes added up — "Block combination for golems works as long as the scorers are the same" — while a +Chips and a +Mult pair is refused with both blocks left standing), every tool discarded to the deck by its opening (and a reusable one opening structure after structure), the energy stat box (set to the player's max at every roll AND every level change — a spent bar comes back, one left ABOVE the max is set back down, the level's own change hands it over too, an item's bonus lands on top of the refill, a count over the max labels `4/3` and draws its bar in the bonus colour, and a save keeps a count past the budget) — and the Cleansing action. A level's structure is also one of the PLAYER'S items while the level lasts (user request: "make structures also a kind of item that the player owns as part of their deck, but with the keywords 'persistent', and 'temporary': destroyed after moving on to the next level"): it stands free on the level's own square, reads `persistent, temporary`, survives a roll where it is, and is destroyed by the LEVEL boundary (`Game._end_structures` — out of `owned_items`, out of the shop, out of the deck, nothing refunded). With no exceptions either (user request: "treat structures as if the player owns them, with no exceptions. The player should be able to discard structures, destroy structures, and sell structures"): what a door is WORTH is what its opening would have paid, priced as the shop prices that thing (`Structure.worth` — a pack at the size it deals, an action at its catalogue price, a chest's cash, a survey stone's squares at the Board Unit price, a golem or the shop's counter worth nothing, the anvil the graft it grants), so `B` sells one for half of it (three quarters with a Market), Toad juice destroys one, Wasteful throws one away, Death sells one at 1.5x, Recycling sends one back to the level, and each of those spends the door for the level visit so a re-lay cannot deal it back; the sidebar grows a `Sells for` row and the hover hint names `B`. The Library is dealt three times, the Shop twice and the Quarry half again as often as their tiers alone would give (`Structure.FREQUENCY`, user requests: "make the 'library' structure 3x more common. make the 'shop' structure 2x more common" and "make the "quarry" structure occur 50% more frequently"). The CRYSTAL POOL AND CLEANSING are gone (user request: "remove the "crystal pool" structure and the "cleansing" tool"): the numbers 1 and 13 are retired, no door but the Mirror hands an action over any more, the pool is out of the levels that authored it, and Strength is the one magnifier (it raises a block's scorer and every effect, works on a loose effect or scorer, refuses a piece with no magnitude, and magnifies a card that pays a number). |
| `test_structure_tools.py` | The bugs the player reported, pinned down: a tool is never knocked into the deck by another item being placed on it (moving onto an occupied square swaps, building a block on a tool seats it, a load that re-places a structure under one seats it, a round of moves leaves the deck empty), an opened structure stays opened through a board edit, R, T, an unlock and a save round trip (and the next level or a new game gets its own four) — the record names the level's PLAN ENTRY, so a structure the player MOVED before opening it is not dealt again at the square the level authored and no second structure appears beside one still standing (user report: "when I opened a chest and then began a roll, the chest reappeared on the board") — an opened structure turns into its reward and is gone from the player's items, the deck's lists and the DECK overlay (user request: "when any structure is unlocked, it should turn into its reward (a pack, money, etc.) and should not remain in the deck or on the board as a structure"), pressing T leaves the level's props, structures, cast and the player's own squares exactly where they were, opening one hands the reward its square, marks it spent and cannot be opened twice, opening every one costs a tool apiece but destroys none (each comes back to the deck), and every structure draws its own icon inside its tile (14 distinct tiles, art never falling back to the glyph). Its setup starts the save with the trial system OFF, so the level's structure count is the level's own. |
| `test_structure_previews.py` | The selected-tool structure preview (user request: "when a tool that can break, fix, dig, or reveal is selected, change the icon of all structures that can be unlocked with that tool to the icon of the pack that they give when that tool is used on them, and box them in a blue color..."): a selected flashlight previews a pit as a Tool Pack and paints its centre in the pack's colour with a blue outline, a structure the tool cannot open stays unboxed and unswapped, clearing the tool clears the preview, a selected target is still boxed blue over its red role frame, every starter verb tool previews exactly the structures it can open with the exact verb/result `_apply_tool` would use, multi-verb tools preview the first verb they try, non-pack openings (mirror → Recognition/Strength action) still preview and box blue, the marble-opened Bellows is never previewed, a lone selected structure is not an opener, and the pack-type helper covers packs, ball/marble marker packs and trades. |
| `test_verb_badges.py` | The verb chips a door wears in its top-left corner (user request: "in the top left corner of any structure, put an icon that shows whether fixing, revealing, digging, or breaking will unlock it. if there are multiple varbs, put multiple icons"): that every structure gets exactly one chip per verb it answers to, in `Verb.ORDER` (a pit dig then reveal, a mirror fix then break, a one-verb door one chip, the Golem and the Rift all four); that they run left to right out of the corner, stay inside the tile and never sink past its top half; that a Bellows — opened by the marble, not a tool — wears none, and a rect too small for a legible chip draws none rather than squeezing one; that each chip is painted with the light plate and the verb's own colour, that its letter is the one the `+dig`/`+reveal`/`+fix`/`+break` card for that verb wears (`Modifier.VERB_MODIFIERS` -> `GLYPHS`), that drawing the badges changes a door with verbs and changes nothing at all on one without, and that nothing is drawn outside the tile. |
| `test_info_comments.py` | An item's COMMENT, the flavour line under its name in the info box (user request: "in an item's info box, put its comment italicized in quotes directly under its name" — and "delete the instance of where it currently is"): that every catalogue with one answers with it (a card, an action, a tool, a structure) while a block and a block item have nothing to quote; that the `Comment` and `Note` rows are gone from the description AND the text is not among the rows; that the line is quoted and wrapped in the ITALIC face, measured with the font it is drawn with; that the italic role is genuinely slanted while the shared small face stays upright; that the comment is PAINTED in the band directly under the name (its own colour appears there with a comment and nowhere without one); that the group's box, the tier's tag and every row start below it; that the box is taller by exactly the comment and the last row still clears it; and that a comment longer than the box wraps inside it rather than running out of it. |
| `test_info_box.py` | The info box's readings (user requests: keyword rules on hover, the energy/targets boxes in the corner, the tier as a tag, the group's meaning only on hover, and the `(trigger -> effect)` pair). The PAIR: the flashlight reads `(use -> reveal)` and the Concrete `(start -> +30 chips)` (and `+60` when a golem folded two), a block fires on collision with its scorer and effects in the second half (the START block on `start`), actions/tools/packs/structures on `use`, a marble on collision with its own one-clause rule, every item of every kind wearing a well-formed pair whose trigger is the one `components.Trigger.of` answers, the pair no longer shown in the box under a `Triggers` header, and no pair on a readout. The words: the chips and the one-line keyword list come from the same pairs (`Keyword.tokens`), a counted keyword carries its number, the box no longer spells a rule out as its own row (no `Consume`/`Passive` rows, and the rules are not in the text), every word is a chip inside the box with no two overlapping, the rows under them start below the chips, and the box is tall enough for them; a STRUCTURE's box lists its words exactly so — `persistent` and `temporary` among them (user request: "structures are persistent, so show that in their info pop-up") — while hovering a chip draws that word's rule box (its border and text come from `Keyword.description`) while the same box drawn with the pointer elsewhere draws none, and a rule box with no room below flips above its chip and stays on screen. The corner: a tool shows targets then energy, the targets box directly left of the energy box on the box's top row, right against its inner edge and never over the card face; the box is wide enough for them; a brick shows 0 energy, a whole card shows none, an action shows its own (a target-free one reads `0`) and the optional-target one reads `0-1`; an item with no face gives the pair a row of its own above the name; and they are really painted. The TIER: a tag in the tier's own colour beside the card face (never over the corner boxes), right under the name for an item with no face and clear of the group's box, measured into the box, and no longer a `Rarity` row. The COMMENT: drawn italic in quotes directly under the name rather than as the box's last row, and the group box, the tier tag and the rows all start below it. The GROUP: the box carries the family's name and is one line tall however long its meaning is, that meaning is not a row of the box, and it appears only while the box is hovered (`ui.hover_tooltip_layout` in `Group.color`). The PLACE: every box is anchored in the screen's bottom-left corner with a 10px margin (user request), whatever the pointer is doing and however tall its content is, a short item and a long one sharing that corner; and the PIN: the box stays at the very rect it was drawn at while the pointer is inside it (so a chip or the group box can be hovered), an ITEM standing under that corner still wins over the pinned box, a chip under the pointer wins over the item, and the box goes away when the pointer leaves both. The SELL VALUE (user request: "to the right of any item's rarity displayed in its info box, show its sell value"): a second pill one gap right of the tier tag, on its row and inside the box beside both a card's face and a face-less item's name, clear of the corner boxes and the group's box; reading what a plain sale pays (`Game._sell_price`, so Market raises it); worth what its opening would pay for a structure; absent for the four free starting tools, a marble option and the player's last role block, which the game refuses to sell; and drawn in the bar's money colour. A structure's family box never covers the first line of its rule (its badges sit on a row of their own above the name — user report: "In a structure's info pop-up, its group label overlaps with some text"). |
| `test_keywords.py` | The item vocabulary (`components.Keyword`): every word has a name and a meaning, keywords are derived from what an item is rather than stored (a whole card reads `unplayable, persistent`, a free action `consume` and a paid one nothing, a block `persistent`, a structure its verbs then `persistent, temporary` — user request: "add a keyword, 'persistent': not discarded after each roll. give all blocks this keyword, because that is how they behave"), a multi-verb tool uses the verb its structure answers, a consumed tool leaves play and draws its refill, the unplayable Concrete carries and pays its amount (30 chips, or whatever a golem folded into it) and its description reads that number out, and a revealed pit hands over a Tool Pack. The two words about an item's place in the world (user requests: "add a keyword, 'immobile': cannot be moved by the player. add a keyword, 'unique': the player can only obtain one copy of this item. Give the start block both keywords. ... give the finish block the 'unique' keyword. give all props the 'immobile' keyword"): the Start block reads `persistent, immobile, unique` and the Finish `persistent, unique`; every level prop is immobile; a role SCORER component is unique too (it could be assembled into a second block); the Start block refuses to be moved (a click on another square leaves it standing) and so does its item; and a unique role cannot be bought from the shop, kept out of a pack, or copied by Recognition — each door says "unique" and costs nothing. |
| `test_groups.py` | The item groups (`components.Group`): every group is named, explained and coloured, every item kind lands in exactly one group (a card in Cards, an action and a tool in the one Tools family), a block on the board reads as a block, a foe and a prop have their own groups, every description carries the group row, the info box draws that row as a highlighted box naming the family directly under the item's name (its meaning on hover), and the deck overlay lists the collection sorted into families. |
| `test_collection.py` | The codex and the icons: every kind of item has a section (tools, passives, marbles and structures included), every value of every table is listed once, and every CARD and every ACTION is listed exactly once under its own name (the one "listed once" pass those two kinds used to get a test per item for — see the per-item files), the three kinds of CARD standing in ONE Cards area at the top of the codex (whole cards, the match groups, the actions and the tools with nothing else between them), a cell of each kind wearing the family frame (its slot is a RARITY-framed card, whatever kind it is), every entry names and describes its item, and each is revealed by the thing that hands it over (a kept tool or passive, an opened structure, a marble the player is holding, the always-known starters and Vanillas) and survives a reload — a discovery only ever pops up once; every collection cell shows ONLY the item's icon (compact 48x48 cells, closely packed; no name, rarity, group or description text is drawn in the cell), and a click opens the pack-style info pop-up; the family metadata names the Cards family for a card and a match group, the Tools family for an action and a tool (user request: "merge actions and tools into one group, called tools"), and a family of its own for a marble (`Group.MARBLE`) and for a trial; and every tool, passive, pack, scorer, marble and structure draws a picture of its own — no two alike, none blank, with the letter only as the fallback for a value with no art; a marble's cell describes what it rolls like, the tier whose pack deals it and that pack's copies per pick. A marble wears a family of its own (`Group.MARBLE`, user request: "In the collection, marbles are labelled as packs, so fix this") instead of the pack row. |
| `test_tools.py` | The six tools beyond the starters: their catalogue rows (verbs, energy, prices, pack options, amounts — and that EVERY tool is spent by its use, the Reusable modifier being the only thing that keeps one), and each one played — a glowstick opening for no energy and going back in the deck, a pry bar digging and breaking for two energy and being discarded to the deck (and refusing at one), a multi-tool opening any of the four door kinds for one energy (user request: it used to cost the whole bar), a chisel pushing the reward one pack size up (two for a golem-folded one) — and handing over an extra COPY per step when the door holds no pack (two Recognitions from a mirror, three from a golden chisel) — a gilding cloth handing the reward over golden (every option of a pack), and a wrecking bar taking the breakable neighbours with it while leaving a reveal-only one standing (and spending what it sweeps for the level visit). Plus the golem folding two chisels but not two glowsticks, the sidebar's Magnitude and Sweep rows, the collection entries, the icons and the amount riding through a save. And **Sheer Luck** (user request: "add a tool, 'sheer luck' (epic). break or fix for 0 energy"): its row (name, break + fix, 0 energy, a price in the Epic band so `Rarity.of_kind` reads EPIC, in the catalogue and in a Tool Pack but not the starters), its keywords (`break, fix` and NO fate word — user request: "remove the 'consume' keyword from the sheer luck card") and its line, that a free tool can never be made reusable, an icon of its own that no other tool shares, opening a break door (a mirror, for Strength) and a fix door (a shrine, for an Effect Pack) for no energy and going back in the deck, and being refused and kept by a dig-only door. |
| `test_modifiers.py` | The modifier system (`components.Modifier`): every kind is named, explained and coloured, stacks are counted the way they are read (a permanent one never runs out), and the states the game already had are now modifiers — a golden and a diamond item are a `Quality` seen through `Modifier`, a token's runs left are its `token` stacks (and survive a save), one `retriggerable` is one extra trigger, `v2` is the action's version, and a switched-off card is `disabled`; plus the five new tools: an excavator opening any door for nothing and packing Dirt into the DECK (the one by-product that can never be used), a pickaxe digging and striking a temporary Spark **onto the board**, where the very same build phase can pick it up and open another door (user request: "when a card creates another item, that item should be on the board unless stated otherwise"), a spark revealing for nothing and burning out, a vodka putting 3 stacks of *forgotten* on a card and going back in the deck, and the clocks — a forgotten card is not drawn until its stacks wear off, a temporary item is destroyed when the run is committed and leaves NO pack in its place (user request: "when a temporary item is destroyed because it has the temporary keyword (destroyed after the level), don't create a pack in its place"). Each forgotten stack in the deck pays a random Random-Pack item a run (`Game._grant_forgotten_items`, user request: "for the total amount of stacks of the 'forgotten' modifier in the deck, give the player a random item (a random selection of a Random Pack)"), counted before the stacks wear off, and vodka's own line says so. |
| `test_wasteful.py` | The Wasteful effect: its catalogue row, using it with one other item to throw both away for a draw from the deck, and its refusals. |
| `test_yeetus.py` | The Yeetus effect (user request: "add an effect, "yeetus": when touched, moves towards the marble that touched it at 200 px/s for 0.5 seconds, where 200 and 0.5 are its magnitudes"): its catalogue row (appended last, priced just under the other moving block and into the Rare band, its description stating both figures), BOTH numbers being its magnitudes (the speed rolled like every effect's, the seconds a slot of the block's own — `Effect.MAGNITUDES` — with a Strength moving the clock and the height bonus scaling it), and the chase itself: a fresh touch arming it with the marble and its clock, the travel at its own speed for its own time with the cell it is stored under never changing, homing in on the marble whatever the block's arrow says, never flying past it, stopping at a solid block and when the marble is gone, the chase running in the real frame loop, a run laying every chaser back on its own square, and the roll rewind putting it back (see `ROLL_PLACE_FIELDS`). |
| `test_mime.py` | The Mime effect (user request: "add an item, 'Mime': on collision, draw a block. on use, draw a tool (0 targets, 1 energy)"): its catalogue row (appended last, priced a tier above Wasteful), the match group it joins, the pair reading `(collision -> draws a block)` rather than its own name, and the ABILITY row it wears (`DRAW_TOOL`, the only ability that prices a use its item kind would never charge for). The COLLISION: one block drawn per trigger out of the deck (a raised limit draws again, a retriggered block draws again), a scorer on the same block still paying, an empty deck spending the trigger anyway, and nothing but a BLOCK ever dealt. The USE: a tool drawn for one energy, the block then DISCARDED with the tool taking its square (user request: "When a block with the 'mime' effect is used to draw a tool, discard that block"), so a second S finds no block to use, refused (spending nothing) with no energy or no tool in the deck, a placed block dealing onto its own square, and fired by the real S key. The BOX: the corner boxes reading `0` targets and `1` energy, the generated ability row, and the hover hint. |
| `test_deck_cards.py` | The four newest cards. Eyeball: its row (1 energy, one card), using it opening the deck as a PICKER (through the real keys and mouse too), the card you click being the one drawn, the action and its energy spent exactly once, a backed-out look costing nothing, its refusals (no energy, no card in the deck, a tool clicked instead of a card), and a folded one taking two picks. Deep Pockets: a pack on the board for a structure pulled down (its square marked spent, the wrecked structure NOT revealed, and no structure dealt back onto that square), a pack still made with nothing left to pull down, and out of energy refused. Nasty Cocktail: nothing for a plain one (kept, not wasted), TWO energy a modifier kind (stacks are not kinds, v2 counts — user request: "make the 'nasty cocktail' card give 2 energy per modifier instead of 1"), double for a folded one, and no energy of its own. Smelly Socks: its two-currency row, its chips and mult at the start of every run (twice for two copies, nothing when the trial cuts it), and its cost — a card drawn with it going back into the DECK rather than being destroyed, ready to be drawn again, and never taking a part or a tool. |
| `test_item_rarity.py` | Every item's rarity (see components.Rarity): every kind of item — card, action, tool, passive, part, pack, structure, TRIAL, block, token — has a tier, and the tier is the price's tier (the bands reproduce `Card.RARITIES` exactly); nothing Common costs more than anything Unusual inside a kind; the two kinds that write their tier down (a free structure, a size-priced pack) cover every value and spread over several tiers; an item instantiation of each kind reports its own tier; a block wears the tier of its parts and a token its block's; the level's own things have none; a PORTAL is Rare — its $42 part sits in the Rare band and reads Rare through `Rarity.of_kind` (user request: "Make portals have the 'rare' rarity"), and the EFFECTIVE scorer is Epic (user request: "make the "effective" scorer have the "epic" rarity"); every item states its tier in the sidebar (just before its group row); and the codex prints each entry's tier in the tier's colour, for every kind of entry. |
| `test_rarity_frequency.py` | Every DRAW of a rarity-bearing pool follows the tier's frequency (user request: "for everything that has a rarity, make things with higher rarities occur less frequently. These include but are not limited to trials, structures, etc."): that `Rarity.WEIGHTS` falls from 1 to 0.2 along the tiers and an unreadable tier is weighted as Common; that no kind keeps an odds table of its own (no `WEIGHTS`/`OFFER_WEIGHTS`/`SHELF_WEIGHTS` on a card, pack, structure, trial, modifier or part — the tier IS the frequency); the observed tier shares of a built block's shape, its effects, a handed-out scorer, the SCORER half of a card offer and an effect a blessing adds, each measured against `rarity_weights` (the scorer half and the blessing used to be drawn flat — a Legendary effect came up at four times its share); that a match group is drawn through `rarity_weighted_choice` and all 26 still come up evenly; and that a blessing adds only effects the block does not already have, never a Portal, and nothing at all once the block wears every effect. |
| `test_reusable.py` | The rule "items that are not reusable should be discarded after use": the word itself (one word, meaning "does not discard it"), the FATE being every usable tool's whatever its tile says (a brick still discarded to the deck, a reusable match still staying in hand, and `Keyword.survives`, the modifier alone, the question the game asks) while the WORD `consume` is only on the free ones — a brick, a glowstick and a spark say it, every tool that charges energy says nothing about its fate, and the Excavator (free, but its own line says what a use costs it) stays quiet — and no item claiming both words, and a FREE item never wearing `reusable` however the modifier got there; a used action leaving through the discard door and counting towards the Trash Can, a reusable action staying in hand, being usable again, still paying its energy, and turning the selection over — while a free one is refused the modifier outright (`can_be_reusable`), the Lantern and the Reroll being SPENT for being free; a one-shot tool marked reusable surviving its use; an action a pack handed over counting as a discard, and staying armed when reusable; a reusable card surviving a save and a load; and what the sidebar says (the `Keywords` row for a free and for a paid tool, a paid tool gaining `reusable` from the modifier, and an ability line that no longer claims the card itself is spent). |
| `test_reroll.py` | The Reroll card and the mechanics that deal it: its row (0 energy, one structure, its line stating its own draw), structures being a target for it (and for Death, which sells one, and for any card that takes any of the player's items — user request: "treat structures as if the player owns them, with no exceptions"), the structure turning over ON ITS SQUARE (keeping its plan entry and its level flag, spending nothing), the card discarding itself and drawing into the square it gave up (its magnitude doubling for a folded one, and an empty deck still rerolling), its refusals (no structure, nothing left to turn it into), the free refresh — used bare it re-deals the open pack or the counter at no cost and is destroyed, the card being FREE so a REUSABLE added straight onto it changes nothing (it is spent, prints no word, and no "stays in hand"), and with nothing open it is refused and kept — the reroll being written into the level's plan so a fresh layout, an extra deal or a save round trip cannot undo it, Fresh dealing a card per hit (a block or a card), Brainstorm dealing 2 (4 upgraded), the dealt card reaching the codex, a Reroll growing the Tesseract, and the run ledger — a roll reset takes back the cards the run dealt, a used one is not un-spent, and a CONTINUE (or a bought Brainstorm) keeps them. A Fresh hit's cards are the ROLL's: R (and it alone) takes the card back off the board and out of the run's ledger (user request: "When the player resets the run, make sure to reset EVERYTHING that the marble affected"). |
| `test_resonance.py` | Rule 1, effect resonance (user request: "make effects scale the scorers of the block they are on based on their magnitude"): the two numbers it reads from `config` (the share and the floor), a plain block / an average roll / an on/off effect / an unrolled block all resonating at exactly 1.0, a strong roll scaling the payoff up by `RESONANCE_SHARE` × its deviation and a weak one down, several effects adding up (and a strong and a weak one cancelling exactly), the factor never dropping under `RESONANCE_MIN`, and an on/off effect neither helping nor hurting; then the factor landing in the payoff — chips, mult, cash (as whole dollars), an xMult scorer multiplying by the resonant factor, a per-unit scorer (Cluster) scaling its rate, a count payoff (Parts) left alone, and the payoff never going negative; and the catalogue/text side: which scorers are `Scorer.RESONANT` (no count-payer, fixed-reward scorer or enemy is), a resonating block's sidebar saying what its effects do ("x1.25 — its own effects scale the payoff (30 -> 37.5)"), an average block saying nothing, a count scorer saying nothing however strong its effects, and a token reading the same; and Gilded, which joined the list when its conversion became a rolled rate rather than a fixed sixth (see the Gilded bullet above). |
| `test_abilities.py` | The `Ability` table: every row has a name, needs, cost and a real handler; an item's ability is derived from what it is; `S` dispatches through it (and falls through to assembly when nothing can fire); the sidebar prints the same contract. |
| `test_toolbox.py` | The inventory: selection, assignment and clicks on the board. |
| `test_board_items.py` | Only blocks being physical, selecting items on the board, assembling there, selling a card from its square, and the save round-trip. |
| `test_inventory.py` | The board as the inventory: the layout, one square per item, the stash when the board is full, moving items, and the card area taking any number of cards. A structure is never handed a square of its own choosing (its square is the level's, see `_place_level_structures`), so it can never take the free square an unlocked one was opened for. |
| `test_cards.py` | Cards: whole cards, composed halves, the card area, and the named cards' measured end-of-run payouts (the Trash Can counts what the run discarded; the Explorer is not one of them any more — it pays mid-roll, see `test_runs`). The Tesseract's saved reroll factor is banked for the run's end rather than multiplied into the base mult (user request: "make all unplayable cards that give xmult apply their xmult at the end of the run"). The card area holds any number of cards, and an action the 1000-handed card hands over after a run always lands, however many are already owned (user request: "make the player able to have infinitely many actions"). A granted card's rolled magnitude is checked as a rolled magnitude (finite, at its own precision) rather than against a floor. |
| `test_card_board.py` | Unplayable cards only act while they are on the board (user request: "make the effects of unplayable cards only apply when they are on the board"): a Joker waiting in the deck pays its +4 to nobody and pays it once dealt onto a board square, `_has_card` / `_card_count` / `card_magnitude` / `_card_activations` answer 0 for the deck and the full figure for the board while `_owns_card` stays true in both, a card in the deck stops driving its passive rule (Mineshaft's cheaper units, Coupon's discount, Market's resale), Card cutter still silences a card that IS on the board, a Blueprint copies no decked neighbour (and copies an on-board one), a collision card pays nothing until it is on the board, `draw_deck_hand` is what deals a card into paying, a passive item (Concrete) pays only on the board, a graft on a decked card pays nothing until the card is dealt, and the Dealer widens the hand it is held in (the hand size is read before the hand is swept into the deck). |
| `test_scorers.py` | Each scorer's payoff, description and shop availability — including the Whistle, which pays in triggers: the collision hands each orthogonally adjacent block one more trigger to spend (diagonals, roles, a bare block and an enemy gain nothing), the extra trigger is spent this run only (the limit is untouched) and it really does let a spent neighbour score again, both from the block and from a (group x Whistle) card. The Summit measures from the player's START block rather than from the board's bottom row (user request: "Make the 'summit' scorer give some amount of mult proportional to how many rows higher that it is located than the bottommost start block, not the 'bottom row'"): a Summit block pays for the rows between it and the LOWEST Start block (`Game._summit_reference_row`), nothing on the Start's own row and nothing below it, follows the Start block when the player moves it, falls back to the board's bottom row when the board has no Start block at all, and its live payoff row names the rule ("0.75 x 6 rows above the lowest Start block"); a Summit CARD reads the same measure through the game, so the two halves can never disagree. The Effective pays its own magnitude in xMult for EACH real effect on its block (user request: "make the 'effective' scorer give +0.4 xmult for each effect its block has"): one effect is ×1.4, two ×1.8, four ×2.6, a plain wall (Effect.NONE only) pays nothing with the trigger still spent, a rolled magnitude changes the rate per effect, the live payoff row counts the effects ("0.8 xMult (0.4 x 2 effects)"), and an Effective card banks the same factor. The Echo's magnitude is the FACTOR its copy is paid at (user request: "for echo blocks, make their magnitude affect how much the magnitude the scorer they are copying is multiplied by. For example, if I use strength on an echo block and it copies a +mult block that gives 4 mult, the echo block should give 1.5 x 4 = 6 mult. make the echo's magnitude an underlined 1, which means it multiplies the magnitude of the scorer it is copying by 1"): a plain echo copies a +4 mult block for 4, ×1.5 pays 6, ×3 pays 12 and ×0.5 pays 2, a block with no amount at all (an old save) still echoes at 1, the factor never rolls below 1 (it is a `MULTIPLIER_MAGNITUDE`), an echoed COUNT is not scaled (a Parts block still banks its one component), and the box states the factor with its number underlined ("multiplied by 1 (0)"). Then Packed, which pays in energy instead of score: a touch banks 1 energy and unlocks no square, the bank is paid into the bar the moment the roll ends (and the roll's message says so) ON TOP of the whole bar that boundary hands back, so a spent bar still pays out one past the max; a taller magnitude banks more, R hands the roll's energy back out of the bar before replaying it (a reset never mints energy, and it takes back only the payment of the roll it replays — an earlier roll's was already wiped by the refill), a new run banks nothing, and the flat (match group x Packed) card banks exactly what the block does (user request: "make the 'packed' scorer give the player 1 extra energy on the next roll"); and Gilded, whose magnitude is the rate it converts at (user request: "make 'gilded''s proportion of converting 1/6 of chips into mult 0.2 instead, and make 0.2 its magnitude") — 0.2 of 60 chips pays 12 mult, a rolled rate pays its own rate rather than a sixth, and the live row reads it back as "Gives +12 mult (0.2 of 60 chips)". The Bomb goes off on contact (user request: "make the 'bomb' scorer detonate immediately when the marble touches it"): the touch itself opens the 1-cell ring around the block and destroys it mid-roll with nothing primed for the run's end — while a cell a bomb CARD primed still blasts when the run finishes, through the same `Game._blast_bomb`. That blast also shakes the screen (user request: "add screen shake when a bomb goes off") and the squares it opens are the roll's, not the level's: a bomb opens the ring, R locks every one of them again and the bomb is back where it stood (user request: "when a bomb has gone off and the player presses r, undo the board squares it unlocked"). Sharp's break chance (0.25) and Lucky's two chances (0.33 and 0.11) are `Scorer.MAGNITUDES` slots, so scaling a block moves the odds it rolls at — and so are Lucky's two rewards now (user request: "make the scorer, 'lucky', give 20 mult instead of 130 chips. make its 20 mult, 40 cash, and its 0.33/0.11 chance of each, respectively, all part of that scorer's magnitude"): a mult roll pays `score_mult` and a cash roll pays dollars, either, both or neither, and the outcome is pre-rolled once per run. A Quick block pays MULT at a rate of its own magnitude per px/s (user request: "make the 'quick' scorer pay mult instead of chips, proportional to the speed of the marble when it hits the block (ex. +0.01 mult per px/s ...). Make that proportion (ex. 0.01) that block's magnitude"; a brief pass at 0.1 was reverted — user request: "scorers: quick: 0.01 mult instead of 0.1"): 2000 px/s at the catalogue rate is +20 mult and no chips, a block that rolled 0.03 pays 30 for 1000 px/s, and a faster marble always pays more. Random's three rewards are its own magnitudes too (user request: "make the "random" scorer's +35 chips, 5 mult or +0.3 xmult all magnitudes of that scorer"): the block declares `chips`, `mult` and `xmult` slots, and a doubled block pays 70 chips, +10 mult or x1.6 on the branch it rolled. Lucky's and Random's dice are the run's own (Game.run_rng): a hostile global random changes nothing, the same run lays its rolls out the same way, and a roll reset (R) replays the same Lucky and Random outcomes. The IDEAS scorer is gone (user request: "remove the "ideas" scorer"): nothing banks idea points, the resource rate is Shreds, Rubble and Picky, and the game carries no idea bank. And what the marble DESTROYS for good comes back on R (user request: "When the player resets the run, make sure to reset EVERYTHING that the marble affected"): a BOMB that went off mid-roll and the BlockItem it was built from are both back on the board and in the inventory, a SATANIC block that died takes its item back with it and un-counts the break, and a roll reset rebuilds a fragile block the marble shattered and re-closes a LOCK its Key opened (`_take_roll_marble_state` carries `shape`, `_fragile_shape` and `locked`). An Echo factor rolls like any other magnitude (under 1 and under zero ? its old floor of 1 is gone), a Voyager rate may roll negative, and the grant paths roll magnitudes without a floor or a cap. Every resource scorer's pop-up says when it banks (user request: "in each one's info pop-up, say that its points are banked each level, not each roll"): Shreds, Rubble, Picky and Parts each end their description — the scorer row on a block or component, the info box, and a card's own text — with "Banked each level, not each roll" (`components.resource_bank_note`), no other scorer says it, and every one of the four still fits the codex's five-line box. |
| `test_blocks.py` | Blocks: shapes, effects, triggers, portals, keys and locks, borders, placing one with `_place_block_at`, and rotating a placed block IN PLACE (select it, press A, click it again: a move to the same square that keeps its parts and the triggers it has spent, leaves nothing to set down after a full turn, still needs A before a click switches the block off, and says how on the A key — user request: "the player should be able to select a block, rotate it, and then place it back down in the same place"), and the keys around a finished run (user request: "only allow the player to restart the roll. The only thing r should do is restart the roll, and the only thing y should do is move on to the next level"): no key and no click undoes a settled run — E is unbound, R says there is nothing to reset, and a click continues instead of placing — while Y gives the level up and lays the next one out in ONE press. A portal's reach is a magnitude in ROWS (10 at the average, rolled per pair, spoken by its description, and carried by a shelf offer) — user request: "add a restriction to portals: they don't work if they are more than 10 rows apart, where 10 is a magnitude". A run deals every block its triggers at `reset_run`, and so does a ROLL reset: `_refill_block_triggers` hands back the full count, earlier rolls' spending included (user request: "on restarting a roll by pressing r, refill all block triggers"). A portal pair's travels are the ROLL's, not the level's (user request: "portals should be able to teleport a marble 100 times per roll, not per level"), and there are 10 of them a roll now (user request: "make the "portal" effect have a max of 10 uses instead of 100"), which the effect's own line states too: `_refill_portal_uses` hands them back at the level's first roll, at every later marble of that level (with the level number unchanged, so no layout was re-dealt), and when a roll is restarted. And the SALE of a block standing on the board: `_assemble_block` with nothing assigned builds a random-shape wall worth $0 (S with nothing selected opens the shape pop-up instead — see `test_shop`), and `B` on it sells it where it stands — off the grid, its inventory copy gone with it, $0 paid for a wall built from nothing and half the item's price for one that cost money — while NO Start or Finish block, spare or not, may be sold (user report: "If i just press s to assemble a block with a random shape, no effect, and no scorer, I can't sell that block when I should be able to. I should be able to sell everything on the board except for the start and finish blocks, enemies, and props"). The random effect count averages `AVERAGE_BLOCK_EFFECTS` = 0.9 (a quarter plain walls, then 1/6 for each further effect — 60% of the 1.5 it was, user request: "make blocks from block packs have 60% as many effects on average"). A LOCK the marble's Key opened closes again on a roll reset (see `_take_roll_marble_state`). A portal's reach (in rows) and a shelf portal's rolled reach are checked as rolled magnitudes, negative included. |
| `test_runs.py` | A run's life: scoring, cash, marbles, trails, the VISITED board-unit map (the Explorer card's per-roll ledger: a unit recorded once however long a marble sits in it, every unit the marble's BODY reaches into rather than the one its centre sits in, a clean map at every roll boundary — user request: "a board unit that no marble has been in for that roll"), the card itself (user request: "Make the 'explorer' card give +0.2 mult when any marble visits a board unit that no marble has been in for that roll, where 0.2 is a magnitude"): +`EXPLORER_MULT` a new unit with a popup, one payment per unit however often it is re-entered, shared across marbles so a second marble's old ground pays nothing, nothing without the card and nothing from a Card-cutter-disabled one — and the run cycle. The magnitude roll has no cap and no floor any more (user request: "remove the cap on magnitudes and allow them to be negative"): a roll may be negative (about 2.12% of them, matched against the Cauchy mass), a multiplier may roll under 1, and the old floor helpers are gone ? while a PRICE keeps its +/- 80% cap and its $1 floor. |
| `test_run_start.py` | When a run starts and when its level is loaded: a marble exists only while the run it plays is in flight (T releases one, R / an edit takes it away), a brand-new game already has its level, and starting or restarting a run never moves the level's props, structures or cast (and puts a damaged enemy back at full health on its own square). Then where the START block stands (user requests: "In endless mode, make the board start with a 5x5 grid of unlocked board units, and make the start block start in the center of this square. In adventure, make the start block be fixed in a different part of the level map for each level"): an endless save opens exactly a 5x5 patch with its Start block on the patch's centre square, an adventure level fixes the Start inside its own map, eight levels running fix it in eight DIFFERENT places, the anchors cycle with the level number, and an R and a load re-lay the same level without moving it. A brand-new game is laid out TRIAL-FREE here (`trials_enabled` off before the save starts), because a trial that changes the level's furniture would make these counts depend on a draw. |
| `test_marbles.py` | The marble COLUMN and the packs that fill it: the rarity ladder (a pool per tier, a marble named after the tier it enters at, more choice and fewer copies as the tier rises), a ball pack offering one marble pack per rarity and a marble pack dealing only its own tier's marbles at its own copy count — every kind in a tier's pool being dealable (user report: "I cannot obtain the antigravity ball through common marble packs": the options are a DRAW from the pool now, not its first few types in table order), a Common pack's three options being three different kinds, and a short pool repeating its types at random; the ball pack a run deals onto an unlocked square; keeping a rarity putting that marble pack on the board, and keeping a marble adding its copies to the column; the COLUMN — fifteen roomy slots standing the tray front-first in a COLUMN in the screen's bottom-right corner (a slot big enough to see the marble, the tube taller than it is wide, the front slot the bottom one), a marble loaded from any slot into the front one (the one it displaces handed back to the tray, so nothing is lost), a roll releasing the front marble, the column's slots described on hover, and the ORDER being the player's to set by dragging a marble along it (a drag along the row shuffling the ones it passes back, a marble dragged to the front slot becoming the next roll, a reorder creating and losing nothing, a release outside the column putting the marble back, nothing draggable while its marble is in flight, and the real mouse press/motion/release reordering the stack); the roll — T releasing the one at the bottom, a roll that comes home keeping the run alive with its damage standing while the marble above it drops into its place, running out of marbles ending the run as a loss, R resetting the last roll and keeping its marble in the hole while putting every foe back where the roll found it, and R bringing back the hand the roll was played with — a roll's end re-deals the hand, so the redraw's cards go back to the deck and the discarded ones return to the squares they were drawn to (user request: "when the player presses r, undo the items that were discarded and redrawn") — while ending that roll again draws the very same hand (user request: "make the items that the player draws after the end of a roll be fixed, so that if the player resets the roll and reaches the end of it again, the same items will be drawn, preventing the player from being able to draw any item they want"): the roll boundary deals on the roll's own dice (`_roll_hand_rng`, the run seed mixed with the roll's index), so a replay is the same hand and the run's next roll is a fresh one, and R handing the roll's marble back (keeping the hole's); the bottom slot and the score the rolls banked riding through a save, a ball and a marble pack round-tripping as themselves, and a save from before the tray being dealt `MARBLE_START_COUNT` of its chosen marble; the UI — both packs' rule lines, every new tile drawing, the column's fifteen slots floating in the bottom-right corner without touching another plate, a marker pack never claiming a shelf pack's size, and a DISPLAYED marble (a codex cell, a pack's option, the ladder's preview) wearing one fixed colour — the head of its type's palette — on every frame and turning slowly with the clock instead of flickering; and the ACCOUNTING: the tray, the front slot and the run's spent list always adding up (a roll spending exactly one marble, a roll that cannot start spending none, rolling and resetting over and over, R pressed twice, a board edit (which resets the roll in flight and nothing else, and leaves a roll that has already ended at the finish alone — user request: "When I press 't' and the marble reaches the finish, and then I move an item, do not reset the roll" — which now covers assembling a block, disassembling one, every kind of sale and the Death action's sale, while a refused sale resets nothing; user request: "when the player assembles or disassembles a block or sells anything, reset the roll") and a give-up all leaving the count untouched, and R through its key never throwing the run away, with no key restarting a level once its result has settled); and an ENDLESS save's marble packs being worth half as many marbles, rounded up (user request: "In endless mode, make marble packs give half as many marbles, rounded up"): the tiers' 5/4/3/2/1 reading 3/2/2/1/1 through `Game.marble_pack_grant` while an adventure's are untouched, an endless pick really growing the tray by one where an adventure pick grows it by two, Satoru Gojo doubling the halved figure rather than the tier's, the pack's rule line and both `Copies` rows and the overlay's lost-marble warning stating the halved number, and the ball pack's picks — the top one's two marbles — not being halved at all; and WHAT EACH MARBLE DOES (`components.MARBLE_STATS`): the steel ball heavy and dead, the feather ball light and blown about, the boulder half again a marble's size, the super ball gaining speed on a bounce, the antigravity ball hanging until its field runs out and being THROWN out of the Start block, the ghost ball re-phasing on a blow, the gum ball sticking once and springing off, the glass ball paying triple then shattering (and a roll left with no marble ending itself), the blunt ball shaving a tenth off its chips and mult (×0.9 each, which Blunt Instrument also applies) where a plain marble has both halved, the loaded ball paying twice every third block, the splitter ball halving itself once — and every one of the twenty drawing a look no other marble has; and the REWIND LOCK (user request: "when anything that the marble cannot affect is changed (ex opening a pack, using a tool), then don't allow the player to reset the roll"): opening a pack, using a tool and using an action each closing R with a message naming the change, a purchase closing it too, a REFUSED use leaving it open, and the next roll opening it again; and while the marble is STILL ROLLING (user request: "the player should always be able to reset when the marble is still rolling. if the marble is rolling and the player does anything at all to modify the board, then reset the run"): the reset never being refused, and opening a pack, using a tool, using an action or buying something mid-roll each resetting the roll there and then (marble back at the front, the roll's marble un-spent) while the change itself stands, with a refused action leaving the roll rolling. |
| `test_modes.py` | The two modes a save can play. The data (two modes, adventure as the default, and only an endless wave being endless); adventure still playing its authored level; an endless save having no level (no props), its `cells` being exactly the unlocked board, the board conserved across runs (and a Board Unit still growing it), four random structures on unlocked free squares and no foes at all, a new run rolling a new wave, a roll reset keeping the one it was dealt, the wave surviving a save and a load, a save from before the modes reading as adventure, a foe whose square is taken moving instead of vanishing, Picky's structures being any kind, the readout drawing, and the endings staying the ones adventure plays; and the RUN being rolled marble by marble — it passing on its score (exactly on the target passing, a miss failing), settling only once the column holds no marble, a roll that comes home leaving the run running so T releases the next marble at once, and each marble's payoff adding to the ones before it (100 then 200 reads 300) — plus the new-save screen's picker (both buttons, the chosen mode reaching the new save). |
| `test_fight_cards.py` | The five cards that reach the fight, the energy budget and the packs: their catalogue rows and the numbers generated from MAGNITUDES, and the Lacquer's one-version action row; Bounty paying per kill (per copy, nothing without the card, and rolled back by a restart); Blunt Instrument costing the marble 0.1x of its chips and mult on a blow (and gaining less when strengthened) while the plain rule still halves them; Battery raising `max_energy` per copy, a run starting with the whole budget, the bar reading it, and a save keeping energy above the old ceiling; Bulk Order widening `pack_keep` per copy, the pack closing only after the extra pick, and the sidebar's `Kept` row; and the Lacquer making an ACTION reusable (a PRICED one, used twice and never discarded — see `test_free_items_not_reusable.py` for the free ones) and a TOOL reusable (never used up), refusing a whole card, a block, a free action (the "costs no energy" refusal, the Lacquer kept and the energy unspent) and an already-reusable item (keeping the card and the energy each time), being the only action an action or tool can be a target for, and its hint. |
| `test_new_cards.py` | The ten cards that reach the marbles, the structures, the pack ladder, the Shop counter and the hand: their catalogue rows and the lines generated from MAGNITUDES (and the two measured ratios being their magnitudes); every one drawing its own icon art; Prospector dealing the ball pack a size bigger (and never past the top); Dealer widening `hand_size` and the real draw, and stacking with Foresight; Contractor laying out one more structure from the level's own plan, keeping it through a later layout pass and adding nothing without the card; Marble Bag handing over the rarest type owned (vanilla on an empty tray), withholding the whole bag when the column is full, and never dealing again on a board edit or an R; Attrition paying per marble the run burned, nothing for a run that spent none, and reading `roll_marbles_spent` so a reset roll is not counted; Tinkerer's first use costing nothing while the second costs, a board edit not re-arming it, a new run arming it again, a free brick not spending it, and the flag riding through a save; Wholesaler's discount on a ball pack step, an item pack step and nothing at the top of a ladder; Shopkeeper's extra counter offers, its free reroll (costing cash without the card) and the panel growing to hold twelve; Connoisseur's half an xMult a rarity tier (a run-end card now: user request: "make all unplayable cards that give xmult apply their xmult at the end of the run"), the front slot counting as owned, an empty tray paying nothing, and all five tiers; and Anchor pinning a Drifter and a Coward where they stand while the plain rules move both. |
| `test_gojo.py` | Satoru Gojo, the one card that touches the marble supply itself (user request: "add a card, 'Satoru Gojo' (legendary): you can have infinite marbles. Double quantity of all marbles obtained.", unplayable, comment "DOMAIN EXPANSION: INFINITE MARBLES!!!"): its catalogue row (the name, that comment, the generated line, the dearest price and the Legendary tier the price band gives it, and the `unplayable` word an owned whole card wears); the column it opens (a full column no longer withholding or refusing a pick, a pick past the cap keeping every copy, the strip staying fifteen sockets wide while the caption counts the whole tray, the pack overlay's lost-marble warning dropping to zero, and the cap holding again without the card); and the doubling (a marble pack's pick and the Marble Bag's copies both doubled through the one `marble_grant_count` question, a grant that says what it is without the card, and a Card cutter trial closing the column again with the silenced card). |
| `test_actions.py` | The one-shot actions (Death, Recognition, Deja Vu, Anointment, ...), including the Lantern: a target-free action whose magnitude is the items it draws, which discards itself when used. Recognition's copy of a PORTAL is linked to the original — a lone portal's duplicate takes its key so the two teleport to each other, and a further copy takes a fresh key when the original already has a partner (user request: "when duplicating a portal, make the duplicate have the same key as the original ... unless there is already another portal with that key"), with a placed block's own item not counted as a second portal. Then the Toad juice (1 energy, any item): its catalogue row and generated text, that it destroys a placed block AND the item behind it, a card, and a component piece; that it refuses the level's foe and any Start block — the last one or a spare (keeping the card and the energy each time); that it is not used without the energy; and that the real keys (click the card, click the target, S) destroy and spend. Plus the two "do nothing" actions' permanent gifts: two Inaction uses buy a point of run energy (a v2 buys it outright, and a Battery's point stacks with it), and every Foresight widens each run's draw by one item (two for a v2), the wider hand really being dealt and surviving a save; and Cleansweep filling every EMPTY UNLOCKED BOARD SQUARE with a random unplayable card (user request: "make the 'cleansweep' tool, instead of creating 5 cards, fill every empty unlocked board square with a random card (item with the unplayable keyword)"): one card a square, one sweep's cards all different until the pool runs out, v1 spending the whole purse and v2 sparing it, and nothing spent when no square is empty; and the action area holding ANY NUMBER of actions (user request: "make the player able to have infinitely many actions"): five bought from the shelf all land and the message never says "only hold". Finally, the version UI is answered for the WHOLE catalogue: every action wears its v1/v2 tag, names a version in its info box and can be bought up to v2 exactly when `Action.can_upgrade` says it can, and a card with one version gets no tag, no Version row, no `(v1)` in its select prompt, no v2 from a roll or a save, and no UPGRADE tile once it is already v2 or still packed and unspent. An upgradable v1 also states what the cash would buy: its box carries an `Upgrade` row with the v2 text at the magnitude the upgrade would leave, and the `(use -> ...)` pair above reads the version the copy in hand actually is. And the price of that upgrade: `Game._action_upgrade_cost` is $200 for every action but the Expansion's $4,000 (user request: "make upgrading to the v2 version of the 'expansion' action cost 20x more"), which the purchase, the card's Version row and the shelf's "already upgraded" note all read. Anointment rolls each new effect's strength without a floor or a cap. |
| `test_trials.py` | Trials: every one has a name, a rule and a tile of its own, each applies its own effect to the run it is played under, the display buys a different trial and buys one away for cash, the Challenger card halves both fees, and the 24th run plays a normal one — plus the TRIAL RARITY (user request: “give each trial a rarity”): every trial has a tier, the rules that cost the player most are the rarest, the ladder is spread across all five tiers, a run’s trial is drawn by its tier (a Common trial five times as often as a Legendary one), a bought trial is drawn the same way and is never the one already running, and every trial's description fits the narrower trial box in the bar's right half. Then the FOUR REWRITTEN TRIALS (user request: "Make the 'dead zone' trial do the following: double gravity's strength for the rows of the board below the start block. make the 'all finishes' trial convert a random 1/4 of locked board squares on the frontier into finish blocks that have the 'immobile' keyword, are not sellable or destroyable, and are converted back to locked board squares after the level. make the 'slim pickings' trial cause the game to give the player 1 less structure on that level. Make sure the 'inflation' trial increases shop prices."): Dead zone writing the Start block's own row onto the marble and doubling the fall only below it (and no zone at all for another trial or with trials switched off); All finishes standing a quarter of the locked frontier in as finish blocks — every one on a locked frontier square, a FINISH scorer, `immobile` and never `unique`, its square left without a wall — ending a real roll, putting the same ones back on a replay, riding through a save, leaving the player's own Finish unsellable and the level's blocks untouchable, vanishing when the player buys that square or the level ends, and never finishing a marble on the box's border; Slim pickings offering one structure fewer on a level and on an endless wave, taking one off the board when it is bought mid-level, never whittling further than one, and never cutting a structure that is already standing (so a save and load keeps every structure the player can see); and Inflation raising every price the game charges — counter offers, Board Units, a door's opening, a reroll, a pack's step and an action's upgrade — with the till charging what the tile shows and nothing marked up while the trials are off; and Phantom starting every released marble phased for `PHANTOM_PHASE_SECONDS` — the very number a phase block's average grants, 0.3 seconds and eighteen frames of `DT`, long enough to pass clean through a solid wall and spent by the time the same throw would land on one (user requests: "make the 'phantom' trial give the marble the phase effect for 0.2 seconds" and "Make the 'phantom' trial give 0.3 seconds of phase, and make the 'phase' scorer give the same amount"). Vertigo's pull is the marble's own `gravity_dir_override` with a `GRAVITY_CHANGE_SECONDS` timer and is spent by the second the square is up. |
| `test_tokens.py` | Spirit tokens kept from sacrificed blocks. |
| `test_collision_behaviors.py` | The physics: what the marble actually does against every shape and effect, portals included — a pair works at its own range, a pair further apart than that is inert (the marble passes straight through and no travel is charged), a wider roll reaches further, the tighter half of a disagreeing pair governs, and a portal with no roll (an old save) reads the average 10 rows (user request: "add a restriction to portals: they don't work if they are more than 10 rows apart, where 10 is a magnitude"). A GROUP of copies of one number is a working set of doors: the marble exits at the NEAREST one that can take it and the door it used is the only one charged a travel, while a portal with no number at all stays inert and the marble falls straight through (user report: "I duplicated a portal twice. When the marble passes through one of them, the marble is not teleported, and the other two duplicates are triggered even though the marble didn't touch them"). The dead-zone trial doubles gravity only in the rows below the start block's row (and leaves a marble above it alone), and the old border-finish flag is gone: a marble that runs into the box's edge no longer finishes. The GRAVITY block's redirect now lasts `GRAVITY_CHANGE_SECONDS` (one second) and then gravity falls straight down again (user request: "make the gravity effect and vertigo trial only their changes to gravity for 1 second"). A fragile block the marble shattered is solid again after a roll reset (user request: "fragile blocks broken by the marble should revert to their unbroken state"), and the break the rewind undid no longer counts towards the run's destroyed blocks (see `Game._note_roll_undone_count`). A ROTATE block the roll spun goes back to the angle the roll found it on when the roll is reset (user request: "on resetting a roll, reset all blocks' angles after they have been rotated by the 'rotate' effect"): its spin is zero again, its effective angle — and so its hitbox — matches the angle it started on, while a fresh run already reset it the same way. |
| `test_save_profiles.py` | Saving/loading and the profile + player-data-path rules: every kind of item (block, card, action, structure, tool, passive, resource, pack) round-trips as itself, a passive in the hand survives a save, and the action area holds any number of actions (five round-tripping together — user request: "make the player able to have infinitely many actions"), the permanent gifts (the Inaction energy and the Foresight drawn items) come back with the save so the loaded game keeps its bigger budget and wider hand, the energy Packed banked for the next roll rides with a roll in flight (and a load owes nothing as already paid), and the slot, autosave and profile flows — including that the legacy root data moves into profile_1 ONCE (user report: "every so often some of my save files are replaced with older save files": a second migration would resurrect months-old saves as a new profile), and that a brand-new save can roll STRAIGHT AWAY (user report: "when I first create a new save and try to press t to start a roll, nothing happens": the START and FINISH blocks are stood at opposite corners of the level as it is laid out, T releases a marble from the first frame, and a save keeps the role blocks exactly where the player left them), save and autosave writing the run as it stands between its rolls while a FINISHED run is moved on before the slot is written (`_settle_finished_run`, so a save never holds one), and the bar's two records (the most cash a save has ever held and the most a run has ever earned) round-tripping — with a save from before them reading them as what it holds now. A new save's role blocks are counted without the finish blocks the All finishes trial stands on the frontier, which are the level's. A loaded board keeps a deliberately duplicated half's pair number, and a save whose PORTALS have no pairing number at all is repaired on the way in: the whole set is given one fresh number, so the group teleports again instead of letting the marble fall through every copy (user report: "I duplicated a portal twice. When the marble passes through one of them, the marble is not teleported..."). |
| `test_seeds.py` | Seeded runs (user request: "implement seeded runs. allow the player to input a seed in the 'new save' screen, and leaving it blank gives a random seed"): the seed field sits non-overlapping on the new-save screen, typing and backspacing edit `Game.seed_text`, the typed text becomes `Game.seed` on START, a blank field generates a different random numeric seed each time, the seed, `run_seed`, and the global/run RNG states ride through a save and load, the same seed replays the same opening trial/run/random state, different seeds change it, the field truncates at `SEED_MAX_LENGTH`, and an unseeded game keeps its original behaviour. |
| `test_save_integrity.py` | A save that cannot lose a run (user report: "every so often some of my save files are replaced with older save files"): the write is atomic (all of the new save, no `.tmp` left behind, a stamp saying when it was written) and cannot be truncated by a value that will not serialize; the save before it is kept as `.bak`, and a locked file is retried then written — and a write that fails says so while the save that was there survives; the read takes the NEWEST of the two copies, so a reverted, half-written or vanished `saveN.txt` is answered by the backup (and a save from before the stamp never beats one); a damaged file is damage, not emptiness — the slot stays occupied, clicking it does not delete it, and loading it refuses instead of starting a fresh game over it; a wipe removes the backup too, so a wiped slot stays wiped; the slot cache never serves a file that changed behind the game; the profile pointer survives a failed read (it does not become another profile) and a launch never moves it, while a player's own switch does; and the two paths that save on the way out (the QUIT autosave and the 30-second one) leave the newest state in the chain. |
| `test_height.py` | The HEIGHT rule (user request: "If a block is located 'n' units above the start block, where n can be negative, multiply all of its magnitudes (this includes its effect and scorer magnitudes, along with its modifiers' magnitudes) by (1 + n/HEIGHT_MAGNITUDE_MULTIPLIER), where HEIGHT_MAGNITUDE_MULTIPLIER starts at 0.04 at the beginning of the game"): the rate starts at 0.04, a block level with the Start pays exactly what its parts say, one row up is x1.04 and one row down x0.96, the factor is floored rather than going negative, a board with no Start block has no height rule at all and the LOWEST Start is the yardstick; the factor reaches all three magnitudes — a 100-chip scorer two rows up pays 108 and one row down pays 96, a piston's effect pulls at x1.08 while `effect_magnitude` still reads the rolled 100, and a `+mult` graft pays at its block's height; placing a block records the factor, a refresh re-derives it, the sidebar states it ("x1.04 — 2 rows above the Start" and no row for a block level with the Start), and the RATE rides through a save while the per-block factors are re-derived. The Joker whole card raises that rate by its own magnitude (user request: "make the 'joker' card have the 'legendary' rarity and make it increase the buff per row above the start block that blocks get (which starts at 0.04) by 0.02"): one copy makes a row above the Start x1.06 and two make x1.08, the request's own example pays 4.16 mult with no Joker and 4.24 with one, a Joker still in the deck changes nothing, and gaining or losing one re-derives the factors of the blocks already standing. |
| `test_board_units.py` | Board units, locked squares and the locked-board rules — including what `draw_board` paints of them: a locked square wearing the backdrop's own pattern (every trial), the playable region in the panel's tint, the thick boundary band lying entirely in the void, and the thin GRID, which is drawn on every edge with board on one side of it and nowhere inside the void (user request: "remove grid lines that are between locked board squares") in the board's own fill barely darkened (user request: "make the grid lines more faint"). The start patch is a 4x4 (user request: "make the size of the starting unlocked board squares just 4x4 units"), the open board is that patch plus the level's own shape (`Game._open_level_region`) — every square of it playable and every square beside it locked — and a unit costs `BOARD_UNIT_PRICE` (16, user request: "double the price of board units") or the Mineshaft price with that card. The board-square row is two buttons (user request: "split the board square button into 2 buttons: one that buys a board square, and the other that unlocks board squares when toggled"): BUY costs the price and adds a unit, the UNLOCK toggle is free and flips `Game.board_unlock_mode` (its label reading "OFF", or "x2" for the stock in hand), and with it on a click on any locked square opens it — for a unit in HAND and never for the price of one, so a click with an empty hand opens nothing however much cash the player has (user request: "Make the player only able to unlock board units when they own board units") — even while a card is selected, though never for a BLOCK in hand, which stays the build gesture; a new game starts with it off, and OFF means OFF: a click with a unit in hand opens nothing at all and says to throw the switch, and throwing it on makes that very click open that very square (user request: "If the player tries to unlock a board unit and unlock is off, then do not unlock that board unit. The toggle for unlocking being on/off turns the player's ability to unlock board units on and off"). A square opened that way stays open when R puts a roll back: the blast's squares are the roll's, a purchase is the player's (`Game._keep_open_cell`). The BUY button's price is pinned at `$7` (user request: "make board squares cost $7"). |
| `test_board_expansion.py` | The board-square items and the cards that open the board. The Drill scorer paying in Board Units (its magnitude, 2 at the average, banked per touch and paid when the run is committed, on its own line and on the match-group card that carries it); Conquistador and Expansion v1 each handing over their units and opening no squares themselves; Expansion v2 and a Bomb still opening squares (both refused when the board is already whole, and a bomb's blast still counting itself); the tool renamed Excavator while the scorer stays the Drill (its verbs, its free use, its Dirt, its glyph and its codex row all unchanged); and Dynamite — its catalogue row (2 energy, magnitude 10, a structure target that is optional), used bare to blow open ten frontier squares (a folded one opening its own magnitude, the squares always next to the board it opened from), used on a structure to dig or reveal it (the reward taking the structure's square) with a mirror and a golem refused and the card and energy kept, two targets refused, a pack keeping it ARMED rather than firing it blind, the sidebar saying "no target, or 1 structure", and the announcement reporting squares and units together. |
| `test_horseshoe.py` | The Horseshoe (1 energy): its catalogue row and the single number it carries ("+3" lives in `MAGNITUDES.HORSESHOE_EXTRA_DRAWS` and a folded one reads its own); what its discard MEANS — the whole hand goes back into the DECK and nothing is destroyed (every thrown item is still owned, in the deck and off the board), the START and FINISH blocks keep their squares, a Spirit token stays for its run, a placed block comes off the board with its item, the level's props and enemies are left standing, and only the card itself leaves the game; the draw — the hand it threw back plus three (two more for a folded one), one energy, a refusal when out of energy, when nothing is anywhere or when another item is switched on with it, it stops when the deck runs out, an empty board still draws three, every drawn item gets its own unlocked square, the real keys work, a pack's copy fires at once, and a REUSABLE one is used rather than spent. |
| `test_card_uniformity.py` | "Make all cards homogenous, and treat them the same way", and "when hovering over an item in the collection, show the same pop-up info box as when the player hovers over the same item in a real game". Every whole card (the catalogue's and every match-group card) reads `unplayable, persistent` and has no ability; a FREE action reads `consume` while one that charges energy reads no fate word at all (the modifier says `reusable` on either — but only on the priced one: a free item can never wear it); every tool keeps its verbs, then `consume` only when it is free; the word's meaning covers a whole card. One box for all three kinds: the row naming the item is "Card - <name>", every card that carries words states them, a free card explains `consume`, a paid one has no `Keywords` row, a whole card explains `unplayable, persistent` and says when it fires (start, end, fragile break, matching collision, or always on), an action states the energy alone (the table's cost for applying a card is "nothing" — the card spending itself is its keyword), a tool states its energy and contract, every card wears a mini face (a tool included), and no action's text calls itself an action. The codex: the cursor reads the entry under it, the hit test scrolls with the page and ignores the heading and button bands, every entry that is an item builds one (a match group reading as one of its cards, a trial as nothing), the codex box reads exactly the rows the game's box reads for the same item, hovering a revealed cell draws the box once for the right item and source, a locked cell draws nothing, and the hint says what the page is; plus the readouts beside the cards — the energy bar naming every action that spends it, and a structure's "Opened by" row naming the actions that can open it (see `Action.OPENS`). |
| `test_recycling.py` | Recycling (0 energy, one item): its row and magnitude (`RECYCLING_DRAWS`, its text generated from it, a folded one reading four), that it takes exactly one target and any of the player's items (`Action.ANY_TARGET`), its sidebar contract ("Needs 1 target. Costs nothing."), and what it does — the selected item goes back into the DECK rather than being destroyed, two items come out of that same deck (four for a folded one), no energy is charged, the card itself is spent and counted, the first draw takes the square it freed, the recycled item can be dealt straight back, the real keys work, and its refusals (nothing selected, two targets, an empty deck, an unbought offer which is not even a target, a Spirit token, and the level's own blocks), plus a placed block recycled as the item it was built from and a loose component recycled like anything else. |
| `test_stormcloud.py` | Stormcloud (1 energy, one structure): its catalogue row and magnitude (`STORMCLOUD_DESTROYS`, the text generated from it, a folded one reading two), that it is a structure target that NEEDS one (unlike the Dynamite), and its sidebar contract; what it does — opening a pit, mirror, workbench and library each with the verb that fits, the reward taking the structure's square and the card spending its energy and itself, revealing the structure it opened, tearing down exactly one random structure that teaches the codex nothing, never wrecking the one it opened (and saying so when nothing else stood), a folded one tearing two down, an UPGRADED one opening the
door and tearing nothing else down (at either magnitude, saying nothing about
wreckage, and with no Magnitude row to read), and the real keys working; and its refusals — out of energy, no target, two structures, the golem, and a card (which is not a target at all) — each of which keeps the card and the energy. |
| `test_destruction_pack.py` | What a DESTROYED item leaves behind (user request: "If an item is destroyed (which is different from being sold) then create a pack, centered around the start block like drawn items and structures" and "for all items that can destroy other items, add this to their info pop-ups"): which items are destroyers and which are not (`components.destroys_other_items` — Toad juice, a v1 Stormcloud, a Wasteful block and its block item answer; a Lantern, a v2 Stormcloud, a plain block and a loose Wasteful component do not); the pack itself (one per destruction, from the types `Pack.DEALABLE` still deals at a size on the ladder, owned, on an unlocked square, in the rings around the Start block, named in the message); that `S`elling is not destroying (cash and no pack); a refused destruction paying nothing; the Stormcloud leaving one pack per structure it tears down while its v2 leaves none; and the box — every destroyer wearing a "Destroying" row that says a random pack appears on the Start block, and nothing else wearing one. |
| `test_floor_plans.py` | Floor plans (1 energy, no target): its catalogue row and magnitude (`FLOOR_PLANS_BLOCKS`, the text generated from it, a folded one reading ten), that S uses it at once, and its sidebar contract; what it deals — five blocks out of the deck and nothing else (the cards beside them stay in the deck), fewer when the deck has fewer, a deck with no block at all refused, a FORGOTTEN block left alone, every drawn block getting its own unlocked square, ten for a folded one, and the real keys firing it (an action pack's copy waits in the action area first) — plus one energy and the card itself spent. |
| `test_jug.py` | Jug of Infinite Liquids (1 energy, no target, 2 uses) and the EXHAUST keyword it introduced (user request: "add a card, 'Jug of Infinite Liquids' (legendary): 'Discard all items on the board, including blocks. Draw items equal to twice the number of items discarded.' (Exhaust 2, 0 targets, 1 energy)... 'exhaust [number]' means that after it is used [number] amount of times, this card cannot be redrawn or used again"): its catalogue row (the name, the comment, the Legendary tier its price band gives it, its two uses, no target, one energy) and the magnitude it carries (`JUG_DRAWS_PER_DISCARD`, its text generated from it, and the v2 text drawing four for each one); the keyword itself (a fresh card reading "exhaust 2", the count falling to 1, an ordinary card never wearing it however many stacks it carries, and the one-line meaning); what a use does (the whole board poured back into the deck and twice as many drawn out of the deck it just filled, the placed blocks going with the rest, a v2 drawing four for each one, and a refusal — the card, its energy and its use kept — when the board and the deck are both empty); and the two uses that are all it gets (the first keeps the card and spends a use, the second destroys it for good, a REUSABLE one still dying on its last use, and the uses it has left riding through a save) plus what the box says (the `Keywords` row carrying the uses left, and an exhausted card saying nothing about exhausting). |
| `test_multicard.py` | Multicard (1 energy, 1 target, Epic, reusable out of the box) and the keyword THEFT it introduced (user requests: "add a card, 'Multicard' (epic): 'discard selected card, draw 1 card, gain 1 energy. 1/3 chance to gain "break", "fix", "reveal", or "dig" when used if target card contains that keyword.' (1 target, costs 1 energy. reusable). comment: 'takes 1 more AP than you.'" and "when multitool gains a keyword from a card with break, fix, reveal, dig, remove that keyword from the card that multitool copied from"): its catalogue row (the name, that comment, the Epic tier its price band gives it, one target, one energy, no upgrade and no version tag, its icon art and its codex entry) and the three figures it names (`MULTICARD_DRAWS`, `MULTICARD_ENERGY`, `MULTICARD_VERB_CHANCE`, the line generated from them, and that the line still fits the codex box); that it is REUSABLE from the start (the word, the rule, and a use leaving it where it was); the cycle half (the card back in the deck and one drawn out, the energy handed back so a use is free, out of energy keeping it, a placed block cycled as the item it was built from, an action never being a target, the level's own blocks refused, and a card plus a structure being two targets); the THEFT (a won roll teaching the card and stripping the card it ate — a hammer left unplayable with no ability — a missed roll leaving it alone, only the verb that was learned coming off a two-verb brick, a verb it already knows neither rolled nor taken, a card with no verbs teaching nothing, the stripped tool no longer opening its door, and both halves riding through a save); the open half (no learned verb refused and kept, a learned verb opening the pit, a verb the door does not answer refused by name, the golem refused, and the structure's `Opened by` row naming the card and its verb); and the box (the `Keywords` row carrying the words with no duplicate modifier row, and the card's own line with no Version or Upgrade row). Its verb chance is the decimal magnitude 0.33 rather than the "1 in 3" count. |
| `test_energy_cards.py` | The two cards that move the run's energy: Lightning in a Bottle (3 energy, one structure, Epic) and DeepSeek (0 energy, one card, Uncommon). Catalogue rows (both names and comments, the Epic and Uncommon tiers their prices give them, their icons, the 3-energy and 0-energy uses, the free card's `consume` word, and DeepSeek having no upgrade); the number Lightning carries (`LIGHTNING_ENERGY` as both the energy it gives and the cards it draws, its generated line fitting the codex box, its upgrade doubling both figures, and its two verbs break/dig in that order); what Lightning does (a pit dug and paid out 4 energy for the 3 it cost with four cards drawn, a mirror broken, a shrine it cannot open refused, the golem refused, out of energy keeping it, and a short deck drawing what is there); and DeepSeek making a tool and an action cheaper (the badge following the price while the keyword keeps following the catalogue price, so a discounted tool or action does not gain `consume`, the discounted price being what a later use really charges, ONE copy refusing a second time on the same card — the memory that holds when the free card comes back to hand — while THREE copies take a 3-energy card to nothing, an already-free card refused, a whole card/a block/a part refused, the discount and the memory riding through a save, and a copy of the card being a different card by id). |
| `test_buffs.py` | The six "+BUFF" cards (0 energy, one target each — +Chips, +Mult, +Break, +Fix, +Dig, +Reveal) and the verb generalisation they brought (user request: "add a bunch of new cards that cost 0 energy and require 1 target, which gives the target certain buffs... Add one buff for each keyword break, fix, dig, reveal"): the family's rows (names, comments, Common tier, 0 energy, one target, the `consume` word, the stacks they pour, every line fitting the codex box, and an icon each); the card being the ONE way to write the nine gifts it pours (user request: "if there is no difference between the dig gift, reveal gift, fix gift, break gift, chips buff, +mult buff, xmult buff, reroll buff, cash buff (which are all modifiers), and the +dig, +reveal, +fix, +break, +chips, +mult, +xmult, +reroll, +cash (all tools), then remove the modifiers I mentioned because they are duplicates": none of those nine kinds is in `Modifier.PACKABLE` any more, the card still pours each of them, and none of them is a codex entry of its own — `Modifier.CODEX` leaves them out (user request: "In the collection, remove the duplicate modifiers I mentioned earlier (fi/break/dig/reveal gift, chips/mult/xmult/reroll/cash buff)") — so pouring one reveals nothing); the two payoffs (`+30 chips` and `+4 mult` as `MAGNITUDES`, paid at the start of a run for a block, a whole card, a tool and a deck item alike, two stacks paying twice); the four verbs (a block that learns break opening a mirror and STAYING on the board with its item, a hammer that learns dig and digs a pit, a Lantern that learns dig and still works bare, and a Multicard eating a buffed verb back off a block); what a buff will and will not take (a whole card taking a payoff but refused a verb, a structure and a part refused, an action accepted); both halves riding through a save; and a payoff grafted onto a block STANDING on the board (user report: "the action '+mult' don't work. I tried using it on a pipe splitter +mult block and it had no effect of that block when used on it"): the gift written on the block AND the item behind it, a real level start banking the +4 mult, `+Chips` paying exactly once rather than twice, two grafts on one block paying both, a block with no item of its own (a Mime's copy) paying for itself, a buffed ITEM carrying its gift and its verb onto the block it builds, and the item's own states (`forgotten`) staying off the block. |
| `test_gambler.py` | Compulsive Gambler ($46, Epic, unplayable) and the DRAWN trigger it introduced (user request: "add a card, 'Compulsive Gambler' (epic): when this card is drawn, create rerolls equal to energy you have. (unplayable). Comment: 'AGAIN! AGAIN! AGAIN!'"): its catalogue row (the name, that comment, the Epic tier its own price band gives it, its glyph and colour, and the `unplayable` word an owned whole card wears); the trigger itself (`Trigger.DRAWN` in the vocabulary with a name and a description, the card listed in `Card.DRAWN`, its pair reading "(drawn -> ...)" with the timing stated ONCE, and every other utility card still wearing `always`); and what a draw hands over (the run's hand dealing one Reroll card per point of the energy BAR, a Battery raising that count, a mid-run draw and an Eyeball's chosen pick dealing them too, an owned-but-undrawn copy paying nothing, a message that names the card, the run OWING what it dealt so a roll reset takes the cards back, the cards being real Reroll actions on the board, and one `_settle_drawn_cards` hook running Smelly Socks and the Gambler side by side). |
| `test_one_die.py` | The One Die ($47, Epic, unplayable) and the reroll bookkeeping it introduced (user request: "add a card, 'The One Die' (epic): 'When you gain a reroll, lose two rerolls. When you lose a reroll, gain two rerolls if you have 10 rerolls or less. At run start, gain +1 mult for each reroll you have.' (unplayable). Comment: 'rerolling dice since 13,800,000,000 BCE.'"): its catalogue row (the name, that comment, the Epic tier its own price band gives it, every one of its four numbers stated in its line, the line fitting the codex box, the `unplayable` word and the `(always -> ...)` pair it wears); the GAIN rule (a deal of three costing two, one deal answered once however many cards it hands over, taking only what is there, a single card gained through `_adopt_action` costing two as well, nothing taken without the card, the die never answering its own swing, a second copy being another die, a silenced copy taking nothing, and the spawner still reporting what it dealt); the LOSS rule (two handed back at five in hand, a second copy handing four, exactly ten still paying, eleven paying nothing, a used card counting as a loss, a roll reset's take-back and a sale both counting as none, and throwing away something that is not a reroll doing nothing); and the run-start payoff (one mult per reroll held, each copy paying its own, nothing at all with no rerolls, one particle, a silenced copy paying nothing, a reroll waiting in the deck still counting, and a Compulsive Gambler's deal answered once with both cards named in the message). |
| `test_magnitudes.py` | The item MAGNITUDE system every card and scorer now carries (user request: "Give all cards and scorers a magnitude ... Make the 'strength' and 'cleansing' cards affect these magnitudes. The magnitudes of effects should also be affected by strength and cleansing"), and the UNDERLINED magnitude numbers in the info box (user request: "in any item's info box, underline that item's magnitude number"): what an item declares (a measured card's ratio slot, every measured card present in the table, The One Die's four numbers, an action's own magnitude, a block's scorer AND effect slots, and nothing at all for a role block or a shape); writing the primary slot ("amount") back into the field the rest of the game reads; what the player's live copies carry (nothing when unowned, copies stacking, a silenced copy contributing nothing, each copy keeping its own value); what Strength and Cleansing do (every number on a card scaled together, Cleansing's own factor, Strength v2 at x3, a magnified Joker paying +6 instead of +4, a magnified One Die really taking three and capping at fifteen, a block's effects scaled with its scorer, a shape and a numberless card refused without spending the card, and a level enemy left alone); the box (no Magnitudes row for a plain item, a magnified one stating its new numbers with deviations, the item's own line still reading the catalogue); the underlined numbers (the words an item's magnitudes are written as, a measured card stating its payoff rather than its ratio, a block's own scorer, deviation tokens and other numbers left alone, an actual line drawn under the matched word, and a magnified card stating its new number); and the magnitudes riding through a save. The LUCKY scorer (user request: "make sure that the 'lucky' scorer which has a 0.33 chance of +20 mult and a 0.11 chance of +40$, has each number listed (0.33, 20, 0.11, 40) counted as a magnitude"): its scorer PIECE declares all four numbers (mult 20, cash 40, chances 0.33 and 0.11) and the box underlines all four, the piece is no longer described by a 0, Strength raises all four, a block built from the raised piece carries them and keeps them when put down, picked up and put down again, the block's HEIGHT multiplies the two rewards and the two chances, Lucky and Random are not in `Scorer.RESONANT`, and Random's three rewards and Sharp's break chance are declared the same way. The CLEANSING action is out of the catalogue (user request): Strength is the one magnifier left, and nothing answers to _action_cleansing. Every magnitude an item declares is ROLLED (user request: "randomize the magnitudes of all items using the same distribution as is already implemented"): the average a slot rolls around is the catalogue's for every kind of item (a component's amount, an effect piece's strength, a tool's steps, a passive's chips, a block's scorer and effects, a card's ratio, a scorer's odds, an effect's clock), each slot is the very draw `roll_magnitude` makes of that average in the order the box lists them, a second roll from the same seed is the same number again (the roll never follows what was rolled before), an item with no magnitude takes no draw at all, the shop's own door deals rolled magnitudes (and a granted part or block does too), a card a door deals rolls every number its own table declares while a match-group card still rolls only its scorer half, Earthquake raises the numbers that never rolled before, and the NEGATIVE modifier flips what a roll gave. The box states them too: a measured card's "Now" row reads the ratio that copy carries, and a scorer piece lists the numbers it rolled (Lucky's two rewards and two chances) on its own Magnitudes row. The CALCULATION row (user request: "in any item's info pop-up, show each stage of calculation for an item's magnitude: [base], +[rolled magnitude], *[modifiers ex golden/diamond, negative, strength, etc.] so that the process for how that item got the magnitude it has is perfectly clear"): a rolled piece reads `[base] +[roll] = [final]`, every modifier is its own stage in the order it was applied (x1.5 Strength before x-6 negative, the line ending on the number the item holds), a golden fold names the copy it swallowed, the chain's own arithmetic lands on the item's number, a magnified card states the base it started from, an item nothing has happened to shows no row, a slot that is nothing and stays nothing is left out, no delta is ever written "+-", a placed block reads the same chain as its item, an assembled block keeps its parts', and the calculation rides through a save. The DOUBLING that stacks on them: the map a fold or a golden pour walks is the item's own magnitude slots, so a golden card doubles the number it declares, a golden Lucky piece doubles all four of its odds (four `golden` stages in the row), a second (diamond) doubling doubles the golden item again and both stages are in the chain, and the map is empty for a tool that holds no number. The FINAL number alone in every description (user request: "in the first, topmost entry of an item's info pop-up (where each entry is separated by a green-colored header), only show an item's FINAL magnitude that it actually gives when triggered, after all modifiers to the magnitude have been applied"): a rolled-then-strengthened block's `Effect -`, `Scorer -` and `(collision -> …)` rows state the numbers it now gives and no deviation token, no description row of a block, a Lucky piece, an effect piece, a match-group card or a whole card carries one, a rolled Voyager piece states the rate it rolled alone, the codex entry states the catalogue number alone, and the Magnitudes chain is still right there beside them. The chain's OWN ARITHMETIC (user report: "in your example, (30 + 6.6) * 1.5 is not 36.6"): the numbers a chain prints, worked out off a calculator in order, are the number printed after the `=`, on a stacked scorer piece (roll, Strength, golden, negative, Strength again), a Painting card and a Chisel, and a repeating average starts the chain from the number it actually rolls at (a Painting's ratio at five places, so `0.02333 -0.00296 rolled` IS its rolled value). |
| `test_negatives.py` | The NEGATIVE modifier and magnitudes that may roll below zero (user request: "remove the cap on magnitudes and allow them to be negative. Then, make all items have a 3% chance to have the "negative" modifier: all of that item's magnitudes are multiplied by -2, unless it would break that item ..."): the 3% roll (two thousand Concretes come out about 3% negative, every hit -60 chips and every miss 30, the roll made once per item so a second pass is a no-op, and an item with no magnitude ? a shape, a structure, a role block ? never negative); what it does to each kind of number (a score payoff paid the other way: +30 chips to -60, +4 mult to -8, a Quick rate to -0.02; a chance or a count DOUBLED instead: Parts, Fresh and Drill to 2, 2 and 4; Lucky's two chances to 0.66 and 0.22 while its +20 mult and $40 flip to -40 and -80; Satoru Gojo's marble multiplier 2 to 4; Mineshaft's price to $10 and Inferno's exponent to 0.14; every effect strength doubled, a Yeetus chase clock with it; Concrete to -60 chips and Bounty's cash to -$24); the line itself (`magnitude_is_signed` per slot); the play (negative chips times negative mult is a positive score, either one alone sinks the product and the total floors at 1, a negative chance never fires, a run with negative numbers still settles); and the codex (a curse ? an entry no pack deals ? revealed the first time the player holds one, and wearing a mark that rides onto its block). The LOOK is pinned pixel for pixel (user request: "make negative items have inverted colors, and crt on their icon so that they can be easily differentiated from normal items"): one item of every kind that can carry the curse ? a card, an action, a tool, a passive, a scorer piece, an effect piece ? is the plain tile's colours exactly inverted outside the icon's own square and darker than a plain inversion inside it (the CRT), every icon square is a square inside its tile, a placed block and a block item wear the same look, drawing a negative block puts its square and its cached geometry back, and a component piece is a Modifiable item that keeps the mark (and a golem's tier) like every other. What the POP-UP says (user request: "for negative items, show the final magnitude of the item in its info pop-up after the negative modifier's effects are applied"): a negative score block's Scorer row and `(collision -> …)` pair name its final number, a negative Lucky block names its doubled chances and flipped payoffs (never the catalogue's 0.33/+20), a negative Random block its three flipped rewards, a negative Sharp block its doubled break chance, a negative whole card its own sentence (Bounty's dollars and Tesseract's xMult, the `(always -> …)` pair included), every template reproduces the catalogue sentence word for word at the slots' bases, and the codex keeps the catalogue's numbers. The codex's NEGATIVE VIEW (user request: "when the collection is open, allow the player to press "n" to show the negative version of every entry in the collection (if applicable)"): N swaps the page and N swaps it back, opening the collection puts the plain entries back, every entry that declares no magnitude (a shape, a structure, a pack, a marble, a trial, a modifier, a match group) has no negative version, a card, a scorer piece, an effect piece, the one passive and the two tools that declare a number each have one, that copy's sentence states the numbers it is left with (the flipped chips, the doubled effect strength, Bounty's own dollars), the ordinary page still reads the catalogue's, the cursed icon is the plain tile inverted outside its icon square, an effect piece's art is redrawn inside the square, and an entry with no negative version is drawn pixel for pixel the same on both pages while one that has one is repainted. STACKING (user request: "make sure that stacking different modifiers (ex. having a scorer with both the golden and negative modifiers) makes that item work as intended, and still show each stage of calculation as mentioned above"): a golden poured onto a scorer doubles it and the curse then flips it (the numbers are `rolled x2 x-6`), the box lists both stages in the order they landed and ends on the number the item holds, the other order (curse then golden) reads the other way round and still adds up, Strength stacks on top of both, an item that already carries the curse is never cursed a second time (`roll_negative_modifier` answers False and the numbers stand) nor rolled again after a save, two cursed copies fold into a cursed golden item, a Strength and the curse put on a PLACED block come back up with the item when the block is erased, and a golden negative +Chips block beside a negative +Mult block still multiplies to a positive score. |
| `test_picky.py` | The two changes of this turn side by side. Enemy halving: a foe deals the marble's whole `chips x mult` and then HALVES both, so the second blow lands for a quarter (a marble that was worth nothing stays at nothing), and the enemy's own row says "…and both are then halved". Picky's reward: two triggers buy one structure and its count is permanent; the structure stands free on an open square as `is_level_structure` (opened with a real tool); the roll is a NEW random structure every run (`_reroll_bonus_structures`); one standing keeps its square through a layout pass; one opened stays gone for the level visit (`spent_bonus_structures`) and a new level deals them again; two never share a square; the count and the roll ride through a save and a load, and a save still counting `bonus_slots` reads them as structures; and both the scorer's text and the readout under the cash line say "structure". |
| `test_board_camera.py` | The infinite board: screen/square conversion, dragging the view, squares far outside the window, the two spaces a square lives in — the WORLD rect a block (and the marble) stands in versus the WINDOW rect an item is drawn in, which only a pan tells apart, so nothing physical can reach for the drawn one (`Game._board_cell_rect` / `Game._board_item_rect`) — and a block's cached geometry riding the same camera as its rect (user report: "some blocks do not move to the position they are supposed to be in when the player moves the board around"): every shape drawn with the board panned lands on the square the camera shows and leaves nothing at its world square (straight and turned), `Block.translate_geometry` giving exactly what a rebuild at the moved rect gives for every shape, every cached PLACE moving while every cached direction stays, the cache coming back where it was, and a whole drawn FRAME carrying the block along; and the HUD, which floats OVER the board as three plates rather than taking a strip off it (user request: "Make each part of the top bar an overlay over the board instead of a separate section, so each part of the top bar should have a gap between it and the edge of the screen"): the board filling the whole window, every plate keeping `PANEL_GAP` from the screen's edges and from its neighbours, no two plates overlapping, the five stat boxes one row of equal size inside the left plate, the nine score boxes equal and in reading order (distance/required/time over chips/total/mult), the marble COUNT reading beside the vertical tube's front slot, the right plate's three rows — MAIN MENU, DECK, then the board-square row SPLIT IN TWO, its BUY and UNLOCK halves side by side and the same width as each other (user request: "split the board square button into 2 buttons: one that buys a board square, and the other that unlocks board squares when toggled") — with the trial beside them, no `BOARD` label over the board (user request: "Remove the board's label"), and the score panel drawn like the other two plates — the drop-down animation is gone (user request: "Remove the scoring display dropping-down mechanic"), so the run's numbers are on screen between rolls as well, and every plate takes the clicks over the board beneath it (`Game.hud_panel_at`), a press on any plate belonging to that plate and never to the board underneath it. And the VOID: a marble whose centre is on a locked square is adrift (`Game._marble_adrift`) and — unlike one still on the board, which keeps the region's padded rect — is handed `physics.UNBOUNDED`, which `keep_in_bounds` leaves completely alone, so a phase-carried marble keeps falling past the clamp it used to stop dead at and is still falling a second later (user report: "When the marble has the phase effect and is falling through locked board squares, it stops at a certain point, even though it isn't colliding with anything. It shouldn't do this"), with R the only way back (user's rule: "Nothing should happen. it should keep falling into the void indefinitely until the player presses 'r' to restart the roll") — and the border being a ONE-WAY GATE (user request: "When a marble is in a locked board square and touches the border between a locked and unlocked board square, allow it through as if there was nothing there, like a one-way gate: the marble can go into an unlocked board square, but cannot go from an unlocked board square to inside a locked board square (unless it has the phase effect)"): `Game._marble_sim_blocks` leaves the board walls out for an adrift marble only, so one adrift two squares left of an island and drifting at it is let through the wall and lands on the board while one on the board moving at the same wall stays on it. |
| `test_item_copies.py` | Several copies of one item: copies are items of their own, one object is never owned twice, a block and its item are one existence, and a portal group's triggers are each door's OWN — only the door the marble used and the door it came out of are spent, so a third copy is never dragged down by a travel it had nothing to do with (user report: "the other two duplicates are triggered even though the marble didn't touch them"), while a portal being put down still takes its nearest partner's count. Selling one copy of a group leaves the rest standing — three doors lose only the one that was sold (and the two that are left still teleport to each other), while selling one of two takes the stranded half with it (user report: "when I sold one of the 3 duplicate portals I told you about, it sold the other two duplicates too"). Also the reserved square: the spot a placed block came from is kept for it, nothing is laid out on it while a free square exists (`_first_free_cell` skips it), an item moved onto it LIVES there and the block's item takes the square that was left behind, and an item caught there when the block was placed elsewhere steps aside to a free square instead of being knocked off the board into the deck (user report), while a square a block really stands on still returns the item to the deck. |
| `test_showman.py` | The Showman card (user request: "Make the 'showman' card do the following: 1 in 10 shop or pack options are replaced with a random item you own"): its line read back from `MAGNITUDES.SHOWMAN_CHANCE` (0.1) and its Legendary whole-card row; the swap itself — nothing without the card, nothing from a Card-cutter-disabled one, the chance as the boundary (a hair under it fires, at it the option is dealt as usual), a hit dealing a COPY of an owned item (a new item with no square and its own id, carrying its quality and magnitude) and nothing offered when the player owns nothing, with the level's structures and any UNIQUE item kept out of the pool; and the two places it reaches — a shop counter's offer becoming one of your own goods in the offer's own cell, a pack's every option likewise, a missed roll leaving both rollers dealing their ordinary stock, and the share of options it swaps over 400 packs landing near a tenth. |
| `test_kept_spots.py` | A kept spot — the inventory square of an item whose block stands elsewhere — is a preference, not a wall (user report: "when only one board unit is empty, I can't place items there, but I can place blocks there"): that the last empty-looking square of a full board IS a kept spot (nothing drawn on it, and an owner named), that an item moves onto it and stays there while the block's item trades its spot for the square the mover left, that a block built over it gives it up rather than leaving two things keeping one square, that a gained item and a dealt hand are seated on it instead of waiting in the stash or the deck, that a genuinely free square still WINS over it and a kept spot is only taken when nothing else is left, that a block's own square is never handed out by the seating fallback, and that being moved off a square resolves into a kept spot — never into the deck. |
| `test_free_items_not_reusable.py` | A free item can never be made reusable (user request: "make all current items not able to make 0-energy items reusable"): `components.can_be_reusable` saying a free item is ineligible and a priced one eligible, the modifier never reaching the words of a free item (no `reusable` chip, `Keyword.survives` false) while a priced one still wears it, and a **DeepSeek** discount that takes a priced item to nothing taking its reusability with it; the two ways in refusing a free target by name and keeping themselves (the Lacquer on a free action and on a free tool, the Reusable graft on a free action, `Modifier.can_apply` saying so, each still working on a priced one); a free item that carries the modifier anyway still being spent by a use (an action thrown away, a tool back in the deck); and **Sheer Luck** no longer wearing `consume` (user request: "remove the 'consume' keyword from the sheer luck card") and never being made reusable either. |
| `test_packs.py` | Packs and the SHOP structure's counter. The data and prices: every pack type and size (the Action Pack is gone — user request: "remove the cabinet structure and action pack" — so there are ten, and the counter's loose action is the plain `Pack.ACTION_KIND` kind rather than a pack), the size ladder (options and keeps), a pack's price from its size, and the odds being the tiers themselves (a structure is drawn by `Structure.RARITIES`, so no separate odds table exists, and a random pack's sources come up as often as their pack types do). Rolling: a pack of each type deals its own goods, a random pack can deal anything another pack might, no pack shows the same option twice, and a rarer ITEM comes up less often — a shape pack deals the Key or the Lock about a fifth as often as any single plain shape, and a tool pack the multi-tool far less than a brick; a BLOCK pack weights each generated block by its own price tier, so one kept roll in five is Legendary and a Common block comes up two to three times as often as a Legendary one (user request: "make the frequency of finding an item in a pack higher if it has a lower rarity"). The COUNTER (user request: "add a new structure, the 'shop' … 10 items plus a reroll button"): the Shop structure's row (revealed, free, on the last level's authored cast), revealing it opening ten offers (seven loose ones plus three packs) and spending the structure, a click buying an offer through the shelf's own purchase path and the offer leaving the counter, an offer that cannot be bought staying put, the reroll dealing ten fresh offers for its fee (or a free reroll, and refusing with neither), the panel owning the clicks and ESC closing it, a refusal to open mid-roll, the counter coming back shut after a save, a Reroll card in hand refreshing it for free and being destroyed, hovering an offer drawing that offer's own info box (its name, its price and a hint that a left click buys it there — a pack saying it is opened afterwards) while the panel's blank space and a shut counter read out nothing, and the counter being a COMMON structure. REROLLS IN PACKS (user request: "add rerolls to packs for the same price as in the shop"): the button reading the counter's own price (and FREE with a credit banked), the paid reroll charging that price and re-dealing the same pack's type and size while its name, its keep and the picks already made stand, a banked free reroll paying instead of the cash, a refusal with neither (the options untouched), a ball pack re-dealt at its own rung (a marble pack per rarity), a marble pack re-dealt from its own tier at its own option count, the card route being free and destroying the card, the card button existing only while one is held (and being unusable without one), and the footer's buttons fitting inside the panel and never overlapping with two buttons or three. Sizes: an item pack walking Normal → Giga and stopping there, a ball pack walking 3 → 5 where every marble pack it deals offers that many options and the top keeps two marbles, the step prices, and the bar tile buying a step (with a refusal for no cash or an unowned pack). And the pack-action rule (user request: "make action packs not need their actions to be used on the spot"): an action kept from ANY pack (a Random pack's, the one pack that may still deal one) joins the ACTION AREA un-fired (a target-free Grace leaves the run's xMult alone, a targeted Deja Vu waits for its click and its S), it does not hold the selection hostage, a pick past the old two-slot cap still lands because the area holds any number of actions (user request: "make the player able to have infinitely many actions"), and a save brings it back in the action area. And the pack overlay being MODAL: a click on an option, on REROLL / REROLL (CARD) or on SKIP is the whole of what it answers — a click on the board, the bar or the dimmed backdrop around the panel leaves the pack open with every option still on the table, and a right-click is no way out either (user request: "when clicking outside of the pack option pop-up, don't close the pop-up"). An effect pack's strengths are rolled magnitudes with no floor or cap, and the counter's offer kinds include the loose `tool`. |
| `test_levels.py` | The levels: their shapes, props, buried enemies, per-marble score and outcome — and the health budget, where a level's enemies add up to exactly the score its run used to require (split by SCORER, doubled by Sky High, zeroed by Grace v2) and every run puts out four structures — on the rings NEAREST its START block, never one on the Start's own square, with no free square closer than the ones they take (user request: "Make structures that spawn in also centered around the start block"), and every level's cast gives up one foe to `LEVEL_ENEMY_CUT` (never the one it buries, never its only one); plus the fight itself, where a hit deals the marble's whole `chips x mult` and then halves both chips and mult instead of wiping them (and an enemy that dies leaves the board) — and the OUTCOME, where a level is cleared by its enemies OR by its score reaching the target (user request: "when the big number that shows the score the player has achieved on a level is greater than the required score, the level should be treated as cleared, and the run dot ui should show a green dot"): a level its score has cleared keeps ROLLING while it owes a foe — T releases the next marble, the damage the last one did stands, and the score is the level's result rather than its length (user report: "In endless mode, the player can repeatedly press t to release marbles. In adventure mode, there is no way to release multiple marbles and have multiple rolls in one level") — prints a WIN (the dot that used to read it is gone with the run/round display, so the record itself is what the tests read), while a target set out of reach leaves a run with a foe standing lost, and Y cannot give up a level its score has already cleared (a marble in flight keeps it waiting, and between rolls — the state an endless wave reaches — Y moves on with the WIN, its cash award and its trial) — and Y, which gives up on a level and counts it lost at any point of it (between a run's rolls and before the first one included) and lays the next one out in the same press. The run dots are gone with the bar's run/round display, so a level its score cleared is checked where the game keeps it: `run_results` says passed and the FAILED box reads 0 (user request: "remove the current run (aka current level) display, the energy bar, and the run dots display, as they are redundant"). Every required score is ten times the old schedule (`REQUIRED_SCORE_START` = 1,000, user request: "multiply all required scores by 10"), so the health budget follows it. |
| `test_enemy_scorers.py` | "Make enemies a scorer": the enemy scorers are scorers (named, coloured, and kept out of the player's catalogue, shop and collection); `Block.is_enemy` is derived from the scorer, so swapping the scorer un-enemies a block; every type is a combination of parts, with the user's own example proved in data (Drifter = rect + gondola + the plain foe scorer, sharing that scorer with the Slime); the behaviours a player must not strip live in the scorer (armour, munch, flight) and no enemy carries one in an effect; the health split is by scorer; and the IMMUNITY — an enemy cannot be sold, Death'd, discarded by Wasteful, sacrificed by Spirit, copied by Recognition (a loose `BlockItem` with an enemy scorer included) or blown up by a Bomb, while the marble can still defeat one, and its info box names its scorer and rule. Then the HANDLING: an enemy is selected like a block, moves AS ITSELF (type, health and plan entry intact) and stays where the player put it through a layout pass, cannot be taken up, and comes apart into every part including its scorer — which leaves the level still OWING the kill and deals no second foe. Its parts rebuild it as a player's `Enemy` at the level's health, killing THAT one pays the debt, taking it apart does not clear the level, and the debt, the settled entries and a rebuilt enemy all ride through a save. Then the RESET: a foe a marble killed stands again at full health with the debt whole when the run is reset, a foe taken apart does not (its parts are already in the player's hands), a foe the player REBUILT is healed back to its own square by the same reset but a rebuilt foe's kill is not undone, a foe whose square was built over is not owed again, and the killed/stripped distinction survives a save. Then DRAWING: selecting an enemy and hovering a square previews the block without crashing (a preview stays a ghost, whatever scorer it wears), and a loose block wearing an enemy scorer draws in its scorer's colour. Then the KEY: pressing **F** takes the selected enemy apart (the message-driven key that was never bound), F with nothing selected only asks for a block, and the board hints name F — not the D that raises a trigger limit. |
| `test_difficulty_five.py` | Difficulty 5, the level that plays TWO trials at once (user request: "add a difficulty, difficulty 5, which has 2 trials per level. For their backgrounds, combine the background of each one such that the tile's background color is the average of the two trials, and each trial's shapes are included in the new background so that the player can see each of the individual shapes and be able to tell which trials the new background tile originated from"): a difficulty-5 run draws two DIFFERENT trials and every lower level draws one (or none, on a clean run), `active_trials` / `_has_trial` answer for either of them, BOTH are applied to the run (Hands tied's cells and Crumbling's fragile cells at once, the second trial's Card cutter disabling the card, Marble weight's factor set), the second trial's picks ride under the decision's `second` key, buying a change deals a whole new pair and buying the trial away clears both, the merged tile's field is the average of the two colours with both trials' shapes on it (neither single tile, and both diagonals of the checkerboard differ), the screen is tiled with it, the trial box names both trials in their own tier colours, the run-scoped rules see both (Long run and Speedrun cancel out, the second trial's Repeats only counts repeats) and both trials and their picks survive a save (a single-trial save writes no `second`). Then the OPENING LEVEL (user request: "the first level on difficulty 5 has 1 trial, not 2 so fix that"): a brand-new difficulty-5 save opens on the two trials its first level plays, a difficulty-3 save opens on the clean run a round starts with, and every opening draw happens at the difficulty the save was created with (start_new_game_in_slot hands it to reset_game). |
| `test_board_zoom.py` | The board's zoom and the HOME button (user requests: "allow the player to zoom in and out of the board", "add a home button below the board square button that sets the position and zoom to what it was when the save was created", "make zoom continuous instead of discrete. When you zoom in, pixels become very grainy, so fix this" and "instead of rendering the board at a normal size and then resizing it, render the board at the intended size so that the board does not look grainy and made of pixels when zoomed in, or blurry when zoomed out. then, remove the zoom in/out limits (infinite zoom in or out)"): a new game opens at the default zoom with the board drawn straight onto the window, the mouse wheel multiplies the zoom by `ZOOM_STEP` a notch either way and NEVER stops (40 notches past the old 2.0 stop and 80 past the old 0.5 one, still zooming), the zoom is continuous (set_zoom keeps any positive value however extreme and refuses only a non-positive/non-finite one, a run of notches gives a run of different zooms, six significant figures), the view's world-pixel size follows any zoom, zooming keeps the world point under the cursor still, screen<->square conversions agree at every zoom (and a click lands on the item the zoomed board draws), a drag moves a zoomed board by the screen delta, `visible_cells` is the OPENED squares the view shows (bounded even at 0.01x); a block drawn at 0.25x..4x is ONE flat colour in its zoomed square — drawn at that size, not resampled, so no blended edge shades — with the square beside it the board's fill, the trial background at 0.25x/0.6x holds the trial's palette colours only, the block stands on its zoomed square, the HUD keeps its own size, the whole window is painted at every zoom, and the board still draws at extreme zooms (0.01x, 60x); a `ScaledCanvas` scales pygame.draw primitives, fills and clips to the window's pixels, a zoomed icon is rebuilt from its own drawing at the shown size (never enlarged from the 40px art), and the shared fonts render at the zoom's pixel size while still measured in world pixels; HOME puts the camera and the zoom back on a click, the home view is what `start_new_game_in_slot` records, it rides through a save (an older save reads as the default view), the button sits under the board-square row clear of the action-upgrade tile, prints the zoom it returns to (including tiny zooms at the far end of the unlimited range), is drawn, and a fresh game resets the zoom. |

A split module only needs:

```python
from tests.game_test_case import *

class MyTests(GameTestCase):
    def test_something(self):
        self.assertEqual(self.game.score_chips, 0)
```
