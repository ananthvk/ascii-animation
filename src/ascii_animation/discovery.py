"""Discover trusted Python modules and load one scene at a time."""

import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import cast
from uuid import uuid4

from .runtime import Scene


def discover(directory: Path) -> dict[str, Path]:
    """Index public Python scene files by their filename stems."""
    return {
        path.stem: path
        for path in sorted(directory.glob("*.py"))
        if path.is_file() and not path.name.startswith("_")
    }


def load_scene(path: Path) -> Scene[object]:
    """Load a trusted scene factory without installing it as a package."""
    name = f"_ascii_scene_{uuid4().hex}"
    spec = spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot load scene file {path}")
    module = module_from_spec(spec)
    # Dataclass decorators and annotations may look up their module by name.
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
        factory = getattr(module, "create_scene", None)
        if not callable(factory):
            raise ValueError("Expected a create_scene() function")
        scene = factory()
        if not isinstance(scene, Scene):
            raise ValueError("create_scene() must return a Scene")
        return cast(Scene[object], scene)
    except Exception as error:
        raise ValueError(f"Cannot load {path}: {error}") from error
    finally:
        del sys.modules[name]
