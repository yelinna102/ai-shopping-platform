"""AI 驱动的智能导购与商品推荐平台 - Flask 后端。

商品数据来自 data/products.json，购物车数据保存在 Flask session 中。
"""

import json
import os
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    render_template,
    request,
    session,
)
from markupsafe import escape

from ai_service import recommend_similar, semantic_search

BASE_DIR = Path(__file__).resolve().parent
PRODUCTS_FILE = BASE_DIR / "data" / "products.json"
PRODUCTS_PER_PAGE = 20

app = Flask(__name__)
# 本地演示用固定密钥；部署到生产环境时请通过环境变量设置随机密钥。
app.secret_key = os.environ.get("SHOP_SECRET_KEY", "local-shopping-demo-secret-key")


def load_products():
    """从本地 JSON 文件读取商品数据。"""
    with PRODUCTS_FILE.open("r", encoding="utf-8") as fp:
        return json.load(fp)


def find_product(product_id):
    """按 ID 查找商品，找不到返回 None。"""
    return next((p for p in load_products() if p["id"] == product_id), None)


def get_cart():
    """取得当前会话的购物车，格式为 {商品ID: 数量}。"""
    return session.get("cart", {})


def save_cart(cart):
    session["cart"] = cart
    session.modified = True


def cart_summary():
    """把购物车转换成带小计与总价的详情结构。"""
    cart = get_cart()
    items = []
    total = 0.0
    count = 0

    for product_id, quantity in cart.items():
        product = find_product(product_id)
        if product is None:
            continue
        line_total = round(product["price"] * quantity, 2)
        items.append(
            {
                "id": product["id"],
                "name": product["name"],
                "price": product["price"],
                "quantity": quantity,
                "line_total": line_total,
                "color": product["color"],
                "image": product.get("image", f"/placeholder/{product_id}.svg"),
                "description": product.get("description", ""),
            }
        )
        total += line_total
        count += quantity

    return {
        "items": items,
        "count": count,
        "total": round(total, 2),
    }


@app.context_processor
def inject_cart_count():
    """让所有模板都能直接显示购物车数量。"""
    return {"cart_count": cart_summary()["count"]}


# ---------------------- 页面路由 ----------------------


@app.route("/")
def index():
    products = load_products()
    total_pages = max(1, (len(products) + PRODUCTS_PER_PAGE - 1) // PRODUCTS_PER_PAGE)
    page = min(max(request.args.get("page", 1, type=int) or 1, 1), total_pages)
    start = (page - 1) * PRODUCTS_PER_PAGE
    return render_template(
        "index.html",
        products=products[start:start + PRODUCTS_PER_PAGE],
        page=page,
        total_pages=total_pages,
        total_count=len(products),
        per_page=PRODUCTS_PER_PAGE,
    )


@app.route("/product/<product_id>")
def product_detail(product_id):
    products = load_products()
    product = next((p for p in products if p["id"] == product_id), None)
    if product is None:
        abort(404)
    recommendations = recommend_similar(product, products)
    return render_template(
        "product.html", product=product, recommendations=recommendations
    )


@app.route("/cart")
def cart_page():
    return render_template("cart.html")


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


# ---------------------- 占位图 ----------------------


@app.route("/placeholder/<product_id>.svg")
def placeholder(product_id):
    """动态生成商品占位图，无需额外图片资源。"""
    product = find_product(product_id)
    if product is None:
        abort(404)

    color = product["color"]
    label = escape(product["name"][:2])
    category = escape(product["category"])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 480" role="img" aria-label="{label}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{color}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{color}" stop-opacity="0.55"/>
    </linearGradient>
  </defs>
  <rect width="600" height="480" fill="url(#bg)"/>
  <circle cx="470" cy="90" r="120" fill="{color}" fill-opacity="0.16"/>
  <circle cx="100" cy="420" r="150" fill="{color}" fill-opacity="0.12"/>
  <rect x="180" y="130" width="240" height="200" rx="28" fill="white" fill-opacity="0.82"/>
  <text x="300" y="245" text-anchor="middle" font-family="Microsoft YaHei, sans-serif"
        font-size="72" font-weight="700" fill="{color}">{label}</text>
  <text x="300" y="292" text-anchor="middle" font-family="Microsoft YaHei, sans-serif"
        font-size="20" fill="#475569">{category}</text>
  <text x="300" y="382" text-anchor="middle" font-family="Microsoft YaHei, sans-serif"
        font-size="16" fill="#64748b">商品占位图</text>
</svg>"""
    return Response(svg, mimetype="image/svg+xml")


# ---------------------- 商品 API ----------------------


@app.get("/api/products")
def api_products():
    return jsonify(load_products())


@app.get("/api/products/<product_id>")
def api_product(product_id):
    product = find_product(product_id)
    if product is None:
        abort(404)
    return jsonify(product)


# ---------------------- AI 导购 API ----------------------


@app.post("/api/ai/search")
def api_ai_search():
    """接收用户的模糊描述，返回语义匹配到的商品。"""
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "")).strip()
    if not query:
        return jsonify({"error": "请输入想找的商品描述"}), 400
    return jsonify(semantic_search(query, load_products()))


# ---------------------- 购物车 API ----------------------


@app.get("/api/cart")
def api_cart():
    return jsonify(cart_summary())


@app.post("/api/cart/items")
def api_add_to_cart():
    data = request.get_json(silent=True) or {}
    product_id = str(data.get("product_id", ""))
    product = find_product(product_id)
    if product is None:
        return jsonify({"error": "商品不存在"}), 404

    try:
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "数量必须是整数"}), 400

    if quantity < 1:
        return jsonify({"error": "数量至少为 1"}), 400

    cart = get_cart()
    current = int(cart.get(product_id, 0))
    cart[product_id] = min(current + quantity, product["stock"])
    save_cart(cart)
    return jsonify(cart_summary()), 201


@app.put("/api/cart/items/<product_id>")
def api_update_cart_item(product_id):
    product = find_product(product_id)
    if product is None:
        return jsonify({"error": "商品不存在"}), 404

    data = request.get_json(silent=True) or {}
    try:
        quantity = int(data.get("quantity", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "数量必须是整数"}), 400

    cart = get_cart()
    if quantity <= 0:
        cart.pop(product_id, None)
    else:
        cart[product_id] = min(quantity, product["stock"])
    save_cart(cart)
    return jsonify(cart_summary())


@app.delete("/api/cart/items/<product_id>")
def api_remove_cart_item(product_id):
    cart = get_cart()
    cart.pop(product_id, None)
    save_cart(cart)
    return jsonify(cart_summary())


@app.delete("/api/cart")
def api_clear_cart():
    save_cart({})
    return jsonify(cart_summary())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
