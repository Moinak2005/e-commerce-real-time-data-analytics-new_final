/**
 * Live Analytics Frontend Client (Option C)
 * Connects over WebSocket to FastAPI backend, streaming metrics and instant orders.
 */

const MAX_CHART_POINTS = 30;

// State
let socket = null;
let reconnectTimer = null;
let velocityChart = null;
let categoryChart = null;
const seenPurchaseIds = new Set();
let lastChartUpdateTime = 0;

// Currency & number formatters
const currencyFormatter = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
});

const numberFormatter = new Intl.NumberFormat('en-US');

// DOM Elements
const connectionPill = document.getElementById('connectionPill');
const statusLabel = document.getElementById('statusLabel');
const kpiRevenue = document.getElementById('kpiRevenue');
const kpiRollingRevenue = document.getElementById('kpiRollingRevenue');
const kpiEps = document.getElementById('kpiEps');
const kpiTotalEvents = document.getElementById('kpiTotalEvents');
const kpiConversionRate = document.getElementById('kpiConversionRate');
const kpiPurchases = document.getElementById('kpiPurchases');
const kpiViews = document.getElementById('kpiViews');

const funnelViewsCount = document.getElementById('funnelViewsCount');
const funnelCartCount = document.getElementById('funnelCartCount');
const funnelPurchasesCount = document.getElementById('funnelPurchasesCount');
const funnelViewsBar = document.getElementById('funnelViewsBar');
const funnelCartBar = document.getElementById('funnelCartBar');
const funnelPurchasesBar = document.getElementById('funnelPurchasesBar');

const tickerList = document.getElementById('tickerList');
const tickerEmpty = document.getElementById('tickerEmpty');
const deviceStats = document.getElementById('deviceStats');

/**
 * Initialize Chart.js instances
 */
