#!/usr/bin/env python3
"""Move the Oracle native gateway route while preserving the profile byte for byte elsewhere."""
import os
from pathlib import Path
import stat
import sys
import tempfile

import yaml
from yaml.nodes import MappingNode, ScalarNode

OLD = "http://100.86.220.83:18080/gateway/codex/v1"
PUBLIC = "https://ai.bchbenjamin.in/codex/v1"


def child(node, name):
    if not isinstance(node, MappingNode):
        return None
    matches = [value for key, value in node.value if key.value == name]
    if len(matches) > 1:
        raise ValueError("Duplicate native provider configuration key")
    return matches[0] if matches else None


def migrate(source):
    endpoint = yaml.compose(source, Loader=yaml.SafeLoader)
    for key in ("providers", "ai-gateway", "api"):
        endpoint = child(endpoint, key)
    if not isinstance(endpoint, ScalarNode) or endpoint.value != OLD:
        return source

    start, end = endpoint.start_mark.index, endpoint.end_mark.index
    scalar = source[start:end]
    if scalar not in (OLD, f'"{OLD}"', f"'{OLD}'"):
        raise ValueError("Unexpected native provider scalar format")
    updated = source[:start] + scalar.replace(OLD, PUBLIC) + source[end:]
    expected = yaml.safe_load(source)
    expected["providers"]["ai-gateway"]["api"] = PUBLIC
    if yaml.safe_load(updated) != expected:
        raise ValueError("Native provider change would affect another setting")
    return updated


def update(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Native profile configuration must be owner-only")
    original = path.read_bytes()
    updated = migrate(original.decode("utf-8")).encode("utf-8")
    if updated == original:
        return False
    fd, temp = tempfile.mkstemp(prefix=".inference-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(updated)
            output.flush()
            os.fsync(output.fileno())
        if path.read_bytes() != original:
            raise ValueError("Native profile configuration changed concurrently")
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
    return True


if __name__ == "__main__":
    try:
        print("changed" if update(Path(sys.argv[1])) else "unchanged")
    except (OSError, ValueError, yaml.YAMLError):
        raise SystemExit("Native inference profile migration failed")
