import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
import yaml

import private_audio as audio


class PrivateAudioTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.game = self.root / "game"
        self.library = self.root / "library"
        self.manifest = self.root / "audio.json"
        self.name = "Music/Cassette/Example.ogg"
        self.target = self.game / audio.PUBLIC / self.name
        self.source = self.library / audio.PRIVATE / self.name
        self.target.parent.mkdir(parents=True)
        self.source.parent.mkdir(parents=True)
        self.target.write_bytes(b"placeholder")
        samples = np.zeros(4800)
        samples[200] = 0.5
        sf.write(self.source, samples, 24000)

    def stage(self):
        audio.prepare(self.game, self.library, self.manifest)

    def test_check_does_not_change_placeholders(self):
        audio.prepare(self.game, self.library)
        self.assertEqual(self.target.read_bytes(), b"placeholder")

    def test_missing_and_unexpected_tracks_rejected_before_copy(self):
        self.target.with_name("Other.ogg").touch()
        self.source.with_name("other.ogg").touch()
        with self.assertRaisesRegex(ValueError, "missing 1 .*unexpected 1"):
            self.stage()
        self.assertEqual(self.target.read_bytes(), b"placeholder")
        self.assertFalse(self.manifest.exists())

    def coverage(self, missing=(), extra=()):
        (self.library / audio.PRIVATE.parent / "coverage.json").write_text(
            json.dumps({"missing": missing, "extra": extra}), encoding="utf-8"
        )

    def test_declared_gaps_and_legacy_tracks_are_verified(self):
        missing = "Ambience/missing.ogg"
        legacy = "Legacy/scene, one.ogg"
        silent = self.game / audio.PUBLIC / missing
        silent.parent.mkdir()
        template = Path(audio.__file__).resolve().parents[1] / "sync_audio_placeholder.ogg"
        silent.write_bytes(template.read_bytes())
        recording = self.library / audio.PRIVATE / legacy
        recording.parent.mkdir()
        recording.write_bytes(self.source.read_bytes())
        self.coverage([missing], [legacy])

        with self.assertRaisesRegex(ValueError, "Still missing 1"):
            audio.prepare(self.game, self.library, require_complete=True)
        self.stage()
        self.assertEqual(silent.read_bytes(), template.read_bytes())
        self.assertEqual((self.game / audio.PUBLIC / legacy).read_bytes(), recording.read_bytes())
        expected = json.loads(self.manifest.read_text())
        self.assertEqual(set(expected), {self.name, missing, legacy})
        client = self.root / "SS14.Client.zip"
        with zipfile.ZipFile(client, "w") as archive:
            for name in expected:
                archive.write(self.game / audio.PUBLIC / name, audio.PREFIX + name)
        audio.verify(self.manifest, client)

    def test_extra_track_cannot_disappear(self):
        self.coverage(extra=["Legacy/missing.ogg"])
        with self.assertRaisesRegex(ValueError, "missing 1"):
            self.stage()

    def test_declared_gap_requires_real_public_placeholder(self):
        self.target.with_name("gap.ogg").write_bytes(self.source.read_bytes())
        self.coverage(missing=["Music/Cassette/gap.ogg"])
        with self.assertRaisesRegex(ValueError, "Expected a public placeholder"):
            self.stage()
        self.assertEqual(self.target.read_bytes(), b"placeholder")

    def test_new_placeholder_is_not_implicitly_accepted(self):
        self.coverage()
        self.target.with_name("new.ogg").touch()
        with self.assertRaisesRegex(ValueError, "missing 1"):
            self.stage()

    def test_stale_gap_list_is_rejected(self):
        self.coverage(missing=["Gone.ogg"])
        with self.assertRaisesRegex(ValueError, "stale coverage"):
            self.stage()

    def test_silence_rejected(self):
        sf.write(self.source, np.zeros(4800), 24000)
        with self.assertRaisesRegex(ValueError, "Silent"):
            self.stage()

    def test_corruption_rejected(self):
        self.source.write_bytes(b"OggS broken")
        with self.assertRaisesRegex(ValueError, "Invalid audio"):
            self.stage()

    def test_source_metadata_not_staged(self):
        self.source.with_suffix(".source").write_text("private provenance")
        self.stage()
        self.assertEqual(self.source.read_bytes(), self.target.read_bytes())
        self.assertFalse(self.target.with_suffix(".source").exists())

    def test_client_bytes_and_paths(self):
        self.stage()
        client = self.root / "SS14.Client.zip"
        entry = audio.PREFIX + self.name
        with zipfile.ZipFile(client, "w") as archive:
            archive.write(self.target, entry)
        audio.verify(self.manifest, client)
        for entries in ({entry: b"placeholder"}, {}, {entry: self.target.read_bytes(), entry + ".source": b"x"}):
            with self.subTest(entries=list(entries)):
                with zipfile.ZipFile(client, "w") as archive:
                    for name, data in entries.items():
                        archive.writestr(name, data)
                with self.assertRaises(ValueError):
                    audio.verify(self.manifest, client)

    def test_server_paths_duplicates_and_duration(self):
        self.stage()
        server = self.root / "SS14.Server_linux-x64.zip"
        row = {"type": "audioMetadata", "id": "/" + audio.PREFIX + self.name, "length": 0.2}

        def write(rows):
            with zipfile.ZipFile(server, "w") as archive:
                archive.writestr(audio.METADATA, yaml.safe_dump(rows))

        write([row])
        audio.verify(self.manifest, server)
        with zipfile.ZipFile(server, "a") as archive:
            archive.writestr("Resources/" + audio.PREFIX + "info.source", "private provenance")
        with self.assertRaisesRegex(ValueError, "Expected server metadata"):
            audio.verify(self.manifest, server)
        for rows in ([], [row, row], [dict(row, length=1.0)], [dict(row, type="other")],
                     [dict(row, id=row["id"].lower())]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                write(rows)
                audio.verify(self.manifest, server)


if __name__ == "__main__":
    unittest.main()
