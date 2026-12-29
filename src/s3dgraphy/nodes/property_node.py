import re

from .paradata_node import ParadataNode

#: The property whose value is its shape: ``value`` is the uuid of the
#: SemanticShape and ``description`` stays what it is (MICRO valore-proprietà,
#: E.D. 28 Oct 2026). Same spelling as ``geometry.proxy.GEOMETRY_PROPERTY_TYPE``.
GEOMETRY_PROPERTY = "geometry"

#: The property whose description is its own text once it says more than the
#: value (MICRO-K-DEFINIZIONE-E-PASSI, E.D. 17 Nov 2026): the PropertyNode
#: ``definition`` holds the DEFINITION in its value («fondazione in opera
#: cementizia») and the INTERPRETATION, the argued text of the ICCD sheet, in
#: its description — one node, one chain of sources for both. While the two
#: are equal (every EM GraphML template) there is no interpretation.
DEFINITION_PROPERTY = "definition"

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def is_uuid_pointer(value) -> bool:
    """True when ``value`` is a bare uuid: a pointer to a node, not a datum."""
    return isinstance(value, str) and bool(_UUID_RE.match(value.strip()))


def _as_text(value):
    """The text a value mirrors to: ``""`` for nothing, the string of a scalar,
    ``None`` for what has no single text (a dict, a list) and is not mirrored."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (bool, int, float)):
        return str(value)
    return None


def _number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def _same(a, b):
    """The two texts say the same value: equal, or one number (200, 200.0)."""
    if a.strip() == b.strip():
        return True
    x, y = _number(a), _number(b)
    return x is not None and x == y


#: what parts the value from its reason in a description: «1400 — a reason»
REASON_MARK = "—"


def _reason_after(text, value):
    """The part of ``text`` after ``value`` («1400 — a reason» → « — a
    reason»), or None when the text does not begin with it."""
    if value and text.startswith(value) and text[len(value):].lstrip().startswith(REASON_MARK):
        return text[len(value):]
    return None


# PropertyNode Class - Subclass of ParadataNode
class PropertyNode(ParadataNode):
    """
    Nodo che rappresenta una proprietà associata a un altro nodo.

    Più proprietari (E.D., revisione della scrivania v7). Una PropertyNode può
    avere più ``has_property`` entranti: un'unità può ISTANZIARE la proprietà
    di un'altra (una USV/s prende il ``material`` della US che completa). La
    proprietà resta UNA — un valore, una catena di paradata — con più
    proprietari. L'eredità è dichiarata, mai automatica: il secondo
    ``has_property`` porta ``attributes["inherited"] = True``
    (``s3dgraphy.ownership.inherit_property``). La proprietà resta nel
    ParadataNodeGroup del proprietario ORIGINARIO, quello che l'ha creata; gli
    altri la riferiscono con il loro ``has_property`` e mai con un gruppo.
    Chi è l'originario lo dice ``ownership.original_owner`` (la marca, poi il
    gruppo, poi il timbro ``created_at``; altrimenti non è dichiarato).

    Il valore in due posti (E.D., 28 ott 2026). Il valore storico di EM sta in
    ``description`` (yEd/GraphML, i lettori vecchi); ``value`` (``data.value``
    in em.json) lo specchia. Ogni assegnazione di uno dei due riscrive l'altro;
    alla nascita, se arriva uno solo, l'altro lo copia; se arrivano tutti e due
    diversi il dato è ``value`` e ``description`` è un commento. Svuotare uno
    svuota l'altro se erano allineati.

    Il commento non si perde (MICRO-LOS1, E.D. 29 dic 2026: riaprire e salvare
    non toglie una parola). Una ``description`` che dice altro dal valore, come
    «1400 — Data messa d'ufficio: da ricontrollare.», resta com'è
    (:meth:`own_text`). Se il valore cambia, cambia solo il valore scritto in
    testa: «1450 — Data messa d'ufficio…». Scrivere il commento non tocca il
    valore. Un numero nudo diverso dal valore non è un commento, è uno specchio
    rimasto indietro: vince ``value``, come prima.

    Eccezioni: la proprietà ``geometry`` (il valore è l'uuid della
    shape) e ogni ``value`` che è un uuid nudo (un puntatore): lì i due campi
    restano indipendenti. Se ``data`` porta già una chiave ``value`` (la
    esporta l'em.json al posto dell'attributo) la si tiene uguale a ``value``.

    Un intervallo (MICRO-COL10, E.D. 28 dic 2026): ``data.range {min, max}`` al
    posto di ``value`` dice fra quali limiti sta il valore. Il testo lo compone
    :func:`s3dgraphy.value_range.range_text`; ``description`` resta un testo a
    sé e non diventa ``value``.

    Attributes:
        value (any): Valore della proprietà.
        property_type (str): Tipo di proprietà (es. "Height", "Length", etc.).
        data (dict): Metadati aggiuntivi, come 'author', 'time_start', 'time_end'.
    """

    # Vocabolario delle proprietà
    PROPERTY_TYPES = {
        "Height": {
            "symbol": "↕",
            "label": "Height",
            "description": "The height of the object, typically measured in meters."
        },
        "Width": {
            "symbol": "⬌",
            "label": "Width",
            "description": "The width of the object, typically measured in meters."
        },
        "Depth": {
            "symbol": "⇵",
            "label": "Depth",
            "description": "The depth of the object, typically measured in meters."
        },
        "Length": {
            "symbol": "↔",
            "label": "Length",
            "description": "The length of the object, typically measured in meters."
        },
        "Diameter": {
            "symbol": "⬤",
            "label": "Diameter",
            "description": "The diameter of circular objects, typically measured in meters."
        },
        "Upper Diameter": {
            "symbol": "⬤",
            "label": "Upper Diameter",
            "description": "The diameter at the top of the object, typically measured in meters."
        },
        "Lower Diameter": {
            "symbol": "⬤",
            "label": "Lower Diameter",
            "description": "The diameter at the bottom of the object, typically measured in meters."
        },
        "Material": {
            "symbol": "🔨",
            "label": "Material",
            "description": "The material the object is made from (e.g., stone, wood)."
        },
        "Morphology": {
            "symbol": "🔄",
            "label": "Morphology",
            "description": "The shape and structure of the object."
        },
        "Style": {
            "symbol": "🎨",
            "label": "Style",
            "description": "The architectural or artistic style of the object."
        },
        "Location": {
            "symbol": "📍",
            "label": "Location",
            "description": "The spatial position or general location of the object."
        },
        "Find Spot": {
            "symbol": "🗺️",
            "label": "Find Spot",
            "description": "The stratigraphic unit where the object was found."
        },
        "Restoration": {
            "symbol": "🛠️",
            "label": "Restoration",
            "description": "Details on any restorations performed on the object."
        },
        "Reworking": {
            "symbol": "🔧",
            "label": "Reworking",
            "description": "Information on any modifications or reworkings of the object."
        },
        "Reuse": {
            "symbol": "♻️",
            "label": "Reuse",
            "description": "Indications of whether the object has been reused."
        },
        "Archaeometric Data": {
            "symbol": "📏",
            "label": "Archaeometric Data",
            "description": "Scientific measurements or analyses related to the object."
        },
        "Existence": {
            "symbol": "✅",
            "label": "Existence",
            "description": "Indicates whether the object exists or has existed."
        },
        "Upper Diameter at Apophyge": {
            "symbol": "⬤",
            "label": "Upper Diameter at Apophyge",
            "description": "Diameter measured at the apophyge of the upper section."
        },
        "Lower Diameter at Apophyge": {
            "symbol": "⬤",
            "label": "Lower Diameter at Apophyge",
            "description": "Diameter measured at the apophyge of the lower section."
        },
        "Documentation 2D-3D": {
            "symbol": "📸",
            "label": "Documentation",
            "description": "Details on 2D or 3D documentation of the object."
        },
        "Bibliography": {
            "symbol": "📚",
            "label": "Bibliography",
            "description": "References or literature associated with the object."
        },
        "Field Compilation Responsible": {
            "symbol": "👤",
            "label": "Field Compilation Responsible",
            "description": "Person responsible for data collection in the field."
        }
    }

    node_type = "property"

    def __init__(self, node_id, name, description="", value=None, property_type="string", data=None, url=None):
        super().__init__(node_id, name, description, url)
        object.__setattr__(self, "value", value)
        self.property_type = property_type  # Definisce il tipo della proprietà
        self.data = data if data is not None else {}
        self._align_at_birth()
        
        # Validazione del tipo di proprietà
        #self.validate_property_type()

    # ── il valore in due posti ──────────────────────────────────────────────

    def mirror_exempt(self) -> bool:
        """The geometry property keeps ``value`` (the shape) and ``description``
        apart; so does a property that holds a range (``data.range``), which
        has no value for its description to mirror."""
        d = self.__dict__
        if isinstance(d.get("data"), dict) and d["data"].get("range"):
            return True
        return (d.get("property_type") == GEOMETRY_PROPERTY
                or d.get("name") == GEOMETRY_PROPERTY)

    def interpreted(self) -> bool:
        """The ``definition`` property: its description is the interpretation,
        a text of its own once it differs from the value (see
        :data:`DEFINITION_PROPERTY`)."""
        d = self.__dict__
        return DEFINITION_PROPERTY in (str(d.get("property_type") or "").strip().lower(),
                                       str(d.get("name") or "").strip().lower())

    def own_text(self) -> str:
        """The description when it says something of its own (why this value,
        an interpretation), else ``""`` when it only mirrors the value."""
        d = self.__dict__
        tv, td = _as_text(d.get("value")), _as_text(d.get("description"))
        if not td or tv == "":
            return ""
        return "" if tv is not None and _same(tv, td) else td

    def write_reason(self, text: str) -> None:
        """Write the description as a text of its own; the value stays."""
        object.__setattr__(self, "description", text)

    def _raw(self, attr, value):
        object.__setattr__(self, attr, value)
        if attr == "value":
            data = self.__dict__.get("data")
            if isinstance(data, dict) and "value" in data:
                data["value"] = value

    def _align_at_birth(self):
        if self.mirror_exempt():
            return
        v, d = self.__dict__.get("value"), self.__dict__.get("description")
        if is_uuid_pointer(v) or is_uuid_pointer(d):
            return
        tv, td = _as_text(v), _as_text(d)
        if tv is None or td is None:
            return
        if tv and td and self.interpreted():
            # a definition and its interpretation: two texts, both kept
            return
        if tv and td and not _same(tv, td) and _number(td) is None:
            return      # the value, and a text of a person beside it: both kept
        if tv and tv != td:
            self._raw("description", tv)
        elif td and not tv:
            self._raw("value", td)

    def __setattr__(self, attr, value):
        d = self.__dict__
        if (attr not in ("value", "description") or "value" not in d
                or "property_type" not in d):
            # anything else, or the node is still being built (Node.__init__
            # writes description before value exists): a plain write
            object.__setattr__(self, attr, value)
            return
        old_v, old_d = d.get("value"), d.get("description")
        self._raw(attr, value)
        if self.mirror_exempt():
            return
        tv_old, td_old = _as_text(old_v), _as_text(old_d)
        was_aligned = tv_old is not None and _same(tv_old, td_old or "")
        if self.interpreted():
            # the value is the definition, the description its interpretation:
            # a new value carries the description along only while the two are
            # one (no interpretation yet, or none written); writing the
            # description never touches the value — unless there is no value
            # at all, the EM writer that keeps it in the description alone
            if attr == "value":
                t = _as_text(value)
                if t is not None and not is_uuid_pointer(value) and (was_aligned or not td_old):
                    object.__setattr__(self, "description", t)
            else:
                t = _as_text(value)
                if t and not tv_old:
                    self._raw("value", t)
            return
        if attr == "value":
            if is_uuid_pointer(value):
                return
            t = _as_text(value)
            if t is None:
                return
            if tv_old and td_old and not was_aligned and not is_uuid_pointer(old_v):
                # a text of its own stays; only the value it begins with moves
                reason = _reason_after(td_old, tv_old)
                if reason is not None:
                    object.__setattr__(self, "description",
                                       t + reason if t else reason.lstrip(f" {REASON_MARK}"))
                return
            if t:
                object.__setattr__(self, "description", t)
            elif was_aligned:
                object.__setattr__(self, "description", "")
        else:
            # a pointer in value stays: the description is its own text
            if tv_old is None or is_uuid_pointer(old_v) or is_uuid_pointer(value):
                return
            t = _as_text(value)
            if t is None:
                return
            if t and tv_old and not _same(tv_old, t):
                if _reason_after(t, tv_old) is not None:
                    return      # the same value, and now its reason
                if td_old and not was_aligned:
                    if _number(t) is None or _number(tv_old) is None:
                        return  # one text of its own for another
                    # a bare number written where EM keeps the value: a new
                    # value, and the reason that was there stays
                    object.__setattr__(self, "description", old_d)
                    self.value = t
                    return
            if t:
                if tv_old != t:
                    self._raw("value", t)
            elif was_aligned:
                self._raw("value", "")

    def set_value(self, value):
        """Write the value in both places (the same as ``self.value = value``)."""
        self.value = value

    def validate_property_type(self):
        """
        Valida il tipo di proprietà in base al vocabolario. Stampa un avviso se il tipo non è valido.
        """
        if self.property_type not in self.PROPERTY_TYPES:
            # print(f"Warning: Property type '{self.property_type}' is not recognized for node '{self.name}' (ID: {self.node_id}).")
            pass

    def get_property_info(self):
        """
        Restituisce le informazioni sul tipo e valore della proprietà.
        """
        return {
            "name": self.name,
            "value": self.value,
            "type": self.property_type,
            "description": self.description
        }
