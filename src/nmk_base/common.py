"""
Python module for **nmk-base** utility classes and builders
"""

import contextlib
import importlib
import shutil
import subprocess
import warnings
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

import requests
from jinja2 import Environment, Template, meta
from nmk.model.builder import NmkTaskBuilder
from nmk.model.config import NmkStaticConfig
from nmk.model.keys import NmkRootConfig
from nmk.model.model import NmkModel
from nmk.utils import run_with_logs
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from tomlkit import TOMLDocument, array, comment, loads
from tomlkit.toml_file import TOMLFile
from urllib3.exceptions import InsecureRequestWarning

# Resolvers may be temporarily not available (should not happen in normal usage); ignore and let it fail later if resolvers are actually used
with contextlib.suppress(ImportError):  # pragma: no cover
    from .resolvers import (  # NOQA: F401
        MultiChoiceResolver,  # type: ignore
        MultiDictChoiceResolver,  # type: ignore
        MultiListChoiceResolver,  # type: ignore
        MultiStrChoiceResolver,  # type: ignore
    )


def get_line_endings(path: Path, model: NmkModel) -> str | None:
    """
    Get line endings to be applied for a given path file extension

    :param path: Path to file for which check line endings
    :param model: NmkModel instance to get config items from
    """

    # By default, keep system-defined line endings
    line_endings = None
    if path.suffix:  # pragma: no branch
        # Check for forced line endings
        suffix = path.suffix.lower()

        linuxLineEndings = model.config["linuxLineEndings"].value
        windowsLineEndings = model.config["windowsLineEndings"].value
        assert isinstance(linuxLineEndings, list)
        assert isinstance(windowsLineEndings, list)
        if suffix in linuxLineEndings:
            # Always generate with Linux line endings
            line_endings = "\n"

        if suffix in windowsLineEndings:
            # Always generate with Windows line endings
            line_endings = "\r\n"

    return line_endings


