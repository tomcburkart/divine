# Divine — Creative Content Expansion

## Design Constraints

- Do **not** change the game mechanics or introduce new effect types at this stage.
- Keep the existing mechanics and typed effect vocabulary exactly as they are.
- Reduce the resource system to **three resources**.
- Resources should feel **mythological**, rather than generic survival materials.
- Projects should be tightly connected to the three resources and primarily serve one of two purposes:
  1. Protect gods from negative night events.
  2. Improve or modify resource gathering.
- Keep the number of projects reasonably large, but make each project mechanically understandable from its resource requirements.
- Keep the existing event categories:
  - `weather`
  - `wildlife`
  - `mortals`
  - `monster`
  - `divine`
  - `accident`
  - `resource`
- Events can reuse the same mechanical effects. Variety should primarily come from their names, flavor, and stories.
- Every event should have:
  - **Name**
  - **Category**
  - **Flavor** — a short quote shown on the card
  - **Story** — a short paragraph describing what happened
  - **Mechanical effect**
- Relics should have:
  - **Name**
  - **Flavor/funny statement**
- Consumables should have:
  - **Name**
  - **Faith value**
  - **Flavor**
- Perks should have both:
  - A **serious/mythological god name**
  - A **funny alternative name**
  - Mechanical effect
  - Flavor text
- Tone: mythological but fundamentally silly. These are gods with bruised egos who are stranded among mortals. Avoid solemn religious language.
- Greek-mythology-inspired elements are fine, but do not directly use real-world religious worship or Abrahamic imagery.
- The game should feel like a coherent mythology rather than a collection of unrelated jokes.

---

# 1. Resources

Limit the game to exactly **three resources** for now.

The resources should be broad enough that many different projects can use them, while each should have a strong mythological identity.

### Aether
The mysterious substance of the divine realm: glowing, intangible, slightly ridiculous.

Possible flavor:
> "It is difficult to explain what Aether is. It is even more difficult to explain why you have been carrying it in a bucket."

Use for:
- magical/divine projects
- protection from supernatural events
- divine structures
- enhancing gathering

### Ambrosia
The legendary substance of the gods, treated here as a surprisingly practical construction material.

Possible flavor:
> "Apparently the gods used to eat this. Now you're using it to repair a roof."

Use for:
- shelters
- healing/restoration-related projects
- projects that protect against weather or mortal hardship
- gathering improvements

### Celestial Wood
Wood from trees that allegedly grow somewhere between heaven and Earth.

Possible flavor:
> "It looks like wood. It weighs like wood. It occasionally whispers."

Use for:
- structures
- shelters
- tools
- gathering improvements
- physical protection

These three resources should replace the previous generic list of wood/stone/rope/etc. Do not introduce additional resource types for now.

---

# 2. Perks

Keep both a serious name and a funny alternative name. We can decide later which naming style becomes canonical.

Each perk should have a small mechanical effect compatible with the current system.

## God of Foresight
**Funny name:** Insufferable Foresight

**Effect:** `event_shield`

**Flavor:**
> "I knew this would happen."

---

## God of Thrift
**Funny name:** The Accountant

**Effect:** `extra_draw +1` when sacrificing at least 2 faith.

**Flavor:**
> "You call it hoarding. I call it resource management."

---

## God of Plenty
**Funny name:** More Is More

**Effect:** `extra_draw +1`

**Flavor:**
> "Why gather one thing when you could gather slightly more of the same thing?"

---

## God of Sleep
**Funny name:** Professional Napper

**Effect:** `consume_bonus +1`

**Flavor:**
> "A well-rested god is a productive god. Eventually."

---

## God of War
**Funny name:** Violence Solves Everything

**Effect:** `event_shield`

**Flavor:**
> "Have you considered hitting the problem?"

---

## God of Beauty
**Funny name:** Blessed by Good Taste

**Effect:** `consume_bonus +1`

**Flavor:**
> "This ambrosia tastes significantly better when consumed from a nicer cup."

---

## God of Preparedness
**Funny name:** Unreasonably Prepared

**Effect:** `event_shield`

**Flavor:**
> "Of course I brought one."

---

## God of Mischief
**Funny name:** Technically Not Cheating

**Effect:** `extra_draw +1` when sacrificing exactly 1 faith.

**Flavor:**
> "I wouldn't call it cheating. I would call it creative interpretation."

