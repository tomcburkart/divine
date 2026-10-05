# Game design

*Divine* is a cooperative survival game for a group playing together in the same room, each on
their own phone. It is a non-commercial fan project that may be published. Its mechanics take
inspiration from cooperative "stranded survival" board games, but all names, setting, card text
and art are our own.

## Tone

**This is a fun game, not a religious one.** Cards and events should be light-hearted and
comical, e.g.:

> *While out in the woods, you tripped over a root and accidentally cursed. Lose 1 faith.*

Think petty, squabbling gods with bruised egos, not solemn worship.

## Setting (default scenario)

The players are **gods of a polytheistic pantheon** who have been kicked out of **the
Pantheon**, the divine realm, and stranded on earth. They have lost most of their powers: each
keeps a single **perk**. They must survive among the mortals until their exile ends.

- **Faith** is a god's life force. Gods start with **3 faith**, up to a **maximum of 6**
  (both tunable). Gathering costs faith, and so do some events. **Consumables** such as
  ambrosia restore it, but never beyond the maximum.
- At 0 faith a god **turns mortal**: they lose their divinity. For now a mortal is purely an
  observer and can do nothing; later versions may let mortals do minion work for the gods.
  Their whole hand goes into an open **loot pile** (all cards become public), and any god
  can take cards from it during the evening. Unclaimed loot is discarded when night falls.
  The others can restore a mortal through an **apotheosis**, which costs a number of relics.
- **Not tied to any real religion.** The setting is a generic mythology. Draw flavour from
  **Greek mythology** where it helps (nymphs, oracles, sea monsters, ambrosia, grumpy sky
  gods), but avoid Abrahamic imagery and terms.
- **Scenarios are swappable.** The mechanics stay the same while the content changes: cards,
  events, names and flavour text. Other mythologies can be added later as further scenarios.

| Concept | Default scenario name | Notes |
| --- | --- | --- |
| Players | gods | each with one perk |
| Divine realm | the Pantheon | where they are trying to return |
| Life track | faith | also the currency spent on gathering |
| Out of faith | mortal | can be restored |
| Restoring a mortal | apotheosis | costs *n* relics (tunable) |

## Day structure

Each round is one **day**, and each day starts with night. The game lasts a fixed number of
days (tunable).

1. **Night (event).** A global event is drawn and resolved automatically, e.g. a rainstorm, an
   attack, or a chest washed ashore. Its effect may depend on the game state; for example, gods
   without a shelter lose faith in the rain. Players make no decisions here.
2. **Day (gathering).** Each god privately decides **how much faith to sacrifice** for gathering
   and locks it in. A god can lock in 0 to skip gathering. A god who is absent
   (disconnected) when the day starts, or who disconnects before locking in, automatically
   locks in 0. Once every active god has locked
   in, all choices resolve at once:
   - The faith is paid **before** gathering. A god who sacrifices all their faith turns mortal
     at once and gathers nothing. This is legal but pointless.
   - Each point of faith sacrificed draws **one resource card** from the deck.
   - Some perks or upgrades raise this to two cards per faith.
   - Everyone sees the results together. A lock-in can't be undone.
3. **Evening (preparation).** Free-form, with no lock-in and no turn order. Players discuss and
   act step by step:
   - **Give and trade** cards with each other.
   - **Consume** consumables to restore faith. A consumable can't be split: all of its faith
     goes to one god, though it can be given away first.
   - **Projects:** the **leader** starts a project, such as a shelter or a shrine, from the
     available blueprints. Anyone can pledge resources toward it. When the requirements are
     met, the project **completes** and the pledged resources are consumed. That completion is
     the evening's only irreversible step. The leader can also **abandon** an unfinished
     project, which returns all pledged cards to the gods who pledged them. Projects must be
     finished within one evening: ending the evening abandons any unfinished project, so
     night never starts with pledges outstanding.
   - **Apotheosis:** spend the required relics to restore a mortal god.
   - The evening ends and the next night begins when the leader ends it.

## Winning and losing

- **Win:** survive the set number of days. Later versions may add goals, such as completing a
  great temple.
- **Lose:** every god has turned mortal at the same time, so the whole pantheon is mortal
  forever.

## Cards

- **Decks are finite and shuffled.** Gathering draws from the resource deck. Spent cards
  go to a discard pile: consumed, used in a completed project or an apotheosis, or unclaimed
  loot. When the deck runs out, the discard pile is shuffled into a new deck. If both are
  empty, further draws yield nothing. Card types:
  - **plain resources**, used for projects
  - **relics**, needed for apotheosis
  - **consumables** (ambrosia and other whimsical things), which restore faith
- When drawn, each card is **public** or **private** (a property of the card).
  - A public card is visible to everyone.
  - A private card's content is visible only to its holder. The others see that the god holds
    a private card, and its type, but not what it is.
- **Placeholders first.** Cards, events, perks and projects start out as mechanical
  placeholders (e.g. "Resource A", "Consumable +3", "Event: everyone loses 1 faith"). The
  creative content gets filled in once the mechanics work.

## Leader

The first player to join a room is the **leader**. The leader starts and abandons projects and
ends the evening. The leader can hand the role to another player. If the leader disconnects, a
random connected player becomes leader.

## Player count

**Limited to 8 players for now** (one constant). The rules are identical for any number of
players. Raising the limit later is mostly UI and balance work:
- event severity and project costs should scale with the player count
- the day lock-in waits for the slowest player
- the phone UI must show many players compactly

## Assumptions (not yet confirmed; easy to change)

- Giving a card is one-way, so a trade is two gives.
- Only one project at a time.
- Perks are dealt at random at game start.
- Players joining a started game can only take a free seat, not add a new one.

## Open questions

- Tuning numbers and content, to fill in later: number of days, relics per apotheosis,
  perks, project blueprints and their effects, the card mix.

## Implementation status

The full day cycle is implemented with **mechanical placeholder content**
(`src/divine/scenarios/placeholder.py`): "Resource A/B/C", "Relic", "Consumable +1/+3",
five events, three projects (Shelter, Palisade, Shrine) and three perks. The creative content
replaces these later; see `architecture.md` for how scenarios plug in.
