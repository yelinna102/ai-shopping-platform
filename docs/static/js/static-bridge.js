// 纯静态站点适配层：在无 Flask 后端时用 localStorage 购物车 + 本地语义搜索。
// 仅在 build_static.py 生成的页面中加载，Flask 页面不受影响。
(function () {
  "use strict";

  const CART_KEY = "shopping_cart_static";
  const PRODUCTS_URL = `${window.STATIC_BASE || ""}data/products.json`;

  let productsCache = null;
  async function getProducts() {
    if (!productsCache) {
      const response = await fetch(PRODUCTS_URL);
      if (!response.ok) throw new Error("商品数据加载失败");
      productsCache = await response.json();
    }
    return productsCache;
  }

  function readCart() {
    try {
      return JSON.parse(localStorage.getItem(CART_KEY) || "{}");
    } catch (_) {
      return {};
    }
  }

  function writeCart(cart) {
    localStorage.setItem(CART_KEY, JSON.stringify(cart));
  }

  function findProduct(products, id) {
    return products.find((item) => item.id === id) || null;
  }

  function cartSummary(products) {
    const cart = readCart();
    const items = [];
    let total = 0;
    let count = 0;
    Object.keys(cart).forEach((id) => {
      const product = findProduct(products, id);
      const quantity = Number(cart[id]) || 0;
      if (!product || quantity < 1) return;
      const lineTotal = Math.round(product.price * quantity * 100) / 100;
      items.push({
        id: product.id,
        name: product.name,
        price: product.price,
        quantity,
        line_total: lineTotal,
        color: product.color,
        image: product.image || "",
        description: product.description || "",
      });
      total += lineTotal;
      count += quantity;
    });
    return { items, count, total: Math.round(total * 100) / 100 };
  }

  // ---- 本地语义搜索：与 ai_service.py 的规则引擎等价 ----
  const SYNONYM_GROUPS = [
    ["跑步", "慢跑", "晨跑", "跑鞋", "跑步鞋"],
    ["鞋", "鞋子", "运动鞋", "训练鞋", "跑鞋"],
    ["健身", "训练", "锻炼"],
    ["降噪", "隔音", "静音"],
    ["音乐", "听歌", "耳机"],
    ["办公", "工作", "办公室"],
    ["学习", "读书", "学生", "阅读"],
    ["收纳", "整理", "储物"],
    ["充电", "无线充电", "快充"],
    ["保温", "温度", "热水", "饮水"],
    ["加湿", "香薰", "干燥", "卧室"],
    ["投影", "电影", "影院", "影音"],
    ["键盘", "打字", "机械键盘"],
    ["台灯", "护眼", "照明"],
    ["背包", "双肩包", "旅行", "户外"],
    ["椅子", "座椅", "人体工学", "久坐"],
    ["专注", "番茄钟", "计时器"],
  ];
  const STOPWORDS = new Set([
    "适合", "推荐", "我想要", "我想", "有没有", "需要", "一个", "最好", "帮我",
    "找", "买", "的", "了", "吗", "请", "给", "点", "些", "什么", "哪", "款",
    "商品", "东西", "你好", "谢谢", "一下", "比较", "一些",
  ]);

  function normalizeText(text) {
    return String(text)
      .toLowerCase()
      .replace(/[\s,，。！？、；;:："'“”‘’()（）\[\]【】]+/g, " ")
      .trim();
  }

  function localExtract(query) {
    const text = normalizeText(query);
    const keywords = [];
    SYNONYM_GROUPS.forEach((group) => {
      if (group.some((term) => text.includes(term))) keywords.push(group[0]);
    });
    const stopFragments = new Set(
      [...STOPWORDS].filter((word) => word.length >= 2).concat(["的", "了", "用", "吗", "请", "给", "些", "点", "哪"])
    );
    text.split(/\s+/).forEach((token) => {
      const hasStopword = [...stopFragments].some((stop) => token.includes(stop));
      if (token.length >= 2 && !STOPWORDS.has(token) && !hasStopword && !keywords.includes(token)) {
        keywords.push(token);
      }
    });
    if (!keywords.length && text) keywords.push(text);
    return [...new Set(keywords)].slice(0, 8);
  }

  function expandTerms(keywords) {
    const terms = [];
    keywords.forEach((keyword) => {
      terms.push(keyword);
      SYNONYM_GROUPS.forEach((group) => {
        if (group.includes(keyword) || group.some((term) => term.includes(keyword) || keyword.includes(term))) {
          terms.push(...group);
        }
      });
    });
    return [...new Set(terms.filter(Boolean))];
  }

  function charRatio(a, b) {
    // 轻量字符级相似度，对应 Python difflib.SequenceMatcher 的补充打分
    if (!a || !b) return 0;
    const shorter = a.length <= b.length ? a : b;
    const longer = a.length <= b.length ? b : a;
    if (shorter === longer) return 1;
    const window = 8;
    let matched = 0;
    for (let i = 0; i < shorter.length; i += 1) {
      const start = Math.max(0, i - window);
      if (longer.slice(start, start + window * 2 + 1).includes(shorter[i])) matched += 1;
    }
    return (2 * matched) / (a.length + b.length);
  }

  function searchWithRules(query, products) {
    const keywords = localExtract(query);
    const terms = expandTerms(keywords);
    const normalizedQuery = normalizeText(query);
    const matches = [];

    products.forEach((product) => {
      const productKeywords = product.keywords || [];
      const searchable = normalizeText([
        product.name,
        product.category,
        product.description,
        ...(product.highlights || []),
        ...productKeywords,
      ].join(" "));

      let score = 0;
      const hits = [];
      terms.forEach((term) => {
        const count = searchable.split(term).length - 1;
        if (!count) return;
        let weight = productKeywords.includes(term) ? 4 : 2;
        if (String(product.name).includes(term)) weight += 2;
        score += weight * Math.min(count, 3);
        if (!hits.includes(term)) hits.push(term);
      });
      score += Math.round(charRatio(normalizedQuery, searchable.slice(0, 300)) * 12 * 100) / 100;
      if (score < 5) return;

      matches.push({
        id: product.id,
        name: product.name,
        price: product.price,
        category: product.category,
        color: product.color,
        image: product.image || `/placeholder/${product.id}.svg`,
        description: product.description || "",
        sales: product.sales || 0,
        rating: product.rating || 0,
        score: Math.min(99, Math.round(score)),
        reason: hits.slice(0, 3).join("、") || "语义相关",
      });
    });

    matches.sort((a, b) => b.score - a.score || a.price - b.price);
    return {
      query,
      keywords,
      source: "rules",
      total: matches.length,
      matches: matches.slice(0, 6),
    };
  }

  window.staticApi = async function staticApi(url, options = {}) {
    const products = await getProducts();
    const method = (options.method || "GET").toUpperCase();
    let body = {};
    try {
      body = options.body ? JSON.parse(options.body) : {};
    } catch (_) {
      body = {};
    }

    if (url === "/api/cart") {
      if (method === "GET") return cartSummary(products);
      if (method === "DELETE") {
        writeCart({});
        return cartSummary(products);
      }
    }

    if (url === "/api/cart/items" && method === "POST") {
      const id = String(body.product_id || "");
      const product = findProduct(products, id);
      if (!product) throw new Error("商品不存在");
      const quantity = Number.parseInt(body.quantity, 10);
      if (!Number.isFinite(quantity) || quantity < 1) throw new Error("数量至少为 1");
      const cart = readCart();
      cart[id] = Math.min((Number(cart[id]) || 0) + quantity, product.stock || 9999);
      writeCart(cart);
      return cartSummary(products);
    }

    const itemMatch = url.match(/^\/api\/cart\/items\/(.+)$/);
    if (itemMatch) {
      const id = decodeURIComponent(itemMatch[1]);
      if (method === "PUT") {
        const quantity = Number.parseInt(body.quantity, 10);
        if (!Number.isFinite(quantity)) throw new Error("数量必须是整数");
        const product = findProduct(products, id);
        if (!product) throw new Error("商品不存在");
        const cart = readCart();
        if (quantity <= 0) delete cart[id];
        else cart[id] = Math.min(quantity, product.stock || 9999);
        writeCart(cart);
        return cartSummary(products);
      }
      if (method === "DELETE") {
        const cart = readCart();
        delete cart[id];
        writeCart(cart);
        return cartSummary(products);
      }
    }

    if (url === "/api/ai/search" && method === "POST") {
      const query = String(body.query || "").trim();
      if (!query) throw new Error("请输入想找的商品描述");
      return searchWithRules(query, products);
    }

    throw new Error("静态站点不支持该操作");
  };

  // 静态页面上的购物车角标来自预渲染，加载后按本地购物车刷新
  document.addEventListener("DOMContentLoaded", () => {
    getProducts()
      .then((products) => {
        const badge = document.querySelector("#cart-count");
        if (badge) badge.textContent = cartSummary(products).count;
      })
      .catch(() => {});
  });
})();
