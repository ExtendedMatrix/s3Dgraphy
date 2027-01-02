# s3Dgraphy/graph.py

"""
Graph module for s3Dgraphy, responsible for managing nodes and edges in the knowledge graph.
"""

import json
import os
from .nodes.base_node import Node
from .nodes.epoch_node import EpochNode
from .nodes.stratigraphic_node import StratigraphicNode
from .nodes.property_node import PropertyNode
from .nodes.geo_position_node import GeoPositionNode
from .edges import Edge, get_connections_datamodel
from typing import List
from .indices import GraphIndices


# Connection rules are managed via s3Dgraphy_connections_datamodel.json
# (loaded by edges/connections_loader.py)
_connections_datamodel = get_connections_datamodel()

#: the key of a node (edge) without an id in the id maps: a sentinel, so that
#: no lookup can ever reach it
_NO_ID = object()

#: The edge attribute that keeps the type an edge was ASKED with, when the
#: connection rules kept it as generic_connection: towards a CIDOC entity since
#: MICRO-PT73, between any two nodes since MICRO-EXT2 (E.D., 28 Dec 2026). The
#: em.json reader and promote() judge the edge again with it.
REQUESTED_EDGE_TYPE = "requested_edge_type"


def _is_cidoc_entity(node) -> bool:
    from .nodes.cidoc_entity_node import CidocEntityNode
    return isinstance(node, CidocEntityNode)

