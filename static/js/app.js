// CareBuddy Client-Side Orchestration with Secure Profiles & Adherence

const chatForm = document.getElementById('chat-form');
const chatInputField = document.getElementById('chat-input-field');
const chatMessagesContainer = document.getElementById('chat-messages-container');
const chatTypingIndicator = document.getElementById('chat-typing-indicator');

// Session parameters
const sessionId = 'session_' + Math.random().toString(36).substr(2, 9);

// Active profile state
let currentUsername = "";
let currentPin = "";

// Helper to format ISO timestamp to human-readable format
function formatTimestamp(isoString) {
    if (!isoString) return '';
    try {
        const date = new Date(isoString);
        return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) + ' ' + date.toLocaleDateString([], { month: 'short', day: 'numeric' });
    } catch (e) {
        return isoString;
    }
}

// Check local storage for pre-selected user profile on load
async function initializeApp() {
    await fetchProfiles();
    
    const savedUser = localStorage.getItem('carebuddy_username');
    if (savedUser) {
        // Find the profile card option with dataset.username === savedUser and trigger click
        const cards = document.querySelectorAll('.profile-card-option');
        for (let card of cards) {
            if (card.dataset.username === savedUser) {
                card.click();
                break;
            }
        }
    }
}

// Fetch all profiles and populate selectors/cards
async function fetchProfiles() {
    try {
        const response = await fetch('/api/profiles');
        const data = await response.json();
        
        const profilesGrid = document.getElementById('lock-profiles-grid');
        const hiddenSelectInput = document.getElementById('profile-select');
        const sosSelect = document.getElementById('sos-profile-select');
        
        // Reset profiles grid
        profilesGrid.innerHTML = '';
        
        // Reset SOS select
        sosSelect.innerHTML = '<option value="" disabled selected>Select profile...</option>';
        
        if (data.profiles && data.profiles.length > 0) {
            data.profiles.forEach(p => {
                // Get initials
                const initials = p.full_name ? p.full_name.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase() : p.username[0].toUpperCase();
                
                // Create interactive card option
                const card = document.createElement('div');
                card.className = 'profile-card-option';
                card.dataset.username = p.username;
                card.dataset.fullname = p.full_name;
                card.innerHTML = `
                    <div class="profile-card-avatar">${initials}</div>
                    <div class="profile-card-name">${escapeHtml(p.full_name)}</div>
                    <div class="profile-card-username">@${escapeHtml(p.username)}</div>
                `;
                
                card.addEventListener('click', () => {
                    // Remove active class from others
                    document.querySelectorAll('.profile-card-option').forEach(c => c.classList.remove('active'));
                    card.classList.add('active');
                    
                    // Set value of hidden select input
                    hiddenSelectInput.value = p.username;
                    
                    // Show PIN group & Unlock button
                    document.getElementById('pin-input-group').style.display = 'block';
                    document.getElementById('pin-target-name').textContent = p.full_name;
                    document.getElementById('unlock-submit-btn').style.display = 'block';
                    
                    // Focus PIN input
                    const pinInput = document.getElementById('pin-input');
                    pinInput.value = '';
                    pinInput.focus();
                });
                
                profilesGrid.appendChild(card);
                
                // Populate SOS select dropdown options
                const opt = document.createElement('option');
                opt.value = p.username;
                opt.textContent = `${p.full_name} (${p.username})`;
                sosSelect.appendChild(opt);
            });
            
            document.getElementById('sos-profile-select-container').style.display = 'block';
            document.getElementById('sos-no-profiles').style.display = 'none';
        } else {
            // Render placeholder card if no profiles found
            profilesGrid.innerHTML = `
                <div class="profile-card-option" style="grid-column: 1 / -1; width: 100%; pointer-events: auto;" onclick="showCreateView()">
                    <div class="profile-card-avatar" style="background: linear-gradient(135deg, var(--color-warning), var(--color-danger));"><i class="fa-solid fa-user-plus"></i></div>
                    <div class="profile-card-name">No Profiles Found</div>
                    <div class="profile-card-username">Click to register your first profile</div>
                </div>
            `;
            document.getElementById('sos-profile-select-container').style.display = 'none';
            document.getElementById('sos-no-profiles').style.display = 'block';
        }
    } catch (err) {
        console.error('Error fetching profiles:', err);
    }
}

