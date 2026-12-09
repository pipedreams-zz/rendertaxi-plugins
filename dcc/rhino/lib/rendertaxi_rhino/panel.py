"""Die Palette von rdtx.ai in Rhino — Eto.Forms, plattformübergreifend (Windows und macOS).

``RdtxView`` baut den Inhalt in ein ``Eto.Forms.Panel``: das Rhino-Panel, das ``dock.py`` registriert (Rhino
erzeugt es, je Dokumentfenster eines), oder — geht das nicht — ein schwebendes Fenster (``RdtxWindow``).
Aufbau wie Rhinos eigene Paletten („Eigenschaften"): Abschnitte mit Überschrift, darin Zeilen mit Beschriftung
links und Wert rechts, Bedienelemente in Rhinos Größe (macOS: 11 pt, Steuerelementgröße „Small", gemessen an
„Eigenschaften" in Rhino 8.35). Bereiche: Verbindung (Einstellungen aufklappbar), Projekt, Blickpunkt, Bild,
Modell, Aus rendertaxi (Rückweg: Exporte laden und importieren, RTX-RH-005), Übernehmen; im Fuß Version und
Build-Kennung. Lange Sätze stehen im Tooltip, die Zeile ist kurz.

Breite (RTX-P-032): Eto misst ein Steuerelement mit der Breite, die sein Behälter anbietet; ist sie unendlich, meldet
eine Beschriftung mit ``WrapMode.Word`` ihre **einzeilige** Breite und eine Liste die ihres längsten Eintrags.
``Scrollable`` misst seinen Inhalt zuerst unendlich breit, bricht nur dann auf die sichtbare Breite um, wenn der
Inhalt dabei schmaler bleibt, und reicht die gemessene Breite an Rhinos Panel weiter. Eine lange Hinweiszeile machte
so das Panel mindestens so breit wie sich selbst; schmaler gezogen lief der Inhalt rechts aus dem Bild. Deshalb
hat das ``Scrollable`` eine feste Mindestgröße (``MIN_WIDTH`` × ``MIN_HEIGHT``) unabhängig vom Text, und Auswahlfelder
eine feste, kleine Wunschbreite (``FIELD_WIDTH``). Nur Zeilenbeschriftungen und Abschnittsüberschriften bleiben
einzeilig.

Beschriftungsspalte (RTX-P-032, zweite Fixrunde): Die Spalte ist so breit wie ihre längste Zeilenbeschriftung — einmal
beim Aufbau mit der Schrift der Beschriftung gemessen (``Font.MeasureString``) plus ``LABEL_SLACK``, nie schmaler als
``LABEL_WIDTH`` (``caption_width``). Mit fest 82 px stand „Zusammenführen“ als „Zusammenführe“ im Panel (Mac-Lauf
08.12.); eine künftige längere Beschriftung macht die Spalte breiter, statt abgeschnitten zu werden. Die Breite hängt
nur vom Text ab, nicht von der Panelbreite — ohne Rückkopplung mit dem Nachführen der Hinweise.

Höhe (RTX-P-032, Fixrunde): Eto misst eine Beschriftung mit gesetzter ``Width`` bei genau dieser Breite und behält die
Höhe, wenn die Ebene sie danach breiter streckt — mit fester kleiner Wunschbreite (80 px) wurden Hinweise zwölf Zeilen
hoch und ließen große Leerflächen. Deshalb bekommt jede umbrechende Beschriftung als Wunschbreite die **tatsächliche**
Breite ihrer Spalte (``RdtxView._fit_labels``): Breite des ``Scrollable`` abzüglich Rand, Rollbalken und dem, was in
ihrer Zeile daneben steht. Nachgeführt wird bei ``SizeChanged`` des ``Scrollable``, einmal mehr beim nächsten Tick des
Zeitgebers danach (beim Breiterziehen meldet ``VisibleRect`` in ``SizeChanged`` noch die alte Breite, Mac-Lauf 08.12.)
und bei jedem Zeichnen. Das ist
ohne Rückkopplung: die Breite des ``Scrollable`` bestimmt Rhino (seine Wunschgröße ist fest), sie hängt nicht vom
Inhalt ab; die Spaltenbreite ist nie größer als die sichtbare Breite, der Inhalt wird also nie breiter als das Panel.
Schaltflächen neben einer umbrechenden Beschriftung stehen in einem eigenen Stapel und behalten ihre Höhe.

Die Palette zeichnet nur; jede Handlung geht an den ``Controller``. Listen wählen über Kennungen (``Key``),
nie über Positionen. Jeder Klick läuft über ``_guarded``: eine Ausnahme wird ein Satz in der Palette, kein
Traceback. pythonnet in Rhino 8 setzt keine Eigenschaften im Konstruktor — erst erzeugen, dann setzen.
"""

from __future__ import annotations

import math
import sys

import Eto.Drawing as drawing
import Eto.Forms as forms

from . import host
from .controller import (BEAUTY, CURRENT_VIEW, MAX_TRIANGLES, MODEL_MERGES, RESOLUTION_DOCUMENT, RESOLUTION_VIEWPOINT,
                         VIEWPORT, Controller)
from .rendertaxi_client import frame, ways
from .rendertaxi_client.transport import UPDATE_DISMISS, UPDATE_LINK
from .rendertaxi_client import manifest as mf
from .rendertaxi_client.log import log_exception

