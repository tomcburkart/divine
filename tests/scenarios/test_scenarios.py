from pathlib import Path

import pytest

from divine.agents import RandomAgent
from divine.engine import Game
from divine.scenarios import SCENARIOS, ScenarioError, load_scenario, parse_scenario
from divine.simulate import play_game

MINIMAL = {
    "categories": {"weather": {"name": "Weather"}},
    "resources": [{"name": "Celestial Wood", "copies": 3}],
    "perks": [{"name": "God of Naps"}],
    "events": [{"name": "Rain", "category": "weather", "faith": -1}],
    "projects": [{"name": "Hut", "cost": {"celestial-wood": 2}, "protects": ["weather"]}],
}


@pytest.mark.parametrize("scenario_id", sorted(SCENARIOS))
def test_bundled_scenarios_play(scenario_id):
    scenario = SCENARIOS[scenario_id]
    roster = [(f"p{i}", f"P{i}") for i in range(4)]
    agents = {pid: RandomAgent(i) for i, (pid, _) in enumerate(roster)}
    g = play_game(Game(roster, scenario, seed=3), agents, 600)
    assert all(0 <= p.faith <= scenario.settings.max_faith for p in g.state.players)
    view = g.observe("p0").view
    assert view["projects"] and all(p["effect"] for p in view["projects"])


def test_ids_are_derived_from_names():
    s = parse_scenario(MINIMAL)
    assert s.card("celestial-wood").provides == "celestial-wood"
    assert s.project("hut").protects == ("weather",)


@pytest.mark.parametrize(
    ("section", "change", "message"),
    [
        ("events", {"category": "volcanoes"}, "unknown category"),
        ("projects", {"cost": {"stone": 1}}, "unknown resource"),
        ("projects", {"shelters": 0}, "shelters must be"),
        ("projects", {"protects": ["volcanoes"]}, "unknown category"),
        ("projects", {"colour": "red"}, "unknown field"),
    ],
)
def test_inconsistent_scenarios_are_rejected(section, change, message):
    data = {**MINIMAL, section: [{**MINIMAL[section][0], **change}]}
    with pytest.raises(ScenarioError, match=message):
        parse_scenario(data)


def test_duplicate_ids_are_rejected():
    data = {**MINIMAL, "perks": [{"name": "God of Naps"}, {"name": "God of Naps"}]}
    with pytest.raises(ScenarioError, match="duplicate perk"):
        parse_scenario(data)


def test_event_images_are_found_by_convention(tmp_path: Path):
    (tmp_path / "theme.toml").write_text(
        '[scenario]\nid = "t"\n'
        '[categories]\nweather = { name = "Weather" }\n'
        '[[resources]]\nname = "Wood"\ncopies = 1\n[[perks]]\nname = "Nap"\n'
        '[[events]]\nname = "Rain"\ncategory = "weather"\n'
        '[[events]]\nname = "Hail"\ncategory = "weather"\n'
    )
    events = tmp_path / "theme" / "events"
    events.mkdir(parents=True)
    (events / "rain.webp").write_bytes(b"x")
    (events / "generic.webp").write_bytes(b"x")
    s = load_scenario(tmp_path / "theme.toml")
    assert s.event("rain").image == "events/rain.webp"
    assert s.event("hail").image == "events/generic.webp"  # no own picture
    assert s.card("wood").image == "" and s.asset_dir == str(tmp_path / "theme")


def test_missing_explicit_image_is_rejected():
    data = {**MINIMAL, "events": [{**MINIMAL["events"][0], "image": "nope.webp"}]}
    with pytest.raises(ScenarioError, match="image not found"):
        parse_scenario(data)


def test_exile_pictures():
    s = SCENARIOS["exile"]
    images = [e.image for e in s.events] + [p.image for p in s.perks]
    images += [p.image for p in s.projects]
    images += [c.image for c in s.cards if c.kind in ("consumable", "relic")]
    assert all(images) and all(Path(s.asset_dir, i).is_file() for i in images)
    assert sum("generic" not in e.image for e in s.events) == 33
    assert not any("generic" in i for i in images[len(s.events):])  # all have their own


def test_exile_events_are_unique():
    s = SCENARIOS["exile"]
    assert all(e.copies == 1 for e in s.events)
    own = {e.image for e in s.events if "generic" not in e.image}
    assert len({e.name for e in s.events}) == len(s.events) == len(own) + 5  # 5 use the generic


def test_exile_camp_gathers_the_gods_around_the_fire():
    camp = SCENARIOS["exile"].camp
    assert camp is not None
    assert Path(SCENARIOS["exile"].asset_dir, camp.image).is_file()
    (x, y), (rx, ry) = camp.fire, camp.ring
    assert 0 < x - rx and x + rx < 100 and 0 < y - ry and y + ry < 100


@pytest.mark.parametrize(
    ("camp", "message"),
    [
        ({"fire": [50, 50]}, "needs a fire and a ring"),
        ({"fire": [150, 10], "ring": [10, 10]}, "percentages"),
        ({"fire": [50, 50], "ring": [10, 10], "glow": 1}, "unknown field"),
    ],
)
def test_bad_camp_is_rejected(tmp_path: Path, camp, message):
    (tmp_path / "t").mkdir()
    (tmp_path / "t" / "camp.webp").write_bytes(b"x")
    with pytest.raises(ScenarioError, match=message):
        parse_scenario({**MINIMAL, "camp": camp}, asset_dir=tmp_path / "t")


def test_camp_needs_a_picture():
    with pytest.raises(ScenarioError, match="needs an image"):
        parse_scenario({**MINIMAL, "camp": {"fire": [50, 50], "ring": [10, 10]}})


def test_view_carries_the_camp():
    g = Game([("a", "Ann")], SCENARIOS["exile"], seed=1)
    camp = g.observe("a").view["scenario"]["camp"]
    assert camp["image"] == "camp.webp" and len(camp["fire"]) == len(camp["ring"]) == 2


def test_perk_sprites_are_found_by_convention(tmp_path: Path):
    (tmp_path / "theme.toml").write_text(
        '[scenario]\nid = "t"\n[categories]\nweather = { name = "Weather" }\n'
        '[[resources]]\nname = "Wood"\ncopies = 1\n[[perks]]\nname = "Nap"\n'
        '[[events]]\nname = "Rain"\ncategory = "weather"\n'
    )
    poses = tmp_path / "theme" / "sprites" / "nap"
    poses.mkdir(parents=True)
    for n in (1, 2, 10):
        (poses / f"{n}.webp").write_bytes(b"x")
    s = load_scenario(tmp_path / "theme.toml")
    assert s.perks[0].sprites == tuple(f"sprites/nap/{n}.webp" for n in (1, 2, 10))


def test_missing_explicit_sprite_is_rejected():
    data = {**MINIMAL, "perks": [{"name": "God of Naps", "sprites": ["nope.webp"]}]}
    with pytest.raises(ScenarioError, match="sprite not found"):
        parse_scenario(data)


def test_every_exile_god_has_poses():
    s = SCENARIOS["exile"]
    assert all(len(p.sprites) == 5 for p in s.perks)
    assert all(Path(s.asset_dir, path).is_file() for p in s.perks for path in p.sprites)
    view = Game([("a", "Ann")], s, seed=1).observe("a").view
    assert view["characters"] == [] or all(c["perk"] is None for c in view["characters"])
