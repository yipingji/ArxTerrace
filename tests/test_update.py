"""Run the updater only in temporary repositories with a fake user service."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which("git"), "git is required for updater tests")
class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.remote = self.home / "source"
        self.repo = self.home / "test checkout"
        self.log = self.home / "restarts"
        self.env = dict(HOME=str(self.home), PATH=f"{self.home}:{os.defpath}",
                        GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
                        GIT_CEILING_DIRECTORIES=str(self.home),
                        GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                        GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
                        WORKDIR=str(self.repo))
        fake = self.home / "systemctl"
        fake.write_text("""#!/bin/sh
[ "$1" = --user ] || exit 1
case "$2" in
    is-active) exit "${INACTIVE:-0}" ;;
    show) echo "$WORKDIR" ;;
    restart) echo "$3" >> "$HOME/restarts"; exit "${FAIL_RESTART:-0}" ;;
    *) exit 1 ;;
esac
""")
        fake.chmod(0o700)
        self.git(self.home, "init", "-b", "main", str(self.remote))
        for name in ("update.sh", ".gitignore"):
            shutil.copy(Path(__file__).resolve().parents[1] / name, self.remote)
        self.commit(self.remote, "v1")
        self.git(self.home, "clone", str(self.remote), str(self.repo))
        self.commit(self.remote, "v2")

    def git(self, directory, *args):
        subprocess.run(["git", *args], cwd=directory, env=self.env, check=True, capture_output=True)

    def commit(self, directory, version):
        (directory / "version").write_text(version)
        self.git(directory, "add", ".")
        self.git(directory, "commit", "-m", version)

    def update(self, success=True, **env):
        result = subprocess.run([self.repo / "update.sh"], cwd=self.home, env={**self.env, **env},
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_updates_once_and_preserves_library(self):
        paths = [self.repo / "data", self.home / ".local/share/arxterrace"]
        files = [path / name for path in paths for name in ("events/sample.json", "settings.json", "drive.json")]
        for path in files:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("local only")
        self.update()
        self.update()
        self.assertEqual((self.repo / "version").read_text(), "v2")
        self.assertEqual(self.log.read_text(), "arxterrace.service\n")
        for path in files:
            self.assertEqual(path.read_text(), "local only")

    def test_ignored_local_file_is_not_overwritten(self):
        (self.remote / "settings.json").write_text("upstream")
        self.git(self.remote, "add", "-f", "settings.json")
        self.git(self.remote, "commit", "-m", "collision")
        path = self.repo / "settings.json"
        path.write_text("local")
        self.update(success=False)
        self.assertEqual(path.read_text(), "local")
        self.assertFalse(self.log.exists())

    def test_refuses_dirty_diverged_untracked_branch_and_archive(self):
        (self.repo / "version").write_text("custom")
        self.assertIn("git status", self.update(success=False))
        self.commit(self.repo, "custom")
        self.update(success=False)
        self.git(self.repo, "branch", "--unset-upstream")
        self.assertIn("上游", self.update(success=False))
        (self.repo / ".git").rename(self.home / "archive-git")
        self.assertIn("git clone", self.update(success=False))
        self.assertEqual((self.repo / "version").read_text(), "custom")
        self.assertFalse(self.log.exists())

    def test_manual_restart_for_inactive_or_unrelated_service(self):
        self.assertIn("按原方式重启", self.update(INACTIVE="1"))
        self.commit(self.remote, "v3")
        self.assertIn("按原方式重启", self.update(WORKDIR=str(self.remote)))
        self.assertEqual((self.repo / "version").read_text(), "v3")
        self.assertFalse(self.log.exists())

    def test_restart_failure_is_reported_after_update(self):
        self.assertIn("重启失败", self.update(success=False, FAIL_RESTART="1"))
        self.assertEqual((self.repo / "version").read_text(), "v2")


@unittest.skipUnless(shutil.which("git") and shutil.which("plutil"), "macOS launchd updater test")
class LaunchdUpdateTests(UpdateTests):
    """Same scenarios with the agent from install-macos.sh and a fake launchctl."""
    def setUp(self):
        super().setUp()
        (self.home / "systemctl").unlink()
        fake = self.home / "launchctl"
        fake.write_text("""#!/bin/sh
case "$1" in
    print) exit "${INACTIVE:-0}" ;;
    kickstart) echo "${3##*/}" >> "$HOME/restarts"; exit "${FAIL_RESTART:-0}" ;;
    *) exit 1 ;;
esac
""")
        fake.chmod(0o700)
        agent = self.home / "Library/LaunchAgents/io.github.arxterrace.plist"
        agent.parent.mkdir(parents=True)
        self.agent = agent
        self.write_agent(self.repo)

    def write_agent(self, workdir):
        import plistlib
        with open(self.agent, "wb") as f:
            plistlib.dump({"Label": "io.github.arxterrace", "WorkingDirectory": str(workdir)}, f)

    def update(self, success=True, **env):
        if "WORKDIR" in env:
            self.write_agent(env["WORKDIR"])
        output = super().update(success, **env)
        if self.log.exists():
            self.log.write_text(self.log.read_text().replace("io.github.arxterrace", "arxterrace.service"))
        return output
