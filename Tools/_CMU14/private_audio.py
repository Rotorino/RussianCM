#!/usr/bin/env python3
"""Check the private recordings, stage them in a disposable checkout, or verify a release ZIP."""
import argparse
import hashlib
import json
import math
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

PREFIX = "Audio/CMU14/Private/"
PUBLIC = Path("Content.CMU/Resources") / PREFIX
PRIVATE = Path("Resources/Audio/_CMU14/Private")
METADATA = "Resources/Prototypes/_audio_metadata.yml"


def require_same(expected, actual, label):
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    if missing or extra:
        raise ValueError(f"{label}: missing {len(missing)} {missing}, unexpected {len(extra)} {extra}")


def recordings(repo, folder):
    root = repo.resolve() / folder
    if not root.is_dir() or root.resolve() != root:
        raise ValueError(f"Missing or redirected directory: {root}")
    result = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink: {path}")
        if path.is_dir() or path.name.endswith(".source") or path.name in (".gitkeep", "README.md"):
            continue
        if path.suffix not in (".ogg", ".wav") or not path.is_file():
            raise ValueError(f"Unexpected file: {path}")
        result[path.relative_to(root).as_posix()] = path
    return result


def describe(path, *, allow_silence=False):
    # Decode the entire stream. A valid header alone also accepts our silent public assets.
    try:
        with sf.SoundFile(path) as audio:
            if (path.suffix == ".ogg" and (audio.format, audio.subtype) != ("OGG", "VORBIS")) or (
                path.suffix == ".wav" and (audio.format != "WAV" or not audio.subtype.startswith("PCM_"))
            ):
                raise ValueError(f"Unsupported audio format: {path}")
            frames = 0
            audible = False
            for block in audio.blocks(blocksize=65536, dtype="int16"):
                frames += len(block)
                audible |= bool(np.any(block))
            if not frames or frames != audio.frames or (not allow_silence and not audible):
                raise ValueError(f"Silent or incomplete recording: {path}")
            duration = frames / audio.samplerate
    except sf.SoundFileError as exc:
        raise ValueError(f"Invalid audio: {path}: {exc}") from exc
    return {"seconds": duration, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def prepare(game, private, manifest=None, *, require_complete=False):
    targets = recordings(game, PUBLIC)
    if not targets:
        raise ValueError("No public audio placeholders found")
    sources = recordings(private, PRIVATE)
    # Older CMU archives have a known set of missing and retired paths. Only
    # permit those exact differences, declared alongside the private recordings.
    coverage = private / PRIVATE.parent / "coverage.json"
    if coverage.is_symlink():
        raise ValueError("Unexpected coverage symlink")
    plan = json.loads(coverage.read_text(encoding="utf-8")) if coverage.exists() else {}
    missing = set(plan.get("missing", []))
    extra = set(plan.get("extra", []))
    if not sources or not missing <= targets.keys() or extra & targets.keys():
        raise ValueError("Empty private library or stale coverage.json")
    require_same((targets.keys() - missing) | extra, sources, "Private audio")
    if require_complete and missing:
        raise ValueError(f"Still missing {len(missing)} private recordings")
    if len({name.casefold() for name in targets.keys() | extra}) != len(targets) + len(extra):
        raise ValueError("Case-insensitive audio path collision")

    result = {name: describe(path) for name, path in sources.items()}
    if missing:
        template = Path(__file__).resolve().parents[1] / "sync_audio_placeholder.ogg"
        placeholder = describe(template, allow_silence=True)
        for name in missing:
            if hashlib.sha256(targets[name].read_bytes()).hexdigest() != placeholder["sha256"]:
                raise ValueError(f"Expected a public placeholder: {name}")
            result[name] = placeholder
        print(f"::warning::Using {len(missing)} declared silent placeholders from coverage.json")

    if manifest is not None:
        # Never copy provenance files, metadata or Git files to the client.
        for name, path in sources.items():
            dest = game / PUBLIC / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
        manifest.write_text(json.dumps(result, sort_keys=True), encoding="utf-8")
    print(f"Checked {len(sources)} recordings ({len(extra)} additional), {len(missing)} placeholders")


def verify(manifest, archive):
    expected = json.loads(manifest.read_text(encoding="utf-8"))
    if not expected:
        raise ValueError("Empty private audio manifest")
    with zipfile.ZipFile(archive) as package:
        entries = Counter(package.namelist())
        if archive.name == "SS14.Client.zip":
            names = [name.removeprefix(PREFIX) for name in entries
                     if name.startswith(PREFIX) and name != PREFIX + "README.md"]
            require_same(expected, names, "Client audio")
            for name, info in expected.items():
                entry = PREFIX + name
                if entries[entry] != 1 or hashlib.sha256(package.read(entry)).hexdigest() != info["sha256"]:
                    raise ValueError(f"Duplicate or changed client recording: {name}")
        else:
            if entries[METADATA] != 1 or any(n.startswith("Resources/" + PREFIX) for n in entries):
                raise ValueError("Expected server metadata instead of raw audio")
            rows = yaml.load(package.read(METADATA), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
            lengths = {}
            for row in rows:
                if row["id"].startswith("/" + PREFIX):
                    if row.get("type") != "audioMetadata":
                        raise ValueError(f"Wrong server audio type: {row['id']}")
                    name = row["id"].removeprefix("/" + PREFIX)
                    if name in lengths:
                        raise ValueError(f"Duplicate server audio metadata: {name}")
                    lengths[name] = float(row["length"])
            require_same(expected, lengths, "Server audio metadata")
            for name, info in expected.items():
                if not math.isclose(lengths[name], info["seconds"], abs_tol=0.001):
                    raise ValueError(f"Wrong server duration: {name}")
    print(f"Verified {len(expected)} audio entries in {archive.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "stage"):
        sub = commands.add_parser(command)
        sub.add_argument("private", type=Path, help="RussianCM-Audio checkout")
        sub.add_argument("--game", type=Path, default=Path.cwd())
        sub.add_argument("--require-complete", action="store_true", help="Reject even declared placeholders")
        if command == "stage":
            sub.add_argument("--manifest", type=Path, required=True)
    sub = commands.add_parser("verify")
    sub.add_argument("manifest", type=Path)
    sub.add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.command == "verify":
        verify(args.manifest, args.archive)
    else:
        prepare(args.game, args.private, getattr(args, "manifest", None), require_complete=args.require_complete)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        sys.exit(str(error))