NO_PROJECT = "— Projekt wählen —"
NO_VIEWPOINT = "— Blickpunkt wählen —"
# Mindestgröße des Panels, unabhängig vom Text (RTX-P-032). Unter Windows liegt der Rollbalken neben dem Inhalt,
# unter macOS darüber. Die breitesten starren Zeilen (Beschriftung und „Rahmen an Aufnahme anpassen“, die Pässe in
# zwei Spalten, Größe mit „Neu zählen“) hält ``tests/test_panel.py`` darunter.
# Angehoben um 20 px (zweite Fixrunde): die Beschriftungsspalte wuchs von 82 auf ≈ 97 px (gemessene längste
# Beschriftung „Zusammenführen“ plus ``LABEL_SLACK``); die Reserve der breitesten starren Zeile bleibt so erhalten.
MIN_WIDTH_MAC, MIN_WIDTH_WINDOWS = 320, 340
MIN_WIDTH = MIN_WIDTH_MAC if sys.platform == "darwin" else MIN_WIDTH_WINDOWS
MIN_HEIGHT = 200
# Kleinste Wunschbreite einer umbrechenden Beschriftung (sonst folgt sie ihrer Spalte, ``_fit_labels``) und feste
# Wunschbreite eines Auswahl- oder Textfelds: kein Text bestimmt die Breite des Panels.
WRAP_WIDTH = 80
FIELD_WIDTH = 80
# Rollbalken neben dem Inhalt: unter Windows immer abgezogen (er erscheint erst, wenn der Inhalt höher wird); unter
# macOS liegt er darüber — ein dauerhaft sichtbarer (Maus statt Trackpad) zählt über ``VisibleRect``.
SCROLLBAR_WIDTH = 0 if sys.platform == "darwin" else 17
# Abstand zwischen Spalten einer Zeile (``_row``) und Reserve gegen Rundung beim Nachführen der Breite.
CELL_SPACING = 6
WRAP_SLACK = 2
# Das schwebende Fenster (Ausweg ohne Panel) öffnet in dieser Größe.
WINDOW_SIZE = (380, 640)
# Rhinos Paletten unter macOS: Schrift 11 pt, Steuerelemente „Small" (Dropdown 22 px, Textfeld 19 px). Unter
# Windows ist die Standardschrift von Eto schon die von Rhino; dort bleibt sie.
FONT_SIZE = 11 if sys.platform == "darwin" else None
# Beschriftungsspalte: Untergrenze, Zuschlag auf die gemessene längste Beschriftung (Innenrand des Textfelds,
# Rundung) und die Schätzung je Zeichen, falls ``Font.MeasureString`` fehlt oder nichts liefert (``caption_width``).
LABEL_WIDTH = 82
LABEL_SLACK = 8
LABEL_CHAR = 7.0
ROW_SPACING = 4
SECTION_SPACING = 10
PADDING = 8
PASSES = (("depth", "Tiefe"), ("normal", "Normalen"), ("albedo", "Albedo"), ("object-id", "Objekt-ID"),
          ("material-id", "Material-ID"))
TARGETS = [(frame.CREATE, "Neuer Blickpunkt"), (frame.UPDATE, "Bestehenden aktualisieren")]
SIZES = [(frame.SIZE_CANVAS_DEFAULT, "Vorgabe der Leinwand"), (frame.SIZE_CAPTURE, "wie die Aufnahme")]
KINDS = [(VIEWPORT, "Ansicht (wie im Viewport)"), (BEAUTY, "Rendering (Rhino Render)")]
RESOLUTIONS = [(RESOLUTION_DOCUMENT, "Rendereinstellungen"), (RESOLUTION_VIEWPOINT, "Größe des Blickpunkt-Rahmens")]


def _font(control, bold: bool = False):
    """Schrift in Rhino-Größe; ein Fehler lässt die Standardschrift stehen (Regel 3)."""
    if FONT_SIZE is None and not bold:
        return control
    try:
        size = FONT_SIZE or drawing.SystemFonts.Default().Size
        control.Font = drawing.SystemFonts.Bold(size) if bold else drawing.SystemFonts.Default(size)
    except Exception:  # noqa: BLE001
        pass
    return control


# Jede Beschriftung mit ihrem Umbruch: Rhino setzt beim Laden eines Panels für ``Label`` rechtsbündig und
# Wortumbruch (gemessen in Rhino 8.35, macOS) — ``_align`` stellt beides nach dem Laden wieder her.
_LABELS: list = []


def _align(label, wrap: bool) -> None:
    # pythonnet nennt den Enum-Wert „None" ``NONE``.
    mode = forms.WrapMode.Word if wrap else getattr(forms.WrapMode, "NONE", None)
    if mode is not None and label.Wrap != mode:
        label.Wrap = mode
    if label.TextAlignment != forms.TextAlignment.Left:
        label.TextAlignment = forms.TextAlignment.Left


def _label(text: str = "", wrap: bool = True, bold: bool = False):
    label = forms.Label()
    label.Text = text
    if wrap:
        # Ohne Wunschbreite meldet die Beschriftung ihre einzeilige Breite an das Layout (RTX-P-032); die echte
        # Spaltenbreite setzt ``RdtxView._fit_labels``.
        label.Width = WRAP_WIDTH
    label.VerticalAlignment = forms.VerticalAlignment.Center
    _align(label, wrap)
    _LABELS.append((label, wrap))
    return _font(label, bold)


def _button(text: str, handler):
    button = forms.Button()
    button.Text = text
    button.Click += handler
    return _font(button)


def _check(text: str, handler):
    box = forms.CheckBox()
    box.Text = text
    box.CheckedChanged += handler
    return _font(box)


def _dropdown(handler=None):
    dropdown = _font(forms.DropDown())
    dropdown.Width = FIELD_WIDTH  # sonst bestimmt der längste Eintrag (Projekt, Export) die Breite des Panels
    if handler is not None:
        dropdown.SelectedIndexChanged += handler
    return dropdown


def _textbox(placeholder: str = ""):
    box = _font(forms.TextBox())
    box.Width = FIELD_WIDTH
    box.PlaceholderText = placeholder
    return box


def _stack(*controls, horizontal: bool = False, spacing: int = ROW_SPACING):
    stack = forms.StackLayout()
    stack.Orientation = forms.Orientation.Horizontal if horizontal else forms.Orientation.Vertical
    stack.Spacing = spacing
    if not horizontal:
        stack.HorizontalContentAlignment = forms.HorizontalAlignment.Stretch
    else:
        stack.VerticalContentAlignment = forms.VerticalAlignment.Center
    for control in controls:
        stack.Items.Add(forms.StackLayoutItem(control, False))
    return stack


