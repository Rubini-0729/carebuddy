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
        # Clean up any residual test profiles from previous runs to ensure reproducibility
        conn = sqlite3.connect(secure_db.DB_PATH)
        cursor = conn.cursor()
        for username in ["alice_test", "bob_test"]:
            cursor.execute("DELETE FROM profiles WHERE username = ?", (username,))
            cursor.execute("DELETE FROM medications WHERE username = ?", (username,))
            cursor.execute("DELETE FROM symptoms WHERE username = ?", (username,))
            cursor.execute("DELETE FROM audit_logs WHERE username = ?", (username,))
        conn.commit()
        conn.close()
        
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

    def test_05_user_profiles_and_separation(self):
        """Verifies profile creation, PIN hashing, verification, and user data separation."""
        username_alice = "alice_test"
        pin_alice = "1357"
        username_bob = "bob_test"
        pin_bob = "2468"
        
        # 1. Create profiles
        created_alice = secure_db.db_create_profile(
            username=username_alice,
            pin=pin_alice,
            full_name="Alice Test",
            dob="1990-01-01",
            blood_type="O+",
            allergies="Peanuts",
            emergency_contact="Emergency: 555-0100",
            medical_history="Asthma"
        )
        self.assertTrue(created_alice, "Profile Alice should be created.")
        
        created_bob = secure_db.db_create_profile(
            username=username_bob,
            pin=pin_bob,
            full_name="Bob Test",
            dob="1985-05-05",
            blood_type="AB-",
            allergies="None",
            emergency_contact="Emergency: 555-0200",
            medical_history="None"
        )
        self.assertTrue(created_bob, "Profile Bob should be created.")
        
        # 2. Duplicate profile creation should fail
        created_alice_dup = secure_db.db_create_profile(
            username=username_alice,
            pin="9999",
            full_name="Alice Duplicate",
            dob="1990-01-01",
            blood_type="O+",
            allergies="Peanuts",
            emergency_contact="Emergency: 555-0100",
            medical_history="Asthma"
        )
        self.assertFalse(created_alice_dup, "Duplicate profile creation should fail.")
        
        # 3. Verify PINs
        self.assertTrue(secure_db.db_verify_profile_pin(username_alice, pin_alice))
        self.assertFalse(secure_db.db_verify_profile_pin(username_alice, "incorrect_pin"))
        self.assertTrue(secure_db.db_verify_profile_pin(username_bob, pin_bob))
        
        # 4. Verify profile details retrieval & decryption
        alice_details = secure_db.db_get_profile_detail(username_alice)
        self.assertEqual(alice_details["full_name"], "Alice Test")
        self.assertEqual(alice_details["blood_type"], "O+")
        self.assertEqual(alice_details["allergies"], "Peanuts")
        
        # 5. Verify User Data separation (Medications and Symptoms)
        secure_db.db_add_medication("Aspirin", "81mg", "once daily", username=username_alice)
        secure_db.db_add_medication("Metformin", "500mg", "twice daily", username=username_bob)
        
        alice_meds = secure_db.db_get_medications(username=username_alice)
        bob_meds = secure_db.db_get_medications(username=username_bob)
        
        self.assertEqual(len(alice_meds), 1)
        self.assertEqual(alice_meds[0]["name"], "Aspirin")
        
        self.assertEqual(len(bob_meds), 1)
        self.assertEqual(bob_meds[0]["name"], "Metformin")
        
        # 6. Verify Symptom logging separation
        secure_db.db_log_symptom("Headache", 2, "Mild headache", username=username_alice)
        
        alice_symptoms = secure_db.db_get_symptoms(username=username_alice)
        bob_symptoms = secure_db.db_get_symptoms(username=username_bob)
        
        self.assertEqual(len(alice_symptoms), 1)
        self.assertEqual(alice_symptoms[0]["symptom"], "Headache")
        self.assertEqual(len(bob_symptoms), 0, "Bob should have no logged symptoms.")
        
        print("[PASSED] User Profile, PIN Verification & Data Separation test.")

if __name__ == "__main__":
    unittest.main()
