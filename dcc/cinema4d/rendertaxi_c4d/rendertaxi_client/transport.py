"""Plugin API v1 über HTTP — und der Zustandsautomat der Übernahme.

Kein Hostmodul; läuft im Hintergrundfaden des Plugins. Es tut, was ``docs/api/plugin-api-v1.md`` vorschreibt und was
``CaptureTransfer.cpp`` im Archicad-Add-on tut:

1. Die Manifestbytes stehen **vor** der Anlage fest und liegen auf der Platte.
2. Der Vorgangsschlüssel (UUIDv7) wird gespeichert, **bevor** der erste Aufruf
   hinausgeht.
3. Session anlegen — nach ``expired``/``aborted`` mit neuem Schlüssel.
4. Je Datei ``begin`` → ``PUT`` → ``complete``; ``412`` auf den ``PUT`` heißt
   „liegt schon da", ``complete`` entscheidet. Nach ``rejected`` der nächste
   ``attempt``.
5. Manifest, ``finalize``, ``result.openUrl``.

Ein Abbruch an jeder Stelle ist gefahrlos: dieselbe Übernahme mit demselben
Schlüssel holt genau den fehlenden Rest nach.

**Nie im Protokoll:** Token, ``Authorization``, ``device_code``, ``user_code``,
Upload-Tickets, signierte URLs, Objektschlüssel (Abschnitt 5.6).
"""

from __future__ import annotations

import json
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import current
from . import manifest as mf
from . import ways
from .log import log
from .store import TransferStore

