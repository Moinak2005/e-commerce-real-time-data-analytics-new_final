# 🎓 Learning Guide: Technologies Behind PulseStream

> **Purpose:** A structured roadmap of all computer science concepts, libraries, and technologies used in this project. Study these topics to confidently understand, explain, and defend every single line of code in an interview, viva, or presentation.

---

## 🗺️ Visual Technology Tree

```
PulseStream Learning Stack
├── 1. Python Concurrency & Asynchronous Programming (asyncio, event loops)
├── 2. Data Structures & Algorithmic Efficiency (collections.deque, sliding window, O(1))
├── 3. Modern Web Backend with FastAPI & Uvicorn (ASGI, lifespan, REST endpoints)
├── 4. Data Validation with Pydantic v2 (type safety, schemas, serialization)
├── 5. Real-Time Networking: WebSockets vs. HTTP (RFC 6455, full-duplex)
├── 6. Modern Frontend & Browser Security (Vanilla ES6, Chart.js, XSS-safe DOM)
├── 7. Telemetry Simulation & Distributed Concepts (Faker, bursts, Kafka/Redis roadmap)
├── 8. Streamlit Dashboard & Thread-Safe Streaming (st.fragment, threading, SVG/Vega-Lite)
└── 9. Automated Testing (unittest, httpx.ASGITransport, mock clocks & WebSockets)
```

---

## 📚 1. Python Asynchronous Programming (`asyncio`)
> **Where it is used:** `backend/main.py`, `backend/app/services/queue.py`, `data_generator/generator.py`

### What You Need to Learn:
* **Synchronous vs. Asynchronous:** Why traditional Python waits for network requests to finish (`time.sleep` vs `asyncio.sleep`), and how async lets a single CPU core juggle thousands of tasks.
* **The Event Loop:** The internal coordinator that checks which task is ready to resume execution.
* **Coroutines (`async def` & `await`):** Functions that can pause execution (yielding control back to the event loop) and resume later.
* **`asyncio.Queue` & `task_done()`:** The in-memory, First-In-First-Out (FIFO) buffer used as our message broker (`push_event`, `get_next_event`, and `mark_event_done()` called inside a `finally` block so queue draining/tracking stays accurate).
* **Background Tasks (`asyncio.create_task`):** How our server runs the queue consumer and periodic broadcaster concurrently in the background.

### 🎯 Key Interview Questions to Prepare:
1. *Why did you use `asyncio.Queue` instead of a standard Python `list`?*  
   *(Answer: Standard lists are not asynchronous. `asyncio.Queue` provides non-blocking `get()` and `put()` coroutines that pause gracefully without blocking the whole server thread).*
2. *What is the difference between concurrency and parallelism?*  
   *(Answer: Concurrency is juggling multiple tasks at the same time on one thread using cooperative multitasking; parallelism is running tasks simultaneously across multiple CPU cores).*

---

## ⚡ 2. Data Structures & Algorithmic Efficiency
> **Where it is used:** `backend/app/services/aggregator.py`

### What You Need to Learn:
* **Double-Ended Queue (`collections.deque`):** Why `deque.append()` and `deque.popleft()` run in **$O(1)$ constant time**, while deleting the first element of a regular Python list takes **$O(N)$ linear time**.
* **The Sliding Window Pattern:** How to track metrics over a rolling temporal duration (the last 60 seconds) without scanning the entire history of events.
* **Incremental Rolling Revenue ($O(1)$):** Instead of looping through the entire window on every event, `LiveAnalyticsAggregator` adds `price * quantity` when a purchase arrives and subtracts it when that purchase is popped from the front.
* **Startup-Aware EPS:** Uses `effective_window = min(window_seconds, max(elapsed, 1.0))` so Events Per Second is accurate during the first 60 seconds after startup.
* **Amortized Time Complexity:** Why evicting expired events from the front of the deque has an amortized cost of $O(1)$ per event.
* **Monotonic Clocks (`time.monotonic()`):** Why streaming systems use monotonic clocks instead of system wall clocks (`time.time()`) to avoid errors caused by daylight saving time or NTP adjustments.