// Show views inside lock overlay
function showCreateView() {
    document.getElementById('login-view').style.display = 'none';
    document.getElementById('create-view').style.display = 'block';
    document.getElementById('create-error-msg').style.display = 'none';
}

function showLoginView() {
    document.getElementById('login-view').style.display = 'block';
    document.getElementById('create-view').style.display = 'none';
    document.getElementById('login-error-msg').style.display = 'none';
}

// Profile registration
async function handleCreateProfile(e) {
    e.preventDefault();
    const username = document.getElementById('new-username').value.trim().toLowerCase();
    const pin = document.getElementById('new-pin').value;
    const fullName = document.getElementById('new-fullname').value.trim();
    const dob = document.getElementById('new-dob').value;
    const bloodType = document.getElementById('new-blood').value;
    const allergies = document.getElementById('new-allergies').value.trim() || "None";
    const emergencyContact = document.getElementById('new-emergency').value.trim();
    const medicalHistory = document.getElementById('new-conditions').value.trim() || "None";
    
    const errorEl = document.getElementById('create-error-msg');
    errorEl.style.display = 'none';
    
    try {
        const res = await fetch('/api/profiles/create', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                username, pin, full_name: fullName, dob, blood_type: bloodType,
                allergies, emergency_contact: emergencyContact, medical_history: medicalHistory
            })
        });
        
        const data = await res.json();
        if (res.ok) {
            // Registration success, reset and refresh
            document.getElementById('create-form').reset();
            showLoginView();
            await fetchProfiles();
            
            // Auto-click the newly created card option
            const cards = document.querySelectorAll('.profile-card-option');
            for (let card of cards) {
                if (card.dataset.username === username) {
                    card.click();
                    break;
                }
            }
        } else {
            errorEl.textContent = data.detail || "Registration failed.";
            errorEl.style.display = 'block';
        }
    } catch (err) {
        errorEl.textContent = "Network error. Failed to reach server.";
        errorEl.style.display = 'block';
        console.error(err);
    }
}

// Unlock profile
async function handleUnlock(e) {
    e.preventDefault();
    const username = document.getElementById('profile-select').value;
    const pin = document.getElementById('pin-input').value;
    const errorEl = document.getElementById('login-error-msg');
    
    errorEl.style.display = 'none';
    
    if (!username) {
        errorEl.textContent = "Please select a profile first.";
        errorEl.style.display = 'block';
        return;
    }
    
    try {
        const res = await fetch('/api/profiles/verify', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, pin })
        });
        
        if (res.ok) {
            // Unlock successful
            currentUsername = username;
            currentPin = pin;
            localStorage.setItem('carebuddy_username', username);
            
            // Clean up pin input
            document.getElementById('pin-input').value = "";
            
            // Toggle UI states
            document.getElementById('lock-overlay').style.display = 'none';
            document.getElementById('header-user-card').style.display = 'flex';
            document.getElementById('header-username').textContent = username;
            document.getElementById('lock-app-btn').style.display = 'block';
            
            // Enable controls
            document.getElementById('chat-input-field').disabled = false;
            document.getElementById('chat-input-field').placeholder = "Ask CareBuddy anything...";
            document.getElementById('chat-send-btn').disabled = false;
            document.getElementById('refresh-meds-btn').disabled = false;
            document.getElementById('refresh-symptoms-btn').disabled = false;
            document.getElementById('refresh-audit-btn').disabled = false;
            
            // Clear messages and append welcoming message
            chatMessagesContainer.innerHTML = "";
            appendChatMessage('bot', `Welcome back, ${username}! How can I help you manage your health today?`);
            
            // Fetch user specific data
            loadMedications();
            loadSymptoms();
            loadAuditLogs();
        } else {
            const data = await res.json();
            errorEl.textContent = data.detail || "Incorrect PIN.";
            errorEl.style.display = 'block';
        }
    } catch (err) {
        errorEl.textContent = "Network error. Failed to unlock.";
        errorEl.style.display = 'block';
        console.error(err);
    }
}

