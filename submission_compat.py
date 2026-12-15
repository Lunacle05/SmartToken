"""Resolve relocated assets and load unchanged trusted serialized model objects."""
from importlib import import_module
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def resolve_legacy_asset_path(value, *, root=ROOT):
    root = Path(root).resolve()
    text = str(value).replace('\\', '/')
    first, separator, tail = text.partition('/')
    mapped = {'ly': 'machine_learning', 'llc': 'deep_learning',
              'syh': 'optimization', 'yjr': 'model_evaluation'}.get(first, first)
    relative = mapped + (separator + tail if separator else '')
    candidate = Path(relative)
    if candidate.is_absolute():
        resolved = candidate.resolve()
    else:
        resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError('Model asset path must remain inside this submission')
    return resolved


def install_legacy_model_aliases():
    # Historical pickle module identities are part of immutable artifact bytes.
    # Aliases exist only in memory; the source lives under descriptive packages.
    mappings = [
        ('ly', 'machine_learning'),
        ('ly.src', 'machine_learning.src'),
        ('ly.src.task_decomposer', 'machine_learning.src.task_decomposer'),
        ('ly.src.task_decomposer.structural_features', 'machine_learning.src.task_decomposer.structural_features'),
        ('ly.src.task_decomposer.learned_decomposition', 'machine_learning.src.task_decomposer.learned_decomposition'),
        ('ml', 'deep_learning.planner'),
        ('ml.hybrid', 'deep_learning.planner.hybrid'),
        ('ml.hybrid.models', 'deep_learning.planner.hybrid.models'),
    ]
    for old, canonical in mappings:
        target = import_module(canonical)
        prior = sys.modules.get(old)
        if prior is not None and prior is not target:
            raise ImportError('Historical serialization alias already refers to another package: ' + old)
        sys.modules[old] = target


def load_trusted_joblib(*args, **kwargs):
    import joblib
    install_legacy_model_aliases()
    return joblib.load(*args, **kwargs)
