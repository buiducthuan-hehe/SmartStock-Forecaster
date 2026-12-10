"""A2: Data audit + kiểm tra chất lượng; tuyệt đối không tự xóa/sửa số bán.

Dùng cùng A1:
    from smartstock.data.scripts.data_collection import load_sales_data
    from smartstock.data.scripts.data_cleaning import audit_sales_data, clean_sales_data
    df = load_sales_data()
    result = audit_sales_data(df)
    clean = clean_sales_data(df)
"""
from __future__ import annotations

from typing import Any
import pandas as pd

REQUIRED_COLUMNS = ('date', 'store', 'item', 'sales')


def audit_sales_data(df: pd.DataFrame) -> dict[str, Any]:
    """Trả về báo cáo số lượng lỗi và ngày thiếu cho từng chuỗi store-item.

    'missing_days_total' tính khoảng ngày từ min đến max của TOÀN BỘ bảng.
    Đây là quy ước panel cân bằng của bộ Kaggle, không mặc định áp dụng
    cho mọi dữ liệu bán lẻ thực tế có sản phẩm ra mắt giữa kỳ.
    """
    absent = sorted(set(REQUIRED_COLUMNS) - set(df.columns))
    if absent:
        raise ValueError(f'Thiếu cột: {absent}')
    if df.empty:
        raise ValueError('Dữ liệu trống')

    data = df.loc[:, list(REQUIRED_COLUMNS)].copy()
    parsed_dates = pd.to_datetime(data['date'], format='%Y-%m-%d', errors='coerce')
    numbers = {col: pd.to_numeric(data[col], errors='coerce') for col in ('store','item','sales')}
    missing = int(data.isna().sum().sum())
    invalid_dates = int(parsed_dates.isna().sum())
    invalid_numbers = {col: int(val.isna().sum()) for col,val in numbers.items()}
    noninteger_numbers = {
        col: int(((val % 1 != 0) & val.notna()).sum()) for col,val in numbers.items()
    }
    invalid_ids = int(((numbers['store'] <= 0) | (numbers['item'] <= 0)).fillna(False).sum())
    negative_sales = int((numbers['sales'] < 0).sum())
    zero_sales = int((numbers['sales'] == 0).sum())
    duplicates = int(data.duplicated(subset=['date','store','item']).sum())

    missing_days_total = None
    incomplete_series = None
    first_date = last_date = None
    if not invalid_dates and not any(invalid_numbers.values()) and not any(noninteger_numbers.values()) and not duplicates:
        first_date = parsed_dates.min().date().isoformat()
        last_date = parsed_dates.max().date().isoformat()
        n_days = (parsed_dates.max().normalize() - parsed_dates.min().normalize()).days + 1
        panel = pd.DataFrame({
            'store': numbers['store'], 'item': numbers['item'],
            'date': parsed_dates.dt.normalize()
        })
        counts = panel.groupby(['store','item'])['date'].nunique()
        gap_counts = (n_days - counts).clip(lower=0)
        missing_days_total = int(gap_counts.sum())
        incomplete_series = int((gap_counts > 0).sum())

    return {
        'rows': int(len(data)),
        'missing_cells': missing,
        'invalid_dates': invalid_dates,
        'invalid_numbers': invalid_numbers,
        'noninteger_numbers': noninteger_numbers,
        'invalid_ids': invalid_ids,
        'duplicate_keys': duplicates,
        'negative_sales': negative_sales,
        'zero_sales': zero_sales,
        'missing_days_total': missing_days_total,
        'incomplete_series': incomplete_series,
        'first_date': first_date,
        'last_date': last_date,
    }


def clean_sales_data(df: pd.DataFrame) -> pd.DataFrame:
    """Xác thực dữ liệu Kaggle và sắp xếp theo store,item,date.

    Nếu có dữ liệu không hợp lệ, báo lỗi để người A xác định cách xử lý.
    Không drop duplicate / fillna / sửa sales tự động.
    """
    report = audit_sales_data(df)
    checks = {
        'missing_cells': report['missing_cells'],
        'invalid_dates': report['invalid_dates'],
        'invalid_ids': report['invalid_ids'],
        'duplicate_keys': report['duplicate_keys'],
        'negative_sales': report['negative_sales'],
    }
    checks.update({f'invalid_{k}': v for k,v in report['invalid_numbers'].items()})
    checks.update({f'noninteger_{k}': v for k,v in report['noninteger_numbers'].items()})
    if report['missing_days_total'] is not None:
        checks['missing_days_total'] = report['missing_days_total']
    failures = {k:v for k,v in checks.items() if v}
    if failures:
        raise ValueError(f'Dữ liệu không đạt kiểm tra A2: {failures}')

    clean = df.loc[:, list(REQUIRED_COLUMNS)].copy()
    clean['date'] = pd.to_datetime(clean['date'], format='%Y-%m-%d', errors='raise').dt.normalize()
    for col in ('store','item','sales'):
        clean[col] = pd.to_numeric(clean[col], errors='raise').astype('int64')
    return clean.sort_values(['store','item','date']).reset_index(drop=True)


if __name__ == '__main__':
    import json
    from smartstock.data.scripts.data_collection import load_sales_data
    raw = load_sales_data()
    print(json.dumps(audit_sales_data(raw), ensure_ascii=False, indent=2))
    cleaned = clean_sales_data(raw)
    print(f'A2 PASSED | Clean rows: {len(cleaned)}')
