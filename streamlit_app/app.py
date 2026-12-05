"""PulseStream Live Analytics Dashboard (Streamlit Edition).

Connects to the same FastAPI backend (/ws/analytics and /api/v1/metrics)
as the HTML/CSS/JS dashboard so users can launch either UI independently.
"""

from collections import deque
from datetime import datetime
import html
import json
import math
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


def format_compact_int(value: int | float) -> str:
    """Format integer counts compactly (e.g., 100K) for tight SVG center labels."""
    num = int(value or 0)
    if abs(num) >= 1_000_000:
        return f"{num / 1_000_000:.1f}M".rstrip("0").rstrip(".")
    if abs(num) >= 10_000:
        return f"{num / 1_000:.1f}K".rstrip("0").rstrip(".")
    return format_indian_int(num)


def _distribute_callout_ys(ys: List[float], min_gap: float, y_min: float, y_max: float) -> List[float]:
    """Spread callout label Y positions vertically so adjacent labels never overlap."""
    if not ys:
        return []
    adjusted = [max(y_min, min(y_max, y)) for y in ys]
    for i in range(1, len(adjusted)):
        if adjusted[i] - adjusted[i - 1] < min_gap:
            adjusted[i] = adjusted[i - 1] + min_gap
    if adjusted[-1] > y_max:
        shift = adjusted[-1] - y_max
        adjusted[-1] = y_max
        for i in range(len(adjusted) - 2, -1, -1):
            adjusted[i] = min(adjusted[i], adjusted[i + 1] - min_gap)
        if adjusted[0] < y_min:
            # Re-space evenly when tightly packed
            step = (y_max - y_min) / max(len(adjusted) - 1, 1)
            adjusted = [y_min + idx * step for idx in range(len(adjusted))]
    return adjusted


