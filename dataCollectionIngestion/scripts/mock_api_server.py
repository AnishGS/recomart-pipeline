"""
Mock REST API standing in for RecoMart's external product-catalog service.
Serves e-commerce product metadata (Amazon Musical Instruments catalog,
prepared by build_source_files.py) as RecoMart's product catalog.

Run with: python mock_api_server.py
Endpoints:
  GET /api/products              -> paginated list of products
  GET /api/products/<product_id> -> single product
  GET /api/health                -> health check
"""
import json
from pathlib import Path

from flask import Flask, jsonify, request

SRC_FILE = Path(__file__).resolve().parents[2] / "data" / "source" / "_src_products.jsonl"

app = Flask(__name__)


def load_products():
    products = []
    with open(SRC_FILE) as f:
        for line in f:
            products.append(json.loads(line))
    return products


PRODUCTS = load_products()
PRODUCTS_BY_ID = {p["product_id"]: p for p in PRODUCTS}


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "product_count": len(PRODUCTS)})


@app.route("/api/products")
def list_products():
    offset = int(request.args.get("offset", 0))
    limit = int(request.args.get("limit", 100))
    page = PRODUCTS[offset:offset + limit]
    return jsonify({"total": len(PRODUCTS), "offset": offset, "limit": limit, "items": page})


@app.route("/api/products/<int:product_id>")
def get_product(product_id):
    product = PRODUCTS_BY_ID.get(product_id)
    if product is None:
        return jsonify({"error": "not found"}), 404
    return jsonify(product)


if __name__ == "__main__":
    app.run(port=5050, debug=False)