TIMEOUT_SECONDS = 30
# Wie ``PROJECT_NAME_MAX_LENGTH`` der Plattform (``packages/contracts/src/project.ts``).
PROJECT_NAME_MAX_LENGTH = 120
UPLOAD_TIMEOUT_SECONDS = 300
MAX_KEY_ROTATIONS = 3
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class ApiError(Exception):
    """Ein Fehler, den der Nutzer lesen kann — mit Code für das Protokoll."""

    def __init__(self, message: str, *, status: int = 0, code: str = "", reason: str = "",
                 request_id: str = "", details: dict | None = None,
                 field_errors: list[dict] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.reason = reason
        self.request_id = request_id
        self.details = details or {}
        # ``error.fieldErrors`` der Antwort: je Eintrag ``path``, ``code``, ``message`` (RTX-P-023).
        self.field_errors = field_errors or []


class Unauthorized(ApiError):
    """``401``: Token abgelaufen oder widerrufen — lokal löschen, neu verbinden."""


class Cancelled(Exception):
    pass


def _field_errors(raw) -> list[dict]:
    """``error.fieldErrors`` als Liste — fremde Eingabe: nur Einträge mit Text, nur drei Felder."""
    if not isinstance(raw, list):
        return []
    found = []
    for entry in raw[:20]:
        if isinstance(entry, dict):
            found.append({key: str(entry.get(key) or "") for key in ("path", "code", "message")})
    return found


def _field_message(field_errors: list[dict]) -> str:
    """Die Sätze der Feldfehler, jeder einmal, in der Reihenfolge der Antwort."""
    seen: list[str] = []
    for entry in field_errors:
        text = entry["message"].strip()
        if text and text not in seen:
            seen.append(text)
    return " ".join(seen[:3])


# --------------------------------------------------------------------------
# Serveradresse
# --------------------------------------------------------------------------


def normalize_server_url(raw: str) -> str:
    """Die Serveradresse, wie sie benutzt wird — oder ``ValueError`` mit Begründung.

    TLS ist Pflicht. Klartext nur für genau ``localhost``, ``127.0.0.1`` und
    ``::1`` (Entwicklung, Prüfstand). Keine Zugangsdaten, keine Abfrage, kein
    Fragment in der Adresse.
    """
    text = (raw or "").strip().rstrip("/")
    parsed = urllib.parse.urlsplit(text)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise ValueError("Die Serveradresse muss mit https:// beginnen.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Die Serveradresse darf keine Zugangsdaten, Abfrage oder Anker enthalten.")
    if parsed.scheme == "http" and parsed.hostname not in _LOCAL_HOSTS:
        raise ValueError("Ohne https nur für localhost — die Verbindung wäre sonst unverschlüsselt.")
    return text


# Zertifikatslisten des Systems, falls der Python des Hosts keine eigene kennt
# (ein eingebettetes Python unter macOS findet die Schlüsselbundliste nicht).
_SYSTEM_CA_FILES = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")


def _ssl_context() -> ssl.SSLContext:
    """TLS mit Prüfung von Zertifikat und Name — nie abgeschaltet.

    Reihenfolge: ``certifi``, wenn der Host es mitbringt (Blender); sonst die
    Standardpfade des Pythons; kennt der keine Zertifizierungsstelle, die
    Liste des Systems (macOS ``/etc/ssl/cert.pem``).

    Nennt der Kontext seine Zertifikatszahl nicht (``truststore`` in Rhino 9
    wirft ``NotImplementedError``), prüft er über den Systemspeicher: dann
    wird nichts nachgeladen und der Kontext unverändert zurückgegeben. Die
    Prüfung bleibt in jedem Fall an.
    """
    context = ssl.create_default_context()
    try:
        import certifi

        context.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    try:
        known = context.cert_store_stats().get("x509_ca")
    except (NotImplementedError, AttributeError):
        return context
    if not known:
        for path in _SYSTEM_CA_FILES:
            if os.path.isfile(path):
                try:
                    context.load_verify_locations(path)
                    break
                except (OSError, ssl.SSLError):
                    continue
    return context


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------


class ApiClient:
    """Die Endpunkte der Plugin API v1 unter ``<server>/api/v1``."""

    def __init__(self, server_url: str, token: str | None = None, *, opener=None):
        self.server_url = normalize_server_url(server_url)
        self.token = token
        self._context = _ssl_context()
        self._opener = opener

    # -- Grundlagen -------------------------------------------------------

    def _open(self, request: urllib.request.Request, timeout: float):
        if self._opener is not None:
            return self._opener(request, timeout)
        return urllib.request.urlopen(request, timeout=timeout, context=self._context)

    def request(self, method: str, path: str, *, body=None, headers: dict | None = None,
                expected=(200, 201), auth: bool = True) -> dict:
        url = f"{self.server_url}/api/v1{path}"
        data = None
        all_headers = {"Accept": "application/json"}
        if body is not None:
            data = body if isinstance(body, (bytes, bytearray)) else json.dumps(body).encode("utf-8")
            all_headers["Content-Type"] = "application/json"
        if auth and self.token:
            all_headers["Authorization"] = f"Bearer {self.token}"
        all_headers.update(headers or {})
        request = urllib.request.Request(url, data=data, method=method, headers=all_headers)
        try:
            with self._open(request, TIMEOUT_SECONDS) as response:
                status = response.status
                raw = response.read()
                request_id = response.headers.get("x-request-id", "")
        except urllib.error.HTTPError as error:
            with error:  # die Antwort schließen, auch wenn sie ein Fehler ist
                status = error.code
                raw = error.read() or b""
                request_id = error.headers.get("x-request-id", "") if error.headers else ""
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            raise ApiError("Der Server ist nicht erreichbar. Netzwerk und Serveradresse prüfen.",
                           code="network", reason=type(error).__name__) from None
        try:
            parsed = json.loads(raw.decode("utf-8")) if raw else {}
        except (ValueError, UnicodeDecodeError):
            parsed = {}
        if status in expected:
            return parsed if isinstance(parsed, dict) else {}
        raise self._failure(method, path, status, parsed, request_id)

    @staticmethod
    def _failure(method: str, path: str, status: int, parsed, request_id: str) -> "ApiError":
        """Die Fehlerantwort des Servers als lesbarer Fehler — und eine Zeile ins Protokoll."""
        error = parsed.get("error") if isinstance(parsed, dict) else None
        error = error if isinstance(error, dict) else {}
        details = error.get("details") if isinstance(error.get("details"), dict) else {}
        code = str(error.get("code") or "")
        reason = str(details.get("reason") or "")
        field_errors = _field_errors(error.get("fieldErrors"))
        # Der konkrete Satz steht im Feldfehler, die Hauptmeldung ist dann nur „Die Anfrage ist
        # ungültig.“ (RTX-P-023): der Nutzer liest den Feldsatz, ohne ihn die Hauptmeldung.
        concrete = _field_message(field_errors)
        message = concrete or str(error.get("message") or f"Der Server antwortete {status}.")
        fields = ",".join(f"{e['path']}:{e['code']}" for e in field_errors if e["path"] or e["code"])
        cls = Unauthorized if status == 401 else ApiError
        log(" ".join(part for part in (f"{method} {path.split('?')[0]} → {status}", code, reason, fields,
                                         f"(X-Request-Id {request_id or '—'})") if part))
        return cls(message, status=status, code=code, reason=reason, request_id=request_id, details=details,
                   field_errors=field_errors)

    # -- Handshake und Anmeldung -----------------------------------------

    def handshake(self, host_version: str, plugin_version: str,
                  contract_version: str = mf.CONTRACT_VERSION) -> dict:
        query = urllib.parse.urlencode({
            "contract": mf.CONTRACT,
            "contractVersion": contract_version,
            "hostKey": current().key,
            "hostVersion": host_version,
            "pluginVersion": plugin_version,
        })
        return self.request("GET", f"/plugin/handshake?{query}", auth=False)

    def device_authorization(self, device: dict) -> dict:
        return self.request("POST", "/plugin/auth/device",
                            body={"client_id": current().client_id, "device": device}, auth=False)

    def device_token(self, device_code: str) -> dict:
        return self.request("POST", "/plugin/auth/device/token", auth=False, body={
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "device_code": device_code,
            "client_id": current().client_id,
        })

    def revoke(self, token: str) -> None:
        self.request("POST", "/plugin/auth/revoke", body={"token": token}, auth=False)

    def me(self) -> dict:
        return self.request("GET", "/plugin/me")

    # -- Ziel ---------------------------------------------------------------

    def projects(self) -> list[dict]:
        items: list[dict] = []
        cursor = None
        for _ in range(20):  # höchstens 2000 Projekte; mehr passt in keine Auswahlliste
            query = "limit=100" + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
            page = self.request("GET", f"/projects?{query}")
            items.extend(i for i in page.get("items", []) if isinstance(i, dict))
            cursor = page.get("nextCursor")
            if not cursor:
                break
        return items

    def create_project(self, name: str, key: str) -> dict:
        """``POST /projects`` — ein neues Projekt mit den Rechten des angemeldeten Nutzers (ADR 0022).

        ``key`` ist der Idempotenzschlüssel (UUIDv7): derselbe Schlüssel mit demselben Namen legt
        **ein** Projekt an, auch wenn die erste Antwort verloren ging (``NewProject``). Eine Rolle ohne
        Anlagerecht bekommt ``403``; der Satz sagt es, statt einen Statuscode zu nennen.
        """
        try:
            return self.request("POST", "/projects", body={"name": name}, headers={"Idempotency-Key": key})
        except Unauthorized:
            raise
        except ApiError as error:
            if error.status == 403:
                raise ApiError("Deine Rolle in diesem Büro erlaubt keine neuen Projekte. Ein Owner oder "
                               "Mitglied kann es anlegen.", status=403, code=error.code,
                               request_id=error.request_id) from None
            raise

    def viewpoints(self, project_id: str) -> list[dict]:
        workspace = self.request("GET", f"/projects/{urllib.parse.quote(project_id)}/workspace")
        return [v for v in workspace.get("viewpoints", []) if isinstance(v, dict)]

    def desired_outputs(self, project_id: str) -> dict[str, dict | None]:
        """Das Ausgabeziel je Blickpunkt — optional; scheitert es, bleibt die Auswahl möglich."""
        try:
            overview = self.request("GET", f"/projects/{urllib.parse.quote(project_id)}/viewpoint-overview")
        except ApiError:
            return {}
        return {
            v.get("viewpointId"): v.get("desired")
            for v in overview.get("viewpoints", [])
            if isinstance(v, dict) and v.get("viewpointId")
        }

    # -- Capture ------------------------------------------------------------

    def create_capture(self, key: str, body: dict) -> dict:
        return self.request("POST", "/plugin/captures", body=body, headers={"Idempotency-Key": key})

    def get_capture(self, capture_id: str) -> dict:
        return self.request("GET", f"/plugin/captures/{capture_id}")

    def file_action(self, capture_id: str, key: str, action: str, path: str, attempt: int) -> dict:
        return self.request("POST", f"/plugin/captures/{capture_id}/files",
                            body={"action": action, "path": path, "attempt": attempt},
                            headers={"Idempotency-Key": key})

    def submit_manifest(self, capture_id: str, key: str, data: bytes) -> dict:
        return self.request("POST", f"/plugin/captures/{capture_id}/manifest", body=bytes(data),
                            headers={"Idempotency-Key": key})

    def finalize(self, capture_id: str, key: str) -> dict:
        return self.request("POST", f"/plugin/captures/{capture_id}/finalize", body={},
                            headers={"Idempotency-Key": key})

    def abort(self, capture_id: str, key: str) -> dict:
        return self.request("POST", f"/plugin/captures/{capture_id}/abort", body={},
                            headers={"Idempotency-Key": key})

    def put_file(self, ticket: dict, path: str, *, progress=None, cancel=None) -> int:
        """Der eine bedingte ``PUT`` an den Objektspeicher — ohne ``Authorization``, **strömend** (RTX-C4D-013).

        Die Datei geht in Stücken zu ``UPLOAD_CHUNK_BYTES`` aus der Datei auf die Leitung, nie ganz in den Speicher;
        ``Content-Length`` steht vorher fest (der Objektspeicher nimmt kein ``chunked``). Der Vertrag bleibt: ein
        ``PUT`` je Datei. ``progress(gesendet, gesamt)`` hört nach jedem Stück, wie weit es ist; ``cancel``
        (``threading.Event``) bricht zwischen zwei Stücken ab (``Cancelled``) — die Datei bleibt beim Server
        ``uploading`` und geht beim Fortsetzen mit demselben Versuch noch einmal.
        """
        total = os.path.getsize(path)
        headers = {str(k): str(v) for k, v in (ticket.get("requiredHeaders") or {}).items()}
        if not any(name.lower() == "content-length" for name in headers):
            headers["Content-Length"] = str(total)
        with open(path, "rb") as handle:
            body = _Chunks(handle, total, progress, cancel)
            request = urllib.request.Request(ticket["uploadUrl"], data=body,
                                             method=ticket.get("method") or "PUT", headers=headers)
            try:
                with self._open(request, UPLOAD_TIMEOUT_SECONDS) as response:
                    return response.status
            except urllib.error.HTTPError as error:
                error.close()
                if error.code == 412:
                    return 412  # liegt schon da; ``complete`` prüft
                raise ApiError(f"Die Übertragung einer Datei scheiterte ({error.code}).",
                               status=error.code, code="upload_failed") from None
            except (urllib.error.URLError, OSError, TimeoutError) as error:
                if cancel is not None and cancel.is_set():
                    raise Cancelled() from None
                raise ApiError("Die Übertragung einer Datei brach ab. Die Übernahme lässt sich fortsetzen.",
                               code="network", reason=type(error).__name__) from None

    # -- Rückweg: Exporte laden (RTX-B-005) ---------------------------------

    def model_exports(self, project_id: str) -> list[dict]:
        """Die Modell-Assets eines Projekts, aus denen ``model_import.export_entries`` die Exporte liest.

        Über die Asset-Liste der Plattform (``GET /projects/{id}/assets?kind=model``), die jüngsten
        zuerst; höchstens 2000 Modelle — mehr passt in keine Liste eines Panels.
        """
        items: list[dict] = []
        cursor = None
        base = f"/projects/{urllib.parse.quote(project_id)}/assets?kind=model&limit=100"
        for _ in range(20):
            query = base + (f"&cursor={urllib.parse.quote(cursor)}" if cursor else "")
            page = self.request("GET", query)
            items.extend(i for i in page.get("items", []) if isinstance(i, dict))
            cursor = page.get("nextCursor")
            if not cursor:
                break
        return items

    def download_asset(self, asset_id: str, target: str, *, max_bytes: int, cancel=None) -> int:
        """Die Datei eines Assets nach ``target`` laden (``GET /assets/{id}/content``) — die Zahl der Bytes.

        Gestreamt in Stücken; ``cancel`` (``threading.Event``) bricht zwischen zwei Stücken ab
        (``Cancelled``), mehr als ``max_bytes`` bricht mit einem Satz ab. Eine halbe Datei bleibt nie
        liegen. ``404`` heißt: nicht (mehr) da, nicht fertig oder ohne Datei — der Satz sagt es so.
        """
        path = f"/assets/{urllib.parse.quote(asset_id)}/content"
        headers = {"Accept": "*/*"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(f"{self.server_url}/api/v1{path}", method="GET", headers=headers)
        written = 0
        try:
            with self._open(request, UPLOAD_TIMEOUT_SECONDS) as response, open(target, "wb") as handle:
                while True:
                    if cancel is not None and cancel.is_set():
                        raise Cancelled()
                    chunk = response.read(1 << 20)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        raise ApiError(f"Die Datei ist größer als {max_bytes // 1048576} MB und wird nicht geladen.",
                                       code="too_large")
                    handle.write(chunk)
        except urllib.error.HTTPError as error:
            with error:
                status = error.code
                raw = error.read() or b""
                request_id = error.headers.get("x-request-id", "") if error.headers else ""
            _remove(target)
            try:
                parsed = json.loads(raw.decode("utf-8")) if raw else {}
            except (ValueError, UnicodeDecodeError):
                parsed = {}
            failure = self._failure("GET", path, status, parsed, request_id)
            if status == 404:
                raise ApiError("Der Export hat keine Datei (gelöscht, noch nicht fertig oder kein Zugriff mehr). "
                               "Liste aktualisieren.", status=404, code=failure.code,
                               request_id=request_id) from None
            raise failure from None
        except (urllib.error.URLError, OSError, TimeoutError) as error:
            _remove(target)
            raise ApiError("Der Server ist nicht erreichbar. Netzwerk und Serveradresse prüfen.",
                           code="network", reason=type(error).__name__) from None
        except BaseException:
            _remove(target)
            raise
        return written


# Ein Stück des strömenden Uploads: groß genug für wenige Systemaufrufe, klein genug für einen ruhigen Fortschritt
# und einen schnellen Abbruch.
UPLOAD_CHUNK_BYTES = 1 << 20


class _Chunks:
    """Der Körper eines ``PUT``: die Datei Stück für Stück — mit Fortschritt und Abbruch zwischen den Stücken.

    ``http.client`` sendet ein iterierbares Objekt Stück für Stück, wenn ``Content-Length`` gesetzt ist. Keine Datei
    liegt ganz im Speicher. Eine Datei, die beim Senden kürzer wird als angekündigt, bricht ab statt still zu fehlen.
    """

    def __init__(self, handle, total: int, progress=None, cancel=None):
        self.handle = handle
        self.total = total
        self.progress = progress
        self.cancel = cancel
        self.sent = 0

    def __iter__(self):
        if self.progress is not None:
            self.progress(0, self.total)
        while self.sent < self.total:
            if self.cancel is not None and self.cancel.is_set():
                raise Cancelled()
            chunk = self.handle.read(min(UPLOAD_CHUNK_BYTES, self.total - self.sent))
            if not chunk:
                raise OSError("Die Datei wurde beim Übertragen kürzer.")
            yield chunk
            self.sent += len(chunk)
            if self.progress is not None:
                self.progress(self.sent, self.total)


def _remove(path: str) -> None:
    try:
        os.unlink(path)
    except OSError:
        pass


# --------------------------------------------------------------------------
# Projekt anlegen
# --------------------------------------------------------------------------


def project_name_problem(name: str) -> str | None:
    """Warum dieser Name kein Projektname ist — oder ``None``. Dieselben Grenzen wie die Plattform."""
    text = (name or "").strip()
    if not text:
        return "Bitte einen Namen für das neue Projekt eingeben."
    if len(text) > PROJECT_NAME_MAX_LENGTH:
        return f"Ein Projektname hat höchstens {PROJECT_NAME_MAX_LENGTH} Zeichen."
    return None


class NewProject:
    """Eine Projektanlage aus dem Plugin, gegen doppelte Anlage gesichert.

    Der Idempotenzschlüssel gehört zur **Absicht**, nicht zum Klick: wer nach einem Fehlschlag
    (Netz weg, Antwort verloren) denselben Namen noch einmal bestätigt, sendet denselben Schlüssel,
    und die Plattform liefert das Projekt, das sie schon angelegt hat. Ein anderer Name ist eine neue
    Absicht mit neuem Schlüssel. Nach dem Erfolg ist die Absicht erledigt.
    """

    def __init__(self):
        self._pending: tuple[str, str] | None = None

    def key_for(self, name: str) -> str:
        text = (name or "").strip()
        if self._pending is None or self._pending[0] != text:
            self._pending = (text, mf.uuid_v7())
        return self._pending[1]

    def done(self, name: str) -> None:
        if self._pending is not None and self._pending[0] == (name or "").strip():
            self._pending = None


def project_choices(projects: list[dict]) -> list[tuple[str, str]]:
    """``(id, Name)`` je Projekt für die Auswahlliste — ohne Namen steht die Kennung da."""
    return [(p["id"], p.get("name") or p["id"]) for p in projects if isinstance(p, dict) and p.get("id")]


# --------------------------------------------------------------------------
# Übernahme
# --------------------------------------------------------------------------


def target_body(target: dict) -> dict:
    """``target`` der Anlage aus dem gespeicherten Ziel.

    ``frame`` und ``size`` reisen nur, wo sie wirken (§7.2): bei ``create`` ist
    ``fit-to-capture`` implizit und wird nicht gesendet; ``size: capture`` bei
    ``update`` nur zusammen mit ``fit-to-capture``.
    """
    body: dict = {"projectId": target["projectId"]}
    viewpoint = target.get("viewpoint")
    if viewpoint:
        size = viewpoint.get("size", "canvas-default")
        if viewpoint["mode"] == "create":
            entry = {"mode": "create", "name": viewpoint["name"]}
            if size == "capture":
                entry["size"] = "capture"
        else:
            entry = {"mode": "update", "viewpointId": viewpoint["viewpointId"]}
            if viewpoint.get("frame") == "fit-to-capture":
                entry["frame"] = "fit-to-capture"
                if size == "capture":
                    entry["size"] = "capture"
        if viewpoint.get("baseImageRole"):
            entry["baseImageRole"] = viewpoint["baseImageRole"]
        body["viewpoint"] = entry
    return body


def _settled(file: dict) -> bool:
    return file.get("state") in ("verified", "deduplicated")


def _first_problem(session: dict) -> ApiError:
    for file in session.get("files", []):
        if file.get("state") == "rejected":
            error = file.get("error") or {}
            return ApiError(f"Der Server hat {file.get('path')} abgelehnt: {error.get('message', '')}",
                            code=str(error.get("code", "")))
    errors = (session.get("validation") or {}).get("errors") or []
    if errors:
        first = errors[0]
        pointer = f" ({first.get('pointer')})" if first.get("pointer") else ""
        return ApiError(f"{first.get('message', 'Abgelehnt')}{pointer}", code=str(first.get("code", "")))
    return ApiError(f"Die Übernahme steht auf „{session.get('state')}“.", code="capture_state")


def _needs_new_key(session: dict) -> bool:
    return session.get("state") in ("expired", "aborted")


_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")

#: Was der Dialog sagt, wenn Server und Plugin keine gemeinsame Manifestfassung haben (RTX-M2-030).
#: Fassung und Verhandlungsergebnis stehen im Protokoll.
VERSION_MISMATCH = ("Plugin und Server passen nicht zusammen. Bitte die Plugin-Fassung verwenden, "
                    "die zur Webanwendung passt.")


def handshake_problem(handshake: dict) -> str | None:
    """Warum dieser Server nicht bedient wird — oder ``None``: Vertrag und Pluginfassung."""
    negotiation = handshake.get("negotiation") or {}
    if negotiation.get("result") not in (None, "supported"):
        log(f"Handshake: Capture-Manifest {mf.CONTRACT_VERSION} → {negotiation.get('result')}")
        return VERSION_MISMATCH
    update = handshake.get("update") or {}
    if update.get("status") == "update_required":
        return update.get("message") or "Bitte das Plugin aktualisieren; diese Fassung nimmt der Server nicht mehr an."
    return None


#: Die Hinweiszeile bei ``update_available`` (RTX-P-022) — ruhig, ohne Alarmton (``docs/design/gui-shell/texte/``).
UPDATE_HINT = "Neue Version {version} verfügbar"
UPDATE_HINT_WITHOUT_VERSION = "Eine neue Version ist verfügbar"
#: Die Beschriftung des Knopfs auf die Download-Seite und des Knopfs, der die Zeile für diese Sitzung ausblendet;
#: in allen vier Hosts gleich (RTX-P-025, Archicad: ``RINT/rendertaxi.grc``).
UPDATE_LINK = "Zur Download-Seite"
UPDATE_DISMISS = "Ausblenden"
#: Die Seite „Plugins“ der Plattform — der Rückfall, wenn der Server keine Adresse nennt (RTX-P-025).
DOWNLOAD_PAGE_PATH = "/plugins"
_HOST_KEY = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def fallback_download_url(server_url: str | None, host_key: str | None = None) -> str | None:
    """``<Serveradresse>/plugins#<Host>`` — oder ``None`` ohne brauchbare Serveradresse (RTX-P-025).

    Ein Server vor RTX-P-025 nennt in ``update.url`` keine Adresse; der Knopf „Zur Download-Seite“ führt dann
    auf die Seite „Plugins“ des Servers, mit dem das Plugin verbunden ist. Die Serveradresse durchläuft dieselbe
    Prüfung wie beim Verbinden (TLS, Klartext nur für localhost).
    """
    try:
        server = normalize_server_url(server_url or "")
    except ValueError:
        return None
    anchor = f"#{host_key}" if host_key and _HOST_KEY.match(host_key) else ""
    return f"{server}{DOWNLOAD_PAGE_PATH}{anchor}"


def _host_key() -> str | None:
    try:
        return current().key
    except RuntimeError:
        return None


def handshake_hint(handshake: dict | None, server_url: str | None = None) -> dict | None:
    """Die Hinweiszeile bei ``update_available`` — ``{"text", "url", "version"}`` oder ``None`` (RTX-P-022).

    Eine Regel für alle Python-Hosts, das Archicad-Add-on spiegelt sie in C++: ``update_required`` blockiert
    weiter über ``handshake_problem`` und ist hier kein Hinweis; ``current`` und ``unknown`` geben nichts.
    ``update.latestVersion`` fehlt bei einem Server vor RTX-P-022 — dann steht der Satz ohne Zahl. Ein Link
    aus dem Handshake nur auf ``https``: das Plugin öffnet keine fremde Adresse aus einer kaputten Antwort.
    Fehlt er, gilt ``<server_url>/plugins#<Host>`` (RTX-P-025) — der Knopf ist damit immer da, sobald das
    Plugin mit einem Server verbunden ist.
    """
    update = (handshake or {}).get("update") or {}
    if update.get("status") != "update_available":
        return None
    version = update.get("latestVersion")
    version = version if isinstance(version, str) and _VERSION.match(version) else None
    url = update.get("url")
    url = url if isinstance(url, str) and url.startswith("https://") else None
    if url is None:
        url = fallback_download_url(server_url, _host_key())
    text = UPDATE_HINT.format(version=version) if version else UPDATE_HINT_WITHOUT_VERSION
    return {"text": text, "url": url, "version": version}


class UpdateNotice:
    """Die Hinweiszeile einer Sitzung: einmal angeboten, für diese Sitzung ausblendbar (RTX-P-022).

    Jeder Handshake liefert den Hinweis neu; ``offer`` zeigt ihn, bis der Nutzer ihn ausblendet — dann bleibt
    er für dieselbe Version bis zum Neustart des Hosts weg. Eine neuere Version zeigt ihn wieder.
    ``server_url`` ist die Adresse, mit der der Handshake lief — der Rückfall des Links (RTX-P-025).
    """

    def __init__(self) -> None:
        self.hint: dict | None = None
        self._dismissed: str | None = None

    def offer(self, handshake: dict | None, server_url: str | None = None) -> dict | None:
        hint = handshake_hint(handshake, server_url)
        key = (hint or {}).get("version") or ""
        self.hint = None if hint is None or (self._dismissed is not None and self._dismissed == key) else hint
        return self.hint

    def dismiss(self) -> None:
        if self.hint is not None:
            self._dismissed = self.hint.get("version") or ""
        self.hint = None


def supports_model(handshake: dict | None) -> bool:
    """Setzt der Server Capture-Manifest 1.2.0 um? Aus ``highestSupportedVersion`` des Handshakes."""
    negotiation = (handshake or {}).get("negotiation") or {}
    highest = str(negotiation.get("highestSupportedVersion") or "")
    try:
        major, minor, _patch = (int(part) for part in highest.split("."))
    except ValueError:
        return False
    return major == 1 and minor >= int(mf.MODEL_CONTRACT_VERSION.split(".")[1])


class _FileProgress:
    """Der Fortschritt einer Datei als Satz und Gesamtprozent — höchstens alle ``INTERVAL`` Sekunden, das Ende immer.

    Der Satz nennt die Bytes der Datei („Modell übertragen 123 / 480 MB“), die Prozent gelten für alle Dateien der
    Übernahme nach Bytes (10 … 80 %).
    """

    INTERVAL = 0.25

    def __init__(self, report, role: str, before: int, total: int):
        self.report = report
        self.role = role
        self.before = before
        self.total = total
        self.last = 0.0
        self.shown = None

    def __call__(self, sent: int, size: int) -> None:
        now = time.monotonic()
        if sent < size and now - self.last < self.INTERVAL:
            return
        shown = (ways.transfer_progress(self.role, sent, size),
                 10 + (70 * min(self.before + sent, self.total)) // self.total)
        if shown == self.shown:
            return
        self.last, self.shown = now, shown
        self.report(*shown)


class Transfer:
    """Führt eine vorbereitete Übernahme aus — oder setzt eine angefangene fort.

    ``pending`` ist der gespeicherte Vorgang (siehe ``prepare``); er liegt in
    ``TransferStore`` unter dem ``sourceProjectKey`` des Dokuments.
    """

    def __init__(self, api: ApiClient, store: TransferStore, document_key: str,
                 cancel: threading.Event | None = None, progress=None):
        self.api = api
        self.store = store
        self.document_key = document_key
        self.cancel = cancel or threading.Event()
        self.progress = progress or (lambda _text, _percent: None)

    def _check_cancel(self) -> None:
        if self.cancel.is_set():
            raise Cancelled()

    def _save(self, pending: dict) -> None:
        self.store.put_pending(self.document_key, pending)

    def run(self, pending: dict) -> dict:
        directory = pending["directory"]
        with open(os.path.join(directory, "capture-manifest.json"), "rb") as handle:
            manifest_bytes = handle.read()
        if mf.sha256_hex(manifest_bytes) != pending["manifestSha256"]:
            raise ApiError("Die gespeicherte Übernahme ist beschädigt. Bitte verwerfen.", code="local_state")
        manifest = json.loads(manifest_bytes.decode("utf-8"))
        present = {a["path"]: a for a in manifest["assets"] if a["status"] == "present"}

        body = {
            "contract": manifest["contract"],
            "contractVersion": manifest["contractVersion"],
            "manifestSha256": pending["manifestSha256"],
            "files": [
                {k: a[k] for k in ("role", "path", "mediaType", "byteSize", "sha256")}
                for a in manifest["assets"] if a["status"] == "present"
            ],
            "target": target_body(pending["target"]),
        }

        version = manifest["contractVersion"]
        if version not in ("1.0.0", mf.CONTRACT_VERSION):
            # Ein MINOR-Feld erst schreiben, wenn die Gegenseite die MINOR umsetzt
            # (capture-manifest.md, §3, Regel 2) — vor der Anlage gefragt, auch beim Fortsetzen:
            # 1.2.0 (Modell) und 1.3.0 (PNG-Datenpässe).
            self.progress("Server prüfen", 2)
            source = manifest["source"]
            answer = self.api.handshake(source["host"]["version"], source["plugin"]["version"], version)
            result = (answer.get("negotiation") or {}).get("result")
            log(f"Handshake: Capture-Manifest {version} → {result}")
            if result != "supported":
                raise ApiError(VERSION_MISMATCH, code=str(result or "negotiation"))
        self.progress(f"Übernahme anmelden ({ways.label(ways.ways_of_manifest(manifest))})", 5)
        log(f"Vorgang {'fortgesetzt' if pending.get('captureId') else 'begonnen'}, Schlüssel {pending['idempotencyKey']}")
        session = self.api.create_capture(pending["idempotencyKey"], body)
        rotation = 0
        while _needs_new_key(session):
            if rotation >= MAX_KEY_ROTATIONS:
                raise ApiError("Der Server ließ die Übernahme mehrfach ablaufen. Bitte später erneut versuchen.",
                               code="capture_expired")
            rotation += 1
            log(f"Session {session.get('state')}; neuer Vorgangsschlüssel.")
            pending["idempotencyKey"] = mf.uuid_v7()
            pending["captureId"] = None
            self._save(pending)
            session = self.api.create_capture(pending["idempotencyKey"], body)

        capture_id = session["captureId"]
        if pending.get("captureId") != capture_id:
            pending["captureId"] = capture_id
            self._save(pending)
        key = pending["idempotencyKey"]
        log(f"Session {capture_id} · Zustand {session.get('state')}")

        problem = mf.check_limits(manifest, len(manifest_bytes), session.get("limits"))
        if problem:
            raise ApiError(problem, code="limit_exceeded")

        # -- Dateien -------------------------------------------------------
        for _round in range(4):
            self._check_cancel()
            files = session.get("files", [])
            if files and all(_settled(f) for f in files):
                break
            moved = False
            # Der Gesamtfortschritt nach Bytes (RTX-C4D-013): 10 … 80 % über die Dateien, die noch fehlen.
            sizes = {path: int(asset.get("byteSize") or 0) for path, asset in present.items()}
            remaining = [f for f in files if not _settled(f) and f.get("state") != "received"]
            total_bytes = max(sum(sizes.get(f.get("path"), 0) for f in remaining), 1)
            done_bytes = 0
            for file in files:
                self._check_cancel()
                state = file.get("state")
                if _settled(file) or state == "received":
                    continue
                if state not in ("missing", "uploading", "rejected"):
                    continue
                asset = present.get(file.get("path"))
                if asset is None:
                    raise ApiError(f"Der Server erwartet eine Datei, die diese Aufnahme nicht enthält: {file.get('path')}",
                                   code="asset_unexpected")
                size = sizes.get(asset["path"], 0)
                announced = _FileProgress(self.progress, asset["role"], done_bytes, total_bytes)
                announced(0, size)
                attempt = file.get("attempt", 0) if state == "uploading" else file.get("attempt", 0) + 1
                begun = self.api.file_action(capture_id, key, "begin", asset["path"], attempt)
                if _settled(begun.get("file") or {}):
                    moved = True
                    continue
                ticket = begun.get("ticket")
                if not ticket:
                    break  # Session nimmt nichts mehr an; der Zustand entscheidet
                status = self.api.put_file(ticket, os.path.join(directory, *asset["path"].split("/")),
                                           progress=announced, cancel=self.cancel)
                done_bytes += size
                log(f"{asset['role']}: PUT {status}, {asset['byteSize']} Bytes")
                completed = self.api.file_action(capture_id, key, "complete", asset["path"],
                                                 (begun.get("file") or {}).get("attempt", attempt))
                log(f"{asset['role']}: {(completed.get('file') or {}).get('state')}")
                moved = True
            session = self.api.get_capture(capture_id)
            if session.get("state") == "rejected":
                raise _first_problem(session)
            if session.get("state") in ("verified", "aborted", "expired"):
                break
            if not moved:
                break

        files = session.get("files", [])
        if not files or not all(_settled(f) for f in files):
            # Auch ein abgelehnter Versuch bleibt nicht hängen: die nächste
            # Übernahme beginnt diese Datei mit dem nächsten ``attempt``.
            raise _first_problem(session)

        # -- Manifest und Abschluss -----------------------------------------
        self._check_cancel()
        if (session.get("manifest") or {}).get("state") != "accepted":
            self.progress("Aufnahme beschreiben", 85)
            session = self.api.submit_manifest(capture_id, key, manifest_bytes)
            if session.get("state") == "rejected":
                raise _first_problem(session)
        self._check_cancel()
        self.progress("Übernahme abschließen", 92)
        session = self.api.finalize(capture_id, key)
        if session.get("state") != "verified" or not session.get("result"):
            raise _first_problem(session)

        result = session["result"]
        target = pending["target"]
        viewpoint = target.get("viewpoint") or {}
        self.store.put_assignment(self.document_key, {
            "server": pending["server"],
            "projectId": target["projectId"],
            "viewpointId": result.get("viewpointId") or viewpoint.get("viewpointId"),
        })
        self.store.remove_pending(self.document_key)
        self.progress("Übernahme abgeschlossen", 100)
        log(f"Session {capture_id} · verified")
        return {"captureId": capture_id, "result": result}

    def discard(self, pending: dict) -> None:
        """Angefangene Übernahme verwerfen: ``abort`` beim Server, lokal löschen."""
        if pending.get("captureId") and pending.get("idempotencyKey"):
            try:
                self.api.abort(pending["captureId"], pending["idempotencyKey"])
            except ApiError as error:
                log(f"Abbruch der Session war nicht möglich: {error.code or error.status}")
        self.store.remove_pending(self.document_key)


def prepare(store: TransferStore, document_key: str, server: str, target: dict,
            manifest_bytes: bytes, directory: str) -> dict:
    """Den Vorgang anlegen und sichern — **bevor** ein Aufruf hinausgeht (§7.1, Schritt 5)."""
    path = os.path.join(directory, "capture-manifest.json")
    with open(path, "wb") as handle:
        handle.write(manifest_bytes)
    pending = {
        "idempotencyKey": mf.uuid_v7(),
        "captureId": None,
        "directory": directory,
        "manifestSha256": mf.sha256_hex(manifest_bytes),
        "target": target,
        "server": server,
        "createdAt": mf.timestamp_utc(),
    }
    store.put_pending(document_key, pending)
    return pending
