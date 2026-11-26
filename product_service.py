"""商品数据源：优先从 DummyJSON 公开 API 实时拉取，失败时回退本地 JSON。

对外保持 load_products() 接口不变，app.py 与 build_static.py 无需关心数据来自哪里。
API 数据会被归一化为项目原有字段结构，并覆盖中文名称、分类与描述。
"""

import json
import os
import time
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOCAL_PRODUCTS_FILE = BASE_DIR / "data" / "products.json"
DUMMYJSON_URL = os.environ.get(
    "DUMMYJSON_URL", "https://dummyjson.com/products?limit=100"
)
CACHE_TTL = int(os.environ.get("DUMMYJSON_CACHE_TTL", "600"))

CACHE = {"products": None, "fetched_at": 0.0, "source": "local"}

CATEGORY_CN = {
    "beauty": "美妆个护",
    "fragrances": "香水香氛",
    "furniture": "家居家具",
    "groceries": "食品生鲜",
    "home-decoration": "家居装饰",
    "kitchen-accessories": "厨房用品",
    "laptops": "数码电子",
    "mens-shirts": "男士服饰",
    "mens-shoes": "运动户外",
    "mens-watches": "钟表配饰",
    "mobile-accessories": "数码电子",
    "smartphones": "数码电子",
    "vehicle": "汽车用品",
    "sports-accessories": "运动户外",
    "tops": "服饰穿搭",
    "womens-dresses": "服饰穿搭",
    "womens-bags": "服饰穿搭",
    "womens-jewellery": "服饰穿搭",
    "womens-shoes": "服饰穿搭",
    "womens-watches": "钟表配饰",
    "sunglasses": "服饰穿搭",
}

# 长词组优先，避免短词先被替换导致中文被拆散。
PHRASE_CN = {
    "calvin klein": "卡尔文·克莱恩",
    "essence mascara lash princess": "Essence 公主睫毛膏",
    "eyeshadow palette with mirror": "带镜眼影盘",
    "powder canister": "散粉罐",
    "red lipstick": "红色口红",
    "red nail polish": "红色指甲油",
    "chanel coco noir": "香奈儿可可小姐黑",
    "dior j'adore": "迪奥真我",
    "dolce shine": "杜嘉班纳 Shine",
    "gucci bloom": "古驰 Bloom",
    "eau de": "淡香水",
    "annibale colombo bed": "Annibale Colombo 床",
    "annibale colombo sofa": "Annibale Colombo 沙发",
    "bedside table african cherry": "非洲樱桃木床头柜",
    "knoll saarinen executive conference chair": "Knoll Saarinen 办公椅",
    "wooden bathroom sink with mirror": "木质浴室洗手盆带镜",
    "decoration swing": "装饰秋千",
    "family tree photo frame": "家庭树相框",
    "house showpiece plant": "室内观赏植物",
    "plant pot": "花盆",
    "table lamp": "台灯",
    "beef steak": "牛排",
    "cat food": "猫粮",
    "chicken meat": "鸡肉",
    "cooking oil": "食用油",
    "dog food": "狗粮",
    "fish steak": "鱼排",
    "green bell pepper": "青椒",
    "green chili pepper": "青辣椒",
    "honey jar": "蜂蜜罐",
    "ice cream": "冰淇淋",
    "red onions": "红洋葱",
    "soft drinks": "软饮料",
    "tissue paper box": "纸巾盒",
    "nescafe coffee": "雀巢咖啡",
    "protein powder": "蛋白粉",
    "bamboo spatula": "竹制锅铲",
    "black aluminium cup": "黑色铝杯",
    "black whisk": "黑色打蛋器",
    "boxed blender": "盒装搅拌机",
    "carbon steel wok": "碳钢炒锅",
    "chopping board": "砧板",
    "citrus squeezer": "柑橘榨汁器",
    "egg slicer": "切蛋器",
    "electric stove": "电炉灶",
    "fine mesh strainer": "细网滤勺",
    "hand blender": "手持搅拌器",
    "ice cube tray": "冰格模具",
    "kitchen sieve": "厨房滤网",
    "lunch box": "便当盒",
    "microwave oven": "微波炉",
    "mug tree stand": "马克杯架",
    "silver pot with glass cap": "带玻璃盖银锅",
    "slotted turner": "漏铲",
    "spice rack": "香料架",
    "wooden rolling pin": "木质擀面杖",
    "yellow peeler": "黄色削皮器",
    "apple macbook pro": "苹果 MacBook Pro",
    "asus zenbook pro": "华硕 Zenbook Pro",
    "huawei matebook": "华为 MateBook",
    "lenovo yoga": "联想 Yoga",
    "dell xps": "戴尔 XPS",
    "blue & black check shirt": "蓝黑格纹衬衫",
    "gigabyte aorus men tshirt": "技嘉 Aorus 男士 T 恤",
    "man plaid shirt": "男士格纹衬衫",
    "man short sleeve shirt": "男士短袖衬衫",
    "men check shirt": "男士格纹衬衫",
    "nike air jordan 1": "耐克 Air Jordan 1",
    "nike baseball cleats": "耐克棒球钉鞋",
    "puma future rider trainers": "彪马 Future Rider 运动鞋",
    "sports sneakers off white & red": "米白红运动鞋",
    "sports sneakers off white red": "米白红运动鞋",
    "brown leather belt watch": "棕色皮带手表",
    "longines master collection": "浪琴名匠系列",
    "rolex cellini date black dial": "劳力士 Cellini 黑盘日历",
    "rolex cellini moonphase": "劳力士 Cellini 月相",
    "rolex datejust": "劳力士日志型",
    "rolex submariner watch": "劳力士潜航者",
    "amazon echo plus": "亚马逊 Echo Plus",
    "apple airpods": "苹果 AirPods",
}

