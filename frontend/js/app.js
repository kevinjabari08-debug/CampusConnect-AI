
const API_URL = window.location.protocol.startsWith("http")
    ? window.location.origin
    : "http://127.0.0.1:8000";

const RECENT_TICKETS_KEY = "campusconnect_recent_tickets";
const STATUS_STAGES = ["Open", "Pending", "In Progress", "Resolved"];

// DOM Elements
const chatForm = document.getElementById("chatForm");
const chatInput = document.getElementById("chatInput");
const chatMessages = document.getElementById("chatMessages");
const chatButton = document.getElementById("chatButton");
const clearChatBtn = document.getElementById("clearChatBtn");

const ticketForm = document.getElementById("ticketForm");
const ticketMessageInput = document.getElementById("ticketMessage");
const ticketButton = document.getElementById("ticketButton");
const ticketResult = document.getElementById("ticketResult");
const deptPreview = document.getElementById("deptPreview");
const charCount = document.getElementById("charCount");

const trackForm = document.getElementById("trackForm");
const ticketIdInput = document.getElementById("ticketId");
const trackButton = document.getElementById("trackButton");
const trackResult = document.getElementById("trackResult");
const recentTicketsWrap = document.getElementById("recentTicketsWrap");
const recentTicketsList = document.getElementById("recentTicketsList");

const systemBadge = document.getElementById("systemBadge");
const systemBadgeText = document.getElementById("systemBadgeText");
const docCountStat = document.getElementById("docCountStat");
const kbSourcesList = document.getElementById("kbSourcesList");

// --------------------------------------------------
// DEPARTMENT PREDICTION
// --------------------------------------------------

function predictDepartment(message) {
    const text = (message || "").toLowerCase();

    if (/\b(exams?|hall\s+tickets?|results?|marks?|revaluation)\b/.test(text)) {
        return "Examination Department";
    }

    if (/\b(fees?|payments?|scholarships?|refunds?|receipts?)\b/.test(text)) {
        return "Accounts Department";
    }

    if (/\b(leaves?|attendance|class(?:es)?|syllabus|timetable)\b/.test(text)) {
        return "Academic Department";
    }

    if (/\b(wi-?fi|wi\s+fi|wireless|internet|network|computers?|technical|portal|login)\b/.test(text)) {
        return "IT Support Department";
    }

    if (/\b(library|books?|borrow)\b/.test(text)) {
        return "Library Department";
    }

    if (/\b(hostel|mess|warden|room)\b/.test(text)) {
        return "Hostel Administration";
    }

    if (/\b(admissions?|bonafide|transfer\s+certificate)\b/.test(text)) {
        return "Admissions Office";
    }

    return "General Administration";
}

// --------------------------------------------------
// SYSTEM HEALTH STATUS
// --------------------------------------------------

async function loadSystemStatus() {
    try {
        const response = await fetch(`${API_URL}/api/health`);

        if (!response.ok) {
            throw new Error("Health check failed");
        }

        const health = await response.json();

        systemBadge.classList.remove(
            "status-checking",
            "status-healthy",
            "status-degraded",
            "status-offline"
        );

        if (health.status === "healthy") {
            systemBadge.classList.add("status-healthy");

            systemBadgeText.textContent =
                `AI Online • ${health.rag?.chunks ?? 0} Chunks`;
        } else {
            systemBadge.classList.add("status-degraded");

            const ollamaLabel = health.ollama?.available
                ? "Ollama Ready"
                : "Ollama Offline";

            systemBadgeText.textContent = `Degraded • ${ollamaLabel}`;
        }

        // Knowledge base details are admin-only.
        // Do not fetch /api/rag/documents from the public frontend.

        if (docCountStat) {
            docCountStat.textContent =
                `${health.rag?.chunks ?? 0} Indexed Chunks`;
        }

        if (kbSourcesList) {
            kbSourcesList.textContent =
                health.rag?.available
                    ? "Knowledge base is connected."
                    : "Knowledge base is not available.";
        }

    } catch (error) {
        systemBadge.classList.remove("status-checking");
        systemBadge.classList.add("status-offline");

        systemBadgeText.textContent = "Backend Offline";

        if (kbSourcesList) {
            kbSourcesList.textContent =
                "Connect FastAPI backend to load system status.";
        }

        if (docCountStat) {
            docCountStat.textContent = "Unavailable";
        }
    }
}