---

# 3. Projects

Projects should be constructed exclusively from the three resources above.

The main design space is:

- Protection against negative night events.
- Protection for a specific god.
- Reusable protection.
- One-time protection.
- Improved gathering.
- More resources from gathering.
- Thematically absurd divine infrastructure.

Do not introduce new mechanics. Where a project says "protection", use the existing project/event protection mechanisms.

## Divine Shelter
**Cost:** 2 Celestial Wood + 1 Ambrosia

**Effect:** Protects the group from a weather event once.

**Flavor:**
> "It is technically a shelter. The fact that three walls are missing is a design choice."

---

## Heavenly Pavilion
**Cost:** 2 Aether + 1 Celestial Wood

**Effect:** Reusable protection against weather events.

**Flavor:**
> "A normal shelter keeps out the rain. This one keeps out the concept of rain."

---

## Mortal Cottage
**Cost:** 2 Celestial Wood

**Effect:** Protects one god from a negative weather event.

**Flavor:**
> "The mortals built these without divine powers. You refuse to be shown up by mortals."

---

## Shrine of Mild Importance
**Cost:** 1 Aether + 1 Ambrosia

**Effect:** Provides protection against one divine event.

**Flavor:**
> "It is not a temple. It is barely even a shrine. Please stop asking."

---

## Oracle's Tent
**Cost:** 1 Celestial Wood + 1 Aether

**Effect:** Protects against one event.

**Flavor:**
> "The oracle predicted that something bad would happen. She declined to specify what."

---

## Divine Watchtower
**Cost:** 2 Celestial Wood + 1 Aether

**Effect:** Reusable protection against one category of negative events.

**Flavor:**
> "From up here, you can see danger approaching. Unfortunately, danger can also see you."

---

## Winged Donkey
**Cost:** 1 Ambrosia + 1 Celestial Wood + 1 Aether

**Effect:** The next gathering produces two additional resources. The Winged Donkey then flies away.

**Flavor:**
> "You finally found a practical use for divine livestock."

This is intentionally a one-use gathering improvement.

---

## Golden Harvester
**Cost:** 2 Ambrosia + 1 Aether

**Effect:** Improves gathering for one god.

**Flavor:**
> "It was forged by the gods. It is therefore completely unnecessary."

---

## Ambrosial Storage
**Cost:** 2 Celestial Wood + 1 Ambrosia

**Effect:** Protects gathered resources from one negative night effect that would otherwise cause resource loss.

**Flavor:**
> "A normal pantry would have been cheaper."

---

## Cloud Bridge
**Cost:** 1 Aether + 2 Celestial Wood

**Effect:** Improves gathering once.

**Flavor:**
> "It seemed like a shortcut. Then someone remembered that clouds are not solid."

---

## Temple of Questionable Engineering
**Cost:** 2 Aether + 2 Celestial Wood + 1 Ambrosia

**Effect:** Reusable protection against divine events.

**Flavor:**
> "No architect will admit to designing it."

---

## Divine Campfire
**Cost:** 1 Celestial Wood + 1 Ambrosia

**Effect:** Protects the group from one negative night event.

**Flavor:**
> "The flames are divine. The smoke is unfortunately still normal."

---

## Giant Wooden Horse
**Cost:** 3 Celestial Wood + 1 Aether

**Effect:** No mechanical effect.

**Flavor:**
> "Everyone agrees this is an excellent idea. Nobody remembers why."

This can serve as a deliberately useless comedic project.

---

# 4. Events

Events should have deliberately reusable mechanics. The narrative should make the game feel much less repetitive even when several events mechanically do the same thing.

Each event has:

- **Name**
- **Category**
- **Flavor**
- **Story**
- **Effect**

## Unexpected Rain

**Category:** `weather`

**Flavor:**
> "Surely this will pass."

**Story:**
> Just as everyone was settling down for the night, the sky opened without warning. Within seconds, the camp was soaked. One god attempted to command the clouds to stop and was deeply offended when they refused to listen.

**Effect:** All gods lose 1 faith unless protected by Shelter.

---

## The Worst Mosquitoes

**Category:** `wildlife`

**Flavor:**
> "Why are they so large?"

**Story:**
> A swarm of mosquitoes descended on the camp. They seemed particularly interested in divine blood, perhaps because it tastes better. By morning, several gods had enormous bites and one had declared mosquitoes a mortal enemy.

