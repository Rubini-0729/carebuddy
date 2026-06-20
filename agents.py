import os
import asyncio
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

# Path to python executable in virtual env and the mcp server script
current_dir = os.path.dirname(os.path.abspath(__file__))
PYTHON_PATH = os.path.join(current_dir, ".venv", "Scripts", "python.exe")
SERVER_SCRIPT = os.path.join(current_dir, "health_mcp_server.py")

class MCPClientWrapper:
    """Manages the connection to the custom local MCP Server."""
    _session = None
    _stack = None
    _lock = asyncio.Lock()

    @classmethod
    async def get_session(cls):
        async with cls._lock:
            if cls._session is None:
                cls._stack = AsyncExitStack()
                server_params = StdioServerParameters(
                    command=PYTHON_PATH,
                    args=[SERVER_SCRIPT],
                    env=os.environ.copy()
                )
                try:
                    # Start the stdio transport connection
                    transport = await cls._stack.enter_async_context(stdio_client(server_params))
                    # Initialize ClientSession
                    cls._session = await cls._stack.enter_async_context(ClientSession(transport[0], transport[1]))
                    # Initialize protocol handshake
                    await cls._session.initialize()
                except Exception as e:
                    await cls.close()
                    raise RuntimeError(f"Failed to connect to MCP Server: {e}")
            return cls._session

    @classmethod
    async def close(cls):
        if cls._stack:
            try:
                await cls._stack.aclose()
            except Exception:
                pass
            cls._session = None
            cls._stack = None

async def call_mcp_tool(tool_name: str, arguments: dict = None) -> str:
    """Helper to run a tool on the local MCP server."""
    try:
        session = await MCPClientWrapper.get_session()
        response = await session.call_tool(tool_name, arguments or {})
        if response.content:
            return response.content[0].text
        return "No response content."
    except Exception as e:
        return f"Error executing tool {tool_name} via MCP: {str(e)}"

# Define Agent Tools (wrappers calling MCP Server)
async def add_medication_record(name: str, dosage: str, frequency: str, start_date: str = None, end_date: str = None) -> str:
    """
    Adds a new medication record to the patient's local encrypted database.
    
    Args:
        name: The name of the medication (e.g. 'Metformin', 'Aspirin').
        dosage: The dosage strength (e.g. '500mg', '1 tablet').
        frequency: How often it is taken (e.g. 'twice daily', 'every night').
        start_date: Start date (YYYY-MM-DD).
        end_date: End date (YYYY-MM-DD).
    """
    return await call_mcp_tool("add_medication_record", {
        "name": name,
        "dosage": dosage,
        "frequency": frequency,
        "start_date": start_date,
        "end_date": end_date
    })

async def get_medications_list() -> str:
    """Retrieves all current medications from the local encrypted database."""
    return await call_mcp_tool("get_medications_list")

async def log_user_symptom(symptom: str, severity: int, notes: str = "") -> str:
    """
    Logs a new symptom or wellness measurement in the local encrypted database.
    
    Args:
        symptom: Name of the symptom (e.g. 'headache', 'fatigue').
        severity: Rating from 1 (mild) to 5 (severe).
        notes: Contextual notes about how the user is feeling.
    """
    return await call_mcp_tool("log_user_symptom", {
        "symptom": symptom,
        "severity": severity,
        "notes": notes
    })

async def get_symptom_history() -> str:
    """Retrieves the history of symptoms logged by the user from the encrypted DB."""
    return await call_mcp_tool("get_symptom_history")

async def check_drug_interaction(med_name1: str, med_name2: str) -> str:
    """
    Checks the local database for known interactions between two medications.
    
    Args:
        med_name1: First medication.
        med_name2: Second medication.
    """
    return await call_mcp_tool("check_drug_interaction", {
        "med_name1": med_name1,
        "med_name2": med_name2
    })

async def get_security_audit_logs() -> str:
    """Retrieves the privacy and security audit logs of database accesses."""
    return await call_mcp_tool("get_security_audit_logs")


# Initialize ADK Agents
# We use gemini-2.5-flash as the primary LLM model
MODEL_NAME = "gemini-2.5-flash"

medication_agent = Agent(
    model=MODEL_NAME,
    name="MedicationCoordinator",
    description="Specialist in medication schedule management and drug-drug interactions.",
    instruction=(
        "You are the Medication Coordinator Agent. Your job is to manage the user's medications "
        "and check for drug-drug interactions using the provided tools.\n\n"
        "Crucial safety rules:\n"
        "1. Whenever a user wants to add a new medication, you MUST check if it interacts with "
        "their existing medications by running the 'check_drug_interaction' tool for each active medication.\n"
        "2. If an interaction is found, warn the user clearly with the severity level and details.\n"
        "3. Keep instructions concise and easy to understand."
    ),
    tools=[add_medication_record, get_medications_list, check_drug_interaction]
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
        "2. Always include a disclaimer: 'I am an AI assistant, not a doctor. This does not substitute professional medical advice.'\n"
        "3. If the logged symptom severity is 4 or 5 (severe), advise the user to contact a physician or visit an urgent care center immediately."
    ),
    tools=[log_user_symptom, get_symptom_history]
)

supervisor_agent = Agent(
    model=MODEL_NAME,
    name="CareBuddySupervisor",
    description="Orchestrates CareBuddy concierge conversations and delegates to specialists.",
    instruction=(
        "You are CareBuddy, a Secure Health & Medication Concierge. Your job is to greet the user "
        "and route their requests to the proper specialist (MedicationCoordinator or SymptomAdvisor).\n\n"
        "Routing guidelines:\n"
        "- For adding, listing, or checking medications/interactions, delegate or consult MedicationCoordinator.\n"
        "- For logging symptoms, wellness measurements, or reviewing symptom history, delegate to SymptomAdvisor.\n"
        "- If the user asks about system access logs, privacy details, or database actions, retrieve them using 'get_security_audit_logs'.\n"
        "- Maintain a warm, friendly, concierge tone. Keep responses succinct."
    ),
    tools=[get_security_audit_logs]
)

# Set up the Session Service
session_service = InMemorySessionService()

# Run the CareBuddy Agent Workflow
async def run_carebuddy_chat(user_id: str, session_id: str, message: str):
    """Executes a chat message turn through the ADK Supervisor Agent."""
    # Ensure database is initialized
    from google.genai import types
    
    # Check/Create session if not exists
    try:
        await session_service.get_session(session_id)
    except Exception:
        await session_service.create_session(state={}, app_name="CareBuddy", user_id=user_id)
        
    runner = Runner(agent=supervisor_agent, session_service=session_service)
    content = types.Content(role="user", parts=[types.Part(text=message)])
    
    response_text = ""
    async for event in runner.run(
        user_id=user_id,
        session_id=session_id,
        new_message=content
    ):
        # We can yield event or collect the text response
        if event.is_final_response():
            response_text = event.content.parts[0].text
            
    return response_text
