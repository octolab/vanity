// The schema of the records vanity-action writes into a catalog repository
// behind go.octolab.org, such as octolab/vanity.
//
//   #Card   cards/<name>/index.json: what the catalog shows about one module,
//           the common core of a hub record (version 1), shared by the
//           OctoLab hubs, and the fields of the channel. Two profiles:
//           "published", written by `publish` in the module's release
//           workflow, and "derived", written once by the initial fill of the
//           catalog (`describe`, run locally) for a module without a
//           published card.
//   #Entry  modules/<module path>.json: the entry of a module, schema 1, as
//           vanity-action v0.1.0 released it. It does not change; the
//           card does not replace it, it stands next to it.
//   #History history/<name>/<tag>.json: one version of a module in the
//           catalog, written by publish with the card, by the
//           publication of an older tag alone, and by the initial fill.
//   files   the whole catalog at once: every entry, card and version file,
//           by path, and what holds across them.
//
// One card or one entry:
//
//   cue vet -c -d '#Card'    schema/vanity.cue cards/<name>/index.json
//   cue vet -c -d '#Entry'   schema/vanity.cue modules/<module path>.json
//   cue vet -c -d '#History' schema/vanity.cue history/<name>/<tag>.json
//
// The whole catalog, from its root, in one command:
//
//   cue vet -c schema/vanity.cue --with-context -l '"files"' -l filename \
//     $(git ls-files 'modules/*.json' 'cards/*/index.json' 'history/*.json')
//
// The core is defined here, in this file: nothing is imported from the
// other channels or from the specification. Its names, types and rules
// are the hubs' shared rules, whose cases are in tests/spec/; the types #URL, #Line and #Emoji are
// those of the published contract of octomation/changelog-action.
//
// What CUE cannot see is checked by the action's code, not here: the bytes
// (canonical JSON, ASCII), that thumb.png lies next to a card exactly when
// thumb says so, the admission of PUB_VANITY, and the warnings about
// what the project provides. The catalog is one domain: go.octolab.org is a constant of this
// schema and of the action.
package vanity

import (
	"list"
	"regexp"
	"strconv"
	"strings"
	"struct"
	"time"
)

// --- the card --------------------------------------------------------------------

#Card: {
	// The number of the card schema. The card was never released, so the
	// number starts at 1; an entry is told apart by its path and its keys.
	schema!:  1
	profile!: #Profile

	// Identity and release.
	repository_id!: int & >0
	// The current name of the repository; a rename reaches the card when the
	// module publishes again.
	repository!: #Repository
	// The release tag: the version of the module's entry, a stable vX.Y.Z.
	// Null only in a derived card of a module without a version (a seed).
	tag!: #Tag | null
	// The commit the tag points to, after dereferencing.
	sha!: #SHA | null
	// When GitHub published the release of the tag, in UTC to the second.
	published_at!: #Time | null
	// What is new, from the name of the release, without a closing period.
	slogan!: #Slogan | null
	links!: {
		// The release on GitHub.
		release!: #URL | null
	}
	// The action and its version, in both profiles:
	// "octomation/vanity-action@v0.2.0".
	publisher!: =~"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+@v\\d+\\.\\d+\\.\\d+$"

	project!: #Project

	// The picture of the module, thumb.png next to the card, or none.
	// vanity carries no icon.
	thumb!: "thumb.png" | null

	// The fields of the channel.
	// The module path, the key of its entry modules/<module>.json.
	module!: #Module
	// The packages main of the module at the tag that a user installs: the
	// module root and cmd/<name>, full paths, sorted and unique, for
	// go install <package>@<tag> of the card's link. A package main elsewhere (internal/,
	// a generator, a smoke test) is a tool of the module's own development.
	// Empty when there is none.
	main_packages!: #MainPackages & [...=~"^\(regexp.QuoteMeta(module))(/cmd/[A-Za-z0-9~+-][A-Za-z0-9._~+-]*)?$"]
	// The packages of the module at the tag, full import paths, sorted and
	// unique, the module root first: the packages of its entry, which the
	// catalog holds the card to when both are of one version. A page lists
	// them as they are.
	packages!: #Packages & [module, ...=~"^\(regexp.QuoteMeta(module))/"]
	// The card's own link, by the catalog's rule of addresses: what link
	// prints for the neighbours, the same url and commands. The tag is the
	// card's, latest for a module without a version.
	link!: #CardLink & {
		url!: "https://\(module)/"
		install!: (#InstallOf & {"module": module, "main": main_packages, at: [if tag != null {tag}, "latest"][0]}).install
	}

	// What the neighbours told when the card was written: the
	// links publish took from its input links, cut to the declared fields.
	// Absent when there was none; a card without it is valid.
	neighbors?: #Neighbors

	// The three states of the release fields: a tag with a
	// release, a tag without a release, no version.
	if tag == null {
		sha!:          null
		published_at!: null
		slogan!:       null
		links!: release!: null
	}
	if tag != null {
		sha!: string
		if published_at == null {
			slogan!: null
			links!: release!: null
		}
		if published_at != null {
			links!: release!: "https://github.com/\(repository)/releases/tag/\(tag)"
		}

		// Go's major version rule: v0 and v1 on a path without a suffix,
		// vN (N >= 2) on a path ending in /vN.
		if regexp.Match("^v[01]\\.", tag) {
			module!: !~"/v[0-9]+$"
		}
		if !regexp.Match("^v[01]\\.", tag) {
			module!: =~"/v\(regexp.FindSubmatch("^v([0-9]+)\\.", tag)[1])$"
		}
	}

	// A published card is about a tag: tag and sha are never null. A tag
	// without a GitHub release (a library tagged only)
	// leaves published_at, links.release and slogan null; publishing the
	// tag again fills them once a release appears.
	if profile == "published" {
		tag!: string
		sha!: string
	}
}