def build_category_share_svg(cat_counts: Dict[str, int], t: Dict[str, str], theme_name: str) -> str:
    """Render segmented Category Share donut with inner radial ticks, center total, and callouts."""
    items = sorted(
        [(str(k), int(v or 0)) for k, v in cat_counts.items() if int(v or 0) > 0],
        key=lambda kv: kv[1],
        reverse=True,
    )
    total = sum(v for _, v in items)
    if total <= 0:
        return ""

    palette = ["#6366f1", "#06b6d4", "#10b981", "#f59e0b", "#ec4899"]
    cx, cy = 220.0, 114.0
    r_in, r_out = 51.0, 73.0
    r_outer_ring = 80.0
    r_tick = 43.0
    r_anchor = (r_in + r_out) / 2.0
    r_elbow = 90.0

    tick_color = "rgba(148, 163, 184, 0.35)" if theme_name == "Dark" else "rgba(71, 85, 105, 0.32)"
    line_color = "rgba(148, 163, 184, 0.55)" if theme_name == "Dark" else "rgba(71, 85, 105, 0.55)"

    svg_parts: List[str] = [
        f'<svg viewBox="0 0 440 228" width="100%" style="display:block;max-height:228px;" '
        f'aria-label="Category Share donut chart">',
        f'<circle cx="{cx}" cy="{cy}" r="{r_outer_ring}" fill="none" stroke="{t["border"]}" stroke-width="1.2" />',
        f'<circle cx="{cx}" cy="{cy}" r="{r_tick}" fill="none" stroke="{tick_color}" '
        f'stroke-width="6.5" stroke-dasharray="1.3 4.0" />',
    ]

    gap_deg = 2.4 if len(items) > 1 else 0.0
    # Guard against tiny slices collapsing to zero when gap is subtracted
    usable_deg = 360.0 - gap_deg * len(items)
    current_deg = -90.0
    callouts: List[Dict[str, Any]] = []

    for idx, (cat_name, count) in enumerate(items):
        color = palette[idx % len(palette)]
        pct = (count / total) * 100.0
        sweep_deg = max(1.5, (count / total) * usable_deg)
        start_deg = current_deg + (gap_deg / 2.0 if len(items) > 1 else 0.0)
        end_deg = start_deg + sweep_deg
        mid_deg = (start_deg + end_deg) / 2.0
        current_deg = end_deg + (gap_deg / 2.0 if len(items) > 1 else 0.0)

        if len(items) == 1:
            r_mid = (r_in + r_out) / 2.0
            svg_parts.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r_mid}" fill="none" stroke="{color}" '
                f'stroke-width="{r_out - r_in}">'
                f'<title>{html.escape(cat_name)}: {count} ({pct:.1f}%)</title></circle>'
            )
        else:
            s_rad = math.radians(start_deg)
            e_rad = math.radians(end_deg)
            x_os = cx + r_out * math.cos(s_rad)
            y_os = cy + r_out * math.sin(s_rad)
            x_oe = cx + r_out * math.cos(e_rad)
            y_oe = cy + r_out * math.sin(e_rad)
            x_ie = cx + r_in * math.cos(e_rad)
            y_ie = cy + r_in * math.sin(e_rad)
            x_is = cx + r_in * math.cos(s_rad)
            y_is = cy + r_in * math.sin(s_rad)
            large_arc = 1 if sweep_deg > 180.0 else 0
            path_d = (
                f"M {x_os:.2f},{y_os:.2f} "
                f"A {r_out},{r_out} 0 {large_arc},1 {x_oe:.2f},{y_oe:.2f} "
                f"L {x_ie:.2f},{y_ie:.2f} "
                f"A {r_in},{r_in} 0 {large_arc},0 {x_is:.2f},{y_is:.2f} Z"
            )
            svg_parts.append(
                f'<path d="{path_d}" fill="{color}">'
                f'<title>{html.escape(cat_name)}: {count} ({pct:.1f}%)</title></path>'
            )

        m_rad = math.radians(mid_deg)
        ax = cx + r_anchor * math.cos(m_rad)
        ay = cy + r_anchor * math.sin(m_rad)
        ex = cx + r_elbow * math.cos(m_rad)
        ey = cy + r_elbow * math.sin(m_rad)
        is_right = math.cos(m_rad) >= 0.0
        callouts.append({
            "name": cat_name,
            "pct": pct,
            "ax": ax,
            "ay": ay,
            "ex": ex,
            "ey": ey,
            "is_right": is_right,
            "color": color,
        })

    right_side = sorted([c for c in callouts if c["is_right"]], key=lambda c: c["ey"])
    left_side = sorted([c for c in callouts if not c["is_right"]], key=lambda c: c["ey"])

    right_ys = _distribute_callout_ys([c["ey"] for c in right_side], min_gap=38.0, y_min=24.0, y_max=204.0)
    left_ys = _distribute_callout_ys([c["ey"] for c in left_side], min_gap=38.0, y_min=24.0, y_max=204.0)

    for side_items, label_ys, right_flag in ((right_side, right_ys, True), (left_side, left_ys, False)):
        for item, ly in zip(side_items, label_ys):
            end_x = 332.0 if right_flag else 108.0
            elbow_x = max(item["ex"], cx + r_elbow * 0.72) if right_flag else min(item["ex"], cx - r_elbow * 0.72)
            text_x = 338.0 if right_flag else 102.0
            anchor = "start" if right_flag else "end"
            pct_str = f"{item['pct']:.0f}%" if item["pct"] >= 1.0 else f"{item['pct']:.1f}%"
            svg_parts.append(
                f'<polyline points="{item["ax"]:.1f},{item["ay"]:.1f} {elbow_x:.1f},{ly:.1f} {end_x:.1f},{ly:.1f}" '
                f'fill="none" stroke="{line_color}" stroke-width="1.1" />'
                f'<circle cx="{item["ax"]:.1f}" cy="{item["ay"]:.1f}" r="2.4" fill="{t["text_main"]}" />'
                f'<text x="{text_x}" y="{ly - 3:.1f}" text-anchor="{anchor}" fill="{t["text_muted"]}" '
                f'font-size="10.5" font-weight="600" style="font-family: \'Google Sans Flex\', sans-serif;">'
                f'{html.escape(item["name"])}</text>'
                f'<text x="{text_x}" y="{ly + 11:.1f}" text-anchor="{anchor}" fill="{t["text_main"]}" '
                f'font-size="11.5" font-weight="800" style="font-family: \'Google Sans Flex\', sans-serif;">'
                f'{pct_str}</text>'
            )

    svg_parts.append(
        f'<text x="{cx}" y="{cy - 1:.1f}" text-anchor="middle" fill="{t["text_main"]}" '
        f'font-size="22" font-weight="800" style="font-family: \'Google Sans Flex\', sans-serif;">'
        f'{html.escape(format_compact_int(total))}</text>'
        f'<text x="{cx}" y="{cy + 16:.1f}" text-anchor="middle" fill="{t["text_muted"]}" '
        f'font-size="11" font-weight="600" style="font-family: \'Google Sans Flex\', sans-serif;">Total</text>'
        f'</svg>'
    )
    return "".join(svg_parts)


