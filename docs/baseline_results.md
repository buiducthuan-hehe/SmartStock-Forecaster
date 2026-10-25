# SmartStock - Baseline Evaluation

## 1. Dataset

- Store: 1
- Items: 1-20
- Train: 2013-01-01 to 2016-12-31
- Validation: 2017-01-01 to 2017-09-30
- Test: 2017-10-01 to 2017-12-31 (not evaluated)
- Forecast horizon: 7 days
- Evaluation: Rolling-origin, daily starts

## 2. Baseline Methods

- Last Value: Repeat the most recent observed sale.
- Seasonal Naive: Use the same weekday from the previous week.

## 3. Validation Results

| Model | MAE | WAPE (%) |
|---|---:|---:|
| Last Value | 11.656 | 20.670 |
| Seasonal Naive | 8.521 | 15.111 |

## 4. Findings

- Seasonal Naive has lower MAE on all 20 selected items.
- Relative MAE improvement: 26.90%.
- Horizon 7 predictions are identical for both baselines.
- Forecast windows overlap and are not independent samples.

## 5. Limitations

- Results are from Validation, not the final Test.
- Sales are used as a proxy for demand.
- The dataset does not provide real inventory records.
- Inventory replenishment will be evaluated separately.

## 6. Next Steps

- Train LightGBM and ETS.
- Compare models using the same validation protocol.
- Keep Test untouched until final evaluation.
