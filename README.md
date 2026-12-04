# nicotine-batch-search

A [Nicotine+](https://nicotine-plus.org) plugin that adds `/batch`, which starts one
global Soulseek search per release in a checklist file. Each search opens a search
tab without switching to it, so the tabs can be reviewed afterwards and the matching
folders downloaded by hand. The plugin downloads nothing.

The checklist has one release per line, for example
`- [ ] Zach Phillips Feed a Pigeon, Breed a Rat 2022`. Unchecked items (`- [ ]`) and
plain non-empty lines are searched; checked items (`- [x]`) are skipped. The trailing
four-digit year is dropped from each search term by default, because a Soulseek search
matches only paths that contain every keyword and album folder names often omit the
year.

## Install

Nicotine+ identifies a plugin and its saved settings by the name of its folder, so the
folder must be named `batch_search` and keep that name across upgrades.

- From a release: download `batch_search-<version>.zip` from the latest release and
  extract it into `~/.local/share/nicotine/plugins/`, which creates
  `~/.local/share/nicotine/plugins/batch_search/`. On Windows the plugins folder is
  `%AppData%\Roaming\nicotine\plugins\`.
- With the bootstrap of [exbotanical/dotfiles](https://github.com/exbotanical/dotfiles):
  the `93-soulseek` module installs the plugin from the `master` branch of this
  repository. Run it with `ONLY=93-soulseek make bootstrap`.

Then open Preferences > Plugins, enable Batch Search, and choose the checklist file in
its settings. The settings also set the number of searches per run (default 20), the
seconds between searches (default 15), and whether to keep the trailing year.

To review the tabs by available upload slot, enable Free Slot under Preferences >
Searches > Search Result Filters, together with "Enable search result filters by
default" and any File Type filter such as `flac`. The plugin does not change these
filters.

## Use

Type the command in the message entry of a chat room or a private chat:

| Command        | Effect                                                                           |
| -------------- | -------------------------------------------------------------------------------- |
| `/batch`       | Searches the next releases that no earlier run searched, at the configured pace. |
| `/batch stop`  | Cancels the searches queued in the current run.                                  |
| `/batch reset` | Cancels the queued searches and forgets which releases were searched.            |

The plugin records each release it searches in its settings, which Nicotine+ saves in
its config file, so a later `/batch` continues where the previous run ended. The Log
pane shows one line per search.

## Development

```sh
uv sync --locked
uv run pre-commit install      # git hooks, once per clone
scripts/check.bash             # plugin version, lock, format, lint, types, tests
```

The tests replace pynicotine with the fakes in `tests/fakes/pynicotine`, which declare
the part of its API that the plugin uses, so they run without Nicotine+. The plugin
runs in the Python of Nicotine+ and imports only the standard library and pynicotine.

Before each commit, the hooks of `.pre-commit-config.yaml` end each text file with one
newline, remove trailing whitespace, and run `uv lock`, `ruff check --fix`,
`ruff format`, `tombi format` and `tombi lint` on TOML files, `yamllint` on YAML files,
and `mdformat` on Markdown files; a hook that changes a file stops the commit so that
the change can be staged. The commit-msg hook rejects a message that breaks the
Conventional Commits rules of `@commitlint/config-conventional`, which
`[tool.commitizen]` in `pyproject.toml` encodes. GitHub Actions runs
`scripts/check.bash` on each push to `master` and on each pull request against
`master`, and a second job runs every hook on every file. Each week, Dependabot opens
one pull request that updates the actions, the hook revisions, and the uv dependencies.

## Release

Nicotine+ has no plugin registry; plugins are published as GitHub repositories with
the topic `nicotine-plus-plugin`, and users install a release by extracting it into
the plugins folder.

1. Set the same version in `version` of `pyproject.toml` and `Version` of
   `batch_search/PLUGININFO`, run `scripts/check.bash`, and commit.
2. Tag the commit: `git tag v<version>`, then push the branch and the tag.
3. Run `scripts/release.bash`, which builds `dist/batch_search-<version>.zip` from the
   tag with the plugin folder and `LICENSE`.
4. Create the GitHub release for the tag and attach the zip:
   `gh release create v<version> dist/batch_search-<version>.zip`.
