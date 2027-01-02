#!/usr/bin/env bash
# Publish one part of an audiobook: audiobook_publish.sh <release> <part>.mp3
#
# Used by .github/workflows/audiobooks.yml, which makes the releases. The
# .mp3.json goes last: a part is taken for made when that file is there.
set -euo pipefail
release=$1 mp3=$2

upload() {
  local try
  for try in 1 2 3 4; do
    gh release upload "$release" -R "$GITHUB_REPOSITORY" --clobber "$@" && return 0
    sleep $(( try * ${RETRY_SECONDS:-15} ))
  done
  echo "$mp3 could not be published in $release" >&2
  return 1
}

upload "$mp3" "${mp3%.mp3}.timing.json"
upload "$mp3.json"
