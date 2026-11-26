"""生成 100 件中文商品数据：5 个分类，每类 20 件。

运行：python D:/AI_Shopping_Project/generate_data.py

每件商品都包含纯英文 image_keyword。由于 source.unsplash.com 已停止服务
（返回 503），image 使用按关键词匹配的真实商品图库直链，并保留 keyword/sig
参数；image_source_url 则保留指定的 source.unsplash.com 规则，便于后续替换。
"""

import json
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "data" / "products.json"
LIBRARY = ROOT / "data" / "product_image_library.json"

BRANDS = [
    "星云", "轻羽", "云感", "极简", "悦享", "疾风", "北欧", "静音", "轻享", "知物",
    "锋度", "沐光", "悦动", "睿科", "简研", "拾光", "本白", "拓界", "漫行", "清禾",
]
SUFFIXES = ["Pro", "Lite", "Max", "Air", "2026"]
BADGES = ["热销", "新品", "推荐", ""]
COLORS = [
    "#6366f1", "#0ea5e9", "#14b8a6", "#f97316", "#8b5cf6",
    "#ec4899", "#22c55e", "#f59e0b", "#a855f7", "#3b82f6",
]

# 分类 -> [(中文品名, 纯英文图片关键词, 图库商品标题片段, 基础价, 卖点, 中文检索词, 场景, 备用Unsplash图ID)]
CATEGORY_TYPES = {
    "数码电子": [
        ("蓝牙耳机", "bluetooth earbuds", ["Apple Airpods", "Beats Flex Wireless Earphones"],
         399, ("主动降噪", "蓝牙多点连接", "长续航"), ("耳机", "蓝牙", "降噪", "音乐"), "通勤办公", ""),
        ("智能手表", "smart watch", ["Apple Watch Series 4 Gold", "Rolex Submariner Watch"],
         899, ("健康监测", "运动模式", "高清屏幕"), ("手表", "智能", "运动", "健康"), "运动日常", ""),
        ("笔记本电脑", "laptop", ["Apple MacBook Pro", "Asus Zenbook", "Huawei Matebook", "Lenovo Yoga", "New DELL XPS"],
         4599, ("轻薄机身", "高分屏", "长续航"), ("笔记本", "电脑", "办公", "学习"), "办公学习", ""),
        ("蓝牙音箱", "bluetooth speaker", ["Amazon Echo Plus", "Apple HomePod Mini Cosmic Grey"],
         399, ("便携设计", "重低音", "语音助手"), ("音箱", "蓝牙", "音乐", "家居"), "居家户外", ""),
    ],
    "运动户外": [
        ("跑步鞋", "running shoes", ["Sports Sneakers Off White & Red", "Sports Sneakers Off White Red"],
         499, ("回弹中底", "透气鞋面", "防滑耐磨"), ("跑步", "跑鞋", "鞋", "慢跑", "透气"), "日常跑步", ""),
        ("篮球鞋", "basketball shoes", ["Nike Air Jordan 1 Red And Black"],
         799, ("高帮包裹", "缓震中底", "防滑大底"), ("篮球", "鞋", "运动鞋", "健身"), "篮球运动", ""),
        ("训练鞋", "training shoes", ["Puma Future Rider Trainers"],
         359, ("稳定支撑", "轻量鞋身", "透气网面"), ("训练", "健身", "鞋", "运动鞋"), "健身训练", ""),
        ("户外背包", "sports backpack", ["White Faux Leather Backpack"],
         329, ("防泼水", "多隔层", "独立电脑仓"), ("背包", "双肩包", "户外", "旅行"), "短途出行",
         "photo-1553062407-98eeb64c6a62"),
    ],
    "服饰穿搭": [
        ("纯棉T恤", "cotton tshirt", ["Gigabyte Aorus Men Tshirt", "Man Short Sleeve Shirt"],
         129, ("纯棉亲肤", "透气吸汗", "简约百搭"), ("T恤", "上衣", "棉", "休闲"), "日常穿搭", ""),
        ("夏季连衣裙", "summer dress", ["Girl Summer Dress", "Gray Dress"],
         299, ("轻薄面料", "版型显瘦", "清爽配色"), ("连衣裙", "裙子", "夏装", "女装"), "夏日出行", ""),
        ("太阳镜", "sunglasses", ["Black Sun Glasses", "Classic Sun Glasses"],
         199, ("UV400防护", "轻盈镜框", "高清镜片"), ("太阳镜", "墨镜", "眼镜", "防晒"), "户外出行", ""),
        ("皮带手表", "leather watch", ["Brown Leather Belt Watch", "Longines Master Collection"],
         699, ("真皮表带", "简约表盘", "生活防水"), ("手表", "皮带", "配饰", "腕表"), "商务休闲", ""),
    ],
    "家居生活": [
        ("护眼台灯", "desk lamp", ["Table Lamp", "Selfie Lamp with iPhone"],
         219, ("无频闪", "三档色温", "灵活灯臂"), ("台灯", "护眼", "照明", "阅读"), "阅读学习",
         "photo-1507473885765-e6ed057f782c"),
        ("陶瓷马克杯", "coffee mug", ["Black Aluminium Cup", "Mug Tree Stand"],
         129, ("陶瓷材质", "手感舒适", "易清洗"), ("杯子", "马克杯", "咖啡", "饮水"), "办公居家", ""),
        ("人体工学椅", "office chair", ["Knoll Saarinen Executive Conference Chair"],
         1299, ("腰托可调", "透气网布", "久坐支撑"), ("椅子", "座椅", "人体工学", "办公"), "居家办公",
         "photo-1592078615290-033ee584e267"),
        ("桌面绿植", "potted plant", ["Plant Pot"],
         89, ("易于养护", "净化空气", "桌面装饰"), ("绿植", "盆栽", "装饰", "家居"), "桌面装饰", ""),
    ],
    "美妆个护": [
        ("经典口红", "lipstick", ["Red Lipstick", "Red Nail Polish", "Eyeshadow Palette with Mirror"],
         189, ("显色持久", "滋润不干", "精致外壳"), ("口红", "彩妆", "唇膏", "美妆"), "日常妆容", ""),
        ("香水", "perfume", ["Dior J'adore", "Chanel Coco Noir Eau De", "Calvin Klein CK One"],
         599, ("留香持久", "前调清新", "瓶身精致"), ("香水", "香氛", "美妆", "礼物"), "通勤约会", ""),
        ("保湿护肤品", "skincare", ["Olay Ultra Moisture", "Vaseline Men Body", "Attitude Super Leaves Hand"],
         199, ("深层保湿", "温和不刺激", "清爽吸收"), ("护肤", "面霜", "保湿", "个护"), "日常护理", ""),
        ("指甲油", "nail polish", ["Red Nail Polish", "Eyeshadow Palette with Mirror", "Powder Canister"],
         89, ("色泽饱满", "快干持久", "细致刷头"), ("指甲油", "美甲", "彩妆", "美妆"), "美甲DIY", ""),
    ],
}


