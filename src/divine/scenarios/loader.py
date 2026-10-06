"""Load a scenario (theme) from a TOML file into engine ``Scenario`` data.

A scenario file has these sections (see ``exile.toml`` for a complete, commented example):

- ``[scenario]``: ``id``, ``name``, plus UI texts ``tagline``, ``victory``, ``defeat``
- ``[settings]``: tuning numbers (``days``, ``start_faith``, ``max_faith``, …)
- ``[categories.<id>]``: event categories with ``name`` and ``icon``
- ``[[resources]]``, ``[[relics]]``, ``[[consumables]]``: the resource deck
- ``[[perks]]``, ``[[projects]]``, ``[[events]]``

Every item may give an explicit ``id``; otherwise one is derived from its ``name``.

Images live in an asset folder next to the file, named like it without the extension
(``exile.toml`` → ``exile/``). Resources, relics, consumables, perks and events each use
their ``image`` field if given, otherwise ``<section>/<id>.webp`` (or ``.png``/``.jpg``)
if that file exists, otherwise ``<section>/generic.webp``, otherwise none (the UI then
shows the ``icon``). Image paths are relative to the asset folder.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any

from ..engine.scenario import (
    ANY_CATEGORY,
    CardDef,
    CardKind,
    CategoryDef,
    EventDef,
    PerkDef,
    ProjectDef,
    Requirement,
    Scenario,
    Settings,
    Target,
)


class ScenarioError(ValueError):
    """The scenario file is malformed or inconsistent."""


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _items(
    data: dict[str, Any], section: str, asset_dir: Path | None = None, images: bool = True
) -> list[dict[str, Any]]:
    items = data.get(section, [])
    if not isinstance(items, list):
        raise ScenarioError(f"[[{section}]] must be an array of tables")
    for item in items:
        if "name" not in item:
            raise ScenarioError(f"every entry in [[{section}]] needs a name: {item}")
        item.setdefault("id", _slug(item["name"]))
        if images:
            item["image"] = _image(asset_dir, item.get("image"), section, item["id"])
    return items


def _pick(item: dict[str, Any], allowed: set[str], section: str) -> dict[str, Any]:
    unknown = set(item) - allowed
    if unknown:
        raise ScenarioError(f"{section} {item['id']!r}: unknown field(s) {sorted(unknown)}")
    return {k: v for k, v in item.items() if k in allowed}


IMAGE_TYPES = (".webp", ".png", ".jpg")


def parse_scenario(
    data: dict[str, Any], source: str = "<data>", asset_dir: Path | None = None
) -> Scenario:
    try:
        return _parse(data, asset_dir)
    except (KeyError, TypeError, ValueError) as exc:
        raise ScenarioError(f"{source}: {exc}") from exc


def _image(asset_dir: Path | None, explicit: str | None, section: str, item_id: str) -> str:
    """Resolve an image path inside the asset folder: explicit, own file, or generic."""
    if explicit:
        if asset_dir is None or not (asset_dir / explicit).is_file():
            raise ScenarioError(f"image not found in the asset folder: {explicit!r}")
        return explicit
    if asset_dir is not None:
        for stem in (f"{section}/{item_id}", f"{section}/generic"):
            for ext in IMAGE_TYPES:
                if (asset_dir / f"{stem}{ext}").is_file():
                    return f"{stem}{ext}"
    return ""


def _parse(data: dict[str, Any], asset_dir: Path | None) -> Scenario:
    meta = data.get("scenario", {})
    cards: list[CardDef] = []
    card_fields = {"id", "name", "copies", "private", "flavor", "icon", "image"}
    for r in _items(data, "resources", asset_dir):
        fields = _pick(r, card_fields, "resource")
        cards.append(CardDef(kind=CardKind.RESOURCE, provides=r["id"], **fields))
    for r in _items(data, "relics", asset_dir):
        fields = _pick(r, card_fields, "relic")
        cards.append(CardDef(kind=CardKind.RELIC, **{"copies": 1, "private": True, **fields}))
    for c in _items(data, "consumables", asset_dir):
        allowed = card_fields | {"faith"}
        fields = _pick(c, allowed, "consumable")
        cards.append(CardDef(kind=CardKind.CONSUMABLE, **{"copies": 1, **fields}))

    categories = [
        CategoryDef(cid, c.get("name", cid.title()), c.get("icon", ""))
        for cid, c in data.get("categories", {}).items()
    ]
    known_categories = {c.id for c in categories}

    events = []
    for e in _items(data, "events", asset_dir):
        fields = _pick(
            e,
            {"id", "name", "category", "copies", "target", "faith", "draw", "lose_cards", "flavor",
             "story", "image"},
            "event",
        )
        if fields["category"] not in known_categories:
            raise ScenarioError(f"event {e['id']!r}: unknown category {e['category']!r}")
        events.append(EventDef(**{**fields, "target": Target(fields.get("target", "all"))}))

    resource_tags = {c.provides for c in cards if c.provides}
    projects = []
    for p in _items(data, "projects", images=False):
        fields = _pick(
            p,
            {"id", "name", "cost", "protects", "single_use", "gather_bonus", "nightly_faith",
             "shelters", "flavor", "icon"},
            "project",
        )
        cost = fields.pop("cost", {})
        for tag in cost:
            if tag not in resource_tags:
                raise ScenarioError(f"project {p['id']!r}: cost uses unknown resource {tag!r}")
        protects = tuple(fields.pop("protects", ()))
        for cat in protects:
            if cat != ANY_CATEGORY and cat not in known_categories:
                raise ScenarioError(f"project {p['id']!r}: protects unknown category {cat!r}")
        if fields.get("shelters", 1) < 1:
            raise ScenarioError(f"project {p['id']!r}: shelters must be at least 1")
        requires = tuple(Requirement(tag, n) for tag, n in cost.items())
        projects.append(ProjectDef(requires=requires, protects=protects, **fields))

    perks = [
        PerkDef(**_pick(
            p,
            {"id", "name", "nickname", "flavor", "extra_draw", "extra_draw_min", "extra_draw_max",
             "event_shield", "consume_bonus", "uses", "image"},
            "perk",
        ))
        for p in _items(data, "perks", asset_dir)
    ]

    for label, ids in (
        ("card", [c.id for c in cards]),
        ("event", [e.id for e in events]),
        ("project", [p.id for p in projects]),
        ("perk", [p.id for p in perks]),
    ):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ScenarioError(f"duplicate {label} id(s): {dupes}")
    for label, items in (("resources", resource_tags), ("events", events), ("perks", perks)):
        if not items:
            raise ScenarioError(f"a scenario needs at least one entry in {label}")

    return Scenario(
        id=meta.get("id", "scenario"),
        name=meta.get("name", "Untitled"),
        cards=tuple(cards),
        events=tuple(events),
        projects=tuple(projects),
        perks=tuple(perks),
        categories=tuple(categories),
        settings=Settings(**data.get("settings", {})),
        tagline=meta.get("tagline", ""),
        victory=meta.get("victory", ""),
        defeat=meta.get("defeat", ""),
        asset_dir=str(asset_dir) if asset_dir is not None and asset_dir.is_dir() else "",
    )


def load_scenario(path: str | Path) -> Scenario:
    path = Path(path)
    with path.open("rb") as f:
        try:
            data = tomllib.load(f)
        except tomllib.TOMLDecodeError as exc:
            raise ScenarioError(f"{path}: {exc}") from exc
    return parse_scenario(data, str(path), path.with_suffix(""))
