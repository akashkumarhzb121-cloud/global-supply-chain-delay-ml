# Executive summary for government stakeholders

## Decision in brief

The internship prototype ranks pending shipments for pre-dispatch review. It supports a limited evaluation pilot focused on whether earlier review improves delivery reliability. The evidence comes from a historical DataCo-derived benchmark supplied with the internship. Operator-specific performance and public-sector logistics impacts remain to be measured.

| Measure | Historical result |
|---|---:|
| Orders in the final holdout | 10,609 |
| Orders flagged for high-priority review | 3,167 (29.9%) |
| Flagged orders that were late | 2,863 (90.4% of alerts) |
| Late orders found by the alert queue | 46.8% |
| Model discrimination (ROC-AUC) | 0.738 |

The queue concentrated late orders for review but missed 3,257 of the 6,120 late deliveries. Shipping mode was the strongest predictor, and every First Class order in training was labeled late. Verify this unusual pattern before relying on the model in a different network.

## Pilot and oversight

1. Agree on a trial scope, daily review capacity and accountable operations lead. Use recent routes with reliable promised and delivered dates.
2. Score orders initially in parallel with existing planning. Give reviewers the risk probability, key factors and timestamp. Record which alerts were reviewed and acted on.
3. Monitor late-delivery recall, false alerts, SLA breaches, review time and intervention costs. Compare outcomes with existing practice among comparable routes, and check geographic and service-level coverage.
4. Retain order-level scoring and outcome records only as needed for review and evaluation. Restrict dashboard access and require human approval for service changes.

Publish aggregated pilot findings and expand only once measured benefits justify operational cost. The prototype did not measure avoided penalties, customer retention or intervention effectiveness.

See the [research paper](RESEARCH_PAPER.md) for the method, error counts and evidence limits.