function initCharts() {
  const velocityCtx = document.getElementById('velocityChart')?.getContext('2d');
  if (velocityCtx && typeof Chart !== 'undefined') {
    velocityChart = new Chart(velocityCtx, {
      type: 'line',
      data: {
        labels: Array(MAX_CHART_POINTS).fill(''),
        datasets: [
          {
            label: 'Events / Sec (EPS)',
            data: Array(MAX_CHART_POINTS).fill(0),
            borderColor: '#6366f1',
            backgroundColor: 'rgba(99, 102, 241, 0.12)',
            borderWidth: 2.5,
            fill: true,
            tension: 0.4,
            pointRadius: 0,
            pointHoverRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false, // Disabled for ultra-smooth real-time performance
        plugins: {
          legend: { display: false },
          tooltip: {
            mode: 'index',
            intersect: false,
            callbacks: {
              label: (ctx) => ` Throughput: ${ctx.parsed.y} EPS`,
            },
          },
        },
        scales: {
          x: { display: false },
          y: {
            beginAtZero: true,
            suggestedMax: 20,
            grid: { color: 'rgba(255, 255, 255, 0.05)' },
            ticks: {
              color: '#64748b',
              font: { family: 'JetBrains Mono', size: 11 },
            },
          },
        },
      },
    });
  }

  const categoryCtx = document.getElementById('categoryChart')?.getContext('2d');
  if (categoryCtx && typeof Chart !== 'undefined') {
    categoryChart = new Chart(categoryCtx, {
      type: 'doughnut',
      data: {
        labels: ['Electronics', 'Fashion', 'Home & Living', 'Books', 'Beauty'],
        datasets: [
          {
            data: [0, 0, 0, 0, 0],
            backgroundColor: ['#6366f1', '#06b6d4', '#10b981', '#f59e0b', '#ec4899'],
            borderWidth: 0,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        cutout: '72%',
        plugins: {
          legend: {
            position: 'right',
            labels: {
              boxWidth: 10,
              padding: 12,
              color: '#94a3b8',
              font: { size: 11, family: 'Inter' },
            },
          },
        },
      },
    });
  }
}

/**
 * Handle incoming snapshot over WebSocket
 */
function handleMetricsUpdate(data) {
  // 1. KPI Cards
  if (kpiRevenue) kpiRevenue.textContent = currencyFormatter.format(data.total_revenue_lifetime || 0);
  if (kpiRollingRevenue) kpiRollingRevenue.textContent = currencyFormatter.format(data.rolling_revenue_60s || 0);
  if (kpiEps) kpiEps.textContent = (data.events_per_second || 0).toFixed(1);
  if (kpiTotalEvents) kpiTotalEvents.textContent = numberFormatter.format(data.total_events_lifetime || 0);
  if (kpiConversionRate) kpiConversionRate.textContent = `${(data.conversion_rate_percent || 0).toFixed(2)}%`;
  if (kpiPurchases) kpiPurchases.textContent = numberFormatter.format(data.purchases_count || 0);
  if (kpiViews) kpiViews.textContent = numberFormatter.format(data.views_count || 0);

  // 2. Funnel Stages
  const views = data.views_count || 0;
  const carts = data.cart_additions_count || 0;
  const purchases = data.purchases_count || 0;

  if (funnelViewsCount) funnelViewsCount.textContent = numberFormatter.format(views);
  if (funnelCartCount) funnelCartCount.textContent = numberFormatter.format(carts);
  if (funnelPurchasesCount) funnelPurchasesCount.textContent = numberFormatter.format(purchases);

  const cartPct = views > 0 ? Math.min(Math.round((carts / views) * 100), 100) : 0;
  const purchasePct = views > 0 ? Math.min(Math.round((purchases / views) * 100), 100) : 0;

  if (funnelCartBar) funnelCartBar.style.width = `${cartPct}%`;
  if (funnelPurchasesBar) funnelPurchasesBar.style.width = `${purchasePct}%`;

  // 3. Velocity Chart update (throttled to at most once per 900ms)
  const now = Date.now();
  if (velocityChart && (data.trigger === 'periodic_refresh' || now - lastChartUpdateTime >= 900)) {
    lastChartUpdateTime = now;
    const dataArr = velocityChart.data.datasets[0].data;
    dataArr.push(data.events_per_second || 0);
    if (dataArr.length > MAX_CHART_POINTS) {
      dataArr.shift();
    }
    velocityChart.update('none');

    // 4. Category Chart update
    if (categoryChart && data.category_counts) {
      const labels = Object.keys(data.category_counts);
      const values = Object.values(data.category_counts);
      if (labels.length > 0) {
        categoryChart.data.labels = labels;
        categoryChart.data.datasets[0].data = values;
        categoryChart.update('none');
      }
    }
  }

  // 5. Device distribution breakdown
  if (deviceStats && data.device_counts) {
    const totalDevices = Object.values(data.device_counts).reduce((a, b) => a + b, 0) || 1;
    const desktop = Math.round(((data.device_counts.desktop || 0) / totalDevices) * 100);
    const mobile = Math.round(((data.device_counts.mobile || 0) / totalDevices) * 100);
    const tablet = Math.round(((data.device_counts.tablet || 0) / totalDevices) * 100);

    deviceStats.innerHTML = `
      <span class="device-badge">Desktop: ${desktop}%</span>
      <span class="device-badge">Mobile: ${mobile}%</span>
      <span class="device-badge">Tablet: ${tablet}%</span>
    `;
  }

  // 6. Ticker items (rendered safely without infinite loops)
  if (data.recent_purchases && data.recent_purchases.length > 0) {
    if (tickerEmpty) tickerEmpty.style.display = 'none';

    data.recent_purchases.forEach((item) => {
      if (!seenPurchaseIds.has(item.event_id)) {
        seenPurchaseIds.add(item.event_id);
        if (seenPurchaseIds.size > 200) {
          const oldest = seenPurchaseIds.values().next().value;
          seenPurchaseIds.delete(oldest);
        }
        renderTickerItem(item);
      }
    });
  }
}

/**
 * Render individual purchase card in ticker feed (Safe DOM operations)
 */
function renderTickerItem(item) {
  if (!tickerList) return;

  const card = document.createElement('div');
  card.className = 'ticker-item';
  card.id = `ticker-${item.event_id}`;

  const timeStr = new Date(item.timestamp).toLocaleTimeString();

  card.innerHTML = `
    <div>
      <div class="ticker-product" title="${item.product_name}">${item.product_name}</div>
      <div class="ticker-meta">${item.city}, ${item.country} • ${item.device} • ${timeStr}</div>
    </div>
    <div class="ticker-price">${currencyFormatter.format(item.amount)}</div>
  `;

  tickerList.insertBefore(card, tickerList.firstChild);

  // Keep list bounded to 25 items strictly using for-loop (NO while loop)
  const items = tickerList.querySelectorAll('.ticker-item');
  if (items.length > 25) {
    for (let i = 25; i < items.length; i++) {
      items[i].remove();
    }
  }
}

/**
 * WebSocket Connection with auto-reconnect
 */
function connectWebSocket() {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = window.location.host || '127.0.0.1:8000';
  const wsUrl = `${protocol}//${host}/ws/analytics`;

  if (statusLabel) statusLabel.textContent = 'CONNECTING...';
  if (connectionPill) {
    connectionPill.className = 'connection-pill';
  }

  try {
    socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      if (statusLabel) statusLabel.textContent = 'LIVE STREAM';
      if (connectionPill) {
        connectionPill.className = 'connection-pill connected';
      }
      if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
    };

    socket.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        handleMetricsUpdate(payload);
      } catch (err) {
        console.error('Error parsing WebSocket frame:', err);
      }
    };

    socket.onclose = () => {
      if (statusLabel) statusLabel.textContent = 'DISCONNECTED';
      if (connectionPill) {
        connectionPill.className = 'connection-pill disconnected';
      }
      if (!reconnectTimer) {
        reconnectTimer = setTimeout(connectWebSocket, 2000);
      }
    };

    socket.onerror = (err) => {
      console.warn('WebSocket connection error:', err);
      socket.close();
    };
  } catch (err) {
    console.error('Failed to establish WebSocket:', err);
    if (!reconnectTimer) {
      reconnectTimer = setTimeout(connectWebSocket, 2000);
    }
  }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
  initCharts();
  connectWebSocket();
});
