#!/usr/bin/env bash
#desc           :Runs every gate: the plugin version, lock file, format, lint, type check, and the unit tests with coverage.
#===============================================================================

set -euo pipefail

die() {
  printf 'check.bash: %s\n' "$@" >&2
  exit 1
}

# The release zip and the bootstrap of the dotfiles read the version from PLUGININFO.
check_plugin_version() {
  local project plugin
  project=$(sed -n 's/^version = "\(.*\)"$/\1/p' pyproject.toml)
  plugin=$(sed -n 's/^Version = "\(.*\)"$/\1/p' batch_search/PLUGININFO)
  [[ -n $project && $project == "$plugin" ]] ||
    die "batch_search/PLUGININFO Version ($plugin) must equal the pyproject.toml version ($project)"
}

main() {
  local root
  root=$(CDPATH="" cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
  cd -- "$root"
  check_plugin_version
  uv lock --check
  uv run --frozen ruff format --check .
  uv run --frozen ruff check .
  uv run --frozen basedpyright
  uv run --frozen pytest --cov --cov-report=term-missing
}

main "$@"
