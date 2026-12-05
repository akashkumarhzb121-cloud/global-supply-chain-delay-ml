"""Streamlit dashboard for pre-dispatch shipment risk."""
from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

from risk.data import DATE, ID, INPUTS, read_orders
from risk.scoring import drivers, risk_labels, score_orders

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
RISK_COLORS = {"Low": "#208168", "Medium": "#c47c20", "High": "#bd4548"}
DISPLAY = [ID, DATE, "Market", "Order Region", "Shipping Mode", "Customer Segment",
           "quantity", "probability", "risk"]


@st.cache_resource
def load_model(path, revision):
    return joblib.load(path)


@st.cache_data
def load_holdout(path, revision):
    return pd.read_csv(path, dtype={ID: str}, parse_dates=[DATE])


st.set_page_config(page_title="Late Delivery Risk", page_icon=":material/local_shipping:", layout="wide")
st.title("Late Delivery Risk")
st.caption("Pre-dispatch order review · Global supply chain")
st.sidebar.header("Order scope")
model_path = ARTIFACTS / "model.joblib"
holdout_path = ARTIFACTS / "holdout.csv"
if not model_path.exists():
    st.info("Train from the project folder with `python -m risk.train`, then refresh this page.")
    st.stop()

bundle = load_model(model_path, model_path.stat().st_mtime_ns)
source = st.sidebar.radio("Data source", ["Historical holdout", "Upload pending orders"])
default_high = float(bundle["high"])
high = st.sidebar.slider("High-risk threshold", 0.01, 1.0, default_high, 0.005)
low = high * bundle["low"] / default_high
st.sidebar.caption(f"Medium risk begins at {low:.1%}. Selected model: {bundle['name']}.")
if source == "Upload pending orders":
    template = pd.DataFrame(columns=INPUTS).to_csv(index=False)
    st.sidebar.download_button("Download CSV header", template, "order_input.csv", "text/csv")
    upload = st.sidebar.file_uploader("Order lines", type="csv")
    if upload is None:
        st.info("Upload a CSV with one row per order line. Use the header template from the sidebar.")
        st.stop()
    try:
        data = score_orders(bundle, read_orders(upload), low, high)
    except (ValueError, UnicodeError) as error:
        st.error(f"Order file could not be scored. {error}")
        st.stop()
else:
    if not holdout_path.exists():
        st.info("Run training to regenerate the historical holdout, or upload pending orders.")
        st.stop()
    data = load_holdout(holdout_path, holdout_path.stat().st_mtime_ns)
    data["risk"] = risk_labels(data["probability"], low, high)
    st.caption("Historical benchmark replay. Upload pending orders to create an operational queue.")

filtered = data
for column in ["Market", "Order Region", "Shipping Mode", "Customer Segment"]:
    options = sorted(filtered[column].unique())
    values = st.sidebar.multiselect(column, options)
    if values:
        filtered = filtered.loc[filtered[column].isin(values)]
if filtered.empty:
    st.info("No orders match these filters.")
    st.stop()

queue = filtered.loc[filtered["risk"].eq("High")].sort_values(
    ["probability", "scheduled_days", DATE, ID], ascending=[False, True, True, True])
overview, detail, regional, actions = st.tabs(
    ["Overview", "Order explanation", "Region and mode", "Action queue"])
with overview:
    total_metric, risk_metric, average_metric = st.columns(3)
    total_metric.metric("Orders in scope", f"{len(filtered):,}")
    risk_metric.metric("High-risk orders", f"{len(queue):,}")
    average_metric.metric("Mean predicted probability", f"{filtered['probability'].mean():.1%}")
    counts = filtered["risk"].value_counts().reindex(list(RISK_COLORS), fill_value=0)
    distribution = counts.rename_axis("Risk").reset_index(name="Orders")
    st.plotly_chart(px.bar(distribution, x="Risk", y="Orders", color="Risk",
                           color_discrete_map=RISK_COLORS), use_container_width=True)

with detail:
    st.caption("Enter an order ID from the action queue or the input file.")
    order_id = st.text_input("Order ID", str(filtered.iloc[0][ID]))
    order = filtered.loc[filtered[ID].eq(order_id.strip())]
    if order.empty:
        st.info("Enter an order ID in the current scope.")
    else:
        row = order.iloc[0]
        st.metric(f"{row['risk']} risk", f"{row['probability']:.1%}")
        st.dataframe(order[DISPLAY].drop(columns=["probability", "risk"]), hide_index=True)
        effects = pd.Series(drivers(bundle, order), name="Probability change (percentage points)") * 100
        st.bar_chart(effects, horizontal=True)
        st.caption("Positive values show how much higher the order's score was relative to "
                   "substituting training reference values for that group. Groups can overlap, "
                   "and their changes cannot be added or interpreted as causal effects.")

with regional:
    grouped = filtered.groupby(["Order Region", "Shipping Mode"])["probability"].agg(["mean", "size"])
    means = grouped["mean"].unstack()
    counts = grouped["size"].unstack().reindex_like(means)
    heatmap = px.imshow(means, color_continuous_scale="YlOrRd", zmin=0, zmax=1,
                        aspect="auto", labels={"color": "Mean risk"})
    heatmap.update_traces(customdata=counts.to_numpy(),
                          hovertemplate="%{y} · %{x}<br>Mean risk %{z:.1%}<br>Orders %{customdata:,.0f}<extra></extra>")
    heatmap.update_coloraxes(colorbar_tickformat=".0%")
    heatmap.update_layout(height=max(430, 24 * len(means)))
    st.plotly_chart(heatmap, use_container_width=True)
    modes = filtered.groupby("Shipping Mode")["probability"].agg(
        orders="size", mean_predicted_probability="mean").reset_index()
    chart = px.bar(modes, x="Shipping Mode", y="mean_predicted_probability", hover_data=["orders"],
                   labels={"mean_predicted_probability": "Mean predicted probability"})
    chart.update_yaxes(tickformat=".0%", range=[0, 1])
    st.plotly_chart(chart, use_container_width=True)

with actions:
    if queue.empty:
        st.info("No orders meet the high-risk threshold.")
    else:
        st.caption("Highest risk first. Ties prioritize shorter schedules and earlier orders.")
        st.dataframe(queue[DISPLAY], hide_index=True,
                     column_config={"probability": st.column_config.NumberColumn("Probability", format="percent")})
        export = queue[DISPLAY].copy()
        # Prevent spreadsheet formula interpretation of user-supplied text.
        for column in [ID, "Market", "Order Region", "Shipping Mode", "Customer Segment"]:
            export[column] = export[column].map(
                lambda value: "'" + value if value.lstrip().startswith(("=", "+", "-", "@"))
                or value.startswith(("\t", "\r", "\n")) else value)
        st.download_button("Export high-risk queue", export.to_csv(index=False),
                           "high_risk_orders.csv", "text/csv")
