#!/usr/bin/env bash
#
# Ein Befehl installiert das gebaute `.bundle` in den Add-On-Ordner der
# Archicad-Hauptversion, für die es gebaut wurde (RTX-A-014).
#
#   integrations/archicad/addon/scripts/install.sh        # Archicad 28
#   integrations/archicad/addon/scripts/install.sh 30     # Archicad 30
#
# Archicad lädt Add-Ons beim Start. Läuft Archicad, muss es danach neu
# gestartet werden; das Skript sagt das.

RTX_ARCHICAD_VERSION="${1:-${RTX_ARCHICAD_VERSION:-}}"
source "$(dirname "$0")/common.sh"

BUNDLE="${BUILD_DIR}/${CONFIG}/${ADDON_NAME}.bundle"
[ -d "${BUNDLE}" ] || die "Kein gebautes Bundle unter ${BUNDLE}. Erst scripts/build.sh ${ARCHICAD_VERSION} ausführen."
[ -d "${ARCHICAD_DIR}" ] || die "Archicad ${ARCHICAD_VERSION} nicht unter ${ARCHICAD_DIR}. RTX_ARCHICAD_DIR setzen."

TARGET_DIR="${ARCHICAD_DIR}/Add-Ons/rendertaxi"
mkdir -p "${TARGET_DIR}"
rm -rf "${TARGET_DIR}/${ADDON_NAME}.bundle"
cp -R "${BUNDLE}" "${TARGET_DIR}/"

# Ein kopiertes Bundle verliert unter macOS die Signatur des Buildlaufs; ohne
# gültige Ad-hoc-Signatur verweigert das System das Laden.
codesign --force --deep --sign - "${TARGET_DIR}/${ADDON_NAME}.bundle" >/dev/null 2>&1 || true

say "Installiert: ${TARGET_DIR}/${ADDON_NAME}.bundle"
if pgrep -x "Archicad ${ARCHICAD_VERSION}" >/dev/null 2>&1 || pgrep -f "Archicad ${ARCHICAD_VERSION}.app" >/dev/null 2>&1; then
	say "Archicad läuft — bitte neu starten, damit das Add-On geladen wird."
fi
