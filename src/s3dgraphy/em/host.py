"""The host — what EMStudio and Blender implement, and the one with no application.

``em`` imports neither ``bpy`` nor anything of EMStudio: the host REGISTERS
(:func:`install`). It gives the common half what only an application knows —
which graph is open, who is working, which caller is writing, how a delta
becomes a step — and the application half, ``em.app`` (SPEC-plugin §2.4).

Without a host (``python -c …``, a script, a test) the current host is a
:class:`ScriptHost`: the «no application» host of the command line. Its graph
is the one a script opened (``em.open(path)``) or handed over (``em.use(g)``);
it applies a delta with :func:`s3dgraphy.contract.apply_delta_to_graph`, the
same seam as everywhere; its ``app`` answers every call with
:class:`~s3dgraphy.em.errors.NotAvailable` («no application»).

**Who writes is the host's to say, never the script's**: :meth:`Host.author`
is the identity of the session (``editorHand()`` in EMStudio, EM Tools' in
Blender; for the command line the ``author=`` the session was opened with, or
``S3DGRAPHY_AUTHOR``); :meth:`Host.caller` is the descriptor of whoever is
calling (the console, a plugin's command). ``em.write`` takes neither.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Protocol, Sequence, runtime_checkable

from ..contract import (ConnectorDescriptor, Delta, Result, Versions, apply_delta_to_graph,
                        current_versions)
from . import events
from .errors import NotAvailable

AUTHOR_ENV = "S3DGRAPHY_AUTHOR"
SCRIPT_CALLER = "s3dgraphy.script"


# ── the protocol ────────────────────────────────────────────────────────────

@runtime_checkable
class App(Protocol):
    """The application half (``em.app``). A host that lacks an idea raises
    :class:`NotAvailable` for it — the same shape where the idea exists in both
    applications, absent where it does not (SPEC §2.4)."""

    def selection(self) -> List[str]:
        """The ids of the selected nodes."""
        ...

    def select(self, ids: Sequence[str]) -> None:
        """Replace the selection with these node ids."""
        ...

    def view(self, name: str) -> None:
        """Bring the view ``name`` to the front."""
        ...

    def notify(self, msg: str, level: str = "info") -> None:
        """Show a message (``level``: ``info``, ``warning``, ``error``)."""
        ...

    def run_command(self, command_id: str, **slots: Any) -> Any:
        """Run an application command; returns what it returns."""
        ...

    def camera(self) -> Dict[str, Any]:
        """The camera of the 3D Space."""
        ...

    def set_camera(self, camera: Dict[str, Any]) -> None:
        """Move the camera of the 3D Space."""
        ...

    def frame(self, ids: Sequence[str]) -> None:
        """Frame these nodes in the 3D Space."""
        ...

    def pick(self, prompt: str, primitive: str = "point") -> Any:
        """Ask the person to place a ``primitive`` in the Space; return its geometry."""
        ...


@runtime_checkable
class AI(Protocol):
    """The models half (``em.ai``, MICRO-AI3, 22 Dec 2026) — DECLARED here,
    given by the HOST. s3Dgraphy makes no network call: EMStudio gives it
    through its bridge (a StratiGraph node's ``POST /v1/ask``, else the
    provider chosen in its Settings); a notebook or a node may give their own.
    A host without it leaves ``host.ai`` unset and ``em.ai`` raises
    :class:`NotAvailable`.

    The rules a host keeps: the key never reaches the caller (the plugin asks,
    the host calls); the Qwen family is never asked; an answer says who
    answered and carries a receipt (``call_ref``); nothing is written into the
    graph from here — what a model produced becomes an ``em.write`` of the
    caller, whose DTC names the model and the receipt.

    Two more (MICRO-PT101, E.D. 22 Dec 2026). **The «yes» to a third party's
    service is the person's**: when the service that would answer leaves the
    ecosystem (a StratiGraph node's 409), the host asks the PERSON in its own
    window — once per session, node, service and study, again when the
    material under embargo changes — and never takes the yes from code: no
    argument of ``ask``, nothing a plugin or a script can call; without it
    ``ask`` raises :class:`EmError` with the node's sentence. **A plugin
    declares ``models``** (``[code.permissions]``) to ``ask``, ``job`` or
    ``deposit``: ``em.ai`` refuses it otherwise (``sources`` and ``models``
    stay free; the person's own code needs no permission). What a model writes
    into a room stays a PROPOSAL (``em.write(…, volatile=True)``), out of the
    saved file until a person accepts it."""

    def sources(self) -> List[Dict[str, Any]]:
        """The sources of models and which one asks now."""
        ...

    def models(self, role: Optional[str] = None) -> List[Dict[str, Any]]:
        """The models there are (``id``, ``roles``, ``standing``: sovereign ·
        signalled · excluded, ``licence``…), those covering ``role``."""
        ...

    def ask(self, text: str, role: Optional[str] = None, model: Optional[str] = None,
            system: Optional[str] = None, context: Optional[Dict[str, Any]] = None,
            job: Any = None, json_schema: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Ask a model: ``{answer, answered_by, call_ref, seconds, tokens,
        warning}`` (``answer`` parsed and checked when ``json_schema`` is
        given; ``warning`` the sentence for a model nobody validated or a
        third party's service, None for a sovereign one)."""
        ...

    def job(self, name: str, max_calls: int = 0, max_tokens: int = 0) -> Dict[str, Any]:
        """Open the fence of one round of work (a ceiling in calls, tokens)."""
        ...

    def usage(self) -> Dict[str, Any]:
        """How much was asked, of which models."""
        ...

    def deposit(self, path: str, dtc: Dict[str, Any], call_ref: str) -> Dict[str, Any]:
        """Deposit a file a model produced, with its record (profile
        ``em-bucket-dtc/1``) and the model's receipt."""
        ...


@runtime_checkable
class Host(Protocol):
    """What an application implements to give ``em`` a home."""

    #: ``emstudio`` · ``blender`` · ``none`` (the command line)
    name: str
    app: App

    def graph(self) -> Any:
        """The open :class:`~s3dgraphy.graph.Graph`, or None."""
        ...

    def overlay(self) -> Any:
        """The packages of the open document (a profile overlay)."""
        ...

    def author(self) -> Optional[str]:
        """Who is working in this session (an ORCID…), or None."""
        ...

    def caller(self) -> ConnectorDescriptor:
        """The descriptor of whoever is calling ``em`` (the console, a script)."""
        ...

    def language(self) -> Optional[str]:
        """The interface language (``"en"``, ``"it"``), or None."""
        ...

    def apply(self, delta: Delta, *, descriptor: ConnectorDescriptor, capability: str,
              label: str) -> Result:
        """Apply a delta that passed ``invoke`` as ONE step (one undo, one Log
        line, the DTC process of the act) — through the seam (``guard_write``)
        again, since the host is the one that owns the graph."""
        ...

    # Optional (MICRO-AI3): ``ai`` — an :class:`AI` (``em.ai``). A host with
    # no models leaves it out.

    # Optional (MICRO-PL17): ``proved(result)`` — told of every ``em.write``
    # that ended as a proof (``dry_run``), so a console can show what it would
    # have written. A host without it sees nothing new.


# ── no application ──────────────────────────────────────────────────────────

class NoApp:
    """``em.app`` with no application: every call says so."""

    def __init__(self, host: str = "none"):
        self._host = host

    def _no(self, feature: str):
        raise NotAvailable(feature, self._host)

    def selection(self):
        """Raises :class:`NotAvailable` (``selection``): there is no application."""
        self._no("selection")

    def select(self, ids):
        """Raises :class:`NotAvailable` (``select``): there is no application."""
        self._no("select")

    def view(self, name):
        """Raises :class:`NotAvailable` (``view``): there is no application."""
        self._no("view")

    def notify(self, msg, level="info"):
        """Raises :class:`NotAvailable` (``notify``): there is no application."""
        self._no("notify")

    def run_command(self, command_id, **slots):
        """Raises :class:`NotAvailable` (``commands.run``): there is no application."""
        self._no("commands.run")

    def camera(self):
        """Raises :class:`NotAvailable` (``space.camera``): there is no application."""
        self._no("space.camera")

    def set_camera(self, camera):
        """Raises :class:`NotAvailable` (``space.set_camera``): there is no application."""
        self._no("space.set_camera")

    def frame(self, ids):
        """Raises :class:`NotAvailable` (``space.frame``): there is no application."""
        self._no("space.frame")

    def pick(self, prompt, primitive="point"):
        """Raises :class:`NotAvailable` (``space.pick``): there is no application."""
        self._no("space.pick")

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return f"<em.app: no application ({self._host})>"


def script_caller(name: str = SCRIPT_CALLER, *, version: Optional[str] = None,
                  capabilities: Sequence[str] = ("read-graph", "write-graph", "ingest-batch"),
                  ) -> ConnectorDescriptor:
    """The descriptor of a script with no application behind it: it reads,
    writes and proposes, speaks this build's versions (so ``ops`` pass)."""
    from .. import __version__
    return ConnectorDescriptor(
        name=name, host="app-side", transport=["direct"], capabilities=list(capabilities),
        versions=current_versions(), provenance="derivation", service="s3dgraphy",
        description="a Python script through em (no application)",
        vendor={"s3dgraphy": __version__, **({"version": version} if version else {})})


class ScriptHost:
    """The host of the command line — «no application».

    Holds one graph (and the container it came from, when it came from a
    file); applies a delta through the contract on the live graph; keeps the
    steps it applied (:attr:`steps`: label, author, what changed) — there is no
    undo here: the file on disk is the record, and ``em.save`` writes it.
    """

    name = "none"

    def __init__(self, graph: Any = None, *, author: Optional[str] = None,
                 overlay: Any = None, container: Any = None, path: Optional[str] = None,
                 caller: Optional[ConnectorDescriptor] = None, language: Optional[str] = None):
        self._graph = graph
        self._author = author
        self._overlay = overlay
        self.container = container
        self.path = path
        self._caller = caller
        self._language = language
        self.app: Any = NoApp(self.name)
        self.steps: List[Dict[str, Any]] = []
        #: every em.write a proof (``python -m s3dgraphy.em run --dry-run``)
        self.force_dry_run = False

    # what em reads
    def graph(self) -> Any:
        """The graph of the session, or None before :meth:`use` / :meth:`open`."""
        return self._graph

    def overlay(self) -> Any:
        """The packages in use: the overlay given, else the container's
        (``header.profiles``), else an empty one."""
        if self._overlay is not None:
            return self._overlay
        from ..profiles import EMPTY
        prof = getattr(self.container, "profiles", None)
        return prof if prof is not None else EMPTY

    def author(self) -> Optional[str]:
        """The session's author (``author=``), else ``S3DGRAPHY_AUTHOR``, else None."""
        return self._author or os.environ.get(AUTHOR_ENV) or None

    def caller(self) -> ConnectorDescriptor:
        """The caller given, else a script's descriptor (:func:`script_caller`)."""
        if self._caller is None:
            self._caller = script_caller()
        return self._caller

    def language(self) -> Optional[str]:
        """The language given, else ``S3DGRAPHY_LANG``, else None (English)."""
        return self._language or os.environ.get("S3DGRAPHY_LANG") or None

    # what a session does
    def use(self, graph: Any, *, container: Any = None, path: Optional[str] = None) -> Any:
        """Make ``graph`` the session's graph (closing the previous one).

        Emits ``document-closed`` for the previous graph, then
        ``document-opened``. Returns ``graph``.
        """
        if self._graph is not None:
            events.emit("document-closed", {"graph_id": getattr(self._graph, "graph_id", None),
                                            "path": self.path})
        self._graph, self.container, self.path = graph, container, path
        self._overlay = None
        events.emit("document-opened", {"graph_id": getattr(graph, "graph_id", None), "path": path})
        return graph

    def open(self, path: str) -> Any:
        """An em.json (a container or a single graph) — its active graph, and
        its packages (``header.profiles``) as the overlay."""
        from ..container import load_container_file
        container, warnings = load_container_file(str(path))
        graph = container.active()
        self.warnings = warnings
        return self.use(graph, container=container, path=str(path))

    def save(self, path: Optional[str] = None) -> str:
        """Write the graph's container to ``path`` (default: where it came
        from), emit ``document-saved`` and return the path written.

        Raises:
            ValueError: no path, and the graph did not come from a file.
        """
        from ..container import container_of, save_container_file
        target = path or self.path
        if not target:
            raise ValueError("em.save: no path (the graph did not come from a file)")
        container = self.container or container_of(self._graph)
        out = save_container_file(container, str(target))
        self.container, self.path = container, out
        events.emit("document-saved", {"graph_id": getattr(self._graph, "graph_id", None), "path": out})
        return out

    def close(self) -> None:
        """Forget the graph (emits ``document-closed``)."""
        if self._graph is not None:
            events.emit("document-closed", {"graph_id": getattr(self._graph, "graph_id", None),
                                            "path": self.path})
        self._graph = self.container = self.path = None

    def apply(self, delta: Delta, *, descriptor: ConnectorDescriptor, capability: str,
              label: str) -> Result:
        """Apply a delta to the live graph through the contract, as one step.

        Records the step in :attr:`steps` and emits ``graph-changed``.

        Returns:
            Result: the contract's result (``ok=False`` with no graph).
        """
        if self._graph is None:
            from .messages import message
            return Result(ok=False, message=message("no_graph"), data={"reason": "no-graph"})
        delta.process = delta.process or process_of(descriptor, label, host=self.name)
        result = apply_delta_to_graph(self._graph, descriptor, capability, delta)
        if result.ok:
            self.steps.append({"label": label, "author": delta.author,
                               "applied": result.data.get("applied"),
                               "refused": result.data.get("refused")})
            events.emit("graph-changed", {"label": label, "ids": touched_ids(delta),
                                          "volatile": bool(result.data.get("volatile"))})
        return result

    def __repr__(self) -> str:
        gid = getattr(self._graph, "graph_id", None)
        return f"<em host: none (command line) · graph {gid!r}>"


def process_of(descriptor: ConnectorDescriptor, label: str, *, host: str) -> Dict[str, Any]:
    """The act's process (``crmdig:D7``) as the delta carries it: the tool and
    its version as the INSTRUMENT, the label — written by the host, never by
    the plugin (SPEC §2.3)."""
    vendor = descriptor.vendor or {}
    return {"type": "crmdig:D7", "label": label, "host": host,
            "instrument": {"name": descriptor.name,
                           "version": vendor.get("version") or vendor.get("s3dgraphy")}}


def touched_ids(delta: Delta) -> List[str]:
    """The ids of the nodes a delta touches (new, joined, changed, removed),
    in order, each once — the ``ids`` of a ``graph-changed`` payload."""
    out: List[str] = []
    for n in delta.nodes:
        out.append(str(n.get("id")))
    for e in delta.edges:
        for k in ("source", "target"):
            if e.get(k):
                out.append(str(e[k]))
    for op in delta.ops:
        keys = ("source", "target") if op.get("op") == "remove_edge" else ("node_id", "id")
        for k in keys:
            if op.get(k):
                out.append(str(op[k]))
                if op.get("op") != "remove_edge":
                    break
    seen, ordered = set(), []
    for i in out:
        if i not in seen:
            seen.add(i)
            ordered.append(i)
    return ordered


# ── the current host ────────────────────────────────────────────────────────

_current: Optional[Any] = None


def install(host: Any) -> Any:
    """Make ``host`` the one ``em`` talks to; returns the previous one. An
    application calls this once (EMStudio's bridge for a Python session,
    EM Tools when it registers)."""
    global _current
    missing = [m for m in ("graph", "overlay", "author", "caller", "apply", "language")
               if not callable(getattr(host, m, None))]
    if missing or not hasattr(host, "app") or not getattr(host, "name", None):
        raise TypeError(f"not an em host: missing {', '.join(missing) or 'name/app'}")
    previous, _current = _current, host
    return previous


def uninstall() -> None:
    """Back to the command line host (a fresh one)."""
    global _current
    _current = None


def current() -> Any:
    """The host ``em`` talks to now; a fresh :class:`ScriptHost` when none
    was installed.

    Example:
        >>> em.host.current().name
        'none'
    """
    global _current
    if _current is None:
        _current = ScriptHost()
    return _current


__all__ = ["App", "AI", "Host", "NoApp", "ScriptHost", "AUTHOR_ENV", "SCRIPT_CALLER", "install",
           "uninstall", "current", "script_caller", "process_of", "touched_ids", "Versions"]


def __dir__() -> List[str]:
    # MICRO-SEG12 (21 Nov 2026) · what a console's Tab lists (Blender's, EMStudio's):
    # the public names only, not the typing helpers and modules imported here
    return sorted(__all__)
