"""Mechanical placeholder content. Names describe the mechanic; flavour comes later."""

from __future__ import annotations

from ..engine.scenario import (
    CardDef,
    CardKind,
    EventDef,
    PerkDef,
    ProjectDef,
    Requirement,
    Scenario,
    Settings,
)

R, RELIC, FOOD = CardKind.RESOURCE, CardKind.RELIC, CardKind.CONSUMABLE

PLACEHOLDER = Scenario(
    id="placeholder",
    name="Placeholder",
    cards=(
        CardDef("res_a", "Resource A", R, copies=10, provides="A"),
        CardDef("res_b", "Resource B", R, copies=8, provides="B"),
        CardDef("res_c", "Resource C", R, copies=6, private=True, provides="C"),
        CardDef("relic", "Relic", RELIC, copies=6, private=True, provides="relic"),
        CardDef("food_1", "Consumable +1", FOOD, copies=6, faith=1, text="Restores 1 faith."),
        CardDef(
            "food_3", "Consumable +3", FOOD, copies=3, private=True, faith=3,
            text="Restores 3 faith.",
        ),
        CardDef("junk", "Junk", R, copies=4, text="Useless."),
    ),
    events=(
        EventDef("calm", "Calm night", copies=3, text="Nothing happens."),
        EventDef(
            "storm", "Storm", copies=3, faith=-1, prevented_by="shelter",
            text="Every god loses 1 faith unless the Shelter is built.",
        ),
        EventDef("curse", "Curse", copies=2, faith=-1, text="Every god loses 1 faith."),
        EventDef("windfall", "Windfall", copies=2, draw=1, text="Every god draws 1 card."),
        EventDef(
            "thieves", "Thieves", copies=2, lose_cards=1, prevented_by="palisade",
            text="Every god loses a random card unless the Palisade is built.",
        ),
    ),
    projects=(
        ProjectDef(
            "shelter", "Shelter", (Requirement("A", 3), Requirement("B", 2)),
            text="Protects against storms.",
        ),
        ProjectDef(
            "palisade", "Palisade", (Requirement("B", 2), Requirement("C", 1)),
            text="Protects against thieves.",
        ),
        ProjectDef(
            "shrine", "Shrine", (Requirement("A", 2), Requirement("C", 2)), nightly_faith=1,
            text="Every god regains 1 faith each night.",
        ),
    ),
    perks=(
        PerkDef("extra_draw", "Perk: extra draw", "Draw 1 extra card when gathering.",
                extra_draw=1),
        PerkDef("shield", "Perk: event shield", "Lose 1 less faith to night events.",
                event_shield=1),
        PerkDef("glutton", "Perk: consume bonus", "Consumables restore 1 extra faith.",
                consume_bonus=1),
    ),
    settings=Settings(
        days=8, start_faith=3, max_faith=6, relics_per_apotheosis=3, restored_faith=3
    ),
)
