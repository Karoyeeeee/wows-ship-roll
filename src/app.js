(function () {
  "use strict";

  const DATA = JSON.parse(document.getElementById("ship-data").textContent);
  const META = DATA.meta || {};
  const POOLS = {
    direct: Array.isArray(DATA.ships) ? DATA.ships : [],
    cn: Array.isArray(DATA.cnShips) ? DATA.cnShips : [],
  };
  const ALL_SHIPS = POOLS.direct.concat(POOLS.cn);
  const Core = window.RollCore;

  if (!Core) {
    throw new Error("RollCore 没有加载");
  }

  const RARITY_LABELS = Object.assign(
    {
      Common: "普通",
      Uncommon: "特殊",
      Rare: "稀有",
      Epic: "史诗",
      Legendary: "传奇",
    },
    META.rarityLabels || {},
  );
  const RARITY_CLASSES = {
    Common: "rarity-common",
    Uncommon: "rarity-uncommon",
    Rare: "rarity-rare",
    Epic: "rarity-epic",
    Legendary: "rarity-legendary",
  };
  const SKILL_POINT_LIMIT = Number(META.skillPointLimit) || 21;
  const SKILL_TREES = DATA.skillTrees && typeof DATA.skillTrees === "object" ? DATA.skillTrees : {};
  const EQUIPMENT = DATA.equipment && typeof DATA.equipment === "object" ? DATA.equipment : {};
  const UPGRADE_CATALOG = Array.isArray(EQUIPMENT.catalog) ? EQUIPMENT.catalog : [];
  const SHIP_UPGRADES =
    EQUIPMENT.ships && typeof EQUIPMENT.ships === "object" ? EQUIPMENT.ships : {};

  const LEVELS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];
  const ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"];
  const TYPE_INFO = {
    Destroyer: { cn: "驱逐舰", abbr: "DD" },
    Cruiser: { cn: "巡洋舰", abbr: "CA" },
    Battleship: { cn: "战列舰", abbr: "BB" },
    AirCarrier: { cn: "航空母舰", abbr: "CV" },
    Submarine: { cn: "潜艇", abbr: "SS" },
  };
  const TYPE_ORDER = ["Destroyer", "Cruiser", "Battleship", "AirCarrier", "Submarine"].filter(
    (type) => ALL_SHIPS.some((ship) => ship.type === type),
  );
  const CATEGORY_ORDER = Array.isArray(META.categoryOrder) && META.categoryOrder.length
    ? META.categoryOrder.filter((category) => typeof category === "string")
    : ["silver", "gold", "special"];
  const CATEGORY_LABELS = Object.assign(
    {
      silver: "银币船",
      gold: "金币船",
      special: "特种船",
    },
    META.categoryLabels || {},
  );
  const CATEGORY_NOTES = META.categoryNotes || {};
  const NATION_CN = {
    USA: "美国",
    Japan: "日本",
    Germany: "德国",
    United_Kingdom: "英国",
    UK: "英国",
    Russia: "苏联",
    USSR: "苏联",
    France: "法国",
    Italy: "意大利",
    Pan_Asia: "泛亚",
    Pan_America: "泛美",
    Europe: "欧洲",
    Commonwealth: "英联邦",
    Netherlands: "荷兰",
    Spain: "西班牙",
    Argentina: "阿根廷",
    Events: "特殊",
  };

  const STORAGE_KEY = "wows-roll-filters-v1";
  const STREAMER_KEY = "wows-roll-streamer-v1";
  const ACCOUNT_KEY = "wows-roll-account-v1";
  const SERVER_KEY = "wows-roll-server-v1";
  const PORT_CACHE_KEY = "wows-roll-port-cache-v1";
  const PORT_CACHE_LIMIT = 20;
  const REEL_CARD_COUNT = 30;
  const REEL_TARGET_INDEX = 22;
  const REEL_DURATION_MS = 6000;
  const REEL_LANDING_MS = 320;
  const API_CLIENT_TYPE = "DSH;1.0.0";
  const SERVER_LABEL = { asia: "亚服", eu: "欧服", na: "美服", cn: "国服" };
  const DIRECT_SERVERS = ["asia", "eu", "na"];
  const CN_SERVERS = ["cn"];
  const SUPPORTED_SERVERS = [...DIRECT_SERVERS, ...CN_SERVERS];
  const OAUTH_HOST_BY_SERVER = {
    asia: "asia.wargaming.net",
    eu: "eu.wargaming.net",
    na: "na.wargaming.net",
  };
  const ACCOUNT_ID_PATTERN = /^\d{4,}$/;
  const POOL_LABELS = { direct: "直营服", cn: "国服" };
  const POOL_SOURCE_LABELS = { direct: "直营服（亚/欧/美）", cn: "国服" };

  // 当前 Yuyuko 公开接口可用的几个入口。搜索接口用前 5 个，
  // 港口接口再加上 recent 的 8890 端口；全部并发，谁先返回有效结果用谁。
  const API_BASE_URLS = [
    "https://api.wows.shinoaki.com",
    "https://v3-api.wows.shinoaki.com",
    "https://recent.wows.shinoaki.com",
    "https://api.wows.shinoaki.com:8890",
    "https://v3-api.wows.shinoaki.com:8890",
  ];
  const PORT_API_BASE_URLS = [
    ...API_BASE_URLS,
    "https://recent.wows.shinoaki.com:8890",
  ];

  const prefersReducedMotion = Boolean(
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );

  const $ = (id) => document.getElementById(id);
  const els = {
    filters: $("filters"),
    resetBtn: $("resetBtn"),
    levelGrid: $("levelGrid"),
    typeGrid: $("typeGrid"),
    categoryGrid: $("categoryGrid"),
    levelSel: $("levelSel"),
    typeSel: $("typeSel"),
    categorySel: $("categorySel"),
    poolCount: $("poolCount"),
    poolFill: $("poolFill"),
    poolSub: $("poolSub"),
    resultCard: $("resultCard"),
    emptyState: $("emptyState"),
    rollingState: $("rollingState"),
    reelTrack: $("reelTrack"),
    reelViewport: $("reelViewport"),
    reelTitle: $("reelTitle"),
    reelSub: $("reelSub"),
    shipView: $("shipView"),
    buildBoard: $("buildBoard"),
    upgradeSection: $("upgradeSection"),
    upgradeGrid: $("upgradeGrid"),
    upgradeSummary: $("upgradeSummary"),
    skillSection: $("skillSection"),
    skillGrid: $("skillGrid"),
    skillSummary: $("skillSummary"),
    shipImg: $("shipImg"),
    imgFallback: $("imgFallback"),
    tierRoman: $("tierRoman"),
    tierNum: $("tierNum"),
    tierWatermark: $("tierWatermark"),
    shipCn: $("shipCn"),
    shipEn: $("shipEn"),
    shipType: $("shipType"),
    shipNation: $("shipNation"),
    shipLevel: $("shipLevel"),
    shipRarity: $("shipRarity"),
    shipRarityText: $("shipRarityText"),
    shipCategory: $("shipCategory"),
    shipF: $("shipF"),
    shipFText: $("shipFText"),
    shipRadar: $("shipRadar"),
    shipRadarText: $("shipRadarText"),
    streamerMode: $("streamerMode"),
    streamerOptions: $("streamerOptions"),
    streamerUpgrades: $("streamerUpgrades"),
    streamerSkills: $("streamerSkills"),
    drawBtn: $("drawBtn"),
    drawTitle: $("drawTitle"),
    drawSub: $("drawSub"),
    drawNote: $("drawNote"),
    dbBadgeLabel: $("dbBadgeLabel"),
    dbBadgeCount: $("dbBadgeCount"),
    poolSource: $("poolSource"),
    dataDate: $("dataDate"),
    iwarshipVersion: $("iwarshipVersion"),
    liveRegion: $("liveRegion"),
    accountPanel: $("accountPanel"),
    accountForm: $("accountForm"),
    accountServer: $("accountServer"),
    accountName: $("accountName"),
    accountSubmit: $("accountSubmit"),
    accountCache: $("accountCache"),
    accountSync: $("accountSync"),
    accountClear: $("accountClear"),
    accountStatus: $("accountStatus"),
    accountCandidates: $("accountCandidates"),
  };

  let rolling = false;
  let imageSerial = 0;
  let lastPool = [];
  const skillPoolCache = {};
  const supportsInert = "inert" in els.filters;

  function wait(ms) {
    return new Promise((resolve) => window.setTimeout(resolve, ms));
  }

  function rarityKey(rarity) {
    return RARITY_CLASSES[rarity] ? rarity : "Common";
  }

  function rarityLabel(rarity) {
    const key = rarityKey(rarity);
    return RARITY_LABELS[key] || key;
  }

  function rarityClass(rarity) {
    return RARITY_CLASSES[rarityKey(rarity)];
  }

  function categoryLabel(category) {
    return CATEGORY_LABELS[category] || category || "未分类";
  }

  function applyShipCategory(ship) {
    if (!els.shipCategory) return;
    const category = ship && ship.category;
    const known = Boolean(category && CATEGORY_LABELS[category]);
    els.shipCategory.className = `meta-chip category${
      known ? ` category-${category}` : ""
    }`;
    els.shipCategory.textContent = known ? categoryLabel(category) : "未分类";
    els.shipCategory.title = known
      ? CATEGORY_NOTES[category] || categoryLabel(category)
      : "舰船类型数据缺失";
  }

  function clearShipCategory() {
    if (!els.shipCategory) return;
    els.shipCategory.className = "meta-chip category";
    els.shipCategory.textContent = "—";
    els.shipCategory.title = "舰船类型";
  }

  function applyRarityClass(element, rarity, baseClasses) {
    const keys = ["Common", "Uncommon", "Rare", "Epic", "Legendary"];
    element.classList.remove(...keys.map((key) => RARITY_CLASSES[key]));
    element.classList.add(rarityClass(rarity));
    if (baseClasses) baseClasses.forEach((name) => element.classList.add(name));
  }

  // 账号船池状态：accountMode 为 true 时，只有已读取且有效的账号船池才能抽。
  let account = null;
  let accountMode = false;
  let accountBusy = false;
  let accountCandidates = [];
  let accountAbort = null;
  let accountSeq = 0;
  let portCacheCandidate = null;
  let oauthLink = { server: "", url: "" };
  let oauthSeq = 0;

  function regionName(type) {
    return (TYPE_INFO[type] && TYPE_INFO[type].cn) || type || "未知舰种";
  }

  function nationName(code) {
    return NATION_CN[code] || code || "未知";
  }

  function levelName(level) {
    return `${level} 级`;
  }

  function renderLevels() {
    els.levelGrid.innerHTML = LEVELS.map(
      (level) => `
        <label class="level-chip" title="${ROMAN[level]}级">
          <input type="checkbox" data-level="${level}" checked>
          <span class="chip-face">${level}</span>
        </label>`,
    ).join("");
  }

  function renderTypes() {
    els.typeGrid.innerHTML = TYPE_ORDER.map((type) => {
      const info = TYPE_INFO[type] || { cn: type, abbr: "?" };
      return `
        <label class="type-chip" title="${info.cn}">
          <input type="checkbox" data-type="${type}" checked>
          <span class="chip-face"><span class="abbr">${info.abbr}</span><span class="tname">${info.cn}</span></span>
        </label>`;
    }).join("");
  }

  function renderCategories() {
    els.categoryGrid.innerHTML = CATEGORY_ORDER.map((category) => {
      const label = categoryLabel(category);
      return `
        <label class="category-chip" data-category="${category}" title="${label}">
          <input type="checkbox" data-category="${category}" checked>
          <span class="chip-face"><span class="cat-mark" aria-hidden="true"></span>${label}</span>
        </label>`;
    }).join("");
  }

  function readFilters() {
    const levels = Array.from(els.levelGrid.querySelectorAll('input[type="checkbox"]:checked')).map(
      (input) => Number(input.dataset.level),
    );
    const types = Array.from(els.typeGrid.querySelectorAll('input[type="checkbox"]:checked')).map(
      (input) => input.dataset.type,
    );
    const categories = Array.from(
      els.categoryGrid.querySelectorAll('input[type="checkbox"]:checked'),
    ).map((input) => input.dataset.category);
    const fInput = els.filters.querySelector('input[name="fFilter"]:checked');
    const radarInput = els.filters.querySelector('input[name="radarFilter"]:checked');

    return {
      levels,
      types,
      categories,
      f: fInput ? fInput.value : "any",
      radar: radarInput ? radarInput.value : "any",
    };
  }

  function saveFilters() {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(readFilters()));
    } catch (error) {
      /* file:// 下有些浏览器会禁用 localStorage，忽略即可 */
    }
  }

  function chooseRadio(name, value) {
    const input = els.filters.querySelector(`input[name="${name}"][value="${value}"]`);
    if (input) input.checked = true;
  }

  function restoreFilters() {
    let saved = null;
    try {
      saved = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || "null");
    } catch (error) {
      saved = null;
    }

    if (!saved || !Array.isArray(saved.levels) || !Array.isArray(saved.types)) return;

    const levelSet = new Set(saved.levels.map(Number));
    const typeSet = new Set(saved.types.map(String));
    els.levelGrid.querySelectorAll("input[data-level]").forEach((input) => {
      input.checked = levelSet.has(Number(input.dataset.level));
    });
    els.typeGrid.querySelectorAll("input[data-type]").forEach((input) => {
      input.checked = typeSet.has(input.dataset.type);
    });
    if (Array.isArray(saved.categories)) {
      const categorySet = new Set(saved.categories.map(String));
      els.categoryGrid.querySelectorAll("input[data-category]").forEach((input) => {
        input.checked = categorySet.has(input.dataset.category);
      });
    }
    chooseRadio("fFilter", ["any", "yes", "no"].includes(saved.f) ? saved.f : "any");
    chooseRadio("radarFilter", ["any", "yes", "no"].includes(saved.radar) ? saved.radar : "any");
  }

  function resetFilters() {
    // 只重置筛选条件的复选框，不要把主播模式的选项也一并勾上。
    els.filters
      .querySelectorAll('input[data-level], input[data-type], input[data-category]')
      .forEach((input) => {
        input.checked = true;
      });
    chooseRadio("fFilter", "any");
    chooseRadio("radarFilter", "any");
    syncUI();
  }

  // ───────────── 主播模式 ─────────────

  function readStreamerOptions() {
    return {
      mode: Boolean(els.streamerMode && els.streamerMode.checked),
      upgrades: Boolean(els.streamerUpgrades && els.streamerUpgrades.checked),
      skills: Boolean(els.streamerSkills && els.streamerSkills.checked),
    };
  }

  function streamerHasExtras(options) {
    return Boolean(options && options.mode && (options.upgrades || options.skills));
  }

  function updateStreamerControls() {
    const mode = Boolean(els.streamerMode && els.streamerMode.checked);
    if (els.streamerUpgrades) els.streamerUpgrades.disabled = !mode;
    if (els.streamerSkills) els.streamerSkills.disabled = !mode;
    if (els.streamerOptions) els.streamerOptions.classList.toggle("is-disabled", !mode);
  }

  function saveStreamerOptions() {
    try {
      window.localStorage.setItem(STREAMER_KEY, JSON.stringify(readStreamerOptions()));
    } catch (error) {
      /* ignore */
    }
  }

  function restoreStreamerOptions() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(STREAMER_KEY) || "null");
      if (!saved || typeof saved !== "object") return;
      els.streamerMode.checked = Boolean(saved.mode);
      els.streamerUpgrades.checked = Boolean(saved.upgrades);
      els.streamerSkills.checked = Boolean(saved.skills);
    } catch (error) {
      /* ignore */
    }
  }

  function handleStreamerChange() {
    if (rolling) return;
    updateStreamerControls();
    saveStreamerOptions();
    syncUI({ save: false });
  }

  function streamerNoteSuffix() {
    const options = readStreamerOptions();
    if (!options.mode) return "";
    const parts = [];
    if (options.upgrades) parts.push("配件");
    if (options.skills) parts.push("舰长加点");
    if (!parts.length) return " 主播模式已开启，未选择随机内容。";
    return ` 主播模式：抽船后逐个随机${parts.join("、")}。`;
  }

  // ───────────── 账号船池 / Yuyuko 公开接口 ─────────────

  function poolKeyForServer(server) {
    return server === "cn" ? "cn" : "direct";
  }

  function getSelectedServer() {
    return els.accountServer.value;
  }

  function getSelectedPoolKey() {
    return poolKeyForServer(getSelectedServer());
  }

  function getPoolShips(poolKey) {
    return POOLS[poolKey] || POOLS.direct;
  }

  function getPoolMeta(poolKey) {
    const pools = META.pools || {};
    return pools[poolKey] || {};
  }

  function getPoolLabel(poolKey) {
    return getPoolMeta(poolKey).label || POOL_LABELS[poolKey] || "直营服";
  }

  function getActivePoolKey() {
    return getSelectedPoolKey();
  }

  function noAccountStatusText() {
    return `未读取账号 · 当前使用${getPoolLabel(getSelectedPoolKey())}全船池`;
  }

  function saveSelectedServer() {
    try {
      const server = getSelectedServer();
      if (SUPPORTED_SERVERS.includes(server)) {
        window.localStorage.setItem(SERVER_KEY, server);
      }
    } catch (error) {
      /* ignore */
    }
  }

  function restoreSelectedServer() {
    try {
      const server = window.localStorage.getItem(SERVER_KEY);
      if (SUPPORTED_SERVERS.includes(server)) els.accountServer.value = server;
    } catch (error) {
      /* ignore */
    }
  }

  function updatePoolDisplay(poolKey) {
    const ships = getPoolShips(poolKey);
    const meta = getPoolMeta(poolKey);
    els.dbBadgeLabel.textContent = `${getPoolLabel(poolKey)}库`;
    els.dbBadgeCount.textContent = String(
      typeof meta.count === "number" ? meta.count : ships.length,
    );
    els.poolSource.textContent = POOL_SOURCE_LABELS[poolKey] || getPoolLabel(poolKey);
    els.dataDate.textContent = meta.dataDate || META.dataDate || "—";
  }

  function setAccountStatus(text, tone) {
    els.accountStatus.textContent = text;
    els.accountStatus.classList.toggle("is-loading", tone === "loading");
    els.accountStatus.classList.toggle("is-ok", tone === "ok");
    els.accountStatus.classList.toggle("is-warning", tone === "warning");
    els.accountStatus.classList.toggle("is-error", tone === "error");
  }

  function readSavedAccount() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(ACCOUNT_KEY) || "null");
      if (!saved || typeof saved !== "object") return null;
      const server = String(saved.server || "");
      const accountId = String(saved.accountId || "").trim();
      const userName = String(saved.userName || "").trim();
      if (!SUPPORTED_SERVERS.includes(server) || !/^\d+$/.test(accountId) || !userName) return null;
      return { server, accountId, userName };
    } catch (error) {
      return null;
    }
  }

  function saveAccountToStorage(value) {
    try {
      window.localStorage.setItem(
        ACCOUNT_KEY,
        JSON.stringify({
          server: value.server,
          accountId: value.accountId,
          userName: value.userName,
        }),
      );
    } catch (error) {
      /* ignore */
    }
  }

  function removeSavedAccount() {
    try {
      window.localStorage.removeItem(ACCOUNT_KEY);
    } catch (error) {
      /* ignore */
    }
  }

  // ───────────── 港口缓存（接口线路全部失败时的显式兜底） ─────────────

  function portCacheKey(server, accountId) {
    return `${server}:${accountId}`;
  }

  function readPortCacheStore() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(PORT_CACHE_KEY) || "null");
      return saved && typeof saved === "object" && !Array.isArray(saved) ? saved : {};
    } catch (error) {
      return {};
    }
  }

  function writePortCacheStore(store) {
    try {
      window.localStorage.setItem(PORT_CACHE_KEY, JSON.stringify(store));
    } catch (error) {
      /* 本地存储不可用或空间不足时放弃缓存 */
    }
  }

  function cacheAgeText(savedAt) {
    const timestamp = Number(savedAt);
    if (!Number.isFinite(timestamp) || timestamp <= 0) return "时间未知";
    const minutes = Math.max(0, Math.round((Date.now() - timestamp) / 60000));
    if (minutes < 1) return "刚刚";
    if (minutes < 60) return `${minutes} 分钟前`;
    const hours = Math.round(minutes / 60);
    if (hours < 24) return `${hours} 小时前`;
    return `${Math.round(hours / 24)} 天前`;
  }

  function normalizePortCacheEntry(entry) {
    if (!entry || typeof entry !== "object" || !Array.isArray(entry.ownedIds)) return null;
    const server = String(entry.server || "");
    const accountId = String(entry.accountId || "");
    if (!SUPPORTED_SERVERS.includes(server) || !/^\d+$/.test(accountId)) return null;

    return {
      server,
      accountId,
      userName: String(entry.userName || accountId),
      savedAt: Number(entry.savedAt) || 0,
      portCount: Number(entry.portCount) || entry.ownedIds.length,
      ownedIds: entry.ownedIds.map(String),
      ownedIndices: Array.isArray(entry.ownedIndices) ? entry.ownedIndices.map(String) : [],
    };
  }

  function getPortCache(server, accountId) {
    const store = readPortCacheStore();
    return normalizePortCacheEntry(store[portCacheKey(server, accountId)]);
  }

  function getPortCacheForAttempt(attempt) {
    if (!attempt || !attempt.accountId) return null;
    return getPortCache(attempt.server, attempt.accountId);
  }

  function savePortCache(server, candidate, portShips) {
    const store = readPortCacheStore();
    const ownedIds = [];
    const ownedIndices = [];
    for (const ship of portShips) {
      if (ship.shipId != null) ownedIds.push(String(ship.shipId));
      if (ship.shipIndexId) ownedIndices.push(String(ship.shipIndexId));
    }

    store[portCacheKey(server, candidate.accountId)] = {
      server,
      accountId: String(candidate.accountId),
      userName: String(candidate.userName || candidate.accountId),
      savedAt: Date.now(),
      portCount: portShips.length,
      ownedIds,
      ownedIndices,
    };

    const trimmed = {};
    Object.values(store)
      .filter((item) => item && typeof item === "object" && item.savedAt)
      .sort((a, b) => Number(b.savedAt) - Number(a.savedAt))
      .slice(0, PORT_CACHE_LIMIT)
      .forEach((item) => {
        trimmed[portCacheKey(item.server, item.accountId)] = item;
      });
    writePortCacheStore(trimmed);
  }

  function accountFromCache(entry) {
    const ownedIds = new Set(entry.ownedIds.map(String));
    const ownedIndices = new Set(entry.ownedIndices.map(String));
    const matched = getPoolShips(poolKeyForServer(entry.server)).filter(
      (ship) => ownedIds.has(String(ship.id)) || ownedIndices.has(ship.idx),
    );
    return {
      server: entry.server,
      accountId: entry.accountId,
      userName: entry.userName,
      portCount: entry.portCount,
      ownedIds,
      ownedIndices,
      poolCount: matched.length,
      unpooledCount: Math.max(0, entry.portCount - matched.length),
      fromCache: true,
      fetchedAt: entry.savedAt,
    };
  }

  function beginAccountFlow(attempt) {
    if (accountAbort) accountAbort.abort();
    accountSeq += 1;
    accountAbort = new AbortController();
    return { seq: accountSeq, signal: accountAbort.signal, attempt: attempt || null };
  }

  function abortAccountFlow() {
    accountSeq += 1;
    if (accountAbort) {
      accountAbort.abort();
      accountAbort = null;
    }
  }

  function noteSlowFlow(flow) {
    window.setTimeout(() => {
      if (flow.seq === accountSeq && accountBusy) {
        setAccountStatus("读取较慢，正在等待其他接口线路响应…", "loading");
      }
    }, 8000);
  }

  function clearCandidates() {
    accountCandidates = [];
    els.accountCandidates.replaceChildren();
    els.accountCandidates.hidden = true;
  }

  function showCandidates(accounts, server, leadText) {
    const seen = new Set();
    const candidates = [];
    for (const raw of accounts) {
      if (!raw || raw.accountId == null) continue;
      const accountId = String(raw.accountId);
      if (seen.has(accountId)) continue;
      seen.add(accountId);
      candidates.push({
        server,
        accountId,
        userName: String(raw.userName || "").trim() || "(无昵称)",
      });
    }

    accountCandidates = candidates;
    els.accountCandidates.replaceChildren();

    if (!candidates.length) {
      els.accountCandidates.hidden = true;
      return;
    }

    const lead = document.createElement("div");
    lead.className = "account-candidate-lead";
    lead.textContent = leadText;
    els.accountCandidates.appendChild(lead);

    for (const candidate of candidates) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "account-candidate";
      button.dataset.server = candidate.server;
      button.dataset.accountId = candidate.accountId;
      button.dataset.userName = candidate.userName;
      button.textContent = `${candidate.userName} · ID ${candidate.accountId}`;
      els.accountCandidates.appendChild(button);
    }

    els.accountCandidates.hidden = false;
  }

  async function yuyukoRequest(baseUrl, path, options) {
    const opts = options || {};
    const method = opts.method || "GET";
    const timeoutMs = opts.timeoutMs || 20000;
    const controller = new AbortController();
    let timedOut = false;

    const timer = window.setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);

    const abortFromParent = () => controller.abort();
    if (opts.signal) {
      if (opts.signal.aborted) controller.abort();
      else opts.signal.addEventListener("abort", abortFromParent, { once: true });
    }

    try {
      const headers = {
        accept: "application/json",
        "Yuyuko-Client-Type": API_CLIENT_TYPE,
      };
      const init = { method, headers, signal: controller.signal };
      if (opts.body !== undefined) {
        headers["Content-Type"] = "application/json";
        init.body = JSON.stringify(opts.body);
      }

      const response = await fetch(baseUrl + path, init);
      const text = await response.text();
      let payload = null;
      try {
        payload = text ? JSON.parse(text) : null;
      } catch (parseError) {
        payload = null;
      }
      if (!payload || typeof payload !== "object") {
        throw new Error(`接口返回异常（HTTP ${response.status}）`);
      }
      return payload;
    } catch (error) {
      if (error && error.name === "AbortError") {
        if (opts.signal && opts.signal.aborted) throw new Error("已取消");
        if (timedOut) throw new Error("请求超时，请稍后重试");
        throw error;
      }
      if (error instanceof TypeError) {
        throw new Error("无法连接 Yuyuko 接口，请检查网络后重试");
      }
      throw error;
    } finally {
      window.clearTimeout(timer);
      if (opts.signal) opts.signal.removeEventListener("abort", abortFromParent);
    }
  }

  /**
   * 同时请求多个 Yuyuko 入口，取最先返回且通过 validate 的结果，其余请求熔断。
   * 这样某条线路超时/被墙时，不需要等它慢慢失败。
   */
  function requestAcrossBases(baseUrls, path, options) {
    const opts = options || {};
    const validate = opts.validate || (() => true);
    const controllers = [];
    const errors = [];
    let settled = false;

    const tasks = baseUrls.map((baseUrl) => {
      const controller = new AbortController();
      controllers.push(controller);

      const abortFromParent = () => controller.abort();
      if (opts.signal) {
        if (opts.signal.aborted) controller.abort();
        else opts.signal.addEventListener("abort", abortFromParent, { once: true });
      }

      return yuyukoRequest(baseUrl, path, {
        method: opts.method,
        body: opts.body,
        signal: controller.signal,
        timeoutMs: opts.timeoutMs,
      })
        .then((payload) => {
          if (!validate(payload)) {
            throw new Error((payload && payload.message) || "接口返回异常");
          }
          if (!settled) {
            settled = true;
            for (const other of controllers) {
              if (other !== controller) other.abort();
            }
          }
          return payload;
        })
        .catch((error) => {
          errors.push(error);
          throw error;
        })
        .finally(() => {
          if (opts.signal) opts.signal.removeEventListener("abort", abortFromParent);
        });
    });

    return Promise.any(tasks).catch(() => {
      if (opts.signal && opts.signal.aborted) throw new Error("已取消");
      const messages = errors.map((error) => error && error.message).filter(Boolean);
      const specific = messages.find(
        (message) => !/超时|timed out|timeout|无法连接|Failed to fetch|NetworkError/i.test(message),
      );
      throw new Error(
        specific || `所有接口线路都超时或无法连接，请检查网络后重试（已尝试 ${baseUrls.length} 条线路）`,
      );
    });
  }

  async function refreshOAuthLink(server) {
    const seq = ++oauthSeq;
    if (!DIRECT_SERVERS.includes(server)) {
      oauthLink = { server: "", url: "" };
      updateAccountControls();
      return;
    }

    try {
      const payload = await requestAcrossBases(
        API_BASE_URLS,
        `/public/wows/oauth/wows/${encodeURIComponent(server)}`,
        {
          timeoutMs: 20000,
          validate: (candidate) =>
            candidate && candidate.code === 200 && typeof candidate.data === "string",
        },
      );
      if (seq !== oauthSeq) return;
      const url = String(payload.data || "");
      const parsed = new URL(url);
      const expectedHost = OAUTH_HOST_BY_SERVER[server];
      if (
        parsed.protocol !== "https:" ||
        parsed.hostname !== expectedHost ||
        !parsed.pathname.startsWith("/id/openid/")
      ) {
        throw new Error("授权地址异常");
      }
      oauthLink = { server, url };
    } catch (error) {
      if (seq !== oauthSeq) return;
      oauthLink = { server: "", url: "" };
    }
    updateAccountControls();
  }

  async function searchAccountNames(server, playerName, one, limit, signal) {
    const endpoint = `/public/wows/account/search/${encodeURIComponent(server)}/user`;
    const payload = await requestAcrossBases(API_BASE_URLS, endpoint, {
      method: "POST",
      body: { userName: playerName, one, limit },
      signal,
      timeoutMs: 30000,
      validate: (candidate) =>
        candidate && (candidate.code === 200 || candidate.code === 404),
    });
    if (payload.code === 404) return [];
    if (payload.code !== 200) {
      throw new Error(payload.message || `搜索账号失败（code=${payload.code}）`);
    }
    return Array.isArray(payload.data) ? payload.data.filter(Boolean) : [];
  }

  async function lookupAccountById(serverHint, accountId, signal) {
    const path = `/public/wows/account/info/${encodeURIComponent(serverHint)}/user?accountId=${encodeURIComponent(accountId)}`;
    let payload;
    try {
      payload = await requestAcrossBases(API_BASE_URLS, path, {
        signal,
        timeoutMs: 30000,
        validate: (candidate) =>
          candidate && (candidate.code === 200 || candidate.code === 404),
      });
    } catch (error) {
      const message = String((error && error.message) || "");
      if (/超时|timed out|timeout|无法连接|Failed to fetch|NetworkError/i.test(message)) {
        throw error;
      }
      return null;
    }
    if (payload.code !== 200 || !payload.data) return null;

    const data = payload.data;
    const server = String(data.server || "");
    const userName = String(data.userName || "").trim();
    if (!SUPPORTED_SERVERS.includes(server) || !userName) return null;
    return {
      server,
      accountId: String(data.accountId || accountId),
      userName,
    };
  }

  async function fetchPortShips(server, accountId, signal) {
    const path = `/public/wows/account/ships?server=${encodeURIComponent(server)}&accountId=${encodeURIComponent(accountId)}`;
    const payload = await requestAcrossBases(PORT_API_BASE_URLS, path, {
      signal,
      timeoutMs: 60000,
      validate: (candidate) =>
        candidate && candidate.code === 200 && Array.isArray(candidate.data),
    });

    const list = Array.isArray(payload.data) ? payload.data : [];
    return list.filter((ship) => ship && String(ship.serverType || "").toUpperCase() === "WG");
  }

  function buildAccount(server, candidate, portShips) {
    const ownedIds = new Set();
    const ownedIndices = new Set();

    for (const ship of portShips) {
      if (ship.shipId != null) ownedIds.add(String(ship.shipId));
      if (ship.shipIndexId) ownedIndices.add(String(ship.shipIndexId));
    }

    const matched = getPoolShips(poolKeyForServer(server)).filter(
      (ship) => ownedIds.has(String(ship.id)) || ownedIndices.has(ship.idx),
    );

    return {
      server,
      accountId: String(candidate.accountId),
      userName: String(candidate.userName || candidate.accountId),
      portCount: portShips.length,
      ownedIds,
      ownedIndices,
      poolCount: matched.length,
      unpooledCount: Math.max(0, portShips.length - matched.length),
      fromCache: false,
    };
  }

  function accountLoadedStatusText(nextAccount, poolKey) {
    const prefix = nextAccount.fromCache
      ? `已使用本地缓存（${cacheAgeText(nextAccount.fetchedAt)}）· `
      : "已读取 ";
    const suffix = nextAccount.fromCache ? " · 可能不是最新" : "";
    const currentPoolKey = poolKey || poolKeyForServer(nextAccount.server);
    const poolNote =
      currentPoolKey !== poolKeyForServer(nextAccount.server)
        ? `· 当前船池：${getPoolLabel(currentPoolKey)} ·`
        : "·";
    const unpooledNote =
      nextAccount.unpooledCount > 0
        ? `（另有 ${nextAccount.unpooledCount} 艘未入池）`
        : "";
    return `${prefix}${nextAccount.userName}（${SERVER_LABEL[nextAccount.server]}，ID ${nextAccount.accountId}）${poolNote} 港口 ${nextAccount.portCount} 艘 · 本池可用 ${nextAccount.poolCount} 艘${unpooledNote}${suffix}`;
  }

  function accountLoadedStatusTone(nextAccount) {
    if (nextAccount.fromCache) return "warning";
    return nextAccount.poolCount > 0 ? "ok" : "error";
  }

  async function loadAccountPortFlow(server, candidate, seq, signal) {
    const portShips = await fetchPortShips(server, candidate.accountId, signal);
    if (seq !== accountSeq) return;
    if (!portShips.length) {
      throw new Error(
        server === "cn"
          ? "没有读取到国服港口数据（该账号可能还没有同步过国服船池）"
          : "没有读取到直营服港口战舰",
      );
    }

    const nextAccount = buildAccount(server, candidate, portShips);
    account = nextAccount;
    accountMode = true;
    accountBusy = false;
    accountAbort = null;
    portCacheCandidate = null;
    clearCandidates();
    savePortCache(server, candidate, portShips);

    els.accountServer.value = server;
    els.accountName.value = nextAccount.userName;
    saveSelectedServer();
    refreshOAuthLink(server);
    saveAccountToStorage(nextAccount);
    clearResult();

    setAccountStatus(
      accountLoadedStatusText(nextAccount, getSelectedPoolKey()),
      accountLoadedStatusTone(nextAccount),
    );
    syncUI({ save: false });
  }

  function friendlyAccountError(error) {
    const message = error && error.message ? String(error.message) : "";
    if (/aid不存在|用户不存在|账号不存在/.test(message)) {
      return "账号不存在或读不到港口数据";
    }
    return message || "未知错误";
  }

  function attemptMatchesLoadedAccount(attempt, loaded) {
    if (!attempt || !loaded) return false;
    if (attempt.server && attempt.server !== loaded.server) return false;
    if (attempt.accountId) {
      return String(attempt.accountId) === String(loaded.accountId);
    }
    if (attempt.userName) {
      return String(attempt.userName).toLowerCase() === String(loaded.userName).toLowerCase();
    }
    return false;
  }

  function failAccountFlow(flow, error) {
    if (flow.seq !== accountSeq) return;
    accountBusy = false;
    accountAbort = null;
    const message = friendlyAccountError(error);
    portCacheCandidate = getPortCacheForAttempt(flow.attempt);

    let text = `读取失败：${message}`;
    if (account) {
      if (attemptMatchesLoadedAccount(flow.attempt, account)) {
        text += ` · 仍使用 ${account.userName} 的船池`;
      } else {
        const previousName = account.userName;
        account = null;
        text += ` · 已停用之前读取的 ${previousName} 船池`;
      }
    }
    if (portCacheCandidate) {
      text += ` · 可用上次缓存（${cacheAgeText(portCacheCandidate.savedAt)}）`;
    }
    setAccountStatus(text, "error");
    syncUI({ save: false });
  }

  async function runAccountSearch(server, playerName) {
    accountMode = true;
    portCacheCandidate = null;
    const flow = beginAccountFlow({ server, userName: playerName });
    accountBusy = true;
    clearCandidates();
    els.accountName.value = playerName;
    const isAccountId = ACCOUNT_ID_PATTERN.test(playerName);
    setAccountStatus(isAccountId ? "正在查找账号 ID…" : "正在搜索账号…", "loading");
    syncUI({ save: false });
    noteSlowFlow(flow);

    try {
      if (isAccountId) {
        const resolved = await lookupAccountById(server, playerName, flow.signal);
        if (flow.seq !== accountSeq) return;
        if (!resolved) {
          throw new Error(`未找到账号 ID「${playerName}」，请检查 ID 是否正确`);
        }
        flow.attempt = {
          server: resolved.server,
          accountId: resolved.accountId,
          userName: resolved.userName,
        };
        await loadAccountPortFlow(
          resolved.server,
          { accountId: resolved.accountId, userName: resolved.userName },
          flow.seq,
          flow.signal,
        );
        return;
      }

      const exactList = await searchAccountNames(
        server,
        playerName,
        true,
        10,
        flow.signal,
      );
      if (flow.seq !== accountSeq) return;

      if (exactList.length === 1) {
        flow.attempt = {
          server,
          accountId: String(exactList[0].accountId),
          userName: String(exactList[0].userName || exactList[0].accountId),
        };
        await loadAccountPortFlow(server, exactList[0], flow.seq, flow.signal);
        return;
      }

      if (exactList.length > 1) {
        accountBusy = false;
        accountAbort = null;
        showCandidates(exactList, server, "找到多个同名账号，请选择：");
        setAccountStatus("找到多个同名账号，请选择", "info");
        syncUI({ save: false });
        return;
      }

      const fuzzyList = await searchAccountNames(
        server,
        playerName,
        false,
        8,
        flow.signal,
      );
      if (flow.seq !== accountSeq) return;
      if (!fuzzyList.length) {
        throw new Error(`未找到「${playerName}」，请检查服务器和昵称，或改用账号 ID`);
      }

      accountBusy = false;
      accountAbort = null;
      showCandidates(
        fuzzyList,
        server,
        "未找到完全匹配，请选择相近账号并确认：",
      );
      setAccountStatus("未找到完全匹配，请选择相近账号", "info");
      syncUI({ save: false });
    } catch (error) {
      failAccountFlow(flow, error);
    }
  }

  async function chooseCandidate(server, accountId, userName) {
    accountMode = true;
    portCacheCandidate = null;
    const flow = beginAccountFlow({ server, accountId: String(accountId), userName });
    accountBusy = true;
    clearCandidates();
    els.accountName.value = userName;
    setAccountStatus(`正在读取 ${userName}（${SERVER_LABEL[server]}）的港口…`, "loading");
    syncUI({ save: false });
    noteSlowFlow(flow);

    try {
      await loadAccountPortFlow(
        server,
        { accountId, userName },
        flow.seq,
        flow.signal,
      );
    } catch (error) {
      failAccountFlow(flow, error);
    }
  }

  function clearAccountMode() {
    if (rolling) return;
    abortAccountFlow();
    accountMode = false;
    account = null;
    accountBusy = false;
    portCacheCandidate = null;
    clearCandidates();
    removeSavedAccount();
    els.accountName.value = "";
    saveSelectedServer();
    setAccountStatus(noAccountStatusText(), "info");
    clearResult();
    syncUI({ save: false });
  }

  function useCachedAccount() {
    if (rolling || accountBusy) return;
    const entry = portCacheCandidate;
    if (!entry) return;

    const nextAccount = accountFromCache(entry);
    abortAccountFlow();
    accountMode = true;
    account = nextAccount;
    accountBusy = false;
    portCacheCandidate = null;
    clearCandidates();

    els.accountServer.value = nextAccount.server;
    els.accountName.value = nextAccount.userName;
    saveSelectedServer();
    saveAccountToStorage(nextAccount);
    clearResult();

    setAccountStatus(
      accountLoadedStatusText(nextAccount, getSelectedPoolKey()),
      accountLoadedStatusTone(nextAccount),
    );
    syncUI({ save: false });
  }

  function restoreSavedAccount() {
    const saved = readSavedAccount();
    if (!saved) {
      if (!accountMode) setAccountStatus(noAccountStatusText(), "info");
      return;
    }

    accountMode = true;
    portCacheCandidate = null;
    els.accountServer.value = saved.server;
    saveSelectedServer();
    els.accountName.value = saved.userName;
    const flow = beginAccountFlow({
      server: saved.server,
      accountId: saved.accountId,
      userName: saved.userName,
    });
    accountBusy = true;
    clearCandidates();
    setAccountStatus(`正在读取上次账号 ${saved.userName}（${SERVER_LABEL[saved.server]}）的港口…`, "loading");
    noteSlowFlow(flow);

    loadAccountPortFlow(
      saved.server,
      { accountId: saved.accountId, userName: saved.userName },
      flow.seq,
      flow.signal,
    ).catch((error) => failAccountFlow(flow, error));
  }

  function handleAccountSubmit(event) {
    event.preventDefault();
    if (rolling || accountBusy) return;

    const server = els.accountServer.value;
    const playerName = els.accountName.value.trim();

    if (!SUPPORTED_SERVERS.includes(server)) {
      setAccountStatus("只支持直营服（亚/欧/美）和国服账号", "error");
      return;
    }
    if (!playerName) {
      setAccountStatus("请输入游戏昵称", "error");
      return;
    }

    els.accountName.value = playerName;
    runAccountSearch(server, playerName);
  }

  function countOwnedInPool(nextAccount, poolKey) {
    return getPoolShips(poolKey).filter(
      (ship) =>
        nextAccount.ownedIds.has(String(ship.id)) || nextAccount.ownedIndices.has(ship.idx),
    ).length;
  }

  function getBaseShips() {
    if (!accountMode) return getPoolShips(getSelectedPoolKey());
    if (!account) return [];
    return getPoolShips(getSelectedPoolKey()).filter(
      (ship) => account.ownedIds.has(String(ship.id)) || account.ownedIndices.has(ship.idx),
    );
  }

  function handleAccountServerChange() {
    if (rolling) return;
    saveSelectedServer();
    refreshOAuthLink(getSelectedServer());
    clearResult();

    if (!accountMode) {
      setAccountStatus(noAccountStatusText(), "info");
    } else if (account) {
      const selectedPoolKey = getSelectedPoolKey();
      account.poolCount = countOwnedInPool(account, selectedPoolKey);
      if (!portCacheCandidate && !accountCandidates.length) {
        setAccountStatus(
          accountLoadedStatusText(account, selectedPoolKey),
          accountLoadedStatusTone(account),
        );
      }
    }
    syncUI({ save: false });
  }

  function canDrawNow() {
    if (rolling || accountBusy) return false;
    if (accountMode && !account) return false;
    if (accountCandidates.length > 0) return false;
    return true;
  }

  function updateAccountControls() {
    const locked = rolling || accountBusy;
    els.accountServer.disabled = locked;
    els.accountName.disabled = locked;
    els.accountSubmit.disabled = locked;
    els.accountSubmit.textContent = accountBusy ? "读取中…" : "读取账号";
    els.accountCache.hidden = !portCacheCandidate || accountBusy;
    els.accountCache.disabled = locked;
    els.accountCache.title = portCacheCandidate
      ? `使用上次成功读取的缓存（${cacheAgeText(portCacheCandidate.savedAt)}）`
      : "使用上次成功读取的本地港口缓存";
    els.accountClear.hidden = !accountMode;
    els.accountClear.disabled = rolling;
    if (els.accountSync) {
      const direct = DIRECT_SERVERS.includes(getSelectedServer());
      const ready = Boolean(direct && oauthLink.url && oauthLink.server === getSelectedServer());
      els.accountSync.hidden = !ready;
      els.accountSync.classList.toggle("is-disabled", locked || !ready);
      els.accountSync.setAttribute("aria-disabled", String(locked || !ready));
      els.accountSync.tabIndex = ready && !locked ? 0 : -1;
      if (ready) els.accountSync.href = oauthLink.url;
      else els.accountSync.removeAttribute("href");
    }
    els.accountCandidates.querySelectorAll("button").forEach((button) => {
      button.disabled = locked;
    });
  }

  function clearResult() {
    imageSerial += 1;
    els.resultCard.classList.remove("is-rolling", "is-landing");
    els.rollingState.hidden = true;
    els.shipView.hidden = true;
    els.emptyState.hidden = false;
    resetBuildBoard();
    clearShipRarity();
    clearShipCategory();
    els.reelTrack.replaceChildren();
    els.shipImg.hidden = true;
    els.shipImg.classList.remove("is-loaded");
    els.shipImg.removeAttribute("src");
    els.shipImg.alt = "";
    els.imgFallback.hidden = true;
    els.liveRegion.textContent = "";
    if (!rolling) els.drawTitle.textContent = "抽一艘";
  }

  // ───────────── 界面同步 / 抽取 ─────────────

  function syncUI(options) {
    const state = readFilters();
    const baseShips = getBaseShips();
    lastPool = Core.filterShips(baseShips, state);
    const hasPool = lastPool.length > 0;
    const baseCount = baseShips.length;
    const activePoolKey = getActivePoolKey();
    const activeShips = getPoolShips(activePoolKey);
    const activePoolLabel = getPoolLabel(activePoolKey);

    updatePoolDisplay(activePoolKey);

    els.levelSel.textContent = `${state.levels.length}/${LEVELS.length}`;
    els.typeSel.textContent = `${state.types.length}/${TYPE_ORDER.length}`;
    els.categorySel.textContent = `${state.categories.length}/${CATEGORY_ORDER.length}`;
    els.poolCount.textContent = String(lastPool.length);
    els.poolCount.classList.toggle("is-zero", !hasPool);
    els.poolFill.style.width = `${(lastPool.length / (baseCount || activeShips.length)) * 100}%`;

    if (accountMode) {
      if (account) {
        els.poolSub.textContent = `账号船池 ${baseCount} 艘${account.fromCache ? "（缓存）" : ""} · ${activePoolLabel}库 ${activeShips.length} 艘`;
      } else if (accountBusy) {
        els.poolSub.textContent = "正在读取账号船池…";
      } else if (accountCandidates.length > 0) {
        els.poolSub.textContent = "请选择账号后确定船池";
      } else if (portCacheCandidate) {
        els.poolSub.textContent = "账号船池不可用 · 可点「用缓存」";
      } else {
        els.poolSub.textContent = "账号船池不可用";
      }
    } else {
      els.poolSub.textContent = `${activePoolLabel}全船池 ${activeShips.length} 艘 · 等级 1–11`;
    }

    if (!rolling) {
      let disabled = false;
      let sub = "";
      let note = "";
      let title = "抽一艘";

      if (accountBusy) {
        disabled = true;
        sub = "正在读取账号数据…";
        note = "账号读取完成后才能抽船。";
      } else if (accountCandidates.length > 0) {
        disabled = true;
        sub = "请先选择账号";
        note = "选中账号后会自动限定为你拥有的船。";
      } else if (accountMode && !account) {
        disabled = true;
        sub = "账号船池不可用";
        note = portCacheCandidate
          ? "可点「用缓存」使用上次读取的港口，或重新读取账号。"
          : "请重新读取账号，或点击「清除」使用全船池。";
      } else if (accountMode && account && baseCount === 0) {
        disabled = true;
        sub = "该账号没有可抽舰船";
        note = "这个账号的港口里没有当前船池可用的船。";
      } else if (lastPool.length === 0) {
        disabled = true;
        sub = "没有符合条件的战舰";
        note =
          state.levels.length === 0 ||
          state.types.length === 0 ||
          state.categories.length === 0
            ? "请至少选择一个等级、舰种和船池类型。"
            : "当前筛选下没有可选战舰，请放宽条件。";
      } else {
        disabled = false;
        sub = `当前候选 ${lastPool.length} 艘`;
        note =
          accountMode && account
            ? account.fromCache
              ? "使用本地缓存的账号船池（可能不是最新）· 每次独立随机。"
              : "仅从账号拥有的船中抽取 · 每次独立随机。"
            : `未读取账号：当前使用${activePoolLabel}全船池（可能包含未拥有的船）。`;
      }

      note += " 稀有度只做展示，不影响抽取概率。";
      note += streamerNoteSuffix();

      els.drawBtn.disabled = disabled;
      els.drawTitle.textContent = title;
      els.drawSub.textContent = sub;
      els.drawNote.textContent = note;
    }

    updateAccountControls();
    updateStreamerControls();

    if (!options || options.save !== false) {
      saveFilters();
    }
  }

  function lockFilters(locked) {
    els.filters.classList.toggle("is-locked", locked);
    if (supportsInert) {
      els.filters.inert = locked;
    } else {
      els.filters.querySelectorAll("input, button").forEach((el) => {
        el.disabled = locked;
      });
    }
  }

  function setAbility(el, textEl, active, onText, offText) {
    el.classList.toggle("is-off", !active);
    textEl.textContent = active ? onText : offText;
  }

  function loadShipImage(ship) {
    const token = ++imageSerial;
    const img = els.shipImg;
    img.alt = `${ship.cn} 舰船图像`;
    img.classList.remove("is-loaded");
    img.hidden = false;
    els.imgFallback.hidden = true;

    const urls = [ship.imgLarge, ship.img].filter(Boolean);
    let cursor = 0;

    function tryNext() {
      if (token !== imageSerial) return;
      if (cursor >= urls.length) {
        img.hidden = true;
        els.imgFallback.hidden = false;
        return;
      }

      const url = urls[cursor++];
      img.onload = () => {
        if (token !== imageSerial) return;
        img.classList.add("is-loaded");
        els.imgFallback.hidden = true;
      };
      img.onerror = () => {
        if (token !== imageSerial) return;
        img.classList.remove("is-loaded");
        tryNext();
      };
      img.src = url;
    }

    tryNext();
  }

  // ───────────── CS 开箱式抽取动画 / 主播模式追加抽取 ─────────────

  function reelEase(t) {
    // 前 60% 时间匀速滑行（走完 75% 距离），后 40% 用二次缓出停稳。
    const split = 0.6;
    const firstShare = 0.75;
    if (t <= split) return (t / split) * firstShare;
    const tail = (t - split) / (1 - split);
    return firstShare + (1 - firstShare) * (1 - Math.pow(1 - tail, 2));
  }

  function createReelCard(ship) {
    const card = document.createElement("article");
    card.className = `reel-card ${rarityClass(ship.rarity)}`;
    card.dataset.rarity = rarityKey(ship.rarity);

    const rarity = document.createElement("span");
    rarity.className = "reel-card-rarity";
    rarity.textContent = rarityLabel(ship.rarity);

    const art = document.createElement("div");
    art.className = "reel-card-art";
    const img = document.createElement("img");
    img.alt = "";
    img.loading = "eager";
    img.decoding = "async";
    img.draggable = false;
    img.addEventListener(
      "error",
      () => {
        img.hidden = true;
      },
      { once: true },
    );
    if (ship.img) img.src = ship.img;
    art.appendChild(img);

    const name = document.createElement("div");
    name.className = "reel-card-name";
    name.textContent = ship.cn;

    const meta = document.createElement("div");
    meta.className = "reel-card-meta";
    const typeAbbr = (TYPE_INFO[ship.type] && TYPE_INFO[ship.type].abbr) || "?";
    meta.textContent = `${typeAbbr} · ${ROMAN[ship.level] || ship.level}级`;

    card.append(rarity, art, name, meta);
    return card;
  }

  function renderReel(pool, chosen) {
    const track = els.reelTrack;
    track.replaceChildren();
    track.style.transform = "translate3d(0, 0, 0)";
    track.style.paddingLeft = "0px";

    let targetCard = null;
    for (let i = 0; i < REEL_CARD_COUNT; i += 1) {
      const ship =
        i === REEL_TARGET_INDEX ? chosen : pool[Core.pickIndex(pool.length)];
      const card = createReelCard(ship);
      if (i === REEL_TARGET_INDEX) targetCard = card;
      track.appendChild(card);
    }
    return { targetCard };
  }

  function animateReel(pool, chosen) {
    return new Promise((resolve) => {
      const { targetCard } = renderReel(pool, chosen);

      window.requestAnimationFrame(() => {
        const track = els.reelTrack;
        const viewport = els.reelViewport;
        const firstCard = track.querySelector(".reel-card");
        const cardWidth = firstCard ? firstCard.offsetWidth : 0;
        const viewportWidth = viewport ? viewport.clientWidth : 0;

        if (!cardWidth || !viewportWidth) {
          if (targetCard) targetCard.classList.add("is-win");
          resolve();
          return;
        }

        const gap = Number.parseFloat(window.getComputedStyle(track).columnGap) || 0;
        const step = cardWidth + gap;
        const padding = Math.max(0, viewportWidth / 2 - cardWidth / 2);
        track.style.paddingLeft = `${padding.toFixed(2)}px`;

        // 最终停在中线附近，而不是永远精确压在中线上，更像开箱落点。
        const drift = (Math.random() * 2 - 1) * cardWidth * 0.26;
        const distance = REEL_TARGET_INDEX * step - drift;
        const duration = REEL_DURATION_MS;
        const startedAt = window.performance.now();

        const frame = (now) => {
          const progress = Math.min(1, Math.max(0, (now - startedAt) / duration));
          const eased = reelEase(progress);
          track.style.transform = `translate3d(${(-eased * distance).toFixed(2)}px, 0, 0)`;

          if (progress < 1) {
            window.requestAnimationFrame(frame);
            return;
          }

          track.style.transform = `translate3d(${(-distance).toFixed(2)}px, 0, 0)`;
          if (targetCard) targetCard.classList.add("is-win");
          els.resultCard.classList.add("is-landing");
          window.setTimeout(() => {
            els.resultCard.classList.remove("is-landing");
            resolve();
          }, REEL_LANDING_MS);
        };

        window.requestAnimationFrame(frame);
      });
    });
  }

  function getSkillPool(type) {
    if (skillPoolCache[type]) return skillPoolCache[type];
    const tree = SKILL_TREES[type];
    const pool = [];
    if (Array.isArray(tree)) {
      tree.forEach((tier, tierIndex) => {
        if (!Array.isArray(tier)) return;
        tier.forEach((skill, skillIndex) => {
          if (!skill || !skill.name) return;
          const cost = Number(skill.cost) || tierIndex + 1;
          pool.push({
            id: String(skill.id || `${type}_${tierIndex}_${skillIndex}`),
            name: String(skill.name),
            cost,
            tier: tierIndex + 1,
            order: pool.length,
          });
        });
      });
    }
    skillPoolCache[type] = pool;
    return pool;
  }

  function chooseUpgradeBuild(ship) {
    const slots = SHIP_UPGRADES[ship.idx];
    const entries = [];
    if (Array.isArray(slots)) {
      slots.forEach((slotItems, slotIndex) => {
        const candidates = [];
        for (const catalogId of slotItems || []) {
          const item = UPGRADE_CATALOG[catalogId];
          if (!item || !item.name) continue;
          candidates.push({
            id: catalogId,
            name: String(item.name),
            type: Number(item.type) || 0,
          });
        }
        if (!candidates.length) return;
        const selected = candidates[Core.pickIndex(candidates.length)];
        entries.push({ slot: slotIndex + 1, candidates, selected });
      });
    }
    return { entries };
  }

  function chooseSkillBuild(ship) {
    const candidates = getSkillPool(ship.type);
    const result = Core.randomSkillBuild(candidates, SKILL_POINT_LIMIT);
    const entries = result.skills
      .slice()
      .sort((a, b) => a.cost - b.cost || a.order - b.order)
      .map((skill) => ({ skill }));
    return { entries, candidates, points: result.points, limit: result.limit };
  }

  function buildDrawExtras(ship, options) {
    const extras = {};
    if (options.upgrades) extras.upgrades = chooseUpgradeBuild(ship);
    if (options.skills) extras.skills = chooseSkillBuild(ship);
    return extras;
  }

  function buildSummaryText(extras) {
    if (!extras) return "";
    const parts = [];
    if (extras.upgrades) parts.push(`随机配件 ${extras.upgrades.entries.length} 件`);
    if (extras.skills) parts.push(`舰长加点 ${extras.skills.points} 点`);
    return parts.join("，");
  }

  function resetBuildBoard() {
    if (!els.buildBoard) return;
    els.buildBoard.hidden = true;
    els.shipView.classList.remove("has-build");
    els.upgradeSection.hidden = true;
    els.skillSection.hidden = true;
    els.upgradeGrid.replaceChildren();
    els.skillGrid.replaceChildren();
    els.upgradeSummary.textContent = "";
    els.skillSummary.textContent = `0 / ${SKILL_POINT_LIMIT}`;
  }

  function appendBuildEmpty(container, text) {
    const empty = document.createElement("p");
    empty.className = "build-empty";
    empty.textContent = text;
    container.appendChild(empty);
  }

  function prepareBuildBoard(extras) {
    resetBuildBoard();
    if (!extras || (!extras.upgrades && !extras.skills)) return;

    els.buildBoard.hidden = false;
    els.shipView.classList.add("has-build");

    if (extras.upgrades) {
      const entries = extras.upgrades.entries;
      els.upgradeSection.hidden = false;
      els.upgradeSummary.textContent = `0 / ${entries.length}`;
      if (!entries.length) appendBuildEmpty(els.upgradeGrid, "暂无可用配件数据");
      for (const entry of entries) {
        const item = document.createElement("div");
        item.className = "build-item upgrade-item is-pending";
        item.setAttribute("role", "listitem");

        const badge = document.createElement("span");
        badge.className = "build-slot";
        badge.textContent = `槽${entry.slot}`;
        badge.title = `第 ${entry.slot} 个配件槽`;

        const name = document.createElement("span");
        name.className = "build-name";
        name.textContent = "待抽取";

        item.append(badge, name);
        els.upgradeGrid.appendChild(item);
        entry.el = item;
        entry.badgeEl = badge;
        entry.nameEl = name;
      }
    }

    if (extras.skills) {
      const entries = extras.skills.entries;
      els.skillSection.hidden = false;
      els.skillSummary.textContent = `0 / ${SKILL_POINT_LIMIT}`;
      if (!entries.length) appendBuildEmpty(els.skillGrid, "暂无可用舰长加点数据");
      for (const entry of entries) {
        const item = document.createElement("div");
        item.className = "build-item skill-item is-pending";
        item.setAttribute("role", "listitem");

        const badge = document.createElement("span");
        badge.className = "build-slot skill-cost";
        badge.textContent = "?";
        badge.title = "技能点数";

        const name = document.createElement("span");
        name.className = "build-name";
        name.textContent = "待抽取";

        item.append(badge, name);
        els.skillGrid.appendChild(item);
        entry.el = item;
        entry.badgeEl = badge;
        entry.nameEl = name;
      }
    }
  }

  function finalizeBuildBoard(extras) {
    if (!extras) return;
    if (extras.upgrades) {
      const { entries } = extras.upgrades;
      for (const entry of entries) {
        entry.nameEl.textContent = entry.selected.name;
        if (entry.selected.type === 3) entry.el.classList.add("is-unique");
        entry.el.classList.remove("is-pending");
        entry.el.classList.add("is-revealed");
      }
      els.upgradeSummary.textContent = `${entries.length} / ${entries.length}`;
    }
    if (extras.skills) {
      let used = 0;
      for (const entry of extras.skills.entries) {
        entry.nameEl.textContent = entry.skill.name;
        entry.badgeEl.textContent = `${entry.skill.cost}点`;
        entry.el.classList.remove("is-pending");
        entry.el.classList.add("is-revealed");
        used += entry.skill.cost;
      }
      els.skillSummary.textContent = `${used} / ${SKILL_POINT_LIMIT}`;
    }
  }

  async function revealBuildEntry(entry, candidates, kind) {
    if (!entry.el || !candidates || !candidates.length) return;

    const isSkill = kind === "skill";
    const frames = 4;
    const spinDelay = isSkill ? 55 : 48;

    entry.el.classList.remove("is-pending", "is-revealed");
    entry.el.classList.add("is-cycling");

    for (let i = 0; i < frames; i += 1) {
      const candidate = candidates[Core.pickIndex(candidates.length)];
      entry.nameEl.textContent = candidate.name;
      if (isSkill) entry.badgeEl.textContent = `${candidate.cost}点`;
      await wait(spinDelay);
    }

    if (isSkill) {
      entry.nameEl.textContent = entry.skill.name;
      entry.badgeEl.textContent = `${entry.skill.cost}点`;
    } else {
      entry.nameEl.textContent = entry.selected.name;
      if (entry.selected.type === 3) entry.el.classList.add("is-unique");
    }

    entry.el.classList.remove("is-cycling");
    entry.el.classList.add("is-revealed");
    await wait(isSkill ? 150 : 130);
  }

  async function revealBuild(extras) {
    if (!extras) return;

    if (extras.upgrades && extras.upgrades.entries.length) {
      const entries = extras.upgrades.entries;
      els.drawTitle.textContent = "随机配件中…";
      for (let i = 0; i < entries.length; i += 1) {
        els.drawSub.textContent = `配件 ${i + 1} / ${entries.length}`;
        await revealBuildEntry(entries[i], entries[i].candidates, "upgrade");
        els.upgradeSummary.textContent = `${i + 1} / ${entries.length}`;
        await wait(70);
      }
    }

    if (extras.skills && extras.skills.entries.length) {
      const extrasSkills = extras.skills;
      let used = 0;
      els.drawTitle.textContent = "随机舰长加点中…";
      for (let i = 0; i < extrasSkills.entries.length; i += 1) {
        els.drawSub.textContent = `舰长加点 ${i + 1} / ${extrasSkills.entries.length}`;
        await revealBuildEntry(
          extrasSkills.entries[i],
          extrasSkills.candidates,
          "skill",
        );
        used += extrasSkills.entries[i].skill.cost;
        els.skillSummary.textContent = `${used} / ${SKILL_POINT_LIMIT}`;
        els.drawSub.textContent = `舰长加点 ${i + 1} / ${extrasSkills.entries.length} · 已用 ${used} 点`;
        await wait(70);
      }
      els.skillSummary.textContent = `${extrasSkills.points} / ${SKILL_POINT_LIMIT}`;
    }

    await wait(160);
  }

  function applyShipRarity(ship) {
    const known = Boolean(ship && RARITY_LABELS[ship.rarity]);
    const key = known ? ship.rarity : "Common";
    if (els.shipRarity) {
      applyRarityClass(els.shipRarity, key);
      els.shipRarity.title = known
        ? `浩舰稀有度：${RARITY_LABELS[ship.rarity]}（${ship.rarity}）`
        : "稀有度数据缺失";
    }
    if (els.shipRarityText) {
      els.shipRarityText.textContent = known ? rarityLabel(ship.rarity) : "—";
    }
    if (els.resultCard) {
      if (known) els.resultCard.dataset.rarity = ship.rarity;
      else delete els.resultCard.dataset.rarity;
    }
  }

  function clearShipRarity() {
    if (els.shipRarity) {
      applyRarityClass(els.shipRarity, "Common");
      els.shipRarity.title = "浩舰稀有度";
    }
    if (els.shipRarityText) els.shipRarityText.textContent = "—";
    if (els.resultCard) delete els.resultCard.dataset.rarity;
  }

  function showResult(ship) {
    els.resultCard.classList.remove("is-rolling");
    els.emptyState.hidden = true;
    els.rollingState.hidden = true;
    els.shipView.hidden = false;

    applyShipRarity(ship);
    applyShipCategory(ship);
    els.shipCn.textContent = ship.cn;
    els.shipEn.textContent = ship.en;
    els.shipType.textContent = regionName(ship.type);
    els.shipNation.textContent = nationName(ship.nation);
    els.shipLevel.textContent = levelName(ship.level);
    els.tierRoman.textContent = ROMAN[ship.level] || String(ship.level);
    els.tierNum.textContent = levelName(ship.level);
    els.tierWatermark.textContent = ROMAN[ship.level] || String(ship.level);

    setAbility(els.shipF, els.shipFText, ship.hasF, "有 F 技能", "无 F 技能");
    setAbility(els.shipRadar, els.shipRadarText, ship.hasRadar, "有雷达", "无雷达");

    loadShipImage(ship);
  }

  function announce(ship, extras) {
    if (!els.liveRegion) return;
    const abilities = [
      ship.hasF ? "有 F 技能" : "没有 F 技能",
      ship.hasRadar ? "有雷达" : "没有雷达",
    ].join("，");
    const pieces = [
      `抽取结果：${ship.cn}`,
      categoryLabel(ship.category),
      `稀有度${rarityLabel(ship.rarity)}`,
      `${ship.level} 级${regionName(ship.type)}`,
      nationName(ship.nation),
      abilities,
    ];
    const buildSummary = buildSummaryText(extras);
    if (buildSummary) pieces.push(buildSummary);
    els.liveRegion.textContent = `${pieces.join("，")}。`;
  }

  async function draw() {
    if (!canDrawNow()) return;

    const pool = Core.filterShips(getBaseShips(), readFilters());
    if (!pool.length) return;

    const chosen = pool[Core.pickIndex(pool.length)];
    const streamerOptions = readStreamerOptions();
    const wantsBuild = streamerHasExtras(streamerOptions);
    let extras = null;

    if (prefersReducedMotion) {
      resetBuildBoard();
      showResult(chosen);
      if (wantsBuild) {
        extras = buildDrawExtras(chosen, streamerOptions);
        prepareBuildBoard(extras);
        finalizeBuildBoard(extras);
      }
      announce(chosen, extras);
      return;
    }

    rolling = true;
    lockFilters(true);
    updateAccountControls();
    els.drawBtn.disabled = true;
    els.drawTitle.textContent = "开箱中…";
    els.drawSub.textContent = `正在从 ${pool.length} 艘中抽取`;
    els.drawNote.textContent = "稀有度只做展示，不影响抽取概率。";
    els.resultCard.classList.add("is-rolling");
    els.resultCard.classList.remove("is-landing");
    els.emptyState.hidden = true;
    els.shipView.hidden = true;
    resetBuildBoard();
    els.rollingState.hidden = false;
    if (els.reelTitle) els.reelTitle.textContent = "补给箱开启中";
    if (els.reelSub) els.reelSub.textContent = `从 ${pool.length} 艘中抽取 · 等待落点`;

    // 在滚动动画进行时先把最终结果的大图拉下来，揭晓时更利落。
    const preloader = new Image();
    preloader.src = chosen.imgLarge || chosen.img || "";

    try {
      await animateReel(pool, chosen);
      showResult(chosen);

      if (wantsBuild) {
        extras = buildDrawExtras(chosen, streamerOptions);
        prepareBuildBoard(extras);
        const summary = buildSummaryText(extras);
        els.drawTitle.textContent = "开始随机…";
        els.drawSub.textContent = summary || "主播模式追加抽取";
        els.drawNote.textContent = "正在逐个揭晓；稀有度不影响抽取概率。";
        await wait(450);
        await revealBuild(extras);
      }
    } catch (error) {
      console.error("抽取动画失败，已直接显示结果。", error);
      showResult(chosen);
    } finally {
      rolling = false;
      lockFilters(false);
      updateStreamerControls();
      syncUI({ save: false });
      announce(chosen, extras);
    }
  }

  function onFilterChange(event) {
    if (rolling) return;
    if (!event.target.matches('input[type="checkbox"], input[type="radio"]')) return;
    if (event.target.matches("#streamerMode, #streamerUpgrades, #streamerSkills")) {
      handleStreamerChange();
      return;
    }
    syncUI();
  }

  function onFilterClick(event) {
    if (rolling) return;
    const quick = event.target.closest(
      "button[data-levels], button[data-types], button[data-categories]",
    );
    if (!quick) return;

    if (quick.dataset.levels) {
      const checked = quick.dataset.levels === "all";
      els.levelGrid.querySelectorAll('input[type="checkbox"]').forEach((input) => {
        input.checked = checked;
      });
    }

    if (quick.dataset.types) {
      const checked = quick.dataset.types === "all";
      els.typeGrid.querySelectorAll('input[type="checkbox"]').forEach((input) => {
        input.checked = checked;
      });
    }

    if (quick.dataset.categories) {
      const checked = quick.dataset.categories === "all";
      els.categoryGrid.querySelectorAll('input[type="checkbox"]').forEach((input) => {
        input.checked = checked;
      });
    }

    syncUI();
  }

  function initMeta() {
    if (els.iwarshipVersion) {
      els.iwarshipVersion.textContent = String(META.iwarshipVersion || "").trim() || "—";
    }
    if (META.title) document.title = META.title;
  }

  renderLevels();
  renderTypes();
  renderCategories();
  restoreFilters();
  restoreSelectedServer();
  restoreStreamerOptions();
  updateStreamerControls();
  initMeta();

  els.filters.addEventListener("change", onFilterChange);
  els.filters.addEventListener("click", onFilterClick);
  els.resetBtn.addEventListener("click", () => {
    if (!rolling) resetFilters();
  });
  els.drawBtn.addEventListener("click", draw);

  els.accountForm.addEventListener("submit", handleAccountSubmit);
  els.accountServer.addEventListener("change", handleAccountServerChange);
  els.accountCandidates.addEventListener("click", (event) => {
    if (rolling || accountBusy) return;
    const button = event.target.closest("button.account-candidate");
    if (!button) return;
    chooseCandidate(button.dataset.server, button.dataset.accountId, button.dataset.userName);
  });
  els.accountClear.addEventListener("click", clearAccountMode);
  els.accountCache.addEventListener("click", useCachedAccount);
  if (els.accountSync) {
    els.accountSync.addEventListener("click", (event) => {
      if (
        rolling ||
        accountBusy ||
        els.accountSync.getAttribute("aria-disabled") === "true"
      ) {
        event.preventDefault();
        return;
      }
      setAccountStatus(
        "已打开授权页面。请登录并完成授权；完成后回到本页，再点「读取账号」刷新港口。",
        "info",
      );
    });
  }

  restoreSavedAccount();
  refreshOAuthLink(getSelectedServer());
  // 初始化后先同步界面；不额外写入，避免覆盖用户之前保存的筛选。
  syncUI({ save: false });
})();
