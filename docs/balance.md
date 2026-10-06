# Balance

How hard *The Exile* is, measured with deterministic scripted teams (`agents/scripted.py`),
and how its numbers and the difficulty scale were tuned. Rerun after changing content or
the difficulty settings:

```bash
uv run divine simulate --games 1000 --players 2,3,4,5,6,8 --difficulty 7 \
  --team random --team idle --team hoarder --team investor --team hoarder,investor --team steward
```

These are simple scripts, not optimal play. A thoughtful human table will probably do better
than the best script, so real win rates should land somewhat above the numbers below.

## The strategies

| strategy | gathers with | builds | food |
| --- | --- | --- | --- |
| `random` | any legal action, at random (never ends the game) | | |
| `idle` | nothing, ever | no | eats |
| `hoarder` | the faith above 2 | never pledges; hands materials to builders | eats |
| `investor` | the faith above 1 (`investor:2`: above 2) | pledges whatever is needed | eats |
| `steward` | like an investor | like an investor | first offers it to gods whose perk makes food restore more (God of Sleep, God of Beauty) |

A team lists strategies seated in turn (`hoarder,investor` with 4 players is H, I, H, I).
All scripted gods cooperate the way a table would: they revive mortals as soon as someone
holds 3 relics and pool relics, take all loot, feed a teammate in danger (faith ≤ 2) who has
nothing to eat, and the leader starts the project with the best expected value per card that
the team can afford right now. Agents see only their own observation, the scenario and the
team's strategies, so private cards stay private. An agent never gives the same food card
away twice, so conflicting feeding rules can't pass a card back and forth forever (the
benchmark reports games that hit the step limit as timed out).

## Difficulty

The leader picks a difficulty from 0 to 10 in the lobby (default 7, "Hard"). It changes no
card; it acts in two ways, and both adjust to the number of players `n`:

- **Bad nights come sooner.** The event deck is shuffled with weights: harmful events weigh
  `exp(0.3 × (d − 5) + 0.42 × (n − 4))`, all others 1 (`GameRNG.weighted_shuffled`, the
  Efraimidis–Spirakis method). The deck still holds every card. The first night is always
  harmless.
- **Projects cost more.** Every requirement is multiplied by
  `1 + 0.1 × (d − 5) + 0.022 × d × (n − 4)` and rounded (at least 1).

The constants are `difficulty_step`, `player_scaling`, `cost_step` and `cost_scaling` in
`[settings]` of `exile.toml`, so other themes can calibrate their own.

Share of 800 games won by a `steward` team, per difficulty and player count:

| difficulty | 2p | 3p | 4p | 5p | 6p | 8p |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 96% | 97% | 98% | 98% | 99% | 98% |
| 1 | 94% | 96% | 97% | 97% | 96% | 97% |
| 2 | 92% | 91% | 92% | 94% | 91% | 88% |
| 3 | 85% | 88% | 86% | 84% | 83% | 87% |
| 4 | 78% | 79% | 73% | 77% | 80% | 74% |
| 5 | 67% | 64% | 66% | 72% | 72% | 70% |
| 6 | 54% | 55% | 59% | 62% | 59% | 60% |
| **7** | **44%** | **47%** | **51%** | **46%** | **48%** | **51%** |
| 8 | 33% | 41% | 33% | 41% | 43% | 47% |
| 9 | 30% | 31% | 27% | 33% | 33% | 47% |
| 10 | 23% | 22% | 21% | 28% | 30% | 37% |

Every level means about the same chance of winning for any group size, mostly within ±5
points (the noise at 800 games is about ±3). The exception is 8 players at levels 8–10,
up to 15 points easier: at that size the deck order is already as harsh as it gets. The labels in the lobby are
Gentle (0–2), Easy (2–4), Normal (4–6), Hard (6–8) and Heroic (8–10).

**How it was calibrated.** Reordering the deck alone was the first idea. It is continuous,
but it runs out: once every night after the first is harmful, a good big group still wins
about 80%. Scaling costs with the group then fixes the player count (bigger groups gather
more, so they would otherwise build everything), and a cost step per level widens the
range at both ends. Small groups needed the harm scaled down more than big groups needed
it scaled up (`player_scaling` 0.42), and big groups need a cost surcharge only at higher
levels, hence `cost_scaling × d`. Costs are rounded, not rounded up, or every requirement
jumps by a whole card as soon as the factor exceeds 1.

## Results at the default difficulty (7)

Share of 1000 games won:

| team | 2p | 3p | 4p | 5p | 6p | 8p |
| --- | --- | --- | --- | --- | --- | --- |
| random | 2% | 2% | 2% | 1% | 1% | 2% |
| idle | 39% | 30% | 22% | 15% | 13% | 11% |
| hoarder | 28% | 22% | 17% | 14% | 14% | 11% |
| investor | 43% | 45% | 48% | 44% | 47% | 50% |
| hoarder,investor | 41% | 37% | 40% | 32% | 32% | 34% |
| **steward** | **44%** | **47%** | **52%** | **47%** | **50%** | **53%** |

Gods mortal at the end of an average game (steward): 1.2 of 2, 2.2 of 4, 3.7 of 6, 4.7 of 8.
Steward teams complete 2–5 projects per game.

- **The best strategy is `steward`:** invest (gather down to 1 faith, build whatever the
  team can afford) and route food to the gods whose perk adds faith when eating. It beats
  plain investors by 0–4 points at every group size.
