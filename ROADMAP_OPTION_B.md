# 🚀 E-Commerce Real-Time Data Analytics: Prototype Roadmap (Option B)

> **Document Type:** Project Implementation Roadmap  
> **Target Architecture:** Option B (FastAPI + Redis Pub/Sub + WebSockets + Real-Time Dashboard)  
> **Future Target:** Seamless Migration to Option A (Apache Kafka / Redpanda + Distributed Stream Processing)  
> **Status:** Active / Prototype Phase

---

## 📌 1. Project Overview & Strategy

The goal of this phase is to rapidly build an **end-to-end, working real-time analytics prototype** demonstrating live e-commerce metrics (revenue, transactions per second, active cart additions, top-selling categories, and live activity feeds) with sub-second latency.

### Why Option B for the Prototype?
* **Zero distributed system overhead:** Avoids setting up ZooKeeper/KRaft and heavy Kafka cluster configurations locally on day one.
* **True event-driven streaming:** Uses **Redis Pub/Sub** and **WebSockets**, keeping the architecture real-time and reactive (no database polling).
* **100% Migration-Ready for Option A:** The event schemas, consumer contracts, and frontend WebSocket protocols are designed to make swapping Redis for Kafka a plug-and-play operation later.

---

## 🏗️ 2. Option B Architecture Flowchart

```mermaid
flowchart TD
    subgraph DataGen["1. Data Generation (Producer)"]
        A["Python Mock Generator<br/>(Faker & Random Distributions)"] -->|"Generates JSON Events<br/>(View, AddToCart, Purchase)"| B["Producer Client"]
    end

    subgraph BackendServing["2. Real-Time Ingestion & Pub/Sub (FastAPI + Redis)"]
        B -->|"HTTP POST /api/v1/events<br/>(or direct Redis publisher)"| C["FastAPI Ingestion Endpoint"]
        C -->|"PUBLISH channel: ecommerce_events"| D[("Redis In-Memory Engine<br/>Pub/Sub + Live Counters")]
        D -->|"SUBSCRIBE channel: ecommerce_events"| E["Background Aggregator<br/>(In-Memory Sliding Windows)"]
        E -->|"Stores 1m/5m rollups"| D
    end

    subgraph LiveDelivery["3. Real-Time Delivery Layer"]
        D -->|"Broadcast live state"| F["FastAPI WebSocket Manager<br/>(/ws/analytics)"]
        F -->|"Persistent bidirectional stream"| G["WebSocket Stream (JSON)"]
    end

    subgraph ClientDashboard["4. Interactive Live Dashboard"]
        G -->|"Event push (no reload)"| H["Modern Analytics UI<br/>(KPI Cards, Live Feed, Charts)"]
    end

    classDef gen fill:#1e293b,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;
    classDef broker fill:#3b0764,stroke:#a855f7,stroke-width:2px,color:#f8fafc;
    classDef process fill:#14532d,stroke:#22c55e,stroke-width:2px,color:#f8fafc;
    classDef dash fill:#0c4a6e,stroke:#38bdf8,stroke-width:2px,color:#f8fafc;

    class A,B gen;
    class C,D broker;
    class E,F,G process;
    class H dash;
```

---

## 📊 3. Event Schema & Key Metrics

### Synthetic Event Schema (`Pydantic` Model)
```json
{
  "event_id": "uuid-v4",
  "timestamp": "2026-10-21T10:45:00.000Z",
  "event_type": "purchase | view | add_to_cart | checkout_failed",
  "user_id": "usr_94823",
  "session_id": "sess_81729",
  "product_id": "prod_102",
  "product_name": "Wireless Noise-Canceling Headphones",
  "category": "Electronics",
  "price": 149.99,
  "quantity": 1,
  "device": "mobile | desktop | tablet",
  "location": {
    "country": "India",
    "city": "Bengaluru"
  }
}
```

### Live Metrics to Track on the Dashboard
1. **Live Velocity:** Events per second (EPS) & Orders per minute.
2. **Financials:** Gross Merchandise Value (GMV) / Live Revenue ticker.
3. **Product Analytics:** Top 5 selling categories and products (updated in real time).
4. **Funnel Tracking:** View $\to$ Add to Cart $\to$ Purchase conversion rate.
5. **Real-Time Stream Feed:** Terminal-style live event log ticker.

---

## 🗺️ 4. Phased Implementation Roadmap

### Phase 1: Environment Setup & Core Foundations (Day 1)
- [ ] Initialize Python virtual environment (`.venv`) and dependencies:
  - `fastapi`, `uvicorn[standard]`, `redis`, `pydantic`, `faker`, `websockets`.