### 🎯 Key Interview Questions to Prepare:
1. *What is the time complexity of adding and pruning an event in your sliding window?*  
   *(Answer: Amortized $O(1)$ time complexity because each event is added to the tail once and removed from the head at most once).*

---

## 🚀 3. FastAPI & ASGI Architecture
> **Where it is used:** `backend/main.py`, `backend/app/api/events.py`

### What You Need to Learn:
* **What is ASGI (Asynchronous Server Gateway Interface)?** The standard interface used by modern asynchronous Python servers (like **Uvicorn**) to handle concurrent connections.
* **FastAPI Routers & Dependency Injection:** How `APIRouter` organizes endpoints modularly into separate files (`events.py`, `websockets.py`).
* **FastAPI Lifespan Context Manager (`@asynccontextmanager`):** How background workers are spawned on server startup and cleanly terminated on shutdown.
* **CORS (Cross-Origin Resource Sharing):** Why CORS middleware is necessary so web browsers can connect to local API endpoints.

---

## 🛡️ 4. Data Validation with Pydantic (v2)
> **Where it is used:** `backend/app/models/event.py`

### What You Need to Learn:
* **Data Schemas (`BaseModel`):** How Pydantic enforces strict type checking at runtime using standard Python type hints (`EventPayload`, `Location`, `MetricsSnapshot`).
* **Input Sanitization & Limits:** Using `Field(min_length=..., max_length=..., ge=..., le=...)` to cap string lengths, block negative prices, and bound quantities (`1..1000`), plus `@field_validator("timestamp")` to reject invalid ISO-8601 dates with HTTP `422`.
* **Model Serialization (`model_dump()`):** Converting rich Python class instances into clean dictionary payloads ready for JSON conversion.

---

## 📡 5. Real-Time Networking: WebSockets (`ws://`) vs. HTTP
> **Where it is used:** `backend/app/api/websockets.py`, `dashboard/app.js`, `streamlit_app/app.py`

### What You Need to Learn:
* **The Limitations of HTTP:** HTTP is a one-way, request-response protocol. The client must ask for data; the server cannot speak unless spoken to.
* **The WebSocket Protocol (RFC 6455):** An upgraded, persistent, bi-directional TCP connection.
* **Why WebSockets are Faster:** Once the handshake is complete, data frames carry only a **2-byte header overhead**, compared to hundreds of bytes of HTTP headers on every single request.
* **Safe `ConnectionManager` Broadcasting:** How the server enforces `max_ws_connections`, copies active sockets under an `asyncio.Lock`, sends with `asyncio.wait_for(..., timeout=2.0)` outside the lock so one slow client doesn't block others, and automatically removes broken connections.

### 🎯 Key Interview Questions to Prepare:
1. *Why not use Server-Sent Events (SSE) or Long Polling instead of WebSockets?*  
   *(Answer: WebSockets provide a true bi-directional full-duplex connection. While SSE is one-way server-to-client, WebSockets allow future client-side commands like dynamic window resizing or category filtering without extra HTTP calls).*

---

## 🎨 6. Modern Frontend Engineering, Security & DOM Performance
> **Where it is used:** `dashboard/index.html`, `dashboard/styles.css`, `dashboard/app.js`

### What You Need to Learn:
* **Vanilla JavaScript ES6+:** Handling WebSockets (`new WebSocket()`), formatting Indian Rupees (`Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })`), and managing auto-reconnects.
* **XSS-Safe DOM Rendering:** Why `renderTickerItem()` uses `document.createElement()` and `.textContent` (and `replaceChildren()` for device badges) instead of `.innerHTML` — preventing malicious HTML/JS in product names from executing.
* **Chart.js HTML5 Canvas Rendering:** How Chart.js draws time-series curves using hardware-accelerated HTML5 `<canvas>` rather than heavy DOM nodes.
* **The "DOM Flooding / Browser Freeze" Problem:** Why updating HTML elements too rapidly causes browser threads to lock up, and how we solved it using **25-item ticker capping** and **900ms chart update throttling**.
* **CSS Glassmorphism:** Using `backdrop-filter: blur()`, CSS variables, CSS Grid, and flexbox for dark-mode interfaces.

