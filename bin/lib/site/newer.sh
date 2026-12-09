#!/usr/bin/env bash
# newer.sh REPOSITORY SHA: is the live site newer than the build of SHA, a
# commit of main? Exit 0 lets the deploy go on, exit 1 refuses it.
#
# The live site is the commit of the last successful github-pages deployment.
# A re-run of an old run's deploy job skips the checks, so a SHA behind the
# live commit is refused: it would roll the site back. A SHA that diverged
# from the live commit goes live only when it is the head of main now: then
# main was rewritten after the deploy (a reworded commit pushed with force),
# the live commit is in no history of main, and the head of main is the site
# main describes. A diverged SHA that is not the head of main is refused, and
# so is one whose comparison with the live commit fails (GitHub may prune a
# commit no branch holds). So after a rewrite, a push outside the paths of the
# site that lands before the run of the site deploys stops that deploy: run
# the delivery by hand then. Any other API failure fails the script.
set -euo pipefail
repository=${1:?repository} sha=${2:?commit}
# every page of deployments, newest first, into a file: an API failure
# fails here, where a process substitution would hide it
list=$(mktemp)
trap 'rm -f "${list}"' EXIT
gh api "repos/${repository}/deployments?environment=github-pages&per_page=100" --paginate \
	--jq '.[] | "\(.id) \(.sha)"' >"${list}"
live=
while read -r id commit; do
	state=$(gh api "repos/${repository}/deployments/${id}/statuses?per_page=1" --jq '.[0].state // ""')
	if [[ ${state} == success ]]; then live=${commit}; break; fi
done <"${list}"
if [[ -z ${live} ]]; then
	echo '::notice::No deployment yet: this is the first one.'
	exit 0
fi
if ! status=$(gh api "repos/${repository}/compare/${live}...${sha}" --jq .status); then
	echo "::warning::The live ${live} cannot be compared with ${sha}: it may be gone with a rewritten main."
	status=diverged
fi
case ${status} in
identical | ahead)
	echo "${sha} is ${status} of the live ${live}"
	;;
diverged)
	main=$(gh api "repos/${repository}/commits/main" --jq .sha)
	if [[ ${main} != "${sha}" ]]; then
		echo "::error::${sha} diverged from the live ${live} and is not the head of main (${main}): refusing to deploy it."
		exit 1
	fi
	echo "::warning::The live ${live} is in no history of main: main was rewritten after it was deployed. ${sha}, the head of main, replaces it."
	;;
behind)
	echo "::error::${sha} is behind the live ${live}: refusing to roll the site back."
	exit 1
	;;
*)
	echo "::error::${sha} is '${status}' of the live ${live}: refusing to deploy it."
	exit 1
	;;
esac
