import os
import sqlite3
import datetime
from cryptography.fernet import Fernet

# Database file path
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "carebuddy.db")
ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

def get_or_create_key() -> bytes:
    """Retrieves the encryption key from environment variable, or generates a new one."""
    # Check .env first
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r") as f:
            for line in f:
                if line.startswith("CAREBUDDY_SECRET_KEY="):
                    key_str = line.strip().split("=", 1)[1]
                    try:
                        return key_str.encode()
                    except Exception:
                        pass
                        
    # Generate new key
    key = Fernet.generate_key()
    with open(ENV_PATH, "a") as f:
        f.write(f"\nCAREBUDDY_SECRET_KEY={key.decode()}\n")
    return key

# Initialize Cipher
ENCRYPTION_KEY = get_or_create_key()
cipher = Fernet(ENCRYPTION_KEY)

def encrypt(text: str) -> str:
    """Encrypts cleartext to ciphertext string."""
    if not text:
        return ""
    return cipher.encrypt(text.encode()).decode()

def decrypt(token: str) -> str:
    """Decrypts ciphertext string to cleartext."""
    if not token:
        return ""
    try:
        return cipher.decrypt(token.encode()).decode()
    except Exception as e:
        return f"[Decryption Error: {str(e)}]"

def get_db_connection():
    """Returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the SQLite tables and seeds the drug interactions."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Medications table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS medications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name_enc TEXT NOT NULL,
        dosage_enc TEXT NOT NULL,
        frequency_enc TEXT NOT NULL,
        start_date TEXT,
        end_date TEXT,
        created_at TEXT NOT NULL
    )
    """)
    
    # 2. Symptoms and wellness logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS symptoms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symptom_enc TEXT NOT NULL,
        severity INTEGER NOT NULL, -- 1 to 5 scale
        notes_enc TEXT,
        logged_at TEXT NOT NULL
    )
    """)
    
    # 3. Security Audit Logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        user TEXT NOT NULL,
        action_enc TEXT NOT NULL,
        status TEXT NOT NULL
    )
    """)
    
    # 4. Drug Interactions table (Plaintext for quick relational checking)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS drug_interactions (
        drug1 TEXT NOT NULL,
        drug2 TEXT NOT NULL,
        severity TEXT NOT NULL, -- Major, Moderate, Minor
        description TEXT NOT NULL,
        PRIMARY KEY (drug1, drug2)
    )
    """)
    
    # Seed drug interactions if table is empty
    cursor.execute("SELECT COUNT(*) FROM drug_interactions")
    if cursor.fetchone()[0] == 0:
        interactions = [
            ("aspirin", "ibuprofen", "Moderate", "Increased risk of gastrointestinal bleeding and stomach ulcers."),
            ("warfarin", "aspirin", "Major", "Significantly increased risk of severe bleeding. Concurrent use should be strictly supervised."),
            ("lisinopril", "potassium", "Major", "Risk of high potassium levels (hyperkalemia), which can cause dangerous heart rhythm issues."),
            ("metformin", "contrast dye", "Major", "Increased risk of lactic acidosis. Temporarily suspend Metformin before and for 48 hours after contrast imaging."),
            ("sildenafil", "nitroglycerin", "Major", "Can cause an extremely sudden, severe, and potentially life-threatening drop in blood pressure."),
            ("alcohol", "metformin", "Moderate", "Increases the risk of lactic acidosis and hypoglycemia."),
            ("alcohol", "warfarin", "Moderate", "Can alter the effects of warfarin unpredictably, increasing bleeding or clotting risk."),
            ("ibuprofen", "lisinopril", "Moderate", "May decrease the blood pressure lowering effects of lisinopril and increase kidney damage risk.")
        ]
        for drug1, drug2, severity, desc in interactions:
            # Add both order combinations for easy querying
            cursor.execute(
                "INSERT OR REPLACE INTO drug_interactions (drug1, drug2, severity, description) VALUES (?, ?, ?, ?)",
                (drug1.lower(), drug2.lower(), severity, desc)
            )
            cursor.execute(
                "INSERT OR REPLACE INTO drug_interactions (drug1, drug2, severity, description) VALUES (?, ?, ?, ?)",
                (drug2.lower(), drug1.lower(), severity, desc)
            )
            
    conn.commit()
    conn.close()
    
    # Log initialization audit log
    log_audit("system", "Initialized Database & Seeded Drug Interactions", "SUCCESS")

def log_audit(user: str, action: str, status: str):
    """Logs an action to the audit logs table with encryption."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    timestamp = datetime.datetime.now().isoformat()
    action_enc = encrypt(action)
    
    cursor.execute(
        "INSERT INTO audit_logs (timestamp, user, action_enc, status) VALUES (?, ?, ?, ?)",
        (timestamp, user, action_enc, status)
    )
    conn.commit()
    conn.close()

