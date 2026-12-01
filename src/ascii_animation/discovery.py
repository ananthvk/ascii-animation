"""Discover trusted scene packages and legacy Python scene files."""

import sys
from collections.abc import Callable
from functools import cache
from importlib import import_module
from importlib.machinery import ModuleSpec
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from typing import cast
from uuid import uuid4

from .runtime import Scene

ENTRYPOINT = "scene.py"


def discover(directory: Path) -> dict[str, Path]:
    """Index named scene folders and legacy files, preferring folders on collision."""
    if not directory.is_dir():
        return {}
    scenes = {}
    for child in sorted(directory.iterdir()):
        if child.name.startswith(("_", ".")):
            continue
        if child.is_dir() and (child / ENTRYPOINT).is_file():
            scenes[child.name] = child
        elif child.is_file() and child.suffix == ".py":
            scenes.setdefault(child.stem, child)
    return dict(sorted(scenes.items()))


def _load_file(name: str, path: Path, *, package: bool = False) -> ModuleType:
    """Register a Python file before executing decorators and relative imports."""
    locations = [str(path.parent)] if package else None
    spec = spec_from_file_location(name, path, submodule_search_locations=locations)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot import {path}")
    module = module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _load_package(name: str, directory: Path) -> ModuleType:
    """Create a private package namespace rooted at the selected scene directory."""
    initializer = directory / "__init__.py"
    if initializer.is_file():
        _load_file(name, initializer, package=True)
    else:
        spec = ModuleSpec(name, loader=None, is_package=True)
        spec.submodule_search_locations = [str(directory)]
        sys.modules[name] = module_from_spec(spec)
    return import_module(f"{name}.scene")


@cache
def _factory(entry: Path, packaged: bool) -> Callable[[], object]:
    """Import code once and keep the factory available for fresh instances."""
    name = f"_ascii_scene_{uuid4().hex}"
    try:
        module = (
            _load_package(name, entry.parent) if packaged else _load_file(name, entry)
        )
        factory = getattr(module, "create_scene", None)
        if not callable(factory):
            raise ValueError("Expected a zero-argument create_scene() function")
        return cast(Callable[[], object], factory)
    except BaseException:
        # A failed import can leave helper modules in the private namespace.
        for loaded in tuple(sys.modules):
            if loaded == name or loaded.startswith(f"{name}."):
                del sys.modules[loaded]
        raise


def load_scene(path: Path) -> Scene[object]:
    """Load a scene folder, its entry file, or a legacy single-file scene."""
    source = path.resolve()
    entry = source / ENTRYPOINT if source.is_dir() else source
    if not entry.is_file():
        raise ValueError(f"Scene entry point not found: {entry}")
    try:
        scene = _factory(entry, entry.name == ENTRYPOINT)()
        if not isinstance(scene, Scene):
            raise ValueError("create_scene() must return a Scene")
        object.__setattr__(scene, "_scene_directory", entry.parent)
        return cast(Scene[object], scene)
    except Exception as error:
        raise ValueError(f"Cannot load scene {entry}: {error}") from error
