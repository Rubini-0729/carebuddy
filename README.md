# CareBuddy - Secure Health & Medication AI Concierge

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Cloud%20Run-blue?logo=googlecloud)](https://carebuddy-753092218947.us-central1.run.app)

🌐 **Live App:** https://carebuddy-753092218947.us-central1.run.app

![CareBuddy Demo](docs/carebuddy_demo_screenshot.png)

CareBuddy is a safe, secure, and user-centric personal health concierge agent designed to simplify medication tracking, monitor wellness symptoms, and check for drug-drug interactions. By keeping all user data locally on their system, encrypting Personal Health Information (PHI) at rest, and generating a security audit log, CareBuddy shows how AI agents can protect user privacy.

This project is built for the **Concierge Agents** track of the Kaggle AI Agents course capstone.

---

## Architecture Overview

CareBuddy uses a high-efficiency multi-agent architecture powered by Google's Agent Development Kit (ADK) 2.0 and the Model Context Protocol (MCP) server standard.

```mermaid
graph TD
    User([User]) <-->|Web UI / CLI| App[FastAPI App / CLI]
    App <-->|Chat API / Async Session| ADK[Google ADK 2.0 Runner]
    
    subgraph Multi-Agent System
        ADK --> Supervisor[CareBuddy Supervisor Agent]
        Supervisor <--> MedCoordinator[Medication Coordinator Agent]
        Supervisor <--> SymptomAdvisor[Symptom Advisor Agent]
    end

    MedCoordinator & SymptomAdvisor & Supervisor <-->|MCP Client Session| MCPServer[Custom MCP Server]
    
    subgraph Secure Data Layer
        MCPServer <-->|Encrypted Read/Write| SecureDB[(Secure SQLite DB)]
        SecureDB -.->|AES-256 Fernet| PHI[Encrypted PHI: Meds & Symptoms]
        SecureDB -.->|AES-256 Fernet| AuditLogs[Encrypted Privacy Audit Logs]
        SecureDB -.->|Plaintext| Interactions[Drug Interactions Seed Table]
    end
```

### Flow description:
1. **User Interaction:** The user interacts via the **Web Dashboard** (or terminal-based **CLI**).
2. **Multi-Agent Orchestration (ADK):** The FastAPI app uses Google ADK 2.0 to run the supervisor agent (`CareBuddySupervisor`). Based on user intent, it delegates to the `MedicationCoordinator` or `SymptomAdvisor`.
3. **Custom MCP Server:** The agents call tools exposed by our local python MCP server (`health_mcp_server.py`) using `stdio` transport. The server runs as a persistent background process.
4. **Secure Data Layer:** The MCP server reads and writes to the local SQLite database. Sensitive personal details (medication names, symptom descriptions, and database operations) are encrypted using AES-256 before insertion and decrypted only when retrieved by the agent.

---

## Demonstration of Key Course Concepts

In accordance with course requirements, CareBuddy demonstrates four core concepts:

| Course Concept | Where to Find in Code | Implementation Details |
| :--- | :--- | :--- |
| **Agent / Multi-agent system (ADK)** | [agents.py](file:///c:/kaggle/agents.py) | Configures a cooperative multi-agent graph (Supervisor, Medication Coordinator, Symptom Advisor) utilizing `google-adk` v2.0 and Gemini models. |
| **MCP Server** | [health_mcp_server.py](file:///c:/kaggle/health_mcp_server.py) | A custom Model Context Protocol server exposing database CRUD functions, interaction checks, and audit trails using the high-level Python `mcp` SDK. |
| **Security features** | [secure_db.py](file:///c:/kaggle/secure_db.py) | Implements AES-256 (Fernet symmetric encryption) to encrypt PHI in SQLite at rest. Implements encrypted security audit logs of all agent data reads/writes. |
| **Agent skills** | [carebuddy_cli.py](file:///c:/kaggle/carebuddy_cli.py) | A fully featured command-line interface allowing users to run the agent, view logs, query meds, and spin up the dashboard. |

---

## Project Structure

- [secure_db.py](file:///c:/kaggle/secure_db.py) - SQLite database creation, seeding, AES-256 encryption/decryption, and audit logs.
- [health_mcp_server.py](file:///c:/kaggle/health_mcp_server.py) - FastMCP server wrapping database tools for the AI agents.
- [agents.py](file:///c:/kaggle/agents.py) - ADK agent system definitions and persistent MCP Client connection wrapper.
- [app.py](file:///c:/kaggle/app.py) - FastAPI backend running ADK runner sessions and exposing REST endpoints for the UI.
- [carebuddy_cli.py](file:///c:/kaggle/carebuddy_cli.py) - Command line interface for offline usage.
- [templates/index.html](file:///c:/kaggle/templates/index.html) - Main dashboard HTML.
- [static/css/styles.css](file:///c:/kaggle/static/css/styles.css) - Custom vanilla CSS styles featuring glassmorphic panels and dark theme.
- [static/js/app.js](file:///c:/kaggle/static/js/app.js) - Script for chat bubble animation and dashboard live updates.
- [test_carebuddy.py](file:///c:/kaggle/test_carebuddy.py) - Automated tests verifying database encryption and agent tool mapping.

---

## Setup & Running Instructions

### 1. Prerequisites
- **Python 3.10+** (verified on Python 3.13.7)
- **Gemini API Key** (required to run the ADK agents)

### 2. Installation
Clone the repository, navigate to the directory, and set up the virtual environment:

```bash
# 1. Create a virtual environment
python -m venv .venv

# 2. Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (CMD):
.venv\Scripts\activate.bat
# Linux/macOS:
source .venv/bin/activate

# 3. Install packages
pip install google-adk mcp flask cryptography pydantic uvicorn fastapi python-dotenv
```

### 3. Environment Configuration
Create a `.env` file at the root of the project and add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

### 4. Running Verification Tests
Execute the test suite to ensure database encryption and agent setups are functioning:

```bash
python -m unittest test_carebuddy.py
```

### 5. Running the Web Dashboard
Launch the web server using the CLI:

```bash
python carebuddy_cli.py --serve
```
Open your browser and navigate to `http://127.0.0.1:5000` to interact with CareBuddy.

### 6. Using the CLI
Alternatively, run commands directly in the terminal:

```bash
# Initialize/reset the database
python carebuddy_cli.py --init

# Chat with CareBuddy
python carebuddy_cli.py --chat "Add Metformin 500mg once daily to my record"

# View active medications (decrypted)
python carebuddy_cli.py --meds

# View logged symptoms (decrypted)
python carebuddy_cli.py --symptoms

# View database access logs (security verification)
python carebuddy_cli.py --audit
```

---

## Medical & Security Disclaimer
1. **No Medical Advice:** CareBuddy is an AI wellness coordinator. It does not provide medical diagnoses or treatment recommendations. For severe symptoms, always consult a licensed doctor.
2. **Local Security:** All data encryption keys are stored locally on the host machine. If you delete or lose the `.env` file or encryption keys, your local data cannot be recovered.

---

## Key Features (v2 — Profiles & Advanced Security)

### 🔐 Secure Multi-User Profiles
- Any number of patients can create a personal profile on a single CareBuddy installation (e.g., Mom, Dad, Alice, Bob).
- Each profile is locked behind a **4-digit Security PIN** stored as a **PBKDF2-HMAC-SHA256 hash** with a unique cryptographic salt per user.
- Sensitive profile fields (Full Name, Date of Birth, Blood Type, Allergies, Emergency Contact, Medical History) are encrypted with **AES-256 Fernet** at rest.

### 🆘 Emergency SOS Medical Card
- Accessible from the lock screen *without a PIN* — for use by first responders in emergencies.
- Instantly displays Blood Type, Allergies, Chronic Conditions, and Emergency Contact.
- All SOS accesses are audit-logged with timestamp for compliance.

### 💊 Medication Adherence Checklist
- A **"Take"** button on each medication card allows patients to check off a dose as taken for the day.
- Each check-in is recorded in the Symptom/Wellness Log and highlighted on the medication card.

### 🛡️ Full Data Separation
- All medication, symptom, and audit log records are partitioned by username at the database query level.
- Profile A can never see or access Profile B's data.
- Python `contextvars.ContextVar` ensures user context is correctly propagated through async ADK runner tasks and MCP tool calls without leaking between concurrent requests.
