"""
Mapping registry system for s3dgraphy.
Allows applications to register custom mapping directories.
"""

import os
import json
import warnings
from importlib.resources import files
from typing import Dict, List, Optional, Any

class MappingRegistry:
    """Registry for managing mapping file directories and search paths."""
    
    def __init__(self):
        self._mapping_directories = {
            'pyarchinit': [],
            'emdb': [],
            'generic': [],
            # AUX-COMPLETE (2026-08-06, DP-61): source_list — a bibliographic list
            # of sources mapped into DocumentNodes (the Documents sheet of em_data).
            'source_list': [],
            # MICRO-PT16 (E.D., 8 Dec 2026): spot heights read from a table
            # (importer/spot_heights.py). No built-in mapping: the mappings of a
            # community (its categories, its epochs) travel in its PACKAGE —
            # the `mappings` of a profile (em-profiles, e.g. «quote») — and are
            # found where the package is installed (`profile_mapping_dirs`).
            'spot_heights': []
        }
        self._initialize_builtin_paths()
    
    def _initialize_builtin_paths(self):
        """Initialize built-in mapping paths.

        Resolves the package mappings directory via importlib.resources so that
        it works reliably when s3dgraphy is installed from a wheel (including
        on Windows, where __file__ + "../" construction can fail).

        Blender extensions always extract wheels to the filesystem, so the
        Traversable returned by files() maps to a real directory and str()
        yields a usable path for downstream os.path.exists / os.path.join calls.
        """
        try:
            base_path = str(files("s3dgraphy.mappings"))
        except (ModuleNotFoundError, FileNotFoundError) as e:
            print(f"[s3dgraphy] Warning: could not resolve mappings package via importlib.resources ({e}); falling back to __file__.")
            base_path = os.path.dirname(__file__)

        # Built-in paths (questi hanno priorità bassa)
        self._mapping_directories['pyarchinit'].append(
            os.path.join(base_path, 'pyarchinit')
        )
        self._mapping_directories['emdb'].append(
            os.path.join(base_path, 'emdb')
        )
        self._mapping_directories['generic'].append(
            os.path.join(base_path, 'generic')
        )
        self._mapping_directories['source_list'].append(
            os.path.join(base_path, 'source_list')
        )
        self._builtin = {d for dirs in self._mapping_directories.values() for d in dirs}

    def add_mapping_directory(self, mapping_type: str, directory: str, priority: str = 'high'):
        """
        Add a custom mapping directory.
        
        Args:
            mapping_type: Type of mapping ('pyarchinit', 'emdb', 'generic')
            directory: Path to the directory containing mapping files
            priority: 'high' = search first, 'low' = search after built-in
        """
        if mapping_type not in self._mapping_directories:
            self._mapping_directories[mapping_type] = []
        
        if not os.path.exists(directory):
            raise ValueError(f"Mapping directory does not exist: {directory}")
        
        if priority == 'high':
            # Insert at beginning (search first)
            self._mapping_directories[mapping_type].insert(0, directory)
        else:
            # Append at end (search last)
            self._mapping_directories[mapping_type].append(directory)
    
    def get_mapping_directories(self, mapping_type: str) -> List[str]:
        """The directories of a mapping type in search order: the ones an
        application registered (``priority="high"``), the INSTALLED packages'
        ``mappings`` of that type (MICRO-PT16 for ``spot_heights``; MICRO-PT67:
        of any type a package declares), the built-in ones, the ``low`` ones.

        MICRO-PYA1 (E.D., 29 Dec 2026): the packages come BEFORE the built-in
        directory — the mapping of a data provider lives in its package, and
        what stays here at the old path is a generated copy
        (:mod:`s3dgraphy.tools.transition_mappings`)."""
        dirs = list(self._mapping_directories.get(mapping_type, []))
        at = next((i for i, d in enumerate(dirs) if d in self._builtin), len(dirs))
        packages = [d for d in profile_mapping_dirs(mapping_type) if d not in dirs]
        return dirs[:at] + packages + dirs[at:]

    def add_profile_mappings(self, profile_folder: str, priority: str = 'high') -> List[str]:
        """Register the mappings a community package carries (MICRO-PT16):
        the files its ``profile.json`` names in ``mappings`` (or its folder
        ``mappings/``), filed under the type each declares (``kind``, default
        ``spot_heights``). Returns the directories added."""
        added = []
        for kind, d in _profile_mapping_folders(profile_folder):
            if d not in self._mapping_directories.get(kind, []):
                self.add_mapping_directory(kind, d, priority)
                added.append(d)
        return added
    
    def find_mapping_file(self, mapping_name: str, mapping_type: str) -> Optional[str]:
        """
        Find a mapping file by name and type.
        
        Args:
            mapping_name: Name of the mapping file (with or without .json)
            mapping_type: Type of mapping
            
        Returns:
            Full path to the mapping file, or None if not found
        """
        if not mapping_name.endswith('.json'):
            mapping_name = f"{mapping_name}.json"
        
        directories = self.get_mapping_directories(mapping_type)
        
        for directory in directories:
            file_path = os.path.join(directory, mapping_name)
            if os.path.exists(file_path):
                return file_path
        
        return None
    
    def load_mapping(self, mapping_name: str, mapping_type: str) -> Optional[Dict[str, Any]]:
        """
        Load a mapping file by name and type.
        
        Args:
            mapping_name: Name of the mapping file
            mapping_type: Type of mapping
            
        Returns:
            Mapping data as dictionary, or None if not found
        """
        file_path = self.find_mapping_file(mapping_name, mapping_type)
        
        if not file_path:
            return None
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            made = data.get("_generated_from") if isinstance(data, dict) else None
            if isinstance(made, dict):
                warnings.warn(
                    f"{mapping_name}: read from the transition copy inside s3dgraphy; "
                    f"install the community package «{made.get('package')}» "
                    f"(python -m s3dgraphy.extensions install)", DeprecationWarning,
                    stacklevel=2)
            return data
        except (json.JSONDecodeError, IOError) as e:
            # print(f"Error loading mapping {mapping_name}: {str(e)}")
            return None
    
    def list_available_mappings(self, mapping_type: str) -> List[tuple]:
        """
        List all available mappings for a type.
        
        Returns:
            List of tuples: (file_id, display_name, description)
        """
        mappings = []
        seen_files = set()  # Evita duplicati
        
        directories = self.get_mapping_directories(mapping_type)
        
        for directory in directories:
            if not os.path.exists(directory):
                continue
                
            try:
                for file in os.listdir(directory):
                    if file.endswith('.json') and file not in seen_files:
                        seen_files.add(file)
                        
                        file_path = os.path.join(directory, file)
                        file_id = os.path.splitext(file)[0]
                        
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                data = json.load(f)
                                display_name = data.get("name", file_id)
                                description = data.get("description", "")
                                mappings.append((file_id, display_name, description))
                        except Exception as e:
                            # print(f"Error reading mapping {file}: {str(e)}")
                            # Fallback: usa il nome del file
                            mappings.append((file_id, file_id, ""))
                            
            except OSError as e:
                # print(f"Error scanning directory {directory}: {str(e)}")
                continue
        
        return mappings