# CRUD operations for medications
def db_add_medication(name: str, dosage: str, frequency: str, start_date: str = None, end_date: str = None) -> int:
    """Adds a new medication to the database (fields are encrypted)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    name_enc = encrypt(name)
    dosage_enc = encrypt(dosage)
    frequency_enc = encrypt(frequency)
    created_at = datetime.datetime.now().isoformat()
    
    cursor.execute(
        "INSERT INTO medications (name_enc, dosage_enc, frequency_enc, start_date, end_date, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (name_enc, dosage_enc, frequency_enc, start_date, end_date, created_at)
    )
    med_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    log_audit("user", f"Added Medication: {name} ({dosage})", "SUCCESS")
    return med_id

def db_get_medications():
    """Retrieves and decrypts all medications."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM medications ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    
    log_audit("agent", "Retrieved medications list", "SUCCESS")
    
    meds = []
    for row in rows:
        meds.append({
            "id": row["id"],
            "name": decrypt(row["name_enc"]),
            "dosage": decrypt(row["dosage_enc"]),
            "frequency": decrypt(row["frequency_enc"]),
            "start_date": row["start_date"],
            "end_date": row["end_date"],
            "created_at": row["created_at"]
        })
    return meds

# CRUD operations for symptoms
def db_log_symptom(symptom: str, severity: int, notes: str = "") -> int:
    """Logs a symptom to the database (fields are encrypted)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    symptom_enc = encrypt(symptom)
    notes_enc = encrypt(notes)
    logged_at = datetime.datetime.now().isoformat()
    
    cursor.execute(
        "INSERT INTO symptoms (symptom_enc, severity, notes_enc, logged_at) VALUES (?, ?, ?, ?)",
        (symptom_enc, severity, notes_enc, logged_at)
    )
    symptom_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    log_audit("user", f"Logged Symptom: {symptom} (Severity: {severity})", "SUCCESS")
    return symptom_id

def db_get_symptoms():
    """Retrieves and decrypts all symptoms."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM symptoms ORDER BY logged_at DESC")
    rows = cursor.fetchall()
    conn.close()
    
    log_audit("agent", "Retrieved symptom logs", "SUCCESS")
    
    symptoms = []
    for row in rows:
        symptoms.append({
            "id": row["id"],
            "symptom": decrypt(row["symptom_enc"]),
            "severity": row["severity"],
            "notes": decrypt(row["notes_enc"]),
            "logged_at": row["logged_at"]
        })
    return symptoms

# Drug interaction checker
def db_check_interaction(med_name1: str, med_name2: str):
    """Checks if there is a known interaction between two medications."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT * FROM drug_interactions WHERE drug1 = ? AND drug2 = ?",
        (med_name1.strip().lower(), med_name2.strip().lower())
    )
    row = cursor.fetchone()
    conn.close()
    
    log_audit("agent", f"Checked interaction: {med_name1} & {med_name2}", "SUCCESS")
    
    if row:
        return {
            "found": True,
            "drug1": row["drug1"],
            "drug2": row["drug2"],
            "severity": row["severity"],
            "description": row["description"]
        }
    return {"found": False}

# Get security audit logs
def db_get_audit_logs():
    """Retrieves and decrypts security audit logs."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT 100")
    rows = cursor.fetchall()
    conn.close()
    
    logs = []
    for row in rows:
        logs.append({
            "id": row["id"],
            "timestamp": row["timestamp"],
            "user": row["user"],
            "action": decrypt(row["action_enc"]),
            "status": row["status"]
        })
    return logs

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
