"""
Python module for **nmk-base** git related resolvers and builders.
"""

import os
import re
import subprocess
from pathlib import Path
from typing import Any, cast

from nmk.errors import NmkStopHereError
from nmk.model.builder import NmkTaskBuilder
from nmk.model.keys import NmkRootConfig
from nmk.model.resolver import NmkBoolConfigResolver, NmkStrConfigResolver
from nmk.utils import run_with_logs

from nmk_base.common import TemplateBuilder


class GitVersionRefresh(NmkTaskBuilder):
    """
    Builder for **git.version** task
    """

    def build(self, version: str):  # type: ignore
        """
        Build logic for **git.version** task:
        update .gitversion only if it doesn't exist or if its content doesn't match current version.

        :param version: Current build version
        """

        # Check if update is needed
        self.logger.debug(f"New version: {version}")
        do_update = True
        stamp_file = self.main_output
        if stamp_file.is_file():
            with stamp_file.open() as f:
                persisted_version = f.read().splitlines(keepends=False)[0]
                self.logger.debug(f"Previously persisted version: {persisted_version}")
                do_update = version != persisted_version
        if do_update:
            # Yep, update persisted version
            self.logger.info(cast(str, self.task.emoji), self.task.description)
            with stamp_file.open("w") as f:
                f.write(version)
        else:
            self.logger.debug("Persisted git version already up to date")


class GitClean(NmkTaskBuilder):
    """
    Builder for **git.clean** task
    """

    def build(self):
        """
        Build logic for **git.clean** task:
        simply run **git clean -fdX** command, and stop build

        :throw: NmkStopHereError to interrupt current build now
        """

        # Full clean, just warn before
        self.logger.warning("Clean all git ignored files; use buildenv script to setup the project again")
        subprocess.run(["git", "clean", "-fdX"], cwd=Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value)), check=True)
        raise NmkStopHereError()


class GitVersionResolver(NmkStrConfigResolver):
    """
    Resolver for **gitVersion** config item
    """

    def get_value(self, name: str) -> str:
        """
        Resolution logic for **gitVersion** config item:
        call commands to deduce version from last git tag

        :param name: Config item name
        :returns: Config item value
        """

        # Get version from git
        cwd = Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value))
        cp = run_with_logs(["git", "describe", "--tags", "--dirty"], cwd=cwd, check=False)
        if cp.returncode == 0:
            # At least one tag
            return cp.stdout.splitlines(keepends=False)[0]
        else:
            # Probably no tags, build the version by hand
            # 1. get latest commit
            cp = run_with_logs(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd, check=False)
            if cp.returncode != 0:
                # Definitely not a git repo; use a default version
                return "0.0.0"
            ref = cp.stdout.splitlines(keepends=False)[0]

            # 2. get revisions count
            rev_count = run_with_logs(["git", "rev-list", "--count", ref, "--"], cwd=cwd).stdout.splitlines(keepends=False)[0]
            # 3. get hash
            rev_hash = run_with_logs(["git", "describe", "--always", "--dirty"], cwd=cwd).stdout.splitlines(keepends=False)[0]

            # Build version from parts
            return f"0.0.0-{rev_count}-g{rev_hash}"


class GitFileFragmentUpdater(TemplateBuilder):
    """
    Abstract builder for git-related files
    """

    def allow_missing_input(self, missing_input: Path) -> bool:
        """
        Tells nmk that project root .gitignore/.gitattributes can be missing

        :param missing_input: path to missing input
        :returns: True if this is the task main input (e.g. .gitIgnore)
        """
        return missing_input == self.main_input

    def build_fragment(self, kwargs: dict[str, Any], template: str):
        """
        Build fragment to be inserted in file that can be also manually edited

        :param kwargs: keywords for template rendering
        :param template: Path to generated file template
        """

        # Generate fragment (in stamp file)
        stamp_file = self.outputs[1]
        fragment = self.build_from_template(Path(template), stamp_file, kwargs)

        # Read (eventually manually modified) file
        fragment_lines = list(filter(len, fragment.splitlines(keepends=False)))
        if self.main_input.is_file():
            fragment_header = fragment_lines[0]
            fragment_footer = fragment_lines[-1]
            with self.main_input.open() as f:
                file_content = f.read().splitlines(keepends=False)

            # Delete fragment, if any
            if fragment_header in file_content:
                insert_pos = file_content.index(fragment_header)
                footer_pos = (file_content.index(fragment_footer) + 1) if fragment_footer in file_content else len(file_content)
                self.logger.debug(f"Merge {self.main_output.name} content by replacing fragment at lines {insert_pos + 1}-{footer_pos}")
                del file_content[insert_pos:footer_pos]
            else:
                self.logger.debug(f"Insert generated fragment at and of existing {self.main_output.name} file")
                insert_pos = len(file_content)
        else:
            self.logger.debug(f"Create new {self.main_output.name} file")
            file_content = []
            insert_pos = 0

        # Insert fragment
        for p in range(len(fragment_lines)):
            file_content.insert(insert_pos + p, fragment_lines[p])

        # Write final content
        with self.main_output.open("w") as f:
            self.logger.debug(f"Update {self.main_output.name} file")
            f.write("\n".join(file_content + [""]))

        # Make sure that stamp file and main output have the same update time
        stamp_stats = stamp_file.stat()
        os.utime(self.main_output, (stamp_stats.st_atime, stamp_stats.st_mtime))