**Effect:** All gods lose 1 faith.

---

## Wild Boar

**Category:** `wildlife`

**Flavor:**
> "Do not make eye contact."

**Story:**
> A wild boar charged through camp, scattering supplies and dignity in equal measure. One god attempted to intimidate it. The boar was unimpressed.

**Effect:** One god loses 2 faith.

---

## Washed-Up Chest

**Category:** `resource`

**Flavor:**
> "Treasure!"

**Story:**
> Something large washed ashore during the night. Inside was a collection of surprisingly useful things. Nobody knows where the chest came from, but everyone agrees that asking questions would probably make the treasure disappear.

**Effect:** Draw 2 resources.

---

## Ancient Offering

**Category:** `mortals`

**Flavor:**
> "Finally, someone appreciates us."

**Story:**
> At dawn, the gods discovered a small offering left by mortals near the edge of the camp. It was clearly intended for some deity, although nobody could remember which one. Everyone agreed to accept it on behalf of the divine community.

**Effect:** Draw 1 resource and 1 relic.

---

## Questionable Berries

**Category:** `wildlife`

**Flavor:**
> "They look delicious."

**Story:**
> Someone found a bush covered in beautiful glowing berries. Naturally, someone ate one. There was a brief silence, followed by a loud scream from somewhere behind the camp. The berries have since been declared "probably fine."

**Effect:** One random god loses 1 faith.

---

## Mysterious Stranger

**Category:** `mortals`

**Flavor:**
> "Are you... gods?"

**Story:**
> A strange mortal appeared at the edge of camp carrying a basket. They stared at the gods for a long time, left the basket on the ground, and walked away without saying another word. Nobody knows whether this was an act of worship, pity, or simply a very confused picnic.

**Effect:** All gods gain 1 faith.

---

## Storm

**Category:** `weather`

**Flavor:**
> "That sounds expensive."

**Story:**
> Thunder shook the ground throughout the night. Lightning struck dangerously close to camp several times. One god claimed to be controlling the storm, right up until a tree fell directly onto their sleeping area.

**Effect:** All gods lose 2 faith unless protected.

---

## The Mortals Are Praying

**Category:** `mortals`

**Flavor:**
> "They remembered us!"

**Story:**
> Somewhere nearby, a group of mortals began praying. Nobody could make out exactly what they were asking for, but the gods could feel their attention. Several gods immediately began arguing over which of them was receiving the prayers.

**Effect:** All gods gain 1 faith.

---

## The Mortals Are Angry

**Category:** `mortals`

**Flavor:**
> "Perhaps we deserve this."

**Story:**
> A group of mortals gathered nearby and loudly complained about the gods. The complaints were surprisingly specific. Several gods recognized their own names being mentioned and insisted that the accusations were completely unfounded.

**Effect:** All gods lose 1 faith.

---

## Minor Earthquake

**Category:** `accident`

**Flavor:**
> "Was that supposed to happen?"

**Story:**
> Just as everyone was falling asleep, the ground began shaking underneath the camp. Luckily, nothing serious happened. Unfortunately, one god was so frightened that they fainted and had to be carried back to bed.

**Effect:** All gods lose 1 faith unless protected by Shelter.

---

## Divine Intervention

**Category:** `divine`

**Flavor:**
> "You're welcome."

**Story:**
> A strange glow appeared above the weakest god in camp. Nobody knows which higher power caused it, and nobody is willing to admit responsibility. The glow vanished almost immediately, leaving behind a small pile of useful materials.

**Effect:** The god with the least faith draws 2 resources.

---

## Fallen Star

**Category:** `divine`

**Flavor:**
> "That was definitely mine."

**Story:**
> A star fell from the sky and landed somewhere nearby with a tremendous crash. Several gods immediately claimed ownership. After a brief argument, they discovered that none of them could remember what the star was supposed to do.

**Effect:** Draw 2 resources.

---

## The Unreasonably Loud Frog

**Category:** `wildlife`

**Flavor:**
> "RIBBIT."

**Story:**
> A frog appeared near the camp during the night and proceeded to make an astonishing amount of noise. Nobody slept properly. By sunrise, one god had sworn revenge against the entire amphibian kingdom.

**Effect:** All gods lose 1 faith.

---

## Divine Bureaucracy

**Category:** `divine`

