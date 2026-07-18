"""
RecoMart recommendation inference interface.

Loads the trained SVD model and serves top-N product recommendations for a
given user over REST, so the model is actually deployable/queryable rather
than just a pickled artifact.

Run with: python inference_api.py
Endpoints:
  GET /health
  GET /recommend/<user_id>?n=10
"""
import pickle
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, request

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_ROOT / "data" / "models" / "svd_model.pkl"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

app = Flask(__name__)

with open(MODEL_PATH, "rb") as f:
    MODEL = pickle.load(f)

RATINGS = pd.read_parquet(PROCESSED_DIR / "ratings_prepared.parquet")
PRODUCTS = pd.read_parquet(PROCESSED_DIR / "products_prepared.parquet").set_index("product_id")
ALL_ITEM_IDS = RATINGS["item_id"].unique()


def recommend_for_user(user_id: int, n: int = 10) -> list[dict]:
    already_rated = set(RATINGS.loc[RATINGS["user_id"] == user_id, "item_id"])
    candidates = [iid for iid in ALL_ITEM_IDS if iid not in already_rated]

    scored = [(iid, MODEL.predict(user_id, iid).est) for iid in candidates]
    scored.sort(key=lambda x: x[1], reverse=True)

    results = []
    for item_id, score in scored[:n]:
        product = PRODUCTS.loc[item_id] if item_id in PRODUCTS.index else None
        results.append({
            "product_id": int(item_id),
            "predicted_rating": round(float(score), 3),
            "title": product["title"] if product is not None else None,
            "category": product["category"] if product is not None else None,
        })
    return results


@app.route("/health")
def health():
    return jsonify({"status": "ok", "model": "SVD", "n_users_seen": int(RATINGS["user_id"].nunique())})


@app.route("/recommend/<int:user_id>")
def recommend(user_id):
    n = int(request.args.get("n", 10))
    if user_id not in set(RATINGS["user_id"]):
        return jsonify({"error": f"unknown user_id {user_id}"}), 404
    return jsonify({"user_id": user_id, "recommendations": recommend_for_user(user_id, n)})


if __name__ == "__main__":
    app.run(port=5060, debug=False)