// Lock profile
function lockProfile() {
    currentUsername = "";
    currentPin = "";
    
    // Reset inputs
    document.getElementById('profile-select').value = "";
    document.getElementById('pin-input').value = "";
    document.getElementById('pin-input-group').style.display = 'none';
    document.getElementById('unlock-submit-btn').style.display = 'none';
    
    // Toggle UI back to locked state
    document.getElementById('lock-overlay').style.display = 'flex';
    document.getElementById('header-user-card').style.display = 'none';
    document.getElementById('lock-app-btn').style.display = 'none';
    
    // Disable inputs
    document.getElementById('chat-input-field').disabled = true;
    document.getElementById('chat-input-field').placeholder = "Select/unlock a profile to start...";
    document.getElementById('chat-send-btn').disabled = true;
    document.getElementById('refresh-meds-btn').disabled = true;
    document.getElementById('refresh-symptoms-btn').disabled = true;
    document.getElementById('refresh-audit-btn').disabled = true;
    
    // Reset data grids to empty locked state
    document.getElementById('medications-grid-container').innerHTML = `
        <div class="empty-state">
            <i class="fa-solid fa-lock"></i>
            <p>Unlock profile to load medications.</p>
        </div>
    `;
    document.getElementById('symptoms-list-container').innerHTML = `
        <div class="empty-state">
            <i class="fa-solid fa-lock"></i>
            <p>Unlock profile to load symptom log.</p>
        </div>
    `;
    document.getElementById('audit-logs-body').innerHTML = `
        <tr><td colspan="4" style="text-align:center;">Unlock profile to view security logs.</td></tr>
    `;
    
    chatMessagesContainer.innerHTML = `
        <div class="message bot-message">
            <div class="message-avatar">
                <i class="fa-solid fa-user-doctor"></i>
            </div>
            <div class="message-bubble">
                <p>Hello! I am your CareBuddy health and medication concierge. All our data is stored locally and fully encrypted using AES-256.</p>
                <p>Please log in or unlock your profile using the security screen to view your health details and chat with me.</p>
            </div>
        </div>
    `;
    
    fetchProfiles();
}

// 1. Load Medications Grid
async function loadMedications() {
    if (!currentUsername) return;
    try {
        const response = await fetch(`/api/medications?username=${encodeURIComponent(currentUsername)}`);
        const data = await response.json();
        const container = document.getElementById('medications-grid-container');
        
        // Fetch symptoms list to check if marked taken today
        const symResponse = await fetch(`/api/symptoms?username=${encodeURIComponent(currentUsername)}`);
        const symData = await symResponse.json();
        
        const todayStr = new Date().toDateString();
        const takenMeds = new Set();
        
        if (symData.symptoms) {
            symData.symptoms.forEach(item => {
                if (item.symptom.startsWith("Medication Taken: ") && new Date(item.logged_at).toDateString() === todayStr) {
                    const medName = item.symptom.replace("Medication Taken: ", "").trim().toLowerCase();
                    takenMeds.add(medName);
                }
            });
        }
        
        if (data.medications && data.medications.length > 0) {
            container.innerHTML = data.medications.map(med => {
                const isTaken = takenMeds.has(med.name.trim().toLowerCase());
                const cardClass = isTaken ? 'medication-card taken-today' : 'medication-card';
                const buttonHtml = isTaken ? '' : `
                    <button class="medication-take-btn" onclick="markMedicationTaken('${escapeHtml(med.name)}')">
                        <i class="fa-solid fa-check"></i> Take
                    </button>
                `;
                return `
                    <div class="${cardClass}" id="med-card-${med.id}">
                        <div class="med-card-icon"><i class="fa-solid fa-capsules"></i></div>
                        <div class="med-card-name">${escapeHtml(med.name)}</div>
                        <div class="med-card-dosage">${escapeHtml(med.dosage)}</div>
                        <div class="med-card-frequency">${escapeHtml(med.frequency)}</div>
                        ${buttonHtml}
                    </div>
                `;
            }).join('');
        } else {
            container.innerHTML = `
                <div class="empty-state">
                    <i class="fa-solid fa-prescription-bottle"></i>
                    <p>No medications logged yet. Tell CareBuddy to add one!</p>
                </div>
            `;
        }
    } catch (err) {
        console.error('Error loading medications:', err);
    }
}

// Mark medication taken action
async function markMedicationTaken(medName) {
    if (!currentUsername) return;
    try {
        const response = await fetch('/api/medications/take', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                username: currentUsername,
                medication_name: medName,
                notes: "Marked taken via checklist button."
            })
        });
        if (response.ok) {
            loadMedications();
            loadSymptoms();
            loadAuditLogs();
        }
    } catch (err) {
        console.error('Error marking medication taken:', err);
    }
}

