"""Full historical inventory simulation on the frozen Test period."""

import numpy as np
import pandas as pd

from smartstock.model.algorithms import data_access
from smartstock.model.features import MODEL_FEATURES, make_model_frame
from smartstock.model.model_registry import load_model_bundle

from smartstock.simulation.simulator import SimConfig, simulate
from smartstock.simulation.policies import (
    FixedThresholdPolicy,
    ForecastPolicy,
    initial_stock_from_train,
)
from smartstock.simulation.metrics import aggregate_kpis


def main():
    out = data_access.PROCESSED_DIR

    if not (out / "final_test_lock.json").exists():
        raise RuntimeError("Complete final evaluation first.")

    splits = data_access.load_splits(
        include_test=True,
        source="role_a",
    )

    model, metadata = load_model_bundle()

    if metadata["trained_through"] != data_access.VAL_END:
        raise ValueError("Unexpected model training cutoff.")

    sigma_table = pd.read_csv(
        out / "validation_sigma_by_item.csv"
    )

    lead_time = 2
    z = 1.65

    all_logs = []
    all_kpis = []

    grouped = {
        "fixed_threshold": [],
        "forecast": [],
    }

    print("=== INVENTORY SIMULATION ===")
    print("Store: 1")
    print("Items: 20")
    print("Test days: 92")
    print("Lead time:", lead_time)

    for item in range(1, 21):

        train = splits.train[
            (splits.train.store == 1) &
            (splits.train.item == item)
        ].sort_values("date")

        val = splits.val[
            (splits.val.store == 1) &
            (splits.val.item == item)
        ].sort_values("date")

        test = splits.test[
            (splits.test.store == 1) &
            (splits.test.item == item)
        ].sort_values("date")

        assert len(test) == 92

        history = pd.concat(
            [train, val, test],
            ignore_index=True,
        ).sort_values("date").reset_index(drop=True)

        start = len(train) + len(val)

        # Build forecasts for every Test decision date.
        # Future calendar dates are known, future sales are not.
        rows = []

        for day in test.date:
            origin = day - pd.Timedelta(days=1)

            for h in range(1, 8):
                rows.append({
                    "store": 1,
                    "item": item,
                    "origin_date": origin,
                    "forecast_date": origin + pd.Timedelta(days=h),
                    "horizon": h,
                })

        grid = pd.DataFrame(rows)

        features = make_model_frame(history, grid)

        features["prediction"] = np.maximum(
            model.predict(features[MODEL_FEATURES]),
            0,
        )

        forecasts = {}

        for origin, frame in features.groupby("origin_date"):
            forecasts[pd.Timestamp(origin)] = (
                frame.sort_values("horizon")
                .prediction.to_numpy()
            )

        def provider(past):
            origin = pd.Timestamp(
                history.iloc[len(past) - 1]["date"]
            )
            return forecasts[origin]

        sigma_rows = sigma_table[
            (sigma_table.store == 1) &
            (sigma_table.item_id == item) &
            (sigma_table.model_name == "LightGBM") &
            (sigma_table.horizon == 1) &
            (sigma_table.split == "validation")
        ]

        if len(sigma_rows) != 1:
            raise ValueError(f"Invalid sigma for item {item}")

        sigma = float(sigma_rows.iloc[0].sigma)

        if not np.isfinite(sigma) or sigma < 0:
            raise ValueError(f"Invalid sigma for item {item}")

        initial_stock = initial_stock_from_train(
            train.sales.to_numpy(),
            lead_time,
        )

        cfg = SimConfig(
            lead_time=lead_time,
            warmup=0,
            initial_stock=initial_stock,
        )

        policies = [
            FixedThresholdPolicy.from_train(
                train.sales.to_numpy(),
                lead_time,
                z,
            ),
            ForecastPolicy(provider, sigma, z),
        ]

        for policy in policies:

            result = simulate(
                history.sales.to_numpy(),
                policy,
                cfg,
                start=start,
                dates=history.date.tolist(),
            )

            kpis = result.kpis()

            grouped[policy.name].append(kpis)

            all_kpis.append({
                "store": 1,
                "item_id": item,
                "policy": policy.name,
                "initial_stock": initial_stock,
                **kpis,
            })

            for row in result.log:
                all_logs.append({
                    "store": 1,
                    "item_id": item,
                    "policy": policy.name,
                    **row,
                })

        print(f"Item {item:02d}: PASSED")

    overall = pd.DataFrame([
        {"policy": name, **aggregate_kpis(values)}
        for name, values in grouped.items()
    ])

    daily = pd.DataFrame(all_logs)
    by_item = pd.DataFrame(all_kpis)

    assert len(daily) == 3680
    assert len(by_item) == 40
    assert (daily.on_hand_end >= 0).all()
    assert (daily.demand == daily.served + daily.lost).all()

    daily.to_csv(
        out / "simulation_daily.csv", index=False
    )

    by_item.to_csv(
        out / "simulation_metrics_by_item.csv", index=False
    )

    overall.to_csv(
        out / "simulation_metrics_overall.csv", index=False
    )

    print("\n=== SIMULATION RESULTS ===")

    columns = [
        "policy",
        "total_demand",
        "total_lost",
        "stockout_days",
        "fill_rate",
        "avg_on_hand",
        "n_orders",
        "total_ordered",
    ]

    print(overall[columns].to_string(index=False))

    print("\nDaily records:", len(daily))
    print("Item-policy results:", len(by_item))
    print("SIMULATION PASSED")


if __name__ == "__main__":
    main()
