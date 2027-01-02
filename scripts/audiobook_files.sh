#!/usr/bin/env bash
# Download the published audiobook files: audiobook_files.sh <folder> <pattern>...
#
# GitHub takes 1,000 files in a release, so there are several: "audiobooks",
# the first one, full; "audiobooks-azure", the first one of the Azure voices;
# then one for each language and Azure voice (audiobooks-uk,
# audiobooks-azure-uk). Where two have a file, the newer release's wins. A
# download that fails is an error, or the books in it would be taken for not
# recorded.
#
# The files come from their public addresses: through the API each would be a
# request, of the 1,000 an hour a repository's workflows have.
set -euo pipefail
folder=$1
shift
mkdir -p "$folder"
all=$(gh api --paginate "repos/$GITHUB_REPOSITORY/releases?per_page=100" --jq \
  '.[] | select(.tag_name | test("^audiobooks(-|$)")) | .published_at as $at | .assets[] |
   select(.state == "uploaded") | "\($at) \(.name) \(.browser_download_url)"' | sort)
declare -A address=()
while read -r _at name url; do
  for pattern in "$@"; do
    # shellcheck disable=SC2053
    if [[ $name == $pattern ]]; then address[$name]=$url; fi
  done
done <<< "$all"
echo "${#address[@]} files"
for name in "${!address[@]}"; do
  printf '%s\0%s\0' "$folder/$name" "${address[$name]}"
done | xargs -0 -r -n 2 -P 12 curl -sSfL --retry "${RETRIES:-6}" --retry-all-errors --connect-timeout 20 -o
