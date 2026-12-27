import subprocess
import time

import pytest

from tests import BasePluginTester


class TestBasePlugin(BasePluginTester):
    def test_git_version_config(self):
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["--print", "gitVersion"])
        self.check_logs('Config dump: { "gitVersion": "')

    def test_git_version_config_no_tag(self, monkeypatch: pytest.MonkeyPatch):
        # Fake git subprocess behavior, to make "git describe --tags" failing
        real_run = subprocess.run
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: (  # type: ignore
                subprocess.CompletedProcess(all_args, 1, "", "")  # type: ignore
                if all_args[:3] == ["git", "describe", "--tags"]
                else real_run(all_args, check=check, capture_output=capture_output, text=text, encoding=encoding, cwd=cwd)  # type: ignore
            ),  # type: ignore
        )
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["--print", "gitVersion"])
        self.check_logs('Config dump: { "gitVersion": "0.0.0-')

    def test_git_version_config_no_git(self, monkeypatch: pytest.MonkeyPatch):
        # Fake git subprocess behavior, to make all "git" commands failing
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: subprocess.CompletedProcess(all_args, 1, "", ""),  # type: ignore
        )
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["--print", "gitVersion"])
        self.check_logs('Config dump: { "gitVersion": "0.0.0" }')

    def test_git_version_stamp(self):
        # Try 1: git version is persisted
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.version"])
        self.check_logs("Refresh git version")
        assert (self.test_folder / "out" / ".gitversion").is_file()

        # Try 2: shouldn't be persisted
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.version"])
        self.check_logs("Persisted git version already up to date")

    def test_git_clean(self, monkeypatch: pytest.MonkeyPatch):
        # Stub to avoid real git clean command executed
        monkeypatch.setattr(subprocess, "run", lambda args, cwd, check: None)  # type: ignore
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.clean"])
        self.check_logs("Clean all git ignored files")

    def test_git_dirty(self, monkeypatch: pytest.MonkeyPatch):
        # Stub to have "git status" command with empty return
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: subprocess.CompletedProcess(all_args, 0, "", ""),  # type: ignore
        )
        prj = self.prepare_project("ref_base.yml")
        self.nmk(prj, extra_args=["git.dirty", "--config", '{"gitEnableDirtyCheck":true}'], with_epilogue=True)
        self.check_logs("Check for modified files")

        # Stub to have "git status" command with some dirty files
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check=True, capture_output=True, text=True, encoding="utf-8", cwd=None, errors="ignore": subprocess.CompletedProcess(  # type: ignore
                all_args,  # type: ignore
                0,
                " M src/nmk_base/git.py\n M src/nmk_base/git.yml",
                "",  # type: ignore
            ),
        )
        self.nmk(
            prj,
            extra_args=["git.dirty", "--config", '{"gitEnableDirtyCheck":true}'],
            expected_error="An error occurred during task git.dirty build: Current folder is dirty:",
            with_epilogue=True,
        )

    def test_git_ignore(self):
        # Try 1: generate a new .gitignore
        gitignore = self.test_folder / ".gitignore"
        assert not gitignore.exists()
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.ignore"])
        assert gitignore.is_file()
        assert (self.test_folder / "out" / ".gitignore").is_file()
        self.check_logs("Create new .gitignore file")

        # Read content for compare
        with gitignore.open() as f:
            content = f.read()

        # Try 2: regenerate after fake manual edit
        time.sleep(1)
        with gitignore.open("w") as f:
            f.write("foo\n")
            f.write(content)
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.ignore"])
        assert gitignore.is_file()
        self.check_logs("Merge .gitignore content by replacing fragment at lines 2-")

        # Read content for compare
        with gitignore.open() as f:
            assert "foo\n" + content == f.read()

        # Try 3: update an existing file without fragment
        time.sleep(1)
        with gitignore.open("w") as f:
            f.write("foo\n")
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.ignore"])
        assert gitignore.is_file()
        self.check_logs("Insert generated fragment at and of existing .gitignore file")

        # Read content for compare
        with gitignore.open() as f:
            assert "foo\n" + content == f.read()

    def test_git_ignore_absolute_path(self):
        gitignore = self.test_folder / ".gitignore"
        assert not gitignore.exists()
        self.nmk(self.prepare_project("ref_base_absolute_git_ignore.yml"), extra_args=["git.ignore"])
        assert gitignore.is_file()
        assert (self.test_folder / "out" / ".gitignore").is_file()
        self.check_logs(["Create new .gitignore file", "Can't ignore non project-relative absolute path:"])

    def test_git_attributes(self):
        gitattributes = self.test_folder / ".gitattributes"
        assert not gitattributes.exists()
        self.nmk(self.prepare_project("ref_base.yml"), extra_args=["git.attributes"])
        assert gitattributes.is_file()
        assert (self.test_folder / "out" / ".gitattributes").is_file()
        self.check_logs("Create new .gitattributes file")

    def test_git_remote_default(self, monkeypatch: pytest.MonkeyPatch):
        # Try with successful git command
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: (  # type: ignore
                subprocess.CompletedProcess(all_args, 0, "origin  git@github.com:dynod/nmk-base.git (fetch)", "")  # type: ignore
            ),  # type: ignore
        )
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitRemoteUrl"])
        self.check_logs('Config dump: { "gitRemoteUrl": "git@github.com:dynod/nmk-base.git" }')

    def test_git_remote_bad_name(self):
        # Try with successful git command, but fancy remote name
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitRemoteUrl", "--config", "gitRemoteName=foo"])
        self.check_logs('Config dump: { "gitRemoteUrl": "" }')

    def test_git_remote_no_git(self, monkeypatch: pytest.MonkeyPatch):
        # Try with failing git command
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: (  # type: ignore
                subprocess.CompletedProcess(all_args, 1, "", "")  # type: ignore
            ),  # type: ignore
        )
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitRemoteUrl"])
        self.check_logs('Config dump: { "gitRemoteUrl": "" }')

    def test_git_project_default(self):
        # Try with successful git command
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitProjectName"])
        self.check_logs('Config dump: { "gitProjectName": "nmk-base" }')

    def test_git_project_fallback(self):
        # Try with successful no URL
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitProjectName", "--config", "gitRemoteUrl="])
        self.check_logs('Config dump: { "gitProjectName": "MyProject" }')

    def test_git_project_no_git_suffix(self):
        # Try with URL not finishing with ".git"
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitProjectName", "--config", "gitRemoteUrl=http://some.git.com/user/my-prj"])
        self.check_logs('Config dump: { "gitProjectName": "my-prj" }')

    def test_git_project_with_git_suffix(self):
        # Try with URL not finishing with ".git"
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitProjectName", "--config", "gitRemoteUrl=http://some.git.com/user/my-prj.git"])
        self.check_logs('Config dump: { "gitProjectName": "my-prj" }')

    def test_git_hash(self):
        # Just dump hashes
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitFirstCommitHash", "--print", "gitLastCommitHash"])
        self.check_logs('Config dump: { "gitFirstCommitHash": "d97b32af9ffcef0b7479b5115e20c5efc796fb5e", "gitLastCommitHash":')

    def test_git_hash_error(self, monkeypatch: pytest.MonkeyPatch):
        # Try with failing git command
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: (  # type: ignore
                subprocess.CompletedProcess(all_args, 1, "", "")  # type: ignore
            ),  # type: ignore
        )
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitFirstCommitHash", "--print", "gitLastCommitHash"])
        self.check_logs('Config dump: { "gitFirstCommitHash": "", "gitLastCommitHash": ""')

    def test_git_datetime(self):
        # Just dump date time
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitFirstCommitDateTime", "--print", "gitLastCommitDateTime"])
        self.check_logs('Config dump: { "gitFirstCommitDateTime": "2022-02-14 17:35:51+01:00", "gitLastCommitDateTime":')

    def test_git_datetime_no_hash(self):
        # Just dump date time
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitFirstCommitDateTime", "--config", "gitFirstCommitHash="])
        self.check_logs('Config dump: { "gitFirstCommitDateTime": ""')

    def test_git_datetime_error(self, monkeypatch: pytest.MonkeyPatch):
        # Try with failing git command
        monkeypatch.setattr(
            subprocess,
            "run",
            lambda all_args, check, capture_output, text, encoding, cwd, errors: (  # type: ignore
                subprocess.CompletedProcess(all_args, 1, "", "")  # type: ignore
            ),  # type: ignore
        )
        p = self.prepare_project("ref_base.yml")
        self.nmk(p, extra_args=["--print", "gitFirstCommitDateTime", "--config", "gitFirstCommitHash=zaergzkaejrhgkazj"])
        self.check_logs('Config dump: { "gitFirstCommitDateTime": ""')
