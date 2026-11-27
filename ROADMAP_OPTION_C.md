# ⚡ E-Commerce Real-Time Data Analytics: Pure-Python Prototype Roadmap (Option C)

> **Document Type:** Zero-External-Dependency Prototype Roadmap  
> **Target Architecture:** Option C (FastAPI + In-Memory `asyncio.Queue` + WebSockets + Native Live Dashboard)  
> **Target Environment:** 100% Native Windows (No Docker, No Redis, No WSL required)  
> **Evolution Path:** Option C (Pure Python) ➔ Option B (Redis Pub/Sub) ➔ Option A (Apache Kafka / Production FYP)  
> **Status:** Active / Zero-Setup Prototype Phase

---

## 📌 1. Project Overview & Strategy

The purpose of **Option C** is to build a fully functional, authentic **real-time analytics pipeline** running entirely on Windows using standard Python libraries and FastAPI, with **zero external software installations** (no Docker, no Redis, no databases).

### Why Option C for Windows & College Evaluation?
* **Zero Installation Friction:** No need to configure Docker Desktop, Linux containers, or Redis servers on Windows.
* **Pure Python Native:** Uses Python's built-in asynchronous event queue (`asyncio.Queue`) and sliding-window data structures (`collections.deque`).
* **Genuine Real-Time Architecture:** Events are pushed instantly over a persistent **WebSocket** connection to the frontend—**no page refreshing and no database polling**.
* **100% Migration Ready:** The event JSON format, metric calculations, and frontend charts remain identical when moving to Option B (Redis) or Option A (Kafka).

---

## 🏗️ 2. Option C Architecture Flowchart

```mermaid
flowchart TD
    subgraph DataGen["1. Data Generation Layer (Independent Script)"]
        A["Python Mock Generator<br/>(Faker Library)"] -->|"Generates simulated JSON events:<br/>views, cart additions, purchases"| B["HTTP Producer Client<br/>(requests / httpx)"]
    end

    subgraph BackendServing["2. Real-Time Ingestion & In-Memory Pipeline (FastAPI)"]
        B -->|"HTTP POST /api/v1/events<br/>(5 to 25 events/sec)"| C["FastAPI Ingestion Endpoint<br/>(Validates with Pydantic)"]
        C -->|"Puts event asynchronously"| D["In-Memory Event Queue<br/>(asyncio.Queue)"]
        D -->|"Async worker consumes events"| E["Sliding-Window Aggregator<br/>(In-Memory deque / rolling counters)"]
        E -->|"Maintains live metrics:<br/>Revenue, EPS, Conversion Rate, Top Categories"| F[("In-Memory State Store<br/>(Thread-Safe Python Dict)")]
    end

    subgraph LiveDelivery["3. Real-Time Push Layer"]
        F -->|"Interval broadcast (every 1s)"| G["FastAPI WebSocket Manager<br/>(/ws/analytics)"]
        E -->|"Instant push on high-value events (purchases)"| G
        G -->|"Bidirectional live JSON stream"| H["WebSocket Connection (ws://...)"]
    end

    subgraph ClientDashboard["4. Interactive Live Dashboard"]
        H -->|"Receives real-time frames"| I["Modern Analytics UI<br/>(Live Charts, KPI Cards, Glowing Ticker)"]
    end

    classDef gen fill:#1e293b,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;
    classDef fastapi fill:#1e1b4b,stroke:#818cf8,stroke-width:2px,color:#f8fafc;
    classDef stream fill:#3b0764,stroke:#ec4899,stroke-width:2px,color:#f8fafc;
    classDef dash fill:#0c4a6e,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;

    class A,B gen;
    class C,D,E,F fastapi;
    class G,H stream;
    class I dash;
```

---

## 📊 3. Event Schema & Live Dashboard Metrics

### Event Payload Schema (`Pydantic` Model)
```json
{
  "event_id": "a3b8e2f1-9c42-4f33-8a5b-1e7d4839c011",
  "timestamp": "2026-10-21T17:30:00.000Z",
  "event_type": "view | add_to_cart | purchase",
  "user_id": "usr_1042",
  "product_id": "prod_882",
  "product_name": "Mechanical Gaming Keyboard",
  "category": "Electronics",
  "price": 2499.00,
  "quantity": 1,
  "device": "desktop | mobile | tablet",
  "location": {
    "city": "Bengaluru",
    "country": "India"
  }
}
```

### Real-Time Live Metrics Rendered on Dashboard
1. **Live Velocity (EPS):** Rolling Events per Second ticker.
2. **Gross Revenue (GMV):** Rolling total revenue counter updating on every purchase.
3. **Conversion Funnel:** Real-time ratio of `Views ➔ Add to Cart ➔ Purchases`.
4. **Top 5 Product Categories:** Dynamically sorting bar/donut chart.
5. **Live Activity Feed:** Terminal-style ticker displaying instant purchases and high-value orders as they happen.

---

## 🗺️ 4. Phased Implementation Roadmap

### Phase 1: Environment Setup & Project Structure (Day 1)
- [ ] Create and activate standard Python virtual environment on Windows:
  ```powershell
  python -m venv .venv
  .venv\Scripts\Activate.ps1
  ```
- [ ] Install pure-Python dependencies (No Redis or external DB libraries):
  ```text
  fastapi>=0.110.0
  uvicorn[standard]>=0.28.0
  pydantic>=2.6.0
  faker>=24.0.0
  httpx>=0.27.0
  websockets>=12.0
  ```
