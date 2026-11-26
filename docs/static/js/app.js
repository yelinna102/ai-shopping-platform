// AI 智能导购平台 - 前端购物车交互

const $ = (selector) => document.querySelector(selector);

// 静态站点位于仓库子路径时，站内资源与链接必须使用相对路径。
function staticPath(path) {
  const clean = String(path).replace(/^\/+/, "");
  if (window.STATIC_SITE) return `${window.STATIC_BASE || ""}${clean}`;
  return `/${clean}`;
}

function productUrl(id) {
  const encoded = encodeURIComponent(id);
  return window.STATIC_SITE
    ? `${window.STATIC_BASE || ""}product/${encoded}/`
    : `/product/${encoded}`;
}

// 简单英文词映射：后端已生成中文，这里兜底处理 API 原文中残留的英文。
const CN_WORD_MAP = {
  apple: "苹果", nike: "耐克", puma: "彪马", chanel: "香奈儿", dior: "迪奥",
  gucci: "古驰", huawei: "华为", lenovo: "联想", asus: "华硕", dell: "戴尔",
  rolex: "劳力士", longines: "浪琴", amazon: "亚马逊", calvin: "卡尔文",
  klein: "克莱恩", red: "红色", black: "黑色", green: "绿色", yellow: "黄色",
  blue: "蓝色", white: "白色", brown: "棕色", silver: "银色", wooden: "木质",
  leather: "皮革", steel: "钢制", bamboo: "竹制", glass: "玻璃", electric: "电动",
  sports: "运动", men: "男士", man: "男士", women: "女士", watch: "手表",
  shirt: "衬衫", tshirt: "T 恤", shoes: "鞋", sneakers: "运动鞋",
  trainers: "训练鞋", laptop: "笔记本电脑", phone: "手机", mascara: "睫毛膏",
  lipstick: "口红", powder: "粉", cream: "面霜", lotion: "乳液", serum: "精华",
  milk: "牛奶", juice: "果汁", water: "饮用水", coffee: "咖啡", rice: "大米",
  honey: "蜂蜜", oil: "油", meat: "肉类", chicken: "鸡肉", beef: "牛肉",
  fish: "鱼肉", strawberry: "草莓", kiwi: "猕猴桃", lemon: "柠檬",
  potatoes: "土豆", onions: "洋葱", mug: "马克杯", cup: "杯子", plate: "盘子",
  bowl: "碗", spoon: "勺子", fork: "叉子", knife: "刀", pan: "平底锅",
  pot: "锅", tray: "托盘", chair: "椅子", bed: "床", sofa: "沙发",
  table: "桌子", lamp: "灯", mirror: "镜子", plant: "植物", frame: "相框",
  box: "盒", bag: "包", case: "保护壳", charger: "充电器", cable: "数据线",
  earbuds: "耳机", headphones: "耳机", speaker: "音箱", blender: "搅拌机",
  whisk: "打蛋器", spatula: "锅铲", wok: "炒锅", stove: "炉灶",
};

function translateEnglish(text) {
  return String(text).replace(/[A-Za-z][A-Za-z'&-]*/g, (word) => {
    return CN_WORD_MAP[word.toLowerCase()] || word;
  });
}

function translateTextNodes(node) {
  if (node.nodeType === Node.TEXT_NODE) {
    const next = translateEnglish(node.nodeValue);
    if (next !== node.nodeValue) node.nodeValue = next;
    return;
  }
  Array.from(node.childNodes || []).forEach(translateTextNodes);
}

function applyCnTranslations(root = document) {
  const selectors = [
    ".product-name", ".product-desc", ".product-category", ".cart-item-name",
    ".cart-item-desc", ".product-description", ".ai-result-summary",
  ];
  root.querySelectorAll(selectors).forEach(translateTextNodes);
}

async function api(url, options = {}) {
  // 纯静态环境（GitHub Pages）没有后端 API，交给静态适配层处理
  if (window.STATIC_SITE && typeof window.staticApi === "function") {
    return window.staticApi(url, options);
  }
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    let message = "请求失败，请稍后重试";
    try {
      const body = await response.json();
      if (body.error) message = body.error;
    } catch (_) {
      // 非 JSON 响应时保留默认提示
    }
    throw new Error(message);
  }
  return response.json();
}

function formatPrice(value) {
  return Number(value).toFixed(2);
}

function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = String(value);
  return div.innerHTML;
}

function updateCartCount(count) {
  const badge = $("#cart-count");
  if (badge) badge.textContent = count;
}

let toastTimer;
function showToast(message) {
  const toast = $("#toast");
  if (!toast) return;
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 1800);
}

async function addToCart(productId, quantity = 1) {
  try {
    const data = await api("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ product_id: productId, quantity }),
    });
    updateCartCount(data.count);
    showToast(`已加入购物车，当前共 ${data.count} 件`);
  } catch (error) {
    showToast(error.message);
  }
}

async function loadCart() {
  try {
    const data = await api("/api/cart");
    renderCart(data);
    updateCartCount(data.count);
  } catch (error) {
    showToast(error.message);
  }
}

