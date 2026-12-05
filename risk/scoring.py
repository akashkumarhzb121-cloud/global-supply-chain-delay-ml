"""Shared scoring and explanation functions."""
import numpy as np
from scipy.special import logit

from risk.data import CATEGORIES, FEATURES, add_workload


def calibrator_input(model, features):
    scores = model.predict_proba(features)[:, 1]
    return logit(np.clip(scores, 1e-6, 1 - 1e-6)).reshape(-1, 1)


def probability(bundle, features):
    return bundle["calibrator"].predict_proba(calibrator_input(bundle["model"], features))[:, 1]


def risk_labels(scores, low, high):
    return np.select([scores >= high, scores >= low], ["High", "Medium"], default="Low")


def score_orders(bundle, orders, low, high):
    result = orders.copy()
    features = add_workload(orders, bundle["workload"])[FEATURES]
    result["probability"] = probability(bundle, features)
    result["risk"] = risk_labels(result["probability"], low, high)
    return result


def drivers(bundle, order):
    """Compare score with each feature group replaced by training reference values."""
    features = add_workload(order, bundle["workload"])[FEATURES]
    base = probability(bundle, features)[0]
    groups = {
        "Shipping plan": ["Shipping Mode", "scheduled_days", "expedited", "shipping_pressure"],
        "Region and market": ["Market", "Order Region", "regional_workload"],
        "Order size and complexity": ["quantity", "order_value", "category_count",
                                      "line_count", "complexity", "shipping_pressure"],
        "Order timing": ["month", "weekday"],
        "Customer segment": [CATEGORIES[-1]],
    }
    effects = {}
    for group, columns in groups.items():
        comparison = features.copy()
        for column in columns:
            comparison[column] = bundle["reference"][column]
        effects[group] = float(base - probability(bundle, comparison)[0])
    return dict(sorted(effects.items(), key=lambda item: abs(item[1]), reverse=True))
