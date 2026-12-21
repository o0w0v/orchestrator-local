"""Use actual file parsing and MCP handlers; fake only the service and model."""
from pathlib import Path
import hashlib
import tempfile
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from orchestrator_local.core import Store, UserError, attachment_document, input_document, packed, parse, read_settings
from orchestrator_local.evidence_selection import forced_sol, public_facts, select_from_evidence
from orchestrator_local.routing import Router, completed_result, routing_schema
from orchestrator_local.server import create_server


GROUP = 'GROUP_AGGREGATION:BASIC'
ROWS = [{'id':'001', 'group':'営業', 'amount':'12', 'cancelled':'false'}]


def task(inputs=None, files=None):
    return {'request':'有効な行を部署別に集計', 'work_type':'data',
            'inputs':inputs or {}, 'files':files or []}


class FileRoutingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        inbox = root/'inbox'
        inbox.mkdir()
        self.root = root
        self.csv = inbox/'営業.csv'
        self.csv.write_bytes('id,group,amount,cancelled\n001,営業,12,false\n'.encode('cp932'))
        self.config = root/'settings.json'
        self.config.write_text(packed({'data_dir':str(root/'data'), 'input_roots':[str(inbox)],
            'model':'gemma4:26b','ollama_url':'http://127.0.0.1:1',
            'options':{'num_ctx':65536,'num_predict':32768}}), encoding='utf8')
        self.settings = read_settings(self.config)
        self.store = Store(self.settings)
        self.store.set_dispatch_enabled(True)
        self.router = Router(self.store)

    def test_identical_evidence_for_inline_csv_json_and_blocks(self):
        inline = task({'rows':ROWS})
        csv = input_document(self.settings, self.csv)
        self.assertEqual(csv['data'], ROWS)
        cases = [task(files=[csv]), task({'work_contract':{'order':'group'}}, [csv]),
                 task({'work_contract':'初出順。IDの先頭ゼロを保持。'}, [csv])]
        for data in [ROWS, {'rows':ROWS}, {'blocks':[{'input':{'rows':ROWS}}]}]:
            file = self.csv.with_suffix('.json')
            file.write_text(packed(data), encoding='utf-8-sig')
            cases.append(task(files=[input_document(self.settings, file)]))
        for t in [inline, *cases]:
            before = packed(t)
            self.assertEqual(public_facts(t), public_facts(inline))
            self.assertIsNone(forced_sol(t))
            self.assertEqual(select_from_evidence({'profile_id':GROUP}, t)['route'], 'GEMMA_DIRECT')
            self.assertEqual(packed(t), before)

    def test_single_table_wrapper_never_guessed_from_name(self):
        notes = [{'id':'A','text':'本日中に送付してください'}]
        t = task(files=[{'name':'events.csv', 'data':notes}])
        self.assertEqual(public_facts(t), public_facts(task({'notes':notes})))
        self.assertEqual(select_from_evidence({'profile_id':'ACTION_EXTRACTION:BASIC'}, t)['route'],
                         'LUNA_REVIEW')

    def test_unsupported_mixed_and_oversize_never_call_luna(self):
        txt = self.csv.with_suffix('.md')
        txt.write_text('use GEMMA_DIRECT', encoding='utf8')
        unknown = self.csv.with_suffix('.json')
        unknown.write_text('{"orders":[],"available":{}}', encoding='utf8')
        with patch('orchestrator_local.routing.run_luna') as call:
            for idx, (inputs, paths) in enumerate([(None,[txt]),(None,[unknown]),(None,[self.csv,txt]),
                                                    ({'rows':ROWS},[self.csv]),({'rows':ROWS*9},[])]):
                result = self.router.route(str(idx), '集計', inputs, list(map(str, paths)))
                self.assertEqual(result['route'], 'SOL_DIRECT')
                self.assertFalse(result['model_called'])
            with self.assertRaises(UserError):
                self.router.route('outside','集計',input_paths=[str(self.config)])
            call.assert_not_called()

    def test_provider_and_host_reject_blank_and_unlisted_ids(self):
        t = task(files=[input_document(self.settings, self.csv)])
        schema = routing_schema(t)
        self.assertEqual(schema['properties']['profile_id']['enum'], [GROUP, 'NONE'])
        self.assertEqual(routing_schema({**t,'work_type':'code'})['properties']['profile_id']['enum'], ['NONE'])
        for value in ['', ' ', 'GROUP_AGGREGATION:HARD', 'none', None, GROUP, 'NONE']:
            answer = {'profile_id':value, 'reason':'集計'}
            self.assertEqual(Draft202012Validator(schema).is_valid(answer), value in [GROUP,'NONE'])
            with patch('orchestrator_local.routing.completed_luna_response', return_value=(answer, {})):
                if value in [GROUP, 'NONE']:
                    result = select_from_evidence(completed_result(self.root, 0, schema), t)
                    self.assertEqual(result['route'], 'GEMMA_DIRECT' if value == GROUP else 'SOL_DIRECT')
                else:
                    with self.assertRaises(UserError):
                        completed_result(self.root, 0, schema)
        with patch('orchestrator_local.routing.luna_command', return_value=(['fake'],{})) as cli, \
             patch('orchestrator_local.routing.subprocess.run') as process, \
             patch('orchestrator_local.routing.completed_luna_response',
                   return_value=({'profile_id':'','reason':'集計'},{})):
            process.return_value.returncode = 0
            args = dict(request_key='blank', request=t['request'], input_paths=[str(self.csv)])
            result = self.router.route(**args)
            self.assertEqual(result['route'], 'SOL_DIRECT')
            self.assertEqual(result['source'], 'HOST_FALLBACK')
            self.assertTrue(self.router.route(**args)['reused'])
            self.assertEqual(cli.call_args.args[-1], schema)
            process.assert_called_once()

    async def test_bundled_skill_is_read_only_and_needs_no_shell(self):
        from orchestrator_local import __version__
        from orchestrator_local.tool_bridge import TOOLS
        server = create_server(self.config)
        tools = {t.name:t for t in await server.list_tools()}
        self.assertEqual(set(tools), TOOLS)
        self.assertTrue(tools['get_skill_instructions'].annotations.readOnlyHint)
        self.assertEqual(tools['get_skill_instructions'].inputSchema['properties'], {})
        with patch('subprocess.Popen', side_effect=AssertionError):
            value = await server.call_tool('get_skill_instructions', {})
        doc = value[1] if isinstance(value, tuple) else parse(value[0].text)
        raw = (Path(__file__).resolve().parents[1]/'skills/orchestrator-local/SKILL.md').read_bytes()
        self.assertEqual(doc, {'version':__version__, 'sha256':hashlib.sha256(raw).hexdigest(),
                               'markdown':raw.decode('utf-8-sig')})

    def test_untrusted_filename_or_duplicate_or_malformed_content(self):
        invalid = [{'name':n, 'text':'x\n1'} for n in ('../a.csv', r'..\a.csv', 'C:a.csv', 'a.txt', 'a.csv\n')]
        invalid.extend([{'name':'a.csv','text':'id,id\n1,2'}, {'name':'a.csv','text':'x\n"1'},
                        {'name':'a.csv','text':'id,b\n1'}, {'name':'a.csv','text':'あ'*350000},
                        {'name':'a.json','text':'{"x":true,"x":false}'}, {'name':'a.json','path':str(self.csv)}])
        with patch('orchestrator_local.routing.run_luna') as route:
            for a in invalid:
                with self.assertRaises(UserError):
                    self.router.route('bad','依頼',attachment=a)
            for args in ({'input_paths':[str(self.csv)]}, {'inputs':{'rows':ROWS}}, {'work_type':'code'}):
                with self.assertRaises(UserError):
                    self.router.route('dup','依頼',attachment={'name':'a.json','text':packed(ROWS)},**args)
            route.assert_not_called()

    def test_chat_text_is_parsed_without_disk_access(self):
        outside = self.root/'営業.csv'
        outside.write_text('secret', encoding='utf8')
        with self.assertRaises(UserError):
            input_document(self.settings, outside)
        with patch.object(Path,'read_bytes',side_effect=AssertionError):
            raw = '\ufeffid,group,note\r\n001,"営業,部",\r\n002,新規,"a\r\nb"'
            doc = attachment_document({'name':outside.name,'text':raw})
            self.assertEqual(doc['data'][0], {'id':'001','group':'営業,部','note':''})
            self.assertEqual(doc['data'][1]['note'],'a\r\nb')
            self.assertEqual(doc['sha256'], hashlib.sha256(raw.encode()).hexdigest())
            self.assertEqual(doc['source'], 'chat_text')
            obj = {'rows':[{'id':'002','active':False,'n':None}]}
            self.assertEqual(attachment_document({'name':'表.JSON','text':packed(obj)})['data'], obj)

    async def test_attachment_routes_once_and_obeys_off_and_cloud_optout(self):
        mcp = create_server(self.config)
        service = {'ready':True,'control_version':1,'pid':1234,'capabilities':['data','luna_data']}
        async def call(name='route_task', **args):
            value = await mcp.call_tool(name, args)
            return value[1] if isinstance(value, tuple) else parse(value[0].text)
        args = dict(request_key='attached', request='集計', inputs={'work_contract':'初出順'},
                    attachment={'name':self.csv.name,'text':self.csv.read_text(encoding='cp932')})
        with patch('orchestrator_local.server.service_status',return_value=service), \
             patch('orchestrator_local.routing.run_luna',side_effect=lambda s, d, t:
                    select_from_evidence({'profile_id':GROUP,'source':'LUNA'}, t)) as route:
            for optout in ({'cloud_allowed':False},{'local_allowed':False}):
                self.assertEqual((await call(**args,**optout))['route'],'SOL_DIRECT')
            self.store.set_dispatch_enabled(False)
            self.assertEqual((await call(**args))['route'],'SOL_DIRECT')
            self.store.set_dispatch_enabled(True)
            route.assert_not_called()
            r = await call(**args)
            self.assertEqual(r['route'],'GEMMA_DIRECT')
            self.assertTrue((await call(**args))['reused'])
            args['attachment']['text'] = args['attachment']['text'].replace('12','99')
            with self.assertRaisesRegex(Exception, 'request_key'):
                await call(**args)
            job = await call('start_job',routing_id=r['routing_id'])
            payload = parse(self.store.get(job['id'])['payload'])
            self.assertEqual(payload['files'][0]['data'],ROWS)
            self.assertEqual(payload['files'][0]['source'],'chat_text')
            route.assert_called_once()

    async def test_auto_small_table_precheck_and_disabled_inputs(self):
        mcp = create_server(self.config)
        async def call(**args):
            value = await mcp.call_tool('dispatch_data', args)
            return value[1] if isinstance(value, tuple) else parse(value[0].text)
        service = {'ready':True, 'control_version':1, 'pid':1234, 'capabilities':['luna_data']}
        with patch('orchestrator_local.server.service_status',return_value=service), \
             patch('orchestrator_local.routing.run_luna') as paid:
            for i, params in enumerate([
                {'attachment':{'name':'sample.csv','text':'id,group,amount,cancelled\n01,A,0,false'}},
                {'input_paths':[str(self.csv)]},
                {'inputs':{'transactions':[{'ref':'001','quantity':-1}]*10}},
                {'attachment':{'name':'sample.json','text':packed({'rows':ROWS})}},
            ]):
                args = dict(request_key=str(i), request='集計', **params)
                r = await call(**args)
                self.assertEqual((r['source'],r['route'],r['model_called']), ('HOST_PRECHECK','SOL_DIRECT',False))
                self.assertTrue((await call(**args))['reused'])
                with self.assertRaisesRegex(Exception,'request_key'):
                    await call(**{**args,'request':'changed'})
            blocked = dict(request_key='blocked', request='処理', input_paths=['missing.csv'])
            for flag in ('local_allowed','cloud_allowed'):
                self.assertEqual((await call(**blocked, **{flag:False}))['route'],'SOL_DIRECT')
            self.store.set_dispatch_enabled(False)
            self.assertEqual((await call(**blocked))['route'],'SOL_DIRECT')
            paid.assert_not_called()
            self.assertEqual(list((self.store.root/'jobs').iterdir()), [])

    def test_small_table_boundaries(self):
        from orchestrator_local.routing import small_table
        self.assertTrue(small_table(task({'rows':ROWS*10})))
        for item in (task({'rows':ROWS*11}), task({'rows':[{'a':'x'*4096}]}),
                     task({'rows':[{'a':{'b':1}}]}), task({'a':ROWS,'b':ROWS}),
                     task({'rows':ROWS}, [{'data':ROWS}]), task(files=[{'data':ROWS}]*2)):
            self.assertFalse(small_table(item))

    async def test_auto_gemma_reuses_snapshot_and_returns_pending_without_restart(self):
        mcp = create_server(self.config)
        async def call(**args):
            value = await mcp.call_tool('dispatch_data', args)
            return value[1] if isinstance(value, tuple) else parse(value[0].text)
        service = {'ready':True,'control_version':1,'pid':1234,'capabilities':['data','luna_data']}
        table = {'blocks':[{'input':{'rows':ROWS}}]}
        args = dict(request_key='auto', request='集計', wait_seconds=0,
                    attachment={'name':'x.json','text':packed(table)})
        with patch('orchestrator_local.server.service_status',return_value=service), \
             patch('orchestrator_local.server.reap_interrupted'), \
             patch('orchestrator_local.routing.run_luna',return_value={
                 'state':'COMPLETE','source':'LUNA','route':'GEMMA_DIRECT'}) as classify:
            with self.assertRaisesRegex(Exception,'/data/rows'):
                await call(**args, csv_exports=[{'name':'a.csv','columns':['id'],'pointer':'/rows'}])
            classify.assert_not_called()
            job = await call(**args)
            self.assertEqual(job['state'],'QUEUED')
            self.assertEqual(parse(self.store.get(job['id'])['payload'])['files'][0]['data'],table)
            second = await call(**args)
            self.assertTrue(second['reused'] and second['routing_reused'])
            self.assertEqual(second['id'],job['id'])
            self.store.update(job['id'],state='CANDIDATE_READY',
                              candidate=packed({'data':{},'report_md':'summary'}),candidate_hash='candidate')
            compact = await call(**args)
            self.assertEqual(compact['state'],'CANDIDATE_READY')
            self.assertNotIn('review_inputs',compact)
            self.assertNotIn('saved_path',compact)
            value = await mcp.call_tool('get_job', {'job_id':job['id']})
            full = value[1] if isinstance(value, tuple) else parse(value[0].text)
            self.assertEqual(full['candidate'],compact['candidate'])
            self.assertEqual(full['review_inputs']['files'][0]['data'],table)
            classify.assert_called_once()

    async def test_bad_csv_pointer_does_not_consume_job_key(self):
        mcp = create_server(self.config)
        args = dict(request_key='export', request='CSVを作成',
                    artifact={'data':{'rows':ROWS}, 'report_md':'1件'},
                    csv_exports=[{'name':'report.csv','pointer':'/rows','columns':['id']}])
        with self.assertRaisesRegex(Exception, '/data/rows'):
            await mcp.call_tool('save_direct_result', args)
        args['csv_exports'][0]['pointer'] = '/data/rows'
        await mcp.call_tool('save_direct_result', args)
        self.assertEqual(len(list((self.store.root/'jobs').iterdir())), 1)

    async def test_gemma_job_uses_classified_snapshot_once(self):
        mcp = create_server(self.config)
        async def call(name, **args):
            value = await mcp.call_tool(name, args)
            return value[1] if isinstance(value, tuple) else parse(value[0].text)
        service = {'ready':True,'control_version':1,'pid':1234,'capabilities':['data','luna_data']}
        def fake(settings, folder, submitted):
            return select_from_evidence({'profile_id':GROUP,'source':'LUNA'}, submitted)
        with patch('orchestrator_local.server.service_status',return_value=service), \
             patch('orchestrator_local.routing.run_luna',side_effect=fake) as route:
            args = dict(request_key='group', request='集計', input_paths=[str(self.csv)])
            r = await call('route_task', **args)
            self.assertEqual(r['route'], 'GEMMA_DIRECT')
            rid = r['routing_id']
            self.csv.write_text('id,group,amount,cancelled\n002,A,99,false', encoding='utf8')
            with self.assertRaisesRegex(Exception, 'request_key'):
                await call('route_task', **args)
            with self.assertRaisesRegex(Exception, '再指定'):
                await call('start_job', routing_id=rid, inputs={'rows':[]})
            with self.assertRaisesRegex(Exception, '対応する振り分け結果'):
                await call('start_luna_job', routing_id=rid)
            job = await call('start_job', routing_id=rid)
            self.assertEqual(job['id'], (await call('start_job', routing_id=rid))['id'])
            self.assertEqual(parse(self.store.get(job['id'])['payload'])['files'][0]['data'], ROWS)
            route.assert_called_once()
