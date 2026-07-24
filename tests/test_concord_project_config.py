import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
PROJECT_CONFIG_RUNTIME = ROOT / "runtime" / "concord_runtime" / "project_config.py"


def load_project_config_runtime():
    spec = importlib.util.spec_from_file_location(
        "concord_runtime.project_config",
        PROJECT_CONFIG_RUNTIME,
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ConcordProjectConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".concord").mkdir()
        self.runtime = load_project_config_runtime()

    def tearDown(self):
        self.tmp.cleanup()

    def write_json(self, name, value):
        path = self.root / ".concord" / name
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def read_json(self, name):
        path = self.root / ".concord" / name
        return json.loads(path.read_text(encoding="utf-8"))

    def test_write_splits_team_and_machine_local_config(self):
        config = {
            "version": 1,
            "language": "en",
            "assurance": {"mode": "auto"},
            "workspace_root": "C:/work",
            "links": {
                "api": {
                    "name": "API",
                    "path": "C:/work/api",
                    "source": "scan",
                }
            },
        }

        written = self.runtime.write_project_config(self.root, config)

        self.assertEqual(
            {"version": 1, "language": "en", "assurance": {"mode": "auto"}},
            self.read_json("config.json"),
        )
        self.assertEqual(
            {
                "version": 1,
                "workspace_root": "C:/work",
                "links": config["links"],
            },
            self.read_json("config.local.json"),
        )
        self.assertEqual(config, written)

    def test_write_removes_machine_paths_from_existing_shared_config(self):
        self.write_json(
            "config.json",
            {
                "version": 1,
                "language": "cn",
                "workspace_root": "D:/old-work",
                "links": {"old": {"path": "D:/old-work/old"}},
            },
        )

        self.runtime.write_project_config(
            self.root,
            {
                "version": 1,
                "language": "cn",
                "workspace_root": "E:/new-work",
                "links": {"new": {"path": "E:/new-work/new"}},
            },
        )

        shared = self.read_json("config.json")
        self.assertNotIn("workspace_root", shared)
        self.assertNotIn("links", shared)

    def test_load_merges_shared_and_local_values(self):
        self.write_json(
            "config.json",
            {
                "version": 1,
                "language": "cn",
            },
        )
        self.write_json(
            "config.local.json",
            {
                "version": 1,
                "workspace_root": "D:/local",
                "links": {"api": {"path": "D:/local/api"}},
            },
        )

        config = self.runtime.load_project_config(self.root)

        self.assertEqual("cn", config["language"])
        self.assertEqual("D:/local", config["workspace_root"])
        self.assertEqual("D:/local/api", config["links"]["api"]["path"])

    def test_load_shared_config_without_local_file(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})

        config = self.runtime.load_project_config(self.root)

        self.assertEqual({"version": 1, "language": "cn"}, config)

    def test_load_accepts_shared_assurance_mode(self):
        self.write_json(
            "config.json",
            {
                "version": 1,
                "language": "cn",
                "assurance": {
                    "mode": "strict",
                    "strict_paths": ["auth/**", "migrations/**"],
                    "strict_keywords": ["权限", "账务"],
                    "light_max_tier": "M",
                },
            },
        )

        config = self.runtime.load_project_config(self.root)

        self.assertEqual("strict", config["assurance"]["mode"])
        self.assertEqual(["auth/**", "migrations/**"], config["assurance"]["strict_paths"])
        self.assertEqual(["权限", "账务"], config["assurance"]["strict_keywords"])
        self.assertEqual("M", config["assurance"]["light_max_tier"])

    def test_load_rejects_invalid_shared_config(self):
        invalid_configs = [
            {"version": 2, "language": "cn"},
            {"version": 1, "language": "xx"},
            {"version": 1, "language": "cn", "unknown": True},
            {"version": 1, "language": "cn", "assurance": {}},
            {"version": 1, "language": "cn", "assurance": {"mode": "fast"}},
            {"version": 1, "language": "cn", "assurance": "strict"},
            {"version": 1, "language": "cn", "assurance": {"mode": "auto", "strict_paths": [""]}},
            {"version": 1, "language": "cn", "assurance": {"mode": "auto", "strict_paths": "auth/**"}},
            {"version": 1, "language": "cn", "assurance": {"mode": "auto", "strict_keywords": [1]}},
            {"version": 1, "language": "cn", "assurance": {"mode": "auto", "light_max_tier": "XL"}},
        ]
        for config in invalid_configs:
            with self.subTest(config=config):
                self.write_json("config.json", config)
                with self.assertRaises(ValueError):
                    self.runtime.load_project_config(self.root)

    def test_write_rejects_invalid_shared_config_before_creating_files(self):
        with self.assertRaises(ValueError):
            self.runtime.write_project_config(
                self.root,
                {"version": 1, "language": "unsupported"},
            )

        self.assertFalse((self.root / ".concord" / "config.json").exists())
        self.assertFalse((self.root / ".concord" / "config.local.json").exists())

    def test_write_without_machine_values_does_not_create_local_config(self):
        self.runtime.write_project_config(
            self.root,
            {"version": 1, "language": "cn", "assurance": {"mode": "light"}},
        )

        self.assertFalse((self.root / ".concord" / "config.local.json").exists())
        self.assertEqual(
            {"version": 1, "language": "cn", "assurance": {"mode": "light"}},
            self.read_json("config.json"),
        )

    def test_load_migrates_valid_legacy_links_when_local_config_is_missing(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})
        legacy = self.write_json(
            "links.local.json",
            {
                "version": 1,
                "links": {
                    "api": {
                        "name": "API",
                        "path": "C:/work/api",
                        "source": "scan",
                    }
                },
            },
        )

        config = self.runtime.load_project_config(self.root)

        self.assertEqual("C:/work/api", config["links"]["api"]["path"])
        self.assertEqual(
            {"version": 1, "links": config["links"]},
            self.read_json("config.local.json"),
        )
        self.assertFalse(legacy.exists())
        backups = list(legacy.parent.glob("links.local.json.migrated-*"))
        self.assertEqual(1, len(backups))
        self.assertEqual(
            {"version": 1, "links": config["links"]},
            json.loads(backups[0].read_text(encoding="utf-8")),
        )

    def test_load_rejects_invalid_legacy_links_without_moving_it(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})
        legacy = self.write_json(
            "links.local.json",
            {"version": 1, "links": {"api": {"name": "API"}}},
        )

        with self.assertRaisesRegex(ValueError, "path"):
            self.runtime.load_project_config(self.root)

        self.assertTrue(legacy.exists())
        self.assertFalse((legacy.parent / "config.local.json").exists())
        self.assertEqual([], list(legacy.parent.glob("links.local.json.migrated-*")))

    def test_legacy_backup_failure_does_not_create_local_config(self):
        legacy = self.write_json(
            "links.local.json",
            {"version": 1, "links": {"api": {"path": "C:/work/api"}}},
        )
        original_replace = self.runtime.os.replace

        def fail_backup(source, target):
            if Path(source) == legacy:
                raise OSError("backup failed")
            return original_replace(source, target)

        with mock.patch.object(self.runtime.os, "replace", side_effect=fail_backup):
            with self.assertRaisesRegex(OSError, "backup failed"):
                self.runtime.load_project_config(self.root)

        self.assertTrue(legacy.exists())
        self.assertFalse((legacy.parent / "config.local.json").exists())

    def test_load_recovers_interrupted_legacy_links_migration(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})
        legacy = self.write_json(
            "links.local.json",
            {"version": 1, "links": {"api": {"path": "C:/work/api"}}},
        )
        original_write = self.runtime._atomic_write_json

        def interrupt_local(path, value):
            if Path(path).name == "config.local.json":
                raise KeyboardInterrupt("simulated process interruption")
            return original_write(path, value)

        with mock.patch.object(
            self.runtime, "_atomic_write_json", side_effect=interrupt_local
        ):
            with self.assertRaises(KeyboardInterrupt):
                self.runtime.load_project_config(self.root)

        recovered = self.runtime.load_project_config(self.root)

        self.assertEqual("C:/work/api", recovered["links"]["api"]["path"])
        self.assertFalse(legacy.exists())
        self.assertEqual(1, len(list(legacy.parent.glob("links.local.json.migrated-*"))))

    def test_links_migration_marker_rejects_backup_path_escape(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})
        self.write_json(
            ".links.migration-pending.json",
            {
                "version": 1,
                "backup": "../outside.json",
                "local": {"version": 1, "links": {"api": {"path": "C:/work/api"}}},
            },
        )

        with self.assertRaisesRegex(ValueError, "migration payload"):
            self.runtime.load_project_config(self.root)

    def test_config_lock_rejects_a_concurrent_holder(self):
        concord = self.root / ".concord"
        with self.runtime._config_lock(concord):
            with self.assertRaisesRegex(ValueError, "busy"):
                with self.runtime._config_lock(concord, timeout_seconds=0.02):
                    self.fail("a second holder acquired the config write lock")

    def test_writes_use_atomic_replace_and_leave_no_temporary_files(self):
        original_replace = self.runtime.os.replace
        with mock.patch.object(
            self.runtime.os,
            "replace",
            side_effect=original_replace,
        ) as replace:
            self.runtime.write_project_config(
                self.root,
                {
                    "version": 1,
                    "language": "cn",
                    "workspace_root": "C:/work",
                    "links": {},
                },
            )

        replaced_targets = {Path(call.args[1]).name for call in replace.call_args_list}
        self.assertEqual(
            {"config.json", "config.local.json", ".config.transaction-pending.json"},
            replaced_targets,
        )
        self.assertEqual([], list((self.root / ".concord").glob(".*.tmp-*")))

    def test_shared_write_failure_restores_previous_local_config(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})
        self.write_json(
            "config.local.json",
            {"version": 1, "workspace_root": "C:/old", "links": {}},
        )
        original_replace = self.runtime.os.replace
        shared_path = self.root / ".concord" / "config.json"

        def fail_shared(source, target):
            if Path(target) == shared_path:
                raise OSError("shared replace failed")
            return original_replace(source, target)

        with mock.patch.object(self.runtime.os, "replace", side_effect=fail_shared):
            with self.assertRaisesRegex(OSError, "shared replace failed"):
                self.runtime.write_project_config(
                    self.root,
                    {
                        "version": 1,
                        "language": "en",
                        "workspace_root": "D:/new",
                        "links": {},
                    },
                )

        self.assertEqual("cn", self.read_json("config.json")["language"])
        self.assertEqual("C:/old", self.read_json("config.local.json")["workspace_root"])

    def test_read_recovers_interrupted_two_file_commit(self):
        self.write_json("config.json", {"version": 1, "language": "cn"})
        self.write_json(
            "config.local.json",
            {"version": 1, "workspace_root": "C:/old", "links": {}},
        )
        original_replace = self.runtime.os.replace
        shared_path = self.root / ".concord" / "config.json"

        def interrupt_shared(source, target):
            if Path(target) == shared_path:
                raise KeyboardInterrupt("simulated process interruption")
            return original_replace(source, target)

        with mock.patch.object(self.runtime.os, "replace", side_effect=interrupt_shared):
            with self.assertRaises(KeyboardInterrupt):
                self.runtime.write_project_config(
                    self.root,
                    {
                        "version": 1,
                        "language": "en",
                        "workspace_root": "D:/new",
                        "links": {},
                    },
                )

        recovered = self.runtime.load_project_config(self.root)

        self.assertEqual("en", recovered["language"])
        self.assertEqual("D:/new", recovered["workspace_root"])
        self.assertEqual([], list((self.root / ".concord").glob(".config.transaction-*")))


if __name__ == "__main__":
    unittest.main()
