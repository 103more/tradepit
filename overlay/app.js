/**
 * TradePit sector heatmap OBS overlay (H7 layout, H8 live polling, H9 demo posts).
 * Polls GET /v1/settlement/snapshot on an interval (WebSocket is backlog H17).
 * Restricted license mode (H15): the API snapshot is operator-only own P&L.
 * Demo posts use POST /v1/settlement/commands/parse when ?demo=1 is set.
 */
(function () {
  "use strict";

  const LAYOUT = { width: 1460, height: 898 };
  const DEFAULT_POLL_SEC = 3;
  const MIN_POLL_SEC = 1;
  const MAX_POLL_SEC = 120;
  const COLOR_POS = { r: 238, g: 16, b: 16 };
  const COLOR_NEG = { r: 48, g: 160, b: 48 };
  const COLOR_NEUTRAL = { r: 120, g: 120, b: 120 };
  const SNAPSHOT_URL = "/v1/settlement/snapshot";
  const PARSE_URL = "/v1/settlement/commands/parse";
  const LICENSE_URL = "/v1/license";

  /** Placeholder snapshot for file:// preview and API-offline layout checks. */
  const DEMO_SNAPSHOT = {
    grand_total_pnl: 1800,
    grand_trade_count: 4,
    groups: [
      { group: "景気敏感・外需", total_pnl: 1500, trade_count: 2 },
      { group: "金融・金利敏感", total_pnl: -200, trade_count: 1 },
      { group: "内需・ディフェンシブ", total_pnl: 500, trade_count: 1 },
    ],
    sectors: [
      {
        group: "景気敏感・外需",
        sector: "輸送用機器",
        total_pnl: 1500,
        trade_count: 2,
      },
      {
        group: "金融・金利敏感",
        sector: "銀行業",
        total_pnl: -200,
        trade_count: 1,
      },
      {
        group: "内需・ディフェンシブ",
        sector: "小売業",
        total_pnl: 500,
        trade_count: 1,
      },
    ],
    symbols: [
      {
        code: "7203",
        name: "トヨタ自動車",
        sector: "輸送用機器",
        group: "景気敏感・外需",
        total_pnl: 1500,
        trade_count: 2,
      },
      {
        code: "8306",
        name: "三菱UFJ",
        sector: "銀行業",
        group: "金融・金利敏感",
        total_pnl: -200,
        trade_count: 1,
      },
      {
        code: "9983",
        name: "ファストリ",
        sector: "小売業",
        group: "内需・ディフェンシブ",
        total_pnl: 500,
        trade_count: 1,
      },
    ],
    recent_ticker: [
      {
        command_id: "d1",
        timestamp: "2025-01-01T09:00:00Z",
        author: "alice",
        action: "buy",
        symbol: "7203",
        name: "トヨタ自動車",
        pnl: 1000,
      },
      {
        command_id: "d2",
        timestamp: "2025-01-01T09:01:00Z",
        author: "bob",
        action: "sell",
        symbol: "8306",
        name: "三菱UFJ",
        pnl: -200,
      },
      {
        command_id: "d3",
        timestamp: "2025-01-01T09:02:00Z",
        author: "alice",
        action: "buy",
        symbol: "7203",
        name: "トヨタ自動車",
        pnl: 500,
      },
      {
        command_id: "d4",
        timestamp: "2025-01-01T09:03:00Z",
        author: "carol",
        action: "buy",
        symbol: "9983",
        name: "ファストリ",
        pnl: 500,
      },
    ],
  };

  const svg = document.getElementById("treemap-svg");
  const grandTotalEl = document.getElementById("grand-total");
  const tradeCountEl = document.getElementById("trade-count");
  const groupRanksEl = document.getElementById("group-ranks");
  const sectorRanksEl = document.getElementById("sector-ranks");
  const symbolRanksEl = document.getElementById("symbol-ranks");
  const tickerTrackEl = document.getElementById("ticker-track");

  function formatPnl(value) {
    const sign = value > 0 ? "+" : "";
    return `${sign}${value.toLocaleString("ja-JP")}`;
  }

  function pnlClass(value) {
    if (value > 0) return "positive";
    if (value < 0) return "negative";
    return "zero";
  }

  function maxAbsPnl(snapshot) {
    let max = 0;
    for (const row of snapshot.symbols || []) {
      max = Math.max(max, Math.abs(row.total_pnl));
    }
    for (const row of snapshot.sectors || []) {
      max = Math.max(max, Math.abs(row.total_pnl));
    }
    for (const row of snapshot.groups || []) {
      max = Math.max(max, Math.abs(row.total_pnl));
    }
    return max || 1;
  }

  function mixChannel(a, b, t) {
    return Math.round(a + (b - a) * t);
  }

  function pnlFill(pnl, scale) {
    const t = Math.min(1, Math.abs(pnl) / scale);
    if (pnl > 0) {
      const r = mixChannel(COLOR_NEUTRAL.r, COLOR_POS.r, t);
      const g = mixChannel(COLOR_NEUTRAL.g, COLOR_POS.g, t);
      const b = mixChannel(COLOR_NEUTRAL.b, COLOR_POS.b, t);
      return `rgb(${r},${g},${b})`;
    }
    if (pnl < 0) {
      const r = mixChannel(COLOR_NEUTRAL.r, COLOR_NEG.r, t);
      const g = mixChannel(COLOR_NEUTRAL.g, COLOR_NEG.g, t);
      const b = mixChannel(COLOR_NEUTRAL.b, COLOR_NEG.b, t);
      return `rgb(${r},${g},${b})`;
    }
    return `rgb(${COLOR_NEUTRAL.r},${COLOR_NEUTRAL.g},${COLOR_NEUTRAL.b})`;
  }

  function buildHierarchy(snapshot) {
    const symbolsByKey = new Map();
    for (const sym of snapshot.symbols || []) {
      const key = `${sym.group}\0${sym.sector}`;
      if (!symbolsByKey.has(key)) symbolsByKey.set(key, []);
      symbolsByKey.get(key).push({
        name: `${sym.code} ${sym.name}`,
        value: Math.max(1, sym.trade_count),
        pnl: sym.total_pnl,
        depth: 2,
      });
    }

    const sectorsByGroup = new Map();
    for (const sec of snapshot.sectors || []) {
      if (!sectorsByGroup.has(sec.group)) sectorsByGroup.set(sec.group, []);
      const key = `${sec.group}\0${sec.sector}`;
      const children = symbolsByKey.get(key) || [];
      sectorsByGroup.get(sec.group).push({
        name: sec.sector,
        value: Math.max(1, sec.trade_count),
        pnl: sec.total_pnl,
        depth: 1,
        children,
      });
    }

    const roots = [];
    for (const grp of snapshot.groups || []) {
      roots.push({
        name: grp.group,
        value: Math.max(1, grp.trade_count),
        pnl: grp.total_pnl,
        depth: 0,
        children: sectorsByGroup.get(grp.group) || [],
      });
    }
    return roots;
  }

  function sumValues(nodes) {
    let total = 0;
    for (const node of nodes) total += node.value;
    return total;
  }

  function worstAspectRatio(row, length, side) {
    if (!row.length) return Infinity;
    const sum = sumValues(row);
    const maxVal = Math.max(...row.map((n) => n.value));
    const minVal = Math.min(...row.map((n) => n.value));
    const sideSquared = side * side;
    const sumSquared = sum * sum;
    return Math.max(
      (sideSquared * maxVal) / sumSquared,
      sumSquared / (sideSquared * minVal)
    );
  }

  function layoutRow(row, rect, horizontal) {
    const sum = sumValues(row);
    if (sum <= 0) return;
    if (horizontal) {
      const rowHeight = (rect.h * sum) / rect.total;
      let offset = rect.y;
      for (const node of row) {
        const w = (rect.w * node.value) / sum;
        node.x = rect.x;
        node.y = offset;
        node.w = rect.w;
        node.h = rowHeight;
        offset += rowHeight;
      }
      rect.y += rowHeight;
      rect.h -= rowHeight;
    } else {
      const rowWidth = (rect.w * sum) / rect.total;
      let offset = rect.x;
      for (const node of row) {
        const h = (rect.h * node.value) / sum;
        node.x = offset;
        node.y = rect.y;
        node.w = rowWidth;
        node.h = h;
        offset += rowWidth;
      }
      rect.x += rowWidth;
      rect.w -= rowWidth;
    }
    rect.total -= sum;
  }

  function squarify(nodes, rect) {
    const queue = nodes.slice().sort((a, b) => b.value - a.value);
    let row = [];
    while (queue.length) {
      const node = queue[0];
      const trial = row.concat(node);
      const horizontal = rect.w >= rect.h;
      const side = horizontal ? rect.h : rect.w;
      if (
        !row.length ||
        worstAspectRatio(trial, side, side) <= worstAspectRatio(row, side, side)
      ) {
        row = trial;
        queue.shift();
      } else {
        layoutRow(row, rect, horizontal);
        row = [];
      }
    }
    if (row.length) {
      const horizontal = rect.w >= rect.h;
      layoutRow(row, rect, horizontal);
    }
  }

  function layoutNode(node, x, y, w, h, colorScale) {
    node.x = x;
    node.y = y;
    node.w = w;
    node.h = h;

    const children = (node.children || []).filter((c) => c.value > 0);
    if (!children.length) return;

    const rect = { x, y, w, h, total: sumValues(children) };
    squarify(children, rect);
    for (const child of children) {
      if (child.children && child.children.length) {
        layoutNode(child, child.x, child.y, child.w, child.h, colorScale);
      }
    }
  }

  function flattenLayout(nodes, out) {
    for (const node of nodes) {
      if (node.x != null) out.push(node);
      if (node.children) flattenLayout(node.children, out);
    }
  }

  function renderTreemap(snapshot, colorScale) {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    const roots = buildHierarchy(snapshot);
    if (!roots.length) {
      const hint = document.createElementNS("http://www.w3.org/2000/svg", "text");
      hint.setAttribute("x", "40");
      hint.setAttribute("y", "60");
      hint.setAttribute("fill", "rgba(255,255,255,0.45)");
      hint.setAttribute("font-size", "24");
      hint.textContent = "決済データがありません";
      svg.appendChild(hint);
      return;
    }

    const forest = {
      name: "root",
      value: sumValues(roots),
      children: roots,
    };
    layoutNode(forest, 0, 0, LAYOUT.width, LAYOUT.height, colorScale);

    const laid = [];
    flattenLayout(roots, laid);

    const ns = "http://www.w3.org/2000/svg";
    for (const cell of laid) {
      const area = cell.w * cell.h;
      if (area < 20) continue;
      const rect = document.createElementNS(ns, "rect");
      rect.setAttribute("x", String(cell.x));
      rect.setAttribute("y", String(cell.y));
      rect.setAttribute("width", String(Math.max(0, cell.w)));
      rect.setAttribute("height", String(Math.max(0, cell.h)));
      rect.setAttribute("fill", pnlFill(cell.pnl || 0, colorScale));
      rect.setAttribute("class", "treemap-cell");
      svg.appendChild(rect);

      if (area < 2200) continue;
      const label = document.createElementNS(ns, "text");
      label.setAttribute("x", String(cell.x + 4));
      label.setAttribute("y", String(cell.y + 14));
      label.setAttribute("class", "treemap-label" + (area < 6000 ? " small" : ""));
      label.textContent = cell.name;
      svg.appendChild(label);

      if (area >= 4500 && cell.pnl != null) {
        const sub = document.createElementNS(ns, "text");
        sub.setAttribute("x", String(cell.x + 4));
        sub.setAttribute("y", String(cell.y + 28));
        sub.setAttribute("class", "treemap-label small");
        sub.textContent = formatPnl(cell.pnl);
        svg.appendChild(sub);
      }
    }
  }

  function renderRankList(el, rows, labelKey) {
    el.innerHTML = "";
    for (const row of rows) {
      const li = document.createElement("li");
      const name = document.createElement("span");
      name.className = "name";
      name.textContent = row[labelKey];
      const pnl = document.createElement("span");
      pnl.className = `pnl ${pnlClass(row.total_pnl)}`;
      pnl.textContent = formatPnl(row.total_pnl);
      li.append(name, pnl);
      el.appendChild(li);
    }
  }

  function topRows(rows, limit) {
    return rows
      .slice()
      .sort((a, b) => Math.abs(b.total_pnl) - Math.abs(a.total_pnl))
      .slice(0, limit);
  }

  function renderSidebar(snapshot) {
    const total = snapshot.grand_total_pnl || 0;
    grandTotalEl.textContent = formatPnl(total);
    grandTotalEl.className = pnlClass(total);
    tradeCountEl.textContent = `${snapshot.grand_trade_count || 0} 件`;

    renderRankList(groupRanksEl, topRows(snapshot.groups || [], 5), "group");
    renderRankList(sectorRanksEl, topRows(snapshot.sectors || [], 8), "sector");
    renderRankList(symbolRanksEl, topRows(snapshot.symbols || [], 8), "name");
  }

  function actionLabel(action) {
    if (action === "buy") return "買";
    if (action === "sell") return "売";
    return action;
  }

  function renderTicker(snapshot) {
    tickerTrackEl.replaceChildren();
    const items = snapshot.recent_ticker || [];
    if (!items.length) {
      tickerTrackEl.classList.add("paused");
      const empty = document.createElement("span");
      empty.className = "empty-hint";
      empty.textContent = "直近の決済ログはまだありません";
      tickerTrackEl.appendChild(empty);
      return;
    }
    tickerTrackEl.classList.remove("paused");
    const doubled = items.concat(items);
    for (const row of doubled) {
      const span = document.createElement("span");
      span.className = "ticker-item";
      const actionEl = document.createElement("span");
      if (row.action === "buy") actionEl.className = "action-buy";
      if (row.action === "sell") actionEl.className = "action-sell";
      actionEl.textContent = actionLabel(row.action);
      const authorEl = document.createElement("span");
      authorEl.textContent = `@${row.author || ""}`;
      const symbolEl = document.createElement("span");
      symbolEl.textContent = `${row.symbol || ""} ${row.name || ""}`.trim();
      const pnlEl = document.createElement("span");
      pnlEl.className = `pnl ${pnlClass(row.pnl)}`;
      pnlEl.textContent = formatPnl(row.pnl);
      span.append(actionEl, authorEl, symbolEl, pnlEl);
      tickerTrackEl.appendChild(span);
    }
  }

  function renderSnapshot(snapshot) {
    const scale = maxAbsPnl(snapshot);
    renderTreemap(snapshot, scale);
    renderSidebar(snapshot);
    renderTicker(snapshot);
  }

  function parsePollIntervalMs() {
    const params = new URLSearchParams(window.location.search);
    const raw = params.get("poll_sec");
    if (raw == null || raw === "") {
      return DEFAULT_POLL_SEC * 1000;
    }
    const sec = Number(raw);
    if (!Number.isFinite(sec)) {
      return DEFAULT_POLL_SEC * 1000;
    }
    const clamped = Math.min(MAX_POLL_SEC, Math.max(MIN_POLL_SEC, sec));
    return clamped * 1000;
  }

  /** @type {object | null} */
  let lastGoodSnapshot = null;

  async function fetchSnapshot({ allowDemoFallback }) {
    try {
      const response = await fetch(SNAPSHOT_URL, { cache: "no-store" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const body = await response.json();
      if (!body || !body.snapshot) throw new Error("missing snapshot");
      lastGoodSnapshot = body.snapshot;
      renderSnapshot(body.snapshot);
    } catch (_err) {
      if (allowDemoFallback && lastGoodSnapshot == null) {
        renderSnapshot(DEMO_SNAPSHOT);
      }
    }
  }

  function startLiveUpdates() {
    void fetchSnapshot({ allowDemoFallback: true });
    const intervalMs = parsePollIntervalMs();
    window.setInterval(
      () => void fetchSnapshot({ allowDemoFallback: false }),
      intervalMs
    );
  }

  function isDemoMode() {
    const params = new URLSearchParams(window.location.search);
    const raw = (params.get("demo") || "").trim().toLowerCase();
    return raw === "1" || raw === "true" || raw === "yes";
  }

  function setDemoStatus(el, message, kind) {
    el.textContent = message;
    el.className = "demo-status" + (kind ? ` ${kind}` : "");
  }

  async function refreshLicenseHint(statusEl) {
    try {
      const response = await fetch(LICENSE_URL, { cache: "no-store" });
      if (!response.ok) return;
      const body = await response.json();
      if (body && body.trade_share_allowed) {
        setDemoStatus(statusEl, "ライセンス有効: 共有テスト投稿ができます", "ok");
      } else {
        const reason = body && body.reason ? String(body.reason) : "restricted";
        setDemoStatus(
          statusEl,
          `制限モード (${reason}): 共有投稿は拒否。本人 author のみ可`,
          "error"
        );
      }
    } catch (_err) {
      setDemoStatus(statusEl, "ライセンス状態を取得できません", "error");
    }
  }

  async function postDemoSettlement(text, author, statusEl) {
    const trimmedAuthor = author.trim();
    const trimmedText = text.trim();
    if (!trimmedAuthor || !trimmedText) {
      setDemoStatus(statusEl, "投稿者とコマンドを入力してください", "error");
      return;
    }
    try {
      const response = await fetch(PARSE_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: trimmedText, author: trimmedAuthor }),
      });
      const body = await response.json();
      if (!response.ok) {
        const error = body && body.error ? String(body.error) : `HTTP ${response.status}`;
        const detail = body && body.detail ? `: ${body.detail}` : "";
        setDemoStatus(statusEl, `${error}${detail}`, "error");
        return;
      }
      if (body && body.snapshot) {
        lastGoodSnapshot = body.snapshot;
        renderSnapshot(body.snapshot);
      } else {
        await fetchSnapshot({ allowDemoFallback: false });
      }
      setDemoStatus(statusEl, `投稿しました: ${trimmedText}`, "ok");
    } catch (_err) {
      setDemoStatus(statusEl, "投稿に失敗しました", "error");
    }
  }

  function setupDemoPanel() {
    if (!isDemoMode()) return;
    const panel = document.getElementById("demo-panel");
    const authorEl = document.getElementById("demo-author");
    const textEl = document.getElementById("demo-text");
    const submitEl = document.getElementById("demo-submit");
    const statusEl = document.getElementById("demo-status");
    if (!panel || !authorEl || !textEl || !submitEl || !statusEl) return;
    panel.hidden = false;
    void refreshLicenseHint(statusEl);

    submitEl.addEventListener("click", () => {
      void postDemoSettlement(textEl.value, authorEl.value, statusEl);
    });
    textEl.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        void postDemoSettlement(textEl.value, authorEl.value, statusEl);
      }
    });
    for (const button of panel.querySelectorAll("[data-demo-text]")) {
      button.addEventListener("click", () => {
        const preset = button.getAttribute("data-demo-text") || "";
        textEl.value = preset;
        void postDemoSettlement(preset, authorEl.value, statusEl);
      });
    }
  }

  startLiveUpdates();
  setupDemoPanel();
})();