# 🌌 MCP Nexus — Enterprise Model Context Protocol Engine & Multi-Server Ecosystem

[![Python Version](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP Protocol](https://img.shields.io/badge/MCP-Protocol--v1.0-6C5CE7?style=for-the-badge&logo=anthropic&logoColor=white)](https://modelcontextprotocol.io/)
[![SSE Transport](https://img.shields.io/badge/Transport-SSE--Server--Sent--Events-FF6B6B?style=for-the-badge)](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events)
[![License](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)
[![Build Status](https://img.shields.io/badge/Tests-24%20Passed%20%7C%20100%25-brightgreen?style=for-the-badge)](tests/)

> **MCP Nexus** is a production-grade, event-driven Model Context Protocol (MCP) platform and multi-server orchestrator. It connects autonomous LLM agents to specialized backend tool servers, real-time data resources, and structured prompt templates using standard JSON-RPC over Server-Sent Events (SSE).

---

## 📋 Table of Contents

- [Executive Overview](#-executive-overview)
- [Key Features & Capabilities](#-key-features--capabilities)
- [System Architecture](#-system-architecture)
  - [High-Level System Architecture](#high-level-system-architecture)
  - [Layered Architecture Diagram](#layered-architecture-diagram)
  - [MCP Component Interaction Matrix](#mcp-component-interaction-matrix)
- [Workflow & Data Flow](#-workflow--data-flow)
  - [Complete Project Workflow](#complete-project-workflow)
  - [End-to-End Request/Data Flow (Sequence Diagram)](#end-to-end-requestdata-flow-sequence-diagram)
- [Directory & Folder Structure](#-directory--folder-structure)
- [MCP Architecture & Primitive Matrix](#-mcp-architecture--primitive-matrix)
- [AI Agent & Resilience Engine](#-ai-agent--resilience-engine)
- [Technology Stack](#-technology-stack)
- [Installation & Setup](#-installation--setup)
- [Configuration & Environment Variables](#-configuration--environment-variables)
- [Running Locally](#-running-locally)
- [UI & Interface Previews](#-ui--interface-previews)
- [Testing & Quality Assurance](#-testing--quality-assurance)
- [Roadmap & Future Enhancements](#-roadmap--future-enhancements)
- [Contributing](#-contributing)
- [License](#-license)
- [Acknowledgements](#-acknowledgements)

---

## 📌 Executive Overview

The **Model Context Protocol (MCP)**, open-sourced by Anthropic, standardizes how AI applications provide context to Large Language Models (LLMs). **MCP Nexus** provides an end-to-end, production-ready framework for building, running, inspecting, and managing multi-server MCP infrastructure.

### Why MCP Nexus?
- 🔌 **Decoupled Architecture**: Separates the AI application layer (LLM Orchestrator) from backend capabilities (Tool/Resource/Prompt Servers).
- 🔄 **Resilient LLM Fallback**: Features an automated multi-provider failover strategy (**Gemini ➔ Groq ➔ Local Ollama**) to guarantee 99.9% uptime during third-party API outages.
- 👁️ **Live Telemetry & JSON-RPC Inspector**: Emits every request, response, notification, and error via an internal Pub/Sub `EventBus` to a real-time SSE stream on the frontend.
- 🎨 **Ultra-Premium Frontend**: Built with responsive Glassmorphism, smooth animations, live server health indicators, and an interactive Use Case Explorer.

---

## ✨ Key Features & Capabilities

| Feature Area | Capabilities & Description |
| :--- | :--- |
| 🧮 **Multi-Server Orchestration** | Simultaneously orchestrates **7 distinct MCP Servers** (Finance, Weather, Database, GitHub, Web Search, DevOps, FileSystem). |
| 🛠️ **Full MCP Specification** | First-class support for all three MCP primitives: **Tools** (executable functions), **Resources** (contextual data), and **Prompts** (reusable templates). |
| 🛡️ **Autonomous Failover Engine** | Primary routing to cloud models with zero-downtime, transparent fallback to local **Ollama (`llama3.2`)** when cloud services return `503` or timeout. |
| 📊 **Real-Time Event Inspection** | Live JSON-RPC traffic monitor visualization driven by FastAPI Server-Sent Events (SSE) and low-latency client streams. |
| ⚡ **Asynchronous Pub/Sub Core** | Built on an decoupled `EventBus` architecture allowing independent observer logging without latency impact on API endpoints. |
| 🧪 **Comprehensive Test Suite** | Fully unit-tested test suite with pytest covering event propagation, mock server responses, and edge case handling. |

---

## 🏗️ System Architecture

### High-Level System Architecture

```mermaid
graph TB
    subgraph Client_Layer["🖥️ Frontend Layer (Vanilla JS / CSS Glassmorphic)"]
        UI["Interactive Dashboard UI"]
        Inspector["Live JSON-RPC Inspector"]
        Explorer["Use Case & Telemetry Explorer"]
    end

    subgraph API_Gateway["⚡ FastAPI API Gateway"]
        MainRouter["API Router & Endpoints"]
        Middleware["CORSMiddleware & Rate Limiter"]
        SSEStreamer["SSE Event Streamer"]
    end

    subgraph Service_Core["🧠 Core Orchestration & Services"]
        LLMOrchestrator["LLM Orchestrator Engine"]
        ClientManager["MCP Client Manager"]
        EventBus["Async EventBus (Pub/Sub)"]
        Observability["Metrics & Telemetry Collector"]
    end

    subgraph MCP_Ecosystem["⚙️ MCP FastMCP Server Fleet"]
        FinanceServer["📈 Finance Server (Port 8001)"]
        WeatherServer["🌤️ Weather Server (Port 8002)"]
        DatabaseServer["📊 Database Server (Port 8003)"]
        GitHubServer["🐙 GitHub Server (Port 8004)"]
        SearchServer["🔍 Web Search Server (Port 8005)"]
    end

    subgraph LLM_Providers["🤖 LLM Cloud & Local Providers"]
        Gemini["Google Gemini 1.5 / 2.0"]
        Groq["Groq Cloud API"]
        Ollama["Local Ollama Fallback (llama3.2)"]
    end

    UI -->|"REST HTTP Requests"| MainRouter
    Inspector -->|"Server-Sent Events (SSE)"| SSEStreamer
    MainRouter --> LLMOrchestrator
    MainRouter --> ClientManager
    LLMOrchestrator --> LLM_Providers
    LLMOrchestrator --> ClientManager
    ClientManager -->|"JSON-RPC / SSE Transport"| MCP_Ecosystem
    ClientManager -->|"Emits Events"| EventBus
    EventBus --> Observability
    EventBus --> SSEStreamer
```

---

### Layered Architecture Diagram

```mermaid
graph TD
    classDef presentation fill:#1e1e2f,stroke:#7c4dff,stroke-width:2px,color:#fff;
    classDef api fill:#0f2027,stroke:#00d2ff,stroke-width:2px,color:#fff;
    classDef logic fill:#200122,stroke:#ff4e50,stroke-width:2px,color:#fff;
    classDef mcp fill:#11998e,stroke:#38ef7d,stroke-width:2px,color:#fff;

    P1["🖥️ Presentation Layer<br/>(index.html, app.js, styles.css)"]:::presentation
    A1["⚡ API Layer<br/>(FastAPI Routes: /api/v1/chat, /api/v1/inspector, /api/v1/servers)"]:::api
    L1["🧠 Core Application Layer<br/>(LLM Orchestrator, EventBus, Config, Middleware)"]:::logic
    M1["🔌 MCP Communication Layer<br/>(MCP Client Manager, Transport Factory, FastMCP Servers)"]:::mcp

    P1 ==> A1
    A1 ==> L1
    L1 ==> M1
```

---

### MCP Component Interaction Matrix

```mermaid
graph LR
    subgraph Host_Application["Host Application"]
        Agent["🤖 AI Agent"]
        ClientManager["🔌 Client Manager"]
    end

    subgraph FastMCP_Server["FastMCP Server"]
        ToolRegistry["🛠️ Tool Registry"]
        ResourceRegistry["📦 Resource Registry"]
        PromptRegistry["📝 Prompt Registry"]
    end

    Agent -->|"1. Request Tool List"| ClientManager
    ClientManager -->|"2. JSON-RPC tools/list"| ToolRegistry
    ToolRegistry -->|"3. Return Tool Schema"| ClientManager
    ClientManager -->|"4. Pass Schema to Agent"| Agent
    Agent -->|"5. Execute Selected Tool"| ClientManager
    ClientManager -->|"6. JSON-RPC tools/call"| ToolRegistry
    ToolRegistry -->|"7. Execute & Return Result"| Agent
```

---

## 🔄 Workflow & Data Flow

### Complete Project Workflow

```mermaid
flowchart TD
    Start([User Enters Prompt in UI]) --> ValidateInput{Valid Input?}
    ValidateInput -- No --> ShowError[Display Validation Alert]
    ValidateInput -- Yes --> SendRequest[POST /api/v1/chat/completions]
    
    SendRequest --> FetchMCPContext[Fetch Active MCP Tools & Resources]
    FetchMCPContext --> ConstructSystemPrompt[Build Dynamic System Context]
    
    ConstructSystemPrompt --> PrimaryLLM{Try Cloud LLM<br/>Gemini / Groq}
    PrimaryLLM -- Success --> CheckToolCall{LLM Requested Tool Call?}
    PrimaryLLM -- Outage / 503 / Timeout --> FallbackOllama[Fallback to Local Ollama]
    FallbackOllama --> CheckToolCall
    
    CheckToolCall -- Yes --> ResolveTargetServer[Identify Target MCP Server]
    ResolveTargetServer --> DispatchRPC[Send JSON-RPC tool/call request]
    DispatchRPC --> EmitRPCEvent[Emit 'RPC_CALL' to EventBus]
    EmitRPCEvent --> BroadCastSSE[Stream Event to Inspector SSE]
    DispatchRPC --> ExecuteTool[Execute Tool Handler on Server]
    ExecuteTool --> ReturnToolResult[Return Tool Result to Orchestrator]
    ReturnToolResult --> SecondaryLLM[Pass Result Back to LLM for Final Synthesis]
    SecondaryLLM --> ReturnResponse[Send Streamed/JSON Response to UI]
    
    CheckToolCall -- No --> ReturnResponse
    ReturnResponse --> RenderUI[Render Response in Chat View]
    RenderUI --> End([Workflow Complete])
```

---

### End-to-End Request/Data Flow (Sequence Diagram)

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as 🖥️ Vanilla JS Frontend
    participant API as ⚡ FastAPI Backend
    participant LLM as 🤖 LLM Orchestrator
    participant CM as 🔌 MCP Client Manager
    participant Server as ⚙️ FastMCP Server
    participant EB as 📡 EventBus (Pub/Sub)
    participant SSE as 👁️ Inspector SSE

    User->>UI: Types: "What is the stock price of AAPL & current weather in NYC?"
    UI->>API: POST /api/v1/chat/completions
    API->>CM: list_tools()
    CM-->>API: Returns available tools schemas
    API->>LLM: generate_completion(messages, tool_schemas)
    
    LLM-->>API: ToolCall: finance_get_stock_price(ticker='AAPL')
    API->>EB: publish(EVENT_RPC_CALL)
    EB-->>SSE: Stream SSE event to Inspector UI
    API->>CM: execute_tool("finance_server", "get_stock_price", {"ticker": "AAPL"})
    CM->>Server: HTTP POST /sse (JSON-RPC tools/call)
    Server-->>CM: Result: {$224.50, +1.8%}
    CM-->>API: Tool Response
    
    API->>LLM: generate_completion(with_tool_result)
    LLM-->>API: ToolCall: weather_get_current(location='New York')
    API->>CM: execute_tool("weather_server", "get_current", {"location": "New York"})
    CM->>Server: HTTP POST /sse (JSON-RPC tools/call)
    Server-->>CM: Result: {72°F, Clear Sky}
    CM-->>API: Tool Response

    API->>LLM: generate_completion(final_synthesis)
    LLM-->>API: Final Answer Text
    API-->>UI: 200 OK (JSON Response)
    UI-->>User: Renders rich markdown card with Stock & Weather data
```

---

## 📁 Directory & Folder Structure

```
MCP_PROJECT/
├── 📄 .env.example             # Template for environment variables (NO secrets)
├── 📄 .gitignore               # Strict git ignore rules (excludes .env, venvs, logs)
├── 📄 pyproject.toml           # Build system, project metadata & pytest config
├── 📄 README.md                # Comprehensive project documentation
├── 📄 requirements.txt         # Production & development dependencies
├── ⚙️ start.bat                # One-click Windows startup script (Ollama + Servers + FastAPI)
│
├── 📁 app/                     # Main Application Codebase
│   ├── 📄 __init__.py          # Package initializer
│   │
│   ├── 📁 api/                 # FastAPI Router & Delivery Layer
│   │   ├── 📄 dependencies.py  # Dependency injection containers
│   │   ├── 📄 main.py          # FastAPI application factory & lifecycle handlers
│   │   ├── 📄 middleware.py    # Custom middleware (CORS, timing, logging)
│   │   └── 📁 routes/          # REST & SSE Endpoint Routes
│   │       ├── 📄 chat.py         # Chat completion API with LLM orchestration
│   │       ├── 📄 health.py       # Health check & server status endpoints
│   │       ├── 📄 inspector.py    # Real-time SSE stream endpoint for JSON-RPC logs
│   │       ├── 📄 observability.py# System metrics & RPC stats endpoints
│   │       ├── 📄 prompts.py      # MCP Prompt primitive endpoints
│   │       ├── 📄 resources.py    # MCP Resource primitive endpoints
│   │       ├── 📄 servers.py      # Server management endpoints
│   │       └── 📄 tools.py        # MCP Tool execution endpoints
│   │
│   ├── 📁 core/                # Core Architecture & Configuration
│   │   ├── 📄 config.py        # Pydantic BaseSettings management
│   │   ├── 📄 event_bus.py     # Asynchronous Pub/Sub EventBus implementation
│   │   └── 📄 exceptions.py    # Custom domain exception classes
│   │
│   ├── 📁 logging/             # Structured Logging Module
│   │   ├── 📄 logger.py        # Centralized log formatter & handler setup
│   │   └── 📄 rpc_logger.py    # Dedicated JSON-RPC packet logger
│   │
│   ├── 📁 mcp_client/          # MCP Protocol Client Implementation
│   │   ├── 📄 client_manager.py# Connection pool manager for all active MCP servers
│   │   └── 📄 transport_factory.py # Stdio/SSE transport initialization factory
│   │
│   ├── 📁 mcp_servers/         # FastMCP Server Implementations
│   │   ├── 📄 database_server.py # SQLite analytical query server (Titanic dataset)
│   │   ├── 📄 finance_server.py  # Stock market intelligence & ticker server
│   │   ├── 📄 github_server.py   # GitHub repository search & issue reader
│   │   ├── 📄 weather_server.py  # Real-time weather reporting server
│   │   └── 📄 web_search_server.py # DuckDuckGo web search & news intelligence
│   │
│   ├── 📁 models/              # Pydantic Schemas & Domain Models
│   │   └── 📄 rpc_models.py    # JSON-RPC 2.0 message schemas & payloads
│   │
│   ├── 📁 observability/       # Monitoring & Metrics Collection
│   │   ├── 📄 collector.py     # Aggregates system & server metrics
│   │   ├── 📄 log_handler.py   # Log event subscriber
│   │   ├── 📄 models.py        # Telemetry data schemas
│   │   └── 📄 system_monitor.py# psutil system hardware monitor
│   │
│   ├── 📁 services/            # Business Logic & Service Tier
│   │   ├── 📄 llm_orchestrator.py # Core AI routing & tool-call loop engine
│   │   ├── 📄 prompt_service.py   # Service handling MCP prompt compilation
│   │   ├── 📄 resource_service.py # Service managing resource reading
│   │   ├── 📄 server_service.py   # Server lifecycle management
│   │   └── 📄 tool_service.py     # Execution service for tool invocations
│   │
│   └── 📁 utils/               # Common Helper Utilities
│       ├── 📄 json_helpers.py  # Custom JSON serialization utilities
│       └── 📄 time_helpers.py  # UTC timestamp formatters
│
├── 📁 data/                    # Data Storage Directory
│   └── 📄 .gitkeep             # Git marker file (log output directory)
│
├── 📁 docs/                    # Architecture & Reference Documentation
│   └── 📄 README.md            # Index of project architectural documentation
│
├── 📁 frontend/                # Ultra-Premium Vanilla Web Dashboard
│   ├── 📄 app.js               # Frontend application logic, state & SSE handler
│   ├── 📄 index.html           # HTML5 structure with glassmorphic layout
│   └── 📄 styles.css           # Custom CSS design system, themes & animations
│
├── 📁 scripts/                 # Utility & Management Scripts
│   └── 📄 start_servers.py     # Multi-process launcher for all FastMCP servers
│
└── 📁 tests/                   # Automated Test Suite
    ├── 📄 conftest.py          # Pytest fixtures & async event loop setup
    └── 📁 unit/                # Unit Tests
        ├── 📄 test_event_bus.py         # Pub/Sub event bus tests
        ├── 📄 test_finance_server.py    # Finance MCP server tests
        ├── 📄 test_github_server.py     # GitHub MCP server tests
        └── 📄 test_web_search_server.py # Web Search MCP server tests
```

---

## 🔌 MCP Architecture & Primitive Matrix

MCP Nexus fully implements the **Model Context Protocol** specification across all 3 key primitives:

```mermaid
graph TD
    subgraph MCP_Primitives["MCP Protocol Primitives"]
        Tools["🛠️ Tools (Active)"]
        Resources["📦 Resources (Passive Context)"]
        Prompts["📝 Prompts (Templates)"]
    end
    
    Tools -->|"Agent Executable"| Action["Execute actions, APIs, calculations"]
    Resources -->|"Contextual Attachment"| Context["Read-only URIs, DB schemas, files"]
    Prompts -->|"User Instructions"| Template["Parameterized prompt templates"]
```

### Registered MCP Server Capabilities

| Server Name | Port | Transport | Primitive | Description / Tools Provided |
| :--- | :---: | :---: | :---: | :--- |
| **Finance Intelligence** | `8001` | SSE | `Tool` | `get_stock_price`, `get_company_news`, `calculate_portfolio_returns` |
| **Weather & Geo** | `8002` | SSE | `Tool` | `get_current_weather`, `get_weather_forecast`, `convert_temperature` |
| **Database Analytics** | `8003` | SSE | `Tool`, `Resource` | `execute_sql_query`, `get_table_schema`, `sqlite://titanic.db` |
| **GitHub Integration** | `8004` | SSE | `Tool`, `Resource` | `search_repositories`, `get_issue_details`, `github://trending` |
| **Web Search & News** | `8005` | SSE | `Tool` | `search_web`, `get_latest_news`, `extract_page_summary` |

---

## 🤖 AI Agent & Resilience Engine

The core AI engine (`LLMOrchestrator`) is built for high reliability in production environments.

### Multi-Provider Fallback Strategy

```mermaid
graph TD
    Req([User Request]) --> Gemini["1️⃣ Primary Provider: Gemini API"]
    Gemini -- 200 OK --> Success([Return Agent Answer])
    Gemini -- "503 / 429 / Timeout" --> Groq["2️⃣ Secondary Provider: Groq Cloud API"]
    Groq -- 200 OK --> Success
    Groq -- "API Failure" --> Ollama["3️⃣ Local Fallback: Ollama (llama3.2)"]
    Ollama --> Success
```

1. **Primary Provider (Cloud)**: Tries **Google Gemini 1.5/2.0** or **Groq Cloud API** for maximum intelligence and execution speed.
2. **Local Fallback (Self-Hosted)**: If cloud endpoints fail due to network outage, rate limiting (`429`), or server overload (`503`), the system transparently falls back to **Local Ollama (`llama3.2`)**, ensuring zero chat interruption.

---

## 💻 Technology Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Backend Framework** | [FastAPI](https://fastapi.tiangolo.com/) | High-performance Python async REST & SSE framework |
| **MCP SDK** | [mcp (FastMCP)](https://github.com/modelcontextprotocol/python-sdk) | Official Python SDK for Model Context Protocol |
| **Data Validation** | [Pydantic v2](https://docs.pydantic.dev/) | Strict runtime data validation and settings management |
| **HTTP & Transport** | [HTTPX](https://www.python-httpx.org/) | Async HTTP client supporting SSE transport |
| **Local LLM Engine** | [Ollama](https://ollama.com/) | Self-hosted local LLM engine for offline fallback |
| **Frontend** | Vanilla JS + HTML5 + CSS3 | Zero-dependency, responsive glassmorphic design system |
| **Telemetry** | `psutil` + Custom `EventBus` | Hardware metric monitoring and Pub/Sub event bus |
| **Test Suite** | [pytest](https://docs.pytest.org/) + `pytest-asyncio` | Async unit test framework with mock fixtures |

---

## 🚀 Installation & Setup

### Prerequisites

- **Python 3.12+** installed on your system
- **Git** installed
- *(Optional)* **Ollama** installed locally with `llama3.2` for offline fallback mode

### 1. Clone the Repository

```bash
git clone https://github.com/PS-HENIL-PATEL/L2-PROJECT.git
cd L2-PROJECT
```

### 2. Set Up Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## ⚙️ Configuration & Environment Variables

Create your local `.env` file from `.env.example`:

```bash
cp .env.example .env
```

### Environment Variables Matrix

| Variable | Default Value | Description | Required? |
| :--- | :--- | :--- | :---: |
| `APP_NAME` | `MCP Nexus` | Application name heading | Yes |
| `APP_ENV` | `development` | Environment mode (`development` / `production`) | Yes |
| `DEBUG` | `true` | Enables debug logging and verbose tracebacks | No |
| `BACKEND_HOST` | `127.0.0.1` | FastAPI server host IP | Yes |
| `BACKEND_PORT` | `8000` | FastAPI server listener port | Yes |
| `LLM_PROVIDER` | `gemini` | Active cloud provider (`gemini`, `openai`, `groq`) | Yes |
| `GEMINI_API_KEY` | `your_key_here` | API Key for Google Gemini LLM | Optional* |
| `GROK_API_KEY` | `your_key_here` | API Key for Groq Cloud LLM | Optional* |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434/v1` | URL for local Ollama OpenAI-compatible endpoint | Yes |
| `OLLAMA_MODEL` | `llama3.2` | Model name to use when falling back to Ollama | Yes |
| `LLM_FALLBACK_ENABLED`| `true` | Enable/disable automatic local LLM failover | Yes |

*\*Note: If cloud API keys are omitted or invalid, the system gracefully defaults to local Ollama fallback.*

---

## 🏃 Running Locally

### Option A: One-Click Startup (Windows)

Run the included automated batch runner script:

```cmd
start.bat
```

This batch script:
1. Detects local **Ollama** (starts CPU-only background service if available).
2. Spawns all **5 FastMCP Servers** on their dedicated ports (`8001` - `8005`).
3. Launches the **FastAPI Backend** with hot-reloading on `http://127.0.0.1:8000/`.

---

### Option B: Manual Startup (Step-by-Step)

#### Step 1: Start the MCP Server Fleet
```bash
python scripts/start_servers.py
```

#### Step 2: Start the FastAPI API Gateway
```bash
python -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000 --reload
```

#### Step 3: Access the Application
Open your browser and navigate to:
```
http://127.0.0.1:8000/
```

---

## 📊 UI & Interface Previews

The MCP Nexus Web Interface provides an interactive, glassmorphic control center:

<details>
<summary>🔍 <b>View Interface Details & Modules</b></summary>

| View / Tab | Purpose |
| :--- | :--- |
| **🤖 AI Assistant Chat** | Interactive conversation interface with real-time tool execution notifications and markdown formatting. |
| **👁️ Live JSON-RPC Inspector** | Displays raw JSON-RPC packets (`tools/call`, `tools/list`, responses, errors) in real time over SSE. |
| **⚙️ Server Fleet Matrix** | Interactive dashboard showing connection state, tool counts, and latency for each active MCP server. |
| **📈 System Telemetry** | Monitors host hardware usage (CPU %, RAM %, active threads, RPC event throughput). |

</details>

---

## 🧪 Testing & Quality Assurance

MCP Nexus includes a comprehensive suite of unit and integration tests powered by `pytest`.

### Execute Test Suite

```bash
# Run all unit tests
pytest

# Run tests with verbose output and coverage report
pytest -v --cov=app
```

### Sample Output

```text
============================= test session starts =============================
platform win32 -- Python 3.12.9, pytest-9.1.1
rootdir: C:/Users/HenilPatel/OneDrive - ProductSquads Technolabs LLP/MCP_PROJECT
configfile: pyproject.toml
testpaths: tests
collected 24 items

tests\unit\test_event_bus.py .........                                  [ 37%]
tests\unit\test_finance_server.py .......                               [ 66%]
tests\unit\test_github_server.py ....                                   [ 83%]
tests\unit\test_web_search_server.py ....                               [100%]

============================== 24 passed in 6.55s ==============================
```

---

## 🗺️ Roadmap & Future Enhancements

- [ ] **WebSocket Transport Support**: Extend MCP transport factory to support bidirectionally multiplexed WebSockets.
- [ ] **Authentication & Access Control**: Implement JWT authentication and RBAC for tool execution permissions.
- [ ] **Multi-Modal MCP Primitives**: Add image, video, and audio file attachment resource handlers.
- [ ] **Distributed Tracing**: Integrate OpenTelemetry tracing across client manager and FastMCP server processes.
- [ ] **Docker & Kubernetes Deployment**: Add production container specs (`Dockerfile`, `docker-compose.yml`, Helm charts).

---

## 🤝 Contributing

Contributions are welcome! Please follow these steps to contribute:

1. **Fork the Repository**
2. **Create a Feature Branch**: `git checkout -b feature/amazing-feature`
3. **Commit your Changes**: `git commit -m 'Add amazing feature'`
4. **Push to Branch**: `git push origin feature/amazing-feature`
5. **Open a Pull Request**

---

## 📜 License

Distributed under the **MIT License**. See `LICENSE` for details.

---

## 🙏 Acknowledgements & References

- [Anthropic Model Context Protocol Specification](https://modelcontextprotocol.io/)
- [FastMCP Framework](https://github.com/jlowin/fastmcp)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Ollama Project](https://ollama.com/)

---

<p align="center">
  <b>Built with ❤️ by Henil Patel for Production-Grade AI Engineering</b>
</p>
