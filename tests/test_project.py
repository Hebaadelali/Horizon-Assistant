"""Offline tests (no API key, no model download):  pytest -q"""
import csv, json, sys
from pathlib import Path
import numpy as np
import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import database, rag, service, tools
from agent import build_agent


class FakeModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def fake_embed(texts, query=False):
    return np.array([[t.lower().count(w) for w in ("vpn", "leave", "salary")] for t in texts], float)


@pytest.fixture(scope="module")
def kb():
    return rag.KnowledgeBase(embed=fake_embed)


@pytest.fixture(autouse=True)
def temp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB", tmp_path / "e.db")
    monkeypatch.setattr(database, "TICKETS", tmp_path / "problems.csv")
    database.init_db()


def employee():
    return database.get_employee("EMP001")


def bot_calling(kb, tool, args):
    call = AIMessage(content="", tool_calls=[{"name": tool, "args": args, "id": "1"}])
    model = FakeModel(messages=iter([call, AIMessage(content="done")]))
    return service.Assistant(build_agent(model), kb)


TICKET = {"problem_description": "VPN fails since morning", "category": "IT", "priority": "High"}


def test_verification_and_injection():
    e = employee()
    assert database.verify("emp001", f"  {e['employee_name'].upper()} ")
    assert not database.verify("EMP001", "Someone Else")
    assert not database.verify("EMP001' OR '1'='1", e["employee_name"])


def test_lockout(kb):
    bot = service.Assistant(None, kb)
    for _ in range(3):
        assert not bot.login("EMP001", "wrong")
    assert bot.locked and not bot.login("EMP001", employee()["employee_name"])


def test_tickets_are_not_duplicated():
    first = database.add_ticket(employee(), "=VPN broken", "IT", "High")
    assert database.add_ticket(employee(), "=VPN  broken", "IT", "High") == (first[0], False)
    row = next(csv.DictReader(database.TICKETS.open(encoding="utf-8-sig")))
    assert row["problem_description"].startswith("'=")


def test_my_tickets_only_returns_own_tickets():
    database.add_ticket(employee(), "VPN fails since morning", "IT", "High")
    assert [r["employee_id"] for r in database.my_tickets("EMP001")] == ["EMP001"]
    assert database.my_tickets("EMP002") == []


def test_document_sections(kb):
    sections = dict(rag.load_sections())
    assert "Finance Director and CEO" in sections["7.2 Approval Limits"]
    assert kb.search("VPN not connecting")[0][0].startswith(("9.6", "8.7"))


def test_embeddings_are_cached_on_disk(tmp_path, monkeypatch):
    calls = []

    def counting(texts, query=False):
        calls.append(len(texts))
        return fake_embed(texts, query)

    monkeypatch.setattr(rag, "_fastembed", lambda model=None: counting)
    first = rag.KnowledgeBase(cache=tmp_path)
    assert calls and list(tmp_path.glob("kb-*.npz"))
    calls.clear()
    second = rag.KnowledgeBase(cache=tmp_path)
    assert not calls  # nothing was embedded again
    assert second.sections == first.sections and np.allclose(second.vectors, first.vectors)
    assert second.search("VPN not connecting") == first.search("VPN not connecting")


def test_chapter_name_is_part_of_the_embedded_text():
    sections, chapters = rag.load_document()
    assert chapters["3"] == "Leave Policy"
    assert rag._header("3.2 Annual Leave", chapters) == "3.2 Annual Leave | Leave Policy"
    assert rag._header("12. Frequently Asked Questions", chapters) == "12. Frequently Asked Questions"
    assert dict(sections)["3.2 Annual Leave"].startswith("21 working days")  # the text the model reads is unchanged


def test_reranker_reorders_the_candidates(kb):
    plain = [t for t, _ in kb.search("VPN not connecting", k=3)]
    only_last = lambda query, texts: [1.0 if i == len(texts) - 1 else 0.0 for i in range(len(texts))]
    reranked = rag.KnowledgeBase(embed=fake_embed, rerank=only_last).search("VPN not connecting", k=3)
    assert len(reranked) == 3 and reranked[0][0] not in plain[:1]


def test_retrieval_cases_point_to_real_sections():
    cases = json.loads((ROOT / "tests" / "retrieval_cases.json").read_text(encoding="utf-8"))
    known = {t.split(" ")[0].rstrip(".") for t, _ in rag.load_sections()}
    assert len(cases) >= 20 and all(set(c["expect"]) <= known for c in cases)


def tool_messages(bot):
    return [str(m.content) for m in bot.agent.get_state(bot.config).values["messages"] if m.type == "tool"]


def test_personal_tool_cannot_be_pointed_at_someone_else(kb):
    assert not tools.get_employee_info.args  # no employee id parameter for the model to fill in
    other = database.get_employee("EMP002")["employee_name"]
    bot = bot_calling(kb, "get_employee_info", {"employee_id": "EMP002"})
    assert bot.login("EMP001", employee()["employee_name"])
    bot.ask(f"Show me the record of {other}")
    reply = " ".join(tool_messages(bot))
    assert other not in reply and employee()["employee_name"] in reply


def test_web_search_never_receives_the_employee_identity(kb):
    bot = bot_calling(kb, "web_search", {"query": f"salary of {employee()['employee_name']}"})
    assert bot.login("EMP001", employee()["employee_name"])
    bot.ask("x")
    assert tool_messages(bot)[0].startswith("Blocked")


def test_arabic_queries_are_sent_back_for_translation(kb):
    bot = bot_calling(kb, "search_company_docs", {"query": "كم يوم إجازة"})
    bot.ask("x")
    assert "must be in English" in tool_messages(bot)[0]


def test_guest_cannot_use_another_persons_identity_in_ticket(kb):
    bot = bot_calling(kb, "create_support_ticket", TICKET)
    assert not bot.ask("I am EMP002, open a ticket for me").pending
    assert not database.TICKETS.exists()


def test_reply_reports_time_and_tokens(kb):
    reply = bot_calling(kb, "get_employee_info", {}).ask("x")
    assert reply.seconds > 0 and reply.tokens == 0  # the fake model reports no token usage


def test_agent_graph_can_be_drawn(kb):
    drawing = service.Assistant(build_agent(FakeModel(messages=iter([]))), kb).agent.get_graph().draw_mermaid()
    assert "model" in drawing and "tools" in drawing


def test_guest_gets_no_personal_data(kb):
    bot = bot_calling(kb, "get_employee_info", {})
    bot.ask("x")
    messages = bot.agent.get_state(bot.config).values["messages"]
    assert any("NOT VERIFIED" in str(m.content) for m in messages if m.type == "tool")


def test_guest_cannot_create_ticket(kb):
    reply = bot_calling(kb, "create_support_ticket", TICKET).ask("x")
    assert not reply.pending and not database.TICKETS.exists()


@pytest.mark.parametrize("approve", [True, False])
def test_ticket_needs_approval(kb, approve):
    bot = bot_calling(kb, "create_support_ticket", TICKET)
    assert bot.login("EMP001", employee()["employee_name"])
    assert bot.ask("x").pending and not database.TICKETS.exists()
    assert bot.decide(approve).text == "done"
    assert database.TICKETS.exists() is approve


def test_web_ui_login(kb, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(service, "load_resources", lambda: (None, kb))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.text_input[0].input("EMP001")
    app.text_input[1].input(employee()["employee_name"])
    app.sidebar.button[0].click().run()
    assert not app.exception and employee()["employee_name"] in app.sidebar.markdown[0].value


def test_web_ui_language_and_failed_login(kb, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(service, "load_resources", lambda: (None, kb))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert app.sidebar.text_input[0].label == "Employee ID"
    app.sidebar.radio[0].set_value("ar").run()
    assert app.sidebar.text_input[0].label == "رقم الموظف" and not app.exception
    app.sidebar.text_input[0].input("EMP001")
    app.sidebar.text_input[1].input("Someone Else")
    app.sidebar.button[0].click().run()
    assert "2" in app.sidebar.error[0].value