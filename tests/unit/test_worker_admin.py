import base64
import importlib.machinery
import importlib.util
import json
import subprocess
import time
from pathlib import Path
import pytest
from control_plane.worker_admin import sign_claims, signed_ticket,validate_operation
from control_plane.authorization.scopes import ScopeValidator
from node_agent.execution.runner import TaskRunner

path=Path(__file__).resolve().parents[2]/"deployment/privileged/pai-worker-admin"
loader=importlib.machinery.SourceFileLoader("worker_admin_helper",str(path))
spec=importlib.util.spec_from_loader(loader.name,loader)
helper=importlib.util.module_from_spec(spec);loader.exec_module(helper)

@pytest.fixture
def keys(tmp_path):
    private=tmp_path/"private.pem";public=tmp_path/"public.pem"
    subprocess.run(["/usr/bin/openssl","genpkey","-algorithm","ED25519","-out",str(private)],check=True,capture_output=True)
    subprocess.run(["/usr/bin/openssl","pkey","-in",str(private),"-pubout","-out",str(public)],check=True,capture_output=True)
    return private,public

def claims():
    return {"version":1,"task_id":"task_"+"a"*24,"node_id":"pi5","operation":"admin_exec","payload":{"argv":["/usr/bin/id","-u"],"timeout":10},"expires":int(time.time())+100}

def test_exact_signature_and_tamper(keys):
    private,public=keys;c=claims();ticket=sign_claims(c,private)
    assert helper.verify_ticket(ticket,public,"pi5")==c
    with pytest.raises(ValueError):helper.verify_ticket(ticket,public,"other")
    with pytest.raises(ValueError):helper.verify_ticket(ticket,public,"pi5",now=c["expires"]+1)
    wrapper=json.loads(base64.urlsafe_b64decode(ticket))
    wrapper["claims"]["payload"]["argv"].append("changed")
    altered=base64.urlsafe_b64encode(helper.canonical(wrapper)).decode()
    with pytest.raises(ValueError):helper.verify_ticket(altered,public,"pi5")

def test_unapproved_signer_and_runner_fail_closed(monkeypatch):
    for operation,payload in [("admin_exec",claims()["payload"]),("package_manage",{"action":"remove","packages":["firefox"]})]:
        assert ScopeValidator.requires_explicit_approval(operation)
        assert ScopeValidator.trusted_execution_requires_approval(operation,payload)
        with pytest.raises(ValueError):signed_ticket({"status":"running","approved":False,"requires_approval":True})
        runner=TaskRunner()
        monkeypatch.setattr(runner,"_run",lambda *a,**kw:pytest.fail("Unapproved execution"))
        assert runner.execute({"operation":operation,"payload":payload,"trusted_execution":True})["returncode"]==126
        assert runner.execute({"operation":operation,"payload":payload,"approved":True,"requires_approval":True})["returncode"]==126

def test_reviewed_request_validation():
    assert validate_operation("admin_exec",claims()["payload"])
    for a in [{"argv":["id"],"timeout":1},{"argv":["/usr/bin/id"],"timeout":True},{"argv":["/bin/bash","-c","x"],"timeout":111}]:
        with pytest.raises(ValueError):validate_operation("admin_exec",a)
    for n in ["--force","foo=1","./local.deb","foo;bar"]:
        with pytest.raises(ValueError):validate_operation("package_manage",{"action":"remove","packages":[n]})
    assert helper.package_argv({"action":"remove","packages":["firefox"]})==["/usr/bin/dpkg","--remove","--","firefox"]
    assert "--no-remove" in helper.package_argv({"action":"install","packages":["firefox"]})

def test_single_use_receipt(tmp_path):
    p=tmp_path/"receipt"
    assert helper.claim_once(p,"fixture")
    assert not helper.claim_once(p,"other")
    assert json.loads(p.read_text())["ticket"]=="fixture"
