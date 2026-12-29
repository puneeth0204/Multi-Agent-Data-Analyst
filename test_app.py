import json
import threading
import unittest
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from unittest.mock import patch

import app
import engine
from common import read_csv


class WebTests(unittest.TestCase):
    def test_csv_guardrails(self):
        for csv in ['', 'a,A\n1,2','a,b\n1','col\n','a,b\n1,2,3']:
            with self.assertRaises(ValueError):
                read_csv(csv)

    def test_endpoint(self):
        with app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            try:
                url = 'http://127.0.0.1:%d' % http.server_port
                with urlopen(url) as r:
                    self.assertIn(engine.TITLE, r.read().decode())
                with urlopen(url+'/demo') as r:
                    sample = r.read()
                def post(data):
                    return urlopen(Request(url+'/run', data, {'Content-Type':'application/json'}))
                with post(sample) as r:
                    self.assertTrue(json.load(r)['rows'])
                with self.assertRaises(HTTPError) as error:
                    post(b'{}')
                self.assertEqual(error.exception.code, 400)
            finally:
                http.shutdown()
                thread.join()

    def test_fallback(self):
        with patch('engine.local_ai', side_effect=OSError):
            self.assertIn('unavailable', engine.run(dict(app.demo(), ai=True))['mode'].lower())


class AnalystTests(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(engine.run(app.demo())['rows'][0], ('North',27150))

    def test_aggregations(self):
        for op, answer in [('total',5),('average',2.5),('min',-1),('max',6)]:
            result = engine.run(dict(csv='a,b\nX,6\nX,-1\nX,\n,9', question=f'{op} b by a'))
            self.assertEqual(result['rows'], [('X',answer)])
            self.assertEqual(result['metrics'][2][1],2)

    def test_count(self):
        self.assertEqual(engine.run(dict(app.demo(),question='count by region'))['rows'][0],('East',60))

    def test_invalid(self):
        for q in ['why?', 'sum region by month', 'total revenue by region where units > 1']:
            with self.assertRaises(ValueError):
                engine.run(dict(app.demo(),question=q))

    def test_verifier(self):
        with self.assertRaises(ValueError):
            engine.validate_agent([('A',2)], 'sum', [('A',3)])

    def test_model_plan(self):
        with patch('engine.local_ai',side_effect=[dict(op='avg',metric='units',group='month'),dict(approved=True)]):
            result = engine.run(dict(app.demo(),ai=True,question='How many units on average each month?'))
            self.assertEqual(len(result['rows']),12)

    def test_reject_bad_model(self):
        with patch('engine.local_ai',return_value=dict(op='unexpected',metric='units',group='month')):
            self.assertIn('rule planner',engine.run(dict(app.demo(),ai=True))['mode'])

    def test_review_veto(self):
        proposal = dict(op='min',metric='units',group='month')
        with patch('engine.local_ai',side_effect=[proposal, dict(approved=False)]):
            result = engine.run(dict(app.demo(),ai=True))
            self.assertIn('rule planner', result['mode'])
            self.assertEqual(result['rows'][0], ('North', 27150))
