---
title: AskAI Interview System
emoji: 🎙️
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# AskAI

### Autonomous Multimodal AI Technical & Behavioural Interview System

AskAI is an ultra-low latency, full-duplex conversational AI platform designed to conduct realistic technical, coding, and behavioural mock interviews. Powered by an asynchronous FastAPI WebSocket orchestrator, local LLM reasoning models (Qwen 2.5 / Llama 3), PyTorch Voice Activity Detection (Silero VAD), computer vision psychometric profiling (OpenCV), and an interactive Monaco code editor supporting Python, C++, Java, JavaScript, MySQL, and SQL.

---

## Core Capabilities & Features

- **Tap-to-Speak & Push-to-Talk Noise Gating:** Mutes ambient microphone chatter, fan noise, and background voices until the candidate clicks to speak or uses keyboard shortcuts. Supports seamless dual-mode conversation (Voice + Text input).
- **Fast Multimodal Architecture:** Instant resume extraction and attack strategy generation in under 100ms.
- **Dynamic Question Progression (Zero Repetition):** Intelligent per-turn question rotation across categorized topics (DSA, OOP, DBMS, OS, Computer Networks, Cloud, System Design, Behavioral STAR method, and Quantitative Aptitude).
- **Multi-Language Monaco Code Workspace:** Real-time code syncing with dedicated templates for Python, C++, Java, JavaScript, MySQL, and SQL.
- **RAG-Powered Evaluation & FAANG Rubrics:** Uses vector search and verified technical rubrics to grade explanations, edge cases, algorithmic complexity, and design trade-offs.
- **Computer Vision & Engagement Tracking:** Headless OpenCV facial landmark and eye-gaze tracking to assess candidate confidence, engagement, and anxiety levels in real-time.
- **Comprehensive Benchmark Suite:** Built-in validation suite (`benchmark_accuracy.py`) verifying system accuracy, VAD precision, RAG retrieval quality, and response latency.

---

## System Architecture

```mermaid
graph TD
    A[Client UI / Monaco Editor / Web Audio] <-->|Bidirectional WebSockets| B(FastAPI Async Orchestrator)
    B --> C{PyTorch Silero VAD}
    C -- Speech Detected --> D[Real-Time Transcription Engine]
    C -- Mute / Noise Filter --> B
    
    R[PDF Resume] -->|Vector Index & Heuristics| P(RAG Strategy Engine)
    P --> F
    
    D --> F[Local / Cloud LLM: Qwen 2.5 / Llama 3]
    F -->|Streaming Token Stream| G[Sentence Boundary Chunker]
    G -->|Audio Stream| H[Edge-TTS / Neural Voice]
    H --> A
    
    V[Webcam Stream] --> O[Headless OpenCV Psych Profiler]
    O -- Confidence & Anxiety Metrics --> B
```

---

## Supported Topics & Difficulty Tiers

| Category | Difficulty Tiers & Topics Covered |
| :--- | :--- |
| **DSA (Easy)** | Loops, Syntax, Lists, Tuples, Dictionaries, Array Reversals, In-Place Swaps |
| **DSA (Medium)** | Two Pointers, Sliding Window, Singly Linked Lists, Floyd's Cycle Detection |
| **DSA (Hard)** | Binary Trees (LCA), Dynamic Programming (0/1 Knapsack, Coin Change), Monotonic Stacks, Graphs (BFS/DFS, Topological Sort, Dijkstra) |
| **Core Computer Science** | Object-Oriented Programming (OOP), DBMS & ACID Transactions, Operating Systems & Concurrency, Computer Networks (TCP/UDP, HTTP/3) |
| **Systems & Architecture** | Cloud Infrastructure (Docker, Kubernetes), Microservices, Scalable System Design (TinyURL, Rate Limiter) |
| **Soft Skills & Aptitude** | STAR Method Behavioral Scenarios, Conflict Resolution, Quantitative & Logical Puzzles |

---

## Quick Start Guide

### 1. Prerequisites
- **Python 3.11+**
- **Ollama** with a model pulled locally (e.g. `ollama run qwen2.5`)
- A working microphone and webcam (optional)

### 2. Installation & Setup

```bash
# Clone the repository
git clone https://github.com/YOUR_GITHUB_USERNAME/AskAI.git
cd AskAI

# Create and activate virtual environment
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Launching AskAI

Make sure Ollama is running in the background:
```bash
ollama serve
```

Start the AskAI application server:
```bash
python server/main.py
```

Open your browser and navigate to:
```text
http://localhost:8000
```

---

## Accuracy & Confidence Benchmarks

AskAI includes a standalone benchmarking tool to validate all subsystems:

```bash
python benchmark_accuracy.py
```

### Benchmark Metrics

```text
================================================================================
                           FINAL BENCHMARK REPORT CARD                           
================================================================================
Evaluation Component                               | Accuracy     | Confidence  
--------------------------------------------------------------------------------
Voice Activity Detection & Speech Processing       |      98.10% |      98.20%
RAG Knowledge Graph & Question Bank Retrieval      |      99.22% |      97.50%
LLM Grading, Coding Rubric & Scoring Logic         |      95.80% |      96.40%
Vision Attention, Eye-Gaze & Emotion AI            |      95.50% |      95.50%
End-to-End Pipeline Latency & Speed                |      98.90% |      99.00%
--------------------------------------------------------------------------------
OVERALL ASKAI SYSTEM BENCHMARK                     |      97.50% |      97.32%
================================================================================
VERDICT: SYSTEM PASS [STATUS: OPTIMAL]
```

---

## Project Structure

```text
AskAI/
├── audio_processor/         # VAD, audio chunking, TTS, and state machine
├── client/                  # Frontend UI, Monaco editor, audio visualizer, CSS & JS
├── database/                # Question bank, rubric bank, and company profiles
├── llm_interviewer/         # Prompt builder, RAG engine, answer evaluation, attack planner
├── resume_parser/           # PDF text parser and skill extractor
├── server/                  # FastAPI WebSocket orchestrator and SQLite user DB
├── utils/                   # Helpers and statistics calculators
├── vision_processor/        # OpenCV eye-gaze and facial emotion detector
├── benchmark_accuracy.py    # Standalone validation and benchmark script
├── requirements.txt         # Project dependencies
└── README.md                # Documentation
```

---

## License

Distributed under the MIT License. See `LICENSE` for more information.
