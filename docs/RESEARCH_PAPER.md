# Pre-dispatch prediction of late delivery in global supply chains

**Unified Mentor internship study · APL Logistics scenario**

## Abstract

This study evaluates whether order information available before dispatch can prioritize deliveries for manual review. It models 62,897 eligible orders from the supplied internship attachment. A random forest selected on chronological validation achieved 0.738 ROC-AUC on 10,609 later orders. Its high-risk queue covered 29.9% of the holdout, with 90.4% precision and 46.8% recall. Shipping mode contributed the most to validation discrimination. A simpler logistic regression achieved slightly higher ROC-AUC on the holdout, and the benchmark has a striking shipping-mode pattern that warrants independent verification.

## 1. Research question and decision

Can a pre-dispatch score identify orders most likely to miss their scheduled delivery? The intended decision is which orders to review first once a shipping mode and planned duration are assigned. Reviewers can check carrier capacity, verify the promised service level, or contact customers as appropriate. The study does not measure whether those interventions reduce lateness or cost.

## 2. Dataset and cohort

The supplied CSV has 180,519 order lines and 40 fields. It omits order ID and order creation time. All shared values matched the [DataCo v5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) reference one-to-one after floating-point values were rounded to three decimal places. The rows were shuffled, so reconciliation used normalized row content. The reference supplies only order identity and timestamps. Predictors and labels come from the attachment. The publisher identifies the source as DataCo Global. The organization named in the internship scenario is the intended audience for the prototype.

The reconciliation produced 65,752 distinct orders and 62,897 eligible orders. The 2,855 exclusions represent canceled, inconsistent or otherwise unusable outcome records. The late label agrees with delivery status at the input-line level. Reconciliation uses the full shared record solely to recover historical identity and time. Pending-order scoring uses the order ID and timestamp provided by the operator.

The prediction unit is an order. Quantity and line value are summed across lines. Categories and line items are counted. Shared fields must agree within each order. Unusable numeric entries become missing and are imputed with training medians. Blank categories become Unknown and rare category levels are grouped. No eligible derived predictors were missing in this run. Features exclude direct identifiers, names, address information, actual shipping duration, delivery status, order status, profit and the target itself.

## 3. Exploratory data analysis

The training cohort contained 36,957 orders with 57.4% late. Lateness was the majority class. Class weighting handled the imbalance without synthesizing orders.

| Shipping mode | Training orders | Observed late share |
|---|---:|---:|
| First Class | 5,648 | 100.0% |
| Same Day | 1,999 | 46.2% |
| Second Class | 7,225 | 80.0% |
| Standard Class | 22,085 | 40.1% |

Among the eight most frequent training regions, observed lateness ranged from 56.6% in Oceania (2,808 orders) to 58.9% in Western Europe (4,637 orders). Large mode differences and much smaller regional differences motivate separate mode and region views. These are unadjusted historical rates. The 100% First Class rate should prompt an audit of benchmark construction, service definitions and label logic before operational transfer.

## 4. Methods

Shipping pressure divides order quantity by scheduled days with a one-day floor. An expedited indicator covers First Class and Same Day. Order complexity combines the number of lines and distinct categories. Historical market-region order share estimates relative workload using the training block only. It approximates volume and cannot measure live congestion. Calendar features capture month and weekday.

The model pipeline one-hot encodes categorical fields and scales numerical fields after median imputation. The candidates are class-weighted logistic regression, random forest and histogram gradient boosting. The study keeps whole orders and whole observed dates together.

| Stage | Order dates | Orders | Late share |
|---|---|---:|---:|
| Fit | 2015-01-01 to 2016-11-06 | 36,957 | 57.4% |
| Calibrate | 2016-11-07 to 2017-04-24 | 9,266 | 56.8% |
| Select model and threshold | 2017-04-25 to 2017-08-14 | 6,065 | 57.1% |
| Final holdout | 2017-08-15 to 2018-01-31 | 10,609 | 57.7% |

A sigmoid calibrator maps raw model scores to estimated probabilities. The candidate with the highest validation ROC-AUC is selected. For each candidate, the high threshold maximizes validation F1 subject to a 30% validation alert limit. The limit is a study assumption representing review capacity. Unconstrained validation F1 flagged nearly every order. The default medium cutoff is half the high cutoff and is an interface convention. The holdout was used to estimate performance after model and threshold selection.

## 5. Results

| Model | Validation ROC-AUC | Holdout ROC-AUC | Average precision | Brier | Precision | Recall | F1 | Holdout alert rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Logistic regression | 0.7431 | 0.747 | 0.838 | 0.188 | 90.0% | 47.3% | 0.620 | 30.3% |
| Random forest | 0.7437 | 0.738 | 0.835 | 0.190 | 90.4% | 46.8% | 0.617 | 29.9% |
| Gradient boosting | 0.7406 | 0.735 | 0.832 | 0.194 | 89.3% | 49.1% | 0.633 | 31.7% |

Average precision summarizes the precision-recall curve. Lower Brier scores indicate smaller mean squared probability errors. The holdout late prevalence was 57.7%, so a constant prevalence score would deliver average precision of 0.577. The validation ROC-AUC margin between random forest and logistic regression was under 0.001. The holdout reversed their ranking. A new time period would be needed to confirm a change in model selection.

For the validated random forest, risk bands were low below 39%, medium from 39% to below 78%, and high at or above 78%.

| Actual outcome | Below high threshold | At or above high threshold |
|---|---:|---:|
| On time or early | 4,185 | 304 |
| Late | 3,257 | 2,863 |

The queue surfaced 2,863 late orders across 3,167 alerts. More than half of late orders remained outside the high-risk queue. A lower threshold may catch more delays and increase workload. Validation capacity guides threshold selection, and actual alert volume can change over time.

## 6. Explanation and operational implications

Permuting shipping mode reduced validation ROC-AUC by 0.089 on a sample of 2,500 orders, followed by scheduled days (0.010) and region (0.007). The workload proxy and pressure index did not show positive standalone importance in this run. Correlated features can share signal, and permutation effects do not measure causation.

The dashboard compares each selected order with training reference values for shipping plan, region and market, order size, timing, and customer segment. It displays probability differences in percentage points. The comparisons overlap, can form uncommon combinations, and do not represent the effect of changing a shipping decision.

## 7. Limitations and recommendations

- Evaluate on recent shipments supplied by the participating operator. Verify that all scoring fields exist at the actual dispatch-planning checkpoint, and that outcomes have matured before the next training cutoff.
- Audit the benchmark shipping-mode artifact and check performance against a simple shipping-mode rule on independent data. Compare the forest and logistic baseline across multiple rolling time windows before choosing a production model.
- Validate calibration and false-negative rates by market, mode and segment, with minimum sample sizes for each comparison. Track outcome and feature drift after launch.
- Run a review-only pilot with a staffed daily queue. Log review time, escalation, subsequent delivery outcome and SLA breaches. Use a comparison group to estimate whether interventions improve outcomes.
- Collect timestamped carrier capacity or backlog data if real-time regional congestion is required. Keep the prototype focused on decision support and retain human approval for rerouting.

## Reference

Constante, F., Silva, F., and Pereira, A. (2019). *DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS*, Version 5. Mendeley Data. [DOI and dataset](https://doi.org/10.17632/8gx2fvg2k6.5)
