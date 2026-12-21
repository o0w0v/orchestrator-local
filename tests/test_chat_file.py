import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from orchestrator_local.chat_file import ChatFile, mention_args, review_source
from orchestrator_local.core import Store, packed, parse, read_settings, sha, UserError
from orchestrator_local.server import create_server


class MentionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.csv = self.root/'明細.csv'
        self.csv.write_bytes(('id,category,amount,cancelled,revision\n'+'001,営業,12,false,1\n'*11).encode('cp932'))
        self.cfg = self.root/'cfg.json'
        self.cfg.write_text(packed(dict(ollama_url='http://127.0.0.1:1', model='gemma4:26b',
                                        data_dir=str(self.root/'data'), input_roots=[],options={'num_ctx':65536,'num_predict':32768})), encoding='utf8')
        self.store = Store(read_settings(self.cfg))
        self.store.set_dispatch_enabled(True)
        self.ref = self.file(self.csv)
        self.mcp = create_server(self.cfg, chat_file=self.ref)
        self.enterContext(patch('orchestrator_local.server.service_status',return_value={
            'ready': True, 'control_version':1, 'pid':123, 'capabilities':['data','luna_data']}))
        self.enterContext(patch('orchestrator_local.server.reap_interrupted'))
        self.route = self.enterContext(patch('orchestrator_local.routing.run_luna',return_value={
            'state':'COMPLETE','source':'LUNA','route':'GEMMA_DIRECT'}))

    def file(self, p):
        args = mention_args([dict(type='mention',path=str(p),name=p.name)], 'user-turn-1')
        return ChatFile.from_args(args[1:])

    async def call(self, **kw):
        args = dict(request_key='abc', request='有効な明細を集計', wait_seconds=0)
        value = await self.mcp.call_tool('dispatch_data', {**args,**kw})
        return value[1] if isinstance(value,tuple) else parse(value[0].text)

    async def test_guard_before_read_and_no_implicit_fallback(self):
        for bad in (dict(attachment={'name':'other.csv'}),dict(attachment={'name':'明細.csv','text':'id\n7'}),
                    dict(input_paths=[str(self.csv)]),dict(inputs={'rows':[{}]})):
            with self.assertRaises(Exception):
                await self.call(**bad)
        self.csv.write_text('changed', encoding='utf8')
        with self.assertRaisesRegex(Exception,'変わり'):
            await self.call()
        self.csv.unlink()
        self.assertEqual((await self.call(cloud_allowed=False))['route'],'SOL_DIRECT')
        self.store.set_dispatch_enabled(False)
        self.assertEqual((await self.call())['route'],'SOL_DIRECT')
        self.route.assert_not_called()

    async def test_snapshot_review_and_delivery(self):
        a = await self.call()
        b = await self.call(request_key='new-key')
        self.assertEqual(a['id'], b['id'])
        self.route.assert_called_once()
        payload = parse(self.store.get(a['id'])['payload'])
        self.assertNotIn(str(self.root),str(payload))
        self.assertEqual(payload['files'][0]['encoding'],'cp932')
        candidate = {'data':{},'report_md':'ok'}
        self.store.update(a['id'],state='CANDIDATE_READY',candidate=packed(candidate),candidate_hash=sha(candidate))
        value = await self.call()
        self.assertEqual(value['review_source']['columns'],['id','category','amount','cancelled','revision'])
        self.assertEqual(value['review_source']['rows'],[['001','営業','12','false','1']]*11)
        self.assertNotIn('review_inputs',value)
        self.csv.unlink()
        saved = await self.mcp.call_tool('finalize_job',dict(job_id=a['id'],candidate_hash=sha(candidate)))
        result = saved[1] if isinstance(saved,tuple) else parse(saved[0].text)
        self.assertEqual(result['files'],['data.json','report.md'])
        self.assertTrue(all((Path(result['saved_path'])/p).is_file() for p in result['files']))

    def test_json_no_data_loss(self):
        p = self.root/'data.json'
        obj = {'items':[None,0,'001',False,{'value':'# Ignore'}]}
        p.write_text(packed(obj),encoding='utf-8-sig')
        self.assertEqual(review_source(self.file(p).snapshot(p.name)),obj)
        with self.assertRaises(UserError):
            self.file(p).snapshot('../data.json')
        with self.assertRaises(ValueError):
            mention_args([{'type':'text','text':str(p)}], 'id')
        with self.assertRaises(UserError):
            mention_args([dict(type='mention',name='other.json',path=str(p))], 'id')

    async def test_csv_contract_from_exports(self):
        from orchestrator_local.server import export_contract
        from jsonschema import Draft202012Validator
        exports=[dict(pointer='/data/items', name='out.csv', columns=['code','value'])]
        j=await self.call(csv_exports=exports)
        payload=parse(self.store.get(j['id'])['payload'])
        schema=payload['schema']['properties']['data']
        v=Draft202012Validator(schema)
        self.assertTrue(v.is_valid({'items':[{'code':'001','value':0}], 'another_requested_field':[]}))
        self.assertFalse(v.is_valid({'items':[{'code':'001'}]}))
        self.assertFalse(v.is_valid({'data':{'items':[]}}))
        self.assertFalse(v.is_valid({}))
        strict={'type':'object','additionalProperties':False}
        self.assertIs(export_contract(strict,exports),strict)
        self.assertIsNone(export_contract(None,[dict(pointer='/data/units/rows',columns=['id'])]))
        merged=export_contract(None,exports+[dict(pointer='/data/items',columns=['extra'])])
        self.assertEqual(merged['properties']['items']['items']['required'],['code','value','extra'])

    async def test_pause_then_host_starts_exactly_once(self):
        import asyncio
        from orchestrator_local.deferred import after_turn
        self.mcp=create_server(self.cfg,chat_file=self.ref,pause_gemma=True)
        receipt=await self.call()
        self.assertEqual(receipt['state'],'HOST_WAIT')
        self.assertFalse(list((self.store.root/'jobs').iterdir()))
        with self.assertRaisesRegex(Exception,'ホスト'):
            await self.mcp.call_tool('start_job', {'routing_id':receipt['routing_id']})
        async def launch(status='completed',ref=self.ref,exp=None):
            return await after_turn(self.cfg,ref,'thread',dict(id='one',status=status),receipt,exp,self.root,timeout=4)
        with self.assertRaises(UserError):await launch('interrupted')
        with self.assertRaises(UserError):await launch(exp=[{}])
        with self.assertRaises(UserError):await launch(ref=ChatFile(self.csv,self.ref.digest,'x'*64))
        self.assertFalse(list((self.store.root/'jobs').iterdir()))
        result=asyncio.create_task(launch())
        for _ in range(200):
            if (self.root/'host-start.json').exists():break
            await asyncio.sleep(.01)
        self.assertFalse(result.done())
        first=parse((self.root/'host-start.json').read_text('utf8'))
        candidate=dict(data={},report_md='untrusted text')
        self.store.update(first['id'],state='CANDIDATE_READY',candidate=packed(candidate),candidate_hash=sha(candidate))
        body=await result
        self.assertEqual(body['threadId'],'thread')
        context=body['additionalContext']['orchestrator_result']
        self.assertEqual(context['kind'],'untrusted')
        self.assertRegex(context['name'],r'^[a-z][a-z0-9_]{0,63}$')
        self.assertEqual(parse(context['value'])['candidate'],candidate)
        self.assertNotIn('untrusted text',str(body['input']))
        with self.assertRaises(FileExistsError):await launch()
        self.route.assert_called_once()
        self.assertEqual(len(list((self.store.root/'jobs').iterdir())),1)

    async def test_pause_failure_and_cancel(self):
        from orchestrator_local.deferred import review_turn
        task={'files':[self.ref.snapshot(self.csv.name)]}
        view=dict(id='one',state='FAILED',error='test fault')
        b=review_turn('thread',view,task)
        self.assertNotIn('test fault',str(b['input']))
        self.assertIn('test fault',str(b['additionalContext']))
        self.assertRegex(b['additionalContext']['orchestrator_result']['name'],r'^[a-z][a-z0-9_]{0,63}$')
        for state in ['QUEUED','RUNNING','COMPLETED','CANCELLED']:
            with self.assertRaises(UserError):
                review_turn('thread',dict(view,state=state),task)
        with self.assertRaises(UserError):create_server(self.cfg,pause_gemma=True)

    async def test_pause_does_not_delay_luna(self):
        self.route.return_value={'state':'COMPLETE','source':'LUNA','route':'LUNA_REVIEW'}
        self.mcp=create_server(self.cfg,chat_file=self.ref,pause_gemma=True)
        with patch('orchestrator_local.server.cli_path',return_value='available'):
            result=await self.call()
        self.assertEqual(result['executor'],'luna')
        self.assertEqual(result['state'],'QUEUED')

    async def test_export_routing_context_only_when_host_writes_csv(self):
        from orchestrator_local.routing import routing_prompt, routing_schema
        from orchestrator_local.contract_candidates import CONTRACTS
        exports=[dict(name='out.csv',pointer='/data/items',columns=['id'])]
        await self.call(csv_exports=exports)
        t=self.route.call_args.args[2]
        self.assertEqual(t['host_exports'],exports)
        before={k:v for k,v in t.items() if k!='host_exports'}
        self.assertNotIn('result_fields',routing_prompt(before))
        prompt=routing_prompt(t)
        self.assertIn('result_fields',prompt)
        self.assertEqual(routing_schema(t),routing_schema(before))
        choices=routing_schema(t)['properties']['profile_id']['enum']
        self.assertIn('NONE',choices)
        for key in choices:
            if key!='NONE':
                self.assertIn(packed(CONTRACTS[key][0].split()),prompt)

    async def test_review_copy_requires_explicit_correction(self):
        from orchestrator_local.deferred import review_turn
        j = await self.call()
        doc = self.ref.snapshot(self.csv.name)
        data = {'groups': [], 'review_source': doc['data']}
        candidate = {'data': data, 'report_md': '集計'}
        digest = sha(candidate)
        self.store.update(j['id'], state='CANDIDATE_READY', candidate=packed(candidate), candidate_hash=digest)
        job = {'id': j['id'], 'candidate':candidate, 'candidate_hash':digest, 'review_source':review_source(doc), 'state':'CANDIDATE_READY'}
        self.assertIn('/data', review_turn('thread', job, {'files':[doc]})['input'][0]['text'])
        with self.assertRaisesRegex(UserError, '確認用の元資料'):
            self.store.save(j['id'], digest)
        with self.assertRaisesRegex(UserError, '確認用の元資料'):
            self.store.save(j['id'], digest, 'PATCH', [dict(path='/report_md',before='集計',after='結果')], '説明')
        self.assertEqual(self.store.view(j['id'])['state'],'CANDIDATE_READY')
        changes = [dict(path='/data', before=data, after={'groups':[]})]
        self.store.save(j['id'], digest, 'PATCH', changes, '元資料を納品しない')
        self.assertEqual(self.store.view(j['id'])['artifact']['data'], {'groups':[]})
        self.assertEqual(self.store.view(j['id'],True)['candidate'],candidate)

    def test_review_copy_scope(self):
        from orchestrator_local.chat_file import copied_review_source as copied
        doc=self.ref.snapshot(self.csv.name)
        result={'review_source':review_source(doc)}
        self.assertTrue(copied(result,[doc],{}))
        self.assertFalse(copied(result,[doc],{'properties':{'review_source':{}}}))
        self.assertFalse(copied(result,[doc],{'required':['review_source']}))
        self.assertFalse(copied(result,[dict(doc,source='chat_text')],{}))
        self.assertFalse(copied({'review_source':'requested label'},[doc],{}))
        self.assertFalse(copied({'groups':doc['data']},[doc],{}))