#Profile: "published" | "derived"

// The card of the project.
#Project: {
	// The name in the catalog: the entry's name, the prefix of its catalog
	// tags, the key of PUB_VANITY and the directory of the card.
	name!: #Name
	// The name for people, from the first level-one heading of README.md.
	title!: #Line | null
	// What it is, from the description of the repository.
	about!: #Line | null
	// The first paragraph of prose of README.md.
	description!: (#Line & strings.MaxRunes(400)) | null
	// One emoji, from the description of the repository.
	emoji!: #Emoji | null
	// The homepage of the repository, when it is a plain https URL.
	url!: #URL | null
	// The axes, from the topics kind--…, theme--…, family--…, status--… and
	// the template flag. Values are open: one outside the
	// dictionaries below is carried as it is. Null when undeclared or
	// declared with an error; status is null only on an error, undeclared it
	// is active.
	kind!:   #Value | null
	theme!:  #Value | null
	family!: #Value | null
	status!: (#Value & !="archived") | null
	// The flags of the repository.
	archived!: bool
	fork!:     bool
	// The parent of a fork, owner/name.
	upstream!: #Repository | null
	// The SPDX id GitHub found; never NOASSERTION.
	license!: (#Line & !="NOASSERTION") | null

	if !fork {
		upstream!: null
	}
}

// The value of an axis: open, lowercase words joined by single
// hyphens. The dictionaries in use are information, not a rule:
//   kind    cli app action service library research catalog template site
//   theme   agents dev-workflow knowledge productivity go-toolkit platform
//   family  octolab tact sparkle hugs lifeos
//   status  active experimental legacy (archived is the Archived flag)
#Value: =~"^[a-z0-9]+(-[a-z0-9]+)*$"

// The packages main a user installs, full paths, sorted and unique.
#MainPackages: [...#Package & !~"/cmd/(testdata|vendor)$"] & list.UniqueItems() & list.IsSorted(list.Ascending)

// The packages of a module, full paths, sorted and unique, at most as many
// as an entry lists.
#Packages: [#Package, ...#Package] & list.UniqueItems() & list.IsSorted(list.Ascending) & list.MaxItems(5000)

// --- the link of a card and the commands of a version -------------------

// The link of a card, the shape every hub shares: url, the page of the
// module in the catalog, and install, the ways to install it, each a whole
// command line. #Card and #History hold each command to its one form:
//
//   url      https://<module path>/
//   install  go install <package>@<tag>    each package main, in order
//            go get <module>@<tag>         a module without one
#CardLink: {
	url!:     #URL
	install!: #Commands
}

// #InstallOf is the commands that install module at at (a tag, or latest
// for a card without a version) from its packages main: go install of each,
// in their order, or go get of the module when there is none. Every value
// it is made of is held to its form first, so a reader of this schema alone
// may show a command as it is.
#InstallOf: {
	module: #Module
	main: #MainPackages
	at:   #Tag | "latest"
	if len(main) == 0 {
		install: [{id!: "go-get", command!: "go get \(module)@\(at)"}]
	}
	if len(main) > 0 {
		install: [for p in main {id!: "go-install", command!: "go install \(p)@\(at)"}]
	}
}

// --- the neighbours -------------------------------------------

