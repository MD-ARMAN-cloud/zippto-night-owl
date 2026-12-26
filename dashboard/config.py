from datetime import date, timedelta
import json
from pathlib import Path
from typing import NamedTuple

HERE=Path(__file__).resolve().parent
DATA=HERE/'data'
META=json.loads((DATA/'manifest.json').read_text(encoding='utf8'))
START, END = (date.fromisoformat(META[k]) for k in ('start','end'))
DURATION=(END-START).days+1
WEEKS=tuple(range(1,1+DURATION//7))
PERIOD=f"{START:%d %b} – {END:%d %b %Y}"
# The release covers equal pre- and post-launch windows. Verify both endpoints
# against the cleaned order calendar in the analyst test suite.
RELEASE_START=START-timedelta(days=DURATION)
RELEASE_PERIOD=f"{RELEASE_START:%d %b} – {END:%d %b %Y}"
PAGES=('Executive overview','Night vs day','Profitability','City & store explorer','Experiment lab','Data quality','Growth & Forecast','Ask Owl')
FORECAST_PERIOD=f"{END+timedelta(days=1):%d %b} – {END+timedelta(days=28):%d %b %Y}"
ARMS={'control':'Control','free_delivery':'Free delivery'}
NAVY='#132946'
TEAL='#087F79'
INDIGO='#5359C6'
RED='#B74455'
GREEN='#137650'
AMBER='#A55B05'
GREY='#435976'


class Scope(NamedTuple):
    city: tuple=()
    period: str='All'
    hr: tuple=()
    wk: tuple=()
    arm: tuple=()
    store_id: tuple=()
    dt: tuple=()

    @property
    def whole_nights(self):
        return self.period!='Day' and not self.hr and not self.arm

    @property
    def hours(self):
        return [h for h in (self.hr or range(24))
                if self.period=='All' or (h<4)==(self.period=='Night')]


def week_label(w):
    return f"W{w} · {(START+timedelta(days=(w-1)*7)):%d %b}"
