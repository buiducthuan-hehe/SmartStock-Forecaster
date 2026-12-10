"""Interactive planning scenario; does not modify the inventory ledger."""
from pathlib import Path
import math
import os
from smartstock.simulation.policies import safety_stock
from smartstock.data.ledger import InventoryLedger
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from backend.services import ForecastService, ForecastUnavailableError
from smartstock.simulation import FixedThresholdPolicy, ForecastPolicy, SimConfig, simulate

router = APIRouter(prefix='/planning', tags=['planning'])
ROOT = Path(__file__).resolve().parents[1]

def read_sigma(item_id):
    df = pd.read_csv(ROOT / 'smartstock/data/processed/validation_sigma_by_item.csv')
    rows = df[(df.store == 1) & (df.item_id == item_id) & (df.model_name == 'LightGBM') & (df.horizon == 1) & (df.split == 'validation')]
    if len(rows) != 1:
        raise ValueError('Missing or duplicate validation sigma')
    row = rows.iloc[0]
    sigma = float(row.sigma)
    if not math.isfinite(sigma) or sigma < 0 or int(row.n_samples) != 267:
        raise ValueError('Invalid validation sigma')
    return {'item_id': item_id, 'sigma': sigma, 'n_samples': int(row.n_samples), 'source': 'validation'}

@router.get('/sigma')
def sigma_info(item_id: int = Query(ge=1, le=20)):
    try:
        return read_sigma(item_id)
    except (ValueError, OSError, KeyError) as exc:
        raise HTTPException(503, str(exc)) from exc

@router.get('/recommendation')
def recommendation(item_id: int = Query(ge=1, le=20), lead_time: int = Query(2, ge=1, le=6), z: float = Query(1.65, ge=0, le=5), on_order: int = Query(0, ge=0)):
    try:
        info = read_sigma(item_id)
        rows = ForecastService().get_forecast(item_id, lead_time + 1)
        if rows[0]['is_mock']:
            raise ValueError('Real forecast required')
        hand = InventoryLedger(os.getenv('SMARTSTOCK_LEDGER_DB') or None).get_inventory(item_id)[0]['on_hand']
        ss = safety_stock(info['sigma'], lead_time, z)
        need = sum(r['predicted_sales'] for r in rows)
        target = math.ceil(need + ss)
        return {**info, 'on_hand': hand, 'on_order': on_order, 'need': need, 'safety_stock': ss, 'target_stock': target, 'order_qty': max(0, target-hand-on_order)}
    except (ValueError, OSError, KeyError, ForecastUnavailableError) as exc:
        raise HTTPException(503, str(exc)) from exc

@router.get('/evaluation')
def evaluation():
    try:
        folder = ROOT / 'smartstock/data/processed'
        result = {}
        for split, prefix in [('validation','benchmark'), ('test','final_test')]:
            path = folder / f'{prefix}_metrics_overall.csv'
            result[split] = pd.read_csv(path).replace([float('inf'),float('-inf')],float('nan')).astype(object).where(lambda x: x.notna(), None).to_dict('records') if path.exists() else []
        return result
    except (ValueError, OSError) as exc:
        raise HTTPException(503, str(exc)) from exc

@router.get('/simulation')
def simulation(item_id: int = Query(ge=1, le=20), lead_time: int = Query(2, ge=1, le=6), initial_stock: int = Query(ge=0), z: float = Query(1.65, ge=0, le=5), multiplier: float = Query(1, ge=0.5, le=3)):
    try:
        sigma = read_sigma(item_id)['sigma']
        forecast = ForecastService().get_forecast(item_id, 7)
        if forecast[0]['is_mock']:
            raise ValueError('Real forecast required')
        raw = pd.read_csv(ROOT / 'smartstock/data/raw_data/train.csv')
        raw = raw[(raw.store == 1) & (raw.item == item_id)].copy()
        raw['date'] = pd.to_datetime(raw.date)
        train = raw[raw.date < '2017-01-01'].sales.to_numpy()
        dates = [r['forecast_date'] for r in forecast][:7-lead_time]
        actual = raw.set_index('date').sales.reindex(pd.to_datetime(dates))
        if actual.isna().any():
            raise ValueError('Missing historical demand')
        demand = [int(math.floor(float(x)*multiplier+0.5)) for x in actual]
        values = [r['predicted_sales'] for r in forecast]
        cfg = SimConfig(lead_time=lead_time, warmup=0, initial_stock=initial_stock)
        policies = [FixedThresholdPolicy.from_train(train, lead_time, z), ForecastPolicy(lambda history: values[len(history):], sigma, z)]
        results = []
        for policy in policies:
            result = simulate(demand, policy, cfg, dates=dates)
            kpis = {k: (None if isinstance(v,float) and not math.isfinite(v) else v) for k,v in result.kpis().items()}
            results.append({'name':policy.name,'kpis':kpis,'timeline':result.log})
        return {'days':len(dates),'results':results,'origin':forecast[0]['as_of_date'],'sigma_source':'validation','multiplier':multiplier}
    except (ValueError, OSError, KeyError, ForecastUnavailableError) as exc:
        raise HTTPException(422, str(exc)) from exc

@router.get('/simulation-report')
def simulation_report(item_id: int = Query(0, ge=0, le=20)):
    try:
        folder = ROOT / 'smartstock/data/processed'

        overall = pd.read_csv(
            folder / 'simulation_metrics_overall.csv'
        )

        by_item = pd.read_csv(
            folder / 'simulation_metrics_by_item.csv'
        )

        daily = pd.read_csv(
            folder / 'simulation_daily.csv'
        )

        if item_id:
            by_item = by_item[by_item.item_id == item_id]
            daily = daily[daily.item_id == item_id]

        def records(df):
            return (
                df.replace(
                    [float('inf'), float('-inf')],
                    float('nan')
                )
                .astype(object)
                .where(lambda x: x.notna(), None)
                .to_dict('records')
            )

        return {
            'store': 1,
            'start_date': '2017-10-01',
            'end_date': '2017-12-31',
            'days': 92,
            'n_items': 20,
            'selected_item': item_id,
            'lead_time': 2,
            'z': 1.65,
            'inventory_is_simulated': True,
            'overall': records(overall),
            'by_item': records(by_item),
            'daily': records(daily),
        }

    except (ValueError, OSError, KeyError) as exc:
        raise HTTPException(503, str(exc)) from exc
