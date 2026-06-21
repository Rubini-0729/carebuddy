import os
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)
print("APP.PY LOADED KEY:", os.environ.get("GEMINI_API_KEY")[:10] + "..." if os.environ.get("GEMINI_API_KEY") else "None")

import secure_db
import agents

app = FastAPI(title="CareBuddy Secure Concierge")

# Create templates and static directories if they don't exist
current_dir = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(current_dir, "templates"), exist_ok=True)
os.makedirs(os.path.join(current_dir, "static", "css"), exist_ok=True)
os.makedirs(os.path.join(current_dir, "static", "js"), exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=os.path.join(current_dir, "static")), name="static")

# Request Models
class ChatRequest(BaseModel):
    message: str
    session_id: str = "default_session"
    user_id: str = "default_user"

class ProfileCreateRequest(BaseModel):
    username: str
    pin: str
    full_name: str
    dob: str
    blood_type: str
    allergies: str
    emergency_contact: str
    medical_history: str

class ProfileVerifyRequest(BaseModel):
    username: str
    pin: str

class ProfileUpdateRequest(BaseModel):
    username: str
    pin: str
    new_pin: str = None
    full_name: str
    dob: str
    blood_type: str
    allergies: str
    emergency_contact: str
    medical_history: str

class TakeMedicationRequest(BaseModel):
    username: str
    medication_name: str
    notes: str = ""

# Event Handlers
@app.on_event("startup")
async def startup_event():
    # Initialize the database and tables
    secure_db.init_db()
    print("CareBuddy Database initialized.")

@app.on_event("shutdown")
async def shutdown_event():
    # Ensure MCP server process is terminated cleanly
    await agents.MCPClientWrapper.close()
    print("CareBuddy MCP Client Wrapper closed.")

# Web Page Routes
@app.get("/", response_class=HTMLResponse)
async def read_index():
    index_path = os.path.join(current_dir, "templates", "index.html")
    if not os.path.exists(index_path):
        return HTMLResponse("<h2>Templates not loaded yet. Re-try in a moment.</h2>")
    with open(index_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    return HTMLResponse(content=html_content, status_code=200)

# API Routes
@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    if not os.environ.get("GEMINI_API_KEY") and not os.environ.get("GOOGLE_API_KEY"):
        raise HTTPException(
            status_code=500, 
            detail="Gemini API Key is missing. Please set GEMINI_API_KEY in your environment or .env file."
        )
    try:
        response_text = await agents.run_carebuddy_chat(
            user_id=request.user_id,
            session_id=request.session_id,
            message=request.message
        )
        return {"response": response_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/medications")
async def get_medications(username: str = "default_user"):
    try:
        meds = secure_db.db_get_medications(username=username)
        return {"medications": meds}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/medications/take")
async def take_medication(request: TakeMedicationRequest):
    try:
        sym_id = secure_db.db_log_symptom(
            symptom=f"Medication Taken: {request.medication_name}",
            severity=1,
            notes=request.notes or "Marked as taken today.",
            username=request.username
        )
        return {"status": "success", "symptom_id": sym_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/symptoms")
async def get_symptoms(username: str = "default_user"):
    try:
        symptoms = secure_db.db_get_symptoms(username=username)
        return {"symptoms": symptoms}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/audit-logs")
async def get_audit_logs(username: str = "default_user"):
    try:
        logs = secure_db.db_get_audit_logs(username=username)
        return {"audit_logs": logs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Profile Management Routes
@app.get("/api/profiles")
async def get_profiles():
    try:
        profiles = secure_db.db_get_profiles()
        return {"profiles": profiles}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profiles/create")
async def create_profile(request: ProfileCreateRequest):
    try:
        success = secure_db.db_create_profile(
            username=request.username,
            pin=request.pin,
            full_name=request.full_name,
            dob=request.dob,
            blood_type=request.blood_type,
            allergies=request.allergies,
            emergency_contact=request.emergency_contact,
            medical_history=request.medical_history
        )
        if not success:
            raise HTTPException(status_code=400, detail="Profile username already exists.")
        return {"status": "success", "message": "Profile created successfully."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profiles/verify")
async def verify_profile(request: ProfileVerifyRequest):
    try:
        valid = secure_db.db_verify_profile_pin(request.username, request.pin)
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid Security PIN.")
        return {"status": "success", "message": "PIN verified successfully."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/profiles/detail")
async def get_profile_detail(username: str, pin: str):
    try:
        valid = secure_db.db_verify_profile_pin(username, pin)
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid Security PIN.")
        details = secure_db.db_get_profile_detail(username)
        return {"profile": details}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/profiles/emergency")
async def get_profile_emergency(username: str):
    try:
        details = secure_db.db_get_profile_detail(username)
        # Log emergency access in audit trail
        secure_db.log_audit("emergency_responder", "Accessed emergency medical card", "SUCCESS", username)
        return {"profile": details}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profiles/update")
async def update_profile(request: ProfileUpdateRequest):
    try:
        valid = secure_db.db_verify_profile_pin(request.username, request.pin)
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid Security PIN.")
        success = secure_db.db_update_profile(
            username=request.username,
            full_name=request.full_name,
            dob=request.dob,
            blood_type=request.blood_type,
            allergies=request.allergies,
            emergency_contact=request.emergency_contact,
            medical_history=request.medical_history,
            new_pin=request.new_pin
        )
        if not success:
            raise HTTPException(status_code=400, detail="Failed to update profile details.")
        return {"status": "success", "message": "Profile updated successfully."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/profiles/delete")
async def delete_profile(request: ProfileVerifyRequest):
    try:
        valid = secure_db.db_verify_profile_pin(request.username, request.pin)
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid Security PIN.")
        success = secure_db.db_delete_profile(request.username)
        if not success:
            raise HTTPException(status_code=400, detail="Failed to delete profile.")
        return {"status": "success", "message": "Profile and all associated data permanently deleted."}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/profiles/export")
async def export_profile(username: str, pin: str):
    try:
        valid = secure_db.db_verify_profile_pin(username, pin)
        if not valid:
            raise HTTPException(status_code=401, detail="Invalid Security PIN.")
            
        profile = secure_db.db_get_profile_detail(username)
        medications = secure_db.db_get_medications(username)
        symptoms = secure_db.db_get_symptoms(username)
        audit_logs = secure_db.db_get_audit_logs(username)
        
        import datetime
        export_data = {
            "exported_at": datetime.datetime.now().isoformat(),
            "profile": profile,
            "medications": medications,
            "symptoms": symptoms,
            "audit_logs": audit_logs
        }
        
        secure_db.log_audit("user", "Exported all decrypted data", "SUCCESS", username)
        return {"status": "success", "data": export_data}
    except HTTPException as he:
        raise he
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import os as _os
    _port = int(_os.environ.get("PORT", 8080))
    uvicorn.run("app:app", host="0.0.0.0", port=_port, reload=False)