function renderCart(data) {
  const container = $("#cart-items");
  const empty = $("#cart-empty");
  const layout = $("#cart-layout");
  const summary = $("#cart-summary");
  if (!container || !empty || !layout || !summary) return;

  if (!data.items.length) {
    container.innerHTML = "";
    empty.hidden = false;
    layout.hidden = true;
    return;
  }

  empty.hidden = true;
  layout.hidden = false;

  container.innerHTML = data.items.map((item) => `
    <div class="cart-item" data-id="${escapeHtml(item.id)}" data-quantity="${item.quantity}">
      <img src="${escapeHtml(item.image)}" data-product-id="${escapeHtml(item.id)}" alt="${escapeHtml(item.name)} 商品图片">
      <div>
        <div class="cart-item-name">${escapeHtml(item.name)}</div>
        <div class="cart-item-unit">单价 ¥${formatPrice(item.price)}</div>
        <div class="cart-item-desc">${escapeHtml(item.description)}</div>
      </div>
      <div class="cart-item-actions">
        <div class="cart-qty">
          <button type="button" data-action="decrease" aria-label="减少数量">−</button>
          <span>${item.quantity}</span>
          <button type="button" data-action="increase" aria-label="增加数量">+</button>
        </div>
        <button type="button" class="text-button" data-action="remove">移除</button>
      </div>
      <div class="cart-item-total">¥${formatPrice(item.line_total)}</div>
    </div>
  `).join("");
  applyCnTranslations(container);

  $("#subtotal").textContent = formatPrice(data.total);
  $("#total").textContent = formatPrice(data.total);
}