// The neighbours the vanity catalog shows and the fields it takes from each.
// Keys in this order when present; at least one.
#Neighbors: {
	brew?: {
		url!:     #LinkURL
		install?: #Commands
		// The commands of an installed package by their role: upgrade and
		// remove, start and stop of a service.
		life?: [#Life, ...#Life]
		service?: bool
	}
	changelog?: {
		// The release note of this tag.
		url!:    #LinkURL
		slogan?: #Slogan
	}
	install?: {
		url!:     #LinkURL
		install?: #Commands
		since?:   #Tag
	}
	skills?: {
		url!:    #LinkURL
		skills?: [#Value, ...#Value] & list.UniqueItems()
	}
} & struct.MinFields(1)

// The commands of a link: the first is the main one; ids of the open list
// the action knows.
#Commands: [#Command, ...#Command]
#Command: {
	id!:      "brew" | "curl" | "wget" | "go-install" | "go-get" | "claude" | "codex" | "skills" | "binary"
	command!: #Line & strings.MaxRunes(512)
}
#Life: {
	role!:    "upgrade" | "remove" | "start" | "stop"
	command!: #Line & strings.MaxRunes(512)
}

// The address of a neighbour's link: at most 2048 characters.
#LinkURL: #URL & strings.MaxRunes(2048)

// --- the mark of a revoked module --------------------------------------

#Revoked: {
	schema!: 1
	// The name of the entry and its module.
	name!:          #Name
	module!:        #Module
	repository_id!: int & >0
	// Why, one line: the audit is the commit and this mark.
	reason!:     #Line
	revoked_at!: #Time
}

// --- the version file ---------------------------------------------------

#History: {
	// The number of the schema of a version file of the vanity channel.
	schema!:  1
	profile!: #Profile
	// Whose release; equal to the card.
	repository_id!: int & >0
	tag!:           #Tag
	sha!:           #SHA
	published_at!:  #Time | null
	// When the version appeared in this catalog; absent when unknown.
	listed_at?: #Time
	slogan!:    #Slogan | null
	links!: {
		release!: #URL | null
	}
	// The release note of the publication, the changelog link it was given.
	notes?: {
		url!:    #URL
		slogan?: #Slogan
	}
	publisher!:     =~"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+@v\\d+\\.\\d+\\.\\d+$"
	module!:        #Module
	main_packages!: #MainPackages & [...=~"^\(regexp.QuoteMeta(module))(/cmd/[A-Za-z0-9~+-][A-Za-z0-9._~+-]*)?$"]
	// The commands that install exactly this version, in the form of the
	// card's link.
	install!: (#InstallOf & {"module": module, "main": main_packages, at: tag}).install

	if published_at == null {
		slogan!: null
		links!: release!: null
	}
	if regexp.Match("^v[01]\\.", tag) {
		module!: !~"/v[0-9]+$"
	}
	if !regexp.Match("^v[01]\\.", tag) {
		module!: =~"/v\(regexp.FindSubmatch("^v([0-9]+)\\.", tag)[1])$"
	}
}

// --- the entry, schema 1 (released by v0.1.0, unchanged) ---------------------------

#Entry: {
	schema!: 1
	name!:   #Name
	module!: #Module & !~"\\.\\." & !~"/v(0|1|0[0-9]*|[0-9]*\\.[0-9.]*)$"
	// The repository as it was named when the entry was written.
	repository!: =~"^https://github\\.com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+$" & !~"\\.git$"
	branch!:     =~"^[A-Za-z0-9._/-]+$" & !~"^[-/]" & !~"\\.\\."
	visibility!: "public" | "private" | "internal"
	scope!:      "all" | "root"
	// Paths inside the module, the root "" first, sorted and unique.
	packages!: ["", ...=~"^(/[A-Za-z0-9._~+-]+)+$" & !~"/(\\.|_|testdata/|testdata$|vendor/|vendor$)"]
	packages!: list.UniqueItems() & list.IsSorted(list.Ascending) & list.MaxItems(5000)
	topics!:   [...=~"^[a-z0-9][a-z0-9-]{0,49}$"] & list.UniqueItems() & list.IsSorted(list.Ascending) & list.MaxItems(20)
	version!:  #Tag | null
	commit!:   #SHA

	if scope == "root" {
		packages!: [""]
	}
	if version != null {
		if regexp.Match("^v[01]\\.", version) {
			module!: !~"/v[0-9]+$"
		}
		if !regexp.Match("^v[01]\\.", version) {
			module!: =~"/v\(regexp.FindSubmatch("^v([0-9]+)\\.", version)[1])$"
		}
	}
}

// --- the whole catalog -------------------------------------------------------------