class GitIgnore(GitFileFragmentUpdater):
    """
    Builder for **git.ignore** task
    """

    def prepare_ignored_file(self, ignored_file: str) -> str | None:
        """
        Prepare ignored file path by making it relative to project path (is possible)

        :param ignored_file: Path to ignored file
        :returns: Projet relative path if possible, unchanged input value otherwise
        """
        p = Path(ignored_file)

        # Just prepare ignored absolute project-relative paths
        if p.is_absolute():
            try:
                # Assume path is relative to project
                return p.relative_to(Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value))).as_posix()
            except ValueError:
                self.logger.warning(f"Can't ignore non project-relative absolute path: {ignored_file}")
                return None

        return ignored_file

    def build(self, ignored_files: list[str], template: str):  # type: ignore
        """
        Generate .gitignore file fragment from template

        :param ignored_files: List of files to be ignored
        :param template: Path to generated file template
        """
        self.build_fragment({"gitIgnoredFiles": list(filter(lambda p: p is not None, map(self.prepare_ignored_file, ignored_files)))}, template)


class GitAttributes(GitFileFragmentUpdater):
    """
    Builder for **git.attributes** task
    """

    def build(self, template: str):  # type: ignore
        """
        Generate .gitattributes file fragment from template

        :param template: Path to generated file template
        """

        # Generate gitattributes
        self.build_fragment({}, template)


class GitIsDirty(NmkTaskBuilder):
    """
    Builder for **git.dirty** task
    """

    def build(self):
        """
        Build logic for **git.dirty** task: verifies if **git status --porcelain** output is empty
        """
        cwd = Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value))
        status_output = run_with_logs(["git", "status", "--porcelain"], cwd=cwd).stdout.splitlines(keepends=False)
        if len(status_output):
            # Display diff
            self.logger.error("Detected changes:")
            subprocess.run(["git", "--no-pager", "diff"], check=False)

            # Dirty files!
            raise RuntimeError("Current folder is dirty:\n" + "\n".join(status_output))


class CIResolver(NmkBoolConfigResolver):
    """
    Resolver for **isLocalBuild**/**isCIBuild** config items
    """

    def get_value(self, name: str, invert: bool = False) -> bool:
        """
        Resolution logic for **isLocalBuild**/**isCIBuild** config items: check if **CI** env var is defined

        :param name: Config item name
        :param invert: True to invert logic (e.g. for **isLocalBuild**)
        """
        result = "CI" in os.environ and (len(os.environ["CI"]) > 0)
        return not result if invert else result


class RemoteResolver(NmkStrConfigResolver):
    """
    Resolver for git remote URL
    """

    def get_value(self, name: str, remote_name: str) -> str:  # type: ignore
        """
        Parse remote URL for specified remote

        :param name: config item name
        :param remote_name: git remote for which to parse remote
        :return: parsed remote URL
        """

        # Prepare pattern for remote
        REMOTE_PATTERN = re.compile(f"{remote_name}[\\t ]+([^\\t ]+)[\\t ]+\\(fetch\\)")

        # Query git remote
        cp = run_with_logs(["git", "remote", "-v"], cwd=Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value)), check=False)
        if cp.returncode != 0:
            # Command failed, no URL
            return ""

        # Parse required remote URL
        for line in cp.stdout.split("\n"):
            m = REMOTE_PATTERN.match(line)
            if m is not None:
                return m.group(1)

        # No match, no URL
        return ""


class ProjectNameResolver(NmkStrConfigResolver):
    """
    Resolver for project name (parsed from remote URL)
    """

    def get_value(self, name: str, remote_url: str, fallback: str) -> str:  # type: ignore
        """
        Get project name from remote URL (with fallback if no URL)

        :param name: config item name
        :param remote_url: git remote URL to be parsed
        :param fallback: fallback name if not URL provided
        :return: parsed project name
        """

        # Fallback if no URL
        if not remote_url:
            return fallback

        # Get last "path" segment, without .git extension (if any)
        last_url_segment = Path(remote_url).name
        if last_url_segment.lower().endswith(".git"):
            last_url_segment = last_url_segment[:-4]
        return last_url_segment


class CommitHashResolver(NmkStrConfigResolver):
    """
    Commit hash resolver
    """

    def get_value(self, name: str, reverse: bool) -> str:  # type: ignore
        """
        Get some commit hash

        :param name: config item name
        :param reverse: if false, handle last commit; if true, handle first commit
        :return: expected commit hash; empty on error
        """

        # Ask to git
        cp = run_with_logs(
            ["git", "rev-list"] + (["--max-parents=0"] if reverse else ["-n", "1"]) + ["HEAD"],
            cwd=Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value)),
            check=False,
        )
        if cp.returncode != 0:
            # Command failed, no URL
            return ""
        return cp.stdout.splitlines()[0]


class CommitDateTimeResolver(NmkStrConfigResolver):
    """
    Commit date/time resolver
    """

    def get_value(self, name: str, hash: str) -> str:  # type: ignore
        """
        Get some commit date/time information

        :param name: config item name
        :param hash: commit hash to work with
        :return: commit date/time information (RFC 3339)
        """

        # No hash, no date
        if not hash:
            return ""

        # Ask to git
        cp = run_with_logs(
            ["git", "log", '--format="%aI"', hash, "-n", "1"],
            cwd=Path(cast(str, self.model.config[NmkRootConfig.PROJECT_DIR].value)),
            check=False,
        )
        if cp.returncode != 0:
            # Command failed, no URL
            return ""
        return cp.stdout.splitlines()[0].replace("T", " ").replace('"', "")