// --------------------------------------------------
// CHAT MESSAGE BUILDER
// --------------------------------------------------

function appendChatMessage(role, text, options = {}) {
    const row = document.createElement("div");
    row.className = `message-row ${role === "user" ? "user-row" : "bot-row"}`;

    const avatar = document.createElement("div");
    avatar.className = `avatar ${role === "user" ? "user-avatar" : "bot-avatar"}`;
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = role === "user" ? "You" : "AI";

    const bubble = document.createElement("div");
    bubble.className = `bubble ${role === "user" ? "user-message" : "bot-message"}`;

    if (options.loading) {
        const dots = document.createElement("div");
        dots.className = "typing-dots";
        dots.setAttribute("aria-label", "Thinking");

        dots.append(
            document.createElement("span"),
            document.createElement("span"),
            document.createElement("span")
        );

        bubble.appendChild(dots);
    } else {
        const p = document.createElement("p");
        p.textContent = text;
        bubble.appendChild(p);
    }

    if (options.sources && options.sources.length > 0) {
        const sourcesRow = document.createElement("div");
        sourcesRow.className = "sources-row";

        for (const src of options.sources) {
            const pill = document.createElement("span");
            pill.className = "source-pill";
            pill.textContent = `Source: ${src}`;
            sourcesRow.appendChild(pill);
        }

        bubble.appendChild(sourcesRow);
    }

    if (options.escalateQuestion) {
        const btn = document.createElement("button");

        btn.type = "button";
        btn.className = "escalate-btn";
        btn.textContent = "Create Support Ticket from this Question";

        btn.addEventListener("click", () => {
            ticketMessageInput.value = options.escalateQuestion;
            updateTicketFormMeta();

            ticketMessageInput.scrollIntoView({
                behavior: "smooth",
                block: "center"
            });

            ticketMessageInput.focus();
        });

        bubble.appendChild(btn);
    }

    row.appendChild(avatar);
    row.appendChild(bubble);

    chatMessages.appendChild(row);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    return row;
}

// --------------------------------------------------
// SEND AI CHAT QUESTION
// --------------------------------------------------

async function sendChatQuestion(message) {
    const clean = (message || "").trim();

    if (!clean) return;

    appendChatMessage("user", clean);

    chatInput.value = "";
    chatButton.disabled = true;
    chatButton.textContent = "Thinking...";

    const loadingRow = appendChatMessage("bot", "", {
        loading: true
    });

    try {
        const response = await fetch(`${API_URL}/api/ai/chat`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message: clean
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Chat request failed");
        }

        loadingRow.remove();

        const answerText =
            data.answer || data.message || "No answer received.";

        const shouldEscalate = answerText
            .toLowerCase()
            .includes("not available in the college documents");

        appendChatMessage("bot", answerText, {
            sources: data.sources || [],
            escalateQuestion: shouldEscalate ? clean : null
        });

    } catch (error) {
        loadingRow.remove();

        appendChatMessage(
            "bot",
            `Unable to connect: ${error.message}`,
            {
                escalateQuestion: clean
            }
        );

    } finally {
        chatButton.disabled = false;
        chatButton.textContent = "Send";
    }
}

// Chat form
chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendChatQuestion(chatInput.value);
});

// Clear chat
clearChatBtn.addEventListener("click", () => {
    chatMessages.replaceChildren();

    appendChatMessage(
        "bot",
        "Chat cleared! Ask any question about attendance, exams, library hours, hostel rules, fees, or campus support."
    );
});

