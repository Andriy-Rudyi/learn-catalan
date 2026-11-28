#!/bin/bash
# Create the site's server in Oracle Cloud as soon as there is room for it.
#
# Run in Cloud Shell (the >_ icon at the top right of the Oracle console):
#
#   curl -fsSL https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev/deploy/oracle/cloudshell-launch.sh -o launch.sh
#   bash launch.sh check     # is there room right now? (creates nothing)
#   bash launch.sh           # try every 2 minutes until a server is created
#   bash launch.sh once      # one round only (exit 3: no room yet)
#   bash launch.sh for 50    # keep trying for 50 minutes (exit 3: no room yet)
#
# The GitHub workflow .github/workflows/oracle-capacity.yml runs "once"
# every 10 minutes with an API key (OCI_TENANCY and the CLI config set by
# the workflow, SSH_PUBLIC_KEY_FILE the public half of ORACLE_SSH_KEY).
#
# Needs the network made by the VCN wizard, named "langsite-vcn". It tries,
# in this order: Ampere 2 OCPU / 12 GB, Ampere 1 OCPU / 6 GB, the small AMD
# server (all Always Free). The new server runs deploy/oracle/setup.sh on
# its first boot. Its SSH key is made here, in ~/.ssh/langsite; at the end
# the script prints what goes into the GitHub secrets ORACLE_HOST and
# ORACLE_SSH_KEY. Cloud Shell closes after a while without activity: just
# run it again, it picks up where it was.
set -uo pipefail

T="${OCI_TENANCY:?Run this in Oracle Cloud Shell (or set OCI_TENANCY)}"
MODE="${1:-loop}"
LIMIT_MINUTES="${2:-0}"
STARTED=$(date +%s)
NAME=langsite
INIT='#!/bin/bash
curl -fsSL https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev/deploy/oracle/setup.sh | bash'

AD=$(oci iam availability-domain list --compartment-id "$T" --query 'data[0].name' --raw-output)
echo "Availability domain: $AD"

# Each try: shape, its settings, disk size (GB).
TRIES=(
  'VM.Standard.A1.Flex|{"ocpus":2,"memoryInGBs":12}|100'
  'VM.Standard.A1.Flex|{"ocpus":1,"memoryInGBs":6}|100'
  'VM.Standard.E2.1.Micro||50'
)

capacity() {  # shape, settings -> AVAILABLE / OUT_OF_HOST_CAPACITY / ...
  local item="{\"instanceShape\":\"$1\""
  [ -n "$2" ] && item="$item,\"instanceShapeConfig\":$2"
  item="$item}"
  oci compute compute-capacity-report create --compartment-id "$T" --availability-domain "$AD" \
    --shape-availabilities "[$item]" \
    --query 'data."shape-availabilities"[0]."availability-status"' --raw-output 2>/dev/null || echo UNKNOWN
}