WORD_CN = {
    "apple": "苹果",
    "nike": "耐克",
    "puma": "彪马",
    "chanel": "香奈儿",
    "dior": "迪奥",
    "gucci": "古驰",
    "huawei": "华为",
    "lenovo": "联想",
    "asus": "华硕",
    "dell": "戴尔",
    "rolex": "劳力士",
    "longines": "浪琴",
    "amazon": "亚马逊",
    "red": "红色",
    "black": "黑色",
    "green": "绿色",
    "yellow": "黄色",
    "blue": "蓝色",
    "white": "白色",
    "brown": "棕色",
    "silver": "银色",
    "wooden": "木质",
    "leather": "皮革",
    "steel": "钢制",
    "bamboo": "竹制",
    "glass": "玻璃",
    "electric": "电动",
    "sports": "运动",
    "men": "男士",
    "man": "男士",
    "women": "女士",
    "watch": "手表",
    "shirt": "衬衫",
    "tshirt": "T 恤",
    "shoes": "鞋",
    "sneakers": "运动鞋",
    "trainers": "训练鞋",
    "laptop": "笔记本电脑",
    "phone": "手机",
    "mascara": "睫毛膏",
    "lipstick": "口红",
    "powder": "粉",
    "cream": "面霜",
    "lotion": "乳液",
    "serum": "精华",
    "milk": "牛奶",
    "juice": "果汁",
    "water": "饮用水",
    "coffee": "咖啡",
    "rice": "大米",
    "honey": "蜂蜜",
    "cheese": "奶酪",
    "oil": "油",
    "meat": "肉类",
    "chicken": "鸡肉",
    "beef": "牛肉",
    "fish": "鱼肉",
    "strawberry": "草莓",
    "kiwi": "猕猴桃",
    "lemon": "柠檬",
    "potatoes": "土豆",
    "onions": "洋葱",
    "mug": "马克杯",
    "cup": "杯子",
    "plate": "盘子",
    "bowl": "碗",
    "spoon": "勺子",
    "fork": "叉子",
    "knife": "刀",
    "pan": "平底锅",
    "pot": "锅",
    "tray": "托盘",
    "chair": "椅子",
    "bed": "床",
    "sofa": "沙发",
    "table": "桌子",
    "lamp": "灯",
    "mirror": "镜子",
    "plant": "植物",
    "frame": "相框",
    "box": "盒",
    "bag": "包",
    "case": "保护壳",
    "charger": "充电器",
    "cable": "数据线",
    "earbuds": "耳机",
    "headphones": "耳机",
    "speaker": "音箱",
}

PALETTE = [
    "#6366f1", "#8b5cf6", "#ec4899", "#f59e0b", "#10b981",
    "#0ea5e9", "#ef4444", "#14b8a6", "#a855f7", "#f97316",
]