def _profile_mapping_folders(profile_folder: str) -> List[tuple]:
    """``[(kind, directory)]`` of the mappings a package folder carries: the
    folders of the files ``profile.json`` names in ``mappings`` (``[{id, path,
    kind?}]``), else ``mappings/`` when it exists."""
    base = profile_folder
    for sub in ("", "data"):
        cand = os.path.join(profile_folder, sub, "profile.json") if sub else os.path.join(profile_folder, "profile.json")
        if os.path.isfile(cand):
            base = os.path.dirname(cand)
            break
    out: List[tuple] = []
    try:
        with open(os.path.join(base, "profile.json"), encoding="utf-8") as fh:
            prof = json.load(fh)
    except (OSError, ValueError):
        prof = {}
    for m in prof.get("mappings") or []:
        if not isinstance(m, dict) or not m.get("path"):
            continue
        d = os.path.dirname(os.path.join(base, str(m["path"])))
        item = (str(m.get("kind") or "spot_heights"), d)
        if os.path.isdir(d) and item not in out:
            out.append(item)
    if not out and os.path.isdir(os.path.join(base, "mappings")):
        out.append(("spot_heights", os.path.join(base, "mappings")))
    return out


def profile_mapping_dirs(kind: Optional[str] = None) -> List[str]:
    """The ``mappings`` folders of the community packages INSTALLED on this
    machine (``~/.s3dgraphy/profiles``): their mappings are offered by the
    registry like the built-in ones — only those of ``kind`` when it is given
    (a package's ``mappings[].kind``, default ``spot_heights``). Empty when
    none is installed."""
    try:
        from ..profiles.store import installed, profiles_dir
        rows = installed(all_versions=False)
        base = profiles_dir()
    except Exception:  # noqa: BLE001 — no store, no packages
        return []
    out: List[str] = []
    for r in rows:
        for k, d in _profile_mapping_folders(str(base / str(r.get("path") or ""))):
            if (kind is None or k == kind) and d not in out:
                out.append(d)
    return out


# Global instance
mapping_registry = MappingRegistry()