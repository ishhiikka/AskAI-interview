const authScreen = document.getElementById("auth-screen");
const dashboardScreen = document.getElementById("dashboard-screen");
const setupForm = document.getElementById("setup-form");
const setupScreen = document.getElementById("setup-screen");
const loadingScreen = document.getElementById("loading-screen");
const interviewScreen = document.getElementById("interview-screen");
const reportScreen = document.getElementById("report-screen");
const orb = document.getElementById("avatar-orb");
const transcriptBox = document.getElementById("transcript-box");
const stopBtn = document.getElementById("stop-btn");
const statusBadge = document.getElementById("status-badge");

let ws = null;
let mediaRecorder = null;
let audioContext = null;
let isFinished = false;
let nextPlayTime = 0;
let activeSources = [];
let authToken = localStorage.getItem("askai_token") || localStorage.getItem("intervion_token") || null;
let editor = null;

// Automatically default to Groq Cloud API when served from a cloud host
const llmBackendSelect = document.getElementById("llm_backend");
if (llmBackendSelect && !["localhost", "127.0.0.1"].includes(window.location.hostname)) {
    llmBackendSelect.value = "Cloud API (Groq)";
}

// Auth Logic
document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const username = document.getElementById("login-username").value;
    const password = document.getElementById("login-password").value;
    
    if (!username || !password) {
        alert("Please fill out both username and password.");
        return;
    }
    
    try {
        const res = await fetch("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });
        const data = await res.json();
        if (res.ok) {
            authToken = data.token;
            localStorage.setItem("askai_token", authToken);
            showDashboard();
        } else {
            alert(data.detail || "Login failed");
        }
    } catch (e) {
        alert("Server error: " + e.message);
    }
});

document.getElementById("register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const full_name = document.getElementById("register-name").value;
    const email = document.getElementById("register-email").value;
    const username = document.getElementById("register-username").value;
    const password = document.getElementById("register-password").value;
    
    if (!full_name || !email || !username || !password) {
        alert("Please fill out all fields.");
        return;
    }
    
    try {
        const res = await fetch("/api/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password, email, full_name })
        });
        const data = await res.json();
        if (res.ok) {
            authToken = data.token;
            localStorage.setItem("askai_token", authToken);
            showDashboard();
        } else {
            alert(data.detail || "Registration failed");
        }
    } catch (e) {
        alert("Server error: " + e.message);
    }
});

document.getElementById("btn-show-register").addEventListener("click", () => {
    document.getElementById("login-panel").classList.add("hidden");
    document.getElementById("register-panel").classList.remove("hidden");
});

document.getElementById("btn-show-login").addEventListener("click", () => {
    document.getElementById("register-panel").classList.add("hidden");
    document.getElementById("login-panel").classList.remove("hidden");
});

document.getElementById("btn-new-interview").addEventListener("click", () => {
    dashboardScreen.classList.add("hidden");
    setupScreen.classList.remove("hidden");
});