// Every file of the catalog under its path, as cue vet --with-context
// -l '"files"' -l filename places it, an absolute path. A file is an entry
// or a card by the end of its path; then the whole suffix is matched against
// the record: modules/<module>.json against module, cards/<name>/index.json
// against project.name. So the catalog may lie in any directory, and a name
// may hold a segment cards.
files: [string]: _

// A file that is neither an entry, nor a card, nor a version file has no
// place among them.
files: [!~"^(.*/)?(modules/go\\.octolab\\.org(/[^/]+)*\\.json|cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json|history/[a-z0-9-]+(/[a-z0-9-]+)*/v[0-9]+\\.[0-9]+\\.[0-9]+\\.json|revoked/[a-z0-9-]+(/[a-z0-9-]+)*\\.json)$"]: "neither an entry modules/<module>.json, nor a card cards/<name>/index.json, nor a version file history/<name>/<tag>.json, nor a mark revoked/<name>.json"

files: [=~"^(.*/)?modules/go\\.octolab\\.org(/[^/]+)*\\.json$"]:  #Entry
files: [=~"^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$"]: #Card
files: [=~_history]:                                              #History
files: [=~_revokedPath]:                                          #Revoked

_revokedPath: "^(.*/)?revoked/([a-z0-9-]+(/[a-z0-9-]+)*)\\.json$"

// The path of a version file: history/<name>/<tag>.json; the groups are the
// name and the tag.
_history: "^(.*/)?history/([a-z0-9-]+(/[a-z0-9-]+)*)/(v[0-9]+\\.[0-9]+\\.[0-9]+)\\.json$"

_entries: {
	for p, e in files if regexp.Match("^(.*/)?modules/go\\.octolab\\.org(/[^/]+)*\\.json$", p) {
		// An entry lies at modules/<module>.json.
		"\(e.module)": e & {_at: p}
	}
}

for p, e in files if regexp.Match("^(.*/)?modules/go\\.octolab\\.org(/[^/]+)*\\.json$", p) {
	files: "\(p)": {
		_where: p & =~"(^|/)modules/\(regexp.QuoteMeta(e.module))\\.json$"
	}
}

for p, c in files if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p) {
	files: "\(p)": {
		// A card lies at cards/<name>/index.json.
		// The whole suffix is matched, so a name may hold a segment cards.
		_where: p & =~"(^|/)cards/\(regexp.QuoteMeta(c.project.name))/index\\.json$"
		// It stands next to the entry of its module and carries its name.
		_entry: _entries[c.module]
		project!: name!: _entry.name
		// A card is public: a module that is not public gets none.
		_public: _entry.visibility & "public"
	}
}

// The card is about the version of its entry. It may lag behind it: a
// publisher on an old pin writes a newer entry, and publishing the
// current version again rewrites the card; the action warns. What a lag cannot
// give is an error: a card of a version when the entry has none, a card
// newer than the entry, another commit for the same version. The conditions
// sit in the clauses of the comprehensions: cue v0.18 does not apply an if
// inside a struct that the same comprehension builds from it, nor a clause
// that compares a field of the entry with null; schema-cases test each rule.
for p, c in files
if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p)
let e = _entries[c.module]
if c.tag != null {
	files: "\(p)": _versioned: e.version & string
}

for p, c in files
if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p)
let e = _entries[c.module]
if e.version != null && c.tag != null && c.tag == e.version {
	files: "\(p)": sha!: e.commit
}

// A card of the version of its entry, or of no version beside an entry of
// none, lists the packages of that entry: the module and the paths of the
// entry under it, in the entry's order.
for p, c in files
if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p)
let e = _entries[c.module]
if (c.tag == null && e.version == null) || (e.version != null && c.tag != null && c.tag == e.version) {
	files: "\(p)": packages!: [for x in e.packages {"\(e.module)\(x)"}]
}

for p, c in files
if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p)
let e = _entries[c.module]
if e.version != null && c.tag != null && c.tag != e.version {
	files: "\(p)": _older: (#Older & {a: c.tag, b: e.version}).ok & true
}

// The cards by name, for the version files.
_byName: {
	for p, c in files if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p) {
		"\(c.project.name)": c
	}
}

// A version file lies next to the card of its name (a module that is not
// public has neither), names its tag in its path and is about the same
// repository. The file of the current version, the entry's, says what its
// card says about the release and the packages; a card that
// lags behind its entry binds no file: an older tag refreshes its own.
for p, h in files
if regexp.Match(_history, p)
let m = regexp.FindSubmatch(_history, p)
let c = _byName[m[2]] {
	files: "\(p)": {
		tag!:           m[4]
		repository_id!: c.repository_id
		_versioned:     c.tag & string
	}
}

