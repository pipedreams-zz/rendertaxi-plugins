#!/usr/bin/env bash
# Packt jedes vorhandene Plugin als Zip nach dist/ und schreibt dist/RELEASE.md
# mit Version und Kurzanleitung (Muster: gisloader-plugins/scripts/pack.sh).
#
#   bash scripts/pack.sh [RELEASE]
#
# Dateinamen tragen Hostprogramm, Hostversion, Plugin-Version und
# Release-Nummer, damit Nutzer Stände unterscheiden können:
#   rendertaxi-archicad28-1.0.0-2026.09.26.zip   (je Archicad-Hauptversion eine Zip,
#   rendertaxi-archicad30-1.5.0-2026.12.20.zip    archicad28, archicad30; RTX-A-014)
#   rendertaxi-blender4.5-0.5.0-2026.10.05.zip   (Zahl nach „blender" = Mindestversion)
#   rendertaxi-cinema4d2026-0.1.0-2026.09.30.zip
#   rdtx.ai-0.1.0+3339-rh8-any.yak               (Rhino: Name, wie rhinocode ihn vergibt;
#                                                 je Rhino-Fassung eines, rh8, rh9)
# RELEASE ist das Tag des Releases (der Release-Workflow übergibt es); ohne
# Angabe das heutige Datum.
#
# Blender: die Zip **ist** die Extension (blender_manifest.toml an der Wurzel),
# installierbar über „Install from Disk"; Version und Mindestversion kommen aus
# dcc/blender/blender_manifest.toml.
#
# Cinema 4D: die Zip enthält einen Ordner rendertaxi/ (rendertaxi.pyp, das
# Paket rendertaxi_c4d/ und ANLEITUNG.md), den Nutzer in den Plugin-Ordner von
# Cinema 4D kopieren; Version und Hostfassung kommen aus
# dcc/cinema4d/rendertaxi_c4d/host.py.
#
# Rhino: das yak-Paket aus dcc/rhino/dist/ (gebaut am Mac mit rhinocode,
# integrations/rhino/scripts/pack.sh im Plattform-Repository) geht unverändert
# ins Release — der Rhino Package Manager installiert es per Ziehen ins
# Rhino-Fenster oder über _PackageManager. Version aus
# dcc/rhino/lib/rendertaxi_rhino/host.py; das Paket muss dieselbe Version tragen.
#
# Blender, Cinema 4D und Rhino tragen den gemeinsamen Python-Client
# (rendertaxi_client/) eingebettet; fehlt er, bricht das Skript ab.
#
# Archicad: je Hauptversion aus `set (RTX_ARCHICAD_VERSIONS …)` in
# dcc/archicad/cmake/Addon.cmake muss dcc/archicad/dist/archicad<N>/
# macos/rendertaxi.bundle **und** win/rendertaxi.apx enthalten und das Bundle
# muss die Version aus Version.hpp tragen (scripts/check-archicad-bundle.sh);
# fehlt eines, bricht das Skript ab, statt ein halbes Paket auszuliefern. Die
# .apx legt der Release-Workflow aus seinem eigenen Windows-Build dorthin; lokal
# holt sie dcc/archicad/scripts/dist.sh win.
set -euo pipefail
cd "$(dirname "$0")/.."
RELEASE="${1:-$(date -u +%Y.%m.%d)}"
mkdir -p dist
rm -f dist/*.zip dist/*.yak dist/RELEASE.md

# Die eine Quelle der Plugin-Version ist src/Version.hpp des Add-ons; die
# Archicad-Hauptversionen stehen in `set (RTX_ARCHICAD_VERSIONS …)` von cmake/Addon.cmake.
ver () { grep -oE "$2" "$1" | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || echo "?"; }
ARCHICAD=$(ver dcc/archicad/src/Version.hpp 'RTX_ADDON_VERSION "[^"]+"')
ARCHICAD_HOSTS=$(sed -nE 's/^set \(RTX_ARCHICAD_VERSIONS ([0-9 ]+)\)$/\1/p' dcc/archicad/cmake/Addon.cmake)
test "$ARCHICAD" != "?" -a -n "$ARCHICAD_HOSTS" || { echo "Version oder Hostversionen nicht lesbar" >&2; exit 1; }

bash scripts/check-archicad-bundle.sh
ARCHICAD_ZIPS=""
for ARCHICAD_HOST in $ARCHICAD_HOSTS; do
  ARCHICAD_DIST="dcc/archicad/dist/archicad$ARCHICAD_HOST"
  test -f "$ARCHICAD_DIST/win/rendertaxi.apx" || { echo "Fehlt: $ARCHICAD_DIST/win/rendertaxi.apx" >&2; exit 1; }
  ARCHICAD_ZIP="rendertaxi-archicad${ARCHICAD_HOST}-${ARCHICAD}-${RELEASE}.zip"
  cp docs/dcc/archicad.md "$ARCHICAD_DIST/ANLEITUNG.md"
  (cd "$ARCHICAD_DIST" && zip -qry "../../../../dist/$ARCHICAD_ZIP" ANLEITUNG.md macos win -x '*.DS_Store')
  rm -f "$ARCHICAD_DIST/ANLEITUNG.md"
  ARCHICAD_ZIPS="${ARCHICAD_ZIPS:+$ARCHICAD_ZIPS, }$ARCHICAD_ZIP"
done
# „Archicad 28, 30“ — die Fassungen mit Paket, aufsteigend.
ARCHICAD_HOST_LIST=$(printf '%s\n' $ARCHICAD_HOSTS | sort -n | paste -sd, - | sed 's/,/, /g')

# Blender: Version und Mindestversion (MAJOR.MINOR) aus blender_manifest.toml.
BLENDER_MANIFEST=dcc/blender/blender_manifest.toml
test -f "$BLENDER_MANIFEST" || { echo "Fehlt: $BLENDER_MANIFEST" >&2; exit 1; }
BLENDER=$(grep -E '^version = "[0-9]+\.[0-9]+\.[0-9]+"' "$BLENDER_MANIFEST" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)
BLENDER_HOST=$(grep -E '^blender_version_min = ' "$BLENDER_MANIFEST" | grep -oE '[0-9]+\.[0-9]+' | head -1 || true)
test -n "$BLENDER" -a -n "$BLENDER_HOST" || { echo "Blender: Version oder Mindestversion nicht lesbar" >&2; exit 1; }
BLENDER_ZIP="rendertaxi-blender${BLENDER_HOST}-${BLENDER}-${RELEASE}.zip"
(cd dcc/blender && zip -qr "../../dist/$BLENDER_ZIP" . -x '*__pycache__*' -x '*.DS_Store' -x '.gitignore')
unzip -l "dist/$BLENDER_ZIP" | grep -q ' blender_manifest.toml$' || { echo "Blender-Zip ohne blender_manifest.toml an der Wurzel" >&2; exit 1; }
unzip -l "dist/$BLENDER_ZIP" | grep -q ' rendertaxi_client/__init__.py$' || { echo "Blender-Zip ohne eingebetteten rendertaxi_client" >&2; exit 1; }

# Cinema 4D: Version und Hostfassung aus rendertaxi_c4d/host.py (die eine Quelle).
C4D_HOST_PY=dcc/cinema4d/rendertaxi_c4d/host.py
test -f "$C4D_HOST_PY" || { echo "Fehlt: $C4D_HOST_PY" >&2; exit 1; }
test -f dcc/cinema4d/rendertaxi_c4d/rendertaxi_client/__init__.py || { echo "Cinema 4D ohne eingebetteten rendertaxi_client" >&2; exit 1; }
C4D=$(grep -E '^PLUGIN_VERSION = "[0-9]+\.[0-9]+\.[0-9]+"$' "$C4D_HOST_PY" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)
C4D_HOST=$(grep -E '^HOST_MAJOR = [0-9]{4}$' "$C4D_HOST_PY" | grep -oE '[0-9]{4}' || true)
test -n "$C4D" -a -n "$C4D_HOST" || { echo "Cinema 4D: Version oder Hostfassung nicht lesbar" >&2; exit 1; }
C4D_ZIP="rendertaxi-cinema4d${C4D_HOST}-${C4D}-${RELEASE}.zip"
C4D_STAGE="$(mktemp -d)"
DIST="$PWD/dist"
cp -R dcc/cinema4d "$C4D_STAGE/rendertaxi"
cp docs/dcc/cinema4d.md "$C4D_STAGE/rendertaxi/ANLEITUNG.md"
(cd "$C4D_STAGE" && zip -qr "$DIST/$C4D_ZIP" rendertaxi -x '*__pycache__*' -x '*.DS_Store' -x '*.pyc')
rm -rf "$C4D_STAGE"
unzip -l "dist/$C4D_ZIP" | grep -q ' rendertaxi/rendertaxi.pyp$' || { echo "Cinema-4D-Zip ohne rendertaxi/rendertaxi.pyp" >&2; exit 1; }

# Rhino: Version aus host.py, das Paket aus dcc/rhino/dist/ (genau eines, passende Version).
RHINO_HOST_PY=dcc/rhino/lib/rendertaxi_rhino/host.py
test -f "$RHINO_HOST_PY" || { echo "Fehlt: $RHINO_HOST_PY" >&2; exit 1; }
test -f dcc/rhino/lib/rendertaxi_rhino/rendertaxi_client/__init__.py || { echo "Rhino ohne eingebetteten rendertaxi_client" >&2; exit 1; }
RHINO=$(grep -E '^PLUGIN_VERSION = "[0-9]+\.[0-9]+\.[0-9]+"$' "$RHINO_HOST_PY" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' || true)
test -n "$RHINO" || { echo "Rhino: Version nicht lesbar" >&2; exit 1; }
# Je Rhino-Fassung höchstens ein Paket (rh8, rh9; RTX-P-030), jede aus TESTED_VERSIONS, die älteste (HOST_MAJOR)
# immer dabei; ein Paket einer anderen Version bricht ab, statt ein veraltetes mitzugeben.
RHINO_TESTED=$(grep -E '^TESTED_VERSIONS = \(' "$RHINO_HOST_PY" | grep -oE '[0-9]+' | tr '\n' ' ')
RHINO_HOST=$(grep -E '^HOST_MAJOR = [0-9]+$' "$RHINO_HOST_PY" | grep -oE '[0-9]+' || true)
test -n "$RHINO_TESTED" && test -n "$RHINO_HOST" || { echo "Rhino: TESTED_VERSIONS oder HOST_MAJOR nicht lesbar" >&2; exit 1; }
# Der Name trägt die Buildnummer, wenn rhinocode eine vergibt (Rhino 8: <Version>+<Build>), sonst nicht (Rhino 9).
STALE=$(ls dcc/rhino/dist/rdtx.ai-*.yak 2>/dev/null | grep -vE "/rdtx\.ai-$RHINO(\+[0-9]+)?-rh[0-9]+-any\.yak$" || true)
test -z "$STALE" || { echo "Rhino: Paket passt nicht zu Version $RHINO: $STALE" >&2; exit 1; }
RHINO_YAKS=""
RHINO_MAJORS=""
for RHINO_YAK_PATH in dcc/rhino/dist/rdtx.ai-"$RHINO"+*-rh*-any.yak dcc/rhino/dist/rdtx.ai-"$RHINO"-rh*-any.yak; do
  test -f "$RHINO_YAK_PATH" || continue
  MAJOR=$(basename "$RHINO_YAK_PATH" | sed -E 's/.*-rh([0-9]+)-any\.yak$/\1/')
  case " $RHINO_TESTED " in *" $MAJOR "*) ;; *) echo "Rhino: Paket für rh$MAJOR, aber TESTED_VERSIONS ist $RHINO_TESTED" >&2; exit 1 ;; esac
  case " $RHINO_MAJORS " in *" $MAJOR "*) echo "Rhino: mehr als ein Paket für rh$MAJOR" >&2; exit 1 ;; esac
  RHINO_MAJORS="$RHINO_MAJORS $MAJOR"
  RHINO_YAK=$(basename "$RHINO_YAK_PATH")
  cp "$RHINO_YAK_PATH" "dist/$RHINO_YAK"
  RHINO_CONTENT=$(unzip -Z1 "dist/$RHINO_YAK")
  printf '%s\n' "$RHINO_CONTENT" | grep -qx 'rdtx.ai.rhp' || { echo "Rhino-Paket $RHINO_YAK ohne rdtx.ai.rhp" >&2; exit 1; }
  RHINO_YAKS="${RHINO_YAKS:+$RHINO_YAKS, }$RHINO_YAK"
done
case " $RHINO_MAJORS " in *" $RHINO_HOST "*) ;; *) echo "Rhino: kein Paket rdtx.ai-$RHINO[+<Build>]-rh$RHINO_HOST-any.yak in dcc/rhino/dist/" >&2; exit 1 ;; esac
# „Rhino 8, 9“ — die Fassungen mit Paket, aufsteigend.
RHINO_HOSTS=$(printf '%s\n' $RHINO_MAJORS | sort -n | paste -sd, - | sed 's/,/, /g')

cat > dist/RELEASE.md <<EOF
Release $RELEASE

| Plugin | Hostprogramm | Version | Datei |
| --- | --- | --- | --- |
| Archicad | Archicad $ARCHICAD_HOST_LIST (macOS, Windows) | $ARCHICAD | $ARCHICAD_ZIPS (je Fassung macOS-Bundle und Windows-.apx) |
| Blender | Blender $BLENDER_HOST LTS (macOS, Windows, Linux) | $BLENDER | $BLENDER_ZIP (Extension, Vorschau) |
| Cinema 4D | Cinema 4D $C4D_HOST (macOS, Windows) | $C4D | $C4D_ZIP (Python-Plugin, Vorschau) |
| Rhino | Rhino $RHINO_HOSTS (macOS, Windows) | $RHINO | $RHINO_YAKS (yak-Paket je Fassung, Vorschau) |

**Archicad installieren:** die Zip für deine Fassung wählen (\`rendertaxi-archicad28-…\` für Archicad 28, \`rendertaxi-archicad30-…\` für Archicad 30; ein Add-on lädt nur in seiner Fassung), entpacken, Archicad beenden. \`<N>\` ist im Folgenden 28 oder 30.

- macOS: \`macos/rendertaxi.bundle\` nach \`/Applications/Graphisoft/Archicad <N>/Add-Ons/\` kopieren. Das Bundle ist nicht notarisiert; meldet macOS beim Start eine Sperre, einmal \`xattr -dr com.apple.quarantine "/Applications/Graphisoft/Archicad <N>/Add-Ons/rendertaxi.bundle"\` im Terminal ausführen.
- Windows: \`win/rendertaxi.apx\` nach \`C:\\Program Files\\Graphisoft\\Archicad <N>\\Add-Ons\\\` kopieren. Vorher die Zip freigeben (Rechtsklick › Eigenschaften › Zulassen), sie ist nicht signiert. Die Windows-Fassung ist eine Vorschau, siehe Anleitung.

Danach Archicad starten, Menü **rendertaxi.ai › Palette**. Vollständige Anleitung: [docs/dcc/archicad.md](docs/dcc/archicad.md) (liegt auch als ANLEITUNG.md in der Zip).

**Cinema 4D installieren:** Zip entpacken, Cinema 4D beenden, den Ordner \`rendertaxi\` in den Plugin-Ordner kopieren (**Edit › Preferences › Open Preferences Folder…** › \`plugins\`) und Cinema 4D starten. Danach **Extensions › rendertaxi.ai** (deutsch: **Erweiterungen**). Vollständige Anleitung: [docs/dcc/cinema4d.md](docs/dcc/cinema4d.md) (liegt auch als ANLEITUNG.md im Ordner).

**Rhino installieren:** die Datei für deine Fassung (\`…-rh8-any.yak\` für Rhino 8, \`…-rh9-any.yak\` für Rhino 9) in ein offenes Rhino-Fenster ziehen (oder **_PackageManager** › Zahnrad › Datei wählen) und Rhino neu starten. Danach Befehl **RdtxAI** oder die Werkzeugleiste **rdtx.ai**. Vollständige Anleitung: [docs/dcc/rhino.md](docs/dcc/rhino.md).

**Blender installieren:** Zip **nicht** entpacken. In Blender **Edit › Preferences › Get Extensions ›** Menü oben rechts **› Install from Disk…** und die Zip wählen; **Allow Online Access** unter **System › Network** einschalten. Danach in der 3D-Ansicht **N › rendertaxi**. Vollständige Anleitung: [docs/dcc/blender.md](docs/dcc/blender.md).
EOF
ls -l dist
for ARCHICAD_ZIP_PATH in dist/rendertaxi-archicad*.zip; do unzip -l "$ARCHICAD_ZIP_PATH" | tail -n +1; done
unzip -l "dist/$BLENDER_ZIP" | tail -n +1
unzip -l "dist/$C4D_ZIP" | tail -n +1
for RHINO_YAK in dist/rdtx.ai-*.yak; do unzip -l "$RHINO_YAK" | tail -n +1; done
cat dist/RELEASE.md