async function showDashboard() {
    authScreen.classList.add("hidden");
    setupScreen.classList.add("hidden");
    dashboardScreen.classList.remove("hidden");

    try {
        const res = await fetch(`/api/history?token=${authToken}`);
        if (res.status === 401 || res.status === 404) {
            localStorage.removeItem("askai_token");
            localStorage.removeItem("intervion_token");
            authToken = null;
            dashboardScreen.classList.add("hidden");
            authScreen.classList.remove("hidden");
            return;
        }
        if (res.ok) {
            const data = await res.json();
            
            // 1. Populate User Profile
            if (data.user) {
                const fullName = data.user.full_name || data.user.username;
                document.getElementById("user-full-name").textContent = fullName;
                document.getElementById("user-username").textContent = `@${data.user.username}`;
                document.getElementById("user-email").textContent = data.user.email || "";
                document.getElementById("user-avatar-initial").textContent = (fullName[0] || "U").toUpperCase();
            }

            // 2. Populate Summary & Metrics
            if (data.stats) {
                document.getElementById("dashboard-summary").textContent = data.stats.latest_summary || "No interview summary recorded yet.";
                document.getElementById("dashboard-recommendation").textContent = data.stats.latest_recommendation || "Complete a session to receive personalized guidance.";
                document.getElementById("dashboard-avg-score").textContent = `${data.stats.average_score || 0}/100`;
                document.getElementById("dashboard-total-sessions").textContent = data.stats.total_interviews || "0";

                // Populate Areas to Improve
                const impList = document.getElementById("dashboard-improvements");
                impList.innerHTML = "";
                if (data.stats.areas_to_improve && data.stats.areas_to_improve.length > 0) {
                    data.stats.areas_to_improve.forEach(area => {
                        const li = document.createElement("li");
                        li.className = "flex items-start gap-2 text-xs sm:text-sm";
                        li.innerHTML = `<span class="text-yellow-400 font-bold mt-0.5">•</span><span>${area}</span>`;
                        impList.appendChild(li);
                    });
                } else {
                    impList.innerHTML = `<li class="text-xs text-gray-400">Complete an interview session to identify specific areas for growth.</li>`;
                }
            }

            // 3. Populate Past Interviews Table
            const tbody = document.getElementById("history-table-body");
            tbody.innerHTML = "";
            
            if (data.sessions && data.sessions.length > 0) {
                data.sessions.forEach((s, idx) => {
                    const tr = document.createElement("tr");
                    tr.className = "border-b border-gray-700/60 hover:bg-gray-700/30 transition-colors";
                    
                    // Score styling
                    let scoreBadge = `<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-gray-700 text-gray-300">${s.score}/100</span>`;
                    if (s.score >= 75) {
                        scoreBadge = `<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-green-900/60 text-green-300 border border-green-700">${s.score}/100</span>`;
                    } else if (s.score >= 50) {
                        scoreBadge = `<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-yellow-900/60 text-yellow-300 border border-yellow-700">${s.score}/100</span>`;
                    } else if (s.score > 0) {
                        scoreBadge = `<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-red-900/60 text-red-300 border border-red-700">${s.score}/100</span>`;
                    }

                    tr.innerHTML = `
                        <td class="px-4 py-3 text-xs text-gray-300">${s.date}</td>
                        <td class="px-4 py-3 font-semibold text-white">${s.company}</td>
                        <td class="px-4 py-3 text-xs text-gray-300">${s.role} <span class="text-gray-500">(${s.level})</span></td>
                        <td class="px-4 py-3">${scoreBadge}</td>
                        <td class="px-4 py-3 text-xs font-medium text-gray-300">${s.verdict}</td>
                        <td class="px-4 py-3 text-right">
                            <button class="btn-view-report px-3 py-1 bg-gray-700 hover:bg-blue-600 text-gray-200 hover:text-white rounded text-xs transition duration-150" data-idx="${idx}">
                                View Report
                            </button>
                        </td>
                    `;
                    tbody.appendChild(tr);
                });

                // Attach modal open handlers
                document.querySelectorAll(".btn-view-report").forEach(btn => {
                    btn.addEventListener("click", (e) => {
                        const idx = parseInt(e.target.getAttribute("data-idx"));
                        const s = data.sessions[idx];
                        if (s) openHistoryModal(s);
                    });
                });
            } else {
                tbody.innerHTML = `<tr><td colspan="6" class="text-center py-6 text-gray-500">No mock interviews recorded yet. Click "+ New Interview" to begin!</td></tr>`;
            }
        }
    } catch (e) {
        console.error("Failed to fetch history:", e);
    }
}

// Modal helper
function openHistoryModal(s) {
    document.getElementById("modal-company-role").textContent = `${s.company} — ${s.role} (${s.level})`;
    document.getElementById("modal-date").textContent = `Conducted on ${s.date}`;
    document.getElementById("modal-score").textContent = `${s.score}/100`;
    document.getElementById("modal-verdict").textContent = s.verdict;
    document.getElementById("modal-summary").textContent = s.summary || "No executive summary recorded.";

    const strList = document.getElementById("modal-strengths");
    strList.innerHTML = "";
    (s.strengths || []).forEach(st => {
        const li = document.createElement("li");
        li.textContent = st;
        strList.appendChild(li);
    });
    if (!s.strengths || s.strengths.length === 0) strList.innerHTML = "<li>No specific strengths recorded.</li>";

    const wList = document.getElementById("modal-weaknesses");
    wList.innerHTML = "";
    (s.weaknesses || []).forEach(w => {
        const li = document.createElement("li");
        li.textContent = w;
        wList.appendChild(li);
    });
    if (!s.weaknesses || s.weaknesses.length === 0) wList.innerHTML = "<li>No critical weaknesses logged.</li>";

    const recBox = document.getElementById("modal-recommendation");
    if (s.recommendation) {
        recBox.innerHTML = `<strong>Actionable Engineering Recommendation:</strong> ${s.recommendation}`;
        recBox.classList.remove("hidden");
    } else {
        recBox.classList.add("hidden");
    }

    document.getElementById("history-modal").classList.remove("hidden");
}

document.getElementById("modal-close").addEventListener("click", () => {
    document.getElementById("history-modal").classList.add("hidden");
});