def _translate_title(title):
    """把英文标题按词组 + 单词映射成中文，未命中部分保留原文。"""
    result = str(title or "").strip()
    lowered = result.lower()
    replacements = []
    for phrase, cn in PHRASE_CN.items():
        start = 0
        while True:
            index = lowered.find(phrase, start)
            if index == -1:
                break
            replacements.append((index, len(phrase), cn))
            start = index + len(phrase)
    # 词组优先，处理重叠时保留更长的命中。
    replacements.sort(key=lambda x: (x[0], -x[1]))
    merged = []
    for index, length, cn in replacements:
        if merged and index < merged[-1][0] + merged[-1][1]:
            continue
        merged.append((index, length, cn))
    if merged:
        parts = []
        cursor = 0
        for index, length, cn in merged:
            parts.append(result[cursor:index])
            parts.append(cn)
            cursor = index + length
        parts.append(result[cursor:])
        result = "".join(parts)

    def replace_word(match):
        word = match.group(0)
        return WORD_CN.get(word.lower(), word)

    import re

    result = re.sub(r"[A-Za-z][A-Za-z'&-]*", replace_word, result)
    result = re.sub(r"\s+", " ", result).strip()
    return result or str(title or "未命名商品")


def translate_tag(tag):
    """把 API 标签转成简短中文，未命中时保留原文。"""
    text = str(tag or "").strip()
    return WORD_CN.get(text.lower(), text)


def normalize_product(raw):
    """把 DummyJSON 商品结构转换成项目统一结构。"""
    product_id = str(raw.get("id", ""))
    category_key = str(raw.get("category", "")).lower()
    category_cn = CATEGORY_CN.get(category_key, raw.get("category", "其他商品"))
    title = str(raw.get("title", ""))
    name = _translate_title(title)
    tags = raw.get("tags") or []
    brand = str(raw.get("brand") or "").strip()
    keywords = list(tags)
    for value in (title, brand, category_key, category_cn):
        if value and value not in keywords:
            keywords.append(value)

    image = raw.get("thumbnail") or ""
    images = raw.get("images") or []
    image_large = images[0] if images else image
    description_cn = (
        f"{name}，属于{category_cn}分类。"
        + (f"品牌：{brand}。" if brand else "")
        + (f"特色：{'、'.join(tags[:4])}。" if tags else "")
        + "商品信息与图片来自 DummyJSON 公开电商接口。"
    )

    numeric_id = int(product_id) if product_id.isdigit() else 0
    return {
        "id": product_id,
        "name": name,
        "title_en": title,
        "category": category_cn,
        "category_key": category_key,
        "price": float(raw.get("price") or 0),
        "image": image,
        "image_large": image_large,
        "image_keyword": category_key,
        "image_source_url": image,
        "description": description_cn,
        "description_en": str(raw.get("description") or ""),
        "keywords": keywords,
        "brand": brand,
        "tags": tags,
        "badge": "API 实拍" if numeric_id % 4 == 0 else "真实商品",
        "highlights": [translate_tag(tag) for tag in tags[:4]] or [
            f"分类：{category_cn}",
            "来自 DummyJSON 公开电商接口",
        ],
        "sales": 100 + (numeric_id * 37) % 900,
        "rating": float(raw.get("rating") or 0),
        "stock": int(raw.get("stock") or 0),
        "color": PALETTE[numeric_id % len(PALETTE)],
    }


def _load_local_products():
    with LOCAL_PRODUCTS_FILE.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def fetch_products(force=False):
    """拉取商品；命中缓存则复用，失败时回退本地 JSON。"""
    now = time.time()
    if (
        not force
        and CACHE["products"] is not None
        and now - CACHE["fetched_at"] < CACHE_TTL
    ):
        return CACHE["products"]

    try:
        request = urllib.request.Request(
            DUMMYJSON_URL,
            headers={"User-Agent": "AI-Shopping-Demo/1.0 (+local)"},
        )
        with urllib.request.urlopen(request, timeout=12) as response:
            payload = json.load(response)
        raw_products = payload.get("products") or []
        products = [normalize_product(item) for item in raw_products]
        if not products:
            raise ValueError("API 未返回商品")
        CACHE.update(products=products, fetched_at=now, source="dummyjson")
    except Exception:
        CACHE.update(products=_load_local_products(), fetched_at=now, source="local")

    return CACHE["products"]


def load_products():
    """兼容原有调用：返回当前可用的商品列表。"""
    return fetch_products()


def catalog_status():
    """返回数据源状态，便于排查 API 是否可用。"""
    products = fetch_products()
    return {
        "source": CACHE["source"],
        "count": len(products),
        "fetched_at": CACHE["fetched_at"],
        "url": DUMMYJSON_URL,
    }