- **Building is what wins.** Teams that never build (`idle`, `hoarder`) do much worse, and
  the gap grows with the group, because bigger groups face more bad nights and only
  projects scale with them. A card restores only about 0.64 faith on average, so gathering
  costs more faith than it brings back unless the cards also go into projects.
- **Mixing is worse than all-investing:** hoarders hand over their materials but gather
  less and never pledge.

## Looking for a better strategy

Each idea was tested against `investor` with 500–2000 games per cell. Win rates move by
about ±2 points between runs of 1000 games, so only bigger differences count.

| idea | result |
| --- | --- |
| **Feed the gluttons**: give food to God of Sleep / God of Beauty (+1 faith per food) | **+1 to +4 points everywhere; kept in `steward`** |
| Efficient gathering: most cards per faith (e.g. God of Mischief gets 2 cards for 1 faith) | +3 with 2 players, −3 with 6–8; an option (`efficient=1`) |
| Value protection by the deaths and team wipes it prevents at the gods' current faith | +1 to +3 before costs scaled; 0 to −11 after (protection got pricier, so fewer projects); removed |
| An "anchor": keep one sturdy god out of gathering and feed it, so the gods never all fall at once | −4 to +1; removed |
| Save materials for the most valuable project (the Heavenly Pavilion) instead of building what's affordable | −2 to −8: fewer projects get built at all; removed |
| Keep more faith while the team can't shelter everyone from a Storm | −2 to −28: too few cards; removed |
| Keep more faith in the last days | no effect; removed |
| Mixed reserves (half the team keeps 2 faith) | −1 to −8 |

Conclusion: **materials are the bottleneck.** Anything that gathers less or builds less
loses, and the order of the event cards decides most games. With the current rules a
simple script is already close to the best it can do; the remaining gains are small.

## What we learned

- **Before tuning, doing nothing won.** Never gathering won 94–100% of games, because
  harm and blessings roughly cancelled out, and you only lose when every god is mortal at
  once. Even random play won 9–41%.
- **Projects work as a group.** Taking any single project out of the game changes the
  investors' win rate by 4 points at most, because others fill the gap.
- **The first night could end the game.** With Storm and Volcano at −3 (the starting
  faith), a 2-player game was lost on night 1 about 5% of the time, before anyone had
  played. The first night is now always harmless.
- **"Hard" means many mortals.** At a ~50% win rate, about half the gods are mortal at the
  end of the game. With the current loss rule the game can only get harder by making more
  gods mortal for longer, and mortals can do nothing. Letting mortals help (the planned
  "minion work"), or a different loss rule (for example losing when half the gods are
  mortal at dawn), would make a hard game more fun.
- **Partial cover by share didn't work.** "Protect half the gods" barely mattered,
  because the weakest gods go first and they are the ones at risk. A fixed count
  (`shelters`) is used instead.

## Tuning history

**Round 1: content numbers** (all in `exile.toml`, plus two new content fields: `uses` on
perks, `shelters` on projects):

- Events (31 → 38 cards): Storm −2 → −3 and 1 → 5 copies; Unscheduled Volcano −1 → −3,
  2 copies; The Worst Mosquitoes −1 → −2, 2 copies; Unexpected Rain, The Unreasonably Loud
  Frog and The Mortals Are Angry 2 copies each; The Mortals Are Praying and Uneventful
  Night 2 → 1 copy; The Hot Spring +2 → +1.
- Perks: God of Foresight, God of War and God of Preparedness (shield 1) work only twice.
- Projects (base costs, at difficulty 5 with 4 players):

  | project | cost before → after | shelters |
  | --- | --- | --- |
  | Mortal Cottage | 2 → 4 | 2 |
  | Divine Shelter | 3 → 5 | 2 |
  | Heavenly Pavilion | 4 → 6 | 3 |
  | Divine Campfire | 2 → 4 | 2 |
  | Divine Watchtower | 4 → 6 | 3 |
  | Shrine of Mild Importance | 2 → 4 | 2 |
  | Temple of Questionable Engineering | 5 → 8 | 3 |
  | Oracle's Tent | 2 → 4 | 2 |
  | Ambrosial Storage | 3 → 5 | everyone |
  | Cloud Bridge | 2 → 3 | |
  | Winged Donkey | 3 → 5 | |
  | Golden Harvester | 4 → 6 | |

  Winged Donkey and Cloud Bridge give every gatherer extra cards, so at 4 players the old
  Donkey turned 3 cards into 8 and was the investors' most-built project.
- What moved the numbers most (4 players, investors): starting faith 3 → 2 (−20 points;
  not used, a first-night Storm could then end the game), shield perks at 1 use instead
  of 2 (about −10), Mosquitoes −1 → −2 (about −10), a −3 Storm and Volcano (about −10),
  project costs +1 (about −5). Limiting the draw and consume perks, raising relics per
  apotheosis to 4 and making protections single-use each changed less than 3 points.
- Result: the best team won 30% with 2 players but 73% with 8.

**Round 2: difficulty and player scaling** (engine: `GameState.difficulty`, the weighted
event shuffle, scaled project costs, a harmless first night; lobby slider; protocol v3).
Result: see the tables above.

**Unchanged throughout:** 8 days, start 3 faith, max 6, 3 relics per apotheosis,
resources, relics, consumables, and the draw and consume perks.
