# s3Dgraphy/multigraph/multigraph.py

import os
from ..graph import Graph
from ..importer.import_graphml import GraphMLImporter
import xml.etree.ElementTree as ET

class MultiGraphManager:
    def __init__(self):
        self.graphs = {}

    def load_graph(self, filepath, graph_id=None, overwrite=False):
        """
        Carica un grafo da un file GraphML.
        
        Args:
            filepath (str): Percorso del file GraphML
            graph_id (str, optional): ID da assegnare al grafo. Se None, verrà estratto dal file.
            overwrite (bool): Se sovrascrivere un grafo esistente con lo stesso ID
        
        Returns:
            str: L'ID del grafo caricato
        """
        # print(f"Loading graph: {filepath}, graph_id: {graph_id}, overwrite: {overwrite}")
        
        # ID temporaneo basato sul file se non specificato
        original_id = graph_id if graph_id else os.path.splitext(os.path.basename(filepath))[0]
        
        # Crea un grafo temporaneo con ID originale
        graph = Graph(graph_id=original_id)
        
        # Carica il grafo con il parser
        importer = GraphMLImporter(filepath, graph)
        graph = importer.parse()
        
        # Controlla se l'ID è cambiato durante il parsing
        final_id = graph.graph_id
        
        # IMPORTANTE: Aggiungi il grafo sia con l'ID originale che con quello nuovo
        # Questo crea una "mappa di alias" senza duplicare i grafi
        if final_id != original_id:
            # print(f"INFO: Graph ID changed during parsing: {original_id} -> {final_id}")
            
            # Aggiungi il grafo con l'ID finale
            self.graphs[final_id] = graph
            
            # Mantieni anche un riferimento con l'ID originale se necessario per retrocompatibilità
            if overwrite or original_id not in self.graphs:
                self.graphs[original_id] = graph
        else:
            # Se l'ID non è cambiato, aggiungi normalmente
            self.graphs[original_id] = graph
        
        # Restituisci l'ID finale
        return final_id

    def get_graph(self, graph_id=None):
        """
        Ottiene un grafo dal MultiGraphManager.
        
        Args:
            graph_id (str, optional): ID del grafo da recuperare.
                Se None e c'è un solo grafo, restituisce quel grafo.
                Se None e ci sono più grafi, restituisce None invece di generare errore.
        
        Returns:
            Graph: L'istanza del grafo richiesto, o None se non trovato.
        """
        if graph_id is None:
            if len(self.graphs) == 1:
                return next(iter(self.graphs.values()))
            else:
                # Invece di lanciare un errore, restituisci None o un valore di default
                # print("Attenzione: Più grafi caricati, specificare un 'graph_id'.")
                return None  # Opzione 1: Restituisci None
                # return list(self.graphs.values())[0]  # Opzione 2: Restituisci il primo grafo
        
        return self.graphs.get(graph_id)

    def get_all_graph_ids(self):
        return list(self.graphs.keys())

    def remove_graph(self, graph_id):
        if graph_id in self.graphs:
            del self.graphs[graph_id]
            # print(f"Graph '{graph_id}' removed successfully.")

    def update_graph_metadata(self, current_graph_id, new_graph_id=None, new_name=None):
        """
        Update the ID and/or name of a graph within the MultiGraphManager.

        Args:
            current_graph_id (str): The current ID of the graph to be updated.
            new_graph_id (str, optional): The new ID for the graph. Defaults to None.
            new_name (str, optional): The new name for the graph. Defaults to None.

        Raises:
            ValueError: If the graph ID to update does not exist or if the new ID is already taken.
        """
        if current_graph_id not in self.graphs:
            raise ValueError(f"Graph with ID '{current_graph_id}' does not exist.")

        graph = self.graphs[current_graph_id]

        # Update graph ID if specified and unique
        if new_graph_id and new_graph_id != current_graph_id:
            if new_graph_id in self.graphs:
                raise ValueError(f"Graph with ID '{new_graph_id}' already exists.")
            # Remove old entry and add new entry with updated ID
            self.graphs[new_graph_id] = self.graphs.pop(current_graph_id)
            graph.graph_id = new_graph_id
            # print(f"Graph ID updated from '{current_graph_id}' to '{new_graph_id}'.")

        # Update graph name if specified
        if new_name is not None:
            from ..graph_names import set_graph_name
            set_graph_name(graph, new_name)
            # print(f"Graph '{new_graph_id or current_graph_id}' name updated to '{new_name}'.")

    # ── the em.json CONTAINER (2026-08-13) ─────────────────────────────────
    #
    # `load_graph` above reads ONE GraphML file. This reads a PROJECT: an
    # em.json container with 1..N graphs plus its shelf. The two coexist because
    # they answer different questions — "open this file" and "open this project"
    # — and the manager is where a project's graphs are supposed to live.

    def load_container(self, filepath, *, replace=False):
        """Load an em.json container (or a legacy single-graph file) into this
        manager. Returns ``(container, warnings)``.

        `replace=False` ADDS the container's graphs to whatever is already
        loaded, which is the offline "integrate later" gesture; `replace=True`
        is "open this project" and clears first. The default is the additive
        one because losing what is already open is the more expensive mistake.
        """
        from ..container import load_container_file
        container, warnings = load_container_file(filepath)
        if replace:
            self.graphs = {}
        for graph_id, graph in container.graphs.items():
            self.graphs[graph_id] = graph
        if container.shelf is not None:
            self.graphs[container.shelf.graph_id] = container.shelf
        from ..container import apart_from_graphs
        self.apart = apart_from_graphs(container, None if replace else
                                       getattr(self, "apart", None))
        self.container = container
        return container, warnings

    def save_container(self, filepath, *, active_graph_id=None):
        """Write EVERY loaded graph into ONE container file. Returns the path.

        The shelf is recognised by its marker rather than by its id, so a
        project keeps its shelf as a member instead of it becoming an extra
        study graph on the next open.
        """
        import dataclasses
        from ..container import (Container, apart_from_graphs, is_shelf_member,
                                 save_container_file)
        graphs, shelf = {}, None
        for graph_id, graph in self.graphs.items():
            if is_shelf_member(graph):
                shelf = graph
            else:
                graphs[graph_id] = graph
        loaded = getattr(self, "container", None)
        # MICRO-EXT1 · everything of the file that is not a graph goes back into
        # it: the header, the documentation, the periodizations, the layouts,
        # the version, the colour schemes, the vocabularies, the packages — and
        # what nobody here knows. Until today only the last three did.
        apart = getattr(self, "apart", None)
        if apart is None:
            apart = apart_from_graphs(loaded) if loaded is not None else Container()
        container = dataclasses.replace(
            apart, graphs=graphs, shelf=shelf,
            active_graph_id=active_graph_id or getattr(loaded, "active_graph_id", None))
        return save_container_file(container, filepath)


multi_graph_manager = MultiGraphManager()

def load_graph_from_file(filepath, graph_id=None, overwrite=False):
    # print(f"Loading graph: {filepath}, graph_id: {graph_id}, overwrite: {overwrite}")
    return multi_graph_manager.load_graph(filepath, graph_id, overwrite)

def get_graph(graph_id=None):
    return multi_graph_manager.get_graph(graph_id)

def get_all_graph_ids():
    return multi_graph_manager.get_all_graph_ids()

def remove_graph(graph_id):
    multi_graph_manager.remove_graph(graph_id)

def load_container(filepath, replace=False):
    return multi_graph_manager.load_container(filepath, replace=replace)

def save_container(filepath, active_graph_id=None):
    return multi_graph_manager.save_container(filepath, active_graph_id=active_graph_id)