def load_library():
    data = json.loads(LIBRARY.read_text(encoding="utf-8"))
    return data["products"]


def library_urls(products, title_parts, category, image_id, used):
    """按关键词选择真实商品图，保证与图库商品标题对应且全局唯一。"""
    candidates = []
    for part in title_parts:
        for product in products:
            if part.lower() in product["title"].lower():
                for url in [product.get("thumbnail")] + list(product.get("images") or []):
                    if url and url not in candidates:
                        candidates.append(url)
    if image_id:
        candidates.append(
            f"https://images.unsplash.com/{image_id}?w=400&h=400&fit=crop&auto=format&q=80"
        )
    # 兜底：同品类真实商品图
    for product in products:
        if product["category"] == category:
            for url in [product.get("thumbnail")] + list(product.get("images") or []):
                if url and url not in candidates:
                    candidates.append(url)
    picked = [url for url in candidates if url not in used][:5]
    if len(picked) < 5:
        raise RuntimeError(f"关键词 {title_parts} 可用图片不足 5 张")
    return picked


def with_keyword(url, keyword, suffix):
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}keyword={quote(keyword)}&sig={suffix}"


def generate_products():
    library = load_library()
    products = []
    used_images = set()
    index = 0

    for category, types in CATEGORY_TYPES.items():
        for type_index, (base_name, keyword, sources, base_price, features, cn_keywords, scenario, image_id) in enumerate(types):
            pool = library_urls(library, sources, infer_category(category), image_id, used_images)
            large_pool = [
                url.replace("/thumbnail.webp", "/1.webp") if "/thumbnail.webp" in url else url
                for url in pool
            ]
            for variant in range(5):
                index += 1
                product_id = f"p{index:03d}"
                name = f"{BRANDS[(type_index * 3 + variant) % len(BRANDS)]} {base_name} {SUFFIXES[variant]}"
                image = with_keyword(pool[variant], keyword, product_id)
                large = with_keyword(large_pool[variant], keyword, f"large-{product_id}")
                used_images.add(pool[variant])
                products.append({
                    "id": product_id,
                    "name": name,
                    "category": category,
                    "price": float(base_price + variant * 30 + (index % 4) * 10),
                    "badge": BADGES[index % len(BADGES)],
                    "color": COLORS[index % len(COLORS)],
                    "stock": 20 + (index * 7) % 130,
                    "sales": 300 + (index * 137) % 9000,
                    "rating": round(4.5 + (index % 6) / 10, 1),
                    "image_keyword": keyword,
                    "image": image,
                    "image_large": large,
                    "image_source_url": f"https://source.unsplash.com/400x400/?{quote(keyword)}&sig={product_id}",
                    "description": (
                        f"{base_name}主打{features[0]}，配合{features[1]}与{features[2]}设计，"
                        f"适合{scenario}使用。"
                    ),
                    "highlights": list(features),
                    "keywords": list(dict.fromkeys([base_name, *cn_keywords, category])),
                })

    validate(products)
    return products


def infer_category(category):
    return {
        "数码电子": "laptops",
        "运动户外": "mens-shoes",
        "服饰穿搭": "womens-dresses",
        "家居生活": "home-decoration",
        "美妆个护": "beauty",
    }[category]


def validate(products):
    from collections import Counter
    counts = Counter(p["category"] for p in products)
    assert len(products) == 100, f"商品总数应为 100，实际 {len(products)}"
    assert counts == {"数码电子": 20, "运动户外": 20, "服饰穿搭": 20, "家居生活": 20, "美妆个护": 20}, counts
    assert all(re.fullmatch(r"[a-z]+( [a-z]+)*", p["image_keyword"]) for p in products), "image_keyword 必须为纯英文"
    for field in ("image", "image_large", "image_source_url"):
        urls = [p[field] for p in products]
        assert len(urls) == len(set(urls)), f"{field} 存在重复"
    photo_ids = [
        match.group(0)
        for p in products
        for match in [re.search(r"photo-\d{13}-[0-9a-f]{12}", p["image"])]
        if match
    ]
    assert len(photo_ids) == len(set(photo_ids)), "Unsplash 图片 ID 存在重复"


if __name__ == "__main__":
    items = generate_products()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成 {len(items)} 件商品 -> {OUTPUT}")