class Graph:
    """
    Class representing a graph containing nodes and edges.

    Attributes:
        graph_id (str): Unique identifier for the graph.
        name (dict): Dictionary of graph name translations.
        description (dict): Dictionary of graph description translations.
        audio (dict): Dictionary of audio file lists by language.
        video (dict): Dictionary of video file lists by language.
        data (dict): Additional metadata like geographical position.
        nodes (List[Node]): List of nodes in the graph.
        edges (List[Edge]): List of edges in the graph.
        warnings (List[str]): List to accumulate warning messages during operations.
    """

    def __init__(self, graph_id, name=None, description=None, audio=None, video=None, data=None):
        self.graph_id = graph_id
        self.name = name if name is not None else {}
        self.description = description if description is not None else {}
        self.audio = audio if audio is not None else {}
        self.video = video if video is not None else {}
        self.data = data if data is not None else {}
        self._node_by_id = {}
        self._edge_by_id = {}
        self._ids_stale = True
        self._ids_duplicated = False
        self._property_stale = True
        self.nodes = []
        self.edges = []
        self.warnings = []
        #: Structured counterpart of the state warnings —
        #: ``{kind, node_id, message}`` records, filled by
        #: ``edges.connection_resolver.recompute_warnings`` at load. Empty until
        #: then: warnings are a function of the graph's state, derived on
        #: demand, never persisted. Only the state families have records; a
        #: free-form warning appended via :meth:`add_warning` lives in
        #: ``warnings`` alone, because nothing here knows what it points at.
        self.warning_records = []
        self.attributes = {}
        #: the rapporti towards nodes of OTHER graphs of the container — see
        #: :mod:`s3dgraphy.links` (E.D., 11 Oct 2026)
        self.links = []
        #: the layout groups (:mod:`s3dgraphy.layout_groups`, MICRO-LAY1):
        #: drawing, written in the layout and never in the graph. None = nobody
        #: said anything of them
        self.layout_groups = None

        # Initialize graph indices
        self._indices = None
        self._indices_dirty = True

        # Initialize and add geo_position node if not already present
        if not any(node.node_type == "geo_position" for node in self.nodes):
            geo_node = GeoPositionNode(node_id=f"geo_{graph_id}")
            self.add_node(geo_node, overwrite=True)

    # ── the name is the one of the graph node (graph_names, MICRO-GN1) ───────

    @property
    def name(self):
        """The name of the graph, in the shape it was given (a string or a
        ``{language: name}``): the one of its graph node once somebody wrote
        it there. As one string: :func:`s3dgraphy.graph_names.graph_name`."""
        from .graph_names import name_for_attribute
        return name_for_attribute(self)

    @name.setter
    def name(self, value):
        from .graph_names import assign_name
        assign_name(self, value)

    # ── the two lists invalidate the indices when they are REPLACED ─────────
    #
    # Several modules remove things by assigning a filtered list
    # (`graph.edges = [e for e in graph.edges if …]`: rights, the importers,
    # the projectors) and only some of them remembered to mark the indices
    # stale. The setter says it for all of them. In-place mutation
    # (`.append`, `.remove`, `edge.edge_type = …`) still goes through the
    # methods below, which mark it themselves.

    @property
    def nodes(self):
        return self._nodes

    @nodes.setter
    def nodes(self, value):
        self._nodes = value
        self._indices_dirty = True

    @property
    def edges(self):
        return self._edges

    @edges.setter
    def edges(self, value):
        self._edges = value
        self._indices_dirty = True

    # ── the indices: three layers, three ways of going stale ────────────────
    #
    # 1. The id maps (`_node_by_id`, `_edge_by_id`) answer `find_node_by_id`
    #    and `find_edge_by_id`, ALWAYS: `add_node` and `add_edge` write them,
    #    and anything that replaces or mutates the lists (the setters,
    #    `remove_*`, `invalidate_indices()`, `_indices_dirty = True`) marks
    #    them stale, to be rebuilt in one pass at the next lookup. Until
    #    2026-10-07 a lookup after a write scanned the whole list, which made
    #    an import that alternates the two quadratic (#27).
    # 2. The structural indices of `GraphIndices` (by id, by type, by
    #    source, by target, by source+type, by target+type): when they are
    #    clean, `add_node`/`add_edge` extend them in place and they STAY
    #    clean; when they are stale they stay stale and are rebuilt at the
    #    next read of `indices`, as before.
    # 3. The property indices of `GraphIndices` read a property's name and
    #    description, which an importer may set after the edge: a write that
    #    touches them marks only them stale, and `indices` rebuilds only
    #    them.
    #
    # `_indices_dirty` keeps its old meaning (layer 2 is stale) and its old
    # contract for whoever sets it to True from outside: everything is stale.

    @property
    def _indices_dirty(self):
        return self._structure_stale

    @_indices_dirty.setter
    def _indices_dirty(self, value):
        self._structure_stale = bool(value)
        if value:
            self._ids_stale = True
            self._property_stale = True

    def invalidate_indices(self):
        """Say the indices are stale, after mutating a list or an edge in place."""
        self._indices_dirty = True

    @property
    def indices(self):
        """Lazy loading degli indici con rebuild automatico se necessario"""
        if self._indices is None or self._structure_stale:
            self._rebuild_indices()
        elif self._property_stale:
            self._rebuild_property_indices()
        return self._indices

    def _rebuild_indices(self):
        """Ricostruisce gli indici del grafo"""
        # A new object, not `clear()`: a shallow copy of the graph (the
        # dissemination views) may still be holding the old one.
        self._indices = GraphIndices()

        # ✅ OPTIMIZATION: Use add_node() which populates both node_id and type indices
        for node in self.nodes:
            self._indices.add_node(node)

        # Indicizza edges
        for edge in self.edges:
            self._indices.add_edge(edge)

        self._structure_stale = False
        self._rebuild_property_indices()

    def _rebuild_property_indices(self):
        """Rebuild the property indices alone, from the (clean) structure."""
        self._indices.clear_property_indices()
        for node in self.nodes:
            # Indicizzazione speciale per property nodes
            node_type = getattr(node, 'node_type', None)
            if node_type == 'property' and hasattr(node, 'name'):
                self._indices.add_property_node(node.name, node)

        for edge in self._indices.edges_by_type.get('has_property', []):
            # Indicizzazione speciale per has_property edges
            # ✅ FIX: Use newly built index instead of find_node_by_id() to avoid recursion
            source_node = self._indices.nodes_by_id.get(edge.edge_source)
            target_node = self._indices.nodes_by_id.get(edge.edge_target)
            if source_node and target_node and hasattr(target_node, 'name'):
                prop_value = getattr(target_node, 'description', 'empty')
                self._indices.add_property_relation(
                    target_node.name,
                    edge.edge_source,
                    prop_value
                )
        self._property_stale = False

    def _id_maps(self):
        """The two id maps, rebuilt first if stale. The FIRST node (edge)
        with an id wins, as in the linear scan they replace."""
        if self._ids_stale:
            by_node, by_edge, duplicated = {}, {}, False
            for node in self._nodes:
                key = getattr(node, 'node_id', _NO_ID)
                if key in by_node:
                    duplicated = True
                else:
                    by_node[key] = node
            for edge in self._edges:
                key = getattr(edge, 'edge_id', _NO_ID)
                if key not in by_edge:
                    by_edge[key] = edge
            self._node_by_id, self._edge_by_id = by_node, by_edge
            self._ids_duplicated = duplicated
            self._ids_stale = False
        return self._node_by_id, self._edge_by_id


    @staticmethod
    def validate_connection(source_node_type, target_node_type, edge_type):
        """
        Validates if a connection type between two nodes is allowed by the rules.

        The connections datamodel is the only authority: an edge is allowed when
        both endpoints are instances of the classes its ``allowed_connections``
        name (inheritance included, so ``StratigraphicUnit`` satisfies
        ``StratigraphicNode``).

        Two DIFFERENT lookups are involved and must not be conflated — that
        conflation was the bug this method used to carry. The endpoints arrive as
        **node_type** strings (``US``, ``extractor``) and resolve through
        ``Node.node_type_map``, which is keyed by node_type. The datamodel's
        allowed entries are **class names** (``StratigraphicNode``,
        ``SpecialFindUnit``) and resolve through
        :func:`~s3dgraphy.edges.connection_resolver.resolve_node_class`, which
        scans the registered classes and their MRO. Resolving the class names
        through the node_type map instead made every unmatched name fall back to
        ``object`` (accepting anything) and — worse — made
        ``"StratigraphicNode"`` resolve to ``VirtualStratigraphicUnit``, whose
        node_type happens to be that string: so ``is_after`` between two REAL
        stratigraphic units was refused and :meth:`add_edge` rewrote it to
        ``generic_connection``. Fourteen edge types — the whole stratigraphic
        vocabulary — were affected.

        Args:
            source_node_type (str): The type of the source node.
            target_node_type (str): The type of the target node.
            edge_type (str): The type of edge connecting the nodes.

        Returns:
            bool: True if the connection is allowed, False otherwise. An unknown
            node_type or an unknown edge type is refused.
        """
        from .edges.connection_resolver import connection_allowed_by_type
        return connection_allowed_by_type(source_node_type, target_node_type,
                                          edge_type)

    def add_state_warning(self, kind, node_id, message, **extra):
        """Append a warning that KNOWS what it is about.

        The plain :meth:`add_warning` takes a sentence and nothing else, so a UI
        can show it but not act on it. A producer that has the element in hand —
        the GraphML importer, mid-parse — should say so: the record is what lets
        a panel offer "go and look at it" (click-to-node), and it costs one
        argument. ``kind`` comes from
        ``edges.connection_resolver.WARNING_KINDS``.
        """
        self.warnings.append(message)
        record = {"kind": kind, "node_id": node_id, "message": message}
        record.update({k: v for k, v in extra.items() if v is not None})
        self.warning_records.append(record)
        return record

    def add_warning(self, message):
        """Adds a warning message to the warnings list."""
        self.warnings.append(message)

    def add_node(self, node: Node, overwrite=False) -> Node:
        """Adds a node to the graph.

        The id map learns the node; the structural indices, when clean, are
        extended in place (see the note above `_indices_dirty`).
        """
        existing_node = self.find_node_by_id(node.node_id)
        if existing_node:
            if overwrite:
                self.nodes.remove(existing_node)
                self.add_warning(f"Node '{node.node_id}' overwritten.")
                if self._ids_duplicated:
                    # another node with this id may now come first
                    self._ids_stale = True
                if not self._structure_stale and self._indices is not None:
                    self._indices.discard_node(existing_node)
                self._property_stale = True
            else:
                return existing_node
        self.nodes.append(node)
        if not self._ids_stale:
            self._node_by_id[node.node_id] = node
        if not self._structure_stale and self._indices is not None:
            self._indices.add_node(node)
            if getattr(node, 'node_type', None) == 'property':
                self._property_stale = True
        return node

    def add_edge(self, edge_id: str, edge_source: str, edge_target: str, edge_type: str,
                 *, validate: bool = True, keep_unknown: bool = False) -> Edge:
        """
        Adds an edge to the graph with connection validation.

        Args:
            edge_id (str): Unique ID of the edge.
            edge_source (str): Source node ID.
            edge_target (str): Target node ID.
            edge_type (str): Type of edge, must be defined in the connection rules.
            validate (bool): False does not ask the connection rules. The type
                must still be one the datamodel knows.
            keep_unknown (bool): True for whoever READS or COPIES an edge that
                already exists: when its type, or the type of one of its ends,
                is outside this datamodel the rules cannot judge it and it is
                kept as written (em.json, §3; MICRO-EXT1). Everything else is
                judged as usual.

        Returns:
            Edge: The added edge.

        Raises:
            ValueError: If the source or target node does not exist or if the edge is a duplicate.
        """
        source_node = self.find_node_by_id(edge_source)
        target_node = self.find_node_by_id(edge_target)
        
        if not source_node or not target_node:
            raise ValueError(f"Both nodes with IDs '{edge_source}' and '{edge_target}' must exist.")

        # Validate connection using connection rules
        requested = None
        as_written = False
        if keep_unknown:
            from .foreign import edge_type_known, node_type_known
            as_written = not (edge_type_known(edge_type)
                              and node_type_known(source_node.node_type)
                              and node_type_known(target_node.node_type))
            validate = validate and not as_written
        if validate and not self.validate_connection(source_node.node_type, target_node.node_type, edge_type):
            self.add_warning(f"Connection '{edge_type}' not allowed between '{source_node.node_type}' (name:{source_node.name}) and '{target_node.node_type}' (name:'{target_node.name}'). Using 'generic_connection' instead.")
            # the type ASKED is remembered on the edge (REQUESTED_EDGE_TYPE), so
            # that a datamodel that admits it gives it back: always for a type
            # we know; a name nobody knows is a typo, remembered only towards a
            # CIDOC entity, as before
            if edge_type != "generic_connection":
                from .foreign import edge_type_known
                if (edge_type_known(edge_type) or _is_cidoc_entity(source_node)
                        or _is_cidoc_entity(target_node)):
                    requested = edge_type
            edge_type = "generic_connection"

        if self.find_edge_by_id(edge_id):
            raise ValueError(f"An edge with ID '{edge_id}' already exists.")

        edge = Edge(edge_id, edge_source, edge_target, edge_type, as_written=as_written)
        if requested:
            edge.attributes[REQUESTED_EDGE_TYPE] = requested
        self.edges.append(edge)
        if not self._ids_stale:
            self._edge_by_id[edge_id] = edge
        if not self._structure_stale and self._indices is not None:
            self._indices.add_edge(edge)
            if edge_type == 'has_property':
                self._property_stale = True
        return edge

    def connect_paradatagroup_propertynode_to_stratigraphic(self, verbose=False):
        """
        Identifica le relazioni tra unità stratigrafiche e ParadataNodeGroup,
        poi collega direttamente le unità stratigrafiche ai PropertyNode 
        contenuti nel ParadataNodeGroup.
        
        Questa funzione permette due modalità di collegamento:
        1. Collegamento diretto: Unità Stratigrafica -> PropertyNode
        (modalità già supportata nel codice esistente)
        2. Collegamento indiretto: Unità Stratigrafica -> ParadataNodeGroup -> PropertyNode
        In questo caso, crea anche collegamenti diretti tra Unità Stratigrafica e PropertyNode
        
        Il risultato è una rete semantica più ricca, dove ogni unità stratigrafica
        può accedere direttamente alle sue proprietà, indipendentemente dalla
        struttura organizzativa scelta dall'utente (collegamento diretto o tramite gruppo).
        
        Args:
            verbose (bool): Se True, stampa messaggi dettagliati durante l'esecuzione.
                        Utile per debug. Default: True
        
        Returns:
            dict: Statistiche sulle operazioni eseguite (gruppi analizzati, collegamenti creati, ecc.)
        """
        if verbose:
            pass
            # print("\n=== Connessione PropertyNode dai ParadataNodeGroup alle Unità Stratigrafiche ===")

        # Inizializza statistiche
        stats = {
            "paradata_groups_found": 0,
            "property_nodes_found": 0,
            "stratigraphic_nodes_found": 0,
            "connections_created": 0,
            "connections_already_existing": 0,
            "errors": 0,
            # how many times the LEGACY generic_connection branch had to guess —
            # non-zero means the graph was imported with the pre-Se1 resolver
            "legacy_generic_guesses": 0,
        }
        
        # Definisci i tipi di unità stratigrafiche riconosciuti
        stratigraphic_types = ['US', 'USVs', 'SF', 'USVn', 'USD', 'VSF', 'serSU',
                            'serUSVn', 'serUSVs', 'serVSF', 'COMP', 'serCOMP', 'COMPD', 'serCOMPD',
                              'TSU', 'UL', 'SE', 'BR', 'unknown']
        
        # Identifica tutti i nodi ParadataNodeGroup
        paradata_groups = [node for node in self.nodes
                        if hasattr(node, 'node_type') and node.node_type == "ParadataNodeGroup"]
        stats["paradata_groups_found"] = len(paradata_groups)

        if verbose:
            pass
            # print(f"Trovati {stats['paradata_groups_found']} gruppi ParadataNodeGroup")

        # Per ogni ParadataNodeGroup, trova le property contenute e le unità stratigrafiche collegate
        for group in paradata_groups:
            if verbose:
                pass
                # print(f"\nAnalisi del gruppo: {group.name} (ID: {group.node_id})")
            
            # Trova i PropertyNode contenuti nel gruppo
            property_nodes = []
            for edge in self.edges:
                if edge.edge_target == group.node_id and edge.edge_type == "is_in_paradata_nodegroup":
                    source_node = self.find_node_by_id(edge.edge_source)
                    if source_node and hasattr(source_node, 'node_type') and source_node.node_type == "property":
                        property_nodes.append(source_node)
                        if verbose:
                            pass
                            # print(f"  - PropertyNode {source_node.name} trovato nel gruppo (ID: {group.name})")
            
            stats["property_nodes_found"] += len(property_nodes)
            
            # Se non ci sono PropertyNode nel gruppo, passa al prossimo
            if not property_nodes:
                if verbose:
                    pass
                    # print(f"  Nessun PropertyNode trovato nel gruppo {group.name}")
                continue
            
            # Trova le unità stratigrafiche collegate al ParadataNodeGroup
            stratigraphic_nodes = []
            
            # Cerchiamo prima con edge_type "has_paradata_nodegroup"
            for edge in self.edges:
                if edge.edge_target == group.node_id and edge.edge_type == "has_paradata_nodegroup":
                    source_node = self.find_node_by_id(edge.edge_source)
                    if source_node and hasattr(source_node, 'node_type'):
                        if source_node.node_type in stratigraphic_types:
                            stratigraphic_nodes.append(source_node)
                            if verbose:
                                pass
                                # print(f"  - Unità stratigrafica collegata al gruppo: {source_node.name} (Tipo: {source_node.node_type})")

            # LEGACY ONLY — graphs degraded by the old connection resolver.
            # `has_paradata_nodegroup` names `StratigraphicNode` as its source;
            # until Se1 that name resolved to the wrong class, so every such edge
            # was rewritten to `generic_connection` at import and the canonical
            # loop above found nothing. This branch was the workaround: it reads
            # UNTYPED edges as if they were the paradata link, which is a guess by
            # definition. It is no longer a normal path — re-import the GraphML
            # with the fixed core and it stops firing. Guesses are counted in
            # `stats["legacy_generic_guesses"]` so a caller can see it happened.
            if not stratigraphic_nodes:
                for edge in self.edges:
                    if edge.edge_target == group.node_id and edge.edge_type == "generic_connection":
                        source_node = self.find_node_by_id(edge.edge_source)
                        if source_node and hasattr(source_node, 'node_type'):
                            if source_node.node_type in stratigraphic_types:
                                stratigraphic_nodes.append(source_node)
                                stats["legacy_generic_guesses"] += 1
                                if verbose:
                                    pass
                                    # print(f"  - Unità stratigrafica collegata al gruppo (generic_connection): {source_node.name} (Tipo: {source_node.node_type})")
            
            stats["stratigraphic_nodes_found"] += len(stratigraphic_nodes)
            
            # Se non ci sono unità stratigrafiche collegate al gruppo, passa al prossimo
            if not stratigraphic_nodes:
                if verbose:
                    pass
                    # print(f"  Nessuna unità stratigrafica collegata al gruppo {group.name}")
                continue
            
            # Crea collegamenti diretti tra le unità stratigrafiche e i PropertyNode
            for strat_node in stratigraphic_nodes:
                for prop_node in property_nodes:
                    # Verifica se esiste già un collegamento diretto
                    existing_edge = None
                    for edge in self.edges:
                        if (edge.edge_source == strat_node.node_id and 
                            edge.edge_target == prop_node.node_id and 
                            edge.edge_type == "has_property"):
                            existing_edge = edge
                            break
                    
                    if existing_edge:
                        stats["connections_already_existing"] += 1
                        if verbose:
                            pass
                            # print(f"  Collegamento già esistente: {strat_node.name} -> {prop_node.name}")
                    else:
                        pass
                        # Crea un nuovo edge per collegare direttamente
                        edge_id = f"{strat_node.node_id}_has_property_{prop_node.node_id}"
                        try:
                            new_edge = self.add_edge(edge_id, strat_node.node_id, prop_node.node_id, "has_property")
                            # This edge is DERIVED, not authored: it materialises
                            # "US → group → property" as a direct link so every
                            # consumer can read properties the same way. Marking it
                            # keeps three things true — it can be recomputed without
                            # duplicating, it can be told apart from an authored
                            # has_property, and it does not lose WHICH paradata
                            # group justified it (the direct edge alone throws that
                            # away). In-memory only for now: the em.json edge
                            # payload has no attributes field yet (that is the
                            # schema step), and the propagation re-runs at every
                            # import, so the mark is always regenerated.
                            new_edge.attributes["derived"] = True
                            new_edge.attributes["derived_from"] = group.node_id
                            stats["connections_created"] += 1
                            if verbose:
                                pass
                                # print(f"  ✅ Nuovo collegamento creato: {strat_node.name} -> {prop_node.name}")
                        except Exception as e:
                            stats["errors"] += 1
                            if verbose:
                                pass
                                # print(f"  ❌ Errore nella creazione del collegamento: {str(e)}")
        
        if verbose:
            pass
            # print("\n=== Statistiche dell'operazione ===")
            # print(f"Gruppi ParadataNodeGroup trovati: {stats['paradata_groups_found']}")
            # print(f"PropertyNode trovati nei gruppi: {stats['property_nodes_found']}")
            # print(f"Unità stratigrafiche collegate ai gruppi: {stats['stratigraphic_nodes_found']}")
            # print(f"Nuovi collegamenti creati: {stats['connections_created']}")
            # print(f"Collegamenti già esistenti: {stats['connections_already_existing']}")
            # print(f"Errori: {stats['errors']}")
            # print("=== Completata la connessione PropertyNode dai ParadataNodeGroup ===")
        
        return stats



    def display_warnings(self):
        """Displays all accumulated warning messages."""
        for warning in self.warnings:
            #print("Warning:", warning)
            pass

    def find_node_by_id(self, node_id):
        """Finds a node by ID, in O(1): the id map is always answerable."""
        try:
            return self._id_maps()[0].get(node_id)
        except TypeError:  # an unhashable id names no node
            return None

    def find_edge_by_id(self, edge_id):
        """Finds an edge by ID, in O(1): the id map is always answerable."""
        try:
            return self._id_maps()[1].get(edge_id)
        except TypeError:
            return None

    def get_connected_nodes(self, node_id):
        """Gets all nodes connected to a given node."""
        connected_nodes = []
        for edge in self.edges:
            if edge.edge_source == node_id:
                target_node = self.find_node_by_id(edge.edge_target)
                if target_node:
                    connected_nodes.append(target_node)
            elif edge.edge_target == node_id:
                source_node = self.find_node_by_id(edge.edge_source)
                if source_node:
                    connected_nodes.append(source_node)
        return connected_nodes

    def get_connected_edges(self, node_id):
        """Gets all edges connected to a given node."""
        return [edge for edge in self.edges if edge.edge_source == node_id or edge.edge_target == node_id]

    def filter_nodes_by_connection_to_type(self, node_id, node_type):
        """Filters nodes connected to a given node by node type."""
        connected_nodes = self.get_connected_nodes(node_id)
        return [node for node in connected_nodes if node.node_type == node_type]

    def get_nodes_by_type(self, node_type):
        """Gets all nodes of a given type.

        ✅ OPTIMIZATION: O(1) lookup using type index instead of O(n) iteration
        """
        # Use index if available (O(1) lookup)
        if not self._indices_dirty and self._indices is not None:
            # a copy: the index list grows in place with add_node now
            return list(self._indices.nodes_by_type.get(node_type, []))

        # Fallback to linear search if indices not ready
        return [node for node in self.nodes if node.node_type == node_type]

    def remove_node(self, node_id):
        """Removes a node and all edges connected to it.

        The indices go stale with it (the list setters mark them): before
        2026-10-07 they did not, and `find_node_by_id` kept returning the node.
        """
        gone = self.find_node_by_id(node_id)
        if getattr(gone, "node_type", "") == "document":
            # MICRO-F p.3 · a D.nn used and then deleted does not come back
            from .document_names import remember_document_number
            remember_document_number(self, getattr(gone, "name", ""))
        # MICRO-COL8 · a note stays when what it speaks of goes, and says so
        for edge in self.edges if gone is not None else ():
            if edge.edge_type == "is_about" and edge.edge_target == node_id and edge.edge_source != node_id:
                from .notes import KIND_NOTE_DETACHED, note_title
                note = self.find_node_by_id(edge.edge_source)
                what = getattr(gone, "name", "") or getattr(gone, "description", "") or node_id
                self.add_state_warning(
                    KIND_NOTE_DETACHED, edge.edge_source,
                    f"The note «{note_title(note)}» spoke of «{what}», which was removed: the note stays.",
                    target_id=node_id)
        self.nodes = [node for node in self.nodes if node.node_id != node_id]
        self.edges = [edge for edge in self.edges if edge.edge_source != node_id and edge.edge_target != node_id]
        if self.layout_groups:
            from .layout_groups import forget
            forget(self, node_id)

    def remove_edge(self, edge_id):
        """Removes an edge from the graph, and from what the indices answer.

        Before 2026-10-07 the indices were left clean, so the queries by
        source, target and type still saw the edge; the `edges` setter marks
        them stale now.
        """
        self.edges = [edge for edge in self.edges if edge.edge_id != edge_id]

    def remove_edges(self, edge_ids):
        """Removes every edge whose id is in ``edge_ids``, in ONE pass over the
        list (#27): ``remove_edge`` rebuilds the list on each call, so removing
        k edges one by one costs k·E — 1.95 s for 1,620 removals on a
        1,020-unit pyArchInit projection."""
        ids = set(edge_ids)
        if ids:
            self.edges = [edge for edge in self.edges if edge.edge_id not in ids]

    def update_node(self, node_id, **kwargs):
        """Updates attributes of an existing node."""
        node = self.find_node_by_id(node_id)
        if not node:
            raise ValueError(f"Node with ID '{node_id}' not found.")
        for key, value in kwargs.items():
            setattr(node, key, value)
        if 'node_type' in kwargs:
            self.invalidate_indices()
        else:
            self._property_stale = True
        # print(f"Node '{node_id}' updated successfully.")

    def update_edge(self, edge_id, **kwargs):
        """Updates attributes of an existing edge."""
        edge = self.find_edge_by_id(edge_id)
        if not edge:
            raise ValueError(f"Edge with ID '{edge_id}' not found.")
        for key, value in kwargs.items():
            setattr(edge, key, value)
        if kwargs.keys() & {'edge_id', 'edge_source', 'edge_target', 'edge_type'}:
            self.invalidate_indices()
        # print(f"Edge '{edge_id}' updated successfully.")


    def find_node_by_name(self, name):
        """
        Cerca un nodo per nome.

        Args:
            name (str): Nome del nodo da cercare.

        Returns:
            Node: Il nodo trovato, o None se non esiste.
        """
        for node in self.nodes:
            if node.name == name:
                return node
        return None
    
    def find_edge_by_nodes(self, source_id, target_id):
        """
        Cerca un arco basato sugli ID dei nodi sorgente e destinazione.

        Args:
            source_id (str): ID del nodo sorgente.
            target_id (str): ID del nodo destinazione.

        Returns:
            Edge: L'arco trovato, o None se non esiste.
        """
        for edge in self.edges:
            if edge.edge_source == source_id and edge.edge_target == target_id:
                return edge
        return None

    def get_connected_node_by_type(self, node, node_type):
        """
        Ottiene un nodo collegato di un determinato tipo.

        Args:
            node (Node): Nodo di partenza.
            node_type (str): Tipo di nodo da cercare.

        Returns:
            Node: Il nodo collegato del tipo specificato, o None se non trovato.
        """
        for edge in self.edges:
            if edge.edge_source == node.node_id:
                target_node = self.find_node_by_id(edge.edge_target)
                if target_node and target_node.node_type == node_type:
                    return target_node
            elif edge.edge_target == node.node_id:
                source_node = self.find_node_by_id(edge.edge_source)
                if source_node and source_node.node_type == node_type:
                    return source_node
        return None


    def get_connected_epoch_node_by_edge_type(self, node, edge_type: str):
        """
        Ottiene il nodo EpochNode connesso tramite un arco di tipo specifico.

        Args:
            node (Node): Il nodo da cui partire.
            edge_type (str): Il tipo di arco da filtrare.

        Returns:
            EpochNode | None: Il nodo EpochNode connesso, oppure None se non trovato.

        The first one in the order of `self.edges`, either end, read from
        the composite indices (`_edges_touching`): until 2026-10-07 a stale
        index scanned every edge and a clean one preferred the outgoing edges.
        """
        for epoch in self._epochs_touching(node, edge_type):
            return epoch
        return None


    def get_connected_epoch_nodes_list_by_edge_type(self, node, edge_type: str):
        """
        Ottiene una lista di nodi EpochNode connessi tramite un arco di tipo specifico.

        Args:
            node (Node): Il nodo da cui partire.
            edge_type (str): Il tipo di arco da filtrare.

        Returns:
            List[EpochNode]: Lista di nodi EpochNode connessi, in the order of
            `self.edges` (see :meth:`get_connected_epoch_node_by_edge_type`).
        """
        return list(self._epochs_touching(node, edge_type))

    def _epochs_touching(self, node, edge_type):
        for edge in self._edges_touching(node.node_id, edge_type):
            other_id = (edge.edge_target if edge.edge_source == node.node_id
                        else edge.edge_source)
            other = self.find_node_by_id(other_id)
            if other and other.node_type == "EpochNode":
                yield other


    # =========================================================================
    # CHRONOLOGY CALCULATION & TEMPORAL PROPAGATION (TPQ/TAQ)
    # =========================================================================

    # Relations where source / target is MORE RECENT than the other end. Read
    # from the connections datamodel (`implies`, 1.6.47: «this physical
    # relation implies that temporal one», one source for the whole library):
    # cuts, overlies, fills, is_after and their reverses today.
    _ORDERING = get_connections_datamodel().ordering_edges()
    _SOURCE_IS_MORE_RECENT = frozenset(n for n, d in _ORDERING.items() if d)
    _TARGET_IS_MORE_RECENT = frozenset(n for n, d in _ORDERING.items() if not d)
    del _ORDERING

    #: Every stratigraphic type the chronology dates: the datamodel's proper
    #: units (``family`` real or virtual in s3Dgraphy_node_datamodel.json) plus
    #: the legacy ``USM`` spelling some importers still produce. ``BR`` and
    #: ``SE`` are helper nodes (``family`` None): they are not seeded, only
    #: reached as neighbours of the propagation, exactly as before.
    #: RSF, TSU, UL, USN, USNt were missing until 1.6 (MICRO-cronologia § 2).
    #: Documents and authors join in 1.6.38 (MICRO le entità spaziotemporali,
    #: E.D. 10 Oct 2026): they are spatiotemporal entities like a unit and are
    #: dated by the same rules — a written start/end, their epochs, tpq/taq
    #: along is_after / has_same_time (connections 1.6.38 admits them there).
    CHRONOLOGY_TYPES = ('US', 'USVs', 'USVn', 'VSF', 'SF', 'USD',
                        'serSU', 'serUSD', 'serUSVn', 'serUSVs', 'serVSF', 'USM',
                        'COMP', 'serCOMP', 'COMPD', 'serCOMPD',
                        'RSF', 'TSU', 'UL', 'USN', 'USNt',
                        'document', 'author', 'author_ai',
                        # the units of the Landscape Graph (nodes 1.6.41)
                        'UT', 'UT0', 'district')

    #: Where a bound can come from, in :meth:`chronology`'s ``rule`` field.
    CHRONOLOGY_RULES = ('written', 'cited', 'epoch', 'sub_epoch', 'continuity', 'successor', 'event', 'contained',
                        'tpq', 'taq')

    def _chronology_nodes(self):
        nodes = []
        for t in self.CHRONOLOGY_TYPES:
            nodes.extend(self.get_nodes_by_type(t))
        return nodes

    def chronology(self, warnings=None, cited=None):
        """The propagated chronology, COMPUTED IN MEMORY — nothing is written.

        Returns ``{node_id: entry}`` for every node that ends up with a bound::

            {"start": 1100.0, "end": 1300.0,
             "start_rule": "tpq", "start_source": "USM101",
             "start_relation": "is_after",
             "end_rule": "epoch", "end_source": "EP_MED",
             "end_relation": "has_first_epoch",
             "rule": "tpq",                  # the start's rule (end's if no start)
             "contained": {"start": 100.0, "source": "RSF1", "original": "SF100",
                           "via": ["is_part_of", "changed_from"]}}

        THE PROVENANCE OF A PROPAGATED DATE IS THE RELATION IT TRAVELS ALONG
        (E.D., 29 Sep 2026): ``is_after`` with that unit, ``is_part_of``,
        ``changed_from``. The graph already holds those relations, so the date
        gets no field of its own and is never written — anyone can recompute it,
        a triple store included. ``*_relation`` and ``*_source`` are only the
        answer's EXPLANATION, for an interface to say «≥ 1100 · is_after
        USM101»: the edge type through which the bound reached this node, and
        the node at its other end.

        ``*_rule`` is one of :data:`CHRONOLOGY_RULES`:

        ``written``    a PropertyNode ``absolute_time_start/end`` on the node
                       itself (relation ``has_property``, source that
                       PropertyNode).
        ``epoch``      the node's epochs; the source is the epoch that gives
                       the bound. For a UNIT (a stratigraphic node, BR and SE
                       excepted) the epochs are those of its LIFE
                       (:func:`s3dgraphy.unit_life.unit_life`, MICRO-K §B2, E.D.
                       17 Nov 2026): the start is the start of its birth epoch
                       (relation ``has_first_epoch``), the end the limit of the
                       last epoch its life reaches — a virtual unit lives
                       in its birth epoch, a continuity closes either in its
                       epoch (relation ``unit_life``; ``end_life`` says the
                       status). A REAL unit with no continuity is still
                       existing: it reaches TODAY, its end is OPEN (None,
                       ``end_life.status`` ``still_existing``, ``end_kind``
                       ``open``) — never the limit of the latest epoch of the
                       graph (MICRO-LG3, E.D. 22 Nov 2026: «il frammento in
                       situ è la stessa US dall'antichità a oggi»). The
                       ``survive_in_epoch`` written by hand no longer move a
                       bound: the life implies or contradicts them. A real
                       unit is born only in a first epoch: with none, its
                       survivals are WINDOWS (below), not a start. A node
                       that is not a unit, or a virtual unit with no birth
                       epoch, reads min start / max end over
                       ``has_first_epoch`` + ``survive_in_epoch`` as before.
        ``continuity`` the end of a unit closed by a DATED continuity (BR):
                       its date, source the continuity, relation ``unit_life``.
        ``sub_epoch``  the same, when the node's epoch is a SUB-EPOCH whose bound
                       comes from its parent (``has_sub_epoch``, 1.6.47: the
                       sub-epoch restricts its parent's interval — a bound it
                       lacks, or one outside the parent, is the parent's); the
                       source is the parent epoch that gives the bound and the
                       relation ``has_sub_epoch``. See :meth:`epoch_intervals`.
        ``contained``  the latest start among what the node contains
                       (``is_part_of``, recursive; a member without a date of its
                       own is read on its original through ``changed_from``); the
                       source is the member, ``contained.original`` the original,
                       ``contained.via`` the relations walked.
        ``tpq`` / ``taq``  pushed along the stratigraphic sequence; the source is
                       the NEIGHBOUR it came from and the relation is the edge
                       between them, so a chain reads back step by step.
                       ``start_root`` / ``end_root`` say where the value was
                       born: ``{"node", "rule", "source"}`` — the unit whose own
                       bound it is, and its rule (``epoch`` / ``sub_epoch``: the
                       LIMIT of the epoch ``source``, not an end; ``written``: a
                       date). MICRO-C-CORREZIONI-ED. WHAT STILL EXISTS STAYS
                       (MICRO-LG5, E.D. 22 Nov 2026): a real unit no BR
                       closes and with no end written takes no TAQ — its end
                       stays open, a ``[chronology still existing]`` warning
                       says the TAQ it did not take; the TAQ still bounds
                       the units that end (a BR, an end written).
        ``successor``  the END of a unit that another ``changed_from`` it: the
                       beginning of the newer one, source that unit, relation
                       the edge (``changed_from`` / ``changed_to``). The newer
                       unit behaves as the continuity node of the older
                       (:mod:`s3dgraphy.unit_life`, MICRO-COL6, E.D. 28 Dec
                       2026). Both born in one epoch and the newer undated:
                       the limit of that epoch, rule ``epoch``.
        ``event``      MICRO-COL7: a dated stratigraphic event (SE) between the
                       two — the END of the older unit (``changed_from``, or a
                       BR linked to the event) is the year the event begins,
                       the START of the newer the year it ends; source the SE,
                       relation ``is_after`` (``unit_life`` through a BR). The
                       event itself keeps the dates written on it (rule
                       ``written``) and pushes its end as TPQ on what is above;
                       it pushes no TAQ of its own: a unit below an event is not
                       destroyed by it.
        ``cited``      the life of a SITE in a landscape (D-LG7, MICRO-LANDSCAPE-
                       ONTOLOGIA, 6 Nov 2026): computed from the studies cited
                       that took place there, never written. The studies live
                       in OTHER graphs, so the caller passes them: ``cited`` is
                       ``{node_id: {"start", "end", "start_source",
                       "end_source"}}`` as :func:`s3dgraphy.landscape.
                       cited_lives` gives it; the source is the study that
                       gives the bound and the relation ``study_took_place_at``.
                       A node named there joins the dated nodes (a site is a
                       LocationNodeGroup, which the chronology does not date
                       otherwise), so the sequence between sites (``is_after``)
                       propagates TPQ/TAQ like between units. Precedence:
                       written, then cited, then the epochs.

        CONTEMPORARIES (MICRO-LG3): the TPQ walks ``has_same_time`` and every
        relation the connections datamodel says implies it (``bonded_to`` —
        one construction, one first epoch —, ``abuts``, ``equals`` and their
        other spellings) both ways, as relation of the bound; the TAQ does
        not (two contemporary units may be taken away at different times).

        WINDOWS (MICRO-LG3): ``windows`` lists the intervals in which the node
        was alive at least at one moment — a ``survive_in_epoch`` of a real
        unit with no birth (rule ``survival``, or ``observed``: the importer's
        rule «described in the report of a campaign, alive in that
        campaign»), a membership ``is_in_functional_unit`` in a functional
        unit with a declared life (rule ``functional_unit``). They move no
        bound; ``start_latest`` (born no later than: the earliest window end)
        and ``end_earliest`` (alive at least until: the latest window start)
        sum them up, and a bound against them is a ``[chronology window]``
        warning. A node with windows and no bound is in the answer.

        A WRITTEN bound is never moved. When what the node contains says it is
        younger than it declares, ``contained`` is still reported beside it and a
        warning says so — intrusive material, a misattributed find, or a date to
        revise, and choosing among the three is not the library's job. Same Hard
        policy as before for ``tpq``/``taq`` against a written seed.

        ``warnings``: pass a list to receive the cycle / paradox / contradiction
        messages; nothing is appended to ``self.warnings`` here, so a call has no
        side effect at all. :meth:`calculate_chronology` is the in-memory writer
        EM-tools reads.
        """
        from .resolvers.builtin_rules import containment_tpq_detail

        sink = warnings if warnings is not None else []
        strat_nodes = self._chronology_nodes()
        cited = dict(cited or {})
        if cited:
            known = {n.node_id for n in strat_nodes}
            for nid in cited:
                node = self.find_node_by_id(nid)
                if node is not None and nid not in known:
                    strat_nodes.append(node)
                    known.add(nid)
        # the epochs' effective intervals, sub-epochs restricted by their parent
        self._epoch_iv = self.epoch_intervals(warnings=sink)
        # the lives of the units (MICRO-K §B2): one index for all of them
        from .resolvers.provenance import EdgeIndex
        self._life_ix = EdgeIndex(self)
        self._life_end = {}

        # Pass 0: stratigraphic cycles (AI-extracted graphs can close loops).
        self._warn_on_stratigraphic_cycles(sink)

        # Pass 1: base bounds — written on the node, else its epochs.
        state = {}
        written_start, written_end = {}, {}
        for node in strat_nodes:
            st = state.setdefault(node.node_id, self._blank_bounds())
            for side, written in (("start", written_start), ("end", written_end)):
                found = self._base_bound(node, side)
                life = cited.get(node.node_id)
                if (life and life.get(side) is not None
                        and (found is None or found[1] != "written")):
                    found = (float(life[side]), "cited",
                             life.get(side + "_source"), "study_took_place_at")
                if found is None:
                    continue
                self._set_bound(st, side, *found)
                if found[1] == "written":
                    written[node.node_id] = found[0]
        # MICRO-COL10: a year written as a range is not a year
        from .value_range import range_warnings
        sink.extend(f"[chronology range] {w['message_en']}." for w in range_warnings(self)
                    if w["rule"] == "range_where_one_number"
                    and "absolute_time_" in str(self.find_node_by_id(w["id"]).property_type or w["name"]))
        life_ix = self._life_ix
        # MICRO-COL6: what the rule «the newer unit closes the older» could not
        # decide, and an end written after the beginning of the newer (kept)
        from .unit_life import closed_units, event_dates, unit_life
        for nid in closed_units(self, index=life_ix):
            life = unit_life(self, nid, index=life_ix)
            for w in life["warnings"]:
                tag = "event" if w["rule"].startswith("event_") else "changed_from"
                sink.append(f"[chronology {tag}] {w['message_en']}.")
            event = life["end_event"]
            if event is not None:         # MICRO-COL7
                if written_end.get(nid, life["end_value"]) != life["end_value"]:
                    sink.append(f"[chronology event] '{getattr(life_ix.node(nid), 'name', None) or nid}' "
                                f"declares absolute_time_end={written_end[nid]} but '{event['name']}', "
                                f"which closes it, begins at {life['end_value']}. Keeping the declared value.")
            elif life["status"] == "moved" and written_end.get(nid, life["end_value"]) > life["end_value"]:
                old, new = (getattr(life_ix.node(x), "name", None) or x for x in (nid, life["successor"]))
                sink.append(f"[chronology changed_from] '{old}' declares absolute_time_end="
                            f"{written_end[nid]} but '{new}', which changed from it, starts at "
                            f"{life['end_value']}. Keeping the declared value.")
        # MICRO-COL7: the dates written on an event are its own (it is not a
        # unit: no life, no epoch, only what it declares)
        events = []
        for node in self.get_nodes_by_type("SE"):
            nid = node.node_id
            dates = event_dates(self, nid, index=life_ix)
            if dates[0] is None:
                continue
            events.append(node)
            st = state.setdefault(nid, self._blank_bounds())
            found = [self._base_bound(node, side) for side in ("start", "end")]
            props = [f[2] if f is not None and f[1] == "written" else None for f in found]
            for side, value, prop, other, written in (("start", dates[0], *props, written_start),
                                                      ("end", dates[1], *reversed(props), written_end)):
                self._set_bound(st, side, value, "written", prop or other, "has_property")
                written[nid] = value
        epoch_iv = self._epoch_iv
        self._epoch_iv = None
        self._life_ix = None
        life_end, self._life_end = self._life_end, {}

        # Pass 2: what the node contains (a container is not older than its
        # contents). Beside a written start, never over it.
        for node in strat_nodes:
            found = containment_tpq_detail(self, node)
            if found is None:
                continue
            value, member, original = found
            st = state[node.node_id]
            st["contained"] = {
                "start": value, "source": member.node_id,
                "original": original.node_id if original is not None else None,
                "via": ["is_part_of"] + (["changed_from"] if original is not None else [])}
            if st["start_rule"] == "written":
                if st["start"] < value:
                    label = getattr(node, "name", None) or node.node_id
                    via = getattr(member, "name", None) or member.node_id
                    if original is not None:
                        via += f" ← {getattr(original, 'name', None) or original.node_id}"
                    sink.append(
                        f"[chronology contained] node '{label}' declares "
                        f"absolute_time_start={st['start']} but contains '{via}' "
                        f"whose start is {value}. Keeping the declared value.")
            elif st["start"] is None or value > st["start"]:
                self._set_bound(st, "start", value, "contained", member.node_id, "is_part_of")

        # Pass 3: TPQ/TAQ along the stratigraphic sequence. MICRO-LG5 (E.D.,
        # 22 Nov 2026, 17:00): what still exists stays — a REAL unit no
        # continuity (BR) closes and with no end written is still existing
        # (MICRO-LG3), it reaches today: no TAQ shortens it (the elevation
        # USV/s that collapses in its epoch leaves the foundation below it).
        from .unit_life import continuities_of
        still_existing = set()
        for node in strat_nodes:
            nid = node.node_id
            if nid in written_end or not self._is_real_unit(node):
                continue
            le = life_end.get(nid)
            if le is not None:
                if le["status"] == "still_existing":
                    still_existing.add(nid)
            elif not continuities_of(self, nid, index=life_ix):
                still_existing.add(nid)
        self._propagate_bounds(strat_nodes, state, written_start, written_end, sink,
                               still_existing=still_existing, events=events)

        # Pass 4 (MICRO-LG3): the windows of life — a survival of a unit with
        # no birth, a membership in a dated functional unit. They move no
        # bound: they say born no later than (start_latest) and alive at
        # least until (end_earliest), and a bound that contradicts them is a
        # warning.
        windows = {}
        for node in strat_nodes:
            ws = self._life_windows(node, epoch_iv or {}, life_ix)
            if ws:
                windows[node.node_id] = ws
                st = state[node.node_id]
                label = getattr(node, "name", None) or node.node_id
                latest = [w["end"] for w in ws if w["end"] is not None]
                earliest = [w["start"] for w in ws if w["start"] is not None]
                if latest and st["start"] is not None and st["start"] > min(latest):
                    sink.append(f"[chronology window] node '{label}' starts at {st['start']} "
                                f"but was alive by {min(latest)} (a window of its life).")
                if earliest and st["end"] is not None and st["end"] < max(earliest):
                    sink.append(f"[chronology window] node '{label}' ends at {st['end']} "
                                f"but was alive in {max(earliest)} (a window of its life).")

        out = {}
        for nid, st in state.items():
            if st["start"] is None and st["end"] is None and nid not in windows:
                continue
            entry = {k: st[k] for k in self._BOUND_KEYS}
            entry["rule"] = st["start_rule"] or st["end_rule"]
            for side in ("start", "end"):
                if st.get(side + "_rule") in ("tpq", "taq") and st.get(side + "_root"):
                    entry[side + "_root"] = st[side + "_root"]
            if "contained" in st:
                entry["contained"] = st["contained"]
            if nid in life_end and (st.get("end_relation") == "unit_life"
                                    or st.get("end_rule") in ("successor", "event")
                                    or life_end[nid]["status"] == "still_existing"):
                entry["end_life"] = life_end[nid]
            if nid in windows:
                ws = windows[nid]
                entry["windows"] = ws
                latest = [w["end"] for w in ws if w["end"] is not None]
                earliest = [w["start"] for w in ws if w["start"] is not None]
                entry["start_latest"] = min(latest) if latest else None
                entry["end_earliest"] = max(earliest) if earliest else None
            out[nid] = entry
        return out

    def calculate_chronology(self, graph=None):
        """
        Calculate chronology for all stratigraphic nodes and WRITE it on them.

        The in-memory form EM-tools has always used: ``CALCUL_START_T`` /
        ``CALCUL_END_T`` on ``node.attributes``, warnings on ``self.warnings``.
        It is now a wrapper of :meth:`chronology`, which computes the same thing
        without writing. These attributes are in-memory state and never part of
        a document: the em.json exporter leaves them out
        (``emjson_exporter.CALCULATED_KEYS``).

        A node the chronology no longer dates loses a stale ``CALCUL_*`` from an
        earlier run — the old writer never cleared, and a deleted date lingered.

        Args:
            graph: Deprecated, ignored. Kept for backwards compatibility.
        """
        warnings = []
        chron = self.chronology(warnings=warnings)
        self.warnings.extend(warnings)
        for node in self._chronology_nodes():
            if node.node_id not in chron:
                node.attributes.pop("CALCUL_START_T", None)
                node.attributes.pop("CALCUL_END_T", None)
        for nid, entry in chron.items():
            node = self.find_node_by_id(nid)
            if node is None:
                continue
            for side, key in (("start", "CALCUL_START_T"), ("end", "CALCUL_END_T")):
                if entry[side] is not None:
                    node.attributes[key] = entry[side]
                else:
                    node.attributes.pop(key, None)
        return chron

    _BOUND_KEYS = ("start", "end", "start_rule", "end_rule", "start_source",
                   "end_source", "start_relation", "end_relation")

    @classmethod
    def _blank_bounds(cls):
        return dict.fromkeys(cls._BOUND_KEYS)

    @staticmethod
    def _set_bound(st, side, value, rule, source, relation):
        st[side] = value
        st[side + "_rule"] = rule
        st[side + "_source"] = source
        st[side + "_relation"] = relation

    @staticmethod
    def _bound_root(state, node_id, side):
        """Where a pushed bound was BORN (MICRO-C-CORREZIONI-ED): the unit
        whose own bound it is and its rule and source — ``epoch`` /
        ``sub_epoch`` say the value is the limit of that epoch, not an end
        written anywhere («TAQ · is_after USV101 — limite dell'epoca II A.D.»)."""
        st = state.get(node_id) or {}
        if st.get(side + "_rule") in ("tpq", "taq") and st.get(side + "_root"):
            return dict(st[side + "_root"])
        return {"node": node_id, "rule": st.get(side + "_rule"),
                "source": st.get(side + "_source")}

    def _base_bound(self, node, side):
        """``(value, rule, source_id, relation)`` for one side, or None.

        The same order as the resolver (``absolute_time_*`` rules): the node's
        own PropertyNode, then its epochs aggregated (min start / max end). No
        graph-level default exists for chronology.
        """
        from .resolvers import get_rule
        from .resolvers.builtin_rules import _node_temporal_property_found

        prop_type = "absolute_time_" + side
        found = _node_temporal_property_found(self, node, prop_type)
        if found is not None:
            return found[0], "written", found[1].node_id, "has_property"
        rule = get_rule(prop_type)
        intervals = getattr(self, "_epoch_iv", None)
        if intervals is None:
            intervals = self.epoch_intervals()
        life = self._life_bound(node, side, intervals)
        if life is not None:
            return life
        if self._is_real_unit(node):
            # MICRO-LG3: a REAL unit is born only in its first epoch (a
            # survival is not a birth: it is a window, see _life_windows) and
            # still existing it reaches today — its end is open, never the
            # limit of an epoch. With no birth epoch, only a dated
            # continuity gives it an end.
            if side == "end":
                from .unit_life import _continuity_date, continuities_of, unit_life
                ix = getattr(self, "_life_ix", None)
                life = unit_life(self, node.node_id, index=ix)
                if life["end_event"] is not None:
                    return float(life["end_value"]), "event", life["end_event"]["id"], "unit_life"
                for br in continuities_of(self, node.node_id, index=ix):
                    from .resolvers.provenance import _ix as _pix
                    v = _continuity_date(self, br, _pix(self, ix))
                    if v is not None:
                        return float(v), "continuity", br, "unit_life"
            return None
        values, seen = [], set()
        for edge_type in ("has_first_epoch", "survive_in_epoch"):
            for epoch in self.get_connected_epoch_nodes_list_by_edge_type(node, edge_type):
                if epoch.node_id in seen:
                    continue
                seen.add(epoch.node_id)
                iv = intervals.get(epoch.node_id) or {}
                v = iv.get(side)
                if v is not None:
                    values.append((float(v), epoch, edge_type))
        if not values:
            return None
        best = rule.swimlane_aggregate([v for v, _, _ in values])
        _, epoch, edge_type = next(x for x in values if x[0] == best)
        iv = intervals.get(epoch.node_id) or {}
        if iv.get(side + "_rule") == "sub_epoch":
            return best, "sub_epoch", iv[side + "_source"], "has_sub_epoch"
        return best, "epoch", epoch.node_id, edge_type

    @staticmethod
    def _is_real_unit(node):
        """A unit of the REAL family (US, USD, SF, RSF, their series… —
        ``classification.is_real``), BR and SE excepted."""
        from .nodes.stratigraphic_node import StratigraphicNode
        if (not isinstance(node, StratigraphicNode)
                or getattr(node, "node_type", "") in ("BR", "SE")):
            return False
        from .unit_life import is_real
        return is_real(node)

    def _life_windows(self, node, intervals, ix):
        """The WINDOWS of life of a unit (MICRO-LG3, E.D. 22 Nov 2026): the
        intervals in which it was alive at least at one moment —
        ``[{"start", "end", "rule", "source", "relation"}]``.

        ``survive_in_epoch`` of a REAL unit with no birth epoch: it was alive
        in that epoch (rule ``survival``, or ``observed`` when the edge says
        ``attributes.rule == "observed_in_campaign"`` — the importer's rule:
        a unit described in the report of a campaign was alive then).
        MICRO-LG3b: an ``observed`` survival is a window also for a unit WITH
        a birth (the importer writes it only for a USD or a unit closed by a
        BR), and when the edge carries ``attributes.year`` the window is that
        year, not the whole epoch: «nel 2006 c'era ancora» — a BR before 2006
        contradicts it (``[chronology window]``).

        MICRO-LG7: the observation is now a PropertyNode ``observation`` of
        the unit (s3dgraphy.observation) — a window with the year, ALWAYS,
        source the property, relation ``has_property``; the edges
        ``observed_in_campaign`` are read only in a graph not migrated.

        ``is_in_functional_unit``: a member of a functional unit with a
        declared life was alive in some moment of it (rule
        ``functional_unit``, source the unit, relation the edge) — the
        membership is a chronological constraint (decision of E.D., 22 Nov
        2026, «l'appartenenza dà informazione cronologica alla US»)."""
        from .nodes.group_node import FunctionalUnitNodeGroup
        out = []
        nid = node.node_id
        if self._is_real_unit(node):
            born = bool([t for t in ix.targets(nid, "has_first_epoch") if ix.is_epoch(t)])
            for e in ix.out.get(nid, ()):
                if e.edge_type != "survive_in_epoch" or not ix.is_epoch(e.edge_target):
                    continue
                attrs = getattr(e, "attributes", None) or {}
                observed = attrs.get("rule") == "observed_in_campaign"
                # MICRO-LG3b: an observation is a window even for a unit with
                # a birth — the importer writes it only for a USD (a window of
                # dating) or a unit closed by a BR (alive at least until the
                # year: the BR cannot be earlier). A plain survival of a unit
                # with a birth is part of its life, not a window.
                if born and not observed:
                    continue
                iv = intervals.get(e.edge_target) or {}
                lo, hi = iv.get("start"), iv.get("end")
                year = attrs.get("year") if observed else None
                try:
                    year = float(year) if year is not None else None
                except (TypeError, ValueError):
                    year = None
                if year is not None:          # the year of the document itself
                    lo = hi = year
                if lo is None and hi is None:
                    continue
                out.append({"start": lo, "end": hi,
                            "rule": "observed" if observed else "survival",
                            "source": e.edge_target, "relation": "survive_in_epoch",
                            **({"document": attrs["document"]} if attrs.get("document") else {}),
                            **({"year": year} if year is not None else {})})
            # MICRO-LG7 (E.D., 22 Nov 2026): the observation in a campaign is a
            # record of its own (PropertyNode ``observation``, the year and the
            # source), independent of the epochs — ALWAYS a window (a lower
            # bound of the end), also when the year falls in an epoch that is
            # already the unit's. The edges above are only read for a graph
            # that was not migrated (s3dgraphy.observation).
            from .observation import is_observation, observation_windows
            if any(e.edge_type == "has_property" and is_observation(ix.node(e.edge_target))
                   for e in ix.out.get(nid, ())):
                out.extend(observation_windows(self, nid, epoch_intervals=intervals))
        for e in ix.out.get(nid, ()):
            if e.edge_type != "is_in_functional_unit":
                continue
            if not isinstance(ix.node(e.edge_target), FunctionalUnitNodeGroup):
                continue
            from .functional_units import declared_life
            lo, hi = declared_life(self, e.edge_target, epoch_intervals=intervals)
            if lo is None and hi is None:
                continue
            out.append({"start": lo, "end": hi, "rule": "functional_unit",
                        "source": e.edge_target, "relation": "is_in_functional_unit"})
        return out

    def _life_bound(self, node, side, intervals):
        """A UNIT's bound from its LIFE (MICRO-K §B2), or None when the node
        is not a unit or its life has no birth epoch: ``(value, rule, source,
        relation)`` as :meth:`_base_bound`."""
        from .nodes.stratigraphic_node import StratigraphicNode
        if (not isinstance(node, StratigraphicNode)
                or getattr(node, "node_type", "") in ("BR", "SE")):
            return None
        from .unit_life import MOVED, moves, unit_life
        ix = getattr(self, "_life_ix", None)
        life = unit_life(self, node.node_id, index=ix)
        moved = life["status"] in MOVED
        if side == "start" and life["start_event"] is not None:
            return float(life["start_value"]), "event", life["start_event"]["id"], "is_after"
        if life["birth"] is None and not (moved and side == "end"):
            return None

        def epoch_bound(eid, which, relation):
            iv = intervals.get(eid) or {}
            v = iv.get(which)
            if v is None:
                return None
            if iv.get(which + "_rule") == "sub_epoch":
                return float(v), "sub_epoch", iv[which + "_source"], "has_sub_epoch"
            return float(v), "epoch", eid, relation

        if side == "start":
            return epoch_bound(life["birth"], "start", "has_first_epoch")
        store = getattr(self, "_life_end", None)
        if store is not None:
            store[node.node_id] = {"status": life["status"], "why": life["why"],
                                   "end_kind": life["end_kind"]}
        if life["end_event"] is not None:
            return (float(life["end_value"]), "event", life["end_event"]["id"],
                    "is_after" if moved else "unit_life")
        if life["status"] == "ended" and life["end_value"] is not None:
            return float(life["end_value"]), "continuity", life["continuity"], "unit_life"
        limit = life.get("end_limit_of")
        if life["status"] == "moved":
            # MICRO-COL6: the end is the beginning of the unit that takes its
            # place — of its epoch as every bound here reads it (a sub-epoch
            # restricted by its parent)
            new = life["successor"]
            value = (intervals.get(limit) or {}).get("start") if limit is not None else None
            relation = moves(self, index=ix)[node.node_id][new]
            return (float(value if value is not None else life["end_value"]),
                    "successor", new, relation)
        if limit is None:
            return None
        return epoch_bound(limit, "end", "unit_life")

    def epoch_intervals(self, warnings=None):
        """The EFFECTIVE interval of every epoch, sub-epochs included.

        Returns ``{epoch_id: {"start", "end", "start_rule", "end_rule",
        "start_source", "end_source", "parent"}}``. An epoch's own bounds are
        :func:`resolvers.builtin_rules._epoch_start` / ``_epoch_end`` (a
        PropertyNode on the epoch wins over its header), rule ``epoch``, source
        itself.

        A SUB-EPOCH (target of ``has_sub_epoch``, whose source is the parent —
        verified in connections 1.6.47; the reverse spelling ``is_in_epoch``,
        sub-epoch → parent, is read too) RESTRICTS its parent's interval
        (MICRO-LAB orizzonti, 24 Oct 2026): its effective interval is the
        intersection of its own with the parent's effective one. A bound it
        does not declare is the parent's; a bound outside the parent is brought
        back to the parent's, and ``warnings`` says so. Either way the rule is
        ``sub_epoch`` and the source is the epoch that gives the value (the
        nearest ancestor that declares it). Recursive: a phase of a phase reads
        its grandparent through its parent. A cycle of has_sub_epoch is
        reported and cut. Nothing is written.
        """
        from .resolvers.builtin_rules import _epoch_start, _epoch_end
        sink = warnings if warnings is not None else []
        epochs = {n.node_id: n for n in self.nodes
                  if getattr(n, "node_type", None) == "EpochNode"}
        parent = {}
        for e in self.edges:
            if e.edge_type == "has_sub_epoch":
                child, par = e.edge_target, e.edge_source
            elif e.edge_type == "is_in_epoch":
                child, par = e.edge_source, e.edge_target
            else:
                continue
            if child in epochs and par in epochs and child != par:
                parent.setdefault(child, par)
        out, active = {}, set()

        def own(epoch, side):
            v = (_epoch_start if side == "start" else _epoch_end)(self, epoch)
            return float(v) if v is not None else None

        def resolve(eid):
            if eid in out:
                return out[eid]
            epoch = epochs[eid]
            entry = {"parent": None}
            for side in ("start", "end"):
                v = own(epoch, side)
                entry[side] = v
                entry[side + "_rule"] = "epoch" if v is not None else None
                entry[side + "_source"] = eid if v is not None else None
            par = parent.get(eid)
            if par is not None and par in active:
                sink.append(f"[chronology sub-epoch] has_sub_epoch cycle through "
                            f"'{getattr(epoch, 'name', eid)}'; its parent is ignored")
                par = None
            if par is not None:
                active.add(eid)
                p = resolve(par)
                active.discard(eid)
                entry["parent"] = par
                for side, outside in (("start", lambda mine, theirs: mine < theirs),
                                      ("end", lambda mine, theirs: mine > theirs)):
                    pv = p.get(side)
                    if pv is None:
                        continue
                    mine = entry[side]
                    src = (p[side + "_source"] if p.get(side + "_rule") == "sub_epoch"
                           else par)
                    if mine is None:
                        entry[side], entry[side + "_rule"], entry[side + "_source"] = (
                            pv, "sub_epoch", src)
                    elif outside(mine, pv):
                        sink.append(
                            f"[chronology sub-epoch] sub-epoch "
                            f"'{getattr(epoch, 'name', eid)}' declares {side}_time="
                            f"{mine} outside its parent "
                            f"'{getattr(epochs[par], 'name', par)}' ({side} {pv}); "
                            f"restricted to the parent's.")
                        entry[side], entry[side + "_rule"], entry[side + "_source"] = (
                            pv, "sub_epoch", src)
            out[eid] = entry
            return entry

        for eid in epochs:
            resolve(eid)
        return out

    def _warn_on_stratigraphic_cycles(self, sink=None):
        """Detect cycles in the stratigraphic ``is_after`` / ``cuts`` /
        ``overlies`` / ``fills`` partial order and emit a warning per
        cycle, including per-node attribution (who claimed which end of
        each offending relation). Into ``sink`` when given, else
        ``self.warnings``.
        """
        if sink is None:
            sink = self.warnings
        from .diagnostics import detect_stratigraphic_cycles, format_attribution

        cycles = detect_stratigraphic_cycles(self)
        for cycle in cycles:
            names = []
            for nid in cycle:
                n = self.find_node_by_id(nid)
                label = getattr(n, "name", None) or nid
                attr = ""
                if n is not None:
                    # Attribute by the start-date claim on this node
                    # (end-date attribution would be symmetric; one side
                    # is enough to point the user at the extractor).
                    attr = format_attribution(self, n, "absolute_time_start")
                names.append(f"{label}{attr}")
            if len(cycle) == 1:
                sink.append(
                    f"[stratigraphic cycle] self-loop on {names[0]}. "
                    f"Physically impossible; review the extraction."
                )
            else:
                chain = " → ".join(names) + f" → {names[0]}"
                sink.append(
                    f"[stratigraphic cycle] {chain}. "
                    f"Physically impossible; review the extractors involved."
                )

    def _find_temporal_property(self, node, property_type):
        """
        Find a property node of a given type connected to a stratigraphic node.

        Searches via 'has_property' edges for PropertyNode with matching
        property_type OR name (GraphML imports may store the type as the node name
        while property_type defaults to "string").

        The temporal value may be in `value` or `description` (GraphML stores
        annotation text in description).

        Args:
            node: The stratigraphic node to search from.
            property_type: The property type to find (e.g. "absolute_time_start").

        Returns:
            PropertyNode or None (with value guaranteed set if found)
        """
        for edge in self.get_connected_edges(node.node_id):
            if edge.edge_type == "has_property" and edge.edge_source == node.node_id:
                prop_node = self.find_node_by_id(edge.edge_target)
                if not prop_node or not isinstance(prop_node, PropertyNode):
                    continue
                # Match by property_type OR by node name
                if prop_node.property_type == property_type or prop_node.name == property_type:
                    # Ensure value is populated (GraphML may store it in description)
                    if (not prop_node.value or prop_node.value == "") and prop_node.description \
                            and not (prop_node.data or {}).get("range"):
                        try:
                            float(prop_node.description)
                            prop_node.value = prop_node.description
                        except (ValueError, TypeError):
                            pass
                    return prop_node
        return None

    def get_property(self, node, rule_id, default=None):
        """Resolve a propagative property on ``node`` via the registered rule.

        Convenience wrapper around :func:`s3dgraphy.resolvers.resolve`.
        Walks the 3-level hierarchy (node > swimlane > graph) and returns
        the first non-null value, or ``default``.

        Example::

            author = graph.get_property(node, "author")
            start  = graph.get_property(node, "absolute_time_start")

        Args:
            node: The node to resolve the property for.
            rule_id: Id of a registered PropagationRule (see
                :func:`s3dgraphy.resolvers.list_rules`).
            default: Value to return when no level yields a non-null value.

        Raises:
            KeyError: If ``rule_id`` is not registered.
        """
        from .resolvers import resolve, get_rule
        return resolve(self, node, get_rule(rule_id), default=default)

    def _propagate_bounds(self, strat_nodes, state, written_start, written_end, sink,
                          still_existing=frozenset(), events=()):
        """
        Propagate Terminus Post Quem (TPQ) and Terminus Ante Quem (TAQ) constraints
        with coherence checking (DP-32 Layer B, Hard paradox policy), on the
        ``state`` map of :meth:`chronology` — nothing is written on the nodes.

        TPQ (propagates upward to more recent nodes):
            If node A starts at X, no node MORE RECENT than A starts before X.

        TAQ (propagates downward to more ancient nodes):
            If node A ends at Y, no node MORE ANCIENT than A ends after Y.

        Only restricts (tightens) derived values; never widens them. A tightened
        bound records the NEIGHBOUR it came from and the edge between them —
        its provenance is that relation.

        Paradox policy (Hard):
            If a node carries a WRITTEN seed (a PropertyNode absolute_time_start /
            absolute_time_end) and the incoming stratigraphic constraint would
            modify it, propagation is *blocked* at that node: the written seed is
            kept, a warning goes to ``sink``, and BFS does not traverse further
            through the conflicting node.

        What still exists stays (MICRO-LG5, E.D. 22 Nov 2026): a unit in
        ``still_existing`` (a real unit no BR closes, no end written) takes
        no TAQ — it reaches today. The TAQ goes on through it to the more
        ancient units, and once per unit a ``[chronology still existing]``
        warning says the TAQ it did not take (the tightest).

        ``events`` (MICRO-COL7): the dated stratigraphic events. What is above
        an event begins no earlier than its END, the TPQ it pushes; it pushes no
        TAQ — a unit below an event is not ended by it.
        """
        from .diagnostics import format_attribution
        spared = {}

        # node_id -> [(neighbour_id, edge_type)]
        more_recent_of = {}
        more_ancient_of = {}
        for edge in self.edges:
            et = edge.edge_type
            if et in self._SOURCE_IS_MORE_RECENT:
                more_recent_of.setdefault(edge.edge_target, []).append((edge.edge_source, et))
                more_ancient_of.setdefault(edge.edge_source, []).append((edge.edge_target, et))
            elif et in self._TARGET_IS_MORE_RECENT:
                more_recent_of.setdefault(edge.edge_source, []).append((edge.edge_target, et))
                more_ancient_of.setdefault(edge.edge_target, []).append((edge.edge_source, et))

        # CONTEMPORARIES (MICRO-LG3): a unit contemporary with another —
        # has_same_time, and every physical relation that implies it in the
        # connections datamodel (bonded_to: one construction, so one first
        # epoch; equals) — starts no earlier than the other's TPQ: the
        # start pass walks them both ways. Never the end: two contemporary
        # units may be taken away at different times.
        same_time = set(get_connections_datamodel().same_time_edges()) | {"has_same_time"}
        start_adjacency = {k: list(v) for k, v in more_recent_of.items()}
        for edge in self.edges:
            if edge.edge_type in same_time and edge.edge_source != edge.edge_target:
                start_adjacency.setdefault(edge.edge_source, []).append(
                    (edge.edge_target, edge.edge_type))
                start_adjacency.setdefault(edge.edge_target, []).append(
                    (edge.edge_source, edge.edge_type))

        passes = (
            # side, adjacency, written seeds, rule, "tighter?", wording
            ("start", start_adjacency, written_start, "tpq",
             lambda new, cur: cur is None or cur < new,
             "more recent", "TPQ"),
            ("end", more_ancient_of, written_end, "taq",
             lambda new, cur: cur is None or cur > new,
             "more ancient", "TAQ"),
        )
        for side, adjacency, written, rule, tighter, wording, short in passes:
            dated = {n.node_id for n in events} if side == "start" else ()
            for node in [*strat_nodes, *(events if dated else ())]:
                value = state[node.node_id]["end" if node.node_id in dated else side]
                if value is None:
                    continue

                visited = {node.node_id}
                # (neighbour, the node it is reached from, the edge between them)
                queue = [(nid, node.node_id, et)
                         for nid, et in adjacency.get(node.node_id, [])]
                while queue:
                    neighbor_id, via_id, edge_type = queue.pop(0)
                    if neighbor_id in visited:
                        continue
                    visited.add(neighbor_id)

                    neighbor = self.find_node_by_id(neighbor_id)
                    if not neighbor or not hasattr(neighbor, 'node_type'):
                        continue

                    declared = written.get(neighbor_id)
                    if declared is not None and tighter(value, declared):
                        attr = format_attribution(self, neighbor, "absolute_time_" + side)
                        neighbor_label = getattr(neighbor, "name", None) or neighbor_id
                        node_label = getattr(node, "name", None) or node.node_id
                        sink.append(
                            f"[chronology paradox] node '{neighbor_label}' declares "
                            f"absolute_time_{side}={declared}{attr} but is stratigraphically "
                            f"{wording} than '{node_label}' whose {side}_time={value}. "
                            f"Keeping declared value; {short} propagation is stopped at this node."
                        )
                        # Hard policy: do not overwrite, do not traverse further.
                        continue

                    nst = state.setdefault(neighbor_id, self._blank_bounds())
                    if side == "end" and neighbor_id in still_existing:
                        # still existing: the TAQ is at most a warning
                        old = spared.get(neighbor_id)
                        if old is None or value < old[0]:
                            spared[neighbor_id] = (value, node, via_id, edge_type)
                    elif tighter(value, nst[side]):
                        self._set_bound(nst, side, value, rule, via_id, edge_type)
                        nst[side + "_root"] = self._bound_root(state, node.node_id, side)

                    for next_id, et in adjacency.get(neighbor_id, []):
                        if next_id not in visited:
                            queue.append((next_id, neighbor_id, et))
        for nid, (value, origin, via_id, edge_type) in spared.items():
            node = self.find_node_by_id(nid)
            via = self.find_node_by_id(via_id)
            label = getattr(node, "name", None) or nid
            origin_label = getattr(origin, "name", None) or origin.node_id
            via_label = getattr(via, "name", None) or via_id
            sink.append(
                f"[chronology still existing] node '{label}' is still existing (no "
                f"continuity closes it): the TAQ {value} of '{origin_label}' (through "
                f"'{via_label}', {edge_type}) does not end it — it reaches today.")

    def filter_nodes_by_time_range(self, *args):
        """
        Filter stratigraphic nodes that overlap with a given time range.

        Accepts:
            filter_nodes_by_time_range(start_time, end_time)       - new API
            filter_nodes_by_time_range(graph, start_time, end_time) - old API (graph ignored)
        """
        if len(args) == 3:
            # Old API: (graph, start_time, end_time) - ignore graph
            start_time, end_time = float(args[1]), float(args[2])
        elif len(args) == 2:
            start_time, end_time = float(args[0]), float(args[1])
        else:
            return []
        return self._filter_nodes_by_time_range(start_time, end_time)

    def _filter_nodes_by_time_range(self, start_time, end_time):
        """
        Filter stratigraphic nodes that overlap with a given time range.

        A node is included if its [CALCUL_START_T, CALCUL_END_T] interval
        overlaps with [start_time, end_time].

        Args:
            start_time (float): Start of the time range.
            end_time (float): End of the time range.

        Returns:
            list: StratigraphicNodes within the specified time range.
        """
        filtered_nodes = []
        for node in self.get_nodes_by_type("StratigraphicNode"):
            node_start = node.attributes.get("CALCUL_START_T")
            node_end = node.attributes.get("CALCUL_END_T")
            if node_start is not None and node_end is not None:
                if start_time <= node_end and end_time >= node_start:
                    filtered_nodes.append(node)
        return filtered_nodes

    def print_node_connections(self, node):

        # print(f"Node: {node.name}, Type: {node.node_type}")
        # print("Connections:")

        for edge in self.edges:
            if edge.edge_source == node.node_id:
                target_node = self.find_node_by_id(edge.edge_target)
                if target_node:
                    pass
                    # print(f"  Connection Type: {edge.edge_type} ({edge.label})")
                    # print(f"    - Target Node: {target_node.name}, Type: {target_node.node_type}")
            elif edge.edge_target == node.node_id:
                source_node = self.find_node_by_id(edge.edge_source)
                if source_node:
                    pass
                    # print(f"  Connection Type: {edge.edge_type} ({edge.label})")
                    # print(f"    - Source Node: {source_node.name}, Type: {source_node.node_type}")


    def get_connected_nodes_by_filters(self, node, target_node_type="all", edge_type="all"):
        """
        Ottiene una lista di nodi collegati in base ai filtri specificati su target_node_type ed edge_type.

        Args:
            node (Node): Nodo di partenza.
            target_node_type (str): Tipo di nodo target da cercare ("all" per nessun filtro).
            edge_type (str): Tipo di edge da cercare ("all" per nessun filtro).

        Returns:
            list[Node]: Lista di nodi collegati che soddisfano i criteri specificati.
        """
        connected_nodes = []

        for edge in self.edges:
            # Filtra per edge_type se specificato
            if edge_type != "all" and edge.edge_type != edge_type:
                continue

            # Verifica se il nodo di partenza è source o target dell'edge
            if edge.edge_source == node.node_id:
                target_node = self.find_node_by_id(edge.edge_target)
                # Filtra per target_node_type se specificato
                if target_node and (target_node_type == "all" or target_node.node_type == target_node_type):
                    connected_nodes.append(target_node)
            elif edge.edge_target == node.node_id:
                source_node = self.find_node_by_id(edge.edge_source)
                # Filtra per target_node_type se specificato
                if source_node and (target_node_type == "all" or source_node.node_type == target_node_type):
                    connected_nodes.append(source_node)

        return connected_nodes


    # ── containment (DP-36) and functional membership (DP-72) ────────────────
    # Two axes, deliberately distinct even though both project to P46i:
    #   `is_part_of`             NESTING — physical containment, one primary
    #                            parent, drawn as a box, propagates the epoch
    #                            lane. Per the manual, "containment is a
    #                            relationship (edge), not a change in node type:
    #                            the presence of is_part_of edges is the only
    #                            discriminant".
    #   `is_in_functional_unit`  TAG — m:n membership in a Functional Unit,
    #                            which legitimately spans epochs and therefore
    #                            cannot be a swimlane box.
    def chronology_now(self, node):
        """What this node's chronology is AT THIS MOMENT. Computes, stores nothing.

        ``calculate_chronology`` is the other thing: it walks the graph once and
        writes ``CALCUL_START_T`` / ``CALCUL_END_T`` onto the nodes. Until
        MICRO-cronologia (29 Sep 2026) those attributes were lifted into
        ``em.json`` by the exporter — measured on Yavneh Area M4, 482 start
        values and 381 end values landed in the document — so a value computed
        there stopped being a consequence of the graph and travelled as if
        someone had asserted it. The exporter now leaves them out; the date's
        provenance is the relations the document already holds.
        :meth:`chronology` is the whole-graph form of this reader.

        This reader answers the same question without leaving a trace. Move a
        find to another locus, correct an epoch, delete a sherd, and the next
        call says something different, because it reads the graph rather than a
        stamp of what the graph used to say.

        Returns a dict:

        ``start`` / ``end``
            the effective bounds right now. ``start`` is the later of what the
            node declares (or inherits from its epochs) and what the objects
            inside it require.
        ``start_from``
            ``"node"`` or ``"swimlane"`` when the declared value stands,
            ``"contains"`` when the objects inside are what push it later.
        ``tpq`` / ``tpq_from``
            the containment terminus post quem on its own, and the name of the
            object that carries it — so a reader can say WHICH find dates the
            unit, which is the first thing an excavator asks.
        ``conflict``
            set when the node DECLARES a start earlier than the objects inside
            it allow. The declared value is returned unchanged: that case is
            intrusive material, or a find attributed to the wrong unit, or a
            date to revise, and none of the three is a library's to decide.
        """
        from .resolvers import resolve_with_source, get_rule
        from .resolvers.builtin_rules import containment_tpq

        start, start_from = resolve_with_source(
            self, node, get_rule("absolute_time_start"))
        end, _ = resolve_with_source(self, node, get_rule("absolute_time_end"))
        found = containment_tpq(self, node)

        out = {"start": start, "start_from": start_from if start is not None else None,
               "end": end, "tpq": None, "tpq_from": None, "conflict": None}
        if found is None:
            return out

        tpq, witness = found
        out["tpq"] = tpq
        out["tpq_from"] = getattr(witness, "name", witness.node_id)

        if start is None:
            out["start"], out["start_from"] = tpq, "contains"
        elif tpq > start:
            if start_from == "node":
                out["conflict"] = (
                    f"declared start {start}, but it contains "
                    f"'{out['tpq_from']}' which starts at {tpq}")
            else:
                out["start"], out["start_from"] = tpq, "contains"
        return out

    CONTAINMENT_EDGE = "is_part_of"
    FUNCTIONAL_UNIT_EDGE = "is_in_functional_unit"
    RM_GROUP_EDGE = "is_in_representation_model_group"

    def _edges_by(self, node_id, edge_type, incoming):
        """The `edge_type` edges where `node_id` is the target (incoming) or the
        source (outgoing). Uses the composite index when it is warm."""
        if not self._indices_dirty and self._indices is not None:
            index = (self._indices.edges_by_target_type if incoming
                     else self._indices.edges_by_source_type)
            return list(index.get((node_id, edge_type), []))
        return [e for e in self.edges if e.edge_type == edge_type
                and (e.edge_target if incoming else e.edge_source) == node_id]

    def get_contained_nodes(self, container_id, node_type=None):
        """The members of `container_id` — the nodes pointing at it with
        `is_part_of`. Optionally filtered by `node_type`. Works the same for a
        stratigraphic container (DP-36) and a Functional Unit (DP-72)."""
        out = []
        for edge in self._edges_by(container_id, self.CONTAINMENT_EDGE, incoming=True):
            node = self.find_node_by_id(edge.edge_source)
            if node is not None and (node_type is None or node.node_type == node_type):
                out.append(node)
        return out

    def get_containers_of(self, node_id, node_type=None):
        """The container(s) `node_id` is `is_part_of`. Multi-membership is legal
        (a US inside a container AND part of a Functional Unit), hence a list;
        pass `node_type` to keep only one kind of container."""
        out = []
        for edge in self._edges_by(node_id, self.CONTAINMENT_EDGE, incoming=False):
            node = self.find_node_by_id(edge.edge_target)
            if node is not None and (node_type is None or node.node_type == node_type):
                out.append(node)
        return out

    def is_container(self, node_id):
        """True if anything is `is_part_of` this node — the manual's discriminant."""
        return bool(self._edges_by(node_id, self.CONTAINMENT_EDGE, incoming=True))

    def get_functional_units(self):
        """Every FunctionalUnitNodeGroup in the graph (DP-72)."""
        from .nodes.group_node import FunctionalUnitNodeGroup
        return self.get_nodes_by_type(FunctionalUnitNodeGroup.node_type)

    def get_functional_unit_members(self, fu_id, node_type=None):
        """The members of a Functional Unit — the nodes tagged into it with
        `is_in_functional_unit`. Optionally filtered by `node_type`."""
        out = []
        for edge in self._edges_by(fu_id, self.FUNCTIONAL_UNIT_EDGE, incoming=True):
            node = self.find_node_by_id(edge.edge_source)
            if node is not None and (node_type is None or node.node_type == node_type):
                out.append(node)
        return out

    def get_functional_units_of(self, node_id):
        """The Functional Unit(s) a node belongs to. Membership is a TAG: m:n and
        additive, so a unit may serve several components at once."""
        out = []
        for edge in self._edges_by(node_id, self.FUNCTIONAL_UNIT_EDGE, incoming=False):
            node = self.find_node_by_id(edge.edge_target)
            if node is not None:
                out.append(node)
        return out

    # ── RM containers (EM16-RMNG) ────────────────────────────────────────
    #
    # Mirrors the Functional-Unit accessors above. Membership is m:n (E.D.,
    # 23 Oct 2026; 1:1 until then): a model may be in several containers, so
    # the question "which groups is this model in?" is answered by a list
    # (`get_representation_model_groups_of`); the singular accessor stays for
    # the callers that want one and returns the first.

    def get_representation_model_groups(self):
        """Every RepresentationModelNodeGroup in the graph (EM16-RMNG)."""
        from .nodes.group_node import RepresentationModelNodeGroup
        return self.get_nodes_by_type(RepresentationModelNodeGroup.node_type)

    def get_representation_model_group_members(self, group_id, node_type=None):
        """The models tagged into this container with
        `is_in_representation_model_group`. Optionally filtered by node_type."""
        out = []
        for edge in self._edges_by(group_id, self.RM_GROUP_EDGE, incoming=True):
            node = self.find_node_by_id(edge.edge_source)
            if node is not None and (node_type is None or node.node_type == node_type):
                out.append(node)
        return out

    def get_representation_model_groups_of(self, node_id):
        """Every container a model belongs to, in graph order (m:n since
        E.D.'s decision of 23 Oct 2026)."""
        out = []
        for edge in self._edges_by(node_id, self.RM_GROUP_EDGE, incoming=False):
            node = self.find_node_by_id(edge.edge_target)
            if node is not None and node not in out:
                out.append(node)
        return out

    def get_representation_model_group_of(self, node_id):
        """The FIRST container a model belongs to, or None. A model may be in
        several (:meth:`get_representation_model_groups_of`)."""
        groups = self.get_representation_model_groups_of(node_id)
        return groups[0] if groups else None

    def get_functional_unit_epochs(self, fu_id):
        """The epochs a Functional Unit spans — DERIVED from its members, since a
        Functional Unit has no formation event and no epoch of its own. Returns
        the EpochNodes reached by the members' `has_first_epoch` /
        `survive_in_epoch`, in graph order, deduplicated."""
        seen, out = set(), []
        for member in self.get_functional_unit_members(fu_id):
            for edge_type in ("has_first_epoch", "survive_in_epoch"):
                for edge in self._edges_by(member.node_id, edge_type, incoming=False):
                    if edge.edge_target in seen:
                        continue
                    epoch = self.find_node_by_id(edge.edge_target)
                    if epoch is not None:
                        seen.add(edge.edge_target)
                        out.append(epoch)
        return out

    def get_connected_nodes_by_edge_type(self, node_id, edge_type):
        """
        Ottiene tutti i nodi connessi a un nodo specifico tramite un tipo di edge.

        Args:
            node_id (str): ID del nodo di partenza
            edge_type (str): Tipo di edge da filtrare

        Returns:
            list: Lista di nodi connessi attraverso il tipo di edge specificato

        ✅ OPTIMIZATION: O(1) lookup using composite index instead of O(E) iteration
        """
        connected_nodes = []
        for edge in self._edges_touching(node_id, edge_type):
            if edge.edge_source == node_id:
                target_node = self.find_node_by_id(edge.edge_target)
                if target_node:
                    connected_nodes.append(target_node)
            else:
                source_node = self.find_node_by_id(edge.edge_source)
                if source_node:
                    connected_nodes.append(source_node)
        return connected_nodes

    def _edges_touching(self, node_id, edge_type):
        """The `edge_type` edges with `node_id` at either end, each once, in
        the order of `self.edges` — what a scan of the whole list gives, read
        from the composite indices (rebuilt first if stale).

        Until 2026-10-07 `get_connected_nodes_by_edge_type` answered in two
        orders: the scan's when the index was stale, all outgoing then all
        incoming (and a self-loop twice) when it was clean. The scan's is the
        one kept: it is what imports and exports, which write while they
        read, have always seen.
        """
        ix = self.indices
        outgoing = ix.edges_by_source_type.get((node_id, edge_type), [])
        incoming = ix.edges_by_target_type.get((node_id, edge_type), [])
        if not incoming:
            return list(outgoing)
        if not outgoing:
            return list(incoming)
        seq = ix.edge_seq
        both = {id(e): e for e in outgoing}
        both.update((id(e), e) for e in incoming)
        return sorted(both.values(), key=lambda e: seq[id(e)])

    def get_property_nodes_for_node(self, node_id):
        """
        Ottiene tutti i nodi proprietà connessi a un nodo specifico.
        
        Args:
            node_id (str): ID del nodo di partenza
            
        Returns:
            list: Lista di nodi proprietà connessi
        """
        #return [node for node in self.get_connected_nodes_by_edge_type(node_id, "has_property") 
        #        if node.node_type == "property"]

        return [node for node in self.get_connected_nodes_by_edge_type(node_id, "has_property") 
                if node.node_type == "property"]


    def get_combiner_nodes_for_property(self, property_node_id):
        """
        Ottiene tutti i nodi combiner connessi a un nodo proprietà.

        Args:
            property_node_id (str): ID del nodo proprietà

        Returns:
            list: Lista di nodi combiner connessi

        ✅ OPTIMIZATION: O(1) lookup using source index instead of O(E) iteration
        """
        combiners = []
        # the edges by source are in the order of `self.edges`: the same
        # answer the linear scan gave, which a stale index used to fall to
        for edge in self.indices.edges_by_source.get(property_node_id, []):
            target_node = self.find_node_by_id(edge.edge_target)
            if target_node and target_node.node_type == "combiner":
                combiners.append(target_node)
        return combiners

    def get_extractor_nodes_for_node(self, node_id):
        """
        Ottiene tutti i nodi extractor connessi a un nodo (proprietà o combiner).
        
        Args:
            node_id (str): ID del nodo di partenza
            
        Returns:
            list: Lista di nodi extractor connessi
        """
        extractors = []
        node = self.find_node_by_id(node_id)
        # print(f"\nCercando estrattori per nodo: {node_id} (tipo: {node.node_type if node else 'sconosciuto'})")
        
        # Lista di edge types da considerare
        edge_types = ["has_data_provenance", "extracted_from", "combines", "generic_connection"]
        
        # The edges by target and by source, in the order of `self.edges`:
        # the three scans of the whole list this used to make were most of a
        # GraphML export's time (#27).
        incoming = self.indices.edges_by_target.get(node_id, [])
        outgoing = self.indices.edges_by_source.get(node_id, [])

        # Check per estrattori che sono source delle relazioni (estrattore -> nodo)
        # (until 2026-10-07 this compared `edge.edge_source` with the edge
        # types, so it never found anything)
        for edge in incoming:
            if edge.edge_type in edge_types:
                source_node = self.find_node_by_id(edge.edge_source)
                if source_node and source_node.node_type == "extractor":
                    extractors.append(source_node)
                    # print(f"  Trovato estrattore (source): {source_node.name} (edge: {edge.edge_type})")
        
        # Check per estrattori che sono target delle relazioni (nodo -> estrattore)
        for edge in outgoing:
            if edge.edge_type in edge_types:
                target_node = self.find_node_by_id(edge.edge_target)
                if target_node and target_node.node_type == "extractor":
                    extractors.append(target_node)
                    # print(f"  Trovato estrattore (target): {target_node.name} (edge: {edge.edge_type})")
        
        # Verifica le relazioni inverse (estrattore è source e questo nodo è target)
        for edge in incoming:
            source_node = self.find_node_by_id(edge.edge_source)
            if source_node and source_node.node_type == "extractor":
                extractors.append(source_node)
                # print(f"  Trovato estrattore (rel inverse): {source_node.name} (edge: {edge.edge_type})")
        
        # Nel caso specifico dei combiner, verifica anche relazioni di tipo "combines"
        node = self.find_node_by_id(node_id)
        if node and node.node_type == "combiner":
            # Se questo è un combiner, cerca estrattori che ha combinato
            # print(f"  Verifico relazioni speciali per combiner: {node.name}")
            
            # Verifica attributo sources se il nodo è un combiner
            if hasattr(node, 'sources'):
                for source_id in node.sources:
                    source_node = self.find_node_by_id(source_id)
                    if source_node and source_node.node_type == "extractor":
                        extractors.append(source_node)
                        # print(f"  Trovato estrattore da sources: {source_node.name}")
        
        # Rimuovi duplicati
        unique_extractors = []
        seen = set()
        for extractor in extractors:
            if extractor.node_id not in seen:
                seen.add(extractor.node_id)
                unique_extractors.append(extractor)
        
        # print(f"  Totale estrattori trovati: {len(unique_extractors)}")
        return unique_extractors
    
    def get_document_nodes_for_extractor(self, extractor_node_id):
        """
        Ottiene tutti i nodi documento connessi a un nodo extractor.
        
        Args:
            extractor_node_id (str): ID del nodo extractor
            
        Returns:
            list: Lista di nodi documento connessi
        """
        documents = []
        
        extractor = self.find_node_by_id(extractor_node_id)
        # print(f"Cercando documenti per estrattore: {extractor_node_id} (tipo: {extractor.node_type if extractor else 'sconosciuto'})")
        # print(f"Numero totale di edges: {len(self.edges)}")
        
        # Verifica tutti i tipi di edge possibili
        edge_types = ["extracted_from", "has_data_provenance", "generic_connection"]
        
        # Cerca relazioni (estrattore -> documento)
        for edge in self.indices.edges_by_source.get(extractor_node_id, []):
            if edge.edge_type in edge_types:
                target_node = self.find_node_by_id(edge.edge_target)
                if target_node and target_node.node_type == "document":
                    documents.append(target_node)
                    # print(f"  Trovato documento (target): {target_node.name} (edge: {edge.edge_type})")
        
        # Cerca relazioni (documento -> estrattore)
        for edge in self.indices.edges_by_target.get(extractor_node_id, []):
            if edge.edge_type in edge_types:
                source_node = self.find_node_by_id(edge.edge_source)
                if source_node and source_node.node_type == "document":
                    documents.append(source_node)
                    # print(f"  Trovato documento (source): {source_node.name} (edge: {edge.edge_type})")
        
        # Rimuovi duplicati
        unique_documents = []
        seen = set()
        for doc in documents:
            if doc.node_id not in seen:
                seen.add(doc.node_id)
                unique_documents.append(doc)
        
        # print(f"  Totale documenti trovati: {len(unique_documents)}")
        return unique_documents

    def get_paradata_chain(self, strat_node_id):
        """
        Ottiene la catena completa di paradata per un nodo stratigrafico.
        
        Args:
            strat_node_id (str): ID del nodo stratigrafico
            
        Returns:
            dict: Dizionario con le catene di paradata strutturate
        """
        result = {
            "properties": [],
            "combiners": [],
            "extractors": [],
            "documents": []
        }
        
        # Ottieni le proprietà
        properties = self.get_property_nodes_for_node(strat_node_id)
        result["properties"] = properties
        
        # Per ogni proprietà, ottieni combiners ed extractors
        for prop in properties:
            combiners = self.get_combiner_nodes_for_property(prop.node_id)
            extractors = self.get_extractor_nodes_for_node(prop.node_id)
            
            result["combiners"].extend(combiners)
            result["extractors"].extend(extractors)
            
            # Per ogni combiner, ottieni extractors
            for combiner in combiners:
                comb_extractors = self.get_extractor_nodes_for_node(combiner.node_id)
                result["extractors"].extend(comb_extractors)
            
            # Per ogni extractor, ottieni documents
            for extractor in extractors + [ext for comb in combiners for ext in self.get_extractor_nodes_for_node(comb.node_id)]:
                documents = self.get_document_nodes_for_extractor(extractor.node_id)
                result["documents"].extend(documents)
        
        # Rimuovi duplicati (preservando l'ordine)
        for key in result:
            seen = set()
            result[key] = [x for x in result[key] if not (x.node_id in seen or seen.add(x.node_id))]
        
        return result

    def refine_edge_types(self, verbose=False):
        """
        Refines placeholder edge types to more specific semantic types
        based on the types of connected nodes.

        This method applies the same logic as the GraphML importer's enhance_edge_type()
        to edges that are already in memory, transforming placeholders into
        semantic edge types according to the s3Dgraphy datamodel.

        Refines both:
        - 'has_data_provenance' (placeholder for GraphML 'dashed' edges)
        - 'generic_connection' (placeholder for runtime-created edges)

        Args:
            verbose (bool): If True, prints details about refined edges

        Returns:
            int: Number of edges that were refined
        """
        from .nodes.document_node import DocumentNode
        from .nodes.extractor_node import ExtractorNode
        from .nodes.combiner_node import CombinerNode
        from .nodes.paradata_node import ParadataNode

        # Stratigraphic node types
        stratigraphic_types = ['US', 'USVs', 'USVn', 'VSF', 'SF', 'USD', 'serSU',
                              'serUSVn', 'serUSVs', 'serVSF', 'COMP', 'serCOMP', 'COMPD', 'serCOMPD',
                              'TSU', 'UL', 'SE', 'BR', 'unknown']

        refined_count = 0

        for edge in self.edges:
            # Only process placeholder edge types
            if edge.edge_type not in ("has_data_provenance", "generic_connection"):
                continue

            # Find source and target nodes
            source_node = self.find_node_by_id(edge.edge_source)
            target_node = self.find_node_by_id(edge.edge_target)

            if not source_node or not target_node:
                continue

            source_type = source_node.node_type if hasattr(source_node, 'node_type') else ""
            target_type = target_node.node_type if hasattr(target_node, 'node_type') else ""

            original_type = edge.edge_type
            new_type = None

            # Refinement rules (same as import_graphml.py enhance_edge_type)

            if edge.edge_type == "has_data_provenance":
                # StratigraphicNode -> PropertyNode
                if source_type in stratigraphic_types and target_type == "property":
                    new_type = "has_property"
                # StratigraphicNode -> ParadataNodeGroup
                elif source_type in stratigraphic_types and target_type == "ParadataNodeGroup":
                    new_type = "has_paradata_nodegroup"
                # ExtractorNode -> DocumentNode
                elif isinstance(source_node, ExtractorNode) and isinstance(target_node, DocumentNode):
                    new_type = "extracted_from"
                # CombinerNode -> ExtractorNode
                elif isinstance(source_node, CombinerNode) and isinstance(target_node, ExtractorNode):
                    new_type = "combines"
                # ✅ StratigraphicNode -> DocumentNode = has_documentation
                elif source_type in stratigraphic_types and isinstance(target_node, DocumentNode):
                    new_type = "has_documentation"
                # ✅ DocumentNode -> StratigraphicNode = is_documentation_of
                elif isinstance(source_node, DocumentNode) and target_type in stratigraphic_types:
                    new_type = "is_documentation_of"

            elif edge.edge_type == "generic_connection":
                # ✅ StratigraphicNode -> DocumentNode = has_documentation
                if source_type in stratigraphic_types and isinstance(target_node, DocumentNode):
                    new_type = "has_documentation"
                # ✅ DocumentNode -> StratigraphicNode = is_documentation_of (reverse)
                elif isinstance(source_node, DocumentNode) and target_type in stratigraphic_types:
                    new_type = "is_documentation_of"
                # ParadataNode (and subclasses) -> ParadataNodeGroup
                elif isinstance(source_node, (DocumentNode, ExtractorNode, CombinerNode, ParadataNode)) and target_type == "ParadataNodeGroup":
                    new_type = "is_in_paradata_nodegroup"
                # ParadataNodeGroup -> ActivityNodeGroup
                elif source_type == "ParadataNodeGroup" and target_type == "ActivityNodeGroup":
                    new_type = "has_paradata_nodegroup"

            # Apply refinement if a rule matched
            if new_type:
                edge.edge_type = new_type
                edge.attributes.pop(REQUESTED_EDGE_TYPE, None)
                # the edge is indexed under its old type
                self._indices_dirty = True
                refined_count += 1
                if verbose:
                    print(f"✅ Refined edge {edge.edge_id}: {original_type} -> {new_type} ({source_type} -> {target_type})")

        if verbose and refined_count > 0:
            print(f"\n🔄 Total edges refined: {refined_count}")
        elif verbose:
            print("ℹ️  No placeholder edges found to refine")

        return refined_count

    # Legacy alias for backwards compatibility
    def refine_generic_connections(self, verbose=False):
        """Deprecated: Use refine_edge_types() instead."""
        return self.refine_edge_types(verbose=verbose)


'''
Esempio di utilizzo:
graph = get_graph()  # Ottieni il grafo caricato
graph.calculate_chronology()  # Calcola la cronologia

# Filtra i nodi in un intervallo di tempo specifico
filtered_nodes = graph.filter_nodes_by_time_range(50, 100)
for node in filtered_nodes:
    pass
    # print(f"Node {node.node_id}: Start = {node.attributes.get('CALCUL_START_T')}, End = {node.attributes.get('CALCUL_END_T')}")
'''
