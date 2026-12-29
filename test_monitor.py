import json
import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import monitor as m


class Check(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = folder.name
        self.data = json.loads((m.ROOT/'demo.json').read_text(encoding='utf-8'))
        lock = patch('socket.socket.connect', side_effect=AssertionError('network denied'))
        lock.start()
        self.addCleanup(lock.stop)

    def report(self, day='2026-01-01'):
        file, status = m.run(self.tmp,'MossCup',day,fixtures=self.data)
        self.assertEqual(file.read_bytes(), (file.parent/'latest.html').read_bytes())
        return file.read_text(encoding='utf-8')

    def test_priority(self):
        self.assertIn('Issue · 2 signals on Douyin, Xiaohongshu', self.report())
        self.assertEqual(m.classify('希望增加'), 'Request')
        self.assertEqual(m.classify('neutral test'), 'Other')

    def test_repeat(self):
        self.assertEqual(self.report(),self.report())
        self.assertIn('0 newly observed',self.report('2026-01-02'))

    def test_partial(self):
        self.data['Douyin']={'code':'error'}
        self.assertIn('Douyin · Unavailable', self.report())
        self.assertIn('3 newly', self.report())

    def test_outage(self):
        self.data={}
        self.assertIn('No usable coverage',self.report())

    def test_untrusted(self):
        item={'id':'x3','title':'MossCup <script>alert(1)</script>', 'url':'javascript:alert(1)'}
        self.data['Xiaohongshu']['data']['items'] += [item,item,{'id':'bad','title':'unrelated'}]
        page=self.report()
        self.assertNotIn('<script>',page)
        self.assertNotIn('javascript:',page)
        self.assertIn('6 newly', page)

    def test_budget(self):
        with patch.dict(os.environ,ONEFEEDAPI_KEY='mock'):
            for cap in ('0.000000','-1','1','1e-2','0.0123456',None):
                with self.assertRaises(ValueError):
                    m.run(self.tmp,'demo','2026-01-01',cap)

    def test_transport(self):
        with patch.dict(os.environ,ONEFEEDAPI_KEY='mock'), patch(
                'urllib.request.build_opener') as factory:
            op = MagicMock()
            factory.return_value = op
            op.open.return_value.__enter__.return_value.read.return_value = b'{"code":"ok","data":{"items":[]}}'
            for _ in range(2):
                m.run(self.tmp,'品牌 & coffee','2026-01-01','0.02')
            self.assertEqual(op.open.call_count,3)
            for call in op.open.call_args_list:
                req=call.args[0]
                self.assertEqual(req.get_header('X-max-price'),'0.02')
                self.assertTrue(req.get_header('Idempotency-key'))
                self.assertEqual(req.get_header('Authorization'),'Bearer mock')
                self.assertNotIn('mock',req.full_url)
                self.assertIn('%26',req.full_url)

    def test_schedule(self):
        with patch('sys.argv',['monitor.py','--daily','--out',self.tmp]), patch(
                'monitor.time.sleep',side_effect=[None,KeyboardInterrupt]), patch(
                'monitor.run',wraps=m.run) as runner:
            with self.assertRaises(KeyboardInterrupt):
                m.main()
            self.assertEqual(runner.call_count,1)

    def test_daily_limits_after_partial_failure(self):
        with patch.dict(os.environ, ONEFEEDAPI_KEY='mock'), patch('monitor.fetch') as fetch:
            def simulate(source, brand, cap, key):
                if source == 'Douyin':
                    raise m.urllib.error.HTTPError('mock', 502, 'Unavailable', {}, None)
                return self.data[source]
            fetch.side_effect = simulate
            for day in ('2026-01-01', '2026-01-01', '2026-01-02'):
                _, status = m.run(self.tmp, 'MossCup', day, '0.02')
                self.assertIn('HTTP 502', status['Douyin'])
                self.assertTrue(status['Bilibili'].startswith('OK'))
            self.assertEqual(fetch.call_count, 6)
            self.assertEqual(len({c.args[3] for c in fetch.call_args_list}), 6)
            self.assertTrue(all(c.args[2] == '0.02' for c in fetch.call_args_list))