class TemplateBuilder(NmkTaskBuilder):
    """
    Generic builder logic to generate files from templates
    """

    def relative_path(self, v: str) -> str:
        """
        Make an absolute path as project relative if possible

        :param v: Path string to be converted
        :return: Project relative path (if possible); unchanged input value otherwise
        """
        v_path = Path(str(v))
        if v_path.is_absolute():
            try:
                p_dir = self.model.config[NmkRootConfig.PROJECT_DIR].value
                assert isinstance(p_dir, (str, Path)), f"Internal error; expected string for {NmkRootConfig.PROJECT_DIR} config item, got {type(p_dir)}"
                return v_path.relative_to(p_dir).as_posix()
            except ValueError:  # pragma: no cover
                # Simply ignore, non project -relative
                pass
        return v

    def config_value(self, config_name: str) -> Any:
        """
        Get config value by name & turn absolute paths to project relative ones (if possible)

        :param config_name: Config item name
        :return: Config item value
        """
        v = self.model.config[config_name].value

        # Value processing depends on type
        if isinstance(v, str):
            # Single string
            return self.relative_path(v)
        elif isinstance(v, list):
            # Potentially a list of string
            return [self.relative_path(p) for p in v]

        # Probably nothing to do with path, use raw value
        return v  # pragma: no cover

    def render_template(self, template: Path, kwargs: dict[str, Any]) -> str:
        """
        Render template into a string, with provided keywords and config items

        :param template: Path to template file to be rendered
        :param kwargs: Map of keywords for templates rendering, indexed by name
        :return: Rendered template string
        :throw: AssertionError if unknown keyword is referenced in template
        """

        # Load template
        with template.open() as f:
            # Render it
            template_source = f.read()

        # Look for required config items
        required_items = meta.find_undeclared_variables(Environment().parse(template_source))
        unknown_items = list(filter(lambda x: x not in kwargs and x not in self.model.config, required_items))
        assert len(unknown_items) == 0, f"Unknown config items referenced from template {template}: {', '.join(unknown_items)}"

        # Render
        all_kw = {c: self.config_value(c) for c in filter(lambda x: x not in kwargs, required_items)}
        all_kw.update(kwargs)
        return Template(template_source).render(all_kw)

    def read_content(self, output: Path, line_endings: str | None, needs_update_info: bool) -> str:
        """
        Read content of output file (if any)

        :param output: Path to output file to be read
        :param line_endings: Line endings to use when reading the file
        :param needs_update_info: Whether to read update information
        :return: Content of output file (empty string if file does not exist or if update information is not needed)
        """

        content = ""
        if output.is_file() and needs_update_info:
            with output.open(newline=line_endings) as o:
                content = o.read()
        return content

    def set_update_info(self, file_updated_info: str | None, updated: bool):
        """
        Store "updated" information in the specified config item

        :param file_updated_info: Config item name where to store information that output file has been updated
        :param updated: Whether the output file has been updated
        """

        # Store "updated" information
        if file_updated_info and updated:
            assert file_updated_info in self.model.config, f'Unknown referenced config item to store "file updated" information: {file_updated_info}'
            file_updated_info_item = self.model.config[file_updated_info]
            assert isinstance(file_updated_info_item, NmkStaticConfig) and (file_updated_info_item.value_type is bool), (
                f"Expected static boolean config item for {file_updated_info}"
            )
            file_updated_info_item.static_value = updated
            self.logger.debug(f"Updated config item: {file_updated_info}={file_updated_info_item.value}")
        else:
            self.logger.debug(f"No updates for config item: {file_updated_info}")

    def build_from_template(
        self,
        template: Path,
        output: Path,
        kwargs: dict[str, Any],
        file_updated_info: str | None = None,
    ) -> str:
        """
        Generate file from template

        :param template: Path to template file to be rendered
        :param output: Path to output file to be generated
        :param kwargs: Map of keywords for templates rendering, indexed by name
        :param file_updated_info: Config item name where to store information that output file has been updated
        :return: Rendered template string
        :throw: AssertionError if unknown keyword is referenced in template
        """

        # Prepare line endings to use for output file (if any)
        line_endings = get_line_endings(output, self.model)

        # Read previous output (only if file_updated_info is set)
        needs_update_info = file_updated_info is not None and file_updated_info != ""
        previous_content = self.read_content(output, line_endings, needs_update_info=needs_update_info)

        # Load template and render it
        self.logger.debug(f"Generating {output} from template {template}")
        rendered_content = self.render_template(template, kwargs)

        # Write it to output
        with output.open("w", newline=line_endings) as o:
            o.write(rendered_content)

        # Store "updated" information
        self.set_update_info(file_updated_info, updated=(rendered_content != previous_content))

        return rendered_content

    def build(  # type: ignore
        self,
        template: str,
        kwargs: dict[str, str | list[str]] | None = None,
        file_updated_info: str | None = None,
    ):  # pyright: ignore[reportIncompatibleMethodOverride]
        """
        Default build behavior: generate main output file from provided template

        :param template: Path to the Jinja template to use for generation
        :param kwargs: Map of keywords for templates rendering, indexed by name
        :param file_updated_info: Config item name where to store information that output file has been updated
        """

        # Just build from template
        self.build_from_template(
            Path(template),
            self.main_output,
            kwargs if kwargs else {},
            file_updated_info=file_updated_info,
        )