**Flavor:**
> "Your request has been denied."

**Story:**
> A messenger from the Pantheon arrived carrying an enormous stack of paperwork. Unfortunately, it was addressed to the wrong gods. The messenger apologized, stamped several forms anyway, and disappeared.

**Effect:** One random god loses 1 faith.

---

## The Helpful Nymph

**Category:** `mortals`

**Flavor:**
> "You look terrible."

**Story:**
> A nymph emerged from the forest, looked at the gods, and immediately started laughing. After recovering, she took pity on them and left behind several useful things before disappearing back into the trees.

**Effect:** Draw 2 resources.

---

## Something in the Woods

**Category:** `monster`

**Flavor:**
> "Don't worry. I definitely saw it."

**Story:**
> Something enormous moved through the trees during the night. Nobody got a good look at it. One god insists it had six heads. Another claims it was just a deer. The third refuses to discuss the incident.

**Effect:** One god loses 2 faith.

---

## The Very Small Sea Monster

**Category:** `monster`

**Flavor:**
> "It's adorable."

**Story:**
> A tiny sea monster crawled onto the beach and wandered through camp. It knocked over several supplies before getting stuck inside a bucket. Eventually someone returned it to the ocean.

**Effect:** One god loses 1 faith.

---

## Ambrosia Shortage

**Category:** `resource`

**Flavor:**
> "Who drank all of it?"

**Story:**
> The gods discovered that their carefully stored ambrosia had mysteriously disappeared overnight. Nobody admitted to eating it. Everyone immediately accused everyone else.

**Effect:** All gods lose 1 faith.

---

## Suspiciously Generous Mortal

**Category:** `mortals`

**Flavor:**
> "This seems legitimate."

**Story:**
> A mortal approached the camp carrying a large bundle of supplies and offered it without asking for anything in return. This was immediately recognized as suspicious. After several minutes of discussion, the gods decided to take the supplies anyway.

**Effect:** Draw 2 resources.

---

## The Sky Is Falling

**Category:** `divine`

**Flavor:**
> "Probably fine."

**Story:**
> Something fell from the sky during the night. Then something else fell. Then several more things fell. Eventually the gods realized they were merely being pelted with harmless celestial debris, although one particularly unlucky god was hit repeatedly.

**Effect:** One random god loses 1 faith.

---

## Unscheduled Volcano

**Category:** `accident`

**Flavor:**
> "Was that there yesterday?"

**Story:**
> A small volcano appeared in the distance overnight. Nobody remembers seeing it before. It produced a modest amount of smoke and an impressive amount of panic before going quiet again.

**Effect:** All gods lose 1 faith unless protected.

---

## The Divine Picnic

**Category:** `mortals`

**Flavor:**
> "They left food!"

**Story:**
> A group of mortals held a picnic nearby and accidentally left several things behind. The gods waited until everyone had gone before rushing over to investigate. It was not dignified, but it was effective.

**Effect:** Draw 2 resources.

---

## Oracle's Bad Feeling

**Category:** `divine`

**Flavor:**
> "Something bad is going to happen."

**Story:**
> The oracle woke everyone in the middle of the night because she had experienced a terrible vision. After several minutes of panic, it turned out the vision was about a particularly unpleasant dream she had the previous evening.

**Effect:** One god loses 1 faith.

---

# 5. Relics

Relics should feel like fragments of the old divine world. They should be mechanically interchangeable for apotheosis, but narratively distinct.

## Broken Divine Seal

**Flavor:**
> "It was probably important before someone broke it."

---

## Fragment of the Pantheon Gate

**Flavor:**
> "You could go home with this. Unfortunately, it's only a brick."

---

## Oracle's Eye

**Flavor:**
> "It knows what you did. It is choosing not to tell anyone."

---

## Unreasonably Shiny Pebble

**Flavor:**
> "You are not entirely sure this is a relic, but nobody can stop staring at it."

---

## Golden Laurel

**Flavor:**
> "At least someone still recognizes your greatness."

---

## Thunderbolt Fragment

**Flavor:**
> "Do not lick it."

---

## Immortal's Sandal

**Flavor:**
> "It is somehow always the correct size."

---

## Piece of a Divine Statue

**Flavor:**
> "The resemblance is flattering, although the nose is questionable."

---

## Star-forged Coin

**Flavor:**
> "It has no monetary value, but it makes you feel extremely important."

