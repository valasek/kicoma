#!/usr/bin/env bash
# Build, push and deploy each destination (config/deploy.<name>.yml).
#   ./deploy-all.sh
set -euo pipefail
cd "$(dirname "$0")"

destinations=()
for file in config/deploy.*.yml; do
  name="${file#config/deploy.}"
  destinations+=("${name%.yml}")
done
if [[ ${#destinations[@]} -eq 0 ]]; then
  echo "No destinations found in config/deploy.*.yml" >&2
  exit 1
fi

# Check every destination before deploying the first one. Kamal can otherwise
# continue with empty values after a failed command substitution in secrets.*.
required=(config/resend_api.key)
for destination in "${destinations[@]}"; do
  required+=("config/secrets/$destination/django_secret.key"
             "config/secrets/$destination/django_admin_url.key")
done
missing=0
for file in "${required[@]}"; do
  if [[ ! -f "$file" || ! -r "$file" ]] || ! grep -q '[^[:space:]]' "$file"; then
    echo "Missing, unreadable or empty deployment secret: $file" >&2
    missing=1
  fi
done
if (( missing )); then
  echo "Restore the original secrets before deploying. No deployments started." >&2
  exit 1
fi

echo "Destinations: ${destinations[*]}"
for destination in "${destinations[@]}"; do
  echo "=== Deploying $destination ==="
  kamal deploy -d "$destination"
done
