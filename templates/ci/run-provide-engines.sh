#!/usr/bin/env bash
# Fetches commandglows/<repository>/tool/provide-engines.sh and runs it.
# A private repository needs ENGINE_DEPLOY_KEY_<REPOSITORY> (the OpenSSH private
# key). Without that variable the script is still read over anonymous HTTPS.
set -euo pipefail
umask 077

repository="${1:?repository}"
target="${2:-.}"

if [[ ! "$repository" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
  echo "ERROR: invalid repository name: $repository" >&2
  exit 1
fi

if [[ ! -d "$target" ]]; then
  echo "ERROR: target directory does not exist: $target" >&2
  exit 1
fi

key_var="ENGINE_DEPLOY_KEY_$(printf '%s' "$repository" | tr '[:lower:]-' '[:upper:]_')"
key="${!key_var:-}"
key="${key//$'\r'/}"
host_key='github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl'

pinned_ref=""
refs_file="$target/engine-refs"
if [[ -f "$refs_file" ]]; then
  pinned_ref="$(awk -v repo="$repository" '$1 == repo { print $2 }' "$refs_file" | tr -d '\r')"
  if [[ -n "$pinned_ref" && ! "$pinned_ref" =~ ^[0-9a-f]{40}$ ]]; then
    echo "ERROR: invalid commit SHA in $refs_file for $repository" >&2
    exit 1
  fi
fi

prepare_gamification() {
  local package gkey ssh_config_q
  package="$target/package.json"
  gkey="${ENGINE_DEPLOY_KEY_GAMIFICATION:-}"
  gkey="${gkey//$'\r'/}"
  [[ -n "$gkey" && -f "$package" ]] || return 0
  grep -q 'dianedef/gamification' "$package" || return 0
  umask 077
  mkdir -p "${HOME}/.ssh"
  chmod 700 "${HOME}/.ssh"
  printf '%s\n' "$gkey" > "${HOME}/.ssh/gamification"
  chmod 600 "${HOME}/.ssh/gamification"
  touch "${HOME}/.ssh/known_hosts"
  chmod 600 "${HOME}/.ssh/known_hosts"
  grep -qxF "$host_key" "${HOME}/.ssh/known_hosts" 2>/dev/null || printf '%s\n' "$host_key" >> "${HOME}/.ssh/known_hosts"
  if ! grep -q 'Host github-gamification' "${HOME}/.ssh/config" 2>/dev/null; then
    cat >> "${HOME}/.ssh/config" <<EOF
Host github-gamification
  HostName github.com
  User git
  IdentityFile "${HOME}/.ssh/gamification"
  IdentitiesOnly yes
  StrictHostKeyChecking yes
  BatchMode yes
  UserKnownHostsFile "${HOME}/.ssh/known_hosts"
EOF
    chmod 600 "${HOME}/.ssh/config"
  fi
  # ssh resolves ~ from the account's passwd entry, not from $HOME: on Vercel they differ, so the
  # alias above was never read ("Could not resolve hostname github-gamification"). git reads
  # $HOME/.gitconfig, so every git ssh call of the following `pnpm install` uses this file.
  printf -v ssh_config_q '%q' "${HOME}/.ssh/config"
  git config --global core.sshCommand "ssh -F ${ssh_config_q}"
}

dir="$(mktemp -d)"
trap 'rm -rf "$dir"' EXIT

if [[ -z "$key" ]]; then
  fetch_ref="${pinned_ref:-main}"
  curl --proto '=https' --tlsv1.2 -fsSL \
    "https://raw.githubusercontent.com/commandglows/${repository}/${fetch_ref}/tool/provide-engines.sh" \
    -o "$dir/provide-engines.sh"
  if [[ ! -s "$dir/provide-engines.sh" ]]; then
    echo "ERROR: downloaded provide-engines.sh is empty" >&2
    exit 1
  fi
  bash "$dir/provide-engines.sh" "$target"
  prepare_gamification
  exit 0
fi

printf '%s\n' "$key" > "$dir/id"
chmod 600 "$dir/id"
printf '%s\n' "$host_key" > "$dir/known_hosts"
chmod 600 "$dir/known_hosts"
printf -v key_q '%q' "$dir/id"
printf -v known_hosts_q '%q' "$dir/known_hosts"
ssh_cmd="ssh -i ${key_q} -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=${known_hosts_q}"

if [[ -n "$pinned_ref" ]]; then
  GIT_SSH_COMMAND="$ssh_cmd" \
    git clone --quiet --no-checkout -- "git@github.com:commandglows/${repository}.git" "$dir/repo"
  git -C "$dir/repo" checkout --quiet --detach "$pinned_ref"
else
  GIT_SSH_COMMAND="$ssh_cmd" \
    git clone --quiet --depth 1 --single-branch --branch main -- "git@github.com:commandglows/${repository}.git" "$dir/repo"
fi

if [[ ! -f "$dir/repo/tool/provide-engines.sh" ]]; then
  echo "ERROR: missing tool/provide-engines.sh in commandglows/$repository" >&2
  exit 1
fi
bash "$dir/repo/tool/provide-engines.sh" "$target"
prepare_gamification
