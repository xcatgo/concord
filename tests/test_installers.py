import shutil
import subprocess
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
        self.assertIn("config.json", result.stdout)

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
        self.assertIn("config.json", result.stdout)


if __name__ == "__main__":
    unittest.main()
