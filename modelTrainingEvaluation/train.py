"""
Train and evaluate a collaborative-filtering (SVD) recommendation model for
RecoMart, tracked with MLflow.

Metrics: RMSE/MAE (rating prediction accuracy) plus Precision@K, Recall@K,
NDCG@K (ranking quality), per the assignment's evaluation requirements.
"""
import math
from collections import defaultdict
from pathlib import Path

import mlflow
import pandas as pd
from surprise import SVD, Dataset, Reader, accuracy
from surprise.model_selection import train_test_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
THIS_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MLRUNS_DB = PROJECT_ROOT / "data" / "models" / "mlflow.db"

K = 10
RELEVANCE_THRESHOLD = 4.0  # ratings >= 4 are considered "relevant" for ranking metrics
N_FACTORS = 100
N_EPOCHS = 20
RANDOM_STATE = 42


def load_ratings() -> pd.DataFrame:
    return pd.read_parquet(PROCESSED_DIR / "ratings_prepared.parquet")[["user_id", "item_id", "rating"]]


def precision_recall_ndcg_at_k(predictions, k=K, threshold=RELEVANCE_THRESHOLD):
    by_user = defaultdict(list)
    for uid, _iid, true_r, est, _ in predictions:
        by_user[uid].append((est, true_r))

    precisions, recalls, ndcgs = [], [], []
    for uid, ratings in by_user.items():
        ratings.sort(key=lambda x: x[0], reverse=True)
        top_k = ratings[:k]

        n_relevant = sum(1 for (_, true_r) in ratings if true_r >= threshold)
        n_rel_and_rec = sum(1 for (_, true_r) in top_k if true_r >= threshold)

        precisions.append(n_rel_and_rec / len(top_k) if top_k else 0)
        recalls.append(n_rel_and_rec / n_relevant if n_relevant else 0)

        dcg = sum(
            (1 if true_r >= threshold else 0) / math.log2(i + 2) for i, (_, true_r) in enumerate(top_k)
        )
        ideal = sorted([1 if true_r >= threshold else 0 for (_, true_r) in ratings], reverse=True)[:k]
        idcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(ideal))
        ndcgs.append(dcg / idcg if idcg > 0 else 0)

    return (
        sum(precisions) / len(precisions),
        sum(recalls) / len(recalls),
        sum(ndcgs) / len(ndcgs),
    )


def main():
    mlflow.set_tracking_uri(f"sqlite:///{MLRUNS_DB}")
    mlflow.set_experiment("recomart_recommender")

    ratings = load_ratings()
    reader = Reader(rating_scale=(1, 5))
    data = Dataset.load_from_df(ratings, reader)
    trainset, testset = train_test_split(data, test_size=0.2, random_state=RANDOM_STATE)

    with mlflow.start_run(run_name="svd_collaborative_filtering"):
        mlflow.log_param("algorithm", "SVD")
        mlflow.log_param("n_factors", N_FACTORS)
        mlflow.log_param("n_epochs", N_EPOCHS)
        mlflow.log_param("test_size", 0.2)
        mlflow.log_param("k", K)
        mlflow.log_param("relevance_threshold", RELEVANCE_THRESHOLD)

        model = SVD(n_factors=N_FACTORS, n_epochs=N_EPOCHS, random_state=RANDOM_STATE)
        model.fit(trainset)
        predictions = model.test(testset)

        rmse = accuracy.rmse(predictions, verbose=False)
        mae = accuracy.mae(predictions, verbose=False)
        precision, recall, ndcg = precision_recall_ndcg_at_k(predictions)

        mlflow.log_metric("rmse", rmse)
        mlflow.log_metric("mae", mae)
        mlflow.log_metric(f"precision_at_{K}", precision)
        mlflow.log_metric(f"recall_at_{K}", recall)
        mlflow.log_metric(f"ndcg_at_{K}", ndcg)

        model_path = PROJECT_ROOT / "data" / "models" / "svd_model.pkl"
        import pickle
        with open(model_path, "wb") as f:
            pickle.dump(model, f)
        mlflow.log_artifact(str(model_path))

        run_id = mlflow.active_run().info.run_id
        print(f"MLflow run_id: {run_id}")
        print(f"RMSE={rmse:.4f}  MAE={mae:.4f}")
        print(f"Precision@{K}={precision:.4f}  Recall@{K}={recall:.4f}  NDCG@{K}={ndcg:.4f}")

        report_path = PROJECT_ROOT / "data" / "reports" / "model" / "model_performance_report.md"
        report_path.write_text(
            "# RecoMart Model Performance Report\n\n"
            f"- MLflow run_id: `{run_id}`\n"
            f"- Algorithm: SVD (matrix factorization collaborative filtering)\n"
            f"- n_factors={N_FACTORS}, n_epochs={N_EPOCHS}\n\n"
            "## Rating Prediction Accuracy\n"
            f"- RMSE: {rmse:.4f}\n"
            f"- MAE: {mae:.4f}\n\n"
            "## Ranking Quality\n"
            f"- Precision@{K}: {precision:.4f}\n"
            f"- Recall@{K}: {recall:.4f}\n"
            f"- NDCG@{K}: {ndcg:.4f}\n"
        )
        print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
