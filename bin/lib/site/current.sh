#!/usr/bin/env bash
# current.sh REPOSITORY SHA [STARTED [live]]: may the build of SHA, a commit
# of main, whose run started at STARTED (UTC, YYYY-MM-DDTHH:MM:SSZ), go live?
# Prints deployed=true or deployed=false, for $GITHUB_OUTPUT. With `live`
# only the first question below is asked, and the answer is also the exit
# status (the deploy asks it again in its turn).
#
# deploy-pages records the commit of the event (github.sha), which may not be
# the one built (a run by hand builds the head of main). So a run does
# not deploy over a newer site: when main has moved on and the newer commits
# change what the site is built from (SITE_PATHS: the paths of push of
# cd.urls.yml; both names of a renamed file), a later run builds them (a push
# starts one), and this older build would roll the site
# back. Newer commits outside those paths start no run and change nothing of
# the site: this build may go live. First, though: a site that went live
# after this run started may be newer (a later commit), and this build does not go over it. An
# API failure, or a main that is not ahead of SHA, exits 1.
set -euo pipefail
repository=${1:?repository} sha=${2:?commit} started=${3:-} only=${4:-}
SITE_PATHS='^(\.github/actions/|\.github/settings\.json$|\.github/workflows/cd\.urls\.yml$|bin/|catalog/|history/|hugs\.json$|modules/|ownership\.yml$|revoked/|Makefile$|Taskfile$)'
if [[ -n ${started} ]]; then
	while read -r id created; do
		[[ ${created} > ${started} ]] || break # newest first
		state=$(gh api "repos/${repository}/deployments/${id}/statuses?per_page=1" --jq '.[0].state // ""')
		if [[ ${state} == success ]]; then
			echo "::notice::A site went live at ${created}, after this build started at ${started}: it may be built from a newer commit; this build does not go over it." >&2
			echo 'deployed=false'
			[[ ${only} == live ]] && exit 1
			exit 0
		fi
	done < <(gh api "repos/${repository}/deployments?environment=github-pages&per_page=10" \
		--jq '.[] | "\(.id) \(.created_at)"')
fi
if [[ ${only} == live ]]; then
	echo 'deployed=true'
	exit 0
fi
main=$(gh api "repos/${repository}/commits/main" --jq .sha)
if [[ ${main} == "${sha}" ]]; then
	echo 'deployed=true'
	exit 0
fi
compare=$(gh api "repos/${repository}/compare/${sha}...${main}")
status=$(jq -r .status <<<"${compare}")
if [[ ${status} != ahead ]]; then
	echo "::error::main at ${main} is ${status} of ${sha}: refusing to deploy." >&2
	exit 1
fi
# the list stops at 300 files: so many count as a change of the site
files=$(jq -r '.files[] | .filename, (.previous_filename // empty)' <<<"${compare}")
if [[ $(wc -l <<<"${files}") -lt 300 ]] && ! grep -Eq "${SITE_PATHS}" <<<"${files}"; then
	echo "main is at ${main}; the commits since ${sha} change nothing the site is built from." >&2
	echo 'deployed=true'
else
	echo "::notice::main is at ${main} now, past ${sha}: the run of the newer commit deploys; this one does not." >&2
	echo 'deployed=false'
fi
