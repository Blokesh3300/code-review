# 🧠 Advanced AI Code Review, Rewrite, and Visual Video Audit Agent

A production-ready, enterprise-grade codebase quality assistant, repository-scale structure mapper, and visual screen-recording audit system. Built with a robust **FastAPI ASGI backend** (PostgreSQL database + SQLAlchemy 2.0 ORM + Alembic migrations) and a premium, responsive **glassmorphic Vanilla HTML5/JS/Tailwind CSS frontend**, it empowers developers to audit single code files, index complex multi-file projects, run semantic RAG companion search threads, explore AST dependency structures, and capture UI bottlenecks from video screen-recordings.

---

## 🚀 Enterprise Capabilities & Architecture

### 1. Repository-Scale Codebase Indexing & Import
- **ZIP Upload**: Safe unpacking and analysis of uploaded projects (up to 100MB) with strict traversal constraints and Zip Slip safeguards.
- **GitHub Repository Import**: Clone-free repository downloads directly from public GitHub archives, reusing the secure extraction pipeline.
- **Deduplicated Scanning Engine**: Converted multi-service walks into a unified helper `get_project_files` in `zip_handler.py`, significantly improving scan performance.

### 2. Multi-Agent Review Architecture
- Spawns **5 independent specialized reviewer agents** in parallel using `asyncio.gather`:
  1. **Security Reviewer**: Audits OWASP Top 10, injection vectors, and hardcoded credentials.
  2. **Performance Reviewer**: Audits algorithmic complexity, memory leaks, resource handles, and SQL query patterns.
  3. **Bug Detector**: Flags logical errors, syntax flaws, type exceptions, and boundary exceptions.
  4. **Architecture Reviewer**: Audits SOLID principle compliance, tight coupling, and separation of concerns.
  5. **Maintainability Reviewer**: Flags nesting depth, naming casing style guidelines, formatting issues, and dead comments.
- Findings are consolidated dynamically into an aggregated report page containing severity-weighted overall code quality scores.

### 3. Visual Screen Recording Audits
- Audits frontend visual layout, accessibility, and UI performance from screen recording videos (up to 100MB in `.mp4`, `.mov`, `.webm`).
- Downsamples recordings to a maximum of 60 keyframes using **OpenCV** to preserve API payload size and rate limits.
- Audits frames using **Gemini Vision (gemini-1.5-flash)**, generating visual logs grouped into **UI Problems**, **UX Problems**, **Performance Issues**, and **Accessibility (A11y) Issues**.

### 4. RAG Chatbot Companion & Dependency Mapper
- **Retrieval-Augmented Generation (RAG)**: Indexes codebase modules using Gemini `text-embedding-004` (768 dimensions) into **FAISS** (with a NumPy-based L2 distance fallback).
- **RAG Chat**: A contextual floating chat overlay allowing developers to query code logic. Automatically pulls relevant code snippets (up to 5 chunks) and feeds them into the system instruction templates.
- **Repo Map**: Builds a visual graph of module relationships. Parses Python AST definitions and generic regex syntax to extract imports, mapping local dependencies in an interactive dropdown explorer.

### 5. Authentication & API Key Manager
- Fully securable **User Authentication** using bcrypt password hashing and stateful JWT token validation.
- Secure **API Key Vault**: Users can supply their own encrypted Gemini/Groq keys stored in the database using AES-256 equivalent standard database encryption keys.

---

## 🗄️ Database Schema & Migrations

The application maps data relationships using **SQLAlchemy 2.0 ORM** declarations connected to a **PostgreSQL** backend. 