- [ ] Project layout:
  ```text
  e-commerce-real-time-data-analytics/
  ├── data_generator/             # Event simulation
  │   ├── config.py               # Products, categories, rates
  │   └── generator.py            # Faker event generator & HTTP poster
  ├── backend/                    # FastAPI application
  │   ├── app/
  │   │   ├── api/
  │   │   │   ├── events.py       # POST /api/v1/events
  │   │   │   └── websockets.py   # WebSocket endpoint & connection manager
  │   │   ├── core/
  │   │   │   └── config.py       # App settings
  │   │   ├── models/
  │   │   │   └── event.py        # Pydantic models
  │   │   └── services/
  │   │       ├── queue.py        # asyncio.Queue manager
  │   │       └── aggregator.py   # Sliding-window analytics calculator
  │   └── main.py                 # FastAPI app entry point
  ├── dashboard/                  # Frontend UI
  │   ├── index.html              # Modern dashboard layout
  │   ├── styles.css              # Dark-mode glassmorphic design system
  │   └── app.js                  # WebSocket client & real-time chart updater
  ├── ROADMAP_OPTION_B.md         # Preserved Redis roadmap
  ├── ROADMAP_OPTION_C.md         # Current active roadmap (Pure Python)
  ├── requirements.txt
  └── README.md
  ```

### Phase 2: Synthetic Data Generator (Day 2)
- [ ] Implement `data_generator/config.py`:
  - Curated catalogue of e-commerce categories (Electronics, Fashion, Home, Books, Beauty).
  - Realistic weighted probabilities: 70% Views, 20% Add-to-Cart, 10% Purchases.
- [ ] Implement `data_generator/generator.py`:
  - Generates realistic user sessions, prices, devices, and cities using `Faker`.
  - Asynchronously sends events via HTTP POST to `http://127.0.0.1:8000/api/v1/events` at a configurable rate (e.g., 5 to 20 events/sec).

### Phase 3: FastAPI In-Memory Streaming Engine (Day 3)
- [ ] Implement `backend/app/services/queue.py`:
  - Initializes `asyncio.Queue` acting as the in-memory message broker.
- [ ] Implement `backend/app/services/aggregator.py`:
  - Sliding-window calculations using `collections.deque` with timestamps for rolling 60-second windows.
  - Maintains live counts: Total Revenue, EPS, Order Count, Category Breakdown.
- [ ] Implement `backend/app/api/websockets.py`:
  - Manages active client connections.
  - Background async loop broadcasts calculated metrics every 1000ms.
  - Directly broadcasts purchase events instantly for the live ticker.

### Phase 4: Frontend Live Analytics Dashboard (Day 4)
- [ ] Build responsive, dark-mode dashboard (`dashboard/index.html` + `styles.css`):
  - Glassmorphism aesthetic with vibrant status accents.
  - 4 Animated KPI Cards (Live Revenue, Total Events, Orders Count, Conversion Rate).
  - Real-Time Velocity Graph (Chart.js / HTML5 Canvas).
  - Category Breakdown Donut / Bar Chart.
  - Glowing Real-Time Purchase Ticker with sound/visual flash effect.
- [ ] Implement WebSocket client (`dashboard/app.js`):
  - Connects to `ws://127.0.0.1:8000/ws/analytics`.
  - Smoothly animates incoming metric updates without page reloads.
  - Automatic reconnection handling if server restarts.

### Phase 5: Demo, Testing & Documentation (Day 5)
- [ ] Verify performance under 30-50 events/second.
- [ ] Prepare presentation talking points showing the evolution from **Option C (Prototype)** to **Option A (Distributed Kafka)** for college evaluations.

---

## 📈 5. Comparison: Evolution Path Across All 3 Options

| Feature | Option C (Current Prototype) | Option B (Intermediate) | Option A (Final Year Goal) |
| :--- | :--- | :--- | :--- |
| **External Dependencies** | **None (100% Pure Python)** | Redis Server | Apache Kafka / Redpanda + ZooKeeper/KRaft |
| **Windows Compatibility** | **Native & Instant** | Needs Docker / WSL2 | Needs Docker / Dedicated Cluster |
| **Message Ingestion** | In-Memory `asyncio.Queue` | Redis Pub/Sub | Distributed Kafka Partitions |
| **State Storage** | Python Memory (`deque` / `dict`) | In-Memory Redis Keys | Redis + PostgreSQL (Time-Series) |
| **Stream Processing** | In-Process Async Worker | FastAPI Background Task | Dedicated Worker (Faust / PySpark / Flink) |
| **Real-Time Delivery** | FastAPI WebSockets | FastAPI WebSockets | FastAPI WebSockets |
| **Frontend Dashboard** | Live Dark-Mode Dashboard | Live Dark-Mode Dashboard *(Identical)* | Live Dark-Mode Dashboard *(Identical)* |

---

## 🚀 6. Quick Start (How to Run Option C on Windows)

```powershell
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the FastAPI Backend (Terminal 1)
python -m uvicorn backend.main:app --reload --port 8000

# 3. Start the Event Generator (Terminal 2)
python data_generator/generator.py --rate 10

# 4. Open Dashboard in Browser
# Open dashboard/index.html or visit http://localhost:8000/
```
