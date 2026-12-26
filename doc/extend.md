# 🧩 Configuration Extension

As for all **`nmk`** projects config items, [**`nmk-base`** ones](config.md) are all overridable by other plug-ins and project files. But the ones described on this page are specifically designed to be extended.

---

## Dependencies handling

The **`nmk-base`** plugin allows to declare and install different kind of dependencies in an **`nmk`** project.

### Python modules dependencies

The **`nmk-base`** plugin handles a Python virtual environment ("**venv**") for **`nmk`** projects.
It generates a requirements file (typically a **requirements.txt** file in the project root folder), and handles the **venv** lifecycle:

- The **`buildenv`** tool creates the **venv** if it doesn't exist yet
- The **{ref}`py.venv<py.venv>`** task maintains it up to date by adding new requirements when project files are updated.

**`nmk`** projects or plugins can extend the following config items to declare Python modules dependencies to be installed in the **venv**:

- **{ref}`venvPkgDeps<venvPkgDeps>`**: list of Python modules names to be installed.
  <br>Example:

  ```yaml
  venvPkgDeps:
    - numpy
  ```

- **{ref}`venvArchiveDeps<venvArchiveDeps>`**: list of local Python module archives installed.
  <br>Example:

  ```yaml
  venvArchiveDeps:
    - /some/local/path/to/my-module.wheel
    - /some/other/module.tar.gz
  ```

- **{ref}`venvFileDeps<venvFileDeps>`**: list of requirements files to be merged in the generated requirements file.
  <br>Example:
  ```yaml
  venvFileDeps:
    - ${PROJECTDIR}/test-requirements.txt
  ```

### System dependencies

The **`nmk-base`** plugin provides the **{ref}`sys.deps<sys.deps>`** task, which verifies system dependencies before running the full **`nmk`** build.

These dependencies are declared through the **{ref}`systemDeps<systemDeps>`** configuration item.

<br>Example:

```yaml
systemDeps:
  git:
    apt: ["git"]
    url: https://git-scm.com/downloads
```

---

## Project information

**`nmk`** projects can override to the following items to give information about the project:

- **{ref}`projectName<projectName>`**: string giving the name of the project
  <br>Example:

  ```yaml
  projectName: MyAwesomeProject
  ```

- **{ref}`projectAuthor<projectAuthor>`**: string giving the author of the project
  <br>Example:

  ```yaml
  projectAuthor: The project team name
  ```

- **{ref}`projectDescription<projectDescription>`**: string giving a one line description of the project
  <br>Example:

  ```yaml
  projectDescription: Some descriptive one-line statement about the project
  ```

- some URLs about the project:
  <br>Example:
  ```yaml
  projectRepository: https://github.com/user/project
  projectHomePage: https://myproject.org
  projectDocumentation: https://myproject.rtfd.io
  projectIssuesTracker: https://github.com/user/project/issues
  ```

---

## Project license

**`nmk`** projects can override to the following items to configure license:

- **{ref}`projectLicense<projectLicense>`**: string giving the project license ID
  <br>Example:

  ```yaml
  projectLicense: MIT
  ```

- **{ref}`projectLicenseTemplate<projectLicenseTemplate>`**: path to a shared license template file
  <br>Example:

  ```yaml
  projectLicenseTemplate: ${BASEDIR}/templates/LICENSE
  ```

---

## Plugin information

**`nmk`** plugins can contribute to the following items to give version/doc information:

- **{ref}`nmkPluginsVersions<nmkPluginsVersions>`**: object giving the plugin version.
  <br>Example:

  ```yaml
  nmkPluginsVersions:
    my-plugin-name: 1.0.0
  ```

- **{ref}`nmkPluginsDocs<nmkPluginsDocs>`**: object giving the URL to the plugin documentation.
  <br>Example:
  ```yaml
  nmkPluginsDocs:
    my-plugin-name: https://someurl/to/my/doc
  ```

---

## Git ignored files

**`nmk`** projects or plugins that want to ignore some specific files/folders can contribute to the following items:

- **{ref}`gitIgnoredFiles<gitIgnoredFiles>`**: list of files to be ignored by git.
  <br>Example:
  ```yaml
  gitIgnoredFiles:
    - some-generated-folder/
    - some-generated-files.*
  ```

---

## Line endings handling

**`nmk`** projects or plugins that want to identify some file types for which the line endings must be kept can contribute to the following items:

- **{ref}`linuxLineEndings<linuxLineEndings>`**: list of file extensions which must be kept with Linux line endings.
  <br>Example:
  ```yaml
  linuxLineEndings:
    - .csh
  ```
- **{ref}`windowsLineEndings<windowsLineEndings>`**: list of file extensions which must be kept with Windows line endings.
  <br>Example:
  ```yaml
  windowsLineEndings:
    - .ps
  ```

---

## Dirty check enablement

By default, the **{ref}`git.dirty<git.dirty>`** task is enabled only in CI. **`nmk`** projects or plugins may override the **{ref}`gitEnableDirtyCheck<gitEnableDirtyCheck>`** item to implement a logic able to toggle this check in other conditions.

<br>Example:

```yaml
gitEnableDirtyCheck:
  __resolver__: path.to.my.resolver
```

---

## Download tasks

By default, tasks using the {py:class}`nmk_base.common.DownloadBuilder` builder are based on **`request.get`** function.
**`nmk`** projects or plugins may override the **{ref}`requestFunction<requestFunction>`** item to specify an alternative function to do the same.
It can be convenient for credentials injection, proxy handling or URL re-writing, for example.

<br>Example:

```yaml
requestFunction: mymodule.my_get_override
```

---

## Java runtime

If any **`nmk`** project aims to use a custom **java** runtime instead of the system one, it may override the **{ref}`javaRuntimeCustomPath<javaRuntimeCustomPath>`** to define this path.

<br>Example:

```yaml
javaRuntimeCustomPath: /tmp/custom/java
```

---

## Lockfiles

Additional lockfiles (to be handled the same way than {ref}`${backendLockfiles}<backendLockfiles>`) can be contributed to the {ref}`${extraLockfiles}<extraLockfiles>` item.

<br>Example:

```yaml
extraLockfiles:
  - ${PROJECTDIR}/cargo.lock
```

Alternatively, lockfiles handling can be disabled by setting {ref}`${ignoreLockfiles}<ignoreLockfiles>` to `false`.

<br>Example:

```yaml
ignoreLockfiles: false
```
