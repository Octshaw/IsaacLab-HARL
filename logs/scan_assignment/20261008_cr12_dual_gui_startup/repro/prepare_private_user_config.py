"""Prepare one fresh private Kit user config; never launch Kit or alter the source."""

from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import sys


_PREFIX = "/persistent/app/window/"
_FIELDS = ("width", "height", "maximized")
_AFTER = {"width": 1440, "height": 900, "maximized": False}
_MISSING = object()


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key; refusing ambiguous user config")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f"Nonstandard JSON numeric constant: {value}")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Nonfinite JSON floating point value")
    return number


def _parse(data):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_object,
                      parse_constant=_invalid_constant, parse_float=_finite_float)


def _window(tree):
    current = tree
    for name in ("persistent", "app", "window"):
        if type(current) is not dict or name not in current:
            raise ValueError("Expected nested JSON object /persistent/app/window")
        current = current[name]
    if type(current) is not dict or any(name not in current for name in _FIELDS):
        raise ValueError("Missing width/height/maximized in /persistent/app/window")
    return current


def semantic_diff(before, after):
    """Recursive JSON-pointer differences, retaining value types (True != 1)."""
    differences = []

    def visit(left, right, path):
        if type(left) is type(right) is dict:
            for key in sorted(left.keys() | right.keys()):
                token = key.replace("~", "~0").replace("/", "~1")
                visit(left.get(key, _MISSING), right.get(key, _MISSING), path + "/" + token)
        elif type(left) is type(right) is list:
            for index in range(max(len(left), len(right))):
                visit(left[index] if index < len(left) else _MISSING,
                      right[index] if index < len(right) else _MISSING, path + "/" + str(index))
        elif type(left) is not type(right) or left != right:
            differences.append({"path": path or "/", "before": None if left is _MISSING else left,
                                "after": None if right is _MISSING else right,
                                "before_type": "missing" if left is _MISSING else type(left).__name__,
                                "after_type": "missing" if right is _MISSING else type(right).__name__})

    visit(before, after, "")
    return differences


def _describe(path, data, stat, tree):
    window = _window(tree)
    return {"path": str(path), "size": len(data), "mtime_ns": stat.st_mtime_ns,
            "mtime_iso": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            "sha256": hashlib.sha256(data).hexdigest(), "json_parse_ok": True,
            "window_fields": copy.deepcopy(window),
            "three_values": {name: copy.deepcopy(window[name]) for name in _FIELDS}}


def _read(path):
    path = Path(path).expanduser().resolve(strict=True)
    before = path.stat()
    if not path.is_file():
        raise ValueError("User config must be a regular file")
    data = path.read_bytes()
    after = path.stat()
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in keys) or len(data) != after.st_size:
        raise RuntimeError("User config changed while being read")
    tree = _parse(data)
    return _describe(path, data, after, tree), tree, data


def snapshot(path):
    """Return (compact metadata, parsed tree); no writes or configuration dump."""
    meta, tree, _ = _read(path)
    return meta, tree


def patched_tree(source_tree):
    """Accept current well-typed source values; patch only the three window settings."""
    current = _window(source_tree)
    for name, expected in _AFTER.items():
        if type(current[name]) is not type(expected):
            raise ValueError(f"Source {_PREFIX}{name} must have type {type(expected).__name__}")
    target = copy.deepcopy(source_tree)
    _window(target).update(_AFTER)
    validate_allowed_changes(source_tree, target)
    return target


def validate_allowed_changes(source_tree, private_tree):
    """Require fixed private values and a zero-to-three subset of approved edits."""
    source = _window(source_tree)
    target = _window(private_tree)
    for name, expected in _AFTER.items():
        if type(source[name]) is not type(expected):
            raise ValueError(f"Source {_PREFIX}{name} has the wrong JSON type")
        if type(target[name]) is not type(expected) or target[name] != expected:
            raise ValueError(f"Private {_PREFIX}{name} must equal {expected!r}")
    differences = semantic_diff(source_tree, private_tree)
    expected = [{"path": _PREFIX + name, "before": source[name], "after": _AFTER[name],
                 "before_type": type(source[name]).__name__, "after_type": type(_AFTER[name]).__name__}
                for name in sorted(_FIELDS) if source[name] != _AFTER[name]]
    if differences != expected:
        raise ValueError("Private config may differ only at the three approved window fields")
    return differences


def prepare(source, output):
    """Return (metadata, source tree, pre-App private tree); write only a fresh output.

    A failed preparation leaves its task-owned output for inspection. It never
    deletes, replaces, chmods, restores, or opens the source for writing.
    """
    source = Path(source).expanduser().resolve(strict=True)
    requested = Path(output).expanduser()
    if requested.exists() or requested.is_symlink():
        raise FileExistsError(f"Refusing existing private config: {requested}")
    output = requested.resolve()
    if source == output:
        raise ValueError("Source and private config paths must differ")
    source_before, source_tree, source_bytes = _read(source)
    # Validate before creating any output or parent directories.
    patched_tree(source_tree)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x+b") as stream:
        stream.write(source_bytes)
        stream.flush()
        os.fsync(stream.fileno())
        stream.seek(0)
        copied_bytes = stream.read()
        if copied_bytes != source_bytes or hashlib.sha256(copied_bytes).hexdigest() != source_before["sha256"]:
            raise RuntimeError("Private byte-copy differs from source snapshot")
        copied_tree = _parse(copied_bytes)
        private_bytecopy = _describe(output, copied_bytes, os.fstat(stream.fileno()), copied_tree)
        private_tree = patched_tree(copied_tree)
        serialized = (json.dumps(private_tree, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        if source_bytes.startswith(b"\xef\xbb\xbf"):
            serialized = b"\xef\xbb\xbf" + serialized
        stream.seek(0)
        stream.write(serialized)
        stream.truncate()
        stream.flush()
        os.fsync(stream.fileno())
    private_pre_app, private_tree = snapshot(output)
    differences = validate_allowed_changes(source_tree, private_tree)
    source_after, after_tree = snapshot(source)
    if any(source_before[key] != source_after[key] for key in ("path", "size", "mtime_ns", "sha256")):
        raise RuntimeError("SOURCE_CONFIG_CHANGED_DURING_PREPARATION; no App may start")
    if semantic_diff(source_tree, after_tree):
        raise RuntimeError("Source semantic tree changed during preparation")
    metadata = {"private_path": str(output), "source_before": source_before, "source_after": source_after,
                "private_bytecopy": private_bytecopy, "private_pre_app": private_pre_app,
                "bytecopy_sha256_matched": True, "diff": differences, "diff_count": len(differences),
                "all_other_values_equal": True, "source_unchanged": True}
    return metadata, source_tree, private_tree


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        metadata, _, _ = prepare(args.source, args.output)
    except Exception as exc:
        print(f"Private user config preparation failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(metadata["private_path"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


