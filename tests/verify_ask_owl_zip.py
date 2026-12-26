"""Run after packaging with python -I tests/verify_ask_owl_zip.py. Uses local installed pins."""
import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from streamlit.testing.v1 import AppTest


def verify():
    root=Path(__file__).resolve().parents[1]
    archive=root/'build/zippto-dashboard.zip'
    prior=Path.cwd()
    os.environ.pop('OPENAI_API_KEY',None)
    os.environ.pop('OWL_OPENAI_MODEL',None)
    with TemporaryDirectory() as temp:
        base=Path(temp).resolve()
        with ZipFile(archive) as z:
            assert not z.testzip()
            entries=z.namelist()
            assert len(entries)==len(set(entries))
            for name in entries:
                assert (base/name).resolve().is_relative_to(base)
                assert not re.search(r'(?i)secrets|credentials|\.env|\.duckdb|\.pem|\.key$|data/(raw|processed)|customer_behaviour|evaluation|^src/|tests/',name)
                assert not re.search(rb'sk-(?:proj-)?[a-zA-Z0-9_-]{24,}|-----BEGIN (?:RSA )?PRIVATE KEY-----|AKIA[A-Z0-9]{16}',z.read(name))
            assert z.read('dashboard/data/answer_table.csv')==(root/'reports/answer_table.csv').read_bytes()
            z.extractall(base)
        print('Verified',len(entries),'archive entries')
        sys.path[:]=[str(base)]+[s for s in sys.path if s and Path(s).resolve()!=root]
        os.chdir(base)
        try:
            data=base/'dashboard/data'
            manifest=json.loads((data/'manifest.json').read_text())
            for name,h in manifest['files'].items():
                assert hashlib.sha256((data/name).read_bytes()).hexdigest()==h
            print('Verified',len(manifest['files']),'manifest hashes')
            pins=Path('requirements.txt').read_text().splitlines()
            for pin in pins:
                name,version=pin.split('==')
                assert importlib.metadata.version(name)==version
            print('Verified',len(pins),'installed versions')
            a=AppTest.from_file(str(base/'streamlit_app.py'),default_timeout=45).run()
            assert not a.exception
            import assistant
            import dashboard
            from assistant.engine import ask
            for module in (assistant,dashboard):
                assert Path(module.__file__).resolve().is_relative_to(base)
            assert not Path('data/processed').exists()
            assert len(a.radio(key='nav').options)==8
            for name in a.radio(key='nav').options:
                a.radio(key='nav').set_value(name).run()
                assert not a.exception,(name,a.exception)
                print('PASS',name)
            a.chat_input[0].set_value('Why are night deliveries losing money?').run()
            a.chat_input[0].set_value('What about Mumbai?').run()
            assert not a.exception
            answer=a.session_state['owl_log'][-1][1]
            assert answer.mode=='Deterministic' and answer.valid() and answer.plan.scope.city==('Mumbai',)
            with (data/'answer_table.csv').open(encoding='utf-8',newline='') as f:
                rows=list(csv.DictReader(f))
            assert len(rows)==12
            for row in rows:
                a=ask(row['original_question'])
                assert a.text==row['presentation_answer'] and a.sql==row['sql_query']
            print('PASS isolated follow-up and 12 answers with SQL')
            original=json.loads((root/'reports/ask_owl_original_failures.json').read_text(encoding='utf8'))['cases']
            corrected=[ask(case['question']) for case in original]
            assert all(a.valid() for a in corrected)
            assert corrected[0].plan.scope.wk==(3,) and corrected[0].text==corrected[-1].text
            assert corrected[0].data.set_index('city').loc['Bengaluru','cm']>0
            assert corrected[1].plan.scope.wk==(1,) and corrected[2].plan.scope.wk==(7,8)
            assert corrected[8].plan.scope.hr==(4,5)
            # The runner supplies prompts and frozen answers, never analyst data to the app.
            with (root/'reports/ask_owl_challenge_results.csv').open(encoding='utf8',newline='') as f:
                cases=list(csv.DictReader(f))
            for item in cases:
                previous_plan=ask(item['context']).plan if item['context'] else None
                answer=ask(item['question'],previous_plan)
                assert (answer.text,answer.status)==(item['after_answer'],item['after_status']),item['id']
            print('PASS isolated challenge parity',len(cases),'cases')
        finally:
            os.chdir(prior)
    print('ZIP SHA-256',hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__=='__main__':
    verify()