def _cell(control, scale: bool):
    cell = forms.TableCell()
    cell.Control = control
    cell.ScaleWidth = scale
    return cell


# Was neben einer umbrechenden Beschriftung in ihrer Zeile steht: ``id(label) -> (mit Beschriftung?, [Steuerelemente])``.
_BESIDE: dict = {}
# Die Zeilenbeschriftungen (``_row``) — ihre gemeinsame Breite setzt ``RdtxView`` nach dem Aufbau (``caption_width``).
_CAPTIONS: list = []


def _upright(control):
    """Eine Schaltfläche in eigenem Stapel: die Zelle einer ``TableLayout`` streckt ihren Inhalt auf die Zeilenhöhe,
    der Stapel nicht — so bleibt „Über …“ neben einer mehrzeiligen Beschriftung so hoch wie jede Schaltfläche."""
    return _stack(control)


def _wrap_row(first, *rest, caption=None):
    """Eine Tabellenzeile: ``caption`` (feste Breite) links, ``first`` füllt die Breite, ``rest`` steht daneben
    (Schaltflächen aufrecht). Für eine umbrechende ``first`` merkt sie sich, was daneben steht (``_fit_labels``)."""
    rest = [_upright(control) if isinstance(control, forms.Button) else control for control in rest]
    if any(label is first and wrap for label, wrap in _LABELS):
        _BESIDE[id(first)] = (caption is not None, rest)
    row = forms.TableRow()
    if caption is not None:
        row.Cells.Add(_cell(caption, False))
    row.Cells.Add(_cell(first, True))
    for control in rest:
        row.Cells.Add(_cell(control, False))
    table = forms.TableLayout()
    table.Spacing = drawing.Size(CELL_SPACING, 0)
    table.Rows.Add(row)
    return table


def _row(title: str, *controls):
    """Eine Zeile wie in „Eigenschaften": Beschriftung links (Breite der Spalte), Werte rechts (füllen die Breite).

    Eine eigene ``TableLayout`` je Zeile: so verschwindet mit ``Visible = False`` die ganze Zeile.
    """
    caption = _label(title, wrap=False)
    caption.Width = LABEL_WIDTH  # vorläufig; nach dem Aufbau die gemessene Spaltenbreite
    _CAPTIONS.append(caption)
    return _wrap_row(controls[0], *controls[1:], caption=caption)


def _text_width(label) -> float:
    """Einzeilige Breite des Texts in der Schrift der Beschriftung; ohne Messung geschätzt (``LABEL_CHAR``)."""
    text = label.Text or ""
    if not text:
        return 0.0
    try:
        font = label.Font
        if font is None:
            font = drawing.SystemFonts.Default()
        width = float(font.MeasureString(text).Width)
        if width > 0:
            return width
    except Exception:  # noqa: BLE001 — ohne Messung gilt die Schätzung (Regel 3)
        pass
    return len(text) * LABEL_CHAR


def caption_width(captions) -> int:
    """Breite der Beschriftungsspalte: die längste Beschriftung plus ``LABEL_SLACK``, mindestens ``LABEL_WIDTH``."""
    widths = [_text_width(caption) for caption in captions]
    return max([LABEL_WIDTH] + [math.ceil(width) + LABEL_SLACK for width in widths if width > 0])


def _natural_width(control) -> float:
    """Breite eines Steuerelements neben einer Beschriftung: die tatsächliche, solange Eto sie noch nicht kennt
    geschätzt (Schaltfläche: Text plus Rand) — die Spalte ist dann eher zu schmal als zu breit."""
    try:
        width = control.Width
    except Exception:  # noqa: BLE001
        width = -1
    if width and width > 0:
        return width
    if isinstance(control, forms.StackLayout):
        return max((_natural_width(item.Control) for item in control.Items), default=0)
    if isinstance(control, forms.Button):
        return len(control.Text or "") * 7 + 24
    return 0


def _grid(controls, columns: int = 2):
    """Kontrollkästchen nebeneinander — die Pässe in zwei Spalten statt fünf Zeilen."""
    table = forms.TableLayout()
    table.Spacing = drawing.Size(8, 2)
    for start in range(0, len(controls), columns):
        row = forms.TableRow()
        for index in range(columns):
            control = controls[start + index] if start + index < len(controls) else forms.Label()
            row.Cells.Add(_cell(control, True))
        table.Rows.Add(row)
    return table


class Section:
    """Ein senkrechter Stapel, der nur seine sichtbaren Teile trägt — eine ausgeblendete Zeile hinterlässt so
    keinen Abstand (Eto rechnet den Abstand auch für unsichtbare Einträge, gemessen in Rhino 8.35)."""

    def __init__(self, controls, spacing: int = ROW_SPACING):
        self.controls = list(controls)
        self.stack = _stack(*self.controls, spacing=spacing)
        self._shown = list(self.controls)

    def relayout(self) -> None:
        shown = [control for control in self.controls if control.Visible]
        if shown == self._shown:
            return
        self.stack.Items.Clear()
        for control in shown:
            self.stack.Items.Add(forms.StackLayoutItem(control, False))
        self._shown = shown


def _fill(dropdown, items, selected) -> None:
    """Einträge ``(Kennung, Text)`` setzen und die Wahl über die Kennung halten."""
    current = [(item.Key, item.Text) for item in dropdown.Items]
    if current != list(items):
        dropdown.Items.Clear()
        for key, text in items:
            entry = forms.ListItem()
            entry.Key = key
            entry.Text = text
            dropdown.Items.Add(entry)
    if dropdown.SelectedKey != selected:
        dropdown.SelectedKey = selected