---

## 🏭 7. Telemetry Simulation & Big Data Concepts
> **Where it is used:** `data_generator/config.py`, `data_generator/generator.py`, `ROADMAP_OPTION_B.md`, `ROADMAP_OPTION_C.md`

### What You Need to Learn:
* **Synthetic Data Generation with `Faker`:** Generating a 500-user pool, 15 weighted Indian cities, INR prices, and `positive_rate` CLI argument validation.
* **Weighted Probabilities & Organic Spikes:** Using `CATEGORY_WEIGHTS`, `EVENT_WEIGHTS`, `JITTER_RANGE`, and `BURST_PROBABILITY` (`--steady` to disable) to create realistic traffic waves and sudden spikes instead of flat robot timing.
* **The Evolution Path (Option C ➔ Option B ➔ Option A):**
  * **Option C (Current):** Pure Python in-memory queue.
  * **Option B:** Redis Pub/Sub for multi-process worker decoupling.
  * **Option A:** Apache Kafka cluster + Apache Flink for multi-node distributed streaming.

---

## 📊 8. Streamlit Alternate Dashboard & Thread-Safe Streaming
> **Where it is used:** `streamlit_app/app.py`, `.streamlit/config.toml`

### What You Need to Learn:
* **Why a Background Thread (`threading.Thread` + `threading.Lock`):** Streamlit re-runs UI code on every refresh, so `LiveStreamClient` listens to `/ws/analytics` in a daemon background thread and stores snapshots safely behind a lock (cached via `@st.cache_resource`).
* **Partial Reruns (`@st.fragment(run_every=1.0)`):** Refreshes only the live dashboard section every second without flickering the sidebar.
* **REST Fallback (`httpx`) & Security (`html.escape`):** Falls back to `GET /api/v1/metrics` if WebSocket hasn't delivered data yet, and escapes all dynamic strings before rendering HTML cards.
* **Dark/Light Mode & Custom Charts:** Uses `THEMES["Dark" | "Light"]`, `st.vega_lite_chart`, and pure-Python SVG builders (`build_category_share_svg`, `build_event_distribution_horizontal_bar_svg`).

---

## 🧪 9. Automated Testing (`unittest` & `httpx.ASGITransport`)
> **Where it is used:** `tests/test_pipeline.py`

### What You Need to Learn:
* **In-Process API Testing (`httpx.ASGITransport`):** Tests FastAPI endpoints (`POST /api/v1/events` `202`/`422`, `GET /api/v1/metrics`) without needing a separate running server.
* **Time-Travel Testing (`unittest.mock.patch`):** Mocks `time.monotonic()` to jump 65 seconds forward and verify 60-second sliding-window expiry instantly.
* **Mocking Async Components (`FakeWebSocket`):** Tests `ConnectionManager` connection caps, stale-client removal, `asyncio.Queue` backpressure, `task_done()`, and XSS-safe payload propagation.

---

## 📖 Recommended Study Resources (All Free)

1. **Python `asyncio` Documentation:** [docs.python.org/3/library/asyncio.html](https://docs.python.org/3/library/asyncio.html)
2. **FastAPI Official Tutorial:** [fastapi.tiangolo.com/tutorial/](https://fastapi.tiangolo.com/tutorial/)
3. **Pydantic v2 Documentation:** [docs.pydantic.dev/latest/](https://docs.pydantic.dev/latest/)
4. **MDN WebSockets Guide:** [developer.mozilla.org/en-US/docs/Web/API/WebSockets_API](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API)
5. **Chart.js Getting Started:** [www.chartjs.org/docs/latest/getting-started/](https://www.chartjs.org/docs/latest/getting-started/)
6. **Streamlit Fragments & Caching:** [docs.streamlit.io/develop/concepts/architecture/fragments](https://docs.streamlit.io/develop/concepts/architecture/fragments)
7. **Book (Highly Recommended):** *Designing Data-Intensive Applications* by Martin Kleppmann (specifically Chapter 11 on Stream Processing).
