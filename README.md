# Horizon Assistant
Bilingual (Arabic / English) agent for HR, IT, Finance and company questions.

## Run
```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # then add GROQ_API_KEY
streamlit run app.py            # web UI  (terminal: python src/main.py)
```
Tests: `pip install -r requirements-dev.txt` then `pytest -q`.

## Using the web app
- Language: switch between English and Arabic in the sidebar. The whole page follows the choice.
- Without signing in you can ask about company policies. Signing in (Employee ID + full name) unlocks your own record and support tickets.
- **My tickets** in the sidebar lists the tickets you have submitted.

## Architecture
`app.py` / `src/main.py` → `src/service.py` (session, login, approval) → `src/agent.py` → `src/tools.py`
→ `src/rag.py` (hybrid search over the PDF) · `src/database.py` (SQLite from `employees.csv`, tickets CSV)

## Safety
- Personal tools take no employee ID: the program supplies the verified one.
- Own record only, including for managers (knowledge base 3.13).
- Tickets need explicit approval; identical open tickets are not duplicated.
- 3 failed logins lock the session. Logs hold tool names and ticket IDs, not records.

## Known limitations
- ID + name is not real authentication; production needs SSO. A page refresh resets the lockout.
- A verified employee's record is sent to the Groq model to compose the answer.
- Chat memory is lost on restart.
