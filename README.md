# Cloud-Based Intelligent Meeting Analysis & Management System

> **Differentiator:** Intelligent Meeting Memory & Decision Traceability Engine  
> **Tech Stack:** React 18, Vite, Tailwind CSS, FastAPI, PostgreSQL (Supabase), Faster-Whisper, Gemini 1.5, ChromaDB, Sentence Transformers.

---

## 1. Project Overview

Modern teams conduct dozens of hours of meetings every week, but often suffer from **"Meeting Amnesia"** and **"Action Drift"**:
- Spoken commitments ("I'll finish that login module by Friday") fail to convert into assigned tasks.
- Decisions made in one meeting are forgotten, contradicted, or subtly altered two weeks later without the team realizing it.
- Meeting recordings are treated as isolated silos with no continuous project memory.

This platform bridges the gap between raw conversation audio and persistent execution. It transcribes audio via **Faster-Whisper**, analyzes discussions using **Google Gemini**, maintains a semantic vector index using **ChromaDB**, and links decisions and tasks across multiple meetings with verified transcript citations.

---

## 2. Key Modules & Capabilities

| Module | Core Functionality |
| :--- | :--- |
| **Workspace & Multi-Tenancy** | Team/workspace scoping with role-based access (`owner`, `admin`, `member`, `guest`) and database Row Level Security (RLS). |
| **Media Ingestion & Cloud Storage** | Upload audio/video (`.mp3`, `.wav`, `.mp4`) directly to private Supabase Storage buckets with workspace-isolated path policies. |
| **Speech-to-Text & Synced Player** | High-speed timestamped transcription via `faster-whisper`. Two-way audio-transcript synchronization (click text to seek audio; playback highlights active text). |
| **AI Intelligence & Summarization** | Gemini 1.5 structured JSON extraction: executive summary, key themes, formal decisions, and candidate tasks. |
| **Anti-Hallucination Action Items** | Tasks are only created with assignees or deadlines if explicitly spoken. Unconfirmed items require human verification in the UI. |
| **Novel Feature: Meeting Memory & Traceability** | Cross-meeting decision graph (detecting when decisions are revisited, amended, or contradicted). RAG Assistant with exact timestamp and meeting citations. |
| **Action Items Kanban Board** | Interactive task tracking (`pending`, `in_progress`, `completed`, `blocked`, `cancelled`). |
| **Meeting Analytics** | Duration statistics, meeting frequency, and task velocity visualized with **Recharts**. |

---

## 3. System Architecture

```
[ Frontend: React 18 + Vite + Tailwind CSS ]
                  │
                  ▼ (JWT Auth & REST API)
[ Backend: Python FastAPI & Orchestrator ]
  ├── FFmpeg (16kHz Mono Normalization)
  ├── Faster-Whisper (Segment & Word Timestamps)
  ├── Google Gemini 1.5 (Structured JSON Summaries, Decisions, Tasks)
  ├── Sentence Transformers + ChromaDB (Workspace-Isolated Semantic Search)
  └── Supabase (PostgreSQL with RLS + Private Storage Bucket)
```

---

## 4. Phase 1 Deliverables Status

- [x] **Project Scaffolding:** Clean, modular structure separating `frontend/`, `backend/`, and `supabase/migrations/`.
- [x] **Supabase Database Schema:** Complete migration script (`supabase/migrations/20261114_initial_schema.sql` and `backend/app/db/schema.sql`).
- [x] **Row Level Security (RLS):** Fully implemented on all 11 tables with recursive-safe `public.is_workspace_member()` helper function.
- [x] **Storage Security Policies:** Workspace-validated path policies (`{workspace_id}/{meeting_id}/{filename}`) on private `meeting-recordings` bucket.
- [x] **Flexible AI Configuration:** Configurable `GEMINI_MODEL` (default: `gemini-1.5-flash`, extensible to `gemini-2.0-flash` or `gemini-1.5-pro`).
- [x] **Vector Store Isolation:** `VectorStoreManager` with strict workspace metadata filtering and automatic deletion on meeting removal.
- [x] **Tailwind Design System:** Custom dark navy/charcoal theme (`#080C14`, `#0B1120`, `#111827`) with electric purple/violet accents (`#8B5CF6`, `#7C3AED`) and frosted glass glow panels.
- [x] **Health & Diagnostics API:** Live endpoint at `/api/v1/health` providing real-time backend and service status.

---

## 5. Getting Started (Local Development)

### Prerequisites
- Python 3.10+
- Node.js 18+ & npm
- FFmpeg (for future audio processing in Phase 2)

### 1. Environment Setup
Copy the environment template and inspect configuration:
```bash
cp .env.example .env
```
*(The backend includes an automatic demo fallback engine so it runs immediately even before you add third-party cloud API keys).*

### 2. Backend Setup & Run
From the root directory:
```bash
# 1. Install backend dependencies
pip install -r backend/requirements.txt

# 2. Start FastAPI development server
python backend/run.py
```
The backend starts at `http://localhost:8000`.  
- **API Documentation (Swagger UI):** `http://localhost:8000/docs`  
- **Health Diagnostic Endpoint:** `http://localhost:8000/api/v1/health`

### 3. Frontend Setup & Run
From the root directory:
```bash
# 1. Navigate to frontend
cd frontend

# 2. Install dependencies
npm install

# 3. Start Vite development server
npm run dev
```
The frontend starts at `http://localhost:5173`.

---

## 6. Applying Database Migrations (Supabase)

1. Open your [Supabase Dashboard](https://supabase.com/).
2. Navigate to **SQL Editor**.
3. Copy the contents of `supabase/migrations/20261114_initial_schema.sql`.
4. Run the script. This creates:
   - All relational tables (`workspaces`, `meetings`, `tasks`, `decisions`, etc.).
   - Helper functions (`is_workspace_member`).
   - Row Level Security (RLS) policies for multi-tenancy.
   - Private storage bucket and access policies.

---

## 7. Roadmap & Next Phases

- **Phase 1 (Complete):** Architecture, folder structure, database schema, RLS, Tailwind SaaS design tokens, and initial setup.
- **Phase 2:** Full frontend pages, routing, navigation, interactive modals, and responsive UI.
- **Phase 3:** Supabase Auth integration, session management, and workspace CRUD endpoints.
- **Phase 4:** Audio/video upload, chunked storage, and processing queue orchestrator.
- **Phase 5:** Faster-Whisper transcription and Gemini AI analysis with anti-hallucination safeguards.
- **Phase 6:** Action item Kanban board, status tracking, and Recharts analytics.
- **Phase 7:** Intelligent Meeting Memory & Decision Traceability Engine (ChromaDB + Cross-Meeting RAG).
- **Phase 8:** System evaluation (WER, task extraction precision/recall), security checks, and deployment.