def build_event_distribution_horizontal_bar_svg(
    views: int, carts: int, purchases: int, returns: int, t: Dict[str, str]
) -> str:
    """Render a horizontal bar chart of event counts and share across event types."""
    segments = [
        ("Product Views", views, "#6366f1"),
        ("Added to Cart", carts, "#06b6d4"),
        ("Purchases", purchases, "#10b981"),
        ("Returns", returns, "#f43f5e"),
    ]
    total = sum(count for _, count, _ in segments)
    if total <= 0:
        return ""

    max_count = max(count for _, count, _ in segments) or 1
    bar_x = 102.0
    max_bar_w = 242.0
    bar_h = 22.0
    row_ys = [34.0, 82.0, 130.0, 178.0]

    svg_parts: List[str] = [
        '<svg viewBox="0 0 440 228" width="100%" style="display:block;max-height:228px;" '
        'aria-label="Event distribution horizontal bar chart">',
    ]

    # Subtle vertical reference gridlines across the bar track
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        gx = bar_x + frac * max_bar_w
        svg_parts.append(
            f'<line x1="{gx:.1f}" y1="22" x2="{gx:.1f}" y2="208" '
            f'stroke="{t["chart_grid"]}" stroke-width="1" />'
        )

    for (label, count, color), ry in zip(segments, row_ys):
        pct = (count / total) * 100.0
        fill_w = (count / max_count) * max_bar_w
        if count > 0 and fill_w < 4.0:
            fill_w = 4.0

        val_text = f"{format_indian_int(count)} ({pct:.1f}%)"
        cy_text = ry + bar_h / 2.0 + 4.0
        svg_parts.append(
            f'<g><title>{html.escape(label)}: {count} ({pct:.1f}%)</title>'
            f'<text x="{bar_x - 8:.1f}" y="{cy_text:.1f}" text-anchor="end" fill="{t["stage_text"]}" '
            f'font-size="11" font-weight="600" style="font-family: \'Google Sans Flex\', sans-serif;">'
            f'{html.escape(label)}</text>'
            f'<rect x="{bar_x:.1f}" y="{ry:.1f}" width="{max_bar_w:.1f}" height="{bar_h:.1f}" '
            f'rx="2" fill="{t["bar_bg"]}" />'
            f'<rect x="{bar_x:.1f}" y="{ry:.1f}" width="{fill_w:.1f}" height="{bar_h:.1f}" '
            f'rx="2" fill="{color}" />'
            f'<text x="{bar_x + max_bar_w + 8:.1f}" y="{cy_text:.1f}" text-anchor="start" fill="{t["text_main"]}" '
            f'font-size="11" font-weight="700" style="font-family: \'Google Sans Flex\', sans-serif;">'
            f'{html.escape(val_text)}</text>'
            f'</g>'
        )

    svg_parts.append("</svg>")
    return "".join(svg_parts)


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
        self.revenue_history: deque[float] = deque([0.0] * MAX_CHART_POINTS, maxlen=MAX_CHART_POINTS)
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
                self.revenue_history.append(float(data.get("rolling_revenue_60s") or 0.0))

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
                "revenue_history": list(self.revenue_history),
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
        "rose": "#f43f5e",
        "return_bg": "rgba(244, 63, 94, 0.10)",
        "return_border": "rgba(244, 63, 94, 0.28)",
        "return_badge_text": "#fda4af",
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
        "rose": "#e11d48",
        "return_bg": "rgba(225, 29, 72, 0.06)",
        "return_border": "rgba(225, 29, 72, 0.22)",
        "return_badge_text": "#be123c",
    },
}


