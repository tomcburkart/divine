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

## Choosing characters

Right after the game starts, every god's character card lies face down: one card per perk,
or more if there are more players than perks. Each player taps a card, which flips over for
everyone and makes that god theirs. The first tap on a card wins; anyone who taps a card
just taken gets a friendly "someone was faster" and picks another. Absent players get the
first free card automatically. When everyone has a god, the leader taps **Let night fall**.

## Day structure

Each round is one **day**, and each day starts with night. The game lasts a fixed number of
days (tunable).

1. **Night (event).** A global event is drawn and resolved automatically (the very first
   night is always a harmless one, so nobody can lose before playing a day), e.g. a rainstorm, an
   attack, a chest washed ashore, or a blessing that restores faith. Its effect may depend on
   the game state; for example, gods without a shelter lose faith in the rain. Players make no
   decisions here. The event stays on screen until the leader taps **End night**, so nobody
   is rushed into the morning.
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

## Difficulty

Before the game the leader sets a **difficulty** from 0 to 10 with a slider in the lobby
(Gentle, Easy, Normal, Hard, Heroic; default 7, Hard); everyone sees it. No card changes.
Instead:
- **Bad nights come sooner.** The event deck is shuffled so that harmful events are more
  likely to come up early at higher difficulty, and later (often after the game is over)
  at lower difficulty. The first night is always harmless.
- **Projects cost more** at higher difficulty and less at lower difficulty.

Both also **adjust to the number of players**, because bigger groups gather more and
have an easier time: with more gods, bad nights come sooner and projects cost more. They
are tuned so that a level means about the same chance of winning for any group size: for
a good team about 97% at 0, 68% at 5, 48% at 7 and 25% at 10 (see `docs/balance.md`).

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
- Content lives in theme files; see "Content" below.

## Leader

The first player to join a room is the **leader**. The leader ends the night, starts and
abandons projects, ends the evening, and can **end the game early** for everyone. The leader can hand the role to another player. If the leader disconnects, a
random connected player becomes leader.

## Leaving

Any player can leave a game from the menu; their seat becomes free for someone else to take
over. When a game is over (won, lost or ended), everyone returns to the main screen. A
player who loses the connection can come back into their own seat, or anyone can take a
free seat.

## Hosting and joining

Everyone plays in the same room, on the same Wi-Fi. There are two ways to host, and the
game is the same in both:

- **One phone hosts** (the website). Nothing to install and no server. One player taps
  **Host a game**, and their phone runs the game for everyone while they play on it too.
  Every other player taps **Join a game** and pairs with two scans: they scan the host's
  invite, then the host scans the answer their phone shows. There is no room code.
  - The host can see the whole game state in their browser if they go digging, private
    cards included. That is accepted: it's a friendly game among people in one room.
  - The host's phone is the game. It must stay awake with the page open (the page keeps the
    screen on); if it closes the page, the game stops for everyone.
  - A player who drops out (their phone slept, or they reloaded) pairs again: the host taps
    ☰ → **Pair a phone** and they scan as before, and they get their seat back.
  - The host's phone saves the game after every move. If it reloads, the host taps
    **Resume the saved game**, and the game comes back **paused**: nobody is moved for
    automatically (no 0-faith lock-ins) while the others pair again. The host taps
    **Continue** when everyone is back, or to go on without those who aren't.
- **A computer hosts** (`divine server`, with uv or Docker). Players open the address it
  prints, one creates a game, and the others join with the 4-character room code.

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

## Content: "The Exile" theme

The default theme is `src/divine/scenarios/exile.toml`. It is built from the suggestions in
`content-suggestions.md`, and swapping in a different file swaps the theme.

- **Resources:** three, Aether, Ambrosia and Celestial Wood (31 cards in total).
- **Relics:** 10 different ones, private.
- **Consumables:** 19 different ones, 25 cards in total, restoring 1–3 faith. The +3 ones
  are private.
- **Perks:** 8, each with a serious name ("God of Foresight") and a silly nickname
  ("Insufferable Foresight"). The three shield perks work only twice per game.
