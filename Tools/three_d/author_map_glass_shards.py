"""Fit loose glass to the four stock shard frames shared with CM14 ice."""
import argparse

import build_models as bm
from author_planet_ice_shards import LAYER, MODELS, RSI, STATES
from inventory import load_yaml
from map_fixture_batch import export_batch


def glass_models():
    source = {m["referenceState"]: m for m in load_yaml(MODELS.read_bytes())}
    if source.keys() != set(STATES):
        raise ValueError("Expected all four stock shard sizes")
    for state in STATES:
        shard = source[state]
        if shard["referenceRsi"] != RSI or shard["randomSpriteLayer"] != LAYER:
            raise ValueError(f"Unexpected source for the {state} shard")
        yield {
            **shard,
            "id": "CMU3DReduxCMShardGlass" if state == "large" else "CMU3DMapGlassShard" + state.title(),
            "label": state.title() + " glass shards",
            "referencePrototype": "CMShardGlass",
            "sourcePrototypes": ["CMShardGlass"] if state == "large" else [],
            "randomSpritePrototypes": ["CMShardGlass"],
            "placement": "floor",
            "parts": [{**part, "label": "Glass facet"} for part in shard["parts"]],
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    export_batch(bm.WORLD_SOURCE / "cmu_map_glass_shards.yml", "author_map_glass_shards.py",
                 glass_models(), parser.parse_args().check)
