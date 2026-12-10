"""Exact owner-approved worker administration tickets."""
import base64
import json
import os
import re
import stat
import subprocess
import tempfile
import time
from pathlib import Path

OPERATIONS={"admin_exec","package_manage"}
SIGNING_KEY=Path("/etc/personal-ai/worker-admin-signing.pem")

def validate_admin_request(payload):
    if not isinstance(payload,dict) or set(payload)!={"argv","timeout"}:
        raise ValueError("Use exactly argv and timeout")
    a=payload["argv"]
    if not isinstance(a,list) or not 1<=len(a)<=32 or any(not isinstance(x,str) or not x or "\x00" in x or len(x)>1000 for x in a):
        raise ValueError("Use a literal nonempty argv array")
    if not a[0].startswith("/") or type(payload["timeout"]) is not int or not 1<=payload["timeout"]<=110:
        raise ValueError("Use an absolute executable path and timeout 1-110")
    return payload

def validate_operation(operation,payload):
    if operation=="admin_exec":
        return validate_admin_request(payload)
    if operation=="package_manage":
        from control_plane.package_management import validate_package_request
        return validate_package_request(payload)
    raise ValueError("Unknown privileged operation")

def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def signer_ready(key=SIGNING_KEY):
    try:
        info=key.lstat()
        return stat.S_ISREG(info.st_mode) and info.st_uid==0 and not stat.S_IMODE(info.st_mode)&0o027 and os.access(key,os.R_OK)
    except OSError:
        return False

def signed_ticket(task,key=SIGNING_KEY):
    if task.get("status")!="running" or task.get("approved") is not True or task.get("requires_approval") is not True:
        raise ValueError("Independent owner approval required")
    validate_operation(task["operation"],task["payload"])
    claims={"version":1,"task_id":task["task_id"],"node_id":task["target_node"],
            "operation":task["operation"],"payload":task["payload"],"expires":int(time.time())+180}
    if not signer_ready(key):
        raise ValueError("Signer is not a protected root-owned key")
    return sign_claims(claims,key)

def sign_claims(claims,key):
    raw=canonical(claims)
    with tempfile.TemporaryDirectory(prefix="coneale-admin-sign-") as d:
        message=Path(d)/"claims"
        message.write_bytes(raw)
        result=subprocess.run(["/usr/bin/openssl","pkeyutl","-sign","-rawin","-inkey",str(key),"-in",str(message)],capture_output=True,timeout=5,check=True)
    if len(result.stdout)!=64:raise ValueError("Invalid signature")
    return base64.urlsafe_b64encode(canonical({"claims":claims,"signature":base64.b64encode(result.stdout).decode()})).decode()
