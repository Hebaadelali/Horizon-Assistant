"""The four tools. The docstrings are what the model reads."""
import logging, re
from dataclasses import dataclass
from typing import Literal
from langchain.tools import tool, ToolRuntime
import database

log = logging.getLogger("horizon")

NOT_VERIFIED = ("NOT VERIFIED. Ask the employee to sign in first (the Sign in panel in the web app, "
                "or /login in the terminal), then ask again.")


@dataclass
class Session:
    """Set by the program, never by the model. That is what enforces access control."""
    kb: object
    user: dict | None = None


@tool
def search_company_docs(query: str, runtime: ToolRuntime[Session]) -> str:
    """Search Horizon's internal policies (HR, leave, WFH, attendance, payroll, expenses, travel,
    security, IT troubleshooting, tickets, conduct, contacts). The query MUST be in English:
    translate the employee's question first."""
    if re.search(r"[\u0600-\u06FF]", query):
        return "The query must be in English. Translate it and call this tool again."
    hits = runtime.context.kb.search(query)
    return "\n\n".join(f"[Section {title}]\n{body[:2000]}" for title, body in hits)


@tool
def web_search(query: str, runtime: ToolRuntime[Session]) -> str:
    """Search the internet for external or up-to-date information that is NOT a Horizon policy.
    Never put employee names, IDs, salaries or other internal data in the query."""
    user = runtime.context.user
    if user and any(v.casefold() in query.casefold() for v in (user["employee_id"], user["employee_name"])):
        return "Blocked: remove the employee's name and ID from the query."
    try:
        from ddgs import DDGS
        hits = DDGS().text(query, max_results=4)
        return "\n".join(f"- {h['title']}: {h['body'][:300]} ({h['href']})" for h in hits) or "No results."
    except Exception as e:
        return f"Web search failed ({type(e).__name__}). Say the information is unavailable."


@tool
def get_employee_info(runtime: ToolRuntime[Session]) -> str:
    """Get the VERIFIED employee's own record: leave balance and used days, deductions, bonus,
    grade, department and manager. It cannot read anyone else's record."""
    user = runtime.context.user
    if not user:
        return NOT_VERIFIED
    record = database.get_employee(user["employee_id"])
    return str(record)


@tool
def create_support_ticket(problem_description: str,
                          category: Literal["HR", "IT", "Finance", "Other"],
                          priority: Literal["Critical", "High", "Medium", "Low"],
                          runtime: ToolRuntime[Session]) -> str:
    """Create a support ticket. Call only after you know what happened, when it started, any error
    message, the device or system affected and the steps already tried (or the employee says
    they don't know). The app asks the employee to approve before saving."""
    user = runtime.context.user
    if not user:
        return NOT_VERIFIED
    ticket_id, created = database.add_ticket(user, problem_description, category, priority)
    log.info("ticket %s created=%s", ticket_id, created)
    if not created:
        return f"Already reported: open ticket {ticket_id}. No duplicate was created."
    return f"Ticket {ticket_id} saved with status Open."


TOOLS = [search_company_docs, web_search, get_employee_info, create_support_ticket]
