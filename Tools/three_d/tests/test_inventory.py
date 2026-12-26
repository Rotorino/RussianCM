"""Regression checks for art inheritance and streamed format-7 map counting."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location("inventory", Path(__file__).resolve().parents[1] / "inventory.py")
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)

class InventoryTests(unittest.TestCase):
    def test_coverage_counts_shared_deck_once_per_file_and_once_per_configuration(self):
        from coverage import calculate_coverage

        deck = {"path": "Maps/shared.yml", "prototypeCounts": {"OldConsole": 3, "DeletedConsole": 1}}
        inventory_data = {
            "maps": [dict(deck, variant="A"), dict(deck, variant="B")],
            "summary": {"variants": {"A": {}, "B": {}}},
            "mapPrototypeMigrations": {"OldConsole": "Console", "DeletedConsole": None},
            "knownEntityPrototypeIds": ["Console"], "families": [],
            "prototypes": [{"id": "Console", "classification": "visual", "instanceCount": 6,
                            "instanceCounts": {"A": 3, "B": 3}}],
        }
        result = calculate_coverage(inventory_data, [{"id": "Model", "sourcePrototypes": ["Console"]}])
        self.assertEqual(result["distinctMapFiles"]["categories"]["exact_draft"], {"prototypes": 1, "instances": 3})
        self.assertEqual(result["prototypes"][0]["distinctFileInstances"], 3)
        self.assertEqual(result["summary"]["combined"]["categories"]["exact_draft"]["instances"], 6)

    def test_inventory_uses_native_one_hop_entity_and_tile_migrations(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            resources = root / 'Resources'
            (resources / 'Prototypes').mkdir(parents=True)
            (resources / 'Maps').mkdir()
            (resources / 'Prototypes/test.yml').write_text(
                '- {type: gameMap, id: Test, mapPath: /Maps/test.yml}\n'
                '- {type: entity, id: Console}\n- {type: tile, id: Floor}\n'
                '- {type: tileAlias, id: OldFloor, target: Floor}\n', encoding='utf-8')
            (resources / 'migration.yml').write_text(
                'OldConsole: Console\nConsole: Other\nBlank: "  "\nDeleted: "null"\n', encoding='utf-8')
            (resources / 'Maps/test.yml').write_text(
                'meta:\n  format: 7\n  entityCount: 3\ntilemap:\n  1: OldFloor\nentities:\n'
                '- proto: OldConsole\n  entities:\n  - uid: 1\n- proto: Blank\n  entities:\n  - uid: 2\n'
                '- proto: Deleted\n  entities:\n  - uid: 3\n', encoding='utf-8')
            result = inventory.build_inventory(root, map_ids=['Test'])
        self.assertEqual(result['mapPrototypeMigrations'], {'OldConsole': 'Console', 'Blank': None, 'Deleted': None})
        self.assertEqual(result['mapTileMigrations'], {'OldFloor': 'Floor'})
        self.assertEqual([entry['id'] for entry in result['tiles']], ['Floor'])
        self.assertEqual([entry['id'] for entry in result['prototypes']], ['Console'])

    def test_child_sprite_fields_and_layer_list_override_parents(self):
        resolver = inventory.Resolver({
            "base": {"id": "base", "abstract": True, "components": [
                {"type": "Sprite", "sprite": "base.rsi", "state": "base", "layers": [{"state": "old"}]}]},
            "child": {"id": "child", "parent": "base", "components": [
                {"type": "Sprite", "state": "child", "layers": [{"state": "new", "visible": False}]}]},
        })
        child = resolver.resolve("child")
        sprite = inventory.component_map(child)["Sprite"]
        self.assertEqual(sprite["sprite"], "base.rsi")
        self.assertEqual(sprite["state"], "child")
        self.assertEqual(sprite["layers"], [{"state": "new", "visible": False}])
        self.assertFalse(child["abstract"])
        self.assertEqual(resolver.resolve("base")["components"][0]["state"], "base")

    def test_first_parent_wins_conflicts_and_later_parent_fills_missing_fields(self):
        resolver = inventory.Resolver({
            "first": {"id": "first", "components": [
                {"type": "Sprite", "sprite": "first.rsi", "color": "red"}]},
            "second": {"id": "second", "components": [
                {"type": "Sprite", "sprite": "second.rsi", "state": "second"}, {"type": "Marker"}]},
            "child": {"id": "child", "parent": ["first", "second"], "components": [
                {"type": "Sprite", "color": "green"}]},
        })
        components = inventory.component_map(resolver.resolve("child"))
        self.assertEqual(components["Sprite"],
                         {"type": "Sprite", "sprite": "first.rsi", "color": "green", "state": "second"})
        self.assertIn("Marker", components)

    def test_cycle_and_missing_parent_report_full_path(self):
        resolver = inventory.Resolver({"a": {"parent": "b"}, "b": {"parent": "a"}, "c": {"parent": "lost"}})
        with self.assertRaisesRegex(inventory.ResolutionError, "a -> b -> a"):
            resolver.resolve("a")
        with self.assertRaisesRegex(inventory.ResolutionError, "c -> lost"):
            resolver.resolve("c")

    def test_variant_ids_expand_nested_sprite_and_sequence_fields_before_inheritance(self):
        template = inventory.load_yaml("""
