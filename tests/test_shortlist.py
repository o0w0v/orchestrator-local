from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import patch
import tempfile
from pathlib import Path
from orchestrator_local.chat_file import ChatFile,mention_args
from orchestrator_local.shortlist import shortcut, local_choice
from orchestrator_local.host_first import assess
from orchestrator_local.core import Store,read_settings,packed,parse
from orchestrator_local.server import create_server
from jsonschema import Draft202012Validator

REQ='idごとに最大revisionを使いcancelledは除外。category別の件数と金額合計。groups配列のJSONとCSV（列はcategory,count,sum）'
def payload(n=16):
    doc=dict(source='chat_file',name='any.csv',data=[dict(id=str(i),revision='2',cancelled='false',category='a',amount='1') for i in range(n)])
    return dict(files=[doc],inputs={},work_type='data',request=REQ)

class VerifyPolicy(TestCase):
    def test_no_inference_from_attachment_text(self):
        p=payload()
        self.assertEqual(shortcut(p)[0],'GROUP_AGGREGATION:HARD')
        p['files'][0]['data'][0]['category']=REQ
        for request in ['JSONを要約',REQ+'は不要',REQ.replace('最大','最小'),REQ.replace('count','mean')]:
            self.assertIsNone(shortcut(dict(p,request=request)))
        self.assertIsNone(shortcut(dict(p,inputs={'other':'x'})))
        self.assertIsNone(shortcut(dict(p,files=p['files']*2)))
        self.assertIsNone(shortcut(dict(p,data_schema={'type':'object','properties':{},'additionalProperties':False})))
    def test_scope_and_schema(self):
        self.assertEqual(local_choice(payload())['route'],'GEMMA_DIRECT')
        self.assertEqual(local_choice(payload(33))['route'],'SOL_DIRECT')
        self.assertEqual(assess(REQ,payload(6)['files'][0])['reason'],'short_table')
        self.assertEqual(assess(REQ,payload(33)['files'][0])['path'],'direct')
        x=assess(REQ,payload()['files'][0])
        v=Draft202012Validator(x['schema'])
        self.assertTrue(v.is_valid(dict(groups=[])))
        self.assertFalse(v.is_valid(dict(groups=[],report_md='extra')))
        self.assertNotIn('schema',assess(REQ+'に明細を追加',payload()['files'][0]))
    def test_output_not_requested(self):
        msg=dict(id='A',action='a',cancel_target='',due_date='',kind='request',owner='',requester='b')
        doc=dict(name='q.csv',source='chat_file',data=[msg]*14)
        self.assertEqual(assess('id,ownerを含むactions配列のJSON',doc)['reason'],'unrequested_status')
        self.assertEqual(assess('id,status,ownerを含むactions配列のJSON',doc)['path'],'classify')
        self.assertEqual(assess('状況ごとにまとめて',doc)['path'],'classify')

class TrustedHost(IsolatedAsyncioTestCase):
    async def test_real_mcp_snapshot_no_luna_reentry(self):
        from orchestrator_local.deferred import _tool
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=root/'test.json'
            cfg.write_text(packed(dict(ollama_url='http://127.0.0.1:1',data_dir=str(root/'db'),model='mock',
                options=dict(num_ctx=65536,num_predict=32768),input_roots=[])),encoding='utf8')
            store=Store(read_settings(cfg))
            store.set_dispatch_enabled(True)
            p=root/'other.csv'
            p.write_bytes(b'id,category,amount,cancelled,revision\n'+b'1,A,1,false,1\n'*14)
            ref=ChatFile.from_args(mention_args([dict(type='mention',path=str(p),name=p.name)],'one')[1:])
            mcp=create_server(cfg,chat_file=ref,host_first=True)
            gate=assess(REQ,ref.snapshot(p.name))
            args=dict(request_key='auto',request=REQ,wait_seconds=0,data_schema=gate['schema'],csv_exports=gate['exports'])
            with patch('orchestrator_local.routing.run_luna') as luna,patch('orchestrator_local.server.reap_interrupted'),patch('orchestrator_local.server.service_status',return_value={'ready':True,'control_version':1,'pid':123}):
                x=await _tool(mcp,'dispatch_data',**args)
                self.assertEqual(x['route'],'GEMMA_DIRECT')
                self.assertEqual(x['source'],'HOST_PRECHECK')
                self.assertFalse(x['model_called'])
                self.assertEqual(parse(store.get(x['id'])['payload'])['request'],REQ)
                self.assertTrue((await _tool(mcp,'dispatch_data',**args))['reused'])
                luna.assert_not_called()
                self.assertEqual(len(list((store.root/'jobs').iterdir())),1)
