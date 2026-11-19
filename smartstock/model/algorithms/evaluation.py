
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from typing import Iterable
import numpy as np
import pandas as pd
HORIZON_MAX = 7
KEY_LONG = ["store", "item_id", "origin_date", "forecast_date", "horizon"]
LONG_COLUMNS = KEY_LONG + ["actual_sales", "model_name", "predicted_sales"]
DOW_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# metrics 
def _pair(actual: Iterable[float], predicted: Iterable[float], name: str):
    a = np.asarray(list(actual), dtype=float)
    p = np.asarray(list(predicted), dtype=float)
    if a.shape != p.shape:
        raise ValueError("actual va predicted phai co cung kich thuoc.")
    if a.size == 0:
        raise ValueError(f"Khong the tinh {name} tren tap rong.")
    if not np.isfinite(a).all() or not np.isfinite(p).all():
        raise ValueError(f"Du lieu tinh {name} phai la so huu han.")
    return a, p

def calculate_mae(actual: Iterable[float], predicted: Iterable[float]) -> float:
    """Mean Absolute Error; cang thap cang tot."""
    a, p = _pair(actual, predicted, "MAE")
    return float(np.mean(np.abs(a - p)))

def calculate_wape(actual: Iterable[float], predicted: Iterable[float]) -> float:
    """WAPE theo phan tram (0-100). Mau so bang 0 thi tra NaN."""
    a, p = _pair(actual, predicted, "WAPE")
    denominator = float(np.sum(np.abs(a)))
    if denominator == 0:
        return float("nan")
    return float(np.sum(np.abs(a - p)) / denominator * 100.0)

def calculate_bias(actual: Iterable[float], predicted: Iterable[float]) -> float:
    """Sai so trung binh co dau (predicted - actual). Duong = du bao cao hon thuc te."""
    a, p = _pair(actual, predicted, "bias")
    return float(np.mean(p - a))

def calculate_bias_pct(actual: Iterable[float], predicted: Iterable[float]) -> float:
    """Tong (predicted - actual) / tong actual x 100. Mau so 0 -> NaN."""
    a, p = _pair(actual, predicted, "bias_pct")
    denominator = float(np.sum(np.abs(a)))
    if denominator == 0:
        return float("nan")
    return float(np.sum(p - a) / denominator * 100.0)

# điểm khởi đầu trượt
def make_rolling_origin_frame(
    history: pd.DataFrame,
    first_origin,
    last_date,
    horizon: int = HORIZON_MAX,
    step: int = 1,
) -> pd.DataFrame:
    """Sinh khung rolling-origin: moi origin du bao `horizon` ngay tiep theo.
    Cot tra ve: store, item, origin_date, forecast_date, horizon, target_sales
    (cung schema voi val_features_7d.csv cua Role A).
    origin dau tien = first_origin; origin cuoi = last_date - horizon ngay,
    de moi forecast_date deu nam trong [.., last_date].
    """
    if horizon < 1 or step < 1:
        raise ValueError("horizon va step phai >= 1.")
    hist = history[["store", "item", "date", "sales"]].copy()
    hist["date"] = pd.to_datetime(hist["date"]).astype("datetime64[ns]")

    first = pd.Timestamp(first_origin)
    last = pd.Timestamp(last_date)
    last_origin = last - pd.Timedelta(days=horizon)
    if last_origin < first:
        raise ValueError("Khoang thoi gian qua ngan cho mot origin day du.")
    origins = pd.date_range(first, last_origin, freq=f"{step}D").astype("datetime64[ns]")

    series = hist[["store", "item"]].drop_duplicates()
    grid = series.merge(pd.DataFrame({"origin_date": origins}), how="cross")
    grid = grid.merge(pd.DataFrame({"horizon": range(1, horizon + 1)}), how="cross")
    grid["forecast_date"] = (
        grid["origin_date"] + pd.to_timedelta(grid["horizon"], unit="D")
    ).astype("datetime64[ns]")

    truth = hist.rename(columns={"date": "forecast_date", "sales": "target_sales"})
    out = grid.merge(
        truth, on=["store", "item", "forecast_date"], how="left", validate="many_to_one"
    )
    if out["target_sales"].isna().any():
        raise ValueError("Co forecast_date khong co sales trong history.")
    columns = ["store", "item", "origin_date", "forecast_date", "horizon", "target_sales"]
    return out[columns].sort_values(
        ["store", "item", "origin_date", "horizon"]
    ).reset_index(drop=True)

