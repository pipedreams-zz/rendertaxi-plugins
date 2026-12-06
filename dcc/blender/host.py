"""Blender als Host des gemeinsamen Clients (ADR 0033, ADR 0035).

Setzt beim Laden der Extension den ``Host`` des eingebetteten
``rendertaxi_client``: Schlüssel ``blender``, ``client_id``
``ai.rendertaxi.plugin.blender``, die Version aus ``blender_manifest.toml``
(die eine Quelle; ``scripts/pack.sh`` liest sie ebenso). Seit RTX-P-012 ist
die Kodierung der Tiefe belegt (QB-01): keine Rolle ist mehr grundsätzlich
von ``present`` ausgeschlossen.
"""

from __future__ import annotations

import os
import tomllib

from . import rendertaxi_client as client

ADDON_DIR = os.path.dirname(os.path.abspath(__file__))
KEY = "blender"
CLIENT_ID = "ai.rendertaxi.plugin.blender"
# Die Blender-Fassungen, gegen die die Suite läuft (``tests/run.sh`` mit ``RTX_BLENDER_VERSION``, RTX-B-004,
# RTX-P-030) — die eine Quelle der Versionsangaben für Karte, Texte, Hilfe und Doku
# (``tests/architecture/plugin-tested-versions.test.ts``). Anders als bei Cinema 4D und Rhino gibt es keinen
# Laufzeitriegel: Blender sperrt selbst über ``blender_version_min`` im Manifest (die erste Fassung hier),
# Unterschiede der API prüft die Extension an der Fähigkeit, nicht an der Nummer (ADR 0033).
TESTED_VERSIONS = ("4.5", "5.1", "5.2", "5.3")


def _version() -> str:
    with open(os.path.join(ADDON_DIR, "blender_manifest.toml"), "rb") as handle:
        return str(tomllib.load(handle)["version"])


HOST = client.configure(client.Host(
    key=KEY,
    client_id=CLIENT_ID,
    label="Blender",
    plugin_version=_version(),
    roots=(ADDON_DIR,),
))