- [ ] Configure local **Redis** instance (via Docker `docker run -p 6379:6379 redis:alpine` or Redis on Windows).
- [ ] Establish repository folder structure:
  ```text
  e-commerce-real-time-data-analytics/
  ├── data_generator/       # Python Faker event simulator
  │   ├── config.py
  │   └── generator.py
  ├── backend/              # FastAPI application
  │   ├── app/
  │   │   ├── api/          # Endpoints (REST + WebSocket)
  │   │   ├── core/         # Redis connection & settings
  │   │   ├── models/       # Pydantic Event schemas
  │   │   └── services/     # Aggregators & Pub/Sub consumers
  │   └── main.py
  ├── dashboard/            # Frontend (HTML/JS or React/Streamlit)
  ├── docs/                 # Architecture & diagrams
  ├── docker-compose.yml    # Redis & optional services
  ├── requirements.txt
  └── README.md
  ```

### Phase 2: Data Generator & Event Producer (Day 2)
- [ ] Implement `data_generator/generator.py` with Faker:
  - Configurable generation rate (e.g., 5 to 50 events/second).
  - Realistic event weighting (70% views, 20% cart adds, 10% purchases).
  - Realistic product catalogs, categories, and geographic locations.
- [ ] Implement event publisher pushing to Redis channel (`ecommerce_events`).

### Phase 3: FastAPI Backend & Real-Time Aggregator (Day 3)
- [ ] Create Redis Pub/Sub listener using `asyncio` inside FastAPI lifecycle.
- [ ] Implement in-memory sliding window counters:
  - Total revenue (rolling 1-minute, 5-minute, all-time).
  - Event frequency counter (rolling 10-second window for EPS).
  - Category breakdown map.
- [ ] Implement WebSocket endpoint (`/ws/live-analytics`):
  - Broadcast aggregated statistics at 1-second intervals.
  - Broadcast individual high-priority events (e.g., purchases) immediately.

### Phase 4: Live Analytics Dashboard Frontend (Day 4)
- [ ] Construct modern dark-mode responsive dashboard:
  - **KPI Cards:** Live Revenue, Total Orders, Active Clicks, Conversion Rate.
  - **Real-Time Charts:** Live Sales Velocity (Chart.js / dynamic SVG/Canvas).
  - **Category Distribution Chart:** Real-time donut/bar chart.
  - **Live Ticker:** Glowing real-time purchase event log.
- [ ] Connect frontend to `ws://localhost:8000/ws/live-analytics` with auto-reconnection logic.

### Phase 5: Testing, Validation & Prototype Demo (Day 5)
- [ ] Stress-test ingestion with 50-100 events/sec to verify low latency.
- [ ] Verify zero memory leaks in the rolling window aggregator.
- [ ] Record a video/demo walkthrough for initial project submission.

---

## 🔄 5. Migration Strategy: Transitioning from Option B to Option A

When you are ready to scale to **Option A (Apache Kafka / Redpanda + Distributed Processing)**, the architecture will evolve seamlessly:

| Component | Prototype (Option B) | Full Final Year Project (Option A) | Migration Action |
| :--- | :--- | :--- | :--- |
| **Ingestion Broker** | Redis Pub/Sub | **Apache Kafka / Redpanda** | Change producer destination from Redis channel to Kafka topic (`orders-topic`). |
| **Stream Processing** | FastAPI in-memory aggregator | **Faust / PySpark / Apache Flink** | Extract aggregation logic into a dedicated streaming worker that reads from Kafka partitions. |
| **State Storage** | Redis Keys & In-Memory | **Redis + PostgreSQL (Time-Series)** | Kafka consumer writes raw events to PostgreSQL (historical) and aggregates to Redis (live cache). |
| **API & WebSockets** | FastAPI WebSockets | FastAPI WebSockets *(Unchanged)* | No change required. FastAPI continues serving WebSocket data to the dashboard. |
| **Frontend UI** | Real-Time Dashboard | Real-Time Dashboard *(Unchanged)* | 100% reusable; the WebSocket JSON payload contract stays identical! |

---

## 🛠️ Quick Commands to Run the Prototype

```powershell
# 1. Start Redis (Docker)
docker run --name redis-analytics -p 6379:6379 -d redis:alpine

# 2. Run Backend
cd backend
uvicorn main:app --reload --port 8000

# 3. Start Event Generator
cd data_generator
python generator.py --rate 10
```