document.getElementById("history-modal").addEventListener("click", (e) => {
    if (e.target.id === "history-modal") {
        document.getElementById("history-modal").classList.add("hidden");
    }
});

// Logout Handler
const logoutBtn = document.getElementById("btn-logout");
if (logoutBtn) {
    logoutBtn.addEventListener("click", () => {
        localStorage.removeItem("askai_token");
        localStorage.removeItem("intervion_token");
        authToken = null;
        location.reload();
    });
}

// Initial Routing
if (authToken) {
    showDashboard();
}

// Custom Company Toggle
const companiesSelect = document.getElementById("companies");
const customCompanyInput = document.getElementById("custom-company");
if (companiesSelect && customCompanyInput) {
    companiesSelect.addEventListener("change", () => {
        if (companiesSelect.value === "Other") {
            customCompanyInput.classList.remove("hidden");
            customCompanyInput.focus();
        } else {
            customCompanyInput.classList.add("hidden");
        }
    });
}

setupForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    
    // Create & unlock AudioContext inside user gesture to bypass browser autoplay restrictions
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
    }
    if (audioContext.state === "suspended") {
        try { await audioContext.resume(); } catch (err) {}
    }

    // Switch to loading screen
    setupScreen.classList.add("hidden");
    loadingScreen.classList.remove("hidden");
    
    const formData = new FormData();
    const resumeFile = document.getElementById("resume").files[0];
    if (resumeFile) formData.append("resume", resumeFile);

    // Determine target company (handle custom company)
    let selectedCompany = document.getElementById("companies").value;
    if (selectedCompany === "Other") {
        const customName = document.getElementById("custom-company").value.trim();
        selectedCompany = customName || "Custom Tech Firm";
    }
    formData.append("companies", selectedCompany);

    formData.append("roles", document.getElementById("roles").value);
    formData.append("level", document.getElementById("level").value);
    formData.append("llm_backend", document.getElementById("llm_backend").value);
    formData.append("interview_type", document.getElementById("interview_type").value);

    // Collect checked focus topics
    const checkedTopics = [];
    document.querySelectorAll("input[name='focus_topics']:checked").forEach(cb => {
        checkedTopics.push(cb.value);
    });
    formData.append("topics", checkedTopics.join(","));

    if (authToken) {
        formData.append("token", authToken);
    }
    
    try {
        const response = await fetch("/api/setup", {
            method: "POST",
            body: formData
        });
        const data = await response.json();
        
        if (data.status === "success") {
            startInterview(data.config);
        } else {
            alert("Setup failed: " + JSON.stringify(data));
            location.reload();
        }
    } catch (err) {
        alert("Error connecting to server: " + err);
        location.reload();
    }
});

