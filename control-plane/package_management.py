"""Typed worker package operation contract (no caller-supplied apt flags)."""
import re

def validate_package_request(payload):
    if not isinstance(payload,dict) or set(payload)!={"action","packages"}:
        raise ValueError("Use exactly action and packages")
    if payload["action"] not in ("install","remove","upgrade"):
        raise ValueError("Unsupported package action")
    names=payload["packages"]
    if not isinstance(names,list) or not 1<=len(names)<=8 or any(not isinstance(x,str) or not re.fullmatch(r"[a-z0-9][a-z0-9+.-]{1,99}",x) for x in names) or len(set(names))!=len(names):
        raise ValueError("Use distinct literal package names, without options or versions")
    return payload