// Suggested question chips
document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", () => {
        if (chatButton.disabled) return;

        const question = chip.getAttribute("data-question");
        sendChatQuestion(question);
    });
});

// --------------------------------------------------
// TICKET CARD RENDERER
// --------------------------------------------------

function renderTicketInfo(container, title, rows, options = {}) {
    container.replaceChildren();

    const card = document.createElement("div");
    card.className = "ticket-summary";

    const header = document.createElement("div");
    header.className = "ticket-summary-header";

    const heading = document.createElement("h3");
    heading.textContent = title;

    header.appendChild(heading);

    if (options.status) {
        const badge = document.createElement("span");

        const slug = options.status.toLowerCase().replace(/\s+/g, "-");

        badge.className = `status-badge badge-${slug}`;
        badge.textContent = options.status;

        header.appendChild(badge);
    }

    card.appendChild(header);

    if (options.showStepper && options.status) {
        const stepper = document.createElement("div");
        stepper.className = "status-stepper";

        const currentIdx = STATUS_STAGES.indexOf(options.status);

        STATUS_STAGES.forEach((stage, idx) => {
            const step = document.createElement("div");
            step.className = "step-item";

            if (options.status === "Resolved" && stage === "Resolved") {
                step.classList.add("resolved-active");
            } else if (idx === currentIdx) {
                step.classList.add("active");
            } else if (idx < currentIdx) {
                step.classList.add("done");
            }

            step.textContent = stage;
            stepper.appendChild(step);
        });

        card.appendChild(stepper);
    }

    for (const [label, value] of rows) {
        const line = document.createElement("div");
        line.className = "ticket-row";

        const strong = document.createElement("strong");
        strong.textContent = `${label}: `;

        line.appendChild(strong);
        line.appendChild(
            document.createTextNode(value ?? "N/A")
        );

        card.appendChild(line);
    }

    if (options.ticketId) {
        const actions = document.createElement("div");
        actions.className = "ticket-actions";

        const copyBtn = document.createElement("button");

        copyBtn.type = "button";
        copyBtn.className = "btn-secondary";
        copyBtn.textContent = "Copy Ticket ID";

        copyBtn.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(options.ticketId);

                copyBtn.textContent = "Copied!";

                setTimeout(() => {
                    copyBtn.textContent = "Copy Ticket ID";
                }, 1500);

            } catch {
                copyBtn.textContent = options.ticketId;
            }
        });

        actions.appendChild(copyBtn);

        if (options.allowQuickTrack) {
            const trackNowBtn = document.createElement("button");

            trackNowBtn.type = "button";
            trackNowBtn.className = "btn-secondary";
            trackNowBtn.textContent = "Track This Ticket";

            trackNowBtn.addEventListener("click", () => {
                lookupTicket(options.ticketId);
            });

            actions.appendChild(trackNowBtn);
        }

        card.appendChild(actions);
    }

    container.appendChild(card);
}

// Display errors
function renderError(container, message) {
    container.replaceChildren();

    const errorEl = document.createElement("p");
    errorEl.className = "error-text";
    errorEl.textContent = message;

    container.appendChild(errorEl);
}

// --------------------------------------------------
// RECENT TICKET HISTORY
// --------------------------------------------------

function getRecentTickets() {
    try {
        const raw = localStorage.getItem(RECENT_TICKETS_KEY);
        const parsed = JSON.parse(raw || "[]");

        return Array.isArray(parsed) ? parsed : [];

    } catch {
        return [];
    }
}

function saveRecentTicket(ticketId) {
    const clean = (ticketId || "").trim().toUpperCase();

    if (!clean) return;

    const list = [
        clean,
        ...getRecentTickets().filter((id) => id !== clean)
    ].slice(0, 5);

    try {
        localStorage.setItem(
            RECENT_TICKETS_KEY,
            JSON.stringify(list)
        );
    } catch {
        // Ignore storage restrictions
    }

    renderRecentTickets();
}

