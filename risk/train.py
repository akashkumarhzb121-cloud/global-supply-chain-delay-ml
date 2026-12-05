"""Train three candidates, evaluate future orders and write local artifacts."""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from risk.data import CATEGORIES, DATE, FEATURES, ID, NUMERIC, TARGET, add_workload, read_orders
from risk.reconcile import reconcile
from risk.scoring import calibrator_input, probability, score_orders


def preprocessor():
    numeric = Pipeline([("fill", SimpleImputer(strategy="median", keep_empty_features=True)),
                        ("scale", StandardScaler())])
    categorical = OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=15,
                                sparse_output=False)
    return ColumnTransformer([("numeric", numeric, NUMERIC),
                              ("categorical", categorical, CATEGORIES)])


def evaluate(y, scores, threshold):
    predicted = scores >= threshold
    return {
        "roc_auc": roc_auc_score(y, scores),
        "pr_auc": average_precision_score(y, scores),
        "brier": brier_score_loss(y, scores),
        "precision": precision_score(y, predicted, zero_division=0),
        "recall": recall_score(y, predicted, zero_division=0),
        "f1": f1_score(y, predicted, zero_division=0),
        "alert_rate": float(predicted.mean()),
        "confusion_matrix": confusion_matrix(y, predicted, labels=[0, 1]).tolist(),
    }


def train(source, output, max_alert_rate, reference_path=None):
    orders = (reconcile(source, reference_path) if reference_path
              else read_orders(source, labeled=True))
    days = orders[DATE].dt.normalize()
    unique_days = days.drop_duplicates().tolist()
    if len(unique_days) < 10:
        raise ValueError("Training needs at least ten distinct order dates.")
    boundaries = [unique_days[int(len(unique_days) * fraction)] for fraction in [0.60, 0.75, 0.85]]
    train_set, calibration, validation, test = (
        orders.loc[mask].copy() for mask in
        [days < boundaries[0], days.ge(boundaries[0]) & days.lt(boundaries[1]),
         days.ge(boundaries[1]) & days.lt(boundaries[2]), days >= boundaries[2]]
    )
    blocks = {"train": train_set, "calibration": calibration, "validation": validation, "test": test}
    if any(frame[TARGET].nunique() != 2 for frame in blocks.values()):
        raise ValueError("All four chronological partitions must contain both outcomes.")
    workload = train_set.groupby(["Market", "Order Region"]).size() / len(train_set)
    inputs = {name: add_workload(frame, workload)[FEATURES] for name, frame in blocks.items()}
    candidates = {
        "Logistic regression": LogisticRegression(class_weight="balanced", max_iter=500),
        "Random forest": RandomForestClassifier(n_estimators=100, max_depth=15,
                                                min_samples_leaf=12, class_weight="balanced",
                                                random_state=42, n_jobs=4),
        "Gradient boosting": HistGradientBoostingClassifier(max_iter=120, max_leaf_nodes=23,
                                                           class_weight="balanced", random_state=42),
    }
    leaderboard = {}
    bundles = {}
    for name, estimator in candidates.items():
        model = Pipeline([("preprocess", preprocessor()), ("classifier", estimator)])
        # Keep boosting's internal validation from selecting on a random time split.
        if name == "Gradient boosting":
            estimator.set_params(early_stopping=False)
        model.fit(inputs["train"], train_set[TARGET])
        calibrator = LogisticRegression().fit(calibrator_input(model, inputs["calibration"]),
                                              calibration[TARGET])
        bundle = {"model": model, "calibrator": calibrator, "workload": workload}
        bundles[name] = bundle
        scores = probability(bundle, inputs["validation"])
        capacity_cut = np.quantile(scores, 1 - max_alert_rate)
        allowed = np.unique(np.r_[1.0, np.nextafter(capacity_cut, 1.0),
                                  np.arange(0.05, 1.0, 0.005)])
        allowed = [cut for cut in allowed if (scores >= cut).mean() <= max_alert_rate]
        threshold = max(reversed(allowed),
                        key=lambda cut: f1_score(validation[TARGET], scores >= cut, zero_division=0))
        leaderboard[name] = {"threshold": float(threshold),
                             "validation": evaluate(validation[TARGET], scores, threshold)}
        print(name, leaderboard[name]["validation"], flush=True)
    winner = max(leaderboard, key=lambda name: leaderboard[name]["validation"]["roc_auc"])
    for name, bundle in bundles.items():
        leaderboard[name]["test"] = evaluate(test[TARGET], probability(bundle, inputs["test"]),
                                             leaderboard[name]["threshold"])
    selected = bundles[winner]
    high = leaderboard[winner]["threshold"]
    low = high / 2
    reference = inputs["train"].median(numeric_only=True).fillna(0).to_dict()
    reference.update(inputs["train"][CATEGORIES].mode().iloc[0].to_dict())
    selected.update({"name": winner, "low": low, "high": high, "reference": reference})
    # Measure importance on validation orders with an evaluation-independent sample.
    sample = validation.sample(n=min(2500, len(validation)), random_state=42)
    importance = permutation_importance(selected["model"], inputs["validation"].loc[sample.index],
                                        sample[TARGET], scoring="roc_auc", n_repeats=4, random_state=42)
    training_eda = train_set.groupby("Shipping Mode")[TARGET].agg(["size", "mean"])
    training_regions = train_set.groupby("Order Region")[TARGET].agg(["size", "mean"])
    training_regions = training_regions.sort_values("size", ascending=False).head(8)
    with Path(source).open("rb") as stream:
        fingerprint = hashlib.file_digest(stream, "sha256").hexdigest()
    reference_hash = None
    if reference_path:
        with Path(reference_path).open("rb") as stream:
            reference_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    summary = {
        "reference_sha256": reference_hash,
        "source_sha256": fingerprint, "orders": len(orders), **orders.attrs,
        "missing_predictors": {column: int(orders[column].isna().sum())
                               for column in orders.columns if orders[column].isna().any()},
        "partitions": {name: {"orders": len(frame), "late_rate": float(frame[TARGET].mean()),
                              "from": str(frame[DATE].min().date()),
                              "through": str(frame[DATE].max().date())}
                       for name, frame in blocks.items()},
        "winner": winner, "low": low, "high": high, "max_validation_alert_rate": max_alert_rate, "models": leaderboard,
        "importance": dict(sorted(zip(FEATURES, importance.importances_mean),
                                  key=lambda row: row[1], reverse=True)),
        "training_modes": training_eda.to_dict(orient="index"),
        "training_regions": training_regions.to_dict(orient="index"),
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump(selected, output / "model.joblib", compress=3)
    test_scores = score_orders(selected, test, low, high)
    test_scores[[*test.columns, "probability", "risk"]].to_csv(output / "holdout.csv", index=False)
    (output / "evaluation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Selected {winner}. Evaluation written to {output / 'evaluation.json'}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="data/DataCoSupplyChainDataset.csv")
    parser.add_argument("--output", default="artifacts")
    parser.add_argument("--reference", help="DataCo reference for restoring missing order keys.")
    parser.add_argument("--max-alert-rate", type=float, default=0.30,
                        help="Maximum share of validation orders flagged high risk.")
    args = parser.parse_args()
    if not 0 < args.max_alert_rate <= 1:
        parser.error("--max-alert-rate must be greater than 0 and at most 1.")
    train(args.data, args.output, args.max_alert_rate, args.reference)
