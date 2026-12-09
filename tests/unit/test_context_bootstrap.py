import pytest
import pai_mcp.server as mcp

def test_context_recommends_reviewed_skills(monkeypatch):
    monkeypatch.setattr(mcp,'_api',lambda *a:{'results':[]})
    result=mcp.query_context('fix deployment software bug and test')
    ids={r['document_id'] for r in result['bootstrap']['skills']}
    assert 'shared-skill:systematic-debugging' in ids
    assert 'shared-skill:superpowers-verification' in ids

def test_document_tool_reads_reviewed_skill(monkeypatch):
    monkeypatch.setattr(mcp,'client_capabilities',lambda:{'scopes':['context:read']})
    result=mcp.read_context_document('shared-skill:ponytail',limit=120)
    assert result['document_id']=='shared-skill:ponytail'
    assert len(result['body'])==120
    with pytest.raises(ValueError):
        mcp.read_context_document('shared-skill:../../private')

def test_fallback_scope_gate(monkeypatch):
    monkeypatch.setattr(mcp,'client_capabilities',lambda:{'scopes':[]})
    for name in ('owner-soul','shared-skill:ponytail'):
        with pytest.raises(PermissionError):
            mcp.read_context_document(name)
