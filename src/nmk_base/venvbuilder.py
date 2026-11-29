"""
Python module for **nmk-base** venv tasks.
"""

import logging
import sys
from pathlib import Path

from nmk.errors import NmkStopHereError
from nmk.model.builder import NmkTaskBuilder
from nmk.model.resolver import NmkListConfigResolver, NmkStrConfigResolver


class ExeResolver(NmkStrConfigResolver):
    """
    Resolver class for **venvPython** config item
    """

    def get_value(self, name: str) -> str:
        """
        Resolution logic: returns sys.executable
        """
        return sys.executable


class BinResolver(NmkStrConfigResolver):
    """
    Resolver class for **venvBin** config item
    """

    def get_value(self, name: str) -> str:
        """
        Resolution logic: returns sys.executable parent folder
        """
        return str(Path(sys.executable).parent)


class FileDepsContentResolver(NmkListConfigResolver):
    """
    Resolver class for **venvFileDepsContent** config item
    """

    def get_value(self, name: str) -> list[str]:
        """
        Resolution logic: merge content from files listed in **venvFileDeps** config item
        """

        file_requirements: list[str] = []

        # Merge all files content
        req_file_list = self.model.config["venvFileDeps"].value
        assert isinstance(req_file_list, list)
        for req_file in map(Path, req_file_list):
            with req_file.open() as f:
                # Append file content + one empty line
                file_requirements.extend(f.read().splitlines(keepends=False))
                file_requirements.append("")

        return file_requirements


class VenvUpdateBuilder(NmkTaskBuilder):
    """
    Builder for **py.venv** task
    """

    def build(self, requirements_updated: bool = False, is_ci: bool = False):
        """
        Build logic for **py.venv** task

        This logic depends on the backend used:
        - if the backend is not mutable, it just warns the user that requirements have been updated (+exit properly)
        - if the backend is mutable, it simply calls backend upgrade logic to apply changes,
        In all cases, all dependencies are listed in secondary output file.

        :param requirements_updated: State if requirements file content was actually updated
        :param is_ci: State if we are running in CI environment
        """

        # Were requirements *really* updated?
        backend = self.model.env_backend
        if not requirements_updated:
            # Nothing to do
            self.logger.debug("Requirements are up to date, nothing to do")
            self.main_output.touch()
        else:
            # If backend is not mutable, just stop here
            if not backend.is_mutable():
                # On CI, fail build as we can't automate sub-shell spawning; otherwise just stop here
                self.logger.warning("Requirements have been updated; please exit and re-enter the environment to apply changes")
                raise RuntimeError("Build stopped") if is_ci else NmkStopHereError()
            else:
                # Delegate to backend
                backend.upgrade(full=False)
                self.main_output.touch()

        # Dump installed packages
        venv_status = self.outputs[1]
        backend.dump(venv_status, log_level=logging.DEBUG)