id: !type:CreateVariants
  values: [Pipe, PipeHidden]
categories: !type:CreateVariants
  sequences: [[], [HideSpawnMenu]]
components:
- type: Sprite
  layers:
  - state: !type:CreateVariants
      values: [exposed, hidden]
""")
        first, second = inventory.expand_variants(template)
        self.assertEqual(first["categories"], [])
        self.assertEqual(second["categories"], ["HideSpawnMenu"])
        resolver = inventory.Resolver({p["id"]: p for p in [first, second, {"id": "Child", "parent": "PipeHidden"}]})
        self.assertEqual(inventory.component_map(resolver.resolve("Child"))["Sprite"]["layers"], [{"state": "hidden"}])
        template["categories"]["sequences"].pop()
        with self.assertRaisesRegex(ValueError, "PipeHidden.*categories"):
            inventory.expand_variants(template)

    def test_robust_type_tags_are_inert_and_preserve_fields(self):
        value = inventory.load_yaml("behavior: !type:SpawnEntitiesBehavior\n  spawn: {Chair: {min: 1}}\n")
        self.assertEqual(value["behavior"]["__type_tag__"], "SpawnEntitiesBehavior")
        self.assertEqual(value["behavior"]["spawn"]["Chair"]["min"], 1)

    def test_unquoted_on_off_are_sprite_names_but_true_false_are_boolean(self):
        value = inventory.load_yaml("state: off\nother: on\nvisible: false\nenabled: True\n")
        self.assertEqual(value["state"], "off")
        self.assertEqual(value["other"], "on")
        self.assertIs(value["visible"], False)
        self.assertIs(value["enabled"], True)

    def test_stream_map_counts_anonymous_entities_and_sprite_overrides(self):
        text = ("meta:\n  format: 7\n  entityCount: 3\ntilemap:\n  0: Space\n  1: Floor\nentities:\n"
                '- proto: ""\n  entities:\n  - uid: 1\n- proto: Chair\n  entities:\n  - uid: 2\n'
                "    components:\n    - type: Sprite\n      color: red\n  - uid: 3\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "map.yml"
            path.write_text(text, encoding="utf-8")
            result = inventory.scan_map(path)
            self.assertEqual(result["prototypeCounts"], {"": 1, "Chair": 2})
            self.assertEqual(result["spriteOverrideCounts"], {"Chair": 1})
            self.assertEqual(result["tilePalette"], ["Floor", "Space"])
            path.write_text(text.replace("entityCount: 3", "entityCount: 4"), encoding="utf-8")
            stale = inventory.scan_map(path)
            self.assertFalse(stale["metadataCountMatches"])
            self.assertEqual(stale["entityCount"], 3)
            self.assertEqual(stale["metadataEntityCount"], 4)
            path.write_text(text.replace("  - uid: 3", "   - uid: 3"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unsupported entity indentation"):
                inventory.scan_map(path)

if __name__ == "__main__":
    unittest.main()