// 2. Load Symptoms List
async function loadSymptoms() {
    if (!currentUsername) return;
    try {
        const response = await fetch(`/api/symptoms?username=${encodeURIComponent(currentUsername)}`);
        const data = await response.json();
        const container = document.getElementById('symptoms-list-container');
        
        if (data.symptoms && data.symptoms.length > 0) {
            container.innerHTML = data.symptoms.map(item => {
                const formattedTime = formatTimestamp(item.logged_at);
                const isSystemLog = item.symptom.startsWith("Medication Taken: ");
                const itemIcon = isSystemLog ? '<i class="fa-solid fa-circle-check" style="color:var(--color-success); margin-right:4px;"></i>' : '';
                return `
                    <div class="symptom-item" id="symptom-item-${item.id}">
                        <div class="symptom-info">
                            <span class="symptom-name">${itemIcon}${escapeHtml(item.symptom)}</span>
                            <span class="symptom-notes">${escapeHtml(item.notes) || 'No extra notes.'}</span>
                        </div>
                        <div class="symptom-meta">
                            <span class="symptom-severity-badge severity-${item.severity}">
                                Severity ${item.severity}
                            </span>
                            <span class="symptom-time">${formattedTime}</span>
                        </div>
                    </div>
                `;
            }).join('');
        } else {
            container.innerHTML = `
                <div class="empty-state">
                    <i class="fa-solid fa-chart-line"></i>
                    <p>No symptoms logged recently.</p>
                </div>
            `;
        }
    } catch (err) {
        console.error('Error loading symptoms:', err);
    }
}

// 3. Load Audit Logs Table
async function loadAuditLogs() {
    if (!currentUsername) return;
    try {
        const response = await fetch(`/api/audit-logs?username=${encodeURIComponent(currentUsername)}`);
        const data = await response.json();
        const tbody = document.getElementById('audit-logs-body');
        
        if (data.audit_logs && data.audit_logs.length > 0) {
            tbody.innerHTML = data.audit_logs.map(log => {
                const formattedTime = formatTimestamp(log.timestamp);
                const statusClass = log.status.toLowerCase() === 'success' ? 'status-success' : 'status-failed';
                return `
                    <tr>
                        <td>${formattedTime}</td>
                        <td class="audit-actor">${escapeHtml(log.user)}</td>
                        <td>${escapeHtml(log.action)}</td>
                        <td class="audit-status ${statusClass}">${escapeHtml(log.status)}</td>
                    </tr>
                `;
            }).join('');
        } else {
            tbody.innerHTML = `<tr><td colspan="4" style="text-align:center;">No audit logs recorded yet.</td></tr>`;
        }
    } catch (err) {
        console.error('Error loading audit logs:', err);
    }
}

// Modal and Profile details managers
async function openProfileModal() {
    if (!currentUsername || !currentPin) return;
    
    // Fill readonly
    document.getElementById('edit-username').value = currentUsername;
    document.getElementById('edit-pin').value = "";
    document.getElementById('edit-new-pin').value = "";
    document.getElementById('edit-msg-box').style.display = 'none';
    
    try {
        const res = await fetch(`/api/profiles/detail?username=${encodeURIComponent(currentUsername)}&pin=${encodeURIComponent(currentPin)}`);
        if (res.ok) {
            const data = await res.json();
            document.getElementById('edit-fullname').value = data.profile.full_name;
            document.getElementById('edit-dob').value = data.profile.dob;
            document.getElementById('edit-blood').value = data.profile.blood_type;
            document.getElementById('edit-allergies').value = data.profile.allergies;
            document.getElementById('edit-emergency').value = data.profile.emergency_contact;
            document.getElementById('edit-conditions').value = data.profile.medical_history;
            
            document.getElementById('profile-modal').style.display = 'flex';
        }
    } catch (err) {
        console.error("Error opening profile:", err);
    }
}

function closeProfileModal() {
    document.getElementById('profile-modal').style.display = 'none';
}

