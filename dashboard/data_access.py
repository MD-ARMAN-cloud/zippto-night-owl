"""Read the compact, allowlisted projections. Never open an analyst DB at runtime."""
from hashlib import sha256
from io import BytesIO
import duckdb
import pandas as pd
import streamlit as st

from .config import DATA, META, Scope

VERSION=sha256((DATA/'manifest.json').read_bytes()).hexdigest()
FIELDS=('orders','on_time','gmv','discounts','refunds','net_gmv','goods','fees','riders',
        'packaging','vc','fixed','cm')
DIMS={'period','wk','hr','arm','store_id','city','dt'}


@st.cache_resource
def warehouse(version=VERSION):
    for name, checksum in META['files'].items():
        if sha256((DATA/name).read_bytes()).hexdigest()!=checksum:
            raise ValueError('Dashboard bundle failed validation. Rebuild dashboard/data.')
    db=duckdb.connect(config={'threads':2})
    for name in ('calendar','cells','patterns','sales'):
        db.execute(f'CREATE TABLE {name} AS SELECT * FROM read_parquet(?)',[str(DATA/(name+'.parquet'))])
    db.execute("""CREATE TABLE visits AS SELECT row_number() OVER () AS pattern,
                people, unnest(visits) AS cell FROM patterns""")
    db.execute("""CREATE VIEW ledger AS SELECT * FROM sales JOIN cells USING(cell)
        UNION ALL BY NAME SELECT city, store_id, dt, wk, 'Night' AS period,
        0 AS orders, idle AS fixed, -idle AS cm FROM calendar WHERE orders=0""")
    return db


@st.cache_data(max_entries=24,show_spinner=False)
def report(name, version=VERSION):
    path=name+'.csv'
    if path not in META['files']:
        raise KeyError(path)
    return pd.read_csv(DATA/path)


@st.cache_data(show_spinner=False)
def options(version=VERSION):
    with warehouse(version).cursor() as cur:
        return cur.execute("SELECT DISTINCT city, store_id FROM cells ORDER BY city,store_id").df()


def condition(scope):
    filters,params=[],[]
    for key, value in scope._asdict().items():
        if key=='period':
            value=() if value=='All' else (value,)
        if value:
            filters.append(key+' IN ('+','.join('?' for _ in value)+')')
            params.extend(value)
    return ' AND '.join(filters) or 'TRUE',params


@st.cache_data(max_entries=192,show_spinner=False)
def aggregate(scope=Scope(), dims=(), buyers=True, version=VERSION):
    """Customer frequency is recalculated within the requested grain and filters."""
    if not set(dims)<=DIMS or (('dt' in dims or scope.dt) and buyers):
        raise ValueError('Unsupported breakdown')
    keys=','.join(dims) or '1 AS singleton'
    where,params=condition(scope)
    sums=','.join(f'coalesce(sum({col}),0) AS {col}' for col in FIELDS)
    totals=f'SELECT {keys}, {sums} FROM ledger WHERE {where} GROUP BY ALL'
    if buyers:
        link=','.join(dims) or 'singleton'
        totals=f"""WITH totals AS ({totals}),
            per_pattern AS (SELECT {keys}, pattern,people,count(*) AS n
                FROM visits JOIN cells USING(cell) WHERE {where} GROUP BY ALL),
            reach AS (SELECT {link},sum(people) AS customers,
                sum(if(n>=2,people,0)) AS repeaters FROM per_pattern GROUP BY ALL)
            SELECT totals.*,coalesce(customers,0) AS customers,coalesce(repeaters,0) AS repeaters
            FROM totals LEFT JOIN reach USING({link})"""
        params=params*2
    with warehouse(version).cursor() as cur:
        frame=cur.execute(totals+(' ORDER BY '+','.join(dims) if dims else ''),params).df()
    if not dims:
        frame=frame.drop(columns=['singleton'])
        if frame.empty:
            frame.loc[0]=0
    for field in ('orders','on_time','customers','repeaters'):
        if field in frame:
            frame[field]=frame[field].astype('int64')
    return frame


@st.cache_data(show_spinner=False,max_entries=32)
def calendar(scope,version=VERSION):
    if not scope.whole_nights:
        raise ValueError('Only complete night schedules identify shared exposure.')
    where,params=condition(scope._replace(period='All'))
    with warehouse(version).cursor() as cur:
        return cur.execute('SELECT * FROM calendar WHERE '+where+' ORDER BY dt,store_id',params).df()


def csv_bytes(df):
    if set(df.columns)&{'order_id','customer_id','rider_id','cell','pattern','visits','raw_row'}:
        raise ValueError('Downloads must be aggregate results')
    return df.to_csv(index=False,lineterminator='\n').encode('utf-8-sig')
