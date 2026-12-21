"""Exercise the Luna job lifecycle with a fake CLI and temporary state."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from orchestrator_local.core import Store, packed, parse, read_settings
from orchestrator_local.luna_worker import generation_schema
from orchestrator_local.server import create_server
from orchestrator_local.service import serve, status


FAKE_CLI = r"""
import json, pathlib, sys, time
prompt = sys.stdin.buffer.read().decode('utf8')
payload = json.loads(prompt.splitlines()[-1])
root = pathlib.Path('..')
root.joinpath('received.json').write_text(json.dumps(payload), encoding='utf8')
if payload['request'] == 'slow':
    time.sleep(60)
answer = {'data': {'total': 10, 'details': [{'id':'a', 'value':10}]}, 'report_md': '合計は10です。'}
if payload['request'] == 'invalid':
    answer['data']['total'] = 'not an integer'
root.joinpath('answer.json').write_text(json.dumps(answer), encoding='utf8')
for event in [
    {'type': 'thread.started', 'thread_id': 'fixture-luna'},
    {'type': 'turn.started'},
    {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': json.dumps(answer)}},
    {'type': 'turn.completed'},
]:
    print(json.dumps(event))
"""


class GenerationSchemaTests(unittest.TestCase):
    def test_constrain_only_fully_specified_outputs_without_mutating_the_contract(self):
        row = {'type':'object', 'properties':{'id':{'type':'string','minLength':1},
               'amount':{'type':'number'}}, 'required':['id','amount']}
        output = {'type':'array', 'items':row}
        before = packed(output)
        strict = generation_schema(output)
        self.assertFalse(strict['items']['additionalProperties'])
        self.assertEqual(set(strict['items']['required']), {'id','amount'})
        self.assertEqual(packed(output), before)
        for ambiguous in [{'type':'object'}, {'type':'array'}, {**row, 'required':['id']},
                          {**row, 'additionalProperties':True}, {**row, 'patternProperties':{}}]:
            self.assertIsNone(generation_schema({'type':'array', 'items':ambiguous}))


class LunaJobTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        config = self.root / 'settings.json'
        config.write_text(packed({
            'data_dir': str(self.root / 'data'),
            'input_roots': [str(self.root / 'inbox')],
            'ollama_url': 'http://127.0.0.1:1',
            'model': 'gemma4:26b',
            'options': {'num_ctx': 65536, 'num_predict': 32768},
            'job_timeout_seconds': 10,
        }), encoding='utf8')
        self.settings = read_settings(config)
        self.store = Store(self.settings)
        self.store.set_dispatch_enabled(True)
        self.server = create_server(config)
        self.usage = {
            'input_tokens': 100, 'cached_input_tokens': 70, 'cache_write_input_tokens': 0,
            'output_tokens': 5, 'reasoning_output_tokens': 2, 'total_tokens': 105,
        }
        session_dir = self.root / 'sessions'
        session_dir.mkdir()
        (session_dir/'rollout-fixture-luna.jsonl').write_text('\n'.join(map(packed, [
            {'type': 'turn_context', 'payload': {'model': 'gpt-6-luna', 'effort': 'medium', 'service_tier': 'standard'}},
            {'type': 'token_usage_record', 'payload': {
                'response_id': 'response', 'usage': self.usage, 'thread_token_usage': self.usage,
            }},
        ])), encoding='utf8')
        self.cli = self.enterContext(patch('orchestrator_local.luna_worker.luna_command',
                                           return_value=([sys.executable, '-X', 'utf8', '-B', '-c', FAKE_CLI], dict(os.environ))))
        self.router = self.enterContext(patch('orchestrator_local.routing.run_luna', return_value={
            'route': 'LUNA_REVIEW', 'reason': '確認できるデータ作業', 'delegation_scope': '集計',
            'verification': '元資料と照合', 'state': 'COMPLETE', 'source': 'LUNA',
        }))
        self.enterContext(patch('orchestrator_local.server.cli_path', return_value=Path(sys.executable)))
        self.enterContext(patch.dict(os.environ, {'CODEX_HOME': str(self.root)}))
        self.service = asyncio.create_task(serve(self.settings))
        self.addAsyncCleanup(self.stop_service)
        for _ in range(100):
            if status(self.settings)['ready']:
                return
            await asyncio.sleep(.02)
        self.fail('service did not start')

    async def stop_service(self):
        (self.store.root/'runtime/service.stop').write_text('stop', encoding='utf8')
        await asyncio.wait_for(self.service, timeout=5)

    async def call(self, name, **args):
        result = await self.server.call_tool(name, args)
        if isinstance(result, tuple):
            return result[1]
        return parse(result[0].text)

    async def wait_for(self, job_id, states):
        for _ in range(100):
            result = await self.call('get_job', job_id=job_id)
            if result['state'] in states:
                return result
            await asyncio.sleep(.05)
        self.fail(f'job did not reach {states}: {result}')

    async def test_restricted_sources_and_off_bypass_delegation(self):
        blocked = await self.call('route_task', request_key='blocked', request='集計',
                                  input_paths=['missing.json'], cloud_allowed=False)
        self.assertEqual(blocked['route'], 'SOL_DIRECT')
        self.router.assert_not_called()
        with self.assertRaisesRegex(Exception, '対応する振り分け結果'):
            await self.call('start_luna_job', routing_id='0' * 32)
        routed = await self.call('route_task', request_key='before-off', request='集計',
                                 inputs={'notes':[{'id':'1','text':'テスト'}]})
        self.store.set_dispatch_enabled(False)
        with self.assertRaisesRegex(Exception, 'OFF'):
            await self.call('start_luna_job', routing_id=routed['routing_id'])
        self.cli.assert_not_called()
        self.assertEqual(list((self.store.root/'jobs').iterdir()), [])

    async def test_code_suggestion_cannot_start_luna_data_job(self):
        route = await self.call('route_task', request_key='code', request='コード案を作成',
                                work_type='code', file_paths=['src/example.py'])
        self.assertEqual(route['route'], 'SOL_DIRECT')
        with self.assertRaisesRegex(Exception, '対応する振り分け結果'):
            await self.call('start_luna_job', routing_id=route['routing_id'])
        self.cli.assert_not_called()

    async def test_dispatch_waits_and_keeps_review_separate(self):
        source = self.root/'inbox'/'blocks.json'
        source.parent.mkdir(exist_ok=True)
        original = {'blocks':[{'input':{'rows':[{'id':'a','team':'A','amount':10,'enabled':True}]}}]}
        source.write_text(packed(original),encoding='utf8')
        args = dict(request_key='auto', request='group', input_paths=[str(source)], wait_seconds=5)
        result = await self.call('dispatch_data', **args)
        self.assertEqual(result['state'],'CANDIDATE_READY')
        self.assertEqual(result['route'],'LUNA_REVIEW')
        self.assertNotIn('saved_path',result)
        self.assertNotIn('review_instruction',result)
        self.assertEqual(result['review_inputs']['files'][0]['data'],original)
        repeat = await self.call('dispatch_data', **args)
        self.assertEqual(result['id'],repeat['id'])
        self.cli.assert_called_once()
        self.router.assert_called_once()
        source.write_text('{}',encoding='utf8')
        view = await self.call('get_job',job_id=result['id'])
        self.assertEqual(view['review_inputs'],result['review_inputs'])
        self.assertEqual(view['candidate'],result['candidate'])
        self.assertEqual(view['usage'],self.usage)
        final = await self.call('finalize_job',job_id=result['id'],candidate_hash=result['candidate_hash'])
        self.assertTrue((Path(final['saved_path'])/'data.json').exists())

    async def test_duplicate_request_review_patch_and_csv_export(self):
        source = self.root/'inbox'/'data.json'
        source.parent.mkdir(exist_ok=True)
        data = [{'id':'a', 'team':'A', 'amount':12, 'enabled':True}]
        source.write_text(packed(data), encoding='utf8')
        agreed = {'work_contract':'有効な明細と合計を残す。'}
        route_args = dict(request_key='report', request='金額を集計', input_paths=[str(source)], inputs=agreed)
        routed = await self.call('route_task', **route_args)
        self.assertEqual(routed['route'], 'LUNA_REVIEW')
        retry = await self.call('route_task', **route_args)
        self.assertEqual(retry['routing_id'], routed['routing_id'])
        self.router.assert_called_once()
        source.write_text('[{"id":"a","value":99}]', encoding='utf8')
        args = dict(routing_id=routed['routing_id'],
                    csv_exports=[{'name':'details.csv', 'pointer':'/data/details', 'columns':['id','value']}])
        job = await self.call('start_luna_job', **args)
        duplicate = await self.call('start_luna_job', **args)
        self.assertEqual(duplicate['id'], job['id'])
        self.assertTrue(duplicate['reused'])
        result = await self.wait_for(job['id'], {'CANDIDATE_READY', 'FAILED'})
        self.assertEqual(result['state'], 'CANDIDATE_READY', result['error'])
        self.assertEqual(result['usage'], self.usage)
        self.assertEqual(result['executor'], 'luna')
        self.assertEqual(result['review_inputs']['files'][0]['data'], data)
        received = self.store.root/'jobs'/job['id']/'luna'/'received.json'
        self.assertEqual(parse(received.read_text(encoding='utf8'))['files'], result['review_inputs']['files'])
        self.assertEqual(parse(received.read_text(encoding='utf8'))['inputs'], agreed)
        self.assertEqual(result['review_inputs']['inputs'], agreed)
        saved = await self.call(
            'finalize_job', job_id=job['id'], candidate_hash=result['candidate_hash'], decision='PATCH',
            changes=[{'path':'/data/total', 'before':10, 'after':12},
                     {'path':'/data/details/0/value', 'before':10, 'after':12},
                     {'path':'/report_md', 'before':'合計は10です。', 'after':'合計は12です。'}],
            impact='集計値を元資料に合わせる',
        )
        self.assertEqual((Path(saved['saved_path'])/'details.csv').read_text(encoding='utf-8-sig'), 'id,value\na,12\n')
        self.cli.assert_called_once()

    async def test_invalid_candidate_retains_usage_and_is_not_retried(self):
        routed = await self.call('route_task', request_key='invalid', request='invalid',
                    inputs={'notes':[{'id':'1','text':'テスト'}]}, data_schema={
                        'type':'object', 'properties':{'total':{'type':'integer'}}, 'required':['total'],
                    })
        args = {'routing_id': routed['routing_id']}
        job = await self.call('start_luna_job', **args)
        failed = await self.wait_for(job['id'], {'FAILED'})
        self.assertIsNone(failed['candidate_hash'])
        self.assertEqual(failed['usage'], self.usage)
        self.assertEqual((await self.call('start_luna_job', **args))['state'], 'FAILED')
        self.cli.assert_called_once()

    async def test_cancel_terminates_the_owned_cli(self):
        routed = await self.call('route_task', request_key='cancel', request='slow',
                                 inputs={'notes':[{'id':'1','text':'テスト'}]})
        job = await self.call('start_luna_job', routing_id=routed['routing_id'])
        folder = self.store.root/'jobs'/job['id']/'luna'
        for _ in range(100):
            if (folder/'received.json').is_file():
                break
            await asyncio.sleep(.05)
        else:
            self.fail('fake CLI did not receive input')
        await self.call('cancel_job', job_id=job['id'])
        result = await self.wait_for(job['id'], {'CANCELLED'})
        self.assertIsNone(result['candidate_hash'])
        self.assertIsNotNone(parse((folder/'TERMINAL.json').read_text(encoding='utf8'))['exit_code'])
        self.cli.assert_called_once()