async function handleUpdateProfile(e) {
    e.preventDefault();
    const pin = document.getElementById('edit-pin').value;
    const newPin = document.getElementById('edit-new-pin').value.trim();
    const fullName = document.getElementById('edit-fullname').value.trim();
    const dob = document.getElementById('edit-dob').value;
    const bloodType = document.getElementById('edit-blood').value;
    const allergies = document.getElementById('edit-allergies').value.trim();
    const emergencyContact = document.getElementById('edit-emergency').value.trim();
    const medicalHistory = document.getElementById('edit-conditions').value.trim();
    
    const msgBox = document.getElementById('edit-msg-box');
    msgBox.style.display = 'none';
    
    try {
        const payload = {
            username: currentUsername,
            pin: pin,
            full_name: fullName,
            dob: dob,
            blood_type: bloodType,
            allergies: allergies,
            emergency_contact: emergencyContact,
            medical_history: medicalHistory
        };
        if (newPin) {
            payload.new_pin = newPin;
        }
        
        const res = await fetch('/api/profiles/update', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await res.json();
        if (res.ok) {
            msgBox.textContent = "Profile updated successfully.";
            msgBox.className = "msg-box msg-success";
            msgBox.style.display = 'block';
            document.getElementById('edit-pin').value = "";
            document.getElementById('edit-new-pin').value = "";
            
            // Update local memory PIN
            currentPin = newPin || pin;
            loadAuditLogs();
        } else {
            msgBox.textContent = data.detail || "Verification failed.";
            msgBox.className = "msg-box msg-error";
            msgBox.style.display = 'block';
        }
    } catch (err) {
        msgBox.textContent = "Network error. Failed to save.";
        msgBox.className = "msg-box msg-error";
        msgBox.style.display = 'block';
        console.error(err);
    }
}

// Exports the profile data as a decrypted JSON file download
async function handleExportProfile() {
    if (!currentUsername || !currentPin) return;
    
    try {
        const res = await fetch(`/api/profiles/export?username=${encodeURIComponent(currentUsername)}&pin=${encodeURIComponent(currentPin)}`);
        if (res.ok) {
            const result = await res.json();
            const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(result.data, null, 2));
            const downloadAnchor = document.createElement('a');
            downloadAnchor.setAttribute("href", dataStr);
            downloadAnchor.setAttribute("download", `carebuddy_${currentUsername}_health_data.json`);
            document.body.appendChild(downloadAnchor);
            downloadAnchor.click();
            downloadAnchor.remove();
            
            const msgBox = document.getElementById('edit-msg-box');
            msgBox.textContent = "Export download initiated successfully.";
            msgBox.className = "msg-box msg-success";
            msgBox.style.display = 'block';
        } else {
            const data = await res.json();
            alert("Export failed: " + (data.detail || "Verification error"));
        }
    } catch (err) {
        console.error("Export error:", err);
        alert("Failed to export data. Server unreachable.");
    }
}

// Prompts for confirmation and deletes the profile
async function handleDeleteProfile() {
    if (!currentUsername || !currentPin) return;
    
    const confirmText = prompt(`Type "DELETE" to confirm that you want to permanently delete profile "${currentUsername}" and all its logs. This action CANNOT be undone.`);
    if (confirmText !== "DELETE") {
        return;
    }
    
    const pin = prompt(`Enter your 4-digit PIN to authorize deletion of "${currentUsername}":`);
    if (!pin) return;
    
    try {
        const res = await fetch('/api/profiles/delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username: currentUsername, pin: pin })
        });
        
        const data = await res.json();
        if (res.ok) {
            alert("Profile successfully deleted.");
            closeProfileModal();
            lockProfile();
        } else {
            alert("Delete authorization failed: " + (data.detail || "Incorrect PIN"));
        }
    } catch (err) {
        console.error("Delete error:", err);
        alert("Failed to delete profile. Server unreachable.");
    }
}

// Emergency Quick SOS screen managers
async function openEmergencyInfoQuick() {
    // Populate SOS selector
    await fetchProfiles();
    
    const sosSelect = document.getElementById('sos-profile-select');
    
    // Clear details first
    document.getElementById('sos-details').style.display = 'none';
    
    // Preselect current user if unlocked
    if (currentUsername) {
        sosSelect.value = currentUsername;
        loadEmergencyCardDetails();
    }
    
    document.getElementById('sos-modal').style.display = 'flex';
}

function closeEmergencyInfoQuick() {
    document.getElementById('sos-modal').style.display = 'none';
}

