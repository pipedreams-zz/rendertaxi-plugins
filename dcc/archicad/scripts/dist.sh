#!/usr/bin/env bash
#
# Legt die Binärdateien für die Auslieferung nach `dist/`, je Archicad-Hauptversion
# ein Ordner (Muster: gisloader, dcc/archicad/dist/; zwei Versionen seit RTX-A-014):
#
#   dist/archicad<N>/macos/rendertaxi.bundle   auf diesem Mac mit scripts/build.sh <N>
#                                              gebaut, eingecheckt
#   dist/archicad<N>/win/rendertaxi.apx        aus dem letzten grünen Lauf von
#                                              .github/workflows/archicad-windows.yml;
#                                              nicht eingecheckt, nur für ein lokales
#                                              scripts/pack.sh (der Release baut sie selbst)
#
#   integrations/archicad/addon/scripts/dist.sh                 # alles, jede Version
#   integrations/archicad/addon/scripts/dist.sh macos [N]       # nur das Bundle (Vorgabe: jede Version)
#   integrations/archicad/addon/scripts/dist.sh win [N] [RUN]   # nur die .apx
#
# N ist eine Hauptversion aus `set (RTX_ARCHICAD_VERSIONS …)` in cmake/Addon.cmake.
# Das Windows-Artefakt `rendertaxi-archicad<N>-windows` holt `gh run download`; ohne
# Lauf-ID der letzte erfolgreiche Lauf auf `main`. `scripts/pack.sh` im öffentlichen
# Spiegel packt genau diesen Ordner.

WHAT="${1:-all}"
ONLY="${2:-}"
RUN="${3:-}"
RTX_ARCHICAD_VERSION="${ONLY:-${RTX_ARCHICAD_VERSION:-}}"
source "$(dirname "$0")/common.sh"

DIST_DIR="${ADDON_DIR}/dist"
if [ -n "${ONLY}" ]; then VERSIONS=("${ONLY}"); else VERSIONS=("${SUPPORTED_VERSIONS[@]}"); fi

dist_macos () {
	local version="$1"
	local build_dir="${RTX_BUILD_DIR:-${BUILD_ROOT}/build-ac${version}}"
	local bundle="${build_dir}/${CONFIG}/${ADDON_NAME}.bundle"
	local target="${DIST_DIR}/archicad${version}/macos"
	[ -d "${bundle}" ] || die "Kein gebautes Bundle für Archicad ${version} unter ${bundle}. Erst scripts/build.sh ${version} ausführen."
	rm -rf "${target}"
	mkdir -p "${target}"
	cp -R "${bundle}" "${target}/"
	say "macOS, Archicad ${version}: ${target}/${ADDON_NAME}.bundle ($(lipo -archs "${target}/${ADDON_NAME}.bundle/Contents/MacOS/${ADDON_NAME}"))"
}

dist_win () {
	local version="$1"
	local run="${2:-}"
	command -v gh >/dev/null 2>&1 || die "gh (GitHub CLI) fehlt."
	if [ -z "${run}" ]; then
		run="$(gh run list --workflow archicad-windows.yml --branch main --status success \
			--limit 1 --json databaseId --jq '.[0].databaseId')"
		[ -n "${run}" ] || die "Kein erfolgreicher Lauf von archicad-windows.yml auf main."
	fi
	local tmp
	tmp="$(mktemp -d)"
	gh run download "${run}" --name "${ADDON_NAME}-archicad${version}-windows" --dir "${tmp}"
	rm -rf "${DIST_DIR}/archicad${version}/win"
	mkdir -p "${DIST_DIR}/archicad${version}/win"
	cp "${tmp}/${ADDON_NAME}.apx" "${DIST_DIR}/archicad${version}/win/"
	rm -rf "${tmp}"
	say "Windows, Archicad ${version}: ${DIST_DIR}/archicad${version}/win/${ADDON_NAME}.apx (Lauf ${run})"
}

for version in "${VERSIONS[@]}"; do
	case "${WHAT}" in
		all) dist_macos "${version}"; dist_win "${version}" "${RUN}" ;;
		macos) dist_macos "${version}" ;;
		win) dist_win "${version}" "${RUN}" ;;
		*) die "Unbekannt: ${WHAT} (all, macos, win)" ;;
	esac
done