# Ports 80 and 443 in the public subnet's security list (the VCN wizard
# only opens SSH).
open_web_ports() {
  local subnet="$1" list rules
  list=$(oci network subnet get --subnet-id "$subnet" --query 'data."security-list-ids"[0]' --raw-output)
  rules=$(oci network security-list get --security-list-id "$list" --query 'data."ingress-security-rules"')
  if printf '%s' "$rules" | python3 -c 'import json,sys; r=json.load(sys.stdin); sys.exit(0 if any((x.get("tcp-options") or {}).get("destination-port-range",{}).get("min")==443 for x in r) else 1)'; then
    return 0
  fi
  rules=$(printf '%s' "$rules" | python3 -c '
import json, sys
rules = json.load(sys.stdin)
for port in (80, 443):
    rules.append({"protocol": "6", "source": "0.0.0.0/0", "source-type": "CIDR_BLOCK", "is-stateless": False,
                  "tcp-options": {"destination-port-range": {"min": port, "max": port}}})
print(json.dumps(rules))')
  oci network security-list update --security-list-id "$list" --ingress-security-rules "$rules" --force >/dev/null &&
    echo "Opened ports 80 and 443 in the security list."
}

if [ "$MODE" = check ]; then
  for try in "${TRIES[@]}"; do
    IFS='|' read -r shape config _disk <<< "$try"
    echo "$shape ${config:-}: $(capacity "$shape" "$config")"
  done
  exit 0
fi

existing=$(oci compute instance list --compartment-id "$T" --display-name "$NAME" \
  --query 'data[?"lifecycle-state"!=`TERMINATED` && "lifecycle-state"!=`TERMINATING`] | [0].id' \
  --raw-output 2>/dev/null)
created=no
if [ -n "$existing" ] && [ "$existing" != null ]; then
  echo "A server named $NAME already exists."
  instance="$existing"
else
  vcn=$(oci network vcn list --compartment-id "$T" --display-name langsite-vcn --query 'data[0].id' --raw-output)
  if [ -z "$vcn" ] || [ "$vcn" = null ]; then
    echo "No network named langsite-vcn: create it with the VCN wizard first." >&2; exit 1
  fi
  subnet=$(oci network subnet list --compartment-id "$T" --vcn-id "$vcn" \
    --query 'data[?"prohibit-public-ip-on-vnic"==`false`] | [0].id' --raw-output)
  if [ -z "$subnet" ] || [ "$subnet" = null ]; then
    echo "langsite-vcn has no public subnet." >&2; exit 1
  fi

  pubkey="${SSH_PUBLIC_KEY_FILE:-$HOME/.ssh/langsite.pub}"
  if [ -z "${SSH_PUBLIC_KEY_FILE:-}" ]; then
    mkdir -p ~/.ssh
    # RSA: Cloud Shell runs in FIPS mode, which refuses ED25519 keys.
    [ -f ~/.ssh/langsite.pub ] || { rm -f ~/.ssh/langsite; ssh-keygen -t rsa -b 4096 -m PEM -N '' -C langsite -f ~/.ssh/langsite -q; }
  fi
  if [ ! -f "$pubkey" ]; then
    echo "No SSH public key at $pubkey." >&2; exit 1
  fi
  printf '%s\n' "$INIT" > ~/langsite-init.sh
  open_web_ports "$subnet"

  declare -A images=()  # the newest Ubuntu 24.04 image for each shape
  instance=""
  round=0
  while [ -z "$instance" ]; do
    round=$((round + 1))
    for try in "${TRIES[@]}"; do
      IFS='|' read -r shape config disk <<< "$try"
      if [ -z "${images[$shape]:-}" ]; then
        images[$shape]=$(oci compute image list --compartment-id "$T" --operating-system "Canonical Ubuntu" \
          --operating-system-version "24.04" --shape "$shape" --sort-by TIMECREATED --sort-order DESC \
          --query 'data[0].id' --raw-output)
      fi
      image="${images[$shape]}"
      args=(--compartment-id "$T" --availability-domain "$AD" --shape "$shape" --image-id "$image"
            --subnet-id "$subnet" --assign-public-ip true --display-name "$NAME"
            --ssh-authorized-keys-file "$pubkey" --user-data-file ~/langsite-init.sh
            --boot-volume-size-in-gbs "$disk" --query 'data.id' --raw-output)
      [ -n "$config" ] && args+=(--shape-config "$config")
      echo "$(date +%H:%M) round $round: $shape ${config:-}"
      if out=$(oci compute instance launch "${args[@]}" 2>&1); then
        instance="$out"
        created=yes
        echo "Created: $shape ${config:-}"
        break
      fi
      case "$out" in
        *"Out of host capacity"*|*"Out of capacity"*|*"TooManyRequests"*|*"InternalError"*) ;;
        *) echo "$out" | tail -5
           echo "Stopped: this is not a capacity problem; send this message to fix the script." >&2
           exit 1 ;;
      esac
    done
    if [ -z "$instance" ]; then
      [ "$MODE" = once ] && { echo "No room yet."; exit 3; }
      if [ "$MODE" = for ] && [ $(( $(date +%s) - STARTED )) -ge $(( LIMIT_MINUTES * 60 )) ]; then
        echo "No room yet after $LIMIT_MINUTES minutes."; exit 3
      fi
      sleep 120
    fi
  done
fi

echo "Waiting for the server to start..."
oci compute instance get --instance-id "$instance" --wait-for-state RUNNING >/dev/null 2>&1
ip=$(oci compute instance list-vnics --instance-id "$instance" --query 'data[0]."public-ip"' --raw-output)
if [ -n "${GITHUB_OUTPUT:-}" ]; then
  echo "ip=$ip" >> "$GITHUB_OUTPUT"
  echo "created=$created" >> "$GITHUB_OUTPUT"
  echo "Server running at $ip."
  exit 0
fi
cat <<DONE

The server is running. GitHub secrets (Settings -> Secrets and variables -> Actions):

  ORACLE_HOST     $ip
  ORACLE_SSH_KEY  the whole of the key printed by:  cat ~/.ssh/langsite

Ports 80 and 443 are open in langsite-vcn's security list. Also add
ORACLE_APP_ENV (the settings from Render). The first boot installs everything
in about 10 minutes.
DONE