class TomlFileBuilder(TemplateBuilder):
    """
    Generic builder logic to generate TOML files from templates and contributed items
    """

    # Handle relative path for all contributions
    def _check_paths(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.relative_path(value)
        if isinstance(value, list):
            new_values = list(map(self._check_paths, value))
            if len(new_values) > 1:
                new_array = array()
                new_array.multiline(True)

                for new_value in new_values:
                    if isinstance(new_value, str) and new_value.startswith("# "):
                        new_array.add_line(comment=new_value[2:])
                    else:
                        new_array.append(new_value)
                return new_array
            return new_values
        if isinstance(value, dict):
            return {k: self._check_paths(v) for k, v in value.items()}
        return value

    def _contribute(self, main: dict, update: dict):
        """
        Merge items from **update** dictionary into **main** one.
        Merge logic for existing items is:

        * for lists: new items are appended after existing ones
        * for dictionaries: existing dictionary is updated with new one content
        * for other types: existing values are replaces with new ones

        :param main: Settings dictionary to be updated
        :param update: Update dictionary to be merged into the existing one
        """

        for k, v in update.items():
            # Already exists in target model?
            if k in main:
                # List: extend
                if isinstance(v, list):
                    main[k].extend(self._check_paths(v))
                # Map: recursive contribution
                elif isinstance(v, dict) and len(v) > 0:
                    self._contribute(main[k], v)
                # Otherwise: replace
                else:
                    main[k] = self._check_paths(v)
            else:
                # New key
                if (isinstance(v, (list, dict))) and len(v) == 0:
                    # Ignore empty lists and dicts
                    continue
                main[k] = self._check_paths(v)

    def build(  # type: ignore
        self,
        fragment_files: list[str],
        items: dict[Any, Any],
        plugin_name: str = "nmk-base",
        kwargs: dict[str, str] | None = None,
        file_updated_info: str | None = None,
    ):  # type: ignore
        """
        Generates toml file from fragments and items

        :param fragment_files: List of fragment files (processed as Jinja templates) to be merged
        :param items: Dict of toml items to be merged; only non-empty items are considered (no empty section will be added)
        :param plugin_name: Plugin name to be inserted in generated file heading comment
        :param kwargs: Map of keywords for templates rendering, indexed by name
        :param file_updated_info: Config item name where to store information that output file has been updated
        """

        # Merge fragments to generate final file
        toml_file = {}
        for f_path in map(Path, fragment_files):
            try:
                # Update document with rendered template
                fragment_doc = loads(self.render_template(f_path, kwargs if kwargs else {}))
            except Exception as e:
                # Propagate error with file name
                raise ValueError(f"While loading toml file template ({f_path}): {e}") from e
            self._contribute(toml_file, fragment_doc.unwrap())

        # Iterate on items contributed through yml project files (only ones contributing non-empty dicts)
        self._contribute(
            toml_file,
            {k: v for k, v in items.items() if (isinstance(v, dict) and len(v) > 0)},
        )

        # Get previous content
        line_endings = get_line_endings(self.main_output, self.model)
        previous_content = self.read_content(self.main_output, line_endings, needs_update_info=file_updated_info is not None)

        # Finally write config to output file
        doc = TOMLDocument()
        doc.add(comment(f"Please don't edit: generated by {plugin_name} plugin"))
        doc.update(toml_file)
        toml_output = TOMLFile(self.main_output)
        toml_output.write(doc)

        # Compare content
        new_content = self.read_content(self.main_output, line_endings, needs_update_info=True)
        self.set_update_info(file_updated_info, updated=(new_content != previous_content))


class MkdirBuilder(NmkTaskBuilder):
    """
    Generic builder logic to create directory
    """

    def build(self):
        """
        Build logic:
        create specified directory (main output of the task)
        """

        # Create directory
        self.main_output.mkdir(parents=True, exist_ok=True)


class ProcessBuilder(NmkTaskBuilder):
    """
    Generic builder logic to call a sub-process
    """

    def build(self, cmd: str | list[str], verbose: bool = False):  # type: ignore
        """
        Build logic:

        * call subprocess specified through **cmd** parameter; process is invoked in project directory
        * depending on the **verbose** parameter, redirect output to stdout (if True) or to nmk logs (if False)
        * touch the specified output file

        :param cmd: process command line; may be a string or a list of parameters
        :param verbose: states if the process output shall be displayed in stdout or saved in logs
        """

        # Split args if cmd is a string
        args = cmd if isinstance(cmd, list) else cmd.split(" ")

        if verbose:
            # Verbose: process output will go to stdout/stderr
            self.logger.debug(f"Running command: {args}")
            subprocess.run(args, cwd=self.model.config[NmkRootConfig.PROJECT_DIR].value, check=True)
        else:
            # Redirect output to logs
            run_with_logs(args, cwd=self.model.config[NmkRootConfig.PROJECT_DIR].value, check=True)

        # Touch main output file, if any
        if len(self.outputs):
            self.main_output.touch()


class CleanBuilder(NmkTaskBuilder):
    """
    Generic builder logic to clean a directory
    """

    def build(self, path: str | list[str]):  # type: ignore
        """
        Build logic: delete provided directories (recursively) or files; no error are raised if path does not exist

        :param path: path (or list of paths) to be deleted
        """

        # Iterate on all (non-empty) paths to delete
        for p in filter(lambda p: p, path if isinstance(path, list) else [path]):
            # Check path
            to_delete = Path(p)
            if to_delete.is_dir():
                self.logger.debug(f"Cleaning folder: {to_delete}")
                shutil.rmtree(to_delete)
            elif to_delete.is_file():
                self.logger.debug(f"Cleaning file: {to_delete}")
                to_delete.unlink()
            else:
                # Nothing to clean
                self.logger.debug(f"Nothing to clean (path not found: {to_delete})")


class DownloadBuilder(NmkTaskBuilder):
    """
    Generic builder logic to download a file from a URL
    """

    def download(
        self,
        url: str,
        target: Path,
        request_function: Callable[[str], requests.Response],
        request_kwargs: dict[str, Any] | None = None,
        extract: bool = False,
    ):
        """
        Download file from provided URL and save it as main output

        :param url: URL to download file from
        :param target: Path to save/extract the downloaded file
        :param request_function: Function to use for the HTTP request. The function must behave like **requests.get**
        :param request_kwargs: Map of extra keyword arguments to be passed to the request function
        :param extract: Whether to extract the downloaded file if it's an archive (zip, tar.gz, or others).
                        In this case, the main output is expected to be a directory instead of a file, and the downloaded file will be extracted into it.
        """

        # Prepare args (for streaming mode)
        used_kwargs = (request_kwargs or {}) | {"stream": True}

        # Ignore SSL warnings (in case of self-signed certificates or others)
        # The download may still fail if certificate is not valid, but at least it will not be ignored silently
        warnings.filterwarnings("ignore", category=InsecureRequestWarning)

        # Whatever if we need to extract or not, prepare a temporary directory + start download request in streaming mode
        self.logger.info(cast(str, self.task.emoji), f"Downloading {url}")
        with (
            TemporaryDirectory() as tmp_dir,
            request_function(url, **used_kwargs) as req,
        ):
            tmp_path = Path(tmp_dir)

            # Check response and raise any error status
            req.raise_for_status()

            # Get total size for progress bar (if available)
            total_size = int(req.headers.get("content-length") or 0) or None

            # Prepare progress bar
            columns = [
                DownloadColumn(),
                BarColumn(bar_width=None),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
            ]
            with Progress(*columns, transient=True) as progress:
                # Prepare task for progress bar
                task = progress.add_task(f"Downloading {url}", total=total_size)

                # Download to file
                target_file = tmp_path / Path(url).name if extract else target
                target_file.parent.mkdir(parents=True, exist_ok=True)
                with target_file.open("wb") as f:
                    for chunk in req.iter_content(chunk_size=100 * 1024):
                        f.write(chunk)
                        progress.update(task, advance=len(chunk))

            # Extract if needed
            if extract:
                target.mkdir(parents=True, exist_ok=True)
                try:
                    self.logger.info(cast(str, self.task.emoji), f"Extracting archive to {target}")
                    shutil.unpack_archive(target_file, target)
                except Exception as e:
                    raise RuntimeError(f"Error while extracting archive {target_file} to {target}: {e}") from e
                target.touch()

    def build(
        self,
        url: str,
        request_function: str = "requests.get",
        request_kwargs: dict[str, Any] | None = None,
        extract: bool = False,
    ):  # type: ignore
        """
        Build logic: download file from provided URL and save it as main output

        :param url: URL to download file from
        :param request_function: Function name to import and use for the HTTP request. The function must behave like **requests.get**; default is **requests.get**.
        :param request_kwargs: Map of extra keyword arguments to be passed to the request function
        :param extract: Whether to extract the downloaded file if it's an archive (zip, tar.gz, or others).
                        In this case, the main output is expected to be a directory instead of a file, and the downloaded file will be extracted into it.
        """

        # Import download function
        try:
            module_name, function_name = request_function.rsplit(".", 1)
            imported_module = importlib.import_module(module_name)
            imported_get_function = getattr(imported_module, function_name)
        except Exception as e:
            raise RuntimeError(f"Error while importing request function {request_function}: {e}") from e

        # Download file
        self.download(
            url=url,
            target=self.main_output,
            request_function=imported_get_function,
            request_kwargs=request_kwargs,
            extract=extract,
        )