### Database Table Relationships
```mermaid
erDiagram
    users ||--o{ api_keys : owns
    users ||--o{ projects : creates
    users ||--o{ chat_sessions : initiates
    projects ||--o{ uploaded_files : contains
    projects ||--o{ review_reports : generates
    projects ||--o{ chat_sessions : references
    projects ||--o{ project_metrics : compiles
    chat_sessions ||--o{ chat_messages : records
    
    users {
        uuid id PK
        string email UK
        string password_hash
        boolean is_verified
        string verification_token
        string reset_token
        datetime created_at
    }
    
    projects {
        uuid id PK
        uuid user_id FK
        string name
        string description
        string workspace_path
        datetime created_at
    }
    
    uploaded_files {
        uuid id PK
        uuid project_id FK
        string filename
        string file_path
        integer file_size
        string language
        datetime created_at
    }
    
    review_reports {
        uuid id PK
        uuid project_id FK
        string file_path
        integer score
        string summary
        json findings
        datetime created_at
    }
    
    chat_sessions {
        uuid id PK
        uuid user_id FK
        uuid project_id FK
        string title
        datetime created_at
    }
    
    chat_messages {
        uuid id PK
        uuid session_id FK
        string role
        string content
        datetime created_at
    }
    
    api_keys {
        uuid id PK
        uuid user_id FK
        string provider
        string encrypted_key
        datetime created_at
        datetime updated_at
    }
    
    project_metrics {
        uuid id PK
        uuid project_id FK
        integer total_files
        integer total_lines
        integer critical_issues
        integer high_issues
        integer medium_issues
        integer low_issues
        integer quality_score
        datetime created_at
    }
```

### Database Migrations (Alembic)
Schema modifications are tracked using **Alembic**. Since the backend operates asynchronously (`asyncpg`), migrations are configured to use an async-compatible runner.

To run migrations locally:
```bash
# Apply pending migrations
alembic upgrade head

# Generate a new migration revision automatically
alembic revision --autogenerate -m "description_of_changes"
```

---

## 📁 Repository Directory Structure

```text
├── alembic/                  # Database schema migration files
├── backend/                  # FastAPI backend server modules
│   ├── models/               # SQLAlchemy models & Pydantic validation schemas
│   │   ├── database.py       # SQLAlchemy ORM declarations (users, projects, keys)
│   │   └── schemas.py        # Pydantic request/response validation schemas
│   ├── routes/               # API Router routing endpoints
│   │   ├── analyze.py        # Static scan checkers & repository scoring
│   │   ├── auth.py           # Registration, login & profile actions
│   │   ├── chat.py           # Chat with active RAG context Q&A
│   │   ├── keys.py           # Encrypted user API keys management
│   │   ├── rag.py            # RAG workspace vector builder
│   │   ├── repo.py           # AST repository structure map builder
│   │   ├── report.py         # Multi-format report exporter (PDF/MD/HTML/JSON)
│   │   ├── review.py         # Single file reviewer (Single / Multi-Agent)
│   │   ├── rewrite.py        # Monaco inline editor rewrite compiler
│   │   ├── upload.py         # ZIP project upload & GitHub repository import
│   │   └── video.py          # Vision video auditing endpoint
│   ├── services/             # Core integrations (RAG, Static, Video, ReportLab)
│   │   ├── analysis_service.py # Quality metrics scanner
│   │   ├── auth_service.py   # JWT, hashing & session tokens helpers
│   │   ├── gemini_service.py # Gemini completions, vision & embeddings integration
│   │   ├── groq_service.py   # Groq Async completions & chat integration
│   │   ├── key_service.py    # Key validation, masking & AES encryption
│   │   ├── multi_agent_service.py # Spawns and merges parallel agent outputs
│   │   ├── rag_service.py    # Overlapping chunks & vector indexing
│   │   ├── repo_understanding_service.py # AST/Regex parser & dependency resolver
│   │   └── static_analysis_service.py # CLI Linters (pylint, bandit) & in-memory fallbacks
│   ├── utils/                # Helper modules (DB connections, Logger, Zip Slip)
│   │   ├── db.py             # SQLAlchemy Async Engine configuration
│   │   ├── logger.py         # Standard structured logger
│   │   ├── video_handler.py  # OpenCV frame downsampling helper
│   │   └── zip_handler.py    # Zip slip extractor & consolidated project file walker
│   └── main.py               # Uvicorn ASGI entrypoint
├── frontend/                 # UI dashboard frontend static client
│   ├── css/
│   │   └── style.css         # Custom CSS theme parameters
│   ├── js/
│   │   └── app.js            # Main dashboard JS controller
│   └── index.html            # Single Page Application HTML layout
├── Dockerfile                # Multi-stage optimized production build config
├── docker-compose.yml        # Three-tier Docker composition launcher
├── nginx.conf                # Nginx proxy routing configuration
├── render.yaml               # Render Infrastructure blueprint configuration
├── railway.json              # Railway deployment configuration
└── requirements.txt          # Python module dependencies
```

