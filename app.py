import os
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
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
async def get_medications():
    try:
        meds = secure_db.db_get_medications()
        return {"medications": meds}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/symptoms")
async def get_symptoms():
    try:
        symptoms = secure_db.db_get_symptoms()
        return {"symptoms": symptoms}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/audit-logs")
async def get_audit_logs():
    try:
        logs = secure_db.db_get_audit_logs()
        return {"audit_logs": logs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=5000, reload=True)
