
# 🎓 CampusConnect AI
### Intelligent Campus Helpdesk with RAG & Automated Ticket Management

CampusConnect AI is an intelligent, local-first university helpdesk platform that helps students get instant answers to campus-related questions and raise support tickets automatically.

It uses Retrieval-Augmented Generation (RAG), locally hosted AI models, and automated ticket routing to make campus support faster and easier.

---

## 🚀 Project Overview

Students often face difficulties getting information about college rules, examinations, attendance, fees, and technical support.

CampusConnect AI solves this problem through an AI-powered helpdesk that:

- Answers student questions using approved college documents.
- Retrieves relevant information using RAG.
- Generates answers using a locally running LLM.
- Automatically creates support tickets.
- Assigns tickets to the appropriate department.
- Allows administrators to track and manage tickets.

**No paid external LLM API is required.**

---

## ✨ Key Features

### 1. AI-Powered Student Assistant
- Ask questions in natural language.
- Get answers based on college documents.
- Uses Retrieval-Augmented Generation.
- Displays supporting document sources.

### 2. Automated Ticket Management
- Students can submit complaints and requests.
- Automatically categorizes student issues.
- Assigns tickets to relevant departments.
- Generates unique ticket IDs.
- Tracks ticket status.

### 3. Admin Dashboard
- View all student support tickets.
- Search and filter tickets.
- Update ticket status.
- Add resolution notes.
- View ticket analytics.
- Upload and re-index college documents.

### 4. Local AI Processing
- Runs AI models through Ollama.
- Uses ChromaDB for vector storage.
- Generates embeddings locally.
- Reduces dependency on paid external AI services.

## 📸 Project Screenshots

### Student Dashboard

![CampusConnect AI Student Dashboard](screenshots/student-dashboard.png)

### Admin Dashboard

![CampusConnect AI Admin Dashboard](screenshots/admin-dashboard.webp)

---

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| FastAPI | Backend API |
| HTML, CSS, JavaScript | Student frontend |
| Ollama | Local AI model execution |
| Llama 3.2 (3B) | AI answer generation |
| Nomic Embed Text | Text embeddings |
| ChromaDB | Vector database |
| SQLite | Ticket storage |
| Streamlit | Admin dashboard |
| Git & GitHub | Version control |

---

## 🏗️ System Architecture

```text
             STUDENT
                |
                v
       Student Web Interface
                |
                v
          FastAPI Backend
                |
          +-----+------+
          |            |
          v            v
      AI Assistant   Ticket System
          |            |
          v            v
       RAG Engine   Classification
          |            |
          v            v
       ChromaDB      SQLite
          |
          v
      Ollama LLM
          |
          v
     AI Response

                |
                v
         Admin Dashboard
             Streamlit
```

---

## 📂 Project Structure

```text
CampusConnect-AI/
│
├── backend/
│   ├── main.py
│   ├── rag_engine.py
│   ├── ticket_manager.py
│   ├── document_processor.py
│   ├── index_documents.py
│   └── admin_dashboard.py
│
├── frontend/
│   ├── index.html
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
│
├── rag_engine/
│   ├── ingest.py
│   ├── search.py
│   └── answer.py
│
├── data/
│   └── college_documents/
│
├── documents/
│   └── college_faq.txt
│
├── tests/
│   └── test_campusconnect.py
│
├── requirements.txt
├── start_app.ps1
├── .gitignore
└── README.md
```

---

## ⚙️ Installation & Setup

### Prerequisites

- Python 3.10 or above
- Git
- VS Code
- Ollama

### Step 1: Clone Repository

```bash
git clone https://github.com/kevinjabari08-debug/CampusConnect-AI.git
cd CampusConnect-AI
```

### Step 2: Create Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 4: Install Ollama Models

```powershell
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

Make sure Ollama is running.

### Step 5: Index College Documents

```powershell
python rag_engine\ingest.py
```

### Step 6: Run the Application

```powershell
.\start_app.ps1
```

Alternatively, start the backend and admin dashboard separately:

**Terminal 1:**
```powershell
python -m uvicorn backend.main:app --reload
```

**Terminal 2:**
```powershell
python -m streamlit run backend\admin_dashboard.py
```

---

## 🌐 Application URLs

| Service | URL |
|---|---|
| Student Portal | http://127.0.0.1:8000 |
| FastAPI Swagger | http://127.0.0.1:8000/docs |
| Admin Dashboard | http://localhost:8501 |

---

## 🔗 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Student interface |
| GET | `/api/health` | System health |
| POST | `/api/ai/chat` | AI chatbot |
| POST | `/api/tickets` | Create ticket |
| GET | `/api/tickets` | List tickets |
| GET | `/api/tickets/{ticket_id}` | Track ticket |
| PUT | `/api/tickets/{ticket_id}/status` | Update ticket |
| GET | `/api/rag/documents` | List documents |
| POST | `/api/rag/ingest` | Re-index documents |
| POST | `/api/rag/upload` | Upload documents |

---

## 🧪 Running Tests

```powershell
python -m unittest discover -s tests -v
```

---

## 🔮 Future Enhancements

- Machine-learning-based ticket classification.
- Student login and authentication.
- Role-based admin access.
- Email and notification integration.
- Multilingual support (Tamil and English).
- Cloud deployment.
- Advanced analytics and reporting.

---

## 🎯 Project Objective

To develop an intelligent campus support platform that improves communication between students and college administration through locally hosted AI, document-based question answering, and automated ticket management.

---

## 👨‍💻 Developer

**Jabarinathan V**

B.Tech – Computer Science and Engineering (Artificial Intelligence)

Vels Institute of Science, Technology & Advanced Studies (VISTAS)

---

## 📌 GitHub Repository

[CampusConnect-AI](https://github.com/kevinjabari08-debug/CampusConnect-AI)

---

⭐ If you find this project interesting, consider giving the repository a star!
