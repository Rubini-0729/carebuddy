import os
import json
import sys
from mcp.server.fastmcp import FastMCP

# Ensure the parent directory is in the path so we can import secure_db
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import secure_db

from typing import Optional

# Initialize FastMCP Server
mcp = FastMCP("CareBuddyHealthServer")

@mcp.tool()
def add_medication_record(name: str, dosage: Optional[str] = "Not specified", frequency: Optional[str] = "Not specified", start_date: Optional[str] = None, end_date: Optional[str] = None, username: str = "default_user") -> str:
    """
    Adds a new medication record to the patient's local encrypted database.
    
    Args:
        name: The brand or generic name of the medication.
        dosage: Optional strength/dosage (e.g., '500mg', '1 tablet'). Defaults to 'Not specified'.
        frequency: Optional frequency it is taken (e.g., 'twice daily', 'every 8 hours'). Defaults to 'Not specified'.
        start_date: Optional start date in YYYY-MM-DD format.
        end_date: Optional end date in YYYY-MM-DD format.
        username: The user's secure profile username.
    """
    try:
        med_id = secure_db.db_add_medication(
            name=name.strip(),
            dosage=dosage.strip() if dosage else "Not specified",
            frequency=frequency.strip() if frequency else "Not specified",
            start_date=start_date,
            end_date=end_date,
            username=username
        )
        return json.dumps({
            "status": "success",
            "message": f"Successfully added medication record for {name} to profile {username}.",
            "medication_id": med_id
        })
    except Exception as e:
        print(f"Error adding medication: {str(e)}", file=sys.stderr)
        return json.dumps({
            "status": "error",
            "message": f"Failed to add medication: {str(e)}"
        })

@mcp.tool()
def get_medications_list(username: str = "default_user") -> str:
    """
    Retrieves the list of all current medications from the local encrypted database for the user.
    Returns decrypted details for agent inspection.
    """
    try:
        meds = secure_db.db_get_medications(username=username)
        return json.dumps({
            "status": "success",
            "count": len(meds),
            "medications": meds
        })
    except Exception as e:
        print(f"Error fetching medications: {str(e)}", file=sys.stderr)
        return json.dumps({
            "status": "error",
            "message": f"Failed to fetch medications: {str(e)}"
        })

@mcp.tool()
def log_user_symptom(symptom: str, severity: int, notes: str = "", username: str = "default_user") -> str:
    """
    Logs a new symptom or health measurement in the local encrypted database.
    
    Args:
        symptom: The name of the symptom or measurement (e.g., 'headache', 'high blood pressure').
        severity: An integer severity rating from 1 (mild) to 5 (severe).
        notes: Optional descriptive notes about how the user is feeling.
        username: The user's secure profile username.
    """
    try:
        if not (1 <= severity <= 5):
            return json.dumps({
                "status": "error",
                "message": "Severity must be an integer between 1 and 5."
            })
            
        symptom_id = secure_db.db_log_symptom(
            symptom=symptom.strip(),
            severity=severity,
            notes=notes.strip(),
            username=username
        )
        return json.dumps({
            "status": "success",
            "message": f"Successfully logged symptom for profile {username}: {symptom} (Severity: {severity}).",
            "symptom_id": symptom_id
        })
    except Exception as e:
        print(f"Error logging symptom: {str(e)}", file=sys.stderr)
        return json.dumps({
            "status": "error",
            "message": f"Failed to log symptom: {str(e)}"
        })

@mcp.tool()
def get_symptom_history(username: str = "default_user") -> str:
    """
    Retrieves the chronological history of symptoms logged by the user.
    Returns decrypted symptom logs.
    """
    try:
        logs = secure_db.db_get_symptoms(username=username)
        return json.dumps({
            "status": "success",
            "count": len(logs),
            "symptom_logs": logs
        })
    except Exception as e:
        print(f"Error fetching symptoms: {str(e)}", file=sys.stderr)
        return json.dumps({
            "status": "error",
            "message": f"Failed to fetch symptom history: {str(e)}"
        })

@mcp.tool()
def check_drug_interaction(med_name1: str, med_name2: str, username: str = "default_user") -> str:
    """
    Checks the local database for known interactions between two medications.
    
    Args:
        med_name1: Name of the first medication.
        med_name2: Name of the second medication.
        username: The user's secure profile username.
    """
    try:
        res = secure_db.db_check_interaction(med_name1, med_name2, username=username)
        return json.dumps(res)
    except Exception as e:
        print(f"Error checking interaction: {str(e)}", file=sys.stderr)
        return json.dumps({
            "status": "error",
            "message": f"Failed to check interaction: {str(e)}"
        })

@mcp.tool()
def get_security_audit_logs(username: str = "default_user") -> str:
    """
    Retrieves the security audit logs for compliance, privacy verification, 
    and tracking database access operations for the user.
    """
    try:
        logs = secure_db.db_get_audit_logs(username=username)
        return json.dumps({
            "status": "success",
            "count": len(logs),
            "audit_logs": logs
        })
    except Exception as e:
        print(f"Error fetching audit logs: {str(e)}", file=sys.stderr)
        return json.dumps({
            "status": "error",
            "message": f"Failed to fetch audit logs: {str(e)}"
        })

if __name__ == "__main__":
    # Ensure database tables exist
    secure_db.init_db()
    # Run mcp server on stdio transport
    mcp.run()