async function startInterview(config) {
    loadingScreen.classList.add("hidden");
    interviewScreen.classList.remove("hidden");
    
    // Expand container to wide desktop layout
    const mainContainer = document.querySelector(".container");
    if (mainContainer) {
        mainContainer.classList.remove("max-w-4xl");
        mainContainer.classList.add("max-w-7xl");
    }
    
    // Language Starter Templates
    const langTemplates = {
        python: '# Write your Python solution here...\n\ndef solution():\n    pass\n',
        cpp: '#include <iostream>\n#include <vector>\n#include <string>\nusing namespace std;\n\n// Write your C++ solution here\nclass Solution {\npublic:\n    void solve() {\n        \n    }\n};\n\nint main() {\n    Solution s;\n    s.solve();\n    return 0;\n}\n',
        java: 'import java.util.*;\n\n// Write your Java solution here\npublic class Solution {\n    public static void main(String[] args) {\n        \n    }\n}\n',
        javascript: '// Write your JavaScript solution here...\n\nfunction solution() {\n    \n}\n',
        mysql: '-- MySQL Workspace\nCREATE TABLE employees (\n    id INT PRIMARY KEY AUTO_INCREMENT,\n    name VARCHAR(100) NOT NULL,\n    department VARCHAR(50),\n    salary DECIMAL(10, 2)\n);\n\n-- Write your MySQL query below\nSELECT department, AVG(salary) AS avg_salary\nFROM employees\nGROUP BY department\nHAVING avg_salary > 60000;\n',
        sql: '-- Write your SQL query or database schema here\nSELECT \n    id,\n    name,\n    salary\nFROM \n    Employees\nWHERE \n    department_id = 10\nORDER BY \n    salary DESC;\n'
    };

    // Init Monaco Editor
    if (window.require) {
        require(['vs/editor/editor.main'], function() {
            const containerEl = document.getElementById('monaco-container');
            containerEl.innerHTML = ""; // Clear any prior instance

            const langSelect = document.getElementById('editor-lang');
            const initialLang = langSelect ? langSelect.value : 'python';
            const monacoMode = (initialLang === 'mysql' || initialLang === 'sql') ? 'sql' : initialLang;

            editor = monaco.editor.create(containerEl, {
                value: langTemplates[initialLang] || langTemplates.python,
                language: monacoMode,
                theme: 'vs-dark',
                fontSize: 14,
                minimap: { enabled: false },
                automaticLayout: true,
                scrollBeyondLastLine: false
            });

            // Language switch handler
            if (langSelect) {
                langSelect.addEventListener('change', (e) => {
                    if (editor) {
                        const newLang = e.target.value;
                        const mode = (newLang === 'mysql' || newLang === 'sql') ? 'sql' : newLang;
                        monaco.editor.setModelLanguage(editor.getModel(), mode);
                        
                        // If current editor content is default boilerplate or empty, switch to new template
                        const currentVal = editor.getValue().trim();
                        const isDefault = Object.values(langTemplates).some(t => t.trim() === currentVal) || currentVal === "";
                        if (isDefault) {
                            editor.setValue(langTemplates[newLang] || "");
                        }
                    }
                });
            }

            const btnResetCode = document.getElementById('btn-reset-code');
            if (btnResetCode) {
                btnResetCode.addEventListener('click', () => {
                    if (editor) {
                        const curLang = langSelect ? langSelect.value : 'python';
                        editor.setValue(langTemplates[curLang] || "");
                    }
                });
            }

            // Send code updates over WS when user types (debounced)
            let typingTimer;
            editor.onDidChangeModelContent(() => {
                clearTimeout(typingTimer);
                typingTimer = setTimeout(() => {
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        const curLang = langSelect ? langSelect.value : 'python';
                        ws.send(JSON.stringify({
                            type: "code_update",
                            language: curLang,
                            code: editor.getValue()
                        }));
                    }
                }, 1000);
            });
        });
    }

    // Ensure AudioContext exists and start session timer
    if (!audioContext) {
        audioContext = new (window.AudioContext || window.webkitAudioContext)();
    }
    let sessionSeconds = 0;
    const timerEl = document.getElementById("session-timer");
    if (window._sessionTimerInterval) clearInterval(window._sessionTimerInterval);
    window._sessionTimerInterval = setInterval(() => {
        if (isFinished) {
            clearInterval(window._sessionTimerInterval);
            return;
        }
        sessionSeconds++;
        const mins = String(Math.floor(sessionSeconds / 60)).padStart(2, "0");
        const secs = String(sessionSeconds % 60).padStart(2, "0");
        if (timerEl) timerEl.textContent = `${mins}:${secs}`;
    }, 1000);
    
    // Connect WebSocket
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(`${protocol}//${window.location.host}/api/interview`);
    
    let wsKeepAlive = null;
    ws.onopen = async () => {
        statusBadge.textContent = "Analyzing Resume & Formulating Strategy...";
        statusBadge.className = "px-3 py-1 rounded-full bg-purple-600 text-white text-sm font-semibold animate-pulse";
        // Send config
        ws.send(JSON.stringify(config));
        wsKeepAlive = setInterval(() => {
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: "ping" }));
            }
        }, 25000);
        
        // Setup Mic
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ 
                audio: { echoCancellation: true, noiseSuppression: true }, 
                video: false 
            });
            
            const source = audioContext.createMediaStreamSource(stream);
            const processor = audioContext.createScriptProcessor(4096, 1, 1);
            
            let isMicActive = false;
            const btnToggleMic = document.getElementById("btn-toggle-mic");
            const micLabel = document.getElementById("mic-label");

            const btnInputMic = document.getElementById("btn-input-mic");
            const inputMicText = document.getElementById("input-mic-text");
            const textAnswerInput = document.getElementById("text-answer-input");
            
            function setMicState(active) {
                isMicActive = active;
                if (btnToggleMic) {
                    if (isMicActive) {
                        btnToggleMic.className = "flex-1 py-2 px-4 rounded-xl font-bold text-xs sm:text-sm transition-all duration-200 shadow-md flex items-center justify-center bg-red-600 hover:bg-red-700 text-white cursor-pointer active:scale-95 animate-pulse border border-red-400";
                        if (micLabel) micLabel.textContent = "Done Speaking (Click when finished)";
                    } else {
                        btnToggleMic.className = "flex-1 py-2 px-4 rounded-xl font-bold text-xs sm:text-sm transition-all duration-200 shadow-md flex items-center justify-center bg-emerald-600 hover:bg-emerald-700 text-white cursor-pointer active:scale-95";
                        if (micLabel) micLabel.textContent = "Click to Start Speaking";
                        for (let b = 1; b <= 5; b++) {
                            const el = document.getElementById(`audio-bar-${b}`);
                            if (el) el.style.height = "4px";
                        }
                    }
                }

                if (btnInputMic) {
                    if (isMicActive) {
                        btnInputMic.className = "bg-red-600 hover:bg-red-700 text-white px-3 py-2 rounded-lg transition duration-200 flex items-center justify-center text-xs sm:text-sm font-semibold cursor-pointer shrink-0 animate-pulse border border-red-400";
                        if (inputMicText) inputMicText.textContent = "Done";
                        if (textAnswerInput) textAnswerInput.placeholder = "Listening to your answer... Click 'Done' when finished";
                        const youTab = document.getElementById("tab-you");
                        if (youTab) youTab.click();
                    } else {
                        btnInputMic.className = "bg-emerald-600 hover:bg-emerald-700 text-white px-3 py-2 rounded-lg transition duration-200 flex items-center justify-center text-xs sm:text-sm font-semibold cursor-pointer shrink-0";
                        if (inputMicText) inputMicText.textContent = "Speak";
                        if (textAnswerInput) textAnswerInput.placeholder = "Type answer or click Speak...";
                    }
                }
            }
            window.setMicState = setMicState;

            async function handleMicToggle() {
                if (audioContext && audioContext.state === "suspended") {
                    try { await audioContext.resume(); } catch (err) {}
                }
                if (!isMicActive) {
                    setMicState(true);
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        ws.send(JSON.stringify({ type: "start_speaking" }));
                    }
                } else {
                    setMicState(false);
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        ws.send(JSON.stringify({ type: "done_speaking" }));
                    }
                }
            }

            if (btnToggleMic) {
                btnToggleMic.onclick = handleMicToggle;
            }
            if (btnInputMic) {
                btnInputMic.onclick = handleMicToggle;
            }

            const btnHint = document.getElementById("btn-hint");
            if (btnHint) {
                btnHint.onclick = () => {
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        ws.send(JSON.stringify({ type: "request_hint" }));
                    }
                };
            }

            const btnSkip = document.getElementById("btn-skip");
            if (btnSkip) {
                btnSkip.onclick = () => {
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        setMicState(false);
                        ws.send(JSON.stringify({ type: "skip_question" }));
                    }
                };
            }

            // Audio Analyser for Real-time Mic Meter
            const analyser = audioContext.createAnalyser();
            analyser.fftSize = 64;
            source.connect(analyser);
            
            const dataArray = new Uint8Array(analyser.frequencyBinCount);
            function updateVisualizer() {
                if (!isFinished && ws && ws.readyState === WebSocket.OPEN) {
                    if (isMicActive) {
                        analyser.getByteFrequencyData(dataArray);
                        let sum = 0;
                        for (let i = 0; i < dataArray.length; i++) sum += dataArray[i];
                        const avg = sum / dataArray.length; // 0 - 255
                        
                        const heights = [
                            Math.max(4, Math.min(14, (avg / 120) * 14 * 0.7)),
                            Math.max(4, Math.min(14, (avg / 120) * 14 * 1.0)),
                            Math.max(4, Math.min(14, (avg / 120) * 14 * 1.3)),
                            Math.max(4, Math.min(14, (avg / 120) * 14 * 0.9)),
                            Math.max(4, Math.min(14, (avg / 120) * 14 * 0.6)),
                        ];
                        
                        for (let b = 1; b <= 5; b++) {
                            const el = document.getElementById(`audio-bar-${b}`);
                            if (el) el.style.height = `${heights[b-1]}px`;
                        }
                    } else {
                        for (let b = 1; b <= 5; b++) {
                            const el = document.getElementById(`audio-bar-${b}`);
                            if (el) el.style.height = "4px";
                        }
                    }
                    requestAnimationFrame(updateVisualizer);
                }
            }
            updateVisualizer();

            // Zero gain node to prevent echo loop while keeping the graph active
            const zeroGain = audioContext.createGain();
            zeroGain.gain.value = 0;
            
            source.connect(processor);
            processor.connect(zeroGain);
            zeroGain.connect(audioContext.destination);
            
            processor.onaudioprocess = (e) => {
                if (!isMicActive) {
                    return; // Gated: completely ignores background noise when not actively speaking
                }

                if (ws.readyState === WebSocket.OPEN) {
                    const inputData = e.inputBuffer.getChannelData(0);
                    
                    // Downsample to 16kHz
                    const targetSampleRate = 16000;
                    const ratio = audioContext.sampleRate / targetSampleRate;
                    
                    let result;
                    if (ratio > 1.01 || ratio < 0.99) {
                        const newLength = Math.round(inputData.length / ratio);
                        result = new Float32Array(newLength);
                        for (let i = 0; i < newLength; i++) {
                            result[i] = inputData[Math.round(i * ratio)];
                        }
                    } else {
                        result = new Float32Array(inputData);
                    }
                    
                    ws.send(result.buffer);
                }
            };
            
            // Polyfill for mediaRecorder.stop()
            mediaRecorder = {
                stop: () => {
                    processor.disconnect();
                    zeroGain.disconnect();
                    source.disconnect();
                    stream.getTracks().forEach(t => t.stop());
                }
            };
            
        } catch (err) {
            alert("Microphone access denied or error: " + err);
        }
    };
    
    let expectingPlaybackComplete = false;
    let activeFallbackUtterances = 0;

    function maybeNotifyPlaybackComplete() {
        if (activeSources.length === 0 && activeFallbackUtterances === 0 && expectingPlaybackComplete) {
            expectingPlaybackComplete = false;
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({type: "playback_complete"}));
            }
        }
    }

    ws.onmessage = async (event) => {
        if (event.data instanceof Blob) {
            // Received TTS Audio
            if (audioContext && audioContext.state === "suspended") {
                try { await audioContext.resume(); } catch (err) {}
            }
            const arrayBuffer = await event.data.arrayBuffer();
            audioContext.decodeAudioData(
                arrayBuffer,
                (buffer) => {
                    const source = audioContext.createBufferSource();
                    source.buffer = buffer;
                    source.connect(audioContext.destination);
                    
                    const currentTime = audioContext.currentTime;
                    if (nextPlayTime < currentTime) {
                        nextPlayTime = currentTime + 0.1;
                    }
                    
                    source.start(nextPlayTime);
                    nextPlayTime += buffer.duration;
                    
                    activeSources.push(source);
                    source.onended = () => {
                        activeSources = activeSources.filter(s => s !== source);
                        maybeNotifyPlaybackComplete();
                    };
                },
                (decodeErr) => {
                    console.warn("Audio decode skipped:", decodeErr);
                    maybeNotifyPlaybackComplete();
                }
            );
            return;
        }
        
        const msg = JSON.parse(event.data);
        if (msg.type === "state") {
            setOrbState(msg.state);
        } else if (msg.type === "transcript") {
            addTranscript(msg.text, msg.is_final);
        } else if (msg.type === "report") {
            showReport(msg.report);
        } else if (msg.type === "tts_fallback") {
            if ("speechSynthesis" in window && msg.text && msg.text.trim()) {
                const utterance = new SpeechSynthesisUtterance(msg.text.trim());
                utterance.lang = "en-US";
                utterance.rate = 1.02;
                const voices = window.speechSynthesis.getVoices();
                const preferred = voices.find(v => v.lang.startsWith("en") && /Christopher|Guy|Andrew|Aria|Jenny|Natural|Google US English|Microsoft/i.test(v.name))
                    || voices.find(v => v.lang.startsWith("en"));
                if (preferred) utterance.voice = preferred;
                activeFallbackUtterances += 1;
                const finishUtterance = () => {
                    activeFallbackUtterances = Math.max(0, activeFallbackUtterances - 1);
                    maybeNotifyPlaybackComplete();
                };
                utterance.onend = finishUtterance;
                utterance.onerror = finishUtterance;
                window.speechSynthesis.speak(utterance);
            }
        } else if (msg.type === "interrupt") {
            expectingPlaybackComplete = false;
            activeFallbackUtterances = 0;
            if ("speechSynthesis" in window) {
                window.speechSynthesis.cancel();
            }
            activeSources.forEach(s => {
                try { s.stop(); } catch (e) {}
            });
            activeSources = [];
            if (audioContext) {
                nextPlayTime = audioContext.currentTime;
            } else {
                nextPlayTime = 0;
            }
        } else if (msg.type === "vision") {
            const badge = document.getElementById("vision-badge");
            if (badge) {
                badge.classList.remove("hidden");
                badge.textContent = `Anxiety: ${Math.round(msg.anxiety)}% | Conf: ${Math.round(msg.confidence)}%`;
                
                // Change color based on anxiety
                if (msg.anxiety > 60) {
                    badge.className = "px-3 py-1 rounded-full bg-red-600 text-white text-sm font-medium transition-all duration-300";
                } else if (msg.anxiety > 30) {
                    badge.className = "px-3 py-1 rounded-full bg-yellow-600 text-white text-sm font-medium transition-all duration-300";
                } else {
                    badge.className = "px-3 py-1 rounded-full bg-indigo-600 text-white text-sm font-medium transition-all duration-300";
                }
            }
        } else if (msg.type === "tts_complete") {
            if (activeSources.length === 0 && activeFallbackUtterances === 0) {
                ws.send(JSON.stringify({type: "playback_complete"}));
            } else {
                expectingPlaybackComplete = true;
            }
        }
    };
    ws.onclose = () => {
        if (wsKeepAlive) {
            clearInterval(wsKeepAlive);
            wsKeepAlive = null;
        }
        statusBadge.textContent = "Disconnected";
        statusBadge.className = "px-3 py-1 rounded-full bg-gray-600 text-white text-sm";
        if (mediaRecorder) mediaRecorder.stop();
        if ("speechSynthesis" in window) {
            window.speechSynthesis.cancel();
        }
        
        // Show disconnected banner only if not gracefully finished
        if (!isFinished) {
            const banner = document.createElement("div");
            banner.className = "fixed top-0 left-0 w-full bg-red-600 text-white text-center py-2 z-50 font-semibold shadow-lg";
            banner.innerHTML = "Connection lost! The server may have restarted. <a href='/' class='underline hover:text-gray-200'>Click here to refresh</a>.";
            document.body.appendChild(banner);
        }
    };
}

