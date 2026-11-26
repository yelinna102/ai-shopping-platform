"""AI 导购服务：关键词提取、语义匹配与同类商品推荐。

默认使用本地规则引擎（同义词扩展 + 加权语义打分），无需外部依赖。
如需接入大模型，只需在环境变量中配置：

    AI_LLM_API_URL   OpenAI 兼容的 chat/completions 地址
    AI_LLM_API_KEY   大模型 API Key
    AI_LLM_MODEL     模型名称，默认 gpt-4o-mini

配置后 extract_keywords() 会优先调用大模型做意图/关键词提取；
调用失败或超时会自动降级到本地规则，不影响网站运行。
"""

import json
import os
import re
import urllib.request
from difflib import SequenceMatcher

# 同义词组：每组第一个词作为标准化后的概念词
SYNONYM_GROUPS = [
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
    ["腕表", "手表", "钟表", "watch"],
    ["手机", "智能手机", "phone", "iphone"],
    ["平板", "ipad", "tablet"],
    ["香水", "香氛", "美妆", "护肤", "化妆品"],
    ["摩托车", "机车", "motorcycle"],
    ["手提包", "双肩包", "背包", "女包"],
    ["太阳镜", "墨镜", "眼镜"],
    ["球类", "网球", "篮球", "橄榄球", "棒球", "运动器材"],
]

STOPWORDS = {
    "适合", "推荐", "我想要", "我想", "有没有", "需要", "一个", "最好", "帮我",
    "找", "买", "的", "了", "吗", "请", "给", "点", "些", "什么", "哪", "款",
    "商品", "东西", "你好", "谢谢", "一下", "比较", "一些",
}


def _normalize(text):
    """统一大小写并去除标点，便于中英文混合匹配。"""
    return re.sub(r"[\s,，。！？、；;:：\"'“”‘’()（）\[\]【】]+", " ", str(text).lower()).strip()


def _call_llm_extract(query):
    """调用 OpenAI 兼容的大模型接口提取关键词；未配置或失败时返回 None。"""
    api_url = os.environ.get("AI_LLM_API_URL", "").strip()
    api_key = os.environ.get("AI_LLM_API_KEY", "").strip()
    if not api_url or not api_key:
        return None

    model = os.environ.get("AI_LLM_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是电商导购助手。请从用户描述中提取用于商品检索的核心关键词。"
                    "只输出 JSON，格式为 {\"keywords\": [\"关键词1\", \"关键词2\"]}，"
                    "最多 6 个，不要解释。"
                ),
            },
            {"role": "user", "content": query},
        ],
    }
    request = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=6) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"].strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
        parsed = json.loads(content)
        keywords = parsed.get("keywords", [])
        if isinstance(keywords, list):
            cleaned = [str(k).strip() for k in keywords if str(k).strip()][:8]
            if cleaned:
                return cleaned
    except Exception:
        # 网络异常、格式异常一律降级到本地规则
        return None
    return None


def _local_extract(query):
    """本地关键词提取：同义词归一化 + 去停用词。"""
    text = _normalize(query)
    keywords = []

    for group in SYNONYM_GROUPS:
        if any(term in text for term in group):
            keywords.append(group[0])

    for token in re.split(r"\s+", text):
        # 跳过短停用词、已提取概念，以及包含“适合/推荐”等修饰语的长句
        stop_fragments = {s for s in STOPWORDS if len(s) >= 2} | {
            "的", "了", "用", "吗", "请", "给", "些", "点", "哪"
        }
        has_stopword = any(stop in token for stop in stop_fragments)
        if (
            len(token) >= 2
            and token not in STOPWORDS
            and not has_stopword
            and token not in keywords
        ):
            keywords.append(token)

    if not keywords:
        keywords = [text] if text else []
    return list(dict.fromkeys(keywords))[:8]


def extract_keywords(query):
    """返回 (关键词列表, 来源)，来源为 'llm' 或 'rules'。"""
    llm_keywords = _call_llm_extract(query)
    if llm_keywords:
        return llm_keywords, "llm"
    return _local_extract(query), "rules"


def _expand_terms(keywords):
    """把关键词扩展成同义词集合，提升模糊描述的召回率。"""
    terms = []
    for keyword in keywords:
        terms.append(keyword)
        for group in SYNONYM_GROUPS:
            if keyword in group or any(t in keyword or keyword in t for t in group):
                terms.extend(group)
    return list(dict.fromkeys(t for t in terms if t))


def semantic_search(query, products, limit=6):
    """根据模糊描述返回语义相关商品，按相关度降序。"""
    keywords, source = extract_keywords(query)
    terms = _expand_terms(keywords)
    normalized_query = _normalize(query)
    matches = []

    for product in products:
        product_keywords = product.get("keywords", [])
        searchable = _normalize(" ".join([
            product["name"],
            product["category"],
            product["description"],
            " ".join(product.get("highlights", [])),
            " ".join(product_keywords),
        ]))

        score = 0.0
        hits = []
        for term in terms:
            count = searchable.count(term)
            if not count:
                continue
            weight = 4 if term in product_keywords else 2
            if term in product["name"]:
                weight += 2
            score += weight * min(count, 3)
            if term not in hits:
                hits.append(term)

        # 字符级相似度作为轻量语义补充
        score += round(SequenceMatcher(None, normalized_query, searchable[:300]).ratio() * 12, 2)

        # 过滤仅由字符级相似度产生的弱相关结果
        if score < 5:
            continue

        matches.append({
            "id": product["id"],
            "name": product["name"],
            "price": product["price"],
            "category": product["category"],
            "color": product["color"],
            "image": product.get("image", f"/placeholder/{product['id']}.svg"),
            "description": product.get("description", ""),
            "sales": product.get("sales", 0),
            "rating": product.get("rating", 0),
            "score": min(99, int(round(score))),
            "reason": "、".join(hits[:3]) or "语义相关",
        })

    matches.sort(key=lambda item: (-item["score"], item["price"]))
    return {
        "query": query,
        "keywords": keywords,
        "source": source,
        "total": len(matches),
        "matches": matches[:limit],
    }


def recommend_similar(product, products, limit=3):
    """优先返回同分类商品；不足时用关键词相似度补足。"""
    candidates = [
        item for item in products
        if item.get("category") == product.get("category") and item["id"] != product["id"]
    ]

    def similarity(item):
        shared = len(set(product.get("keywords", [])) & set(item.get("keywords", [])))
        price_closeness = 1 / (1 + abs(product["price"] - item["price"]) / 1000.0)
        return shared, price_closeness

    candidates.sort(key=similarity, reverse=True)

    if len(candidates) < limit:
        remaining = [
            item for item in products
            if item["id"] != product["id"] and item not in candidates
        ]
        remaining.sort(key=similarity, reverse=True)
        candidates.extend(remaining[: limit - len(candidates)])

    return candidates[:limit]
