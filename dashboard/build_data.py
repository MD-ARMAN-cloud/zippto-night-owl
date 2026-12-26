"""Local packaging only. No source connections are required by the deployed app."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import duckdb
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / 'data'
REPORTS = ROOT / 'reports'
PUBLIC = ('answer_table.csv', 'cleaning_waterfall.csv','fixed_cost_reconciliation.csv',
          'randomization_checks.csv','experiment_results.csv','weekly_experiment_effects.csv',
          'city_experiment_effects.csv','experiment_robustness.csv','experiment_economics.csv',
          'data_dictionary.md','answer_validation.md',
          'customer_cohorts.csv','customer_adjusted.csv','customer_spillover.csv',
          'forecast_history.csv','forecast_scenarios.csv','forecast_model_comparison.csv','forecast_coverage.csv')


def refresh_reports():
    """Refresh allowlisted reports without rebuilding any prior Parquet projections."""
    manifest=DATA/'manifest.json'
    meta=json.loads(manifest.read_text(encoding='utf8'))
    for name in PUBLIC:
        source=REPORTS/name
        content=source.read_bytes()
        digest=sha256(content).hexdigest()
        if meta['files'].get(name)!=digest:
            (DATA/name).write_bytes(content)
            meta['files'][name]=digest
    manifest.write_text(json.dumps(meta,indent=2),encoding='utf8')


def build(folder):
    with duckdb.connect(str(ROOT/'data/processed/zippto.duckdb'), read_only=True) as db:
        db.execute("""
          SET threads=2;
          CREATE TEMP TABLE purchases AS
          SELECT *, dense_rank() over (order by city,store_id,launch_week_number,
                 experiment_group,order_hour)::INTEGER AS cell
          FROM fact_order_economics;
        """)
        # The order projection never contains customer keys. The frequency projection
        # never contains dates or amounts. Identical purchase patterns collapse together.
        queries = {
            'cells': """SELECT DISTINCT cell,city,store_id,launch_week_number AS wk,
                      order_hour AS hr,experiment_group AS arm,period FROM purchases ORDER BY cell""",
            'patterns': """SELECT visits,count(*)::INTEGER AS people FROM (
                          SELECT list(cell ORDER BY cell) visits FROM purchases GROUP BY customer_id
                          ) GROUP BY visits ORDER BY visits""",
            'sales': """SELECT cell,order_date AS dt,count(*)::INTEGER AS orders,
                        countif(delivered_minutes<=promised_minutes)::INTEGER AS on_time,
                        sum(gmv) AS gmv,sum(discount) AS discounts,sum(refund_amount) AS refunds,
                        sum(net_gmv) AS net_gmv,sum(goods_revenue) AS goods,
                        sum(delivery_fee) AS fees,sum(rider_cost) AS riders,sum(packaging_cost) AS packaging,
                        sum(variable_contribution) AS vc,sum(allocated_night_store_cost) AS fixed,
                        sum(contribution_margin) AS cm
                        FROM purchases GROUP BY cell,dt ORDER BY cell,dt""",
            'calendar': """SELECT store_id,city,night_date AS dt,launch_week_number AS wk,
                           actual_orders AS orders,fixed_cost_inr AS scheduled,
                           unallocated_fixed_cost AS idle,contribution_margin AS cm
                           FROM fact_store_night_economics ORDER BY dt,store_id"""
        }
        for name, query in queries.items():
            db.execute(f"COPY ({query}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
                       [str(folder / (name+'.parquet'))])
        rate, start, end = db.execute("""SELECT if(count(distinct gross_margin_on_goods)=1,
             min(gross_margin_on_goods),error('Check goods margin')),min(order_date),max(order_date)
             FROM purchases""").fetchone()
    for file in PUBLIC:
        copyfile(REPORTS/file, folder/file)
    audit = pd.read_csv(REPORTS/'data_quality_summary.csv')
    audit = audit[audit.section.str.startswith(('04','05','06','07','08','11'))]
    audit[['section','check_id','measure','count','unit','denominator','percent','classification']].to_csv(
        folder/'audit.csv', index=False, lineterminator='\n')
    meta = dict(rate=str(rate),start=str(start),end=str(end),
                files={f.name:sha256(f.read_bytes()).hexdigest() for f in sorted(folder.iterdir())})
    (folder/'manifest.json').write_text(json.dumps(meta, indent=2),encoding='utf-8')


def package():
    """Allowlist instead of copying the analyst workspace into the deployment repo."""
    target = ROOT/'build'/'zippto-dashboard.zip'
    target.parent.mkdir(exist_ok=True)
    files = ['streamlit_app.py','.streamlit/config.toml','.gitattributes',
             'dashboard/__init__.py','dashboard/config.py','dashboard/data_access.py',
             'dashboard/metrics.py','dashboard/formatting.py','dashboard/charts.py',
             'dashboard/pages.py','dashboard/growth.py','dashboard/style.css','dashboard/README.md',
             'reports/dashboard_methodology.md','dashboard/data/manifest.json']
    files += ['assistant/'+f+'.py' for f in ('__init__','engine','intents','guardrails','page',
              'llm_provider','visualizations','tools','evidence','decisions','constraints','temporal','structured')]
    allowed=set(PUBLIC)|{'cells.parquet','calendar.parquet','patterns.parquet','sales.parquet','audit.csv'}
    entries=json.loads((DATA/'manifest.json').read_text())['files']
    if set(entries)!=allowed:
        raise ValueError('Dashboard manifest differs from approved file list')
    for name,digest in entries.items():
        if sha256((DATA/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Invalid data projection')
    files += ['dashboard/data/'+f for f in entries]
    with ZipFile(target,'w',ZIP_DEFLATED) as archive:
        runtime={'streamlit','plotly','duckdb','pandas','numpy','pyarrow','openai','pydantic'}
        pins=[line for line in (ROOT/'requirements.txt').read_text().splitlines()
              if line.split('==')[0] in runtime]
        if len(pins)!=len(runtime):
            raise ValueError('Missing dashboard dependency pin')
        archive.writestr('requirements.txt','\n'.join(pins)+'\n')
        for name in files:
            archive.write(ROOT/name,name)
    print(target, target.stat().st_size, 'bytes')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',action='store_true',help='Also assemble a clean local deployment zip')
    args=parser.parse_args()
    with TemporaryDirectory(dir=HERE) as temp:
        build(Path(temp))
        DATA.mkdir(exist_ok=True)
        for file in sorted(Path(temp).iterdir(),key=lambda f:f.name=='manifest.json'):
            file.replace(DATA/file.name)
    print('Dashboard bundle ready',sum(f.stat().st_size for f in DATA.iterdir()),'bytes')
    if args.package:
        package()
