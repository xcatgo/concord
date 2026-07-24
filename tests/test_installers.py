import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class InstallerDryRunTests(unittest.TestCase):
    def test_powershell_dry_run_targets_codex_home(self):
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if powershell is None:
            self.skipTest("PowerShell is not available")

        result = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(ROOT / "scripts" / "install.ps1"),
                "-DryRun",
            ],
            cwd=str(ROOT),
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertIn(".codex", result.stdout)
        self.assertIn("runtime", result.stdout)
        self.assertNotIn("concord/config.json", result.stdout.replace("\\", "/"))

    def test_bash_dry_run_targets_codex_home(self):
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash is not available")

        result = subprocess.run(
            [bash, str(ROOT / "scripts" / "install.sh"), "--dry-run"],
            cwd=str(ROOT),
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )

        combined_output = (result.stderr + result.stdout).replace("\x00", "")
        if result.returncode != 0 and (
            "wsl.exe" in combined_output
            or "Windows" in combined_output
            or "No such file or directory" in combined_output
        ):
            self.skipTest("bash is present but WSL is not configured")
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertIn(".codex", result.stdout)
        self.assertIn("runtime", result.stdout)
        self.assertNotIn("concord/config.json", result.stdout.replace("\\", "/"))

    def test_powershell_real_install_to_temp_codex_home_installs_runtime_without_global_config(self):
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if powershell is None:
            self.skipTest("PowerShell is not available")

        with tempfile.TemporaryDirectory() as tmp:
            codex_home = Path(tmp) / ".codex"
            env = dict(os.environ)
            env["CONCORD_CODEX_HOME"] = str(codex_home)
            result = subprocess.run(
                [
                    powershell,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(ROOT / "scripts" / "install.ps1"),
                ],
                cwd=str(ROOT),
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr + result.stdout)
            self.assertTrue((codex_home / "concord" / "runtime" / "concord_runtime_cli.py").exists())
            self.assertTrue((codex_home / "concord" / "runtime" / "concord_runtime").is_dir())
            self.assertTrue(
                (codex_home / "concord" / "runtime" / "concord_runtime" / "git_commit.py").exists()
            )
            self.assertTrue(
                (codex_home / "concord" / "runtime" / "concord_runtime" / "review.py").exists()
            )
            self.assertTrue((codex_home / "concord" / "manifest.json").exists())
            self.assertTrue((codex_home / "concord" / "models.json").exists())
            self.assertFalse((codex_home / "concord" / "config.json").exists())

    def test_powershell_upgrade_removes_obsolete_manifest_owned_file_but_keeps_user_files(self):
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if powershell is None:
            self.skipTest("PowerShell is not available")

        with tempfile.TemporaryDirectory() as tmp:
            codex_home = Path(tmp) / ".codex"
            obsolete = codex_home / "commands" / "obsolete-concord.md"
            user_file = codex_home / "usr" / "notes.md"
            manifest = codex_home / "concord" / "manifest.json"
            obsolete.parent.mkdir(parents=True)
            user_file.parent.mkdir(parents=True)
            manifest.parent.mkdir(parents=True)
            obsolete.write_text("old\n", encoding="utf-8")
            user_file.write_text("keep\n", encoding="utf-8")
            manifest.write_text(
                '{"version": 1, "files": ["commands/obsolete-concord.md", "usr/notes.md"]}\n',
                encoding="utf-8",
            )
            env = dict(os.environ)
            env["CONCORD_CODEX_HOME"] = str(codex_home)

            result = subprocess.run(
                [
                    powershell,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(ROOT / "scripts" / "install.ps1"),
                ],
                cwd=str(ROOT),
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr + result.stdout)
            self.assertFalse(obsolete.exists())
            self.assertTrue(user_file.exists())

    def test_powershell_upgrade_removes_legacy_agent_toml(self):
        powershell = shutil.which("powershell") or shutil.which("pwsh")
        if powershell is None:
            self.skipTest("PowerShell is not available")

        with tempfile.TemporaryDirectory() as tmp:
            codex_home = Path(tmp) / ".codex"
            legacy_agent = codex_home / "agents" / "planner.toml"
            legacy_agent.parent.mkdir(parents=True)
            legacy_agent.write_text(
                'instructions = "requires .concord/project.md"\n',
                encoding="utf-8",
            )
            env = dict(os.environ)
            env["CONCORD_CODEX_HOME"] = str(codex_home)

            result = subprocess.run(
                [
                    powershell,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(ROOT / "scripts" / "install.ps1"),
                ],
                cwd=str(ROOT),
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                capture_output=True,
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr + result.stdout)
            self.assertFalse(legacy_agent.exists())
            self.assertTrue((codex_home / "agents" / "planner.md").exists())


if __name__ == "__main__":
    unittest.main()
