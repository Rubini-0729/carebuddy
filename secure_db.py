import os
import sqlite3
import datetime
import hashlib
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

def hash_pin(pin: str, salt: str = None) -> tuple[str, str]:
    """Hashes a 4-digit PIN using PBKDF2 with SHA-256 for secure verification."""
    if salt is None:
        salt = os.urandom(16).hex()
    hash_obj = hashlib.pbkdf2_hmac('sha256', pin.encode(), salt.encode(), 100000)
    return hash_obj.hex(), salt

def init_db():
    """Initializes the SQLite tables and seeds the drug interactions."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 0. User Profiles table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        pin_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        full_name_enc TEXT,
        dob_enc TEXT,
        blood_type_enc TEXT,
        allergies_enc TEXT,
        emergency_contact_enc TEXT,
        medical_history_enc TEXT,
        created_at TEXT NOT NULL
    )
    """)
    
    # 1. Medications table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS medications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name_enc TEXT NOT NULL,
        dosage_enc TEXT NOT NULL,
        frequency_enc TEXT NOT NULL,
        start_date TEXT,
        end_date TEXT,
        created_at TEXT NOT NULL,
        username TEXT DEFAULT 'default_user'
    )
    """)
    
    # 2. Symptoms and wellness logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS symptoms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symptom_enc TEXT NOT NULL,
        severity INTEGER NOT NULL, -- 1 to 5 scale
        notes_enc TEXT,
        logged_at TEXT NOT NULL,
        username TEXT DEFAULT 'default_user'
    )
    """)
    
    # 3. Security Audit Logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        user TEXT NOT NULL,
        action_enc TEXT NOT NULL,
        status TEXT NOT NULL,
        username TEXT DEFAULT 'default_user'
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
    
    # Migrations for existing databases: Add username column to old tables
    for table in ["medications", "symptoms", "audit_logs"]:
        try:
            cursor.execute(f"ALTER TABLE {table} ADD COLUMN username TEXT DEFAULT 'default_user'")
        except sqlite3.OperationalError:
            pass  # Column already exists
            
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
    log_audit("system", "Initialized Database & Seeded Drug Interactions", "SUCCESS", "system")

def log_audit(user: str, action: str, status: str, username: str = 'default_user'):
    """Logs an action to the audit logs table with encryption."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    timestamp = datetime.datetime.now().isoformat()
    action_enc = encrypt(action)
    
    cursor.execute(
        "INSERT INTO audit_logs (timestamp, user, action_enc, status, username) VALUES (?, ?, ?, ?, ?)",
        (timestamp, user, action_enc, status, username)
    )
    conn.commit()
    conn.close()

# CRUD operations for medications
def db_add_medication(name: str, dosage: str, frequency: str, start_date: str = None, end_date: str = None, username: str = 'default_user') -> int:
    """Adds a new medication to the database (fields are encrypted)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    name_enc = encrypt(name)
    dosage_enc = encrypt(dosage)
    frequency_enc = encrypt(frequency)
    created_at = datetime.datetime.now().isoformat()
    
    cursor.execute(
        "INSERT INTO medications (name_enc, dosage_enc, frequency_enc, start_date, end_date, created_at, username) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name_enc, dosage_enc, frequency_enc, start_date, end_date, created_at, username)
    )
    med_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    log_audit("user", f"Added Medication: {name} ({dosage})", "SUCCESS", username)
    return med_id

def db_get_medications(username: str = 'default_user'):
    """Retrieves and decrypts all medications for a user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM medications WHERE username = ? ORDER BY created_at DESC", (username,))
    rows = cursor.fetchall()
    conn.close()
    
    log_audit("agent", "Retrieved medications list", "SUCCESS", username)
    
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
def db_log_symptom(symptom: str, severity: int, notes: str = "", username: str = 'default_user') -> int:
    """Logs a symptom to the database (fields are encrypted)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    symptom_enc = encrypt(symptom)
    notes_enc = encrypt(notes)
    logged_at = datetime.datetime.now().isoformat()
    
    cursor.execute(
        "INSERT INTO symptoms (symptom_enc, severity, notes_enc, logged_at, username) VALUES (?, ?, ?, ?, ?)",
        (symptom_enc, severity, notes_enc, logged_at, username)
    )
    symptom_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    log_audit("user", f"Logged Symptom: {symptom} (Severity: {severity})", "SUCCESS", username)
    return symptom_id

