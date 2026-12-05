"""Convert DataCo or operational order lines into one record per order."""
import numpy as np
import pandas as pd

ID = "Order Id"
DATE = "order date (DateOrders)"
TARGET = "Late_delivery_risk"
CATEGORIES = ["Shipping Mode", "Order Region", "Market", "Customer Segment"]
INPUTS = [ID, DATE, *CATEGORIES, "Days for shipment (scheduled)",
          "Order Item Quantity", "Category Name", "Order Item Total"]
NUMERIC = ["scheduled_days", "quantity", "order_value", "category_count",
           "line_count", "shipping_pressure", "complexity", "expedited",
           "month", "weekday", "regional_workload"]
FEATURES = [*CATEGORIES, *NUMERIC]


def read_orders(path, labeled=False):
    columns = INPUTS + ([TARGET, "Delivery Status"] if labeled else [])
    try:
        lines = pd.read_csv(path, usecols=columns, encoding="utf-8-sig", dtype={ID: str})
    except UnicodeDecodeError:
        if hasattr(path, "seek"):
            path.seek(0)
        lines = pd.read_csv(path, usecols=columns, encoding="latin-1", dtype={ID: str})
    return aggregate(lines, labeled)


def aggregate(lines, labeled=False):
    lines = lines.copy()
    if lines.empty or lines[ID].isna().any():
        raise ValueError("Provide at least one line and a valid order ID on every line.")
    lines[DATE] = pd.to_datetime(lines[DATE], format="mixed", errors="coerce")
    if lines[DATE].isna().any():
        raise ValueError("Every order line must have a valid order date.")
    for column in [*CATEGORIES, "Category Name"]:
        lines[column] = lines[column].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    for column in ["Days for shipment (scheduled)", "Order Item Quantity", "Order Item Total"]:
        values = pd.to_numeric(lines[column], errors="coerce")
        lines[column] = values.where(np.isfinite(values) & (values >= 0))
    shared = [DATE, *CATEGORIES, "Days for shipment (scheduled)"]
    if labeled:
        lines[TARGET] = pd.to_numeric(lines[TARGET], errors="coerce")
        shared += [TARGET, "Delivery Status"]
    groups = lines.groupby(ID, sort=False)
    consistent = groups[shared].nunique(dropna=False).le(1).all(axis=1)
    if not labeled and not consistent.all():
        raise ValueError("Lines for an order disagree on shared order fields.")
    first = groups[shared].first()
    orders = first.rename(columns={"Days for shipment (scheduled)": "scheduled_days"})
    orders["quantity"] = groups["Order Item Quantity"].sum(min_count=1)
    orders["order_value"] = groups["Order Item Total"].sum(min_count=1)
    orders["category_count"] = groups["Category Name"].nunique()
    orders["line_count"] = groups.size()
    orders = orders.loc[consistent].copy()
    if labeled:
        known = ["Late delivery", "Advance shipping", "Shipping on time"]
        orders = orders.loc[orders["Delivery Status"].isin(known) & orders[TARGET].isin([0, 1])]
        orders = orders.drop(columns="Delivery Status")
    orders["shipping_pressure"] = orders["quantity"] / orders["scheduled_days"].clip(lower=1)
    orders["complexity"] = orders["line_count"] + orders["category_count"]
    orders["expedited"] = orders["Shipping Mode"].str.lower().isin(["first class", "same day"]).astype(int)
    orders["month"] = orders[DATE].dt.month
    orders["weekday"] = orders[DATE].dt.dayofweek
    orders = orders.sort_values(DATE).reset_index()
    orders.attrs["input_lines"] = len(lines)
    orders.attrs["excluded_orders"] = len(consistent) - len(orders)
    return orders


def add_workload(orders, workload):
    """Use historical training market-region share as a workload proxy."""
    result = orders.copy()
    keys = pd.MultiIndex.from_frame(result[["Market", "Order Region"]])
    result["regional_workload"] = workload.reindex(keys, fill_value=0).to_numpy()
    return result
