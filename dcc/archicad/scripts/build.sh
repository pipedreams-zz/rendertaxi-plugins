#!/usr/bin/env bash
#
# Ein Befehl baut das `.bundle` für eine Archicad-Hauptversion (RTX-A-014).
#
#   integrations/archicad/addon/scripts/build.sh        # Archicad 28
#   integrations/archicad/addon/scripts/build.sh 30     # Archicad 30
#
# Voraussetzung ist das Archicad API Development Kit **dieser** Version. Sein
# Pfad kommt aus `AC_API_DEVKIT_DIR_<Version>` (Vorgabe in scripts/common.sh).
# Fehlt es, bricht das Skript ab und nennt Pfad und Variable; den DevKit-freien
# Kern prüft scripts/test.sh.

RTX_ARCHICAD_VERSION="${1:-${RTX_ARCHICAD_VERSION:-}}"
source "$(dirname "$0")/common.sh"

GENERATOR=(-G Xcode)

# Der Git-Stand für „Über" und den Fuß der Palette (#281). Ein Stand mit
# ungesicherten Änderungen trägt `-dirty` — er ist nicht der Commit, den der
# Hash nennt. Von außen gesetzt (`RTX_BUILD_COMMIT=…`) gilt der gesetzte Wert.
if [ -z "${RTX_BUILD_COMMIT:-}" ] && git -C "${ADDON_DIR}" rev-parse HEAD >/dev/null 2>&1; then
	RTX_BUILD_COMMIT="$(git -C "${ADDON_DIR}" rev-parse HEAD)"
	if [ -n "$(git -C "${ADDON_DIR}" status --porcelain -- .)" ]; then
		RTX_BUILD_COMMIT="${RTX_BUILD_COMMIT}-dirty"
	fi
fi
say "Build-Kennung: ${RTX_BUILD_COMMIT:-keine (Entwicklungsbuild)}"

[ -f "${DEVKIT}/Support/Inc/ACAPinc.h" ] || die "Kein DevKit für Archicad ${ARCHICAD_VERSION} unter ${DEVKIT}. \
Das DevKit (API.Development.Kit.MAC.${ARCHICAD_VERSION}.*) dort ablegen oder ${DEVKIT_VAR} auf seinen Ordner setzen."
say "Archicad ${ARCHICAD_VERSION}, DevKit: ${DEVKIT}"

CMAKE_ARGS=(-S "${ADDON_DIR}" -B "${BUILD_DIR}" "${GENERATOR[@]}" -DRTX_BUILD_TESTS=ON
	-DRTX_BUILD_COMMIT="${RTX_BUILD_COMMIT:-}"
	-DAC_API_DEVKIT_DIR="${DEVKIT}" -DRTX_ARCHICAD_VERSION="${ARCHICAD_VERSION}")
# Python für den Ressourcenübersetzer: CMake sucht selbst (Archicad 30 braucht ≥ 3.10, 28 nimmt
# auch das Systempython). `RTX_PYTHON=/pfad/zu/python3` legt den Interpreter fest.
if [ -n "${RTX_PYTHON:-}" ]; then
	CMAKE_ARGS+=(-DPython3_EXECUTABLE="${RTX_PYTHON}")
	say "Python (RTX_PYTHON): ${RTX_PYTHON}"
fi
TARGETS=(--target AddOn)

cmake "${CMAKE_ARGS[@]}"
cmake --build "${BUILD_DIR}" --config "${CONFIG}" "${TARGETS[@]}"

BUNDLE="${BUILD_DIR}/${CONFIG}/${ADDON_NAME}.bundle"
if [ -d "${BUNDLE}" ]; then
	say ""
	say "Gebaut: ${BUNDLE}"
	say "Installieren: ${ADDON_DIR}/scripts/install.sh ${ARCHICAD_VERSION}"
fi
