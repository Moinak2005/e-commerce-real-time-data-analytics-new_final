"""PulseStream Live Analytics Dashboard (Streamlit Edition).

Connects to the same FastAPI backend (/ws/analytics and /api/v1/metrics)
as the HTML/CSS/JS dashboard so users can launch either UI independently.
"""

from collections import deque
from datetime import datetime
import html
import json
import threading
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

import httpx
import streamlit as st
from websockets.sync.client import connect as ws_connect


MAX_CHART_POINTS = 30
MAX_TICKER_ITEMS = 25
MAX_SEEN_IDS = 200
DEFAULT_BACKEND_URL = "http://127.0.0.1:8000"


def format_inr(value: float | int) -> str:
    """Format a number in Indian Rupee grouping (e.g., ₹1,23,456.78)."""
    num = float(value or 0.0)
    sign = "-" if num < 0 else ""
    num = abs(num)
    whole, frac = f"{num:.2f}".split(".")
    if len(whole) <= 3:
        grouped = whole
    else:
        last_three = whole[-3:]
        rest = whole[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last_three
    return f"{sign}₹{grouped}.{frac}"


def format_indian_int(value: int | float) -> str:
    """Format integer counts using Indian comma grouping."""
    num = int(value or 0)
    sign = "-" if num < 0 else ""
    s = str(abs(num))
    if len(s) <= 3:
        return f"{sign}{s}"
    last_three = s[-3:]
    rest = s[:-3]
    parts = []
    while len(rest) > 2:
        parts.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        parts.append(rest)
    return f"{sign}{','.join(reversed(parts))},{last_three}"


def format_local_time(timestamp_str: Optional[str]) -> str:
    """Format ISO-8601 timestamp into local HH:MM:SS display."""
    if not timestamp_str:
        return "--:--:--"
    try:
        dt = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
        return dt.astimezone().strftime("%I:%M:%S %p")
    except ValueError:
        return "--:--:--"


def to_ws_url(http_url: str) -> str:
    """Convert http(s)://host:port into ws(s)://host:port/ws/analytics."""
    parsed = urlparse(http_url.strip().rstrip("/"))
    scheme = "wss" if parsed.scheme == "https" else "ws"
    netloc = parsed.netloc or "127.0.0.1:8000"
    return f"{scheme}://{netloc}/ws/analytics"


class LiveStreamClient:
    """Background WebSocket listener maintaining live snapshots, EPS history, and ticker items."""

    def __init__(self, backend_url: str):
        self.backend_url = backend_url.rstrip("/")
        self.ws_url = to_ws_url(self.backend_url)
        self._lock = threading.Lock()
        self._stop_event = threading.Event()

        self.status: str = "CONNECTING..."
        self.latest_snapshot: Optional[Dict[str, Any]] = None
        self.eps_history: deque[float] = deque([0.0] * MAX_CHART_POINTS, maxlen=MAX_CHART_POINTS)
        self.ticker_items: deque[Dict[str, Any]] = deque(maxlen=MAX_TICKER_ITEMS)
        self._seen_purchase_ids: deque[str] = deque(maxlen=MAX_SEEN_IDS)
        self._seen_set: set[str] = set()
        self._last_chart_update: float = 0.0

        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def _ingest_payload(self, data: Dict[str, Any]) -> None:
        if not isinstance(data, dict) or data.get("type") == "pong":
            return

        now = time.monotonic()
        with self._lock:
            self.latest_snapshot = data

            if data.get("trigger") == "periodic_refresh" or (now - self._last_chart_update) >= 0.9:
                self._last_chart_update = now
                self.eps_history.append(float(data.get("events_per_second") or 0.0))

            recent = data.get("recent_purchases")
            if isinstance(recent, list):
                # Iterate reversed (oldest -> newest among recent batch) so newest lands at index 0
                for item in reversed(recent):
                    if not isinstance(item, dict):
                        continue
                    event_id = item.get("event_id")
                    if event_id and event_id not in self._seen_set:
                        if len(self._seen_purchase_ids) >= MAX_SEEN_IDS:
                            oldest = self._seen_purchase_ids.popleft()
                            self._seen_set.discard(oldest)
                        self._seen_purchase_ids.append(event_id)
                        self._seen_set.add(event_id)
                        self.ticker_items.appendleft(item)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._lock:
                if self.status != "LIVE STREAM":
                    self.status = "CONNECTING..."
            try:
                with ws_connect(self.ws_url, open_timeout=3.0) as websocket:
                    with self._lock:
                        self.status = "LIVE STREAM"
                    while not self._stop_event.is_set():
                        raw_msg = websocket.recv(timeout=2.0)
                        payload = json.loads(raw_msg)
                        self._ingest_payload(payload)
            except TimeoutError:
                # Idle recv timeout — keep loop alive
                continue
            except Exception:
                with self._lock:
                    self.status = "DISCONNECTED"
                time.sleep(2.0)

    def fetch_rest_fallback(self) -> Optional[Dict[str, Any]]:
        """Fetch latest snapshot over REST if WebSocket hasn't delivered one yet."""
        try:
            resp = httpx.get(f"{self.backend_url}/api/v1/metrics", timeout=1.5)
            resp.raise_for_status()
            data = resp.json()
            self._ingest_payload(data)
            return data
        except Exception:
            return None

    def get_state(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "status": self.status,
                "snapshot": self.latest_snapshot,
                "eps_history": list(self.eps_history),
                "ticker_items": list(self.ticker_items),
            }

    def stop(self) -> None:
        self._stop_event.set()


@st.cache_resource
def get_stream_client(backend_url: str) -> LiveStreamClient:
    """Keep a single WebSocket background listener per backend URL."""
    return LiveStreamClient(backend_url)


THEMES: Dict[str, Dict[str, str]] = {
    "Dark": {
        "app_bg": (
            "radial-gradient(circle at 15% 15%, rgba(99, 102, 241, 0.09) 0%, transparent 40%), "
            "radial-gradient(circle at 85% 85%, rgba(16, 185, 129, 0.07) 0%, transparent 40%), "
            "#080c14"
        ),
        "sidebar_bg": "#0b1120",
        "text_main": "#f8fafc",
        "text_muted": "#94a3b8",
        "stage_text": "#e2e8f0",
        "card_bg": "rgba(15, 23, 42, 0.78)",
        "panel_bg": "rgba(15, 23, 42, 0.75)",
        "ticker_bg": "rgba(30, 41, 59, 0.65)",
        "badge_bg": "rgba(30, 41, 59, 0.85)",
        "pill_bg": "rgba(15, 23, 42, 0.85)",
        "border": "rgba(255, 255, 255, 0.08)",
        "bar_bg": "rgba(255, 255, 255, 0.07)",
        "chart_grid": "rgba(255, 255, 255, 0.06)",
        "chart_domain": "rgba(255, 255, 255, 0.12)",
        "chart_label": "#94a3b8",
        "legend_label": "#cbd5e1",
        "emerald": "#10b981",
    },
    "Light": {
        "app_bg": (
            "radial-gradient(circle at 15% 15%, rgba(99, 102, 241, 0.07) 0%, transparent 40%), "
            "radial-gradient(circle at 85% 85%, rgba(16, 185, 129, 0.06) 0%, transparent 40%), "
            "#f1f5f9"
        ),
        "sidebar_bg": "#ffffff",
        "text_main": "#0f172a",
        "text_muted": "#475569",
        "stage_text": "#1e293b",
        "card_bg": "#ffffff",
        "panel_bg": "#ffffff",
        "ticker_bg": "#f8fafc",
        "badge_bg": "#e2e8f0",
        "pill_bg": "#ffffff",
        "border": "rgba(15, 23, 42, 0.10)",
        "bar_bg": "rgba(15, 23, 42, 0.08)",
        "chart_grid": "rgba(15, 23, 42, 0.08)",
        "chart_domain": "rgba(15, 23, 42, 0.18)",
        "chart_label": "#475569",
        "legend_label": "#334155",
        "emerald": "#059669",
    },
}


def inject_custom_css(theme_name: str) -> None:
    t = THEMES[theme_name]
    st.markdown(
        f"""
        <style>
        [data-testid="stHeader"] {{
            background: transparent;
            color: {t["text_main"]};
        }}
        [data-testid="stSidebar"] {{
            background-color: {t["sidebar_bg"]};
            color: {t["text_main"]};
            border-right: 1px solid {t["border"]};
        }}
        [data-testid="stSidebar"] * {{
            color: {t["text_main"]};
        }}
        .stApp {{
            background: {t["app_bg"]};
            color: {t["text_main"]};
        }}
        .block-container {{
            padding-top: 4.25rem;
            padding-bottom: 1.5rem;
            max-width: 1500px;
        }}
        .ps-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 6px 0 14px 0;
            border-bottom: 1px solid {t["border"]};
            margin-bottom: 18px;
            flex-wrap: wrap;
            gap: 12px;
        }}
        .ps-brand {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}
        .ps-icon {{
            width: 42px;
            height: 42px;
            border-radius: 11px;
            background: linear-gradient(135deg, #4f46e5, #06b6d4);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 20px;
            color: #ffffff;
            box-shadow: 0 4px 14px rgba(79, 70, 229, 0.35);
        }}
        .ps-title {{
            font-size: 21px;
            font-weight: 800;
            letter-spacing: -0.4px;
            color: {t["text_main"]};
            margin: 0;
        }}
        .ps-title span {{ color: #06b6d4; }}
        .ps-subtitle {{
            font-size: 12.5px;
            color: {t["text_muted"]};
            margin: 0;
        }}
        .ps-badges {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .ps-engine-badge {{
            background: {t["badge_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
            padding: 6px 12px;
            font-size: 12px;
            color: {t["text_muted"]};
        }}
        .ps-engine-tag {{
            color: #6366f1;
            font-weight: 700;
            margin-right: 6px;
        }}
        .ps-pill {{
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 6px 13px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            border: 1px solid {t["border"]};
            background: {t["pill_bg"]};
        }}
        .ps-pill.live {{
            border-color: rgba(16, 185, 129, 0.45);
            color: {t["emerald"]};
            background: rgba(16, 185, 129, 0.12);
        }}
        .ps-pill.connecting {{
            border-color: rgba(245, 158, 11, 0.45);
            color: #d97706;
            background: rgba(245, 158, 11, 0.12);
        }}
        .ps-pill.off {{
            border-color: rgba(244, 63, 94, 0.45);
            color: #e11d48;
            background: rgba(244, 63, 94, 0.12);
        }}
        .ps-kpi-card {{
            background: {t["card_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 14px;
            padding: 16px 18px;
            height: 100%;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
        }}
        .ps-kpi-title {{
            font-size: 12px;
            font-weight: 600;
            color: {t["text_muted"]};
            text-transform: uppercase;
            letter-spacing: 0.4px;
            margin-bottom: 6px;
        }}
        .ps-kpi-val {{
            font-size: 26px;
            font-weight: 800;
            color: {t["text_main"]};
            line-height: 1.2;
            margin-bottom: 6px;
        }}
        .ps-kpi-sub {{
            font-size: 12px;
            color: {t["text_muted"]};
        }}
        .ps-kpi-sub strong {{ color: {t["emerald"]}; }}
        .ps-panel {{
            background: {t["panel_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 14px;
            padding: 16px 18px;
            margin-bottom: 14px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
        }}
        .ps-panel-title {{
            font-size: 15px;
            font-weight: 700;
            color: {t["text_main"]};
            margin-bottom: 2px;
        }}
        .ps-panel-sub {{
            font-size: 12px;
            color: {t["text_muted"]};
            margin-bottom: 10px;
        }}
        .ps-stage {{ margin-bottom: 12px; }}
        .ps-stage-row {{
            display: flex;
            justify-content: space-between;
            font-size: 12.5px;
            color: {t["stage_text"]};
            margin-bottom: 4px;
        }}
        .ps-bar-bg {{
            width: 100%;
            height: 8px;
            background: {t["bar_bg"]};
            border-radius: 999px;
            overflow: hidden;
        }}
        .ps-bar-fill {{ height: 100%; border-radius: 999px; }}
        .ps-ticker-scroll {{
            max-height: 410px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 8px;
            padding-right: 4px;
        }}
        .ps-ticker-item {{
            background: {t["ticker_bg"]};
            border: 1px solid {t["border"]};
            border-left: 3px solid {t["emerald"]};
            border-radius: 10px;
            padding: 10px 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
        }}
        .ps-ticker-prod {{
            font-size: 13px;
            font-weight: 600;
            color: {t["text_main"]};
        }}
        .ps-ticker-meta {{
            font-size: 11.5px;
            color: {t["text_muted"]};
        }}
        .ps-ticker-price {{
            font-size: 13.5px;
            font-weight: 700;
            color: {t["emerald"]};
            white-space: nowrap;
        }}
        .ps-device-row {{
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-top: 12px;
            padding-top: 10px;
            border-top: 1px solid {t["border"]};
        }}
        .ps-device-badge {{
            background: {t["badge_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
            padding: 4px 10px;
            font-size: 11.5px;
            color: {t["stage_text"]};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_dashboard_body(client: LiveStreamClient, theme_name: str) -> None:
    t = THEMES[theme_name]
    state = client.get_state()
    snapshot = state["snapshot"]

    if snapshot is None or state["status"] != "LIVE STREAM":
        rest_snap = client.fetch_rest_fallback()
        if rest_snap is not None:
            state = client.get_state()
            snapshot = state["snapshot"]

    status = state["status"]
    if status == "LIVE STREAM":
        pill_cls, dot = "live", "🟢"
    elif status == "CONNECTING...":
        pill_cls, dot = "connecting", "🟡"
    else:
        pill_cls, dot = "off", "🔴"

    # Header
    st.markdown(
        f"""
        <div class="ps-header">
            <div class="ps-brand">
                <div class="ps-icon">⚡</div>
                <div>
                    <div class="ps-title">PULSESTREAM <span>ANALYTICS</span></div>
                    <div class="ps-subtitle">Pure-Python Real-Time Stream Engine (Streamlit Edition)</div>
                </div>
            </div>
            <div class="ps-badges">
                <div class="ps-engine-badge"><span class="ps-engine-tag">ENGINE</span>FastAPI + In-Memory Queue</div>
                <div class="ps-pill {pill_cls}">{dot} {html.escape(status)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    data = snapshot or {}
    total_rev = float(data.get("total_revenue_lifetime") or 0.0)
    rolling_rev = float(data.get("rolling_revenue_60s") or 0.0)
    eps = float(data.get("events_per_second") or 0.0)
    total_events = int(data.get("total_events_lifetime") or 0)
    conv_rate = float(data.get("conversion_rate_percent") or 0.0)
    views = int(data.get("views_count") or 0)
    carts = int(data.get("cart_additions_count") or 0)
    purchases = int(data.get("purchases_count") or 0)

    # 4 KPI Cards
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="ps-kpi-card">
                <div class="ps-kpi-title">💰 Gross Revenue (GMV)</div>
                <div class="ps-kpi-val">{format_inr(total_rev)}</div>
                <div class="ps-kpi-sub"><strong>{format_inr(rolling_rev)}</strong> rolling in last 60s</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="ps-kpi-card">
                <div class="ps-kpi-title">⚡ Live Velocity</div>
                <div class="ps-kpi-val">{eps:.1f} <span style="font-size:14px;color:{t["text_muted"]};">EPS</span></div>
                <div class="ps-kpi-sub">Events per second (60s sliding window)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="ps-kpi-card">
                <div class="ps-kpi-title">📈 Total Processed Events</div>
                <div class="ps-kpi-val">{format_indian_int(total_events)}</div>
                <div class="ps-kpi-sub">Zero packet loss | Native memory pipeline</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="ps-kpi-card">
                <div class="ps-kpi-title">🎯 Purchase-to-View Ratio</div>
                <div class="ps-kpi-val">{conv_rate:.2f}%</div>
                <div class="ps-kpi-sub">{format_indian_int(purchases)} orders / {format_indian_int(views)} views</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)

    # Main Visualizations (Left charts + Right live purchase ticker)
    left_col, right_col = st.columns([1.85, 1.0])

    with left_col:
        # Velocity Line Chart
        st.markdown(
            """
            <div class="ps-panel">
                <div class="ps-panel-title">Real-Time Event Ingestion Velocity</div>
                <div class="ps-panel-sub">Rolling 60-second throughput recorded per second (LIVE FEED)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        eps_series = state["eps_history"]
        vel_points = [{"t": idx + 1, "EPS": val} for idx, val in enumerate(eps_series)]
        st.vega_lite_chart(
            {
                "height": 230,
                "background": "transparent",
                "config": {
                    "view": {"stroke": "transparent"},
                    "axis": {
                        "gridColor": t["chart_grid"],
                        "domainColor": t["chart_domain"],
                        "labelColor": t["chart_label"],
                        "titleColor": t["chart_label"],
                    },
                },
                "data": {"values": vel_points},
                "mark": {
                    "type": "area",
                    "line": {"color": "#6366f1", "width": 2.5},
                    "color": {
                        "x1": 1,
                        "y1": 1,
                        "x2": 1,
                        "y2": 0,
                        "gradient": "linear",
                        "stops": [
                            {"offset": 0, "color": "rgba(99,102,241,0.02)"},
                            {"offset": 1, "color": "rgba(99,102,241,0.28)"},
                        ],
                    },
                    "interpolate": "monotone",
                },
                "encoding": {
                    "x": {"field": "t", "type": "quantitative", "axis": None},
                    "y": {
                        "field": "EPS",
                        "type": "quantitative",
                        "scale": {"domainMin": 0},
                        "title": "Events / Sec (EPS)",
                    },
                    "tooltip": [{"field": "EPS", "type": "quantitative", "format": ".2f"}],
                },
            },
            use_container_width=True,
        )

        # Bottom Left Row: Event Distribution + Category Share
        dist_col, cat_col = st.columns(2)
        with dist_col:
            cart_pct = min(round((carts / views) * 100), 100) if views > 0 else 0
            purchase_pct = min(round((purchases / views) * 100), 100) if views > 0 else 0
            views_pct = 100 if views > 0 else 0

            st.markdown(
                f"""
                <div class="ps-panel">
                    <div class="ps-panel-title">Event Distribution</div>
                    <div class="ps-panel-sub">Simulated activity share across event types</div>
                    <div class="ps-stage">
                        <div class="ps-stage-row"><span>1. Product Views</span><strong>{format_indian_int(views)}</strong></div>
                        <div class="ps-bar-bg"><div class="ps-bar-fill" style="width:{views_pct}%;background:#6366f1;"></div></div>
                    </div>
                    <div class="ps-stage">
                        <div class="ps-stage-row"><span>2. Added to Cart</span><strong>{format_indian_int(carts)}</strong></div>
                        <div class="ps-bar-bg"><div class="ps-bar-fill" style="width:{cart_pct}%;background:#06b6d4;"></div></div>
                    </div>
                    <div class="ps-stage" style="margin-bottom:0;">
                        <div class="ps-stage-row"><span>3. Completed Purchases</span><strong>{format_indian_int(purchases)}</strong></div>
                        <div class="ps-bar-bg"><div class="ps-bar-fill" style="width:{purchase_pct}%;background:#10b981;"></div></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with cat_col:
            st.markdown(
                """
                <div class="ps-panel">
                    <div class="ps-panel-title">Category Share</div>
                    <div class="ps-panel-sub">Event distribution across catalogues</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            cat_counts = data.get("category_counts") or {}
            cat_rows = [{"Category": k, "Events": int(v or 0)} for k, v in cat_counts.items() if int(v or 0) > 0]
            if cat_rows:
                st.vega_lite_chart(
                    {
                        "height": 195,
                        "background": "transparent",
                        "config": {
                            "view": {"stroke": "transparent"},
                            "legend": {"labelColor": t["legend_label"], "titleColor": t["legend_label"]},
                        },
                        "data": {"values": cat_rows},
                        "mark": {"type": "arc", "innerRadius": 48},
                        "encoding": {
                            "theta": {"field": "Events", "type": "quantitative"},
                            "color": {
                                "field": "Category",
                                "type": "nominal",
                                "scale": {
                                    "range": ["#6366f1", "#06b6d4", "#10b981", "#f59e0b", "#ec4899"]
                                },
                            },
                            "tooltip": [
                                {"field": "Category", "type": "nominal"},
                                {"field": "Events", "type": "quantitative"},
                            ],
                        },
                    },
                    use_container_width=True,
                )
            else:
                st.caption("Waiting for category events from generator...")

    with right_col:
        dev_counts = data.get("device_counts") or {}
        total_dev = sum(int(v or 0) for v in dev_counts.values()) or 1
        d_desktop = round((int(dev_counts.get("desktop") or 0) / total_dev) * 100)
        d_mobile = round((int(dev_counts.get("mobile") or 0) / total_dev) * 100)
        d_tablet = round((int(dev_counts.get("tablet") or 0) / total_dev) * 100)

        ticker_items: List[Dict[str, Any]] = state["ticker_items"]
        if ticker_items:
            cards_html = []
            for item in ticker_items:
                prod = html.escape(str(item.get("product_name") or "Unknown product"))
                city = html.escape(str(item.get("city") or ""))
                country = html.escape(str(item.get("country") or ""))
                device = html.escape(str(item.get("device") or ""))
                t_str = html.escape(format_local_time(item.get("timestamp")))
                amount_str = html.escape(format_inr(float(item.get("amount") or 0.0)))
                cards_html.append(
                    f'<div class="ps-ticker-item">'
                    f'<div><div class="ps-ticker-prod">{prod}</div>'
                    f'<div class="ps-ticker-meta">{city}, {country} • {device} • {t_str}</div></div>'
                    f'<div class="ps-ticker-price">{amount_str}</div>'
                    f'</div>'
                )
            ticker_body = f'<div class="ps-ticker-scroll">{"".join(cards_html)}</div>'
        else:
            ticker_body = (
                f'<div style="padding:36px 12px;text-align:center;color:{t["text_muted"]};font-size:13px;">'
                "Waiting for simulated orders from generator..."
                "</div>"
            )

        st.markdown(
            f"""
            <div class="ps-panel">
                <div class="ps-panel-title">🟢 Live Purchase Stream</div>
                <div class="ps-panel-sub">Instant orders pushed on checkout (latest 25)</div>
                {ticker_body}
                <div class="ps-device-row">
                    <span class="ps-device-badge">Desktop: {d_desktop}%</span>
                    <span class="ps-device-badge">Mobile: {d_mobile}%</span>
                    <span class="ps-device-badge">Tablet: {d_tablet}%</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def main() -> None:
    st.set_page_config(
        page_title="PulseStream Analytics (Streamlit)",
        page_icon="⚡",
        layout="wide",
    )

    with st.sidebar:
        st.header("Dashboard Controls")
        theme_name = st.radio("Theme Mode", ["Dark", "Light"], index=0, horizontal=True)
        backend_url = st.text_input("FastAPI Backend URL", value=DEFAULT_BACKEND_URL)
        live_enabled = st.toggle("Live Auto-Refresh (1s)", value=True)
        st.caption(
            "Both the HTML dashboard (http://127.0.0.1:8000/) and this Streamlit UI "
            "read from the same FastAPI backend."
        )

    inject_custom_css(theme_name)
    client = get_stream_client(backend_url)

    if live_enabled:
        @st.fragment(run_every=1.0)
        def live_fragment() -> None:
            render_dashboard_body(client, theme_name)

        live_fragment()
    else:
        render_dashboard_body(client, theme_name)
        if st.button("Refresh Snapshot Now"):
            client.fetch_rest_fallback()


if __name__ == "__main__":
    main()
