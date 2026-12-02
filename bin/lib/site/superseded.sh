#!/usr/bin/env bash
# superseded.sh REPOSITORY DEPLOYED_AT: after a failed check of the live site,
# exit 0 with a notice when a github-pages deployment created after this
# run's own deploy (DEPLOYED_AT, UTC, YYYY-MM-DDTHH:MM:SSZ) has succeeded:
# the check saw that run's site, and that run verifies it. Else exit 1.
set -euo pipefail
repository=${1:?repository} deployed_at=${2:?time of the deploy}
while read -r id created; do
	[[ ${created} > ${deployed_at} ]] || break # newest first: none newer is left
	state=$(gh api "repos/${repository}/deployments/${id}/statuses?per_page=1" --jq '.[0].state // ""')
	if [[ ${state} == success ]]; then
		echo "::notice::A deployment of ${created} replaced this run's site while it was checked; its run verifies it."
		exit 0
	fi
done < <(gh api "repos/${repository}/deployments?environment=github-pages&per_page=10" \
	--jq '.[] | "\(.id) \(.created_at)"')
exit 1