for p, h in files
if regexp.Match(_history, p)
let c = _byName[regexp.FindSubmatch(_history, p)[2]]
let e = _entries[c.module]
if c.tag != null && h.tag == c.tag && c.tag == e.version {
	files: "\(p)": {
		profile!:      c.profile
		sha!:          c.sha
		published_at!: c.published_at
		slogan!:       c.slogan
		links!: release!: c.links.release
		publisher!:     c.publisher
		module!:        c.module
		main_packages!: c.main_packages
	}
}

// The newest version is the entry's: a card may lag behind it (a publisher
// on an old pin), and a version between the card's and the entry's still
// gets its file. So a version file is of the entry's version or older.
for p, h in files
if regexp.Match(_history, p)
let c = _byName[regexp.FindSubmatch(_history, p)[2]]
let e = _entries[c.module]
if e.version != null && h.tag != e.version {
	files: "\(p)": _older: (#Older & {a: h.tag, b: e.version}).ok & true
}

// A revoked module keeps its entry for the import path and has
// neither a card nor files of history: the mark names the entry by name and
// module, and no card carries its name.
_revoked: {
	for p, r in files if regexp.Match(_revokedPath, p) {
		"\(r.name)": p
	}
}
for p, r in files if regexp.Match(_revokedPath, p) {
	files: "\(p)": {
		_where:  p & =~"(^|/)revoked/\(regexp.QuoteMeta(r.name))\\.json$"
		_entry:  _entries[r.module]
		name!:   _entry.name
		_nocard: len([for c in _byName if c.project.name == r.name {c}]) & 0
	}
}

// One card per module: a copy at another path would pass every other rule.
_cards: {
	for p, c in files if regexp.Match("^(.*/)?cards/[a-z0-9-]+(/[a-z0-9-]+)*/index\\.json$", p) {
		"\(c.module)": p
	}
}

// Names are unique across entries.
_names: {
	for p, e in files if regexp.Match("^(.*/)?modules/go\\.octolab\\.org(/[^/]+)*\\.json$", p) {
		"\(e.name)": p
	}
}

// #Older tells whether the stable version a is older than b.
#Older: {
	a:  #Tag
	b:  #Tag
	_x: [for n in strings.Split(strings.TrimPrefix(a, "v"), ".") {strconv.Atoi(n)}]
	_y: [for n in strings.Split(strings.TrimPrefix(b, "v"), ".") {strconv.Atoi(n)}]
	ok: _x[0] < _y[0] || (_x[0] == _y[0] && (_x[1] < _y[1] || (_x[1] == _y[1] && _x[2] < _y[2])))
}

// --- types ---------------------------------------------------------------------------

// A Go module path in the one domain of the catalog.
#Module: =~"^go\\.octolab\\.org(/[a-z0-9]([a-z0-9._-]*[a-z0-9])?)*$"

// A full package path.
#Package: =~"^go\\.octolab\\.org(/[A-Za-z0-9._~+-]+)*$"

// Kebab-case segments joined by "/", at most 64 characters: indexit,
// ecosystem/tablo.
#Name: =~"^[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)*$" & strings.MaxRunes(64)

// A stable version: the catalog publishes stable releases only.
#Tag: =~"^v(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)$"

#SHA: =~"^[0-9a-f]{40}$"

// A repository, owner/name.
#Repository: =~"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$"

// A moment in UTC to the second.
#Time: time.Format(time.RFC3339) & =~"^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}Z$"

// One emoji: no ASCII, letters, digits, separators or controls, 1 to 8 code
// points.
#Emoji: string & strings.MinRunes(1) & strings.MaxRunes(8) & !~"[\\x00-\\x7f\\p{L}\\p{N}\\p{Z}\\p{Cc}]"

// What is new in a release: one line of at most 48 characters, without a
// closing period; an ellipsis stays.
#Slogan: #Line & strings.MaxRunes(48) & !~"(^|[^.])\\.$"

// An https URL with a host name and plain characters only: no quotes, angle
// brackets, backslashes, spaces, controls or user info.
#URL: =~"^https://[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:[0-9]+)?([/?#][A-Za-z0-9._~:/?#@!$&()*+,;=%-]*)?$"

// One line of text: trimmed, single spaces, no white space but
// U+0020 and no controls.
#Line: string & =~"^\\S" & =~"\\S$" & !~"\\s{2}" & !~"[\\p{Cc}\\x{0085}\\x{00A0}\\x{1680}\\x{2000}-\\x{200A}\\x{2028}\\x{2029}\\x{202F}\\x{205F}\\x{3000}]"
