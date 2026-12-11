# Gemeinsame Einstellungen der drei Skripte. Wird eingebunden, nicht ausgeführt.
set -euo pipefail

ADDON_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Gebaut wird **außerhalb** des Repositorys. Das ist nicht nur Ordnung: der
# Makefile-Generator von CMake legt Dateien namens `compiler_depend.ts` an, und
# `pnpm lint` des Monorepos greift jede `.ts` im Baum auf. Ein Buildverzeichnis
# im Repository ließe damit die CI an einer erzeugten Datei scheitern.
BUILD_ROOT="${RTX_BUILD_ROOT:-${HOME}/Library/Caches/rendertaxi/archicad-addon}"
CONFIG="${RTX_CONFIG:-Release}"
ADDON_NAME="rendertaxi"

# Die Archicad-Hauptversion (RTX-A-014): RTX_ARCHICAD_VERSION, das die Skripte aus ihrem
# Argument setzen (`build.sh 30`), sonst die älteste. Zulässig ist, was `set (RTX_ARCHICAD_VERSIONS …)` in cmake/Addon.cmake nennt —
# die eine Liste; hier wird sie nur gelesen.
read -r -a SUPPORTED_VERSIONS <<< "$(sed -nE 's/^set \(RTX_ARCHICAD_VERSIONS ([0-9 ]+)\)$/\1/p' "${ADDON_DIR}/cmake/Addon.cmake")"
[ "${#SUPPORTED_VERSIONS[@]}" -gt 0 ] || { printf 'Fehler: RTX_ARCHICAD_VERSIONS in cmake/Addon.cmake nicht lesbar\n' >&2; exit 1; }
ARCHICAD_VERSION="${RTX_ARCHICAD_VERSION:-${SUPPORTED_VERSIONS[0]}}"
case " ${SUPPORTED_VERSIONS[*]} " in
	*" ${ARCHICAD_VERSION} "*) ;;
	*) printf 'Fehler: Archicad %s wird nicht gebaut (zulässig: %s)\n' "${ARCHICAD_VERSION}" "${SUPPORTED_VERSIONS[*]}" >&2; exit 1 ;;
esac

# Je Hauptversion ein eigenes Buildverzeichnis: CMake merkt sich das DevKit.
BUILD_DIR="${RTX_BUILD_DIR:-${BUILD_ROOT}/build-ac${ARCHICAD_VERSION}}"

# Das DevKit gehört nicht ins Repository (Festlegung 7 aus Issue #20). Sein Pfad
# kommt je Version aus AC_API_DEVKIT_DIR_<Version> (etwa AC_API_DEVKIT_DIR_30),
# ersatzweise aus AC_API_DEVKIT_DIR; die Vorgabe ist die Ablage auf dem MacBook
# des Betreibers: beide DevKits im Ordner ~/Documents/coding/rdtx.ai/sdk/,
# benannt wie die Zip von Graphisoft (API.Development.Kit.MAC.<Version>.<Build>).
case "${ARCHICAD_VERSION}" in
	28) DEVKIT_BUILD=4001 ;;
	30) DEVKIT_BUILD=3000 ;;
	*) DEVKIT_BUILD="" ;;
esac
DEVKIT_VAR="AC_API_DEVKIT_DIR_${ARCHICAD_VERSION}"
DEVKIT_DEFAULT="${HOME}/Documents/coding/rdtx.ai/sdk/API.Development.Kit.MAC.${ARCHICAD_VERSION}.${DEVKIT_BUILD}"
DEVKIT="${!DEVKIT_VAR:-${AC_API_DEVKIT_DIR:-${DEVKIT_DEFAULT}}}"

# Archicad auf macOS; der Add-On-Ordner liegt neben der Anwendung.
ARCHICAD_DIR="${RTX_ARCHICAD_DIR:-/Applications/Graphisoft/Archicad ${ARCHICAD_VERSION}}"

say () { printf '%s\n' "$*"; }
die () { printf 'Fehler: %s\n' "$*" >&2; exit 1; }
