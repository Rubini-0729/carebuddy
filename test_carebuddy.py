import os
import sqlite3
import unittest
import secure_db
import agents

class TestCareBuddySecurityAndLogic(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # Initialize database tables
        secure_db.init_db()
        
    def test_01_database_encryption(self):
        """Verifies that PHI is encrypted in the SQLite database file and decrypted correctly."""
        test_med = "Amlodipine"
        test_dosage = "10mg"
        test_freq = "once daily"
        
        # Add medication record
        med_id = secure_db.db_add_medication(test_med, test_dosage, test_freq)
        self.assertIsNotNone(med_id, "Should return a valid row ID.")
        
        # Query SQLite directly (without secure_db decryption wrapper)
        conn = sqlite3.connect(secure_db.DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT name_enc, dosage_enc, frequency_enc FROM medications WHERE id = ?", (med_id,))
        row = cursor.fetchone()
        conn.close()
        
        self.assertIsNotNone(row, "Row should exist in database.")
        
        raw_name = row[0]
        raw_dosage = row[1]
        raw_freq = row[2]
        
        # Check that cleartext is NOT stored directly
        self.assertNotEqual(raw_name, test_med, "Cleartext name should not be stored directly.")
        self.assertNotEqual(raw_dosage, test_dosage, "Cleartext dosage should not be stored directly.")
        
        # Decrypt using our cipher wrapper
        decrypted_name = secure_db.decrypt(raw_name)
        decrypted_dosage = secure_db.decrypt(raw_dosage)
        decrypted_freq = secure_db.decrypt(raw_freq)
        
        # Check that the decrypted values match the original inputs
        self.assertEqual(decrypted_name, test_med, "Decrypted name should match input.")
        self.assertEqual(decrypted_dosage, test_dosage, "Decrypted dosage should match input.")
        self.assertEqual(decrypted_freq, test_freq, "Decrypted frequency should match input.")
        
        print("\n[PASSED] Database Encryption/Decryption test.")
        
    def test_02_symptom_encryption(self):
        """Verifies that symptoms and notes are encrypted at rest."""
        test_symptom = "migraine"
        test_severity = 3
        test_notes = "throbbing pain in left temple"
        
        # Log symptom
        sym_id = secure_db.db_log_symptom(test_symptom, test_severity, test_notes)
        self.assertIsNotNone(sym_id)
        
        # Query SQLite directly
        conn = sqlite3.connect(secure_db.DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT symptom_enc, notes_enc, severity FROM symptoms WHERE id = ?", (sym_id,))
        row = cursor.fetchone()
        conn.close()
        
        self.assertIsNotNone(row)
        raw_sym = row[0]
        raw_notes = row[1]
        severity = row[2]
        
        # Assert severity is plaintext (since it's a non-identifying integer for charting)
        self.assertEqual(severity, test_severity)
        
        # Assert symptom name and notes are ciphertext
        self.assertNotEqual(raw_sym, test_symptom)
        self.assertNotEqual(raw_notes, test_notes)
        
        # Decrypt and check matches
        self.assertEqual(secure_db.decrypt(raw_sym), test_symptom)
        self.assertEqual(secure_db.decrypt(raw_notes), test_notes)
        
        print("[PASSED] Symptom Encryption/Decryption test.")

    def test_03_drug_interactions(self):
        """Verifies that database interaction checker correctly flags conflicts."""
        # Check aspirin + warfarin interaction (seeded in DB)
        res = secure_db.db_check_interaction("aspirin", "warfarin")
        self.assertTrue(res["found"], "Should find an interaction.")
        self.assertEqual(res["severity"], "Major", "Interaction severity should be Major.")
        self.assertIn("bleeding", res["description"].lower(), "Description should mention bleeding.")
        
        # Check aspirin + metformin (no seeded interaction)
        res_none = secure_db.db_check_interaction("aspirin", "metformin")
        self.assertFalse(res_none["found"], "Should not find any interaction.")
        
        print("[PASSED] Drug Interaction Lookup test.")

    def test_04_agents_instantiation(self):
        """Verifies that all three Google ADK agents are successfully instantiated with correct names."""
        self.assertEqual(agents.medication_agent.name, "MedicationCoordinator")
        self.assertEqual(agents.symptom_agent.name, "SymptomAdvisor")
        self.assertEqual(agents.supervisor_agent.name, "CareBuddySupervisor")
        
        # Check tool count
        self.assertGreater(len(agents.medication_agent.tools), 0)
        self.assertGreater(len(agents.symptom_agent.tools), 0)
        self.assertGreater(len(agents.supervisor_agent.tools), 0)
        
        print("[PASSED] Agents Configuration & Instantiation test.")

if __name__ == "__main__":
    unittest.main()
