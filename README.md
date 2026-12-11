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

<img width="492" height="663" alt="image" src="https://github.com/user-attachments/assets/1c2beb65-e810-4554-b634-1f4a38621984" />


### Agent Workflow

The following graph illustrates the agent's workflow and how it interacts with the available tools to handle user requests.

![Horizon Assistant Agent Workflow](outputs/agent_graph