function setOrbState(state) {
    const statusBadge = document.getElementById("status-badge");
    if (state === "loading") {
        orb.className = "orb orb-thinking";
        if (statusBadge) {
            statusBadge.textContent = "Analyzing Resume & Formulating Strategy...";
            statusBadge.className = "px-3 py-1 rounded-full bg-purple-600 text-white text-sm font-semibold animate-pulse";
        }
    } else if (state === "evaluating") {
        orb.className = "orb orb-thinking";
        if (statusBadge) {
            statusBadge.textContent = "Evaluating Report...";
            statusBadge.className = "px-3 py-1 rounded-full bg-yellow-600 text-white text-sm";
        }
    } else if (state === "ai_speaking") {
        orb.className = "orb orb-talking";
        if (window.setMicState) window.setMicState(false);
        if (statusBadge) {
            statusBadge.textContent = "AI Speaking";
            statusBadge.className = "px-3 py-1 rounded-full bg-blue-600 text-white text-sm";
        }
    } else if (state === "question_asked" || state === "listening") {
        orb.className = "orb orb-listening";
        if (statusBadge) {
            statusBadge.textContent = "Your Turn (Click Start Speaking or Type)";
            statusBadge.className = "px-3 py-1 rounded-full bg-emerald-600 text-white text-sm animate-pulse";
        }
    }
}

