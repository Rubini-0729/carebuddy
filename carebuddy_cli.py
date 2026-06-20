import os
import sys
import asyncio
import argparse
import uvicorn
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

import secure_db
import agents

async def run_chat(message: str):
    """Runs a single message through the CareBuddy multi-agent system."""
    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        print("Error: GEMINI_API_KEY is not set in environment or .env file.")
        print("Please set your Gemini API key to query the agent.")
        return
        
    print("\n[CareBuddy Supervisor] Consulting specialists and analyzing request...")
    try:
        response = await agents.run_carebuddy_chat(
            user_id="cli_user",
            session_id="cli_session",
            message=message
        )
        print("\n=== CareBuddy Response ===")
        print(response)
        print("==========================\n")
    except Exception as e:
        print(f"Error executing chat turn: {e}")
    finally:
        # Clean up MCP server connection subprocess
        await agents.MCPClientWrapper.close()

def list_medications():
    """Lists current medications in a clean text table."""
    meds = secure_db.db_get_medications()
    if not meds:
        print("\nNo medications logged in the secure database.\n")
        return
    print("\n=== Secure Medications List (AES-256 Decrypted) ===")
    print(f"{'ID':<4} | {'Medication Name':<20} | {'Dosage':<12} | {'Frequency':<18} | {'Start Date':<12}")
    print("-" * 75)
    for m in meds:
        start = m.get("start_date") or "N/A"
        print(f"{m['id']:<4} | {m['name']:<20} | {m['dosage']:<12} | {m['frequency']:<18} | {start:<12}")
    print("====================================================\n")

def list_symptoms():
    """Lists symptom logs in a clean text table."""
    symptoms = secure_db.db_get_symptoms()
    if not symptoms:
        print("\nNo symptom logs found in the secure database.\n")
        return
    print("\n=== Symptom Log History (AES-256 Decrypted) ===")
    print(f"{'ID':<4} | {'Symptom':<20} | {'Severity':<8} | {'Date Logged':<20} | {'Notes':<20}")
    print("-" * 80)
    for s in symptoms:
        logged = s.get("logged_at", "")[:19].replace("T", " ")
        notes = s.get("notes") or "N/A"
        # Truncate notes if too long
        notes = notes[:18] + ".." if len(notes) > 20 else notes
        print(f"{s['id']:<4} | {s['symptom']:<20} | {s['severity']:<8} | {logged:<20} | {notes:<20}")
    print("================================================\n")

def list_audit_logs():
    """Lists security audit logs in a clean text table."""
    logs = secure_db.db_get_audit_logs()
    if not logs:
        print("\nNo security audit logs found.\n")
        return
    print("\n=== Security Audit Logs (AES-256 Decrypted) ===")
    print(f"{'ID':<4} | {'Timestamp':<20} | {'Actor':<10} | {'Operation Checked':<40} | {'Status':<8}")
    print("-" * 90)
    for l in logs:
        ts = l.get("timestamp", "")[:19].replace("T", " ")
        action = l.get("action") or ""
        action = action[:38] + ".." if len(action) > 40 else action
        print(f"{l['id']:<4} | {ts:<20} | {l['user']:<10} | {action:<40} | {l['status']:<8}")
    print("=============================================\n")

def main():
    parser = argparse.ArgumentParser(
        description="CareBuddy CLI - Secure Local Health & Medication Concierge",
        epilog="Examples:\n  python carebuddy_cli.py --init\n  python carebuddy_cli.py --chat \"Add Metformin 500mg daily\"\n  python carebuddy_cli.py --meds\n  python carebuddy_cli.py --serve",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--init", action="store_true", help="Initialize or reset SQLite database tables.")
    parser.add_argument("--chat", type=str, metavar="MSG", help="Send a message to CareBuddy supervisor agent.")
    parser.add_argument("--meds", action="store_true", help="View list of decrypted medications.")
    parser.add_argument("--symptoms", action="store_true", help="View history of logged symptoms.")
    parser.add_argument("--audit", action="store_true", help="View security audit logs.")
    parser.add_argument("--serve", action="store_true", help="Launch the local CareBuddy Web Dashboard.")
    
    args = parser.parse_args()
    
    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(0)
        
    if args.init:
        print("Initializing CareBuddy Local Database...")
        secure_db.init_db()
        print("Database successfully initialized.")
        
    elif args.chat:
        asyncio.run(run_chat(args.chat))
        
    elif args.meds:
        list_medications()
        
    elif args.symptoms:
        list_symptoms()
        
    elif args.audit:
        list_audit_logs()
        
    elif args.serve:
        print("Starting CareBuddy Web Server on http://127.0.0.1:5000 ...")
        # uvicorn runs synchronously
        uvicorn.run("app:app", host="127.0.0.1", port=5000, reload=True)

if __name__ == "__main__":
    main()