async function changeQuantity(id, quantity) {
  try {
    const data = await api(`/api/cart/items/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify({ quantity }),
    });
    updateCartCount(data.count);
    renderCart(data);
  } catch (error) {
    showToast(error.message);
  }
}

async function removeItem(id) {
  try {
    const data = await api(`/api/cart/items/${encodeURIComponent(id)}`, { method: "DELETE" });
    updateCartCount(data.count);
    renderCart(data);
    showToast("商品已移除");
  } catch (error) {
    showToast(error.message);
  }
}

let originalProductsSubtitle = "";
let aiCurrentData = null;
let aiVisibleCount = 0;
const AI_PAGE_SIZE = 20;

function aiResultCard(item) {
  return `
    <article class="product-card">
      <a class="product-image-link" href="${productUrl(item.id)}">
        <img class="product-image" src="${escapeHtml(item.image)}"
             data-product-id="${escapeHtml(item.id)}" alt="${escapeHtml(item.name)} 商品图片" loading="lazy">
      </a>
      <div class="product-card-body">
        <span class="product-category">匹配度 ${item.score} · ${escapeHtml(item.reason)}</span>
        <h3 class="product-name">
          <a href="${productUrl(item.id)}">${escapeHtml(item.name)}</a>
        </h3>
        <p class="product-desc">${escapeHtml(item.description)}</p>
        <div class="product-meta">已售 ${item.sales} · ${item.rating} 分</div>
        <div class="product-card-footer">
          <span class="price">¥${formatPrice(item.price)}</span>
          <button class="btn btn-primary btn-sm" type="button"
                  data-add-to-cart="${escapeHtml(item.id)}">加入购物车</button>
        </div>
      </div>
    </article>
  `;
}

function drawAiResults() {
  const results = $("#ai-results");
  if (!results || !aiCurrentData) return;
  const shown = aiCurrentData.matches.slice(0, aiVisibleCount);
  results.innerHTML = `
    <div class="ai-result-summary">为你找到 <strong>${aiCurrentData.total}</strong> 件相关商品，当前展示 ${aiVisibleCount} 件</div>
    <div class="product-grid">${shown.map(aiResultCard).join("")}</div>
    ${aiVisibleCount < aiCurrentData.matches.length
      ? '<button class="btn btn-ghost ai-more" type="button">显示更多（每次 20 件）</button>'
      : ""}
  `;
  applyCnTranslations(results);
  const more = results.querySelector(".ai-more");
  if (more) {
    more.addEventListener("click", () => {
      aiVisibleCount = Math.min(aiVisibleCount + AI_PAGE_SIZE, aiCurrentData.matches.length);
      drawAiResults();
    });
  }
}

function renderAiResults(data) {
  const results = $("#ai-results");
  const grid = $("#products-grid");
  const info = $("#ai-search-info");
  const subtitle = $("#products-subtitle");
  if (!results || !grid || !info) return;

  const sourceLabel = data.source === "llm" ? "大模型 API" : "本地语义引擎";
  info.textContent = `识别关键词：${data.keywords.join("、") || "无"} · 匹配方式：${sourceLabel}`;
  info.hidden = false;
  grid.hidden = true;
  results.hidden = false;
  aiCurrentData = data;
  aiVisibleCount = Math.min(AI_PAGE_SIZE, data.matches.length);

  if (!data.matches.length) {
    results.innerHTML = '<div class="ai-empty">没有找到相关商品，换个描述试试吧。</div>';
    if (subtitle) subtitle.textContent = `“${data.query}” 未找到相关商品`;
    return;
  }

  if (subtitle) subtitle.textContent = `AI 为“${data.query}”找到的相关商品`;
  drawAiResults();
}

function resetAiResults() {
  const results = $("#ai-results");
  const grid = $("#products-grid");
  const info = $("#ai-search-info");
  const subtitle = $("#products-subtitle");
  if (!results || !grid || !info) return;
  results.hidden = true;
  results.innerHTML = "";
  grid.hidden = false;
  info.hidden = true;
  aiCurrentData = null;
  aiVisibleCount = 0;
  if (subtitle) subtitle.textContent = originalProductsSubtitle;
}

async function runAiSearch(query) {
  try {
    const data = await api("/api/ai/search", {
      method: "POST",
      body: JSON.stringify({ query }),
    });
    renderAiResults(data);
  } catch (error) {
    showToast(error.message);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  // 真实图片加载失败时自动切换本地兜底图，避免出现 404 裂图
  document.addEventListener("error", (event) => {
    const img = event.target;
    if (!img || img.tagName !== "IMG" || img.dataset.fallbackApplied) return;
    const productId = img.dataset.productId;
    if (!productId) return;
    img.dataset.fallbackApplied = "1";
    img.src = staticPath(`placeholder/${encodeURIComponent(productId)}.svg`);
  }, true);

  const subtitle = $("#products-subtitle");
  originalProductsSubtitle = subtitle ? subtitle.textContent : "";

  // AI 智能导购搜索
  const aiForm = $("#ai-search-form");
  if (aiForm) {
    aiForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const input = $("#ai-search-input");
      const query = input ? input.value.trim() : "";
      if (!query) {
        showToast("请输入想找的商品描述");
        return;
      }
      runAiSearch(query);
    });
  }

  const aiReset = $("#ai-search-reset");
  if (aiReset) {
    aiReset.addEventListener("click", () => {
      const input = $("#ai-search-input");
      if (input) input.value = "";
      resetAiResults();
    });
  }

  // 列表页 / 详情页 / AI 搜索结果：加入购物车（事件委托，兼容动态渲染的卡片）
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-add-to-cart]");
    if (!button) return;
    let quantity = 1;
    if (button.dataset.useQuantity) {
      const input = $("#qty-input");
      quantity = parseInt(input ? input.value : "1", 10);
      if (!Number.isFinite(quantity) || quantity < 1) {
        showToast("请输入有效的购买数量");
        return;
      }
    }
    addToCart(button.dataset.addToCart, quantity);
  });

  // 详情页：数量加减
  document.querySelectorAll("[data-qty-change]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = $("#qty-input");
      if (!input) return;
      const next = parseInt(input.value, 10) + Number(button.dataset.qtyChange);
      const max = parseInt(input.max, 10) || 9999;
      input.value = Math.min(Math.max(next, 1), max);
    });
  });

  // 购物车页：事件委托处理数量变化与移除
  const cartItems = $("#cart-items");
  if (cartItems) {
    cartItems.addEventListener("click", (event) => {
      const button = event.target.closest("[data-action]");
      if (!button) return;
      const row = button.closest("[data-id]");
      if (!row) return;

      const id = row.dataset.id;
      const quantity = parseInt(row.dataset.quantity, 10);
      const action = button.dataset.action;

      if (action === "increase") changeQuantity(id, quantity + 1);
      else if (action === "decrease") {
        if (quantity <= 1) removeItem(id);
        else changeQuantity(id, quantity - 1);
      } else if (action === "remove") removeItem(id);
    });
    loadCart();
  }

  // 清空购物车
  const clearButton = $("#clear-cart");
  if (clearButton) {
    clearButton.addEventListener("click", async () => {
      try {
        const data = await api("/api/cart", { method: "DELETE" });
        updateCartCount(data.count);
        renderCart(data);
        showToast("购物车已清空");
      } catch (error) {
        showToast(error.message);
      }
    });
  }

  // 结算按钮（演示占位）
  const checkoutButton = $("#checkout-btn");
  if (checkoutButton) {
    checkoutButton.addEventListener("click", () => {
      showToast("演示项目：结算功能暂未接入支付");
    });
  }

  // Banner 轮播：纯 HTML/CSS 切换，这里只负责定时切换 radio。
  const bannerRadios = document.querySelectorAll('input[name="banner-slide"]');
  if (bannerRadios.length > 1) {
    let bannerIndex = 0;
    window.setInterval(() => {
      bannerIndex = (bannerIndex + 1) % bannerRadios.length;
      bannerRadios[bannerIndex].checked = true;
    }, 5000);
  }

  // Banner 搜索框复用首页 AI 导购逻辑。
  const bannerForm = $("#banner-search-form");
  if (bannerForm) {
    bannerForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const input = $("#banner-search-input");
      const query = input ? input.value.trim() : "";
      if (!query) {
        showToast("请输入想找的商品描述");
        return;
      }
      const mainInput = $("#ai-search-input");
      if (mainInput) mainInput.value = query;
      const productsSection = $("#products");
      if (productsSection) productsSection.scrollIntoView({ behavior: "smooth" });
      runAiSearch(query);
    });
  }

  applyCnTranslations(document);
});
