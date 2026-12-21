"""Verify the standard (unbound) desktop MCP path without generating any content."""
import tempfile
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from orchestrator_local.core import Store, UserError, packed, parse, read_settings, sha
from orchestrator_local.deferred import _tool
from orchestrator_local.server import create_server


class StandardConnection(IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        cfg = self.root / 'test.json'
        cfg.write_text(packed(dict(ollama_url='http://127.0.0.1:1', data_dir=str(self.root/'db'),
                                  model='mock', options=dict(num_ctx=65536, num_predict=32768),
                                  input_roots=[str(self.root)])), encoding='utf8')
        self.store = Store(read_settings(cfg))
        self.store.set_dispatch_enabled(True)
        self.server = create_server(cfg)

    async def test_inline_and_inbox_shortcuts(self):
        req = ('idごとに最大revisionを使いcancelledは除外。category単位で件数と金額合計。'
               'groups配列のJSONとCSV（列はcategory,count,sum）')
        text = 'id,category,amount,cancelled,revision\n' + '1,A,1,false,1\n'*14
        source = self.root/'input.csv'
        source.write_text(text, encoding='utf8')
        exports = [dict(name='result.csv', pointer='/data/groups', columns=['category','count','sum'])]
        service = dict(ready=True, control_version=1, pid=123)
        with patch('orchestrator_local.routing.run_luna') as luna, \
             patch('orchestrator_local.server.reap_interrupted'), \
             patch('orchestrator_local.server.service_status', return_value=service):
            for key, item in [('text', dict(attachment=dict(name=source.name, text=text))),
                              ('inbox', dict(input_paths=[str(source)]))]:
                args = dict(request_key=key, request=req, csv_exports=exports, wait_seconds=0, **item)
                result = await _tool(self.server, 'dispatch_data', **args)
                self.assertEqual(result['route'], 'GEMMA_DIRECT')
                self.assertFalse(result['model_called'])
                snapshot = parse(self.store.get(result['id'])['payload'])
                self.assertFalse(snapshot['schema']['properties']['data']['additionalProperties'])
                self.assertTrue((await _tool(self.server, 'dispatch_data', **args))['reused'])
            graph = dict(nodes=[dict(id=str(i), depends_on=[]) for i in range(14)], capacity=2)
            result = await _tool(self.server, 'dispatch_data', request_key='graph',
                                 request='依存関係を集計してください。', wait_seconds=0,
                                 attachment=dict(name='graph.json', text=packed(graph)))
            self.assertEqual(result['route'], 'SOL_DIRECT')
            luna.assert_not_called()

    def candidate(self, obj):
        row, _ = self.store.create('test', '集計してください')
        self.store.update(row['id'], state='CANDIDATE_READY', phase='test',
                          candidate=packed(obj), candidate_hash=sha(obj))
        return row['id']

    def test_recover_only_reversible_report(self):
        body = '今回の集計結果は正常です。'
        original = dict(data={'a':1}, report_md=body.encode().decode('latin1'))
        key = self.candidate(original)
        saved = self.store.save(key, sha(original))
        folder = Path(saved['saved_path'])
        self.assertEqual((folder/'report.md').read_text(encoding='utf8').strip(), body)
        self.assertEqual(parse(self.store.get(key)['candidate']), original)
        self.assertEqual(parse((folder/'artifact.json').read_text(encoding='utf8'))['report_md'], body)
        self.assertEqual(saved['encoding_recovery']['field'], '/report_md')
        self.assertTrue(self.store.save(key, sha(original))['reused'])

    def test_loss_keeps_original_pending_for_one_targeted_patch(self):
        original = dict(data={'a':1}, report_md='???????')
        key = self.candidate(original)
        with self.assertRaisesRegex(UserError, '/report_md'):
            self.store.save(key, sha(original))
        self.assertEqual(self.store.get(key)['state'], 'CANDIDATE_READY')
        self.assertFalse(list((self.store.root/'jobs'/key).glob('.saving-*')))
        repaired = self.store.save(key, sha(original), 'PATCH',
            [dict(path='/report_md', before='???????', after='集計は1件です。')], '共有文が読めない')
        self.assertEqual(repaired['revision'], 1)

    def test_never_silently_rewrite_ids(self):
        original = dict(data={'id':'A\ufffd'}, report_md='要確認')
        key = self.candidate(original)
        with self.assertRaisesRegex(UserError, '/data'):
            self.store.save(key, sha(original))
        self.assertEqual(parse(self.store.get(key)['candidate']), original)