def build_reference(features: pd.DataFrame) -> pd.DataFrame:
    """Chuyen khung features (item, target_sales) thanh tham chieu (item_id, actual_sales)."""
    ref = features.rename(columns={"item": "item_id", "target_sales": "actual_sales"})
    ref = ref[KEY_LONG + ["actual_sales"]].copy()
    ref["origin_date"] = pd.to_datetime(ref["origin_date"]).astype("datetime64[ns]")
    ref["forecast_date"] = pd.to_datetime(ref["forecast_date"]).astype("datetime64[ns]")
    ref["horizon"] = ref["horizon"].astype(int)
    if ref.duplicated(KEY_LONG).any():
        raise ValueError("Tham chieu co khoa (store,item_id,origin,forecast,horizon) bi trung.")
    return ref.sort_values(KEY_LONG).reset_index(drop=True)

# lược đồ dự báo
def standardize_prediction_long(
    pred: pd.DataFrame, model_name: str | None = None
) -> pd.DataFrame:
    """Chuan hoa file du bao cua mot mo hinh (vd. C) ve schema dai chung."""
    df = pred.copy()
    if "item" in df.columns and "item_id" not in df.columns:
        df = df.rename(columns={"item": "item_id"})
    if "model_name" not in df.columns:
        if not model_name:
            raise ValueError("File du bao thieu cot model_name (hoac truyen --model-name).")
        df["model_name"] = model_name

    required = set(KEY_LONG + ["model_name", "predicted_sales"])
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Du bao thieu cot: {sorted(missing)}")

    df["origin_date"] = pd.to_datetime(df["origin_date"]).astype("datetime64[ns]")
    df["forecast_date"] = pd.to_datetime(df["forecast_date"]).astype("datetime64[ns]")
    df["horizon"] = pd.to_numeric(df["horizon"], errors="raise").astype(int)
    df["predicted_sales"] = pd.to_numeric(df["predicted_sales"], errors="raise")

    if not df["horizon"].between(1, HORIZON_MAX).all():
        raise ValueError(f"horizon phai nam trong 1..{HORIZON_MAX}.")
    gap = (df["forecast_date"] - df["origin_date"]).dt.days
    if not gap.eq(df["horizon"]).all():
        raise ValueError("forecast_date - origin_date phai bang horizon.")
    if not np.isfinite(df["predicted_sales"].to_numpy(float)).all():
        raise ValueError("predicted_sales co NaN/inf.")
    if df.duplicated(KEY_LONG + ["model_name"]).any():
        raise ValueError("Du bao co khoa bi trung trong cung mot model_name.")
    return df


