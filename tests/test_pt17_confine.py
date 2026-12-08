"""THE BOUNDARY DEFENDS ITSELF (MICRO-PT17, E.D. 8 Dec 2026; guardrail in
``CLAUDE.md``): s3Dgraphy is the knowledge graph and the language of EM —
the datamodel, the connections, the glyphs and visual rules as declarations,
the pointers to vocabularies, the mappings, import/export, validation and
the operations on the graph. Numerical and geometric computation that is not
an operation on the graph — interpolation, DEM, contours, rasters, meshes,
spatial analysis — belongs to the PLUGIN a community profile declares
(``em-profiles``, SPEC §5.4) or to the tool that uses it.

What fails here:

* a module of ``src/s3dgraphy`` that imports (at the top, inside a function,
  or through ``importlib.import_module`` / ``__import__`` with a literal
  name) a library of numbers on arrays, of rasters or of meshes, unless it
  is in :data:`ALLOWED` with its reason;
* a module of s3Dgraphy that imports a profile's plugin (``quote``,
  ``quote_core``, ``geofisica``, ``geofisica_core``): the core never
  depends on a plugin;
* ``s3dgraphy.paleosurface`` defining again a name that moved to the plugin
  of the profile «quote» (:data:`s3dgraphy.paleosurface.MOVED`).

``pyproj`` (the CRS of a georeference: the grammar of «where») and
``pandas`` (tables read by the importers; its numpy is pandas's own, the
older guard ``test_fit_affine_no_numpy`` watches it) are not on the list.
"""
from __future__ import annotations

import ast
import pathlib

SRC = pathlib.Path(__file__).resolve().parents[1] / "src"
PKG = SRC / "s3dgraphy"

#: the libraries of NUMBERS ON GRIDS, RASTERS and MESHES (the roots of their names)
FORBIDDEN = {
    "numpy", "scipy", "numba",                                  # arrays and their algebra
    "rasterio", "osgeo", "gdal", "fiona", "xarray", "rioxarray",  # rasters and GIS drivers
    "shapely", "pygeos", "geopandas",                            # computational geometry
    "trimesh", "open3d", "pyvista", "vtk", "meshio", "pymeshlab", "laspy",  # meshes and clouds
    "skimage", "sklearn", "cv2", "PIL", "matplotlib",           # images, learning, plots
}

#: the plugins of the profiles: never imported by the core
PLUGINS = {"quote", "quote_core", "geofisica", "geofisica_core"}

#: the modules ALLOWED to ask one of those libraries, each with its reason.
#: An entry here is DEBT to be moved, said aloud — not a permission to grow.
ALLOWED = {
    # MICRO-PT10 «Ritaglia con…»: two areals of a pattern clipped by shapely
    # (lazy, behind the extra geo, MissingDependency without it). Geometric
    # computation that is not an operation on the graph: to move to the tool
    # (EMStudio) or a plugin in a MICRO of its own (report PT17, question).
    "s3dgraphy/pattern_representation.py": {"shapely"},
}


def _imports(tree: ast.AST):
    """(line, module name) of every import of a module: statements anywhere,
    and ``importlib.import_module("x")`` / ``__import__("x")`` with a literal."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield node.lineno, a.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.lineno, node.module
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if name in ("import_module", "__import__"):
                yield node.lineno, node.args[0].value


def _scan():
    for path in sorted(PKG.rglob("*.py")):
        rel = str(path.relative_to(SRC)).replace("\\", "/")
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for line, name in _imports(tree):
            yield rel, line, name, name.split(".")[0]


def test_no_library_of_grids_rasters_or_meshes_outside_the_allowed_modules():
    found = [f"{rel}:{line} imports {name}" for rel, line, name, root in _scan()
             if root in FORBIDDEN and root not in ALLOWED.get(rel, set())]
    assert not found, ("computation that belongs to a profile's plugin or to the tool (CLAUDE.md, "
                       "SPEC §5.4):\n" + "\n".join(found))


def test_the_allowed_list_is_not_stale():
    """Every allowance is still used: a debt paid leaves the list."""
    used = {(rel, root) for rel, _line, _name, root in _scan() if root in FORBIDDEN}
    stale = [f"{rel}: {lib}" for rel, libs in ALLOWED.items() for lib in libs if (rel, lib) not in used]
    assert not stale, "allowances nobody uses any more: " + ", ".join(stale)


def test_the_core_imports_no_plugin():
    found = [f"{rel}:{line} imports {name}" for rel, line, name, root in _scan() if root in PLUGINS]
    assert not found, "the core depends on a plugin: " + ", ".join(found)


def test_the_palaeosurface_is_grammar_only():
    from s3dgraphy import paleosurface as G
    src = (PKG / "paleosurface.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    defined = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | \
              {t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign))
               for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) if isinstance(t, ast.Name)}
    back = sorted(defined & set(G.MOVED))
    assert not back, f"names of the plugin «quote» written again in s3Dgraphy: {back}"
    # a moved name says where it went, and nothing delegates to the plugin
    for name, where in G.MOVED.items():
        try:
            getattr(G, name)
        except AttributeError as exc:
            assert where in str(exc) and "quote" in str(exc)
        else:  # pragma: no cover
            raise AssertionError(f"{name} answers from s3Dgraphy")
