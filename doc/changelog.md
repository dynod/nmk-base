# 📝 Changelog

Here are listed all the meaningfull changes done on **`nmk-base`** since version 1

```{note}
Only interface and important behavior changes are listed here.

The fully detailed changelog is also available on [Github](https://github.com/dynod/nmk-base/releases)
```

## Release 2.3

### Config updates

- Added git remote related items:
  - {ref}`${gitRemoteName}<gitRemoteName>`: name of git remote to work with for remote URL based processing
  - {ref}`${gitRemoteUrl}<gitRemoteUrl>`: parsed git remote URL
  - {ref}`${gitProjectName}<gitProjectName>`: parsed project name from remote URL
  - {ref}`${gitFallbackProjectName}<gitFallbackProjectName>`: fallback name when ne remote URL
- Added git commits related items:
  - {ref}`${gitFirstCommitHash}<gitFirstCommitHash>` / {ref}`${gitLastCommitHash}<gitLastCommitHash>`: to get first/last commit hash
  - {ref}`${gitFirstCommitDateTime}<gitFirstCommitDateTime>` / {ref}`${gitLastCommitDateTime}<gitLastCommitDateTime>`: to get first/last commit date + time ([RFC 3339](https://www.rfc-editor.org/info/rfc3339/) format)
- Added current time related items:
  - {ref}`${currentDateTime}<currentDateTime>`: current date + time ([RFC 3339](https://www.rfc-editor.org/info/rfc3339/) format)
  - {ref}`${currentDate}<currentDate>`: current date
  - {ref}`${currentTime}<currentTime>`: current time
  - {ref}`${currentYear}<currentYear>`: current year
- {ref}`${projectName}<projectName>` default value is now {ref}`${gitProjectName}<gitProjectName>`

---

## Release 2.2

### Config updates

- Added items for common project metadata:
  - {ref}`${projectDescription}<projectDescription>`: one line project description
  - {ref}`${projectReadme}<projectReadme>`: path to project README file
  - {ref}`${projectRepository}<projectRepository>`: URL to project source code repository
  - {ref}`${projectHomePage}<projectHomePage>`: URL to project home page
  - {ref}`${projectDocumentation}<projectDocumentation>`: URL to project online documentation
  - {ref}`${projectIssuesTracker}<projectIssuesTracker>`: URL to project issues tracker
- Added items for common project license handling:
  - {ref}`${projectLicense}<projectLicense>`: project license identifier
  - {ref}`${projectLicenseIsStandard}<projectLicenseIsStandard>`: checks if license identifier is a standard or custom one
  - {ref}`${projectLicenseFile}<projectLicenseFile>`: path to project license file
  - {ref}`${projectLicenseTemplate}<projectLicenseTemplate>`: path to project license template file

### Task updates

- Added **{ref}`license<license>`** task to generate license file from template
- Enable **{ref}`git.ignore<git.ignore>`** task only if {ref}`${gitIgnoreTemplate}<gitIgnoreTemplate>` item is set
- Enable **{ref}`git.attributes<git.attributes>`** task only if {ref}`${gitAttributesTemplate}<gitAttributesTemplate>` item is set

---

## Release 2.1

### Config updates

- Added {ref}`${backendWrapper}<backendWrapper>`: current **`buildenv`** environment backend command wrapper

### API updates

- Added {py:func}`nmk_base.common.get_line_endings` function, allowing to get configured line endings for a given file
- Added {py:func}`nmk_base.common.TemplateBuilder.read_content` method, to parse a given file content, with expected line endings
- Added {py:func}`nmk_base.common.TemplateBuilder.set_update_info` method, to update output item according to if a given file content changed or not<br>(factorized implementation for {py:class}`~nmk_base.common.TemplateBuilder` and {py:class}`~nmk_base.common.TomlFileBuilder`)
- Added `file_updated_info` to {py:func}`nmk_base.common.TomlFileBuilder.build` method, allowing to set a config item to `true` only if generated content changed

### Tasks updates

- {ref}`${py.venv}<py.venv>` now systematically skips venv update if {ref}`${venvRequirementsUpdated}<venvRequirementsUpdated>` value is `false`, allowing faster builds when venv requirements actually didn't changed.

---

## Release 2.0

### Supported python versions

- Added support for <font color="green">Python 3.15</font>

### Breaking changes

- Removed support for <font color="red">Python 3.10</font>
- Removed support for legacy buildenv (version < 2):
  - init extension
  - loading scripts generation
  - folder addition to git ignored files
- Consequently:
  - <font color="red">buildenvRefresh</font> and <font color="red">buildenvFolder</font> items have been removed
  - <font color="red">buildenv</font> task has been removed

### Config updates

- Added {ref}`${backendName}<backendName>`: name of current **`buildenv`** environment backend
- Added {ref}`${backendLockfiles}<backendLockfiles>`: lockfile path for current **`buildenv`** environment backend, if any
- Added {ref}`${ignoreLockfiles}<ignoreLockfiles>`: boolean flag to ignore lockfiles in source control
- Added {ref}`${extraLockfiles}<extraLockfiles>`: extra lockfiles paths from other plugins
- Added {ref}`${cleanedLockfiles}<cleanedLockfiles>`: lockfiles paths to be cleaned/ignored

### Tasks updates

- Added {ref}`${clean.lockfiles}<clean.lockfiles>`: used to clean {ref}`${cleanedLockfiles}<cleanedLockfiles>` file, if set.

### Deprecated items

Following config items are deprecated and will be removed from a future version:

- <font color="red">backendLegacy</font>: always set to `false` (legacy buildenv backend is not supported)

---

## Release 1.5

- Add new build sub-tasks, to help other plugins hooking in the build phase at the right place:
  - {ref}`build.codegen<build.codegen>`
  - {ref}`build.preprocess<build.preprocess>`
  - {ref}`build.compile<build.compile>`
  - {ref}`build.doc<build.doc>`

---

## Release 1.4

- Change documentation theme
- Add preliminary support for buildenv 2 install templates

---

## Release 1.3

- Config items update:
  - added {ref}`${requestFunction}<requestFunction>`: name of request function used for download tasks
  - added {ref}`${javaRuntime}<javaRuntime>` and {ref}`${javaRuntimeCustomPath}<javaRuntimeCustomPath>`: used to resolve **java** command
- API update:
  - updated {py:class}`nmk_base.resolvers.FilesResolver` to make it a "ready to use" resolver, with parameters
  - moved {py:class}`nmk_base.resolvers.MultiChoiceResolver` (and sub-classes) from `nmk_base.common` module, for more consistency
  - added {py:class}`nmk_base.common.DownloadBuilder` builder to handle download tasks (with progress bar + extraction option)
  - added {py:class}`nmk_base.resolvers.CommandResolver` resolver, to resolve a given command from a provided custom path or from system path

---

## Release 1.2

- Config items changes:
  - Update {ref}`${venvName}<venvName>`: make it dynamic WRT. current environment backend.
  - Add {ref}`${venvRoot}<venvRoot>`: get the venv root folder.
  - Add {ref}`${venvUpdateInput}<venvUpdateInput>`: overridable input file for {ref}`py.venv<py.venv>` task.
  - Add {ref}`${backendUseRequirements}<backendUseRequirements>`: state if the environment backend uses a requirements file.
  - Add {ref}`${backendLegacy}<backendLegacy>`: state if the environment backend implementation is a legacy one.
  - Add `${buildenvFolder}`: legacy buildenv folder.
  - Update {ref}`${buildenvRefresh}<buildenvRefresh>`: disable buildenv loading scripts generation for buildenv version >= 2.
- {ref}`py.venv<py.venv>` and {ref}`py.req<py.req>` tasks inputs/outputs + behavior update to adapt to different environment backends.
- API update: added {py:class}`nmk_base.common.MultiChoiceResolver` (+ subclasses) resolvers for factorized config item multi-choice resolution.

---

## Release 1.1

- Add {ref}`${isLocalBuild}<isLocalBuild>` and {ref}`${isCIBuild}<isCIBuild>` config items to detect build context

---

## Release 1.0.1

- {ref}`${venvPkgDeps}<venvPkgDeps>` default value changed to **[${PACKAGESREFS}](https://nmk.readthedocs.io/en/stable/file.html#built-in-config-items)**
