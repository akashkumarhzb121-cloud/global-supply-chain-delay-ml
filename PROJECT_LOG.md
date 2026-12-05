# Project log

## 1. Define the prediction

Created a separate repository, defined the pre-dispatch scoring point and identified DataCo v5 as the benchmark. Raw inputs and generated artifacts stay local. Each stage below records how to verify and modify the corresponding work.

## 2. Prepare orders

Edit risk/data.py to change the pre-dispatch input contract or feature formulas. It aggregates line items once per order, validates shared fields, quarantines conflicting or unusable training orders and omits canceled deliveries from the lateness endpoint. Scheduled zero-day orders use one as the pressure denominator. Region workload uses training order share and is a historical proxy for volume.
