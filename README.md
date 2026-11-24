# ⚡ Real-Time E-Commerce Stream Analytics

![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi)
![WebSockets](https://img.shields.io/badge/WebSockets-Real--Time-success)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![Architecture](https://img.shields.io/badge/Architecture-Pure--Python%20%28Zero%20Docker%29-orange)

An authentic, ultra-low latency real-time data streaming and analytics pipeline. Built with **FastAPI**, **in-memory event queues**, and **WebSockets**, with a modern dark-mode glassmorphic dashboard.

Runs natively with **zero external software dependencies**—no Docker, no Redis, and no database setup required.

---

## 📸 Key Features

* **Real-Time Stream Processing:** Continuous simulated user clicks (product views, cart additions, purchases).
* **In-Memory Message Broker:** Utilizes Python's asynchronous `asyncio.Queue` for decoupled event ingestion.
* **Sliding-Window Aggregator:** Rolling 60-second window calculations using double-ended queues (`collections.deque`).
* **Live WebSockets:** Pushes 1-second interval metric refreshes and instant notifications when high-value orders arrive.
* **Modern Glassmorphic UI:** 
  * 📈 **Live Throughput Sparkline (EPS):** Dynamic Chart.js line graph updating every second.
  * 💰 **Gross Revenue (GMV) Counter:** Instant revenue tracking with 60-second rolling window metrics.
  * 🎯 **Conversion Funnel Drop-off:** Visual conversion rate calculation (`Views ➔ Cart Adds ➔ Purchases`).
  * 🍩 **Category Breakdown:** Real-time distribution doughnut across product categories.
  * ⚡ **Live Order Ticker:** Animated feed displaying instant orders as they are completed.

---

## 🏗️ Architecture Pipeline

```
┌─────────────────────────────────┐
│ Synthetic Generator (Faker)     │  Simulates realistic browsing & purchases
└───────────────┬─────────────────┘
                │  HTTP POST /api/v1/events (10 to 50 events/sec)
                ▼
┌─────────────────────────────────┐
│ FastAPI Ingestion Endpoint      │  Validates payloads using Pydantic
└───────────────┬─────────────────┘
                │  Non-blocking async put
                ▼
┌─────────────────────────────────┐
│ In-Memory Queue (asyncio.Queue) │  Shock absorber & in-process message broker
└───────────────┬─────────────────┘
                │  Worker consumes stream
                ▼
┌─────────────────────────────────┐
│ Sliding-Window Aggregator       │  Rolling 60s window (collections.deque)
└───────────────┬─────────────────┘  Maintains GMV, EPS, Funnel, Top Categories
                │
                ├────────────────────────────────────────┐
                │ 1-second interval broadcast            │ Instant push on purchase
                ▼                                        ▼
┌────────────────────────────────────────────────────────┐
│ FastAPI WebSocket Manager (/ws/analytics)              │
└───────────────────────────────┬────────────────────────┘
                                │  Persistent bi-directional stream
                                ▼
┌────────────────────────────────────────────────────────┐
│ Browser Dashboard (HTML5 / Vanilla JS / Chart.js)      │
└────────────────────────────────────────────────────────┘
```

---

## 🚀 Setup & Installation Guide

Follow these steps to run the project locally on your machine.

### Prerequisites
* **Python 3.10+** (Tested on Python 3.11, 3.12, and 3.13)
* Git

---

### Step 1: Clone the Repository
```bash
git clone https://github.com/<your-username>/<your-repo-name>.git
cd <your-repo-name>
```

---

### Step 2: Create a Local Virtual Environment
Creating a virtual environment ensures that all packages remain isolated inside the project folder without affecting your global Python setup.

* **On Windows (PowerShell):**
  ```powershell
  python -m venv .venv
  ```

* **On macOS / Linux:**
  ```bash
  python3 -m venv .venv
  ```

---

### Step 3: Activate the Virtual Environment

* **On Windows (PowerShell):**
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
  *(Note: If you encounter an execution policy error on Windows, run: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process` once)*

* **On Windows (Command Prompt):**
  ```cmd
  .venv\Scripts\activate.bat
  ```

* **On macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

---

### Step 4: Install Dependencies
```bash
pip install -r requirements.txt
```

---

## 💻 Running the Application

You will need **two terminal tabs/windows**: one for the backend server and one for the simulated data generator.

### Terminal 1: Start the Backend & Live Dashboard
Run the FastAPI application with Uvicorn:

* **Windows:**
  ```powershell
  .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
  ```
* **macOS / Linux:**
  ```bash
  ./.venv/bin/python -m uvicorn backend.main:app --reload --port 8000
  ```

Now open your web browser and navigate to:
* 📊 **Live Analytics Dashboard:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
* 📚 **Interactive Swagger API Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
* 📡 **WebSocket URL:** `ws://127.0.0.1:8000/ws/analytics`

---

### Terminal 2: Start the Event Generator
Open a second terminal window in the project folder and start streaming simulated events:

* **Windows:**
  ```powershell
  .\.venv\Scripts\python.exe data_generator/generator.py --rate 10
  ```
* **macOS / Linux:**
  ```bash
  ./.venv/bin/python data_generator/generator.py --rate 10
  ```

Switch to your browser tab at [http://127.0.0.1:8000/](http://127.0.0.1:8000/). You will see:
1. The connection indicator switch to **LIVE STREAM** (green dot).
2. Live velocity charts animating in real time.
3. High-value purchases appearing dynamically in the order ticker.

---

## ⚙️ Generator Options & Tuning

You can customize the simulation speed and duration using command-line arguments:

| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--rate` | `float` | `10.0` | Events generated per second (e.g., `--rate 25`). |
| `--duration` | `float` | `None` | Run for a specific number of seconds then exit automatically (e.g., `--duration 60`). |
| `--endpoint` | `str` | `http://127.0.0.1:8000/api/v1/events` | Target API ingestion URL. |

**Example:** Run a high-load test of 30 events/sec for 45 seconds:
```bash
python data_generator/generator.py --rate 30 --duration 45
```

---

## 🧪 Running Automated Tests

A test script is included to verify the in-memory aggregation logic and metric calculations:

```bash
python tests/test_pipeline.py
```

Expected output:
```text
[SUCCESS] Pipeline Verification Passed:
   - Total Events Processed: 50
   - Lifetime Gross Revenue: $...
   - Conversion Rate:        ...%
   - Active Categories:      5
   - Recent Purchases Logged: ...
[OK] All In-Memory Option C components functioning perfectly!
```

---

## 📂 Project Structure

```text
e-commerce-real-time-data-analytics/
├── .gitignore                  # Ignores venv, caches, logs, and OS files
├── requirements.txt            # Python dependencies
├── README.md                   # Project overview & documentation
├── ROADMAP_OPTION_C.md         # Pure-Python prototype specification
├── ROADMAP_OPTION_B.md         # Redis upgrade roadmap
│
├── backend/                    # FastAPI Ingestion & Streaming Server
│   ├── main.py                 # App entry point, lifespan workers, static hosting
│   └── app/
│       ├── api/
│       │   ├── events.py       # POST /api/v1/events & GET /api/v1/metrics
│       │   └── websockets.py   # WebSocket endpoint & background broadcasters
│       ├── core/
│       │   └── config.py       # Application settings (window size, intervals)
│       ├── models/
│       │   └── event.py        # Pydantic models for validation & snapshots
│       └── services/
│           ├── queue.py        # asyncio.Queue in-memory message broker
│           └── aggregator.py   # Rolling 60s sliding-window aggregator
│
├── dashboard/                  # Frontend User Interface
│   ├── index.html              # Dark-mode dashboard layout & KPI cards
│   ├── styles.css              # Glassmorphic CSS design system
│   └── app.js                  # WebSocket client & real-time Chart.js visualizer
│
├── data_generator/             # Synthetic Event Simulation
│   ├── config.py               # Product catalogues & weighted probabilities
│   └── generator.py            # Async HTTP event streamer
│
└── tests/
    └── test_pipeline.py        # Pipeline unit and aggregation tests
```

---

## 🎓 Evolution Path (College Evaluations / Production)

This project is structured with a modular architecture so it can be progressively upgraded:

1. **Option C (Current Prototype):** Pure Python `asyncio.Queue` + in-memory `collections.deque`. Zero installation friction, instant setup on any computer.
2. **Option B (Intermediate Distributed):** Replaces `asyncio.Queue` with **Redis Pub/Sub** for multi-process decoupling.
3. **Option A (Enterprise Production):** Apache Kafka / Redpanda cluster with Apache Spark / Flink stream processing and persistent time-series databases.

---

## 🛑 How to Stop

To stop either the backend or data generator, click in its terminal and press:
```text
Ctrl + C
```

---

## 📄 License
This project is open-source and available under the [MIT License](LICENSE).