def size_line(c: Controller) -> str:
    """Die Zielgröße in einer kurzen Zeile („Zielgröße 16:9, <lange Kante> px"); der ganze Satz steht im Tooltip."""
    form = c.form
    known = frame.canvas_default(c.state.handshake)
    if form.size == frame.SIZE_CAPTURE:
        if form.target_mode != frame.CREATE and not form.fit_to_capture:
            return "Zielgröße wie Aufnahme — nur mit Anpassen"
        return f"Zielgröße wie Aufnahme, ab {known[1]} px" if known else "Zielgröße wie Aufnahme"
    return f"Zielgröße {known[0]}, {known[1]} px" if known else "Zielgröße: Vorgabe der Leinwand"


def model_line(c: Controller) -> str:
    """Der Modellhinweis in einer Zeile — Dreiecke, Objekte, Dateigröße; Einzelheiten im Tooltip."""
    problem = c.model_problem()
    if problem:
        return problem
    estimate = c.model_estimate
    cap = ((c.state.handshake or {}).get("limits") or {}).get("maxGeometryBytes")
    limit = f", bis {cap / 1048576:.0f} MB" if cap else ""
    if estimate is None:
        return f"Noch nicht gezählt{limit}"
    triangles = f"{estimate.triangles:,}".replace(",", " ")
    text = f"≈ {triangles} Dreiecke, {estimate.objects} Objekte{limit}"
    return ("Zu groß: " if estimate.triangles > MAX_TRIANGLES else "") + text


