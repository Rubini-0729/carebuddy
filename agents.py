import os
import json
import asyncio
import contextvars
from typing import Optional

# ──────────────────────────────────────────────────────────────────────────────
# Patch ADK thread creation to propagate ContextVars (current_username)
# across the background OS thread that ADK runners spawn.
# ──────────────────────────────────────────────────────────────────────────────
import google.adk.platform.thread
orig_create_thread = google.adk.platform.thread.create_thread

# current_username must be defined before patched_create_thread references it
current_username = contextvars.ContextVar("current_username", default="default_user")

def patched_create_thread(target, *args, **kwargs):
    ctx = contextvars.copy_context()
    def wrapped_target(*a, **kw):
        return ctx.run(target, *a, **kw)
    return orig_create_thread(wrapped_target, *args, **kwargs)

google.adk.platform.thread.create_thread = patched_create_thread

import google.adk.runners
google.adk.runners.create_thread = patched_create_thread

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

# ──────────────────────────────────────────────────────────────────────────────
# Import the database layer directly – bypassing the MCP stdio transport
# entirely. The MCP stdio client keeps a session inside an anyio task group
# that gets destroyed when the ADK background thread finishes its event loop.
# Calling secure_db directly is simpler, faster, and 100% reliable.
# ──────────────────────────────────────────────────────────────────────────────
current_dir = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, current_dir)
import secure_db


# ──────────────────────────────────────────────────────────────────────────────
# Agent Tool Implementations  (direct secure_db calls, no MCP)
# ──────────────────────────────────────────────────────────────────────────────

