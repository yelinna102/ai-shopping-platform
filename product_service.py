"""商品数据源：优先从 DummyJSON 公开 API 实时拉取，失败时回退本地 JSON。

对外保持 load_products() 接口不变，app.py 与 build_static.py 无需关心数据来自哪里。
API 数据会被归一化为项目原有字段结构，并覆盖中文名称、分类与描述。
"""

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote

from pypinyin import lazy_pinyin

BASE_DIR = Path(__file__).resolve().parent
LOCAL_PRODUCTS_FILE = BASE_DIR / "data" / "products.json"
DUMMYJSON_URL = os.environ.get(
    "DUMMYJSON_URL", "https://dummyjson.com/products?limit=0"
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
    "tablets": "数码电子",
    "skin-care": "美妆个护",
    "motorcycle": "摩托车",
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
    "apple airpods max silver": "苹果 AirPods Max 银色",
    "apple airpower wireless charger": "苹果 AirPower 无线充电器",
    "apple homepod mini cosmic grey": "苹果 HomePod Mini 深空灰",
    "apple iphone charger": "苹果 iPhone 充电器",
    "apple magsafe battery pack": "苹果 MagSafe 电池包",
    "apple watch series 4 gold": "苹果 Watch Series 4 金色",
    "beats flex wireless earphones": "Beats Flex 无线耳机",
    "iphone 12 silicone case with magsafe plum": "iPhone 12 MagSafe 硅胶保护壳 梅子色",
    "selfie lamp with iphone": "iPhone 自拍补光灯",
    "selfie stick monopod": "自拍杆",
    "tv studio camera pedestal": "演播室摄像机三脚架",
    "generic motorcycle": "通用摩托车",
    "scooter motorcycle": "踏板摩托车",
    "sportbike motorcycle": "运动摩托车",
    "attitude super leaves hand soap": "Attitude 洗手液",
    "olay ultra moisture shea butter body wash": "玉兰油乳木果滋润沐浴露",
    "vaseline men body and face lotion": "凡士林男士面部身体乳",
    "iphone 5s": "苹果 iPhone 5s",
    "iphone 6": "苹果 iPhone 6",
    "iphone 13 pro": "苹果 iPhone 13 Pro",
    "iphone x": "苹果 iPhone X",
    "samsung galaxy s7": "三星 Galaxy S7",
    "samsung galaxy s8": "三星 Galaxy S8",
    "samsung galaxy s10": "三星 Galaxy S10",
    "samsung galaxy tab s8 plus grey": "三星 Galaxy Tab S8+ 灰色",
    "samsung galaxy tab white": "三星 Galaxy Tab 白色",
    "american football": "橄榄球",
    "baseball ball": "棒球",
    "baseball glove": "棒球手套",
    "basketball rim": "篮球框",
    "cricket ball": "板球",
    "cricket bat": "板球球棒",
    "cricket helmet": "板球头盔",
    "cricket wicket": "板球门柱",
    "feather shuttlecock": "羽毛球",
    "golf ball": "高尔夫球",
    "iron golf": "高尔夫铁杆",
    "metal baseball bat": "金属棒球棒",
    "tennis ball": "网球",
    "tennis racket": "网球拍",
    "black sun glasses": "黑色太阳镜",
    "classic sun glasses": "经典太阳镜",
    "green and black glasses": "绿黑太阳镜",
    "party glasses": "派对眼镜",
    "ipad mini 2021 starlight": "iPad mini 2021 星光色",
    "blue frock": "蓝色连衣裙",
    "girl summer dress": "女童夏季连衣裙",
    "gray dress": "灰色连衣裙",
    "short frock": "短款连衣裙",
    "tartan dress": "格纹连衣裙",
    "blue women's handbag": "蓝色女士手提包",
    "heshe women's leather bag": "Heshe 女士皮包",
    "prada women bag": "普拉达女士包",
    "white faux leather backpack": "白色仿皮双肩包",
    "women handbag black": "女士黑色手提包",
    "black women's gown": "女士黑色礼服",
    "corset leather with skirt": "皮革束腰裙装",
    "corset with black skirt": "束腰黑裙",
    "marni red & black suit": "Marni 红黑套装",
    "green crystal earring": "绿色水晶耳环",
    "green oval earring": "绿色椭圆耳环",
    "tropical earring": "热带风情耳环",
    "black & brown slipper": "黑棕拖鞋",
    "calvin klein heel shoes": "CK 高跟鞋",
    "golden shoes woman": "女士金色鞋",
    "iwc ingenieur automatic steel": "万国工程师自动机械钢表",
    "rolex datejust women": "劳力士女士日志型",
    "watch gold for women": "女士金表",
    "women's wrist watch": "女士腕表",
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
    "earphones": "耳机",
    "speaker": "音箱",
    "blender": "搅拌机",
    "whisk": "打蛋器",
    "spatula": "锅铲",
    "wok": "炒锅",
    "stove": "炉灶",
    "silver": "银色",
    "grey": "灰色",
    "gray": "灰色",
    "plum": "梅子色",
    "cosmic": "深空",
    "gold": "金色",
    "golden": "金色",
    "wireless": "无线",
    "magsafe": "MagSafe",
    "charger": "充电器",
    "battery": "电池",
    "case": "保护壳",
    "silicone": "硅胶",
    "iphone": "iPhone",
    "ipad": "iPad",
    "ipod": "iPod",
    "beats": "Beats",
    "monopod": "自拍杆",
    "selfie": "自拍",
    "lamp": "灯",
    "stick": "杆",
    "tv": "电视",
    "camera": "相机",
    "pedestal": "支架",
    "motorcycle": "摩托车",
    "scooter": "踏板车",
    "sportbike": "运动摩托",
    "kawasaki": "川崎",
    "soap": "洗手液",
    "olay": "玉兰油",
    "vaseline": "凡士林",
    "shea": "乳木果",
    "butter": "黄油",
    "body": "身体",
    "face": "面部",
    "wash": "沐浴露",
    "samsung": "三星",
    "oppo": "OPPO",
    "realme": "realme",
    "vivo": "vivo",
    "galaxy": "Galaxy",
    "football": "橄榄球",
    "baseball": "棒球",
    "basketball": "篮球",
    "cricket": "板球",
    "shuttlecock": "羽毛球",
    "golf": "高尔夫",
    "tennis": "网球",
    "volleyball": "排球",
    "racket": "球拍",
    "glove": "手套",
    "helmet": "头盔",
    "bat": "球棒",
    "rim": "篮筐",
    "wicket": "门柱",
    "glasses": "眼镜",
    "sunglasses": "太阳镜",
    "frock": "连衣裙",
    "dress": "连衣裙",
    "gown": "礼服",
    "corset": "束腰",
    "skirt": "裙子",
    "suit": "套装",
    "earring": "耳环",
    "slipper": "拖鞋",
    "heel": "高跟鞋",
    "handbag": "手提包",
    "backpack": "双肩包",
    "prada": "普拉达",
    "marni": "Marni",
    "iwc": "万国",
    "ingenieur": "工程师系列",
    "automatic": "自动机械",
    "wrist": "腕",
    "women": "女士",
    "woman": "女士",
    "girl": "女童",
    "dodge": "道奇",
    "hornet": "Hornet",
    "tour": "旅行版",
    "rwd": "后驱",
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


def pinyin_slug(text):
    """把中文商品名转成纯拼音 slug，用于灰底占位图文字。"""
    parts = lazy_pinyin(str(text or ""), errors=lambda _: "")
    slug = re.sub(r"[^A-Za-z0-9]+", "", "".join(parts)).lower()
    return slug[:32] or "product"


def plain_placeholder(product_id, name):
    """生成干净的灰底商品占位图，避免真实照片与商品不匹配。"""
    text = quote(pinyin_slug(name))
    return f"https://placehold.co/400x400/eeeeee/333333?text={text}"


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

    image = plain_placeholder(product_id, name)
    image_large = image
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
        "image_source_url": raw.get("thumbnail") or "",
        "description": description_cn,
        "description_en": str(raw.get("description") or ""),
        "keywords": keywords,
        "brand": brand,
        "tags": tags,
        "badge": "智能精选" if numeric_id % 4 == 0 else "优选好物",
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
        products = json.load(fp)
    for product in products:
        placeholder = plain_placeholder(product.get("id", ""), product.get("name", ""))
        product["image"] = placeholder
        product["image_large"] = placeholder
    return products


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
