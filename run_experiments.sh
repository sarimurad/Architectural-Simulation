#!/usr/bin/env bash
# Run the architectural-simulation experiments (report Chapter 7) and save
# every log under results/.
#
#   ./run_experiments.sh faithful        # current branch: GF(2) hash, 64 KB pages, 1 MB regions
#   ./run_experiments.sh page-granular   # older commits: modulo index, 4 KB pages
#   ./run_experiments.sh quick           # 512^3 sanity run + Prime+Probe idle control only
#   ./run_experiments.sh all             # faithful, then page-granular
#
# The script must sit next to the akita/ and mgpusim/ folders.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
RES="$ROOT/results"
mkdir -p "$RES/faithful" "$RES/page-granular"

# run <out-dir> <name> <command...>: log stdout+stderr, then show the >>> lines.
run() {
	local dir=$1 name=$2
	shift 2
	echo "### $name: $*"
	local start=$SECONDS
	"$@" >"$dir/$name.log" 2>&1 || echo "!!! $name exited with status $?"
	echo "time=$((SECONDS - start))s" >>"$dir/$name.log"
	grep -E '>>>|time=|panic' "$dir/$name.log" || true
}

build() {
	(cd "$1" && go build -o "$(basename "$1")" .)
}

quick() {
	local S="$ROOT/mgpusim/samples" O="$RES/faithful"
	build "$S/matrixmultiplication"
	build "$S/primeprobe"
	(cd "$S/matrixmultiplication" && run "$O" mm512 ./matrixmultiplication -timing -x=512 -y=512 -z=512)
	(cd "$S/primeprobe" && run "$O" pp_idle ./primeprobe -timing -idle -rounds=1 -out="$O/idle.csv")
}

faithful() {
	local S="$ROOT/mgpusim/samples" O="$RES/faithful"
	(cd "$ROOT/akita" && go test ./mem/vm/tlb/...)
	for d in matrixmultiplication twotenant primeprobe; do build "$S/$d"; done

	cd "$S/matrixmultiplication"
	run "$O" mm512 ./matrixmultiplication -timing -x=512 -y=512 -z=512

	cd "$S/twotenant"
	run "$O" tt_single ./twotenant -timing -single -x=2048 -y=1024 -z=1024
	run "$O" tt_two ./twotenant -timing -x=2048 -y=1024 -z=1024

	cd "$S/primeprobe"
	run "$O" pp_idle ./primeprobe -timing -idle -rounds=1 -out="$O/idle.csv"
	run "$O" pp_vic ./primeprobe -timing -rounds=1 -x=1024 -y=1024 -z=1024
	run "$O" pp_vic_big ./primeprobe -timing -rounds=1 -x=4096 -y=2048 -z=2048
	for R in 0 1 4 16 64; do
		run "$O" "rk_$R" ./primeprobe -timing -x=1024 -y=1024 -z=1024 -rekeys="$R"
	done
}

# The page-granular rows come from older commits. They are checked out as
# git worktrees in .pg/, so the main checkout is never touched.
page_granular() {
	local W="$ROOT/.pg" O="$RES/page-granular"
	mkdir -p "$W"
	[ -d "$W/akita" ] || git -C "$ROOT/akita" worktree add --detach "$W/akita" 908c5459
	[ -d "$W/mgpusim" ] || git -C "$ROOT/mgpusim" worktree add --detach "$W/mgpusim" cf4eb3f5
	local S="$W/mgpusim/samples"
	build "$S/matrixmultiplication"
	build "$S/twotenant"

	cd "$S/matrixmultiplication"
	for x in 1024 2048 4096; do
		run "$O" "cap_$x" ./matrixmultiplication -timing -x="$x" -y=1024 -z=1024
	done

	cd "$S/twotenant"
	run "$O" tt_single ./twotenant -timing -single -x=2048 -y=1024 -z=1024
	run "$O" tt_two ./twotenant -timing -x=2048 -y=1024 -z=1024
}

case "${1:-}" in
quick) quick ;;
faithful) faithful ;;
page-granular) page_granular ;;
all)
	faithful
	page_granular
	;;
*)
	echo "usage: $0 quick|faithful|page-granular|all" >&2
	exit 1
	;;
esac
