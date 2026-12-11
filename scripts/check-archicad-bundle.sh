#!/usr/bin/env bash
# Prüft, dass die eingecheckten macOS-Bundles aus dem Quellstand gebaut wurden —
# je Archicad-Hauptversion aus `set (RTX_ARCHICAD_VERSIONS …)` in
# cmake/Addon.cmake eines unter dist/archicad<N>/macos/ (RTX-A-014): die Version
# aus src/Version.hpp (die eine Quelle) muss mit der Hauptversion in Info.plist
# und im Programm des Bundles stehen. Verhindert, dass ein altes Bundle unter dem
# Dateinamen einer neueren Version oder für die falsche Hauptversion
# ausgeliefert wird.
#
#   bash scripts/check-archicad-bundle.sh      # im Spiegel (dcc/archicad/)
set -euo pipefail
cd "$(dirname "$0")/.."
ADDON="${ARCHICAD_DIR:-dcc/archicad}"
VER=$(grep -oE 'RTX_ADDON_VERSION "[0-9]+\.[0-9]+\.[0-9]+"' "$ADDON/src/Version.hpp" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)
test -n "$VER" || { echo "Archicad: Version in Version.hpp nicht lesbar" >&2; exit 1; }
HOSTS=$(sed -nE 's/^set \(RTX_ARCHICAD_VERSIONS ([0-9 ]+)\)$/\1/p' "$ADDON/cmake/Addon.cmake")
test -n "$HOSTS" || { echo "Archicad: RTX_ARCHICAD_VERSIONS in cmake/Addon.cmake nicht lesbar" >&2; exit 1; }
for HOST in $HOSTS; do
  B="$ADDON/dist/archicad$HOST/macos/rendertaxi.bundle/Contents"
  test -f "$B/Info.plist" -a -f "$B/MacOS/rendertaxi" \
    || { echo "Fehlt: macOS-Bundle für Archicad $HOST unter $ADDON/dist/archicad$HOST/macos/ — am Mac mit scripts/dist.sh macos $HOST bauen und einchecken" >&2; exit 1; }
  grep -q "Archicad $HOST, $VER</string>" "$B/Info.plist" \
    || { echo "macOS-Bundle für Archicad $HOST meldet in Info.plist nicht „Archicad $HOST, $VER“ — mit scripts/dist.sh macos $HOST am Mac neu bauen und einchecken" >&2; exit 1; }
  grep -aqF "$VER" "$B/MacOS/rendertaxi" \
    || { echo "macOS-Bundle für Archicad $HOST enthält die Version $VER nicht im Programm — am Mac neu bauen" >&2; exit 1; }
  echo "macOS-Bundle für Archicad $HOST ist $VER"
done