class RdtxView:
    """Der Inhalt der Palette in einem ``Eto.Forms.Panel`` — ``container`` ist das Panel von Rhino."""

    def __init__(self, controller: Controller, container=None, peers=None):
        self.controller = controller
        self.container = container if container is not None else forms.Panel()
        self._peers = peers or (lambda: [self])
        self._updating = False
        self._settings_shown = False
        self._connected_shown = None
        self._sections = []
        self._closed = False
        self.alive = True
        self.caption = host.MARK
        self._wrap_widths = {}
        self._fitting = False
        self.label_width = LABEL_WIDTH  # bis zur Messung nach dem Aufbau (ein frühes ``SizeChanged`` findet sie)
        self._refit = False  # ``SizeChanged`` war da: beim nächsten Tick noch einmal nachführen
        del _LABELS[:]
        del _CAPTIONS[:]
        _BESIDE.clear()
        self._build()
        self._labels = list(_LABELS)
        self._beside = dict(_BESIDE)
        self._captions = list(_CAPTIONS)
        del _LABELS[:]
        del _CAPTIONS[:]
        _BESIDE.clear()
        # Einmal beim Aufbau: die Spalte zeigt die längste Beschriftung ganz; danach fest (keine Rückkopplung).
        self.label_width = caption_width(self._captions)
        for caption in self._captions:
            caption.Width = self.label_width
        self.timer = forms.UITimer()
        self.timer.Interval = 0.2
        self.timer.Elapsed += self._tick
        try:
            self.container.Load += self._load
            self.container.UnLoad += self._unload
        except Exception:  # noqa: BLE001 — ohne die Ereignisse läuft der Zeitgeber durch
            pass
        self.refresh()
        self.timer.Start()

    # -- Aufbau -----------------------------------------------------------

    def _build(self) -> None:
        c = self.controller
        # Verbindung
        self.status = _label("Nicht verbunden")
        self.code = _label("")
        self.connect = _button("Verbinden", self._guarded(c.connect))
        self.open_login = _button("Anmeldeseite öffnen", self._guarded(c.open_login))
        self.cancel_login = _button("Abbrechen", self._guarded(c.cancel))
        self.sign_out = _button("Abmelden", self._guarded(c.sign_out))
        self.server = _textbox()
        self.device = _textbox("optional")
        self.debug = _check("Ausführliches Protokoll", lambda *_: None)
        self.save = _button("Einstellungen sichern", self._guarded(self._save_settings))
        self.settings = forms.Expander()
        self.settings.Header = _label("Einstellungen", wrap=False)
        self.settings.Content = _stack(_row("Server", self.server), _row("Gerät", self.device),
                                       _row("", self.debug), _row("", self.save))
        self.login_row = _stack(self.open_login, self.cancel_login, horizontal=True)
        # Neue Version (RTX-P-022): eine ruhige Zeile mit Link, nicht blockierend, für diese Sitzung ausblendbar.
        self.update_text = _label("")
        self.update_open = _button(UPDATE_LINK, self._guarded(c.open_update))
        self.update_dismiss = _button(UPDATE_DISMISS, self._guarded(c.dismiss_update))
        self.update_row = _stack(self.update_text, _stack(self.update_open, self.update_dismiss, horizontal=True))
        self.connection = self._section("Verbindung", self.status, self.code, self.login_row,
                                        _stack(self.connect, self.sign_out, horizontal=True), self.update_row,
                                        self.settings)
        # Projekt
        self.project = _dropdown(self._on_project)
        self.refresh_button = _button("Aktualisieren", self._guarded(c.refresh))
        self.create_project = _button("Projekt anlegen …", self._guarded(c.new_project))
        # Die beiden Knöpfe ohne leere Beschriftungsspalte davor: so bleibt die Zeile unter der Mindestbreite.
        self.project_group = self._section("Projekt", _row("", self.project),
                                           _stack(self.refresh_button, self.create_project, horizontal=True))
        # Blickpunkt
        self.view = _dropdown(self._on_view)
        self.target_mode = _dropdown()
        _fill(self.target_mode, TARGETS, frame.CREATE)
        self.target_mode.SelectedIndexChanged += self._on_target_mode
        self.viewpoint_name = _textbox("Name des Blickpunkts")
        self.viewpoint_name.TextChanged += self._on_name
        self.viewpoint = _dropdown(self._on_viewpoint)
        self.fit = _check("Rahmen an Aufnahme anpassen", self._on_fit)
        self.size = _dropdown()
        _fill(self.size, SIZES, frame.SIZE_CANVAS_DEFAULT)
        self.size.SelectedIndexChanged += self._on_size
        self.size_text = _label("")
        self.aspect = _label("")
        self.name_row = _row("Name", self.viewpoint_name)
        self.viewpoint_row = _row("Blickpunkt", self.viewpoint)
        self.fit_row = _row("", self.fit)
        self.viewpoint_group = self._section("Blickpunkt", _row("Ansicht", self.view),
                                             _row("Ziel", self.target_mode), self.name_row, self.viewpoint_row,
                                             self.fit_row, _row("Rahmen", self.size), _row("", self.size_text),
                                             self.aspect)
        # Bild
        self.send_image = _check("Bild senden", self._on_send_image)
        self.kind = _dropdown()
        _fill(self.kind, KINDS, VIEWPORT)
        self.kind.SelectedIndexChanged += self._on_kind
        self.resolution = _dropdown()
        _fill(self.resolution, RESOLUTIONS, RESOLUTION_DOCUMENT)
        self.resolution.SelectedIndexChanged += self._on_resolution
        self.resolution_row = _row("Größe", self.resolution)
        self.frame_text = _label("")
        self.pass_checks = {}
        for role, title in PASSES:
            box = _check(title, self._on_pass)
            box.Tag = role
            self.pass_checks[role] = box
        self.pass_hint = _label("")
        self.bit_depth = _dropdown()
        _fill(self.bit_depth, [(str(value), text) for value, text in mf.DATA_PASS_BIT_DEPTH_OPTIONS],
              str(mf.DEFAULT_DATA_PASS_BIT_DEPTH))
        self.bit_depth.SelectedIndexChanged += self._on_bit_depth
        self.bit_depth.ToolTip = mf.DATA_PASS_BIT_DEPTH_LABEL
        self.pass_hint_row = _row("", self.pass_hint)
        self.passes = self._section(None, _row("Pässe", _grid([self.pass_checks[role] for role, _ in PASSES])),
                                    self.pass_hint_row, _row("Bittiefe", self.bit_depth))
        self.image_group = self._section("Bild", _row("", self.send_image), _row("Art", self.kind),
                                         self.resolution_row, _row("Ausschnitt", self.frame_text), self.passes)
        # Modell (RTX-RH-003)
        self.send_model = _check("Modell senden", self._on_send_model)
        self.model_without_materials = _check("ohne Materialien", self._on_model_without_materials)
        self.model_merge = _dropdown(self._on_model_merge)
        self.model_merge.ToolTip = ("Nach Material: ein Objekt je Material, benannt wie das Material. "
                                    "Objekte behalten: ein Objekt je Rhino-Objekt mit seinem Namen.")
        self.model_hint = _label("")
        self.count = _button("Neu zählen", self._guarded(c.count_model))  # aufrecht neben dem Hinweis (_row)
        self.model_row = _row("Größe", self.model_hint, self.count)
        self.merge_row = _row("Zusammenführen", self.model_merge)
        self.materials_row = _row("", self.model_without_materials)
        self.model_group = self._section("Modell", _row("", self.send_model), self.merge_row, self.materials_row,
                                         self.model_row)
        # Aus rendertaxi (Rückweg, RTX-RH-005): Exporte des Projekts laden, einen wählen, importieren oder ersetzen.
        self.load_exports = _button("Exporte laden", self._guarded(c.load_exports))
        self.export_choice = _dropdown(self._on_export)
        self.import_button = _button("Importieren", self._guarded(self._import_selected))
        self.exports_note = _label("")
        self.export_row = _row("Export", self.export_choice)
        self.import_row = _row("", self.import_button)
        self.exports_group = self._section("Aus rendertaxi", _row("", self.load_exports), self.export_row,
                                           self.import_row, self.exports_note)
        # Übernehmen
        self.summary = _label("")
        self.capture = _button("Bild übernehmen", self._guarded(c.capture))
        self.resume = _button("Fortsetzen", self._guarded(c.resume))
        self.discard = _button("Verwerfen", self._guarded(c.discard))
        self.pending_text = _label("")
        self.progress = forms.ProgressBar()
        self.progress.MinValue = 0
        self.progress.MaxValue = 100
        self.progress_text = _label("")
        self.cancel = _button("Abbrechen", self._guarded(c.cancel))
        self.message = _label("")
        self.open_result = _button("Im Browser öffnen", self._guarded(c.open_result))
        self.resume_row = _stack(self.resume, self.discard, horizontal=True)
        self.transfer_group = self._section("Übernehmen", self.summary, self.capture, self.pending_text,
                                            self.resume_row, self.progress, self.progress_text, self.cancel,
                                            self.message, self.open_result)
        # Fuß
        untested = host.untested_note()  # RTX-P-023: eine neuere Fassung läuft „ungeprüft“
        self.footer = _label(f"{host.MARK} {host.PLUGIN_VERSION} · {host.build_text()}"
                             + (f" · {untested}" if untested else ""))
        self.about = _button("Über …", self._guarded(self._show_about))
        # Fußzeile als Tabelle: die Zeile bekommt die Restbreite und bricht dort um, „Über …“ bleibt aufrecht daneben.
        self.footer_row = _wrap_row(self.footer, self.about)

        body = self._section(None, self.connection, self.project_group, self.viewpoint_group, self.image_group,
                             self.model_group, self.exports_group, self.transfer_group, self.footer_row,
                             spacing=SECTION_SPACING)
        body.Padding = drawing.Padding(PADDING)
        scroll = forms.Scrollable()
        scroll.Border = getattr(forms.BorderType, "NONE", scroll.Border)
        scroll.ExpandContentWidth = True
        # Feste Mindestgröße: Rhino nimmt die Wunschgröße des Inhalts als Mindestgröße des Panels (RTX-P-032).
        scroll.Width = MIN_WIDTH
        scroll.Height = MIN_HEIGHT
        scroll.Content = body
        scroll.SizeChanged += self._on_resize
        self.scroll = scroll
        self.container.Content = scroll

    def _section(self, title, *controls, spacing: int = ROW_SPACING):
        """Ein Abschnitt mit Überschrift (wie „Viewport" in „Eigenschaften"); ``None``: ohne Überschrift."""
        head = [_label(title, wrap=False, bold=True)] if title else []
        section = Section(head + list(controls), spacing)
        self._sections.append(section)
        return section.stack

    def _column_width(self) -> int:
        """Die Breite, in der der Inhalt steht: Breite des ``Scrollable`` (setzt Rhino; vor dem Laden die
        Wunschbreite ``MIN_WIDTH``) abzüglich Rollbalken und Rand. Ein sichtbarer Bereich, der schmaler ist (macOS mit
        dauerhaftem Rollbalken), gilt."""
        width = self.scroll.Width
        inner = (width if width and width > 0 else MIN_WIDTH) - SCROLLBAR_WIDTH
        try:
            visible = self.scroll.VisibleRect.Width
            if 0 < visible < inner:
                inner = visible
        except Exception:  # noqa: BLE001 — ohne VisibleRect (Stub, ältere Eto) zählt die Breite
            pass
        return int(inner) - 2 * PADDING - WRAP_SLACK

    def _fit_labels(self) -> None:
        """Jede umbrechende Beschriftung bekommt die Breite ihrer Spalte als Wunschbreite — Eto misst die Höhe bei
        genau dieser Breite (RTX-P-032). Gesetzt wird nur, was sich ändert; das ändert nie die Breite des
        ``Scrollable`` und löst deshalb kein weiteres ``SizeChanged`` aus."""
        if self._fitting:
            return
        self._fitting = True
        try:
            column = self._column_width()
            for label, wrap in self._labels:
                if not wrap:
                    continue
                captioned, beside = self._beside.get(id(label), (False, ()))
                fixed = (self.label_width + CELL_SPACING if captioned else 0) + CELL_SPACING * len(beside)
                width = max(WRAP_WIDTH, column - fixed - int(sum(_natural_width(c) for c in beside)))
                if self._wrap_widths.get(id(label)) != width:
                    self._wrap_widths[id(label)] = width
                    label.Width = width
        finally:
            self._fitting = False

    def _on_resize(self, *_):
        # Beim Breiterziehen meldet ``VisibleRect`` hier noch die alte Breite: nichts ändert sich, die Hinweise
        # behielten die Höhe der schmalen Breite. Nach dem Layout (nächster Tick) stimmt sie — dann noch einmal.
        self._refit = True
        try:
            self._fit_labels()
        except Exception as error:  # noqa: BLE001 — Regel 3
            log_exception("Fehler beim Anpassen der Breite", error)

    # -- Ereignisse --------------------------------------------------------

    def _guarded(self, action):
        def handler(*_args):
            try:
                action()
            except Exception as error:  # noqa: BLE001 — nie ein Traceback in der Palette
                log_exception("Fehler in der Palette", error)
                self.controller._set_error(str(error) or "Unerwarteter Fehler — Einzelheiten stehen im Protokoll.")
            self._refresh_all()
        return handler

    def _changed(self, action):
        """Ein Listenwechsel des Nutzers — nicht der, den ``refresh`` beim Füllen auslöst."""
        if self._updating:
            return
        self._guarded(action)()

    def _on_project(self, *_):
        self._changed(lambda: self.controller.select_project(self.project.SelectedKey or None))

    def _on_view(self, *_):
        self._changed(lambda: self.controller.select_view(self.view.SelectedKey or CURRENT_VIEW))

    def _on_target_mode(self, *_):
        self._changed(lambda: setattr(self.controller.form, "target_mode", self.target_mode.SelectedKey))

    def _on_name(self, *_):
        if not self._updating:
            self.controller.form.viewpoint_name = self.viewpoint_name.Text or ""

    def _on_viewpoint(self, *_):
        self._changed(lambda: setattr(self.controller.form, "viewpoint_id", self.viewpoint.SelectedKey or None))

    def _on_fit(self, *_):
        self._changed(lambda: setattr(self.controller.form, "fit_to_capture", bool(self.fit.Checked)))

    def _on_size(self, *_):
        self._changed(lambda: setattr(self.controller.form, "size", self.size.SelectedKey))

    def _on_send_image(self, *_):
        self._changed(lambda: self.controller.set_send_image(bool(self.send_image.Checked)))

    def _on_send_model(self, *_):
        self._changed(lambda: self.controller.set_send_model(bool(self.send_model.Checked)))

    def _on_model_without_materials(self, *_):
        self._changed(lambda: self.controller.set_model_without_materials(bool(self.model_without_materials.Checked)))

    def _on_model_merge(self, *_):
        self._changed(lambda: self.controller.set_model_merge(self.model_merge.SelectedKey))

    def _on_export(self, *_):
        self._changed(lambda: None)

    def _import_selected(self) -> None:
        asset_id = self.export_choice.SelectedKey
        if asset_id:
            self.controller.import_export(asset_id)

    def _on_kind(self, *_):
        self._changed(lambda: setattr(self.controller.form, "capture_kind", self.kind.SelectedKey))

    def _on_resolution(self, *_):
        self._changed(lambda: setattr(self.controller.form, "resolution", self.resolution.SelectedKey))

    def _on_pass(self, sender, *_):
        def apply():
            role = sender.Tag
            if sender.Checked:
                self.controller.form.passes.add(role)
            else:
                self.controller.form.passes.discard(role)
        self._changed(apply)

    def _on_bit_depth(self, *_):
        self._changed(lambda: self.controller.set_data_pass_bit_depth(int(self.bit_depth.SelectedKey or 8)))

    def _save_settings(self) -> None:
        self.controller.save_settings(self.server.Text or "", self.device.Text or "", bool(self.debug.Checked))
        for view in self._peers():
            view._settings_shown = False

    def _show_about(self) -> None:
        c = self.controller
        try:
            rhino = c.adapter.host_version()
        except Exception:  # noqa: BLE001
            rhino = "unbekannt"
        lines = [f"{host.MARK} für Rhino", f"Fassung {host.PLUGIN_VERSION}", host.build_text(),
                 f"Kennung {host.CLIENT_ID}", f"Server {c.state.server or '—'}", f"Rhino {rhino}"]
        forms.MessageBox.Show(self.container, "\n".join(lines), f"Über {host.MARK}")

    def _tick(self, *_):
        try:
            if self._refit:
                self._refit = False
                self._fit_labels()
            if self.controller.pump():
                self._refresh_all()
            elif self.controller.state.job is not None:
                self.refresh()
        except Exception as error:  # noqa: BLE001
            log_exception("Fehler im Zeitgeber", error)

    def _load(self, *_):
        if self.disposed():
            return
        self.alive = True
        self.timer.Start()
        self.refresh()

    def _unload(self, *_):
        # Rhino nimmt das Panel aus der Leiste (Reiter geschlossen, Dokumentfenster zu); eine laufende
        # Übertragung läuft weiter und erscheint, sobald die Palette wieder offen ist.
        self.alive = False
        self.timer.Stop()

    def close(self) -> None:
        """Für immer zu (Fenster geschlossen): kein Zeitgeber, kein Zeichnen mehr."""
        self._closed = True
        self._unload()

    def disposed(self) -> bool:
        """Entsorgt — das Fenster ist zu, oder Rhino hat das Panel freigegeben (``IsDisposed``)."""
        try:
            return self._closed or bool(getattr(self.container, "IsDisposed", False))
        except Exception:  # noqa: BLE001 — im Zweifel weiter zeichnen
            return self._closed

    def _refresh_all(self) -> None:
        for view in self._peers():
            view.refresh()

    # -- Zeichnen ----------------------------------------------------------

    def refresh(self) -> None:
        self._updating = True
        try:
            self._refresh()
            for section in self._sections:
                section.relayout()
            for label, wrap in self._labels:
                _align(label, wrap)
            self._fit_labels()
        except Exception as error:  # noqa: BLE001 — Regel 3: ein Fehler beim Zeichnen schließt nichts
            log_exception("Fehler beim Zeichnen", error)
        finally:
            self._updating = False

    def _refresh(self) -> None:
        c, state, form = self.controller, self.controller.state, self.controller.form
        busy = state.job is not None
        if not self._settings_shown:
            # Nur beim Öffnen und nach „Einstellungen sichern" — sonst überschriebe das Zeichnen eine Eingabe.
            settings = c.settings()
            self.server.Text = settings.get("serverUrl") or ""
            self.device.Text = settings.get("deviceName") or ""
            self.debug.Checked = bool(settings.get("debugLogging"))
            self._settings_shown = True

        # Verbindung
        if state.code:
            self.status.Text = "Anmeldung im Browser bestätigen"
            self.code.Text = f"Code {state.code.get('userCode', '')} — {state.code.get('verificationUri', '')}"
        elif state.connected and state.identity:
            who = state.identity.get("user") or state.identity.get("email") or ""
            self.status.Text = f"Angemeldet als {who}"
            self.code.Text = state.identity.get("organization") or ""
        else:
            self.status.Text = "Nicht verbunden"
            self.code.Text = state.server or ""
        self.code.Visible = bool(self.code.Text)
        self.login_row.Visible = self.open_login.Visible = self.cancel_login.Visible = bool(state.code)
        self.connect.Visible = not state.connected and not state.code
        self.connect.Enabled = not busy
        self.sign_out.Visible = state.connected
        self.sign_out.Enabled = not busy
        hint = c.notice.hint if state.connected else None
        self.update_row.Visible = self.update_text.Visible = hint is not None
        self.update_text.Text = hint["text"] if hint else ""
        self.update_open.Visible = bool(hint and hint.get("url"))
        self.update_dismiss.Visible = hint is not None
        self.save.Enabled = not busy
        connected = state.connected
        if self._connected_shown != connected:
            # Einstellungen aufgeklappt, solange keine Verbindung steht; danach zu — der Nutzer kann sie öffnen.
            self.settings.Expanded = not connected
            self._connected_shown = connected

        for group in (self.project_group, self.viewpoint_group, self.image_group, self.model_group,
                      self.exports_group, self.transfer_group):
            group.Visible = connected
        if not connected:
            self._messages(state)
            self.transfer_group.Visible = bool(state.message or state.error)
            return

        # Projekt
        _fill(self.project, [("", NO_PROJECT)] + list(state.projects), form.project_id or "")
        self.refresh_button.Enabled = self.create_project.Enabled = not busy

        # Blickpunkt
        _fill(self.view, c.views(), form.view_key)
        c.suggest_viewpoint_name()
        _fill(self.target_mode, TARGETS, form.target_mode)
        creating = form.target_mode == frame.CREATE
        self.name_row.Visible = self.viewpoint_name.Visible = creating
        if creating and self.viewpoint_name.Text != form.viewpoint_name:
            self.viewpoint_name.Text = form.viewpoint_name
        viewpoints = state.viewpoints.get(form.project_id or "", [])
        _fill(self.viewpoint, [("", NO_VIEWPOINT)] + list(viewpoints), form.viewpoint_id or "")
        self.viewpoint_row.Visible = self.fit_row.Visible = not creating
        self.viewpoint.Visible = self.fit.Visible = not creating
        self.fit.Checked = form.fit_to_capture
        _fill(self.size, SIZES, form.size)
        self.size_text.Text = size_line(c)
        self.size_text.ToolTip = self.size.ToolTip = c.size_text()
        hint = c.aspect_hint()
        self.aspect.Text = hint or ""
        self.aspect.Visible = bool(hint)

        # Bild
        self.send_image.Checked = form.send_image
        _fill(self.kind, KINDS, form.capture_kind)
        self.resolution_row.Visible = self.resolution.Visible = form.target_mode == frame.UPDATE
        _fill(self.resolution, RESOLUTIONS, form.resolution)
        try:
            width, height = c.capture_size() or c.document_size()
            self.frame_text.Text = f"{width} × {height}"
        except Exception:  # noqa: BLE001 — ohne Dokument keine Größe
            self.frame_text.Text = "Kein Rhino-Dokument geöffnet."
        beauty = form.capture_kind == BEAUTY
        self.passes.Visible = beauty
        if beauty:
            hints = []
            for spec, pass_state, pass_hint in c.adapter.pass_rows():
                box = self.pass_checks.get(spec.role)
                if box is None:
                    continue
                box.Enabled = pass_state == "available"
                box.Checked = spec.role in form.passes and pass_state == "available"
                box.ToolTip = "" if pass_state == "available" else (pass_hint or "")
                if pass_state != "available" and pass_hint and pass_hint not in hints:
                    hints.append(pass_hint)
            allowed = ((state.handshake or {}).get("limits") or {}).get("allowedMediaTypes")
            if allowed is not None and mf.PNG_MEDIA_TYPE not in allowed:
                hints.append("Dieser Server nimmt noch keine Pässe an; übertragen wird das Bild.")
            self.pass_hint.Text = " ".join(hints)
            self.pass_hint_row.Visible = self.pass_hint.Visible = bool(hints)
            _fill(self.bit_depth, [(str(value), text) for value, text in mf.DATA_PASS_BIT_DEPTH_OPTIONS],
                  str(c.data_pass_bit_depth()))

        # Modell
        self.send_model.Checked = form.send_model
        self.model_without_materials.Checked = form.model_without_materials
        _fill(self.model_merge, list(MODEL_MERGES), form.model_merge)
        self.materials_row.Visible = self.model_without_materials.Visible = self.count.Visible = form.send_model
        self.merge_row.Visible = self.model_merge.Visible = form.send_model
        self.model_row.Visible = form.send_model
        self.count.Enabled = not busy
        details = c.model_hint()
        self.model_hint.Text = model_line(c) if form.send_model else ""
        self.model_hint.ToolTip = details
        self.model_hint.Visible = bool(self.model_hint.Text)

        # Aus rendertaxi
        self._refresh_exports(busy)

        # Übernehmen
        try:
            chosen = c.chosen()
            self.summary.Text = ways.summary(chosen) + (f" {chosen.hint}" if chosen.hint else "")
            self.capture.Text = f"{ways.label(chosen)} übernehmen"
            can_capture = True
        except ValueError as error:
            self.summary.Text = str(error)
            self.capture.Text = "Übernehmen"
            can_capture = False
        pending = c.pending()
        self.capture.Visible = not pending
        self.capture.Enabled = can_capture and not busy
        self.pending_text.Visible = self.resume_row.Visible = self.resume.Visible = self.discard.Visible = bool(pending)
        if pending:
            created = (pending.get("createdAt") or "")[:16].replace("T", " ")
            self.pending_text.Text = f"Offene Übernahme vom {created} UTC"
            self.resume.Enabled = self.discard.Enabled = not busy
        self._messages(state)
        self.open_result.Visible = bool(state.result and state.result.get("openUrl"))

    def _refresh_exports(self, busy: bool) -> None:
        """Die Exporte des Projekts in einer Liste; der Knopf heißt „Ersetzen“, wenn der gewählte schon im Dokument
        steht, und ist aus, solange der Export keine Datei hat."""
        c = self.controller
        self.load_exports.Enabled = not busy and bool(c.form.project_id)
        rows = c.export_rows() or []
        selected = self.export_choice.SelectedKey
        if selected not in [row["assetId"] for row in rows]:
            selected = rows[0]["assetId"] if rows else ""
        _fill(self.export_choice, [(row["assetId"], row["label"]) for row in rows], selected)
        row = next((row for row in rows if row["assetId"] == selected), None)
        self.export_row.Visible = self.export_choice.Visible = bool(rows)
        self.import_row.Visible = self.import_button.Visible = row is not None
        if row is not None:
            self.export_choice.ToolTip = row["label"]
            self.import_button.Text = ("Ersetzen" if row["imported"] else "Importieren") if row["hasFile"] \
                else "Ohne Datei"
            self.import_button.Enabled = not busy and row["hasFile"]
        self.exports_note.Text = c.exports_note()
        self.exports_note.Visible = bool(self.exports_note.Text)

    def _messages(self, state) -> None:
        if state.progress:
            text, percent = state.progress
            self.progress.Visible = self.progress_text.Visible = True
            self.progress.Value = max(0, min(100, int(percent)))
            self.progress_text.Text = f"{text} ({percent} %)"
        else:
            self.progress.Visible = False
            self.progress_text.Visible = state.job is not None
            self.progress_text.Text = "Bitte warten …" if state.job is not None else ""
        self.cancel.Visible = state.job is not None and state.job.label in ("transfer", "connect", "import")
        self.message.Text = state.error or state.message or ""
        self.message.Visible = bool(self.message.Text)
        self.message.TextColor = drawing.Colors.Red if state.error else drawing.SystemColors.ControlText


class RdtxWindow(forms.Form):
    """Ausweg, wenn Rhino das Panel nicht annimmt: dieselbe Palette als schwebendes Fenster (wie bis 0.2.x)."""

    def __init__(self, view: RdtxView):
        super().__init__()
        self.view = view
        self.Title = f"{host.MARK} {host.PLUGIN_VERSION}"
        self.Resizable = True
        self.MinimumSize = drawing.Size(MIN_WIDTH, MIN_HEIGHT)
        self.ClientSize = drawing.Size(*WINDOW_SIZE)
        self.Content = view.container