async function loadEmergencyCardDetails() {
    const username = document.getElementById('sos-profile-select').value;
    if (!username) return;
    
    try {
        // Fetch public list but wait: profile detail endpoint requires PIN check.
        // For security bypass in SOS ONLY, let's look:
        // Wait, does `/api/profiles/detail` require a PIN check?
        // Yes, `app.py` has: `valid = secure_db.db_verify_profile_pin(username, pin)`
        // If it's a quick SOS button on the lock screen, they don't have the PIN!
        // Wait, how can a first responder read the emergency card without the PIN?
        // Ah! If they are on the lock screen, they can choose the profile and click "SOS".
        // But if the details are encrypted, how does the server decrypt it without PIN?
        // The server decrypts it using the global `CAREBUDDY_SECRET_KEY`!
        // So we can create a special endpoint `/api/profiles/emergency` that only returns 
        // NON-SENSITIVE or specific emergency details (Full Name, Dob, Blood Type, Allergies, Chronic Conditions, Emergency Contacts)
        // without requiring a PIN check! This is perfect! Let's check:
        // Wait, did we define `/api/profiles/emergency` in `app.py`?
        // No, we didn't! We should add it to `app.py` so the JS can fetch emergency details without PIN!
        // Yes! That is a very important detail. Let's make sure we add it.
        // Let's call the endpoint `/api/profiles/emergency?username=username`.
        const res = await fetch(`/api/profiles/emergency?username=${encodeURIComponent(username)}`);
        if (res.ok) {
            const data = await res.json();
            document.getElementById('sos-name').textContent = data.profile.full_name;
            document.getElementById('sos-dob').textContent = data.profile.dob;
            document.getElementById('sos-blood').textContent = data.profile.blood_type;
            document.getElementById('sos-allergies').textContent = data.profile.allergies;
            document.getElementById('sos-conditions').textContent = data.profile.medical_history;
            document.getElementById('sos-contact').textContent = data.profile.emergency_contact;
            
            document.getElementById('sos-details').style.display = 'block';
        }
    } catch (err) {
        console.error("Error fetching emergency info:", err);
    }
}

// Scroll chat container to bottom
function scrollChatToBottom() {
    chatMessagesContainer.scrollTop = chatMessagesContainer.scrollHeight;
}

// Append a message to the chat UI
function appendChatMessage(sender, text) {
    const isBot = sender === 'bot';
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${isBot ? 'bot-message' : 'user-message'}`;
    
    // Convert newlines to HTML line breaks for bubble text
    const formattedText = text.replace(/\n/g, '<br>');
    
    messageDiv.innerHTML = `
        <div class="message-avatar">
            <i class="fa-solid ${isBot ? 'fa-user-doctor' : 'fa-user-nurse'}"></i>
        </div>
        <div class="message-bubble">
            <p>${formattedText}</p>
        </div>
    `;
    
    chatMessagesContainer.appendChild(messageDiv);
    scrollChatToBottom();
}

// Handle chat form submission
async function handleChatSubmit() {
    if (!currentUsername) return;
    
    const text = chatInputField.value.trim();
    if (!text) return;
    
    // Clear input
    chatInputField.value = '';
    
    // Append user message
    appendChatMessage('user', text);
    
    // Show typing indicator
    chatTypingIndicator.style.display = 'flex';
    scrollChatToBottom();
    
    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                message: text,
                session_id: sessionId,
                user_id: currentUsername
            })
        });
        
        const data = await response.json();
        
        // Hide typing indicator
        chatTypingIndicator.style.display = 'none';
        
        if (response.ok) {
            appendChatMessage('bot', data.response);
        } else {
            appendChatMessage('bot', `Error: ${data.detail || 'Failed to get response from server.'}`);
        }
        
        // Refresh dashboard contents to show any updates immediately
        loadMedications();
        loadSymptoms();
        loadAuditLogs();
        
    } catch (err) {
        chatTypingIndicator.style.display = 'none';
        appendChatMessage('bot', `Network Error: Could not reach backend server.`);
        console.error('Chat error:', err);
    }
}

// Helper to escape HTML tags
function escapeHtml(text) {
    if (!text) return '';
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

// Hook form submit
chatForm.addEventListener('submit', (e) => {
    e.preventDefault();
    handleChatSubmit();
});

// Setup input Enter key listener
chatInputField.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        e.preventDefault();
        handleChatSubmit();
    }
});

// Login profile selector change helper to autofocus PIN input
function handleProfileSelectChange() {
    document.getElementById('pin-input').focus();
}

// Initialize on window load
window.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});
