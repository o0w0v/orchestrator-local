import tempfile
from pathlib import Path
from unittest import TestCase
from orchestrator_local.host_first import assess
from orchestrator_local.core import UserError
from orchestrator_local.delivery import inspect_bytes, check_outputs, repair_request


class Delivery(TestCase):
    def test_unreadable(self):
        for raw in [b'?????8???DIFF?5????',b'\x80\x81',b'',b'\xef\xbf\xbd']:
            self.assertNotEqual(inspect_bytes(raw,'.txt').status,'ok')
        self.assertEqual(inspect_bytes(b'{"x":"\\ufffd"}','.json').status,'lost_characters')
        self.assertEqual(inspect_bytes('未登録IDはXです。'.encode(),'.md').status,'ok')
        self.assertEqual(inspect_bytes(b'null','.json').status,'ok')
        self.assertEqual(inspect_bytes(b'{"x":', '.json').status,'unreadable')

    def test_reversible_and_irreversible(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)/'out'
            d.mkdir()
            text='今回の集計結果は正常です。'
            raw=text.encode()
            for i,b in enumerate([raw.decode('latin1').encode(),text.encode('utf-16')]):
                src=d/'memo.txt'
                src.write_bytes(b)
                checks=check_outputs([src],[d],Path(td)/str(i))
                self.assertEqual(Path(checks[0]['delivered']).read_bytes(),raw)
                self.assertEqual(src.read_bytes(),b)
                self.assertIsNone(repair_request(checks))
            src.write_bytes(b'???????DIFF???Unknown??')
            checks=check_outputs([src],[d],Path(td)/'repair')
            self.assertTrue(checks[0]['unresolved'])
            self.assertIn('.txt',repair_request(checks))
            self.assertNotIn('Unknown',repair_request(checks))
            self.assertFalse((Path(td)/'repair').exists())
            with self.assertRaises(UserError):
                check_outputs([src],[Path(td)/'0'],Path(td)/'repair')

    def test_expected_content_is_unchanged(self):
        for s in ['金額0、-12、14','北・東・西・南','住所未記入のため対象外','A? B? 担当者は？']:
            self.assertEqual(inspect_bytes(s.encode('utf-8-sig'),'.txt').status,'ok')


class Delegation(TestCase):
    def gate(self,data):
        return assess('登録資料を集計してください。',dict(name='source.json',source='chat_file',data=data))

    def test_capacity_graph(self):
        self.assertEqual(self.gate(dict(nodes=[dict(id=str(i),depends_on=[]) for i in range(14)],capacity=2))['reason'],'graph_requires_replay')

    def test_small_transform(self):
        for k in (10,11):
            g=self.gate(dict(rows=[dict(id=str(i),from_unit='kg',to_unit='g',quantity=i) for i in range(k)],units_to_base={'g':1,'kg':1000}))
            self.assertEqual(g['reason']=='short_transform',k==10)
        g=self.gate(dict(events=[dict(key='q',revision=1,sequence=2,value=7,cancelled=False)]))
        self.assertEqual(g['path'],'direct')
