# Horizon Assistant

A bilingual company assistant for HR, IT, Finance, and general company-related questions. It uses an AI agent with retrieval-augmented generation (RAG) to answer questions from the company knowledge base, look up verified employee records, and handle support ticket requests.

The application supports both English and Arabic through a Streamlit interface, with an additional terminal-based chat option.

## Features

- **Bilingual interaction:** Ask questions in English or Arabic.
- **Company knowledge search:** Retrieve relevant information from the internal company knowledge base.
- **Employee records:** Access an employee's own leave balance, deductions, bonuses, department, and related information after verification.
- **Support tickets:** Submit HR, IT, Finance, or general support requests with a review and approval step before saving.
- **Web search:** Retrieve external information when a question is outside the company knowledge base.
- **Session handling:** Support login, logout, new conversations, and a limit on failed sign-in attempts.

## How It Works

The application uses an agent-based workflow to decide which tools are needed to handle each question.

- **LangGraph:** Manages the agent workflow.
- **LangChain:** Connects the language model with the available tools.
- **Groq API:** Provides language model inference.
- **FastEmbed:** Generates embeddings for semantic search.
- **SQLite:** Stores employee records and support tickets.
- **Streamlit:** Provides the web interface.

### Core Concepts

- **Retrieval-Augmented Generation (RAG):** Retrieves relevant information from the company knowledge base to support responses.
- **Tool Calling:** Allows the agent to interact with application tools and external services.
- **Semantic Search:** Finds relevant knowledge base content using text embeddings.

### Architecture

```text
                 User
                  |
          Streamlit Interface
                  |
             Assistant
                  |
             AI Agent
                  |
          LangGraph Workflow
                  |
       +----------+----------+
       |          |          |
   Company     Employee    Web Search
   Knowledge    Records
      RAG       (SQLite)
       |
   PDF Search

          Support Tickets
               |
        Approval Required
               |
            SQLite
```

### Agent Workflow

The following graph illustrates the agent's workflow and how it interacts with the available tools to handle user requests.


<img width="492" height="663" alt="image" src="https://github.com/user-attachments/assets/b3fd11cd-ac9b-4758-91e9-b7612c8f55c0" />


### Project Structure

```text
Horizon-Assistant/
│
├── app.py
├── .env.example
├── requirements.txt
├── requirements-dev.txt
├── README.md
│
├── data/
│   ├── Horizon_Company_Knowledge_Base.pdf
│   ├── employees.csv
│   └── problems.csv
│
├── outputs/
│   ├── agent_graph.mmd
│   └── agent_graph.png
│
├── src/
│   ├── agent.py
│   ├── database.py
│   ├── export_graph.py
│   ├── main.py
│   ├── rag.py
│   ├── service.py
│   └── tools.py
│
└── tests/
    ├── eval_retrieval.py
    ├── retrieval_cases.json
    ├── test_live.py
    └── test_project.py
```

## Getting Started

### Prerequisites

- Python 3.10 or later
- pip
- A Groq API key

### 1. Clone the Repository

```bash
git clone https://github.com/Hebaadelali/Horizon-Assistant.git
cd Horizon-Assistant
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file from the example.

**Windows:**

```powershell
Copy-Item .env.example .env
```

**macOS or Linux:**

```bash
cp .env.example .env
```

Add your Groq API key to `.env`:

```env
GROQ_API_KEY=your_groq_api_key
```

### 5. Run the Application

Start the Streamlit web interface:

```bash
streamlit run app.py
```

Or use the terminal interface:

```bash
python src/main.py
```

On the first run, the application downloads the embedding model used for semantic search.

## Running Tests

Install the development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run the offline test suite:

```bash
pytest -q
```

The project also includes retrieval evaluation scripts and test cases under `tests/`.

## Data

The repository includes sample company data for demonstration and testing:

- `employees.csv`: Synthetic employee records.
- `problems.csv`: Sample support ticket data.
- `Horizon_Company_Knowledge_Base.pdf`: Company policies and internal reference information.

The SQLite database is initialized locally from the available data when the application starts.

## Security & Limitations

- Employee access is restricted to the verified user's own record through the application tools.
- Support tickets require explicit approval before they are saved.
- Repeated failed sign-in attempts lock access for the current session.
- Employee ID and full name matching is a demonstration-level verification mechanism, not production authentication.
- The application does not currently use SSO or persistent account-level session lockout.
- Employee information retrieved by the application is passed to the Groq model when generating a response. This should be considered before using real employee data.
- Conversation history is session-based and is not retained after a restart.

**Note:** This project is a working demonstration. The included employee data is synthetic and should not be treated as real company information.