def align_to_reference(pred_long: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    """Dam bao moi mo hinh du bao DUNG tap mau cua tham chieu, roi gan actual_sales."""
    ref_keys = reference[KEY_LONG]
    ref_index = pd.MultiIndex.from_frame(ref_keys)
    parts = []
    for model, group in pred_long.groupby("model_name", sort=True):
        g_index = pd.MultiIndex.from_frame(group[KEY_LONG])
        missing = ref_index.difference(g_index)
        extra = g_index.difference(ref_index)
        if len(missing) or len(extra):
            raise ValueError(
                f"Mo hinh '{model}' khong khop tap mau tham chieu: "
                f"thieu {len(missing):,} khoa, thua {len(extra):,} khoa. "
                "B va C phai dung cung origin/horizon."
            )
        merged = group.drop(columns=["actual_sales"], errors="ignore").merge(
            reference, on=KEY_LONG, how="left", validate="one_to_one"
        )
        if "actual_sales" in group.columns:
            supplied = group.sort_values(KEY_LONG)["actual_sales"].to_numpy(float)
            official = merged.sort_values(KEY_LONG)["actual_sales"].to_numpy(float)
            known = ~np.isnan(supplied)  # file khong gui actual_sales -> bo qua so khop
            if known.any() and not np.allclose(supplied[known], official[known]):
                raise ValueError(
                    f"actual_sales trong file cua '{model}' khong khop Validation goc."
                )
        parts.append(merged[LONG_COLUMNS])
    return pd.concat(parts, ignore_index=True).sort_values(
        ["model_name"] + KEY_LONG
    ).reset_index(drop=True)

# các bảng chỉ số
def _grouped(frame: pd.DataFrame, group_columns: list[str], extended: bool) -> pd.DataFrame:
    rows = []
    if group_columns:
        arg = group_columns[0] if len(group_columns) == 1 else group_columns
        groups = frame.groupby(arg, dropna=False, sort=True)
    else:
        groups = [((), frame)]
    for keys, group in groups:
        if not isinstance(keys, tuple):
            keys = (keys,)
        info = dict(zip(group_columns, keys))
        for model, sub in group.groupby("model_name", sort=True):
            row = {
                **info,
                "model_name": model,
                "n_samples": int(len(sub)),
                "MAE": calculate_mae(sub["actual_sales"], sub["predicted_sales"]),
                "WAPE": calculate_wape(sub["actual_sales"], sub["predicted_sales"]),
            }
            if extended:
                row["bias"] = calculate_bias(sub["actual_sales"], sub["predicted_sales"])
                row["bias_pct"] = calculate_bias_pct(sub["actual_sales"], sub["predicted_sales"])
            rows.append(row)
    return pd.DataFrame(rows)

def evaluate_long(long: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Tong the, theo item, theo horizon, theo item+horizon (moi mo hinh)."""
    missing = set(LONG_COLUMNS) - set(long.columns)
    if missing:
        raise ValueError(f"Bang long thieu cot: {sorted(missing)}")
    return {
        "overall": _grouped(long, [], False),
        "by_item": _grouped(long, ["item_id"], False),
        "by_horizon": _grouped(long, ["horizon"], False),
        "by_item_horizon": _grouped(long, ["item_id", "horizon"], False),
    }

def build_benchmark(long: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Benchmark so sanh nhieu mo hinh: bang metrics + xep hang + mo hinh tot nhat."""
    tables = evaluate_long(long)

    overall = tables["overall"].copy()
    overall["rank_MAE"] = overall["MAE"].rank(method="min").astype(int)
    overall["rank_WAPE"] = overall["WAPE"].rank(method="min", na_option="bottom").astype(int)
    overall = overall.sort_values(["rank_WAPE", "model_name"]).reset_index(drop=True)

    by_item = tables["by_item"]
    valid = by_item.dropna(subset=["WAPE"])
    best = valid.loc[valid.groupby("item_id")["WAPE"].idxmin()]
    best_by_item = best[["item_id", "model_name", "MAE", "WAPE"]].rename(
        columns={"model_name": "best_model", "MAE": "best_MAE", "WAPE": "best_WAPE"}
    ).reset_index(drop=True)

    wape_by_horizon = tables["by_horizon"].pivot(
        index="horizon", columns="model_name", values="WAPE"
    ).reset_index()
    wape_by_horizon.columns.name = None
    mae_by_horizon = tables["by_horizon"].pivot(
        index="horizon", columns="model_name", values="MAE"
    ).reset_index()
    mae_by_horizon.columns.name = None

    return {
        **tables,
        "overall": overall,
        "best_by_item": best_by_item,
        "wape_by_horizon": wape_by_horizon,
        "mae_by_horizon": mae_by_horizon,
    }

# phân tích lỗi
def error_analysis(long: pd.DataFrame, top_n: int = 10) -> dict[str, pd.DataFrame]:
    """Phan tich loi: theo thu (ngay du bao), thang, item, horizon, va cac o te nhat."""
    frame = long.copy()
    frame["day_of_week"] = frame["forecast_date"].dt.dayofweek.map(dict(enumerate(DOW_NAMES)))
    frame["month"] = frame["forecast_date"].dt.strftime("%Y-%m")

    by_dow = _grouped(frame, ["day_of_week"], True)
    by_dow["day_of_week"] = pd.Categorical(by_dow["day_of_week"], DOW_NAMES, ordered=True)
    by_dow = by_dow.sort_values(["model_name", "day_of_week"]).reset_index(drop=True)

    by_item_horizon = _grouped(frame, ["item_id", "horizon"], True)
    worst = (
        by_item_horizon.dropna(subset=["WAPE"])
        .sort_values(["model_name", "WAPE"], ascending=[True, False])
        .groupby("model_name", sort=True)
        .head(top_n)
        .reset_index(drop=True)
    )
    return {
        "by_day_of_week": by_dow,
        "by_month": _grouped(frame, ["month"], True),
        "by_item_bias": _grouped(frame, ["item_id"], True),
        "by_horizon_bias": _grouped(frame, ["horizon"], True),
        "worst_item_horizon": worst,
    }


# hợp đồng
def reference_fingerprint(reference: pd.DataFrame) -> str:
    """SHA-256 cua tap khoa (origin/horizon/item) de B va C kiem tra dung cung mau."""
    keys = reference[KEY_LONG].copy()
    keys["origin_date"] = pd.to_datetime(keys["origin_date"]).dt.strftime("%Y-%m-%d")
    keys["forecast_date"] = pd.to_datetime(keys["forecast_date"]).dt.strftime("%Y-%m-%d")
    keys = keys.sort_values(KEY_LONG)
    payload = keys.to_csv(index=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

def build_contract(reference: pd.DataFrame, split: str, models: list[str]) -> dict:
    return {
        "split": split,
        "horizon_range": [1, HORIZON_MAX],
        "metrics": {
            "MAE": "mean(abs(actual - predicted))",
            "WAPE": "sum(abs(actual - predicted)) / sum(abs(actual)) * 100; mau so 0 -> NaN",
        },
        "join_key": KEY_LONG,
        "n_rows": int(len(reference)),
        "n_series": int(reference[["store", "item_id"]].drop_duplicates().shape[0]),
        "n_origins": int(reference["origin_date"].nunique()),
        "first_origin": str(reference["origin_date"].min().date()),
        "last_origin": str(reference["origin_date"].max().date()),
        "last_forecast_date": str(reference["forecast_date"].max().date()),
        "keys_sha256": reference_fingerprint(reference),
        "models": sorted(models),
    }

# report
def overall_to_markdown(overall: pd.DataFrame) -> str:
    """Bang MAE/WAPE cho bao cao, sinh tu ket qua that."""
    lines = ["| Mô hình | MAE | WAPE (%) | Hạng WAPE |", "|---|---:|---:|---:|"]
    for row in overall.sort_values("rank_WAPE").itertuples(index=False):
        wape = "NaN" if pd.isna(row.WAPE) else f"{row.WAPE:.2f}"
        lines.append(f"| {row.model_name} | {row.MAE:.3f} | {wape} | {row.rank_WAPE} |")
    return "\n".join(lines) + "\n"

def write_benchmark(
    long: pd.DataFrame,
    reference: pd.DataFrame,
    out_dir: str | Path,
    split: str = "validation",
    prefix: str = "benchmark",
) -> dict[str, Path]:
    """Ghi toan bo benchmark + phan tich loi + hop dong + bang bao cao vao out_dir."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    bench = build_benchmark(long)
    errors = error_analysis(long)
    written: dict[str, Path] = {}

    def save(name: str, frame: pd.DataFrame) -> None:
        path = out / name
        frame.to_csv(path, index=False)
        written[name] = path

    save(f"{prefix}_predictions_long.csv", long)
    for key in ["overall", "by_item", "by_horizon", "by_item_horizon",
                "best_by_item", "wape_by_horizon", "mae_by_horizon"]:
        save(f"{prefix}_metrics_{key}.csv", bench[key])
    for key, frame in errors.items():
        save(f"{prefix}_errors_{key}.csv", frame)

    contract = build_contract(reference, split, list(long["model_name"].unique()))
    contract_path = out / f"{prefix}_contract.json"
    contract_path.write_text(json.dumps(contract, indent=2, ensure_ascii=False), encoding="utf-8")
    written[contract_path.name] = contract_path

    md = (
        f"# Bảng metrics ({split}) – sinh tự động\n\n"
        f"Mẫu: {contract['n_rows']:,} dòng, {contract['n_origins']} origin, "
        f"horizon 1..{HORIZON_MAX}. Mã khóa mẫu: `{contract['keys_sha256'][:16]}`.\n\n"
        + overall_to_markdown(bench["overall"])
    )
    md_path = out / f"{prefix}_report_table.md"
    md_path.write_text(md, encoding="utf-8")
    written[md_path.name] = md_path
    return written
