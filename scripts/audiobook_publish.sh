#!/usr/bin/env bash
# Publish one part of an audiobook: audiobook_publish.sh <release> <part>.mp3
#
# Used by .github/workflows/audiobooks.yml, which makes the releases. The
# .mp3.json goes last: a part is taken for made when that file is there.
#
# A repository's workflows share 1,000 API requests an hour, and a part takes
# four: with few left this waits for the next hour, leaving some for the other
# workflows. Whatever else is refused is tried again, later and later.
set -uo pipefail
release=$1 mp3=$2
name=${mp3##*/}
repo=repos/$GITHUB_REPOSITORY
second=${RETRY_SECONDS:-1}  # 0 in the tests
LEAVE=100

wait_for_room() {
  local left reset wait
  while read -r left reset < <(gh api rate_limit --jq '"\(.resources.core.remaining) \(.resources.core.reset)"') &&
        [ "$left" -lt $LEAVE ]; do
    wait=$(( reset - $(date +%s) ))
    if [ $wait -lt 0 ]; then wait=0; fi
    echo "$name: $left requests left, waiting for $wait s"
    sleep $(( (wait + 10) * second ))
  done
}

publish() {
  local info id file old
  info=$(gh api "$repo/releases/tags/$release" --jq '"release \(.id)", (.assets[] | "\(.name) \(.id)")') || return 1
  id=$(awk '$1 == "release" { print $2; exit }' <<< "$info")
  for file in "$name.json" "$name" "${name%.mp3}.timing.json"; do
    old=$(awk -v name="$file" '$1 == name { print $2 }' <<< "$info")
    if [ -n "$old" ]; then gh api -X DELETE "$repo/releases/assets/$old" || return 1; fi
  done
  for file in "$mp3" "${mp3%.mp3}.timing.json" "$mp3.json"; do
    gh api -X POST "https://uploads.github.com/$repo/releases/$id/assets?name=${file##*/}" \
      -H 'Content-Type: application/octet-stream' --input "$file" --silent ||
      gh release upload "$release" -R "$GITHUB_REPOSITORY" "$file" || return 1  # one request more
  done
}

for try in 1 2 3 4 5 6; do
  wait_for_room
  if publish; then exit 0; fi
  sleep $(( try * 60 * second ))
done
echo "$mp3 could not be published in $release" >&2
exit 1
