#!/usr/bin/env python3
"""Install the native routing profile as the existing gateway user, not root."""
import argparse, importlib.util, os, pathlib, re, shutil, stat, subprocess, sys, tempfile, time
import yaml
P=pathlib.Path
ROOT=P(__file__).resolve().parents[2]
PROFILE=P.home()/".hermes-pi"
NATIVE=P.home()/".hermes/hermes-agent"
SERVICE="hermes-gateway-oracle.service"
MARK="<!-- coneale-worker-routing-v3 -->"
END="<!-- /coneale-worker-routing-v3 -->"
LEGACY_MARK="<!-- coneale-worker-routing-v2 -->"
LEGACY_END="<!-- /coneale-worker-routing-v2 -->"
REQUIRED={"list_nodes","get_task","submit_task","discover_addons","browser_start","browser_action","desktop_action","desktop_result","read_shared_skill","study_prepare_sources"}
RUNTIME_PROFILE_CHECK="""from pathlib import Path
from ruamel.yaml import YAML
from hermes_cli.tools_config import _get_platform_tools
c=YAML(typ='safe').load((Path.home()/'.hermes-pi/config.yaml').read_text())
sets=_get_platform_tools(c,'telegram')
assert not sets & set(c['agent']['disabled_toolsets'])
assert 'personal_ai' in sets or 'mcp-personal_ai' in sets
assert 'delegation' in sets or 'mcp-delegation' in sets
assert c.get('delegation',{}).get('auto_resume') is True
from gateway.display_config import resolve_display_setting
assert resolve_display_setting(c,'telegram','show_reasoning') is False
assert resolve_display_setting(c,'telegram','interim_assistant_messages') is False
assert resolve_display_setting(c,'telegram','tool_progress') == 'new'
print('Telegram resolved toolsets:', ', '.join(sorted(sets)))
"""
def merge_soul(original,guide):
    for mark,end in ((MARK,END),(LEGACY_MARK,LEGACY_END)):
        if mark in original:
            if original.count(mark)!=1 or original.count(end)!=1:raise ValueError("Ambiguous routing markers")
            a=original.index(mark);b=original.index(end,a)+len(end)
            return original[:a]+guide.strip()+original[b:]
        if end in original:raise ValueError("Unmatched routing marker")
    first,sep,rest=original.partition("\n")
    return first+sep+"\n"+guide.strip()+"\n"+rest
def checked(p,profile):
    if not p.resolve().is_relative_to(profile.resolve()) or any(q.is_symlink() for q in (p,*p.parents) if q.is_relative_to(profile)):
        raise RuntimeError("Unexpected profile path: "+str(p))
    if p.exists():
        st=p.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid():raise RuntimeError("Unexpected file: "+str(p))
        return True
    return False
def plan(profile):
    config=profile/"config.yaml";soul=profile/"SOUL.md"
    assert checked(config,profile) and checked(soul,profile),"Existing native profile required"
    spec=importlib.util.spec_from_file_location("policy",ROOT/"deployment/oracle/worker-only-native-config.py")
    policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)
    settings=policy.worker_config(yaml.safe_load(config.read_text()))
    files={config:yaml.safe_dump(settings,sort_keys=False,allow_unicode=True),soul:merge_soul(soul.read_text(),(ROOT/"integrations/hermes/worker-routing.md").read_text())}
    for name in ("worker-routing","browser-workflow"):
        files[profile/"skills"/name/"SKILL.md"]=(ROOT/"integrations/hermes/skills"/name/"SKILL.md").read_text()
    for name in ("study-notes","video-production"):
        files[profile/"skills"/name/"SKILL.md"]=(ROOT/"pai_mcp/shared_skills"/name/"SKILL.md").read_text()+"\nOn Oracle read shared references through Personal AI MCP read_shared_skill and run all worker scripts remotely.\n"
    for p in files:checked(p,profile)
    return files,settings
def atomic(p,data):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".native-profile-",dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def run(args,**kw):
    r=subprocess.run(args,capture_output=True,text=True,**kw)
    if r.returncode:raise RuntimeError("Native health command failed: "+str(args[0])+" exit "+str(r.returncode))
    return r.stdout
def verify():
    env=dict(os.environ,HERMES_HOME=str(PROFILE))
    print(run([str(NATIVE/".venv/bin/python"),"-c",RUNTIME_PROFILE_CHECK],env=env,cwd=NATIVE,timeout=20).strip())
    report=run([str(P.home()/".local/bin/hermes"),"mcp","test","personal_ai"],env=env,timeout=45)
    found={n for n in REQUIRED if re.search(r"(?m)^\s*"+re.escape(n)+r"\s+",report)}
    if REQUIRED-found:raise RuntimeError("Missing native MCP tools: "+", ".join(sorted(REQUIRED-found)))
    print("Native MCP connected; required tools:",", ".join(sorted(found)))
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--apply",action="store_true");args=parser.parse_args()
    if os.getuid()==0 or run(["hostname","-s"]).strip()!="hermes-network-vnic":raise SystemExit("Run as the native Oracle gateway user")
    files,settings=plan(PROFILE)
    print("Configured Telegram toolsets:",", ".join(settings["platform_toolsets"]["telegram"]))
    if not args.apply:return
    state=subprocess.run(["systemctl","--user","is-active",SERVICE],capture_output=True,text=True)
    if state.returncode not in (0,3):raise RuntimeError("Could not determine native gateway state")
    was_active=state.returncode==0 and state.stdout.strip()=="active"
    base=P.home()/".local/share/coneale-native-profile";base.mkdir(mode=0o700,parents=True,exist_ok=True)
    backup=P(tempfile.mkdtemp(prefix="rollback-",dir=base));before={}
    for p in files:
        before[p]=p.read_bytes() if checked(p,PROFILE) else None
        if before[p] is not None:
            dst=backup/p.relative_to(PROFILE);dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True);shutil.copy2(p,dst)
    print("Private rollback backup:",backup,flush=True)
    restarted=False
    try:
        for p,content in files.items():atomic(p,content.encode())
        verify()
        if was_active:
            restarted=True
            run(["systemctl","--user","restart",SERVICE],timeout=45)
            time.sleep(4)
            run(["systemctl","--user","is-active",SERVICE])
            print("Native continuation profile applied; gateway restarted and active.",flush=True)
        else:
            print("Native continuation profile installed and verified; gateway was stopped and remains stopped.",flush=True)
    except BaseException:
        for p,content in before.items():
            if content is not None:atomic(p,content)
            elif p.exists():p.unlink()
        if restarted:run(["systemctl","--user","restart",SERVICE],timeout=45)
        print("Prior profile restored.",file=sys.stderr)
        raise
if __name__=="__main__":main()
