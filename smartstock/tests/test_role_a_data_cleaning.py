"""A2 Data Cleaning tests; chạy: python -m pytest smartstock/tests/test_role_a_data_cleaning.py -q"""
import pandas as pd
import pytest
from smartstock.data.scripts.data_cleaning import audit_sales_data, clean_sales_data


def sample_data():
    return pd.DataFrame({
        'date': pd.to_datetime(['2017-01-02','2017-01-01','2017-01-03']),
        'store': [1,1,1], 'item': [1,1,1], 'sales':[5,0,7],
    })


def test_clean_preserves_zero_and_sorts():
    raw = sample_data()
    cleaned = clean_sales_data(raw)
    assert cleaned['sales'].tolist() == [0,5,7]
    assert raw['sales'].tolist() == [5,0,7]  # không làm biến đổi đầu vào
    assert audit_sales_data(cleaned)['zero_sales'] == 1


def test_duplicate_raises():
    df=sample_data()
    df=pd.concat([df, df.iloc[[0]]],ignore_index=True)
    with pytest.raises(ValueError,match='duplicate_keys'):
        clean_sales_data(df)


def test_missing_day_raises():
    df=sample_data().iloc[[0,1]]
    df.loc[df.index[0],'date']=pd.Timestamp('2017-01-03')
    with pytest.raises(ValueError,match='missing_days_total'):
        clean_sales_data(df)


def test_negative_sales_raises():
    df=sample_data()
    df.loc[0,'sales']=-1
    with pytest.raises(ValueError,match='negative_sales'):
        clean_sales_data(df)


def test_null_raises():
    df=sample_data()
    df.loc[0,'sales']=None
    with pytest.raises(ValueError,match='missing_cells'):
        clean_sales_data(df)


def test_invalid_date_raises():
    df=sample_data()
    df['date']=df['date'].astype(str)
    df.loc[0,'date']='invalid'
    with pytest.raises(ValueError,match='invalid_dates'):
        clean_sales_data(df)


def test_missing_column_raises():
    with pytest.raises(ValueError, match='Thiếu cột'):
        audit_sales_data(sample_data().drop(columns='sales'))


def test_separate_series_detects_missing_day():
    df=sample_data()
    second=sample_data()
    second['item']=2
    second=second.iloc[[0,2]]  # item 2 thiếu ngày 1, nên bị phát hiện
    all_data=pd.concat([df,second],ignore_index=True)
    report=audit_sales_data(all_data)
    assert report['missing_days_total']==1
    assert report['incomplete_series']==1
