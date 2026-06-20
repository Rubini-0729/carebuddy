// CareBuddy Client-Side Orchestration

const chatForm = document.getElementById('chat-form');
const chatInputField = document.getElementById('chat-input-field');
const chatMessagesContainer = document.getElementById('chat-messages-container');
const chatTypingIndicator = document.getElementById('chat-typing-indicator');

// Session parameters
const sessionId = 'session_' + Math.random().toString(36).substr(2, 9);
const userId = 'user_capstone';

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

// 1. Load Medications Grid
async function loadMedications() {
    try {
        const response = await fetch('/api/medications');
        const data = await response.json();
        const container = document.getElementById('medications-grid-container');
        
        if (data.medications && data.medications.length > 0) {
            container.innerHTML = data.medications.map(med => `
                <div class="medication-card" id="med-card-${med.id}">
                    <div class="med-card-icon"><i class="fa-solid fa-capsules"></i></div>
                    <div class="med-card-name">${med.name}</div>
                    <div class="med-card-dosage">${med.dosage}</div>
                    <div class="med-card-frequency">${med.frequency}</div>
                </div>
            `).join('');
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

// 2. Load Symptoms List
async function loadSymptoms() {
    try {
        const response = await fetch('/api/symptoms');
        const data = await response.json();
        const container = document.getElementById('symptoms-list-container');
        
        if (data.symptoms && data.symptoms.length > 0) {
            container.innerHTML = data.symptoms.map(item => {
                const formattedTime = formatTimestamp(item.logged_at);
                return `
                    <div class="symptom-item" id="symptom-item-${item.id}">
                        <div class="symptom-info">
                            <span class="symptom-name">${item.symptom}</span>
                            <span class="symptom-notes">${item.notes || 'No extra notes.'}</span>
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
    try {
        const response = await fetch('/api/audit-logs');
        const data = await response.json();
        const tbody = document.getElementById('audit-logs-body');
        
        if (data.audit_logs && data.audit_logs.length > 0) {
            tbody.innerHTML = data.audit_logs.map(log => {
                const formattedTime = formatTimestamp(log.timestamp);
                const statusClass = log.status.toLowerCase() === 'success' ? 'status-success' : 'status-failed';
                return `
                    <tr>
                        <td>${formattedTime}</td>
                        <td class="audit-actor">${log.user}</td>
                        <td>${log.action}</td>
                        <td class="audit-status ${statusClass}">${log.status}</td>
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
                user_id: userId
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

// Initialize on window load
window.addEventListener('DOMContentLoaded', () => {
    loadMedications();
    loadSymptoms();
    loadAuditLogs();
});
