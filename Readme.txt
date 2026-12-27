================================================================================
AGENTIC AI STUDENT SURVEY SYSTEM (SWE 645 EXTRA CREDIT)
================================================================================

Author: Akarsh Reddy Sattu
Course: SWE 645 - Component-Based Software Development (George Mason University)

An agentic AI extension of the Student Campus Visit Survey application. Users
can manage surveys through traditional CRUD forms or through a natural-language
AI Survey Assistant chat interface powered by LangGraph, Google Gemini, and
FastMCP, deployed across four pods on Kubernetes via Helm.


--------------------------------------------------------------------------------
1. ARCHITECTURE OVERVIEW
--------------------------------------------------------------------------------

User Browser
   |
   v
Pod 1: React Frontend + Nginx (:80)
   |-- /api/*   --> Pod 3: FastAPI REST + FastMCP Server (:8000) --> Pod 4: MySQL 8.0 (:3306)
   |-- /agent/* --> Pod 2: LangGraph Agent Service (:8001)
                         |-- LLM Reasoning --> Google Gemini API (gemini-3.5-flash-lite)
                         |-- Tool Calls    --> FastMCP Streamable HTTP (/mcp on Pod 3)

- Frontend (frontend/):
  React + Vite SPA served by Nginx. Includes the AI Survey Assistant chat tab
  (with required-field guidance, clickable sample prompts, confirmation buttons,
  and live MCP tool logs) alongside the New Survey and All Surveys tabs.

- Agent Service (agent/):
  Standalone Python FastAPI + LangGraph microservice exposing POST /agent/query,
  GET /agent/health, and POST /agent/reset/{session_id}. Orchestrates intent
  classification, multi-turn intake, human-in-the-loop confirmations, and MCP
  tool execution.

- Backend + MCP Server (backend/):
  FastAPI + SQLModel backend reusing shared CRUD logic (app/crud.py) across both
  REST endpoints (/api/surveys) and a mounted FastMCP Streamable HTTP tool
  server (/mcp).

- Database & Deployment (helm/):
  In-cluster MySQL 8.0 pod (or external Amazon RDS), containerized with Docker
  and deployed using a Helm chart with Kubernetes Secrets for database
  credentials and LLM API keys.


--------------------------------------------------------------------------------
2. PROJECT STRUCTURE
--------------------------------------------------------------------------------

swe645-hw4/
|-- backend/
|   |-- app/
|   |   |-- crud.py          (Shared SQLModel CRUD & search operations)
|   |   |-- database.py      (DB engine, retry startup init, session provider)
|   |   |-- main.py          (FastAPI REST endpoints + mounted FastMCP /mcp)
|   |   |-- mcp_server.py    (6 FastMCP tools with docstrings & JSON outputs)
|   |   |-- models.py        (SQLModel table and Pydantic validation schemas)
|   |-- Dockerfile
|   |-- requirements.txt
|-- agent/
|   |-- app/
|   |   |-- graph.py         (LangGraph StateGraph: CRUD branches + confirm)
|   |   |-- llm.py           (LLM factory for Gemini/OpenAI + JSON helpers)
|   |   |-- main.py          (FastAPI service exposing /agent/query & health)
|   |   |-- mcp_client.py    (Async FastMCP Streamable HTTP client)
|   |   |-- state.py         (Typed per-session AgentState schema)
|   |-- Dockerfile
|   |-- requirements.txt
|-- frontend/
|   |-- src/
|   |   |-- components/
|   |   |   |-- AiAssistant.jsx  (Chat UI, guidance, confirm bar, tool logs)
|   |   |   |-- SurveyForm.jsx   (Traditional survey create/edit form)
|   |   |   |-- SurveyList.jsx   (Survey table view)
|   |   |-- api.js               (REST /api and Agent /agent fetch client)
|   |   |-- App.jsx              (Top-level navigation and state)
|   |   |-- styles.css           (Application & chat UI styling)
|   |-- Dockerfile
|   |-- nginx.conf.template      (Reverse proxy for /api/ and /agent/)
|   |-- vite.config.js           (Local dev proxy config)
|-- helm/
|   |-- student-survey/
|   |   |-- Chart.yaml
|   |   |-- values.yaml
|   |   |-- templates/
|   |       |-- agent.yaml       (Pod 2: LangGraph Agent Deployment + Service)
|   |       |-- backend.yaml     (Pod 3: FastAPI/MCP Deployment + Service)
|   |       |-- frontend.yaml    (Pod 1: React/Nginx Deployment + Service)
|   |       |-- mysql.yaml       (Pod 4: In-cluster MySQL Deployment + Service)
|   |       |-- secret.yaml      (Kubernetes Secrets: DB URL + LLM API keys)
|   |       |-- NOTES.txt
|   |-- values-local.yaml        (Local Docker Desktop Kubernetes overrides)
|-- docker-compose.yml
|-- README.md


--------------------------------------------------------------------------------
3. FASTMCP TOOLS (/mcp)
--------------------------------------------------------------------------------

All six tools reuse backend/app/crud.py and return structured JSON responses:

1. create_survey
   Validates all 12 required survey fields and creates a new record.

2. list_surveys
   Retrieves all stored surveys and total count.

3. get_survey_by_id
   Fetches a single survey by numeric survey_id.

4. search_surveys
   Filters surveys by name, liked_most, interest_source, recommendation,
   date_from, date_to, city, or state.

5. update_survey
   Partially updates one or more fields on an existing survey by survey_id.

6. delete_survey
   Permanently deletes a survey by survey_id and returns a snapshot of the
   deleted record.

Verifying Tools with MCP Inspector:
With the backend running on port 8000, run:
  npx @modelcontextprotocol/inspector
Connect using Transport Type: Streamable HTTP and URL: http://localhost:8000/mcp
Then open the Tools tab to inspect and execute all 6 tools.


--------------------------------------------------------------------------------
4. LANGGRAPH WORKFLOW & SAFETY POLICY
--------------------------------------------------------------------------------

The agent workflow (agent/app/graph.py) uses a typed StateGraph with per-session
state (session_id, messages, intent, active_flow, draft_survey, missing_fields,
target_survey_id, pending_changes, pending_action, confirmation, tool_calls_log,
and tool_outputs):

1. Create (Multi-Turn Intake + Confirmation):
   Extracts provided fields from natural language into draft_survey, checks all
   12 required fields, asks follow-up questions for missing fields, displays a
   complete summary, and calls create_survey only after explicit confirmation.

2. Read / Analytics:
   Routes natural-language queries (e.g., "Show all students who liked dorms" or
   "How many students are unlikely to recommend the school?") to list_surveys,
   get_survey_by_id, or search_surveys and formats a grounded response.

3. Update (Lookup + Diff + Confirmation):
   Resolves the target survey (prompting for disambiguation if multiple records
   match), displays old vs. new field values, and calls update_survey only after
   user approval.

4. Delete (Mandatory Safety Policy):
   Looks up the target survey, displays full survey details (including name and
   submission date), requires explicit confirmation, and calls delete_survey
   only after approval.


--------------------------------------------------------------------------------
5. RUNNING LOCALLY (DEVELOPMENT)
--------------------------------------------------------------------------------

Prerequisites:
- Python 3.11+
- Node.js 20+
- Google Gemini API key (or OpenAI API key)

Step 1 - Start Backend + FastMCP Server (Port 8000):
  cd backend
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  uvicorn app.main:app --reload --port 8000

Step 2 - Configure & Start LangGraph Agent (Port 8001):
Create agent/.env (excluded from version control):
  LLM_PROVIDER=gemini
  LLM_MODEL=gemini-3.5-flash-lite
  GEMINI_API_KEY=your-gemini-api-key
  MCP_SERVER_URL=http://localhost:8000/mcp

(To use OpenAI instead, set LLM_PROVIDER=openai, LLM_MODEL=gpt-4o-mini,
and OPENAI_API_KEY=your-openai-api-key.)

Then run:
  cd agent
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  uvicorn app.main:app --reload --port 8001

Step 3 - Start React Frontend (Port 5173):
  cd frontend
  npm install
  npm run dev

Open http://localhost:5173 in your browser.


--------------------------------------------------------------------------------
6. RUNNING WITH DOCKER COMPOSE
--------------------------------------------------------------------------------

Ensure agent/.env contains your API key, then run from the repository root:
  docker compose up --build

Open http://localhost:8080 in your browser.


--------------------------------------------------------------------------------
7. DEPLOYING TO KUBERNETES WITH HELM
--------------------------------------------------------------------------------

Prerequisites:
- Docker Desktop with Kubernetes enabled (kubectl config use-context docker-desktop)
- Helm v3 (helm version)

Step 1 - Build Local Docker Images:
  docker build -t student-survey-backend:2.0 ./backend
  docker build -t student-survey-agent:2.0 ./agent
  docker build -t student-survey-frontend:2.0 ./frontend

Step 2 - Lint & Deploy with Helm:
Pass your API key at deploy time so secrets are never stored in source files:
  helm lint helm/student-survey

  helm upgrade --install student-survey helm/student-survey ^
    -f helm/values-local.yaml ^
    --set llm.geminiApiKey="YOUR_GEMINI_API_KEY"

(In PowerShell, replace ^ with ` for multi-line commands, or run on one line.)

Step 3 - Verify All 4 Pods & Access the App:
  kubectl get pods
  kubectl get svc

Wait until all four pods (student-survey-frontend, student-survey-agent,
student-survey-backend, and student-survey-mysql) report 1/1 Running, then open
http://localhost (or run: kubectl port-forward svc/student-survey-frontend 8080:80
and open http://localhost:8080).

Uninstall:
  helm uninstall student-survey


--------------------------------------------------------------------------------
8. EXAMPLE PROMPTS TO TRY
--------------------------------------------------------------------------------

- Create:    "Create a survey for Jane Smith. She liked atmosphere and sports.
              She heard about the university from friends."
- Read:      "Show all surveys where students liked dorm rooms."
- Analytics: "How many students are unlikely to recommend the school?"
- Update:    "Change John Doe's recommendation to Likely."
- Delete:    "Delete John Doe's survey."