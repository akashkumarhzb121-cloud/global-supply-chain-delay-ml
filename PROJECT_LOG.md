# Project log

## 1. Define the prediction

Created a separate repository, defined the pre-dispatch scoring point and identified DataCo v5 as the benchmark. Raw inputs and generated artifacts stay local. Each stage below records how to verify and modify the corresponding work.

## 2. Prepare orders

Edit risk/data.py to change the pre-dispatch input contract or feature formulas. It aggregates line items once per order, validates shared fields, quarantines conflicting or unusable training orders and omits canceled deliveries from the lateness endpoint. Scheduled zero-day orders use one as the pressure denominator. Region workload uses training order share and is a historical proxy for volume.

## 3. Train, calibrate and evaluate

Run python -m risk.train. Edit risk/train.py to change candidate models, time splits, or threshold selection. Training uses class weights. A later block fits the probability calibrators. Validation selects the model by ROC-AUC and each high-risk threshold by F1 subject to the validation alert capacity. The most recent block measures generalization. The medium threshold starts at half the high threshold as a dashboard convention. Edit risk/scoring.py to change the feature groups used in order explanations.

## 4. Review risks in Streamlit

Run python -m streamlit run app.py after training. Edit app.py to change the workflow, display columns or filters. Historical holdout is the default view. Switch to Upload pending orders to score fresh CSV lines. Use the order ID to inspect local risk drivers and export the currently filtered high-risk queue.


## 5. Reconcile the supplied internship data

APL_Logistics.csv has 180,519 lines and lacks order IDs and order timestamps. Its row order differs from the public release. risk/reconcile.py checks that rounding numeric values to three decimal places produces a unique, complete match across all 40 shared columns, then copies only order IDs and timestamps. Model features and labels use the supplied CSV values. Both input files stay local.

The original F1-only rule flagged nearly all validation orders. The updated rule maximizes F1 subject to a default validation alert capacity of 30%, a configurable study assumption. Use --max-alert-rate to test a different review capacity. The final holdout alert rate can differ from the validation limit.