def db_get_symptoms(username: str = 'default_user'):
    """Retrieves and decrypts all symptoms for a user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM symptoms WHERE username = ? ORDER BY logged_at DESC", (username,))
    rows = cursor.fetchall()
    conn.close()
    
    log_audit("agent", "Retrieved symptom logs", "SUCCESS", username)
    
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
def db_check_interaction(med_name1: str, med_name2: str, username: str = 'default_user'):
    """Checks if there is a known interaction between two medications."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT * FROM drug_interactions WHERE drug1 = ? AND drug2 = ?",
        (med_name1.strip().lower(), med_name2.strip().lower())
    )
    row = cursor.fetchone()
    conn.close()
    
    log_audit("agent", f"Checked interaction: {med_name1} & {med_name2}", "SUCCESS", username)
    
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
def db_get_audit_logs(username: str = 'default_user'):
    """Retrieves and decrypts security audit logs for a user."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs WHERE username = ? ORDER BY timestamp DESC LIMIT 100", (username,))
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

# Profile Operations
def db_create_profile(username: str, pin: str, full_name: str, dob: str, blood_type: str, allergies: str, emergency_contact: str, medical_history: str) -> bool:
    """Creates a new secure user profile with a hashed PIN and encrypted fields."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Hash PIN
    pin_hash, salt = hash_pin(pin)
    
    # Encrypt other fields
    full_name_enc = encrypt(full_name)
    dob_enc = encrypt(dob)
    blood_type_enc = encrypt(blood_type)
    allergies_enc = encrypt(allergies)
    emergency_contact_enc = encrypt(emergency_contact)
    medical_history_enc = encrypt(medical_history)
    created_at = datetime.datetime.now().isoformat()
    
    try:
        cursor.execute(
            """INSERT INTO profiles (
                username, pin_hash, salt, full_name_enc, dob_enc, blood_type_enc, 
                allergies_enc, emergency_contact_enc, medical_history_enc, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (username.strip().lower(), pin_hash, salt, full_name_enc, dob_enc, blood_type_enc, 
             allergies_enc, emergency_contact_enc, medical_history_enc, created_at)
        )
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        # Username already exists
        success = False
    finally:
        conn.close()
        
    if success:
        log_audit("system", f"Created Profile: {username}", "SUCCESS", username)
    else:
        log_audit("system", f"Failed to Create Profile (Exists): {username}", "FAILED", username)
        
    return success

def db_verify_profile_pin(username: str, pin: str) -> bool:
    """Verifies a profile's PIN securely."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT pin_hash, salt FROM profiles WHERE username = ?", (username.strip().lower(),))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        log_audit("user", f"Verify PIN failed (Profile not found): {username}", "FAILED", username)
        return False
        
    db_hash = row["pin_hash"]
    db_salt = row["salt"]
    
    calc_hash, _ = hash_pin(pin, db_salt)
    is_match = (calc_hash == db_hash)
    
    if is_match:
        log_audit("user", f"Profile unlocked: {username}", "SUCCESS", username)
    else:
        log_audit("user", f"Failed unlock attempt: {username}", "FAILED", username)
        
    return is_match

def db_get_profiles() -> list:
    """Retrieves all profile names and public usernames for the profile switcher."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT username, full_name_enc FROM profiles ORDER BY username ASC")
    rows = cursor.fetchall()
    conn.close()
    
    profiles = []
    for row in rows:
        profiles.append({
            "username": row["username"],
            "full_name": decrypt(row["full_name_enc"])
        })
    return profiles

def db_get_profile_detail(username: str) -> dict:
    """Retrieves and decrypts full profile details."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM profiles WHERE username = ?", (username.strip().lower(),))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return {}
        
    log_audit("agent", f"Retrieved profile details for: {username}", "SUCCESS", username)
    
    return {
        "username": row["username"],
        "full_name": decrypt(row["full_name_enc"]),
        "dob": decrypt(row["dob_enc"]),
        "blood_type": decrypt(row["blood_type_enc"]),
        "allergies": decrypt(row["allergies_enc"]),
        "emergency_contact": decrypt(row["emergency_contact_enc"]),
        "medical_history": decrypt(row["medical_history_enc"]),
        "created_at": row["created_at"]
    }

def db_update_profile(username: str, full_name: str, dob: str, blood_type: str, allergies: str, emergency_contact: str, medical_history: str, new_pin: str = None) -> bool:
    """Updates decrypted profile details, and optionally updates the security PIN."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    full_name_enc = encrypt(full_name)
    dob_enc = encrypt(dob)
    blood_type_enc = encrypt(blood_type)
    allergies_enc = encrypt(allergies)
    emergency_contact_enc = encrypt(emergency_contact)
    medical_history_enc = encrypt(medical_history)
    
    username_clean = username.strip().lower()
    
    try:
        if new_pin and new_pin.strip():
            # Hash new PIN
            pin_hash, salt = hash_pin(new_pin.strip())
            cursor.execute(
                """UPDATE profiles SET 
                    full_name_enc = ?, dob_enc = ?, blood_type_enc = ?, 
                    allergies_enc = ?, emergency_contact_enc = ?, medical_history_enc = ?,
                    pin_hash = ?, salt = ?
                   WHERE username = ?""",
                (full_name_enc, dob_enc, blood_type_enc, allergies_enc, emergency_contact_enc, medical_history_enc,
                 pin_hash, salt, username_clean)
            )
        else:
            cursor.execute(
                """UPDATE profiles SET 
                    full_name_enc = ?, dob_enc = ?, blood_type_enc = ?, 
                    allergies_enc = ?, emergency_contact_enc = ?, medical_history_enc = ?
                   WHERE username = ?""",
                (full_name_enc, dob_enc, blood_type_enc, allergies_enc, emergency_contact_enc, medical_history_enc, username_clean)
            )
        conn.commit()
        rowcount = cursor.rowcount
    except Exception as e:
        rowcount = 0
    finally:
        conn.close()
    
    if rowcount > 0:
        log_audit("user", f"Updated Profile: {username}", "SUCCESS", username)
        return True
    return False

def db_delete_profile(username: str) -> bool:
    """Permanently deletes a profile and all its associated medications, symptoms, and audit logs."""
    conn = get_db_connection()
    cursor = conn.cursor()
    username_clean = username.strip().lower()
    
    try:
        # Delete from all tables scoped to username
        cursor.execute("DELETE FROM profiles WHERE username = ?", (username_clean,))
        cursor.execute("DELETE FROM medications WHERE username = ?", (username_clean,))
        cursor.execute("DELETE FROM symptoms WHERE username = ?", (username_clean,))
        cursor.execute("DELETE FROM audit_logs WHERE username = ?", (username_clean,))
        conn.commit()
        success = True
    except Exception as e:
        success = False
    finally:
        conn.close()
        
    if success:
        log_audit("system", f"Deleted Profile: {username_clean}", "SUCCESS", "system")
        
    return success

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