def inject_custom_css(theme_name: str) -> None:
    t = THEMES[theme_name]
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Google+Sans+Flex:opsz,wght@6..144,1..1000&display=swap');
        html, body, .stApp, [data-testid="stSidebar"] {{
            font-family: 'Google Sans Flex', sans-serif;
            font-optical-sizing: auto;
        }}
        .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp label, .stApp input, .stApp button,
        .stApp span:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded),
        .ps-header, .ps-kpi-card, .ps-panel, .ps-ticker-item, .ps-cat-card, .ps-top-item {{
            font-family: 'Google Sans Flex', sans-serif;
        }}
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
            padding-top: 3.4rem;
            padding-bottom: 1.25rem;
            max-width: 1560px;
        }}
        [data-testid="stHorizontalBlock"] {{
            gap: 0.65rem;
        }}
        [data-testid="stVerticalBlock"] {{
            gap: 0.65rem;
        }}
        .ps-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 6px 0 12px 0;
            border-bottom: 1px solid {t["border"]};
            margin-bottom: 10px;
            flex-wrap: wrap;
            gap: 10px;
        }}
        .ps-brand {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        .ps-icon {{
            width: 38px;
            height: 38px;
            border-radius: 2px;
            background: linear-gradient(135deg, #4f46e5, #06b6d4);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 18px;
            color: #ffffff;
            border: 1px solid rgba(255, 255, 255, 0.16);
        }}
        .ps-title {{
            font-size: 20px;
            font-weight: 800;
            letter-spacing: -0.4px;
            color: {t["text_main"]};
            margin: 0;
        }}
        .ps-title span {{ color: #06b6d4; }}
        .ps-subtitle {{
            font-size: 12px;
            color: {t["text_muted"]};
            margin: 0;
        }}
        .ps-badges {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .ps-engine-badge {{
            background: {t["badge_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 2px;
            padding: 6px 10px;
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
            padding: 6px 11px;
            border-radius: 2px;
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
            border-radius: 2px;
            padding: 13px 14px;
            height: 118px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }}
        .ps-kpi-title {{
            font-size: 11.5px;
            font-weight: 700;
            color: {t["text_muted"]};
            text-transform: uppercase;
            letter-spacing: 0.45px;
            margin-bottom: 4px;
        }}
        .ps-kpi-val {{
            font-size: 25px;
            font-weight: 800;
            color: {t["text_main"]};
            line-height: 1.15;
            margin-bottom: 4px;
        }}
        .ps-kpi-sub {{
            font-size: 11.5px;
            color: {t["text_muted"]};
        }}
        .ps-kpi-sub strong {{ color: {t["emerald"]}; }}
        .ps-kpi-donut-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
        }}
        .ps-kpi-donut-info {{
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 6px;
        }}
        .ps-panel {{
            background: {t["panel_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 2px;
            padding: 12px 14px;
            margin-bottom: 0;
        }}
        .ps-grid-2 {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.65rem;
            align-items: stretch;
        }}
        .ps-grid-2 > .ps-panel {{
            display: flex;
            flex-direction: column;
            height: 100%;
        }}
        .ps-panel-title {{
            font-size: 14px;
            font-weight: 700;
            color: {t["text_main"]};
            margin-bottom: 2px;
        }}
        .ps-panel-sub {{
            font-size: 11.5px;
            color: {t["text_muted"]};
            margin-bottom: 8px;
        }}
        .ps-ticker-scroll {{
            height: 734px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 6px;
            padding-right: 2px;
        }}
        .ps-ticker-item {{
            background: {t["ticker_bg"]};
            border: 1px solid {t["border"]};
            border-left: 3px solid {t["emerald"]};
            border-radius: 2px;
            padding: 8px 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }}
        .ps-ticker-prod {{
            font-size: 12.5px;
            font-weight: 600;
            color: {t["text_main"]};
        }}
        .ps-ticker-meta {{
            font-size: 11px;
            color: {t["text_muted"]};
        }}
        .ps-ticker-price {{
            font-size: 13px;
            font-weight: 700;
            color: {t["emerald"]};
            white-space: nowrap;
        }}
        .ps-ticker-item.return {{
            background: {t["return_bg"]};
            border-color: {t["return_border"]};
            border-left: 3px solid {t["rose"]};
        }}
        .ps-ticker-price.return {{
            color: {t["rose"]};
        }}
        .ps-return-badge {{
            display: inline-block;
            margin-right: 5px;
            padding: 1px 4px;
            border-radius: 2px;
            font-size: 9px;
            font-weight: 700;
            letter-spacing: 0.4px;
            color: {t["return_badge_text"]};
            background: rgba(244, 63, 94, 0.18);
            border: 1px solid {t["return_border"]};
        }}
        .ps-device-row {{
            display: flex;
            gap: 6px;
            flex-wrap: wrap;
            margin-top: 10px;
            padding-top: 8px;
            border-top: 1px solid {t["border"]};
        }}
        .ps-device-badge {{
            background: {t["badge_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 2px;
            padding: 3px 8px;
            font-size: 11px;
            color: {t["stage_text"]};
        }}
        .ps-cat-grid {{
            flex: 1;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 6px;
        }}
        .ps-cat-card {{
            flex: 1;
            background: {t["ticker_bg"]};
            border: 1px solid {t["border"]};
            border-left: 3px solid #6366f1;
            border-radius: 2px;
            padding: 7px 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }}
        .ps-cat-name {{
            font-size: 12px;
            font-weight: 600;
            color: {t["text_main"]};
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .ps-cat-meta {{
            font-size: 10.5px;
            color: {t["text_muted"]};
        }}
        .ps-cat-rev {{
            font-size: 12.5px;
            font-weight: 700;
            color: {t["emerald"]};
            white-space: nowrap;
        }}
        .ps-cat-rev.neg {{
            color: {t["rose"]};
        }}
        .ps-top-list {{
            flex: 1;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            gap: 6px;
        }}
        .ps-top-item {{
            flex: 1;
            background: {t["ticker_bg"]};
            border: 1px solid {t["border"]};
            border-radius: 2px;
            padding: 7px 10px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }}
        .ps-top-left {{
            display: flex;
            align-items: center;
            gap: 8px;
            min-width: 0;
        }}
        .ps-top-rank {{
            font-size: 11px;
            font-weight: 800;
            color: #6366f1;
            background: rgba(99, 102, 241, 0.14);
            border: 1px solid rgba(99, 102, 241, 0.30);
            border-radius: 2px;
            padding: 2px 6px;
            flex-shrink: 0;
        }}
        .ps-top-name {{
            font-size: 12px;
            font-weight: 600;
            color: {t["text_main"]};
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .ps-top-meta {{
            font-size: 10.5px;
            color: {t["text_muted"]};
        }}
        .ps-top-rev {{
            font-size: 12.5px;
            font-weight: 700;
            color: {t["emerald"]};
            white-space: nowrap;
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
    returns = int(data.get("returns_count") or 0)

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
        pie_r = 20
        pie_circ = 2.0 * math.pi * pie_r
        pct_clamped = max(0.0, min(conv_rate, 100.0))
        pie_fill = (pct_clamped / 100.0) * pie_circ
        pie_bg = "rgba(148, 163, 184, 0.24)" if theme_name == "Dark" else "rgba(15, 23, 42, 0.14)"
        halo_color = "#0f172a" if theme_name == "Dark" else "#ffffff"
        st.markdown(
            f'<div class="ps-kpi-card">'
            f'<div class="ps-kpi-donut-row">'
            f'<div class="ps-kpi-donut-info">'
            f'<div class="ps-kpi-title">🎯 Purchase-to-View</div>'
            f'<div class="ps-kpi-sub">{format_indian_int(purchases)} orders / {format_indian_int(views)} views</div>'
            f'</div>'
            f'<svg width="84" height="84" viewBox="0 0 84 84" aria-label="Purchase to view ratio pie chart">'
            f'<circle cx="42" cy="42" r="40" fill="{pie_bg}" />'
            f'<circle cx="42" cy="42" r="{pie_r}" fill="none" stroke="#6366f1" stroke-width="40" '
            f'stroke-dasharray="{pie_fill:.2f} {pie_circ:.2f}" stroke-linecap="butt" '
            f'transform="rotate(-90 42 42)" />'
            f'<text x="42" y="46" text-anchor="middle" fill="{t["text_main"]}" '
            f'stroke="{halo_color}" stroke-width="4" stroke-linejoin="round" '
            f'style="paint-order: stroke; font-family: \'Google Sans Flex\', sans-serif;" '
            f'font-size="12.5" font-weight="800">{conv_rate:.2f}%</text>'
            f'</svg>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

    # Main Visualizations (Left charts + Right stream, category revenue cards & top selling products)
    left_col, right_col = st.columns([1.85, 1.0])

    with left_col:
        # Top Charts Row: Velocity Line Chart + Live Earning Revenue Chart beside it
        vel_col, rev_col = st.columns(2)
        with vel_col:
            st.markdown(
                """
                <div class="ps-panel">
                    <div class="ps-panel-title">Real-Time Event Ingestion Velocity</div>
                    <div class="ps-panel-sub">Rolling 60s throughput (EPS • LIVE FEED)</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            eps_series = state["eps_history"]
            vel_points = [{"t": idx + 1, "EPS": val} for idx, val in enumerate(eps_series)]
            st.vega_lite_chart(
                {
                    "height": 205,
                    "background": "transparent",
                    "config": {
                        "font": "Google Sans Flex",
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
                                {"offset": 0, "color": "rgba(99,102,241,0.03)"},
                                {"offset": 1, "color": "rgba(99,102,241,0.30)"},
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

        with rev_col:
            st.markdown(
                """
                <div class="ps-panel">
                    <div class="ps-panel-title">Live Earning Revenue (60s)</div>
                    <div class="ps-panel-sub">Rolling 60s net earnings stream (INR)</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            rev_series = state["revenue_history"]
            rev_points = [{"t": idx + 1, "Revenue": val} for idx, val in enumerate(rev_series)]
            min_rev = min(rev_series) if rev_series else 0.0
            rev_domain_min = min(0.0, min_rev)
            st.vega_lite_chart(
                {
                    "height": 205,
                    "background": "transparent",
                    "config": {
                        "font": "Google Sans Flex",
                        "view": {"stroke": "transparent"},
                        "axis": {
                            "gridColor": t["chart_grid"],
                            "domainColor": t["chart_domain"],
                            "labelColor": t["chart_label"],
                            "titleColor": t["chart_label"],
                        },
                    },
                    "data": {"values": rev_points},
                    "mark": {
                        "type": "area",
                        "line": {"color": t["emerald"], "width": 2.5},
                        "color": {
                            "x1": 1,
                            "y1": 1,
                            "x2": 1,
                            "y2": 0,
                            "gradient": "linear",
                            "stops": [
                                {"offset": 0, "color": "rgba(16,185,129,0.03)"},
                                {"offset": 1, "color": "rgba(16,185,129,0.30)"},
                            ],
                        },
                        "interpolate": "monotone",
                    },
                    "encoding": {
                        "x": {"field": "t", "type": "quantitative", "axis": None},
                        "y": {
                            "field": "Revenue",
                            "type": "quantitative",
                            "scale": {"domainMin": rev_domain_min},
                            "title": "Revenue (INR)",
                        },
                        "tooltip": [{"field": "Revenue", "type": "quantitative", "format": ",.2f"}],
                    },
                },
                use_container_width=True,
            )

        # Bottom Left Row: Event Distribution (Horizontal Bar Chart) + Category Share (Donut Callout Chart)
        hbar_svg = build_event_distribution_horizontal_bar_svg(views, carts, purchases, returns, t)
        if not hbar_svg:
            hbar_svg = (
                f'<div style="height:228px;display:flex;align-items:center;justify-content:center;'
                f'color:{t["text_muted"]};font-size:12px;">Waiting for event activity from generator...</div>'
            )

        cat_counts = data.get("category_counts") or {}
        cat_svg = build_category_share_svg(cat_counts, t, theme_name)
        if not cat_svg:
            cat_svg = (
                f'<div style="height:228px;display:flex;align-items:center;justify-content:center;'
                f'color:{t["text_muted"]};font-size:12px;">Waiting for category events from generator...</div>'
            )

        st.markdown(
            f'<div class="ps-grid-2">'
            f'<div class="ps-panel">'
            f'<div class="ps-panel-title">Event Distribution</div>'
            f'<div class="ps-panel-sub">Simulated activity share across event types</div>'
            f'{hbar_svg}'
            f'</div>'
            f'<div class="ps-panel">'
            f'<div class="ps-panel-title">Category Share</div>'
            f'<div class="ps-panel-sub">Event distribution across catalogues</div>'
            f'{cat_svg}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Bottom Left Row 2: Revenue By Product Category + Top Selling Products in a flush packed grid
        cat_rev = data.get("category_revenue") or {}
        total_cat_events = sum(int(v or 0) for v in cat_counts.values()) or 1
        if cat_rev:
            cat_colors = ["#6366f1", "#06b6d4", "#10b981", "#f59e0b", "#ec4899"]
            cat_cards = []
            sorted_cats = sorted(cat_rev.items(), key=lambda kv: float(kv[1] or 0.0), reverse=True)
            for idx, (cat_name, rev_val) in enumerate(sorted_cats):
                rev_num = float(rev_val or 0.0)
                accent = cat_colors[idx % len(cat_colors)]
                neg_cls = " neg" if rev_num < 0 else ""
                ev_cnt = int(cat_counts.get(cat_name) or 0)
                ev_pct = (ev_cnt / total_cat_events) * 100.0
                cat_cards.append(
                    f'<div class="ps-cat-card" style="border-left-color:{accent};">'
                    f'<div style="min-width:0;">'
                    f'<div class="ps-cat-name">{html.escape(str(cat_name))}</div>'
                    f'<div class="ps-cat-meta">{format_indian_int(ev_cnt)} events • {ev_pct:.1f}%</div>'
                    f'</div>'
                    f'<div class="ps-cat-rev{neg_cls}">{html.escape(format_inr(rev_num))}</div>'
                    f'</div>'
                )
            cat_rev_body = f'<div class="ps-cat-grid">{"".join(cat_cards)}</div>'
        else:
            cat_rev_body = (
                f'<div style="flex:1;display:flex;align-items:center;justify-content:center;'
                f'color:{t["text_muted"]};font-size:12px;">Waiting for category revenue...</div>'
            )

        top_products = data.get("top_products") or []
        if top_products:
            top_rows = []
            for rank, prod_item in enumerate(top_products, start=1):
                p_name = html.escape(str(prod_item.get("product_name") or "Unknown"))
                p_cat = html.escape(str(prod_item.get("category") or ""))
                p_units = int(prod_item.get("units_sold") or 0)
                p_rev = float(prod_item.get("revenue") or 0.0)
                top_rows.append(
                    f'<div class="ps-top-item">'
                    f'<div class="ps-top-left">'
                    f'<span class="ps-top-rank">#{rank}</span>'
                    f'<div style="min-width:0;">'
                    f'<div class="ps-top-name">{p_name}</div>'
                    f'<div class="ps-top-meta">{p_cat} • {format_indian_int(p_units)} sold</div>'
                    f'</div></div>'
                    f'<div class="ps-top-rev">{html.escape(format_inr(p_rev))}</div>'
                    f'</div>'
                )
            top_body = f'<div class="ps-top-list">{"".join(top_rows)}</div>'
        else:
            top_body = (
                f'<div style="flex:1;display:flex;align-items:center;justify-content:center;'
                f'color:{t["text_muted"]};font-size:12px;">Waiting for product sales...</div>'
            )

        st.markdown(
            f'<div class="ps-grid-2">'
            f'<div class="ps-panel">'
            f'<div class="ps-panel-title">Revenue By Product Category</div>'
            f'<div class="ps-panel-sub">Net lifetime revenue per category</div>'
            f'{cat_rev_body}'
            f'</div>'
            f'<div class="ps-panel">'
            f'<div class="ps-panel-title">Top Selling Products</div>'
            f'<div class="ps-panel-sub">Highest net revenue products</div>'
            f'{top_body}'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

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
                raw_amount = float(item.get("amount") or 0.0)
                is_return = item.get("event_type") == "return" or raw_amount < 0
                prod = html.escape(str(item.get("product_name") or "Unknown product"))
                city = html.escape(str(item.get("city") or ""))
                country = html.escape(str(item.get("country") or ""))
                device = html.escape(str(item.get("device") or ""))
                t_str = html.escape(format_local_time(item.get("timestamp")))
                display_amount = -abs(raw_amount) if is_return else raw_amount
                amount_str = html.escape(format_inr(display_amount))
                item_cls = "ps-ticker-item return" if is_return else "ps-ticker-item"
                price_cls = "ps-ticker-price return" if is_return else "ps-ticker-price"
                badge_html = '<span class="ps-return-badge">RETURN</span>' if is_return else ""
                cards_html.append(
                    f'<div class="{item_cls}">'
                    f'<div><div class="ps-ticker-prod">{prod}</div>'
                    f'<div class="ps-ticker-meta">{badge_html}{city}, {country} • {device} • {t_str}</div></div>'
                    f'<div class="{price_cls}">{amount_str}</div>'
                    f'</div>'
                )
            ticker_body = f'<div class="ps-ticker-scroll">{"".join(cards_html)}</div>'
        else:
            ticker_body = (
                f'<div style="height:734px;display:flex;align-items:center;justify-content:center;text-align:center;color:{t["text_muted"]};font-size:13px;">'
                "Waiting for simulated orders from generator..."
                "</div>"
            )

        st.markdown(
            f"""
            <div class="ps-panel">
                <div class="ps-panel-title">🟢 Live Purchase Stream</div>
                <div class="ps-panel-sub">Instant orders &amp; returns pushed live (latest 25)</div>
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
