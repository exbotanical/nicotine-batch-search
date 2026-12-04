#!/usr/bin/env bash
#desc           :Builds dist/batch_search-<version>.zip, the release asset that extracts to the plugin folder batch_search/.
#===============================================================================

set -euo pipefail

readonly PLUGIN=batch_search

die() {
  printf 'release.bash: %s\n' "$@" >&2
  exit 1
}

# Nicotine+ keys a plugin and its saved settings by the folder name, so the zip holds the
# plugin under batch_search/ with no version in the folder name.
main() {
  local root version tag archive
  root=$(CDPATH="" cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
  cd -- "$root"

  version=$(sed -n 's/^Version = "\(.*\)"$/\1/p' "$PLUGIN/PLUGININFO")
  [[ -n $version ]] || die "$PLUGIN/PLUGININFO has no Version"
  tag="v$version"
  [[ -z $(git status --porcelain) ]] || die 'the working tree has uncommitted changes'
  [[ $(git rev-parse HEAD) == $(git rev-parse --verify --quiet "$tag^{commit}") ]] ||
    die "HEAD is not the commit of tag $tag"

  archive="dist/$PLUGIN-$version.zip"
  mkdir -p dist
  # --add-file reads LICENSE from the working tree, which the checks above tie to the tag.
  git archive --format=zip --prefix="$PLUGIN/" --add-file=LICENSE --output="$archive" "$tag:$PLUGIN"
  printf '%s\n' "$archive"
}

main "$@"