function renderRecentTickets() {
    const list = getRecentTickets();

    recentTicketsList.replaceChildren();

    if (list.length === 0) {
        recentTicketsWrap.hidden = true;
        return;
    }

    recentTicketsWrap.hidden = false;

    for (const id of list) {
        const pill = document.createElement("button");

        pill.type = "button";
        pill.className = "recent-pill";
        pill.textContent = id;

        pill.addEventListener("click", () => {
            lookupTicket(id);
        });

        recentTicketsList.appendChild(pill);
    }
}

// --------------------------------------------------
// TICKET FORM META
// --------------------------------------------------

function updateTicketFormMeta() {
    const val = ticketMessageInput.value;

    charCount.textContent = `${val.length} / 1000`;

    deptPreview.textContent =
        `Auto-routing: ${predictDepartment(val)}`;
}

ticketMessageInput.addEventListener("input", updateTicketFormMeta);

// --------------------------------------------------
// CREATE SUPPORT TICKET
// --------------------------------------------------

ticketForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = ticketMessageInput.value.trim();

    if (!message) {
        renderError(
            ticketResult,
            "Please describe your problem before submitting."
        );
        return;
    }

    ticketButton.disabled = true;
    ticketButton.textContent = "Submitting...";
    ticketResult.textContent = "Creating your ticket...";

    try {
        const response = await fetch(`${API_URL}/api/tickets`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                message
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Ticket creation failed");
        }

        saveRecentTicket(data.ticket_id);

        renderTicketInfo(
            ticketResult,
            "Ticket Created Successfully",
            [
                ["Ticket ID", data.ticket_id],
                ["Department", data.department],
                ["Status", data.status]
            ],
            {
                status: data.status,
                ticketId: data.ticket_id,
                allowQuickTrack: true
            }
        );

        ticketMessageInput.value = "";
        updateTicketFormMeta();

    } catch (error) {
        renderError(
            ticketResult,
            `Error: ${error.message}`
        );

    } finally {
        ticketButton.disabled = false;
        ticketButton.textContent = "Create Support Ticket";
    }
});

// --------------------------------------------------
// TRACK SUPPORT TICKET
// --------------------------------------------------

async function lookupTicket(rawId) {
    const ticketId = (rawId || "").trim().toUpperCase();

    if (!ticketId) {
        renderError(
            trackResult,
            "Please enter a valid ticket ID."
        );
        return;
    }

    ticketIdInput.value = ticketId;

    trackButton.disabled = true;
    trackButton.textContent = "Searching...";
    trackResult.textContent = "Searching for ticket...";

    try {
        const response = await fetch(
            `${API_URL}/api/tickets/${encodeURIComponent(ticketId)}`
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Ticket not found");
        }

        saveRecentTicket(data.ticket_id);

        const formattedDate = data.created_at
            ? new Date(data.created_at).toLocaleString()
            : "N/A";

        const rows = [
            ["Ticket ID", data.ticket_id],
            ["Issue", data.student_message],
            ["Department", data.department],
            ["Submitted", formattedDate]
        ];

        if (data.admin_note) {
            rows.push(["Admin Note", data.admin_note]);
        }

        renderTicketInfo(
            trackResult,
            "Ticket Details",
            rows,
            {
                status: data.status,
                showStepper: true,
                ticketId: data.ticket_id
            }
        );

    } catch (error) {
        renderError(
            trackResult,
            `Error: ${error.message}`
        );

    } finally {
        trackButton.disabled = false;
        trackButton.textContent = "Track";
    }
}

// Track form
trackForm.addEventListener("submit", (event) => {
    event.preventDefault();
    lookupTicket(ticketIdInput.value);
});

// --------------------------------------------------
// INITIALIZE APPLICATION
// --------------------------------------------------

renderRecentTickets();
updateTicketFormMeta();
loadSystemStatus();
