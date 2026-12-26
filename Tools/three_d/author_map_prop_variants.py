"""Verify direct source inheritance of filled kits, variant consoles and local accessories."""
import argparse

from author_map_fixture_bindings import extend_from_sources


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    extend_from_sources('map_prop_variant_bindings.yml',parser.parse_args().check)