let interviewTurn = 0;
const interviewStages = [
    "Intro & Technical Foundations",
    "Data Structures & Core CS Probe",
    "Live Coding & Algorithmic Design",
    "Systems, Edge Cases & Trade-offs",
    "Behavioural Alignment & Wrap-up"
];

function updateTurnProgress(turn) {
    interviewTurn = turn;
    const stageIdx = Math.min(interviewStages.length - 1, Math.max(0, turn - 1));
    const stageName = interviewStages[stageIdx];
    const turnLabel = document.getElementById("interview-turn-label");
    const stageLabel = document.getElementById("interview-stage-label");
    const progressBar = document.getElementById("interview-progress-bar");
    
    if (turnLabel) turnLabel.textContent = `Turn ${Math.min(5, Math.max(1, turn))} / 5`;
    if (stageLabel) stageLabel.textContent = `Phase: ${stageName}`;
    if (progressBar) {
        const pct = Math.min(100, Math.max(20, Math.round((turn / 5) * 100)));
        progressBar.style.width = `${pct}%`;
    }
}

// Text Answer Submission Handler (Dual Voice + Text Mode)
const textAnswerForm = document.getElementById("text-answer-form");
const textAnswerInput = document.getElementById("text-answer-input");
if (textAnswerForm && textAnswerInput) {
    textAnswerForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (audioContext && audioContext.state === "suspended") {
            try { await audioContext.resume(); } catch (err) {}
        }
        const val = textAnswerInput.value.trim();
        if (val && ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
                type: "text_answer",
                text: val
            }));
            textAnswerInput.value = "";
            // Auto switch to You transcript tab
            const youTab = document.getElementById("tab-you");
            if (youTab) youTab.click();
        }
    });
}

function addTranscript(text, isFinal) {
    if (!text.trim()) return;
    
    const isAI = text.startsWith("AI:");
    const cleanText = text.replace(/[*_`~#]/g, "").replace(/^(AI:|You:)\s*/i, "").trim();
    const targetBoxId = isAI ? "transcript-interviewer" : "transcript-you";
    const targetBox = document.getElementById(targetBoxId);
    
    if (isAI && isFinal && cleanText.length > 25) {
        // AI delivered a substantive turn/question
        if (!window._lastAIText || window._lastAIText !== cleanText) {
            window._lastAIText = cleanText;
            updateTurnProgress(interviewTurn + 1);
        }
    }

    // Check if the last element is a partial transcript
    const lastEl = targetBox.lastElementChild;
    if (lastEl && lastEl.classList.contains("partial")) {
        targetBox.removeChild(lastEl);
    }
    
    const div = document.createElement("div");
    div.className = "p-3 rounded-lg " + (isAI ? "bg-blue-900/50 text-blue-100" : "bg-gray-800 text-gray-200");
    if (!isFinal) {
        div.classList.add("partial", "opacity-50");
    }
    div.textContent = cleanText;
    
    targetBox.appendChild(div);
    targetBox.scrollTop = targetBox.scrollHeight;
}

// Tab Switching Logic
document.getElementById("tab-interviewer").addEventListener("click", (e) => {
    e.target.classList.add("text-blue-400", "border-b-2", "border-blue-400");
    e.target.classList.remove("text-gray-500");
    
    const youBtn = document.getElementById("tab-you");
    youBtn.classList.remove("text-blue-400", "border-b-2", "border-blue-400");
    youBtn.classList.add("text-gray-500");
    
    document.getElementById("transcript-interviewer").classList.remove("hidden");
    document.getElementById("transcript-you").classList.add("hidden");
});

document.getElementById("tab-you").addEventListener("click", (e) => {
    e.target.classList.add("text-blue-400", "border-b-2", "border-blue-400");
    e.target.classList.remove("text-gray-500");
    
    const intBtn = document.getElementById("tab-interviewer");
    intBtn.classList.remove("text-blue-400", "border-b-2", "border-blue-400");
    intBtn.classList.add("text-gray-500");
    
    document.getElementById("transcript-you").classList.remove("hidden");
    document.getElementById("transcript-interviewer").classList.add("hidden");
});

function showReport(report) {
    isFinished = true;
    if (window._sessionTimerInterval) clearInterval(window._sessionTimerInterval);
    document.getElementById("interview-screen").classList.add("hidden");
    reportScreen.classList.remove("hidden");
    
    document.getElementById("report-score").textContent = `${report.overall_score || 0}/100`;
    document.getElementById("report-verdict").textContent = report.verdict || "Complete";
    document.getElementById("report-summary").textContent = report.summary || "";

    const topicBox = document.getElementById("report-topic-scores");
    if (topicBox) {
        topicBox.innerHTML = "";
        const scores = report.topic_scores || {};
        Object.entries(scores).forEach(([topic, val]) => {
            const pct = Math.max(0, Math.min(100, Number(val) || 0));
            const color = pct >= 75 ? "bg-emerald-500" : (pct >= 50 ? "bg-amber-500" : "bg-red-500");
            const row = document.createElement("div");
            row.innerHTML = `
                <div class="flex justify-between text-xs text-gray-300 mb-1">
                    <span class="font-medium">${topic}</span>
                    <span class="font-mono font-semibold">${pct}/100</span>
                </div>
                <div class="w-full bg-gray-700 rounded-full h-2 overflow-hidden">
                    <div class="${color} h-2 rounded-full transition-all duration-500" style="width: ${pct}%"></div>
                </div>
            `;
            topicBox.appendChild(row);
        });
    }

    const strEl = document.getElementById("report-strengths");
    if (strEl) {
        strEl.innerHTML = "";
        const items = report.strengths || [];
        if (items.length === 0) strEl.innerHTML = "<li>Completed interview round.</li>";
        else items.forEach(s => { const li = document.createElement("li"); li.textContent = s; strEl.appendChild(li); });
    }

    const weakEl = document.getElementById("report-weaknesses");
    if (weakEl) {
        weakEl.innerHTML = "";
        const items = report.weaknesses || [];
        if (items.length === 0) weakEl.innerHTML = "<li>Continue practicing edge cases.</li>";
        else items.forEach(w => { const li = document.createElement("li"); li.textContent = w; weakEl.appendChild(li); });
    }

    const recEl = document.getElementById("report-recommendation");
    if (recEl) {
        recEl.textContent = report.key_recommendation || "Review your Q&A transcript and practice timed coding explanations.";
    }
}

stopBtn.addEventListener("click", () => {
    if (ws) {
        ws.send(JSON.stringify({type: "stop"}));
    }
});