---

## Celestial Key

**Flavor:**
> "It opens something. Nobody knows what."

---

# 6. Consumables

Consumables should be significantly more varied and mystical than ordinary food. All remain compatible with the existing consume mechanic.

Each should have a faith restoration value and its own flavor.

## Ambrosia
**Faith:** +3

**Flavor:**
> "Classic. Reliable. Completely impossible to pronounce correctly after three cups."

---

## Nectar
**Faith:** +2

**Flavor:**
> "Sweet enough to make you briefly forgive everyone else."

---

## Dewdrop of Dawn
**Faith:** +1

**Flavor:**
> "Collected at sunrise from a flower that insists it is not a flower."

---

## Celestial Sandwich
**Faith:** +2

**Flavor:**
> "Bread, cheese, something glowing, and absolutely no explanation."

---

## Eternal Flame
**Faith:** +2

**Flavor:**
> "Not so eternal."

---

## Mortal Snack
**Faith:** +1

**Flavor:**
> "You survived for thousands of years and somehow this is the most satisfying thing you've eaten."

---

## Mystery Stew
**Faith:** +2

**Flavor:**
> "Nobody remembers who cooked it. Nobody wants to know."

---

## Golden Apple
**Faith:** +3

**Flavor:**
> "There is absolutely no reason three gods should be fighting over this."

---

## Moonlit Fig
**Faith:** +2

**Flavor:**
> "It tastes like fruit, moonlight, and questionable decisions."

---

## Ambrosia Biscuit
**Faith:** +1

**Flavor:**
> "The gods once considered this a delicacy. Standards have clearly declined."

---

## Phoenix Egg
**Faith:** +3

**Flavor:**
> "It is warm. It is glowing. It is probably not supposed to be eaten."

---

## Cloudberry of the Gods
**Faith:** +2

**Flavor:**
> "It floats slightly above the plate."

---

## Forbidden Grape
**Faith:** +2

**Flavor:**
> "Nobody remembers why it was forbidden. Nobody wants to be the first to find out."

---

## Tear of a Nymph
**Faith:** +1

**Flavor:**
> "Apparently these are nutritious. Emotionally, this feels questionable."

---

## Comet Candy
**Faith:** +1

**Flavor:**
> "It tastes like sugar and impending astronomical events."

---

## Dragon's Breakfast
**Faith:** +3

**Flavor:**
> "Mostly eggs. Probably."

---

## Divine Leftovers
**Faith:** +3

**Flavor:**
> "Someone cooked this yesterday. It has somehow become more powerful overnight."

---

## Ambrosial Soup
**Faith:** +2

**Flavor:**
> "Nobody knows what is in it, but it glows reassuringly."

---

## Starfruit
**Faith:** +1

**Flavor:**
> "Literally contains a tiny star."

---

## Potion of Questionable Immortality
**Faith:** +2

**Flavor:**
> "The label says 'probably immortal.'"

---

# 7. Content Philosophy

The overall creative direction should follow these principles:

### Mythology first, comedy second

The world should feel like a coherent mythology that happens to be populated by incompetent, petty gods.

### Reuse mechanics, vary stories

There is no need for every event to have a unique mechanical effect. Ten different stories can all cause `lose 1 faith`, while making the game feel much more varied.

### Projects should answer a practical problem

When designing new projects, ask:

1. Does this protect against something that can happen at night?
2. Does it improve gathering?
3. Does it protect one god rather than everyone?
4. Is the protection reusable or one-time?
5. Does the resource cost make intuitive sense?

Avoid projects that exist purely as arbitrary resource sinks.

### Resources should feel valuable

With only three resources, each should appear in many projects. Avoid creating projects that require a resource for only one specific purpose.

### Keep mechanics unchanged

Do not add:
- new card types
- new action types
- new effect types
- new phases
- persistent modifiers
- conditional rules requiring engine changes

Creative content should fit the current engine.

### Events are storytelling opportunities

Every event should feel like a small scene from the gods' increasingly miserable exile. The mechanical effect can be simple; the story should make the event memorable.

### The gods should have personalities

Perks should communicate who these gods are. The funny names can be extremely silly, while the serious names keep the mythology coherent.

The intended overall feeling is:

> **A group of immensely powerful beings have been reduced to arguing over berries, shelter, sandwiches, and who gets to keep the shiny pebble.**