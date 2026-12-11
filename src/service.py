"""Application logic shared by the terminal and web interfaces."""
import logging, time, uuid
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langgraph.types import Command
from agent import build_agent
from database import init_db, verify
from rag import KnowledgeBase
from tools import Session

ROOT = Path(__file__).resolve().parent.parent
MAX_ATTEMPTS = 3
log = logging.getLogger("horizon")


@dataclass
class Reply:
    text: str = ""
    tools: list = field(default_factory=list)
    pending: list = field(default_factory=list)  # ticket drafts waiting for approval
    tokens: int = 0  # model tokens used by this request
    seconds: float = 0.0  # time this request took


def load_resources():
    """Load once and share: settings, logging, database, knowledge base and agent."""
    load_dotenv(ROOT / ".env")
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / "logs" / "assistant.log", encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    log.setLevel(logging.INFO)
    agent = build_agent()
    init_db()
    kb = KnowledgeBase()
    kb.warm_up()
    return agent, kb


class Assistant:
    """One instance per user session."""

    def __init__(self, agent, kb):
        self.agent, self.session, self.failures = agent, Session(kb=kb), 0
        self.new_chat()

    def new_chat(self):
        self.config = {"configurable": {"thread_id": str(uuid.uuid4())}}
        self.pending = 0

    @property
    def locked(self):
        return self.failures >= MAX_ATTEMPTS

    def login(self, emp_id, name):
        if self.locked:
            return False
        user = verify(emp_id, name)
        if not user:
            self.failures += 1
            log.warning("failed login id=%r", emp_id[:20])
            return False
        self.session.user, self.failures = user, 0
        self.new_chat()  # never carry one person's history to another
        return True

    def logout(self):
        self.session.user = None
        self.new_chat()

    def ask(self, text):
        return self._run({"messages": [{"role": "user", "content": text}]})

    def decide(self, approve):
        decision = {"type": "approve"} if approve else {
            "type": "reject", "message": "The employee declined. Ask what should change."}
        return self._run(Command(resume={"decisions": [decision] * self.pending}))

    def _run(self, payload):
        usage, started = UsageMetadataCallbackHandler(), time.perf_counter()
        seen = len(self.agent.get_state(self.config).values.get("messages", []))
        result = self.agent.invoke(payload, {**self.config, "callbacks": [usage]}, context=self.session)
        stats = {"tokens": sum(u.get("total_tokens", 0) for u in usage.usage_metadata.values()),
                 "seconds": time.perf_counter() - started}
        new = result["messages"][seen:]
        tools = [m.name for m in new if m.type == "tool"]
        log.info("tools=%s tokens=%d seconds=%.1f", tools, stats["tokens"], stats["seconds"])
        if "__interrupt__" in result:
            drafts = [a["args"] for a in result["__interrupt__"][0].value["action_requests"]]
            self.pending = len(drafts)
            if not self.session.user:  # nothing to approve: the tool will answer "log in first"
                return self.decide(True)
            return Reply(tools=tools, pending=drafts, **stats)
        self.pending = 0
        return Reply(text=new[-1].text, tools=tools, **stats)