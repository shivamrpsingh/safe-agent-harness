"""0.3.0: MemoryStore (tiered, hash-verified memory) and TaskRecord (what a task has learned)."""

import datetime as dt
import json
import threading

import pytest
from pydantic import BaseModel

from safe_agent_harness import (Conflict, FakeModel, Harness, MemoryStore, MemoryStoreError,
                                PermissionDenied, TaskRecord, ToolRegistry)
from safe_agent_harness.memory import split_frontmatter


@pytest.fixture
def store(tmp_path):
    s = MemoryStore(tmp_path, session_id="s1", transcript_id="t1")
    (tmp_path / "global" / "standards.md").write_text(
        "---\nname: standards\ndescription: code standards\n---\nUse typed interfaces.\n",
        encoding="utf-8")
    return s


# ---------------------------------------------------------------- MemoryStore
def test_index_reads_headers_only(store):
    assert store.index("global") == [{"path": "global/standards.md", "name": "standards",
                                      "description": "code standards"}]


def test_search_finds_lines(store):
    hits = store.search("typed")
    assert hits and hits[0][0] == "global/standards.md"


def test_global_is_read_only(store):
    _, h = store.read("global/standards.md")
    with pytest.raises(PermissionDenied):
        store.write("global/standards.md", "hacked", h)


def test_scratchpad_write_stamps_session_and_revision(store):
    h = store.write("scratchpad/run.md", "---\nname: run\n---\nstep 1\n", None)
    text, h2 = store.read("scratchpad/run.md")
    meta, body = split_frontmatter(text)
    assert h == h2 and meta["session_id"] == "s1" and meta["transcript_id"] == "t1"
    assert meta["revision"] == "1" and body.strip() == "step 1"


def test_stale_hash_aborts(store):
    h = store.write("scratchpad/n.md", "a\n", None)
    store.write("scratchpad/n.md", "b\n", h)
    with pytest.raises(Conflict) as e:
        store.write("scratchpad/n.md", "c\n", h)
    assert "b" in e.value.current          # the caller gets the state to re-apply on


