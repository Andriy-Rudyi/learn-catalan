#!/usr/bin/env bash
# Download the published audiobook files: audiobook_files.sh <folder> <pattern>...
#
# GitHub takes 1,000 files in a release, so there are several: "audiobooks",
# the first one, full; "audiobooks-azure", the first one of the Azure voices;
# then one for each language and Azure voice (audiobooks-uk,
# audiobooks-azure-uk). They are read from the oldest to the newest: where two
# have a part, the newer recording wins. A download that fails is an error,
# or the books in it would be taken for not recorded.
set -euo pipefail
folder=$1
shift
mkdir -p "$folder"
releases=$(gh release list -R "$GITHUB_REPOSITORY" -L 200 --json tagName,publishedAt \
  --jq '[.[] | select(.tagName | test("^audiobooks(-|$)"))] | sort_by(.publishedAt) | .[].tagName')
for release in $releases; do
  names=$(gh release view "$release" -R "$GITHUB_REPOSITORY" --json assets --jq '.assets[].name')
  for pattern in "$@"; do
    found=no
    while IFS= read -r name; do
      # shellcheck disable=SC2053
      if [[ $name == $pattern ]]; then found=yes; break; fi
    done <<< "$names"
    if [ "$found" = no ]; then continue; fi
    for try in 1 2 3; do
      if gh release download "$release" -R "$GITHUB_REPOSITORY" --pattern "$pattern" --dir "$folder" --clobber; then continue 2; fi
      sleep $(( try * ${RETRY_SECONDS:-15} ))
    done
    echo "$pattern of $release could not be downloaded" >&2
    exit 1
  done
done