---

## 🛠️ Installation & Execution

### Option A: Local Installation

#### 1. Setup Virtual Environment
```bash
# Initialize virtual environment
python -m venv venv

# Activate on Windows:
.\venv\Scripts\Activate.ps1
# Activate on Linux/macOS:
source venv/bin/activate

# Install requirements
pip install -r requirements.txt
```

#### 2. Configure Environment Variables
Create a `.env` file inside the `backend` directory (copying from `backend/.env.example`):
```env
HOST=0.0.0.5
PORT=8000
LOG_LEVEL=INFO
GEMINI_API_KEY=AIzaSy... # Optional if user keys are stored in database
GROQ_API_KEY=gsk_...    # Optional if user keys are stored in database
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/review_agent
JWT_SECRET=super-secret-key-change-in-production
ENCRYPTION_KEY=eX96vMv0BfU1D4Qx9Rz-67_B4N2wL4G27n9A6g4V5U4=
```

#### 3. Run Migrations & Start Server
```bash
# Run database schema migrations
alembic upgrade head

# Launch Uvicorn
python -m backend.main
```
Open **[http://localhost:8000](http://localhost:8000)** in your browser.

---

### Option B: Docker Container Deployment (Nginx Reverse Proxy)

The project includes a production-grade 3-tier docker architecture mapping a dedicated reverse proxy web service, backend FastAPI instance, and a PostgreSQL database.

To build and run:
```bash
# Start composition in detached mode
docker-compose up --build -d

# Verify services health
docker-compose ps
```
The application will launch on **[http://localhost](http://localhost)** (Port 80) handled directly by Nginx.

---

## ☁️ Cloud Platform Deployments

### 1. Render (`render.yaml`)
This repository contains a `render.yaml` Blueprint definition. You can deploy it instantly:
- Log in to your Render Dashboard.
- Select **Blueprints** -> **New Blueprint Instance**.
- Link this repository. Render will automatically configure:
  - A managed **PostgreSQL Database** running version 15.
  - A **Web Service** building the app container from the `Dockerfile`, generating high-entropy JWT secrets, and mounting persistent storage at `/app/uploads`.

### 2. Railway (`railway.json`)
To deploy onto Railway:
- Open your Railway Dashboard and click **New Project**.
- Select **Deploy from GitHub repo** and select this repository.
- Railway will read the root `railway.json` settings, set up the container builder, and expose the backend routes. Add a PostgreSQL database service plugin to your Railway project and bind the `DATABASE_URL` environment variable.

---

## ⚙️ Core Technical Specifications

### Video Auditing
- **Extraction Protocol**: Extracts 1 keyframe per second of video, up to a maximum of 60 frames. Uses `opencv-python-headless` for frame transformations.
- **Analysis Model**: `gemini-1.5-flash` receives keyframe streams alongside system Q&A constraints to audit layout changes.

### Codebase Vector Search (RAG)
- **Vector Retriever**: `faiss-cpu` (IndexFlatL2). If packages are missing, the system falls back to NumPy L2 distance operations.
- **Embeddings Model**: `models/text-embedding-004` generates 768-dimensional vectors.
- **Chunking Strategy**: Slides line window parser (size: 100 lines, overlap: 20 lines) to preserve declaration scopes.

### Exporter Framework
- **PDF Exporter**: Uses `reportlab.platypus` flowables, custom table structures, and a custom canvas to compute page footers dynamically in a two-pass layout.