def test_concurrent_writers_one_wins(store):
    h = store.write("scratchpad/c.md", "x\n", None)
    results = []

    def w(v):
        try:
            store.write("scratchpad/c.md", v, h)
            results.append("ok")
        except Conflict:
            results.append("conflict")

    threads = [threading.Thread(target=w, args=(f"{i}\n",)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count("ok") == 1 and results.count("conflict") == 7


def test_history_and_rollback(store):
    h1 = store.write("scratchpad/r.md", "v1\n", None)
    h2 = store.write("scratchpad/r.md", "v2\n", h1)
    store.rollback("scratchpad/r.md", 1, h2)
    text, _ = store.read("scratchpad/r.md")
    assert "v1" in text and "rolled_back_from: 1" in text


def test_proposal_requires_evidence(store):
    with pytest.raises(MemoryStoreError):
        store.propose("global/standards.md", "x", evidence=[], prevalence={}, rationale="")


def test_proposal_rejected_then_approved(store):
    pid = store.propose("global/standards.md", "---\nname: standards\n---\nPin deps too.\n",
                        evidence=[{"transcript": "t9", "quote": "unpinned dep broke build"}],
                        prevalence={"sessions_affected": 4, "sessions_total": 20},
                        rationale="builds break")
    with pytest.raises(PermissionDenied):
        store.commit_proposal(pid, approver=lambda rec: False)
    pid2 = store.propose("global/standards.md", "---\nname: standards\n---\nPin deps.\n",
                         evidence=[{"transcript": "t9"}], prevalence={"sessions_affected": 4},
                         rationale="r")
    store.commit_proposal(pid2, approver=lambda rec: True)
    assert "Pin deps." in store.read("global/standards.md")[0]


def test_proposal_goes_stale_if_global_changed(store, tmp_path):
    pid = store.propose("global/standards.md", "new\n", evidence=[{"t": 1}], prevalence={"n": 1},
                        rationale="r")
    (tmp_path / "global" / "standards.md").write_text("changed by a human\n", encoding="utf-8")
    with pytest.raises(Conflict):
        store.commit_proposal(pid, approver=lambda rec: True)


def test_path_escape_blocked(store):
    with pytest.raises(PermissionDenied):
        store.read("../../etc/passwd")


def test_audit_log_records_denials(store):
    _, h = store.read("global/standards.md")
    with pytest.raises(PermissionDenied):
        store.write("global/standards.md", "x", h)
    events = [json.loads(line)["event"]
              for line in store.audit_path.read_text(encoding="utf-8").splitlines()]
    assert "write_denied" in events


def test_an_entry_records_where_it_came_from_and_when_it_expires(store):
    store.write("scratchpad/deploy.md", "---\nname: deploy\n---\nProd runs v41.\n", None,
                source="trace 9f2c, deploy_status tool", expires="2099-01-01")
    meta, _ = split_frontmatter(store.read("scratchpad/deploy.md")[0])
    assert meta["source"] == "trace 9f2c, deploy_status tool" and meta["expires"] == "2099-01-01"


def test_expired_entries_drop_out_of_the_index(store):
    yesterday = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    store.write("scratchpad/old.md", "---\nname: old\n---\nProd runs v40.\n", None,
                expires=yesterday)
    store.write("scratchpad/new.md", "---\nname: new\n---\nProd runs v41.\n", None,
                expires="2099-01-01")
    assert [e["name"] for e in store.index("scratchpad")] == ["new"]
    assert {e["name"] for e in store.index("scratchpad", include_expired=True)} == {"old", "new"}


def test_writes_are_redacted(store):
    store.write("scratchpad/note.md", "---\nname: note\n---\nCustomer is jane@example.com\n", None)
    assert "jane@example.com" not in store.read("scratchpad/note.md")[0]


# ---------------------------------------------------------------- TaskRecord
def test_a_task_record_survives_a_restart(tmp_path):
    path = tmp_path / "task.json"
    record = TaskRecord(path)
    record.set_phase("implement")
    record.confirm("Password login fails for mixed-case email input.")
    record.reject("Lookup fails because of whitespace.",
                  evidence="Whitespace-only variation passes the reproduction.")
    record.plan("Inspect normalization at the service boundary.")
    record.doubt("SSO behavior after the change.")

    again = TaskRecord(path)
    assert again.phase == "implement"
    assert again.confirmed == ["Password login fails for mixed-case email input."]
    assert again.rejected[0]["hypothesis"] == "Lookup fails because of whitespace."
    assert again.next == ["Inspect normalization at the service boundary."]
    assert again.unverified == ["SSO behavior after the change."]


def test_an_empty_record_adds_nothing_to_the_prompt(tmp_path):
    assert TaskRecord(tmp_path / "task.json").render() == ""


def test_the_model_is_shown_the_record_so_it_does_not_repeat_a_rejected_idea(tmp_path):
    record = TaskRecord(tmp_path / "task.json")
    record.reject("Lookup fails because of whitespace.", evidence="Whitespace variant passes.")

    class Spy(FakeModel):
        def step(self, system, messages, tools):
            self.system = system
            return super().step(system, messages, tools)

    model = Spy(["done"])
    Harness([model], ToolRegistry(), system="You fix bugs.", record=record,
            retry_base=0).run("u", "s", "fix login")
    assert model.system.startswith("You fix bugs.")
    assert "Lookup fails because of whitespace." in model.system
    assert "Whitespace variant passes." in model.system


def test_the_agent_can_keep_the_record_through_tools(tmp_path):
    record = TaskRecord(tmp_path / "task.json")
    script = [("note_confirmed", {"fact": "The affected account exists."}),
              ("note_rejected", {"hypothesis": "Cache is stale.", "evidence": "Cache was empty."}),
              ("note_next", {"steps": ["Check the auth service."]}),
              "done"]
    h = Harness([FakeModel(script)], ToolRegistry(record.tools()), retry_base=0)
    assert h.run("u", "s", "investigate") == "done"
    assert record.confirmed == ["The affected account exists."]
    assert record.rejected[0]["evidence"] == "Cache was empty."
    assert record.next == ["Check the auth service."]
    assert all(isinstance(t.args_model, type) and issubclass(t.args_model, BaseModel)
               for t in record.tools())