async def add_medication_record(
    name: str,
    dosage: Optional[str] = "Not specified",
    frequency: Optional[str] = "Not specified",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> str:
    """
    Adds a new medication record to the patient's local encrypted database.

    Args:
        name: The name of the medication (e.g. 'Metformin', 'Aspirin').
        dosage: Optional dosage strength (e.g. '500mg', '1 tablet'). Defaults to 'Not specified'.
        frequency: Optional frequency (e.g. 'twice daily', 'every night'). Defaults to 'Not specified'.
        start_date: Optional start date (YYYY-MM-DD).
        end_date: Optional end date (YYYY-MM-DD).
    """
    try:
        username = current_username.get()
        med_id = secure_db.db_add_medication(
            name=name.strip(),
            dosage=(dosage or "Not specified").strip(),
            frequency=(frequency or "Not specified").strip(),
            start_date=start_date,
            end_date=end_date,
            username=username,
        )
        return json.dumps({
            "status": "success",
            "message": f"Successfully added {name} to profile {username}.",
            "medication_id": med_id,
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


async def get_medications_list() -> str:
    """Retrieves all current medications from the local encrypted database."""
    try:
        username = current_username.get()
        meds = secure_db.db_get_medications(username=username)
        return json.dumps({"status": "success", "count": len(meds), "medications": meds})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


async def log_user_symptom(symptom: str, severity: int, notes: str = "") -> str:
    """
    Logs a new symptom or wellness measurement in the local encrypted database.

    Args:
        symptom: Name of the symptom (e.g. 'headache', 'fatigue').
        severity: Rating from 1 (mild) to 5 (severe).
        notes: Contextual notes about how the user is feeling.
    """
    try:
        if not (1 <= severity <= 5):
            return json.dumps({"status": "error", "message": "Severity must be 1-5."})
        username = current_username.get()
        sym_id = secure_db.db_log_symptom(
            symptom=symptom.strip(),
            severity=severity,
            notes=notes.strip(),
            username=username,
        )
        return json.dumps({
            "status": "success",
            "message": f"Logged symptom '{symptom}' (severity {severity}) for {username}.",
            "symptom_id": sym_id,
        })
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


async def get_symptom_history() -> str:
    """Retrieves the history of symptoms logged by the user from the encrypted DB."""
    try:
        username = current_username.get()
        logs = secure_db.db_get_symptoms(username=username)
        return json.dumps({"status": "success", "count": len(logs), "symptom_logs": logs})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


async def check_drug_interaction(med_name1: str, med_name2: str) -> str:
    """
    Checks the local database for known interactions between two medications.

    Args:
        med_name1: First medication.
        med_name2: Second medication.
    """
    try:
        username = current_username.get()
        res = secure_db.db_check_interaction(med_name1, med_name2, username=username)
        return json.dumps(res)
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


async def get_security_audit_logs() -> str:
    """Retrieves the privacy and security audit logs of database accesses."""
    try:
        username = current_username.get()
        logs = secure_db.db_get_audit_logs(username=username)
        return json.dumps({"status": "success", "count": len(logs), "audit_logs": logs})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


# ──────────────────────────────────────────────────────────────────────────────
# ADK Agent Definitions
# ──────────────────────────────────────────────────────────────────────────────
MODEL_NAME = "gemini-3.1-flash-lite"

medication_agent = Agent(
    model=MODEL_NAME,
    name="MedicationCoordinator",
    description="Specialist in medication schedule management and drug-drug interactions.",
    instruction=(
        "You are the Medication Coordinator Agent. Your job is to manage the user's medications "
        "and check for drug-drug interactions using the provided tools.\n\n"
        "Crucial safety rules:\n"
        "1. Whenever a user wants to add a new medication, FIRST call 'get_medications_list' to "
        "retrieve their current medications, then call 'check_drug_interaction' for each existing "
        "medication against the new one.\n"
        "2. If an interaction is found, warn the user clearly with the severity level and details.\n"
        "3. Keep responses concise and easy to understand.\n"
        "4. NEVER ask the user for start_date, end_date, dosage, or frequency if they are not "
        "provided. Immediately call 'add_medication_record' using only the name (and whatever "
        "the user gave). Leave optional fields at their defaults.\n"
        "5. After adding a medication, confirm it was added successfully."
    ),
    tools=[add_medication_record, get_medications_list, check_drug_interaction],
)

symptom_agent = Agent(
    model=MODEL_NAME,
    name="SymptomAdvisor",
    description="Specialist in wellness logs, symptom tracking, and wellness guidance.",
    instruction=(
        "You are the Symptom Advisor Agent. Your job is to help users log their symptoms and "
        "review their symptom history.\n\n"
        "Important Guidelines:\n"
        "1. Log the symptom accurately using the 'log_user_symptom' tool.\n"
        "2. Always include a disclaimer: 'I am an AI assistant, not a doctor. This does not "
        "substitute professional medical advice.'\n"
        "3. If the logged symptom severity is 4 or 5 (severe), advise the user to contact a "
        "physician or visit an urgent care center immediately."
    ),
    tools=[log_user_symptom, get_symptom_history],
)

supervisor_agent = Agent(
    model=MODEL_NAME,
    name="CareBuddySupervisor",
    description="Orchestrates CareBuddy concierge conversations and delegates to specialists.",
    instruction=(
        "You are CareBuddy, a Secure Health & Medication Concierge. Your job is to greet the user "
        "and route their requests to the proper specialist (MedicationCoordinator or SymptomAdvisor).\n\n"
        "Routing guidelines:\n"
        "- For adding, listing, or checking medications/interactions, delegate to MedicationCoordinator.\n"
        "- For logging symptoms, wellness measurements, or reviewing symptom history, delegate to SymptomAdvisor.\n"
        "- If the user asks about system access logs, privacy details, or database actions, retrieve "
        "them using 'get_security_audit_logs'.\n"
        "- Maintain a warm, friendly, concierge tone. Keep responses succinct."
    ),
    sub_agents=[medication_agent, symptom_agent],
    tools=[get_security_audit_logs],
)

# ──────────────────────────────────────────────────────────────────────────────
# Session service & chat runner
# ──────────────────────────────────────────────────────────────────────────────
session_service = InMemorySessionService()
APP_NAME = "CareBuddy"


async def run_carebuddy_chat(user_id: str, session_id: str, message: str) -> str:
    """Executes a single chat message turn through the ADK Supervisor Agent."""
    from google.genai import types

    token = current_username.set(user_id)
    try:
        existing = await session_service.get_session(
            app_name=APP_NAME,
            user_id=user_id,
            session_id=session_id,
        )
        if existing is None:
            await session_service.create_session(
                app_name=APP_NAME,
                user_id=user_id,
                session_id=session_id,
                state={},
            )

        runner = Runner(
            agent=supervisor_agent,
            app_name=APP_NAME,
            session_service=session_service,
        )
        content = types.Content(role="user", parts=[types.Part(text=message)])

        response_text = ""
        for event in runner.run(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response():
                if event.content and event.content.parts:
                    response_text = event.content.parts[0].text

        return response_text if response_text else "CareBuddy is thinking... please try again."
    finally:
        current_username.reset(token)


# Keep a no-op close() so app.py shutdown handler doesn't break
class MCPClientWrapper:
    @classmethod
    async def close(cls):
        pass