- **Event categories:** weather, wildlife, mortals, monster, divine, accident and resource.
- **Projects:** 13, each either protecting against harmful events of certain categories or
  improving gathering. Most come in two versions: a cheaper single-use one (4–5 cards,
  shelters 2 gods) and an expensive permanent one (6–8 cards, shelters 3 gods). These are
  base costs; the difficulty and the number of players scale them.
- **Events:** 38 event cards, all different. Each has a category, a flavour quote, a short
  story, and an effect on every god, one random god, or the god with the least faith.
  - The balancing pass had made extra copies of six events. Each copy is now a unique event
    with its own picture, and the same category and effect as the copy it replaced, so the
    deck's balance is unchanged.
  - The new events are Fancy Hail; Night of Endless Thunder, Wind With Opinions, Too
    Close for Comfort and Heat Wave (all variants of Storm); Snakes!; Quack
    Quack; The Boy Who Cried Wolf; and Mind the Gap. Their text is the best of the owner's
    `resources/new-events.md` and a second draft.

**Art** is cut from the collages in `resources/`:
- 33 of the 38 events have their own round illustration, shown at the top of the night
  card. A Very Good Sunrise, Uneventful Night, Raccoons of Unusual Confidence, The Lost
  Shepherd and The Hot Spring still show a generic star.
- All 19 consumables, 10 relics and 13 projects have pictures, shown on their cards and in
  chips.
- All 8 gods have portraits, shown on character cards, as avatars and with perks. Each
  also has 5 sprite poses (cut from `resources/gods-sprites.png`). In the camp, every god
  stands by the campfire, switching to a random pose every few seconds and hovering
  gently.
- Resources still use emoji icons.
- **The camp** (`exile/camp.webp`, cut from `resources/camp-background-image.png`) is shown
  at the top of every game screen. The gods stand in a ring around the campfire,
  spread evenly whatever their number, with their name, faith, status and the leader's
  crown. The empty clearings are kept for projects, to be drawn there later. Tapping a god shows
  their details.
  - The lighting follows the phase: plain by day, warm at dusk, moonlit at night with the
    fire glowing.
  - The wide version (`exile/camp-wide.webp`) is the backdrop of the home, lobby and
    game-over screens.
  - Players stand there as animated character sprites once they have flipped their god;
    before that, they appear as a letter avatar.

**Mechanics added for this content.** These are small typed fields, with no new phases or
actions:
- events can target one random god or the weakest god
- projects protect against event categories, and protection cancels only the harmful part
  of an event
- single-use projects
- projects that add cards to gathering
- perks that only apply for certain sacrifice amounts
- perks that work only a limited number of times per game (`uses`)
- projects that shelter only a limited number of gods from each event, the weakest first
  (`shelters`); several projects add up

**Where the theme departs from the suggestions:**
- **Ambrosia** is only a resource. The consumable "Ambrosia" was dropped to avoid two cards
  with the same name.
- **Mortal Cottage** protects everyone once instead of protecting one god, because
  per-god protection would need project ownership.
- **"Draw a resource and a relic"** became "draw 2 cards", because the deck is mixed.
- **God of Thrift** finds +2 cards with at least 3 faith sacrificed, so it isn't strictly
  worse than God of Plenty.
- **Balance:** as written, the suggested events were much harsher than the tuned
  placeholders. So several "everyone loses faith" events became "one random god", and six
  events were added in the same voice: A Very Good Sunrise, Uneventful Night (×2), Raccoons
  of Unusual Confidence, The Lost Shepherd, and The Hot Spring.

**Balance** (tuned with scripted agents, see `docs/balance.md`; to be confirmed by playtesting):
- Default difficulty 7 (Hard): the best scripted team wins about 45–50% of games with any
  number of players. The leader can change it (see "Difficulty").
- 25 of the 66 cards in the deck restore faith, worth about 0.64 faith per card drawn, so
  gathering only pays off together with projects and perks.
- Of the 38 event cards, 15 cost every god faith (5 Storms at −3), 9 harm one god, 1 costs
  everyone a card, 5 restore faith, 7 hand out cards, and 1 does nothing. Before
  protections and difficulty, a god loses about 0.7 faith per night.
- Known limit: a hard game means many gods end it mortal (see `docs/balance.md`).
