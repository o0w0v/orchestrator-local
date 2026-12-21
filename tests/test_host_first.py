import json
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from orchestrator_local.core import Store, UserError, packed, read_settings, sha
from orchestrator_local.chat_file import ChatFile, mention_args
from orchestrator_local.host_first import assess, prepare, review_server, _tool, small_join


class HostFirstTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cfg=self.root/'config.json'
        self.cfg.write_text(packed(dict(ollama_url='http://127.0.0.1:1',model='test',
           data_dir=str(self.root/'store'),input_roots=[],options=dict(num_ctx=65536,num_predict=32768))),encoding='utf8')
        self.store=Store(read_settings(self.cfg))
        self.store.set_dispatch_enabled(True)
        self.f=self.root/'other.csv'
        self.f.write_bytes(b'id,category,amount,cancelled,revision\n'+b'001,x,9,false,1\n'*14)
        self.ref=ChatFile.from_args(mention_args([dict(type='mention',path=str(self.f),name=self.f.name)],'new')[1:])
        self.request='other.csvの集計をgroups配列のJSONとCSV（列はcategory,count,sum）で'
        self.doc=self.ref.snapshot(self.f.name)
        self.route=self.enterContext(patch('orchestrator_local.routing.run_luna',return_value={
           'state':'COMPLETE','source':'LUNA','route':'GEMMA_DIRECT','profile_id':'GROUP_AGGREGATION:HARD'}))
        self.enterContext(patch('orchestrator_local.server.service_status',return_value={
           'ready':True,'control_version':1,'pid':123,'capabilities':['data','luna_data']}))
        self.enterContext(patch('orchestrator_local.server.reap_interrupted'))

    def test_join_scope(self):
        src=dict(orders=[dict(id='X',quantity=2)]*10,receipts=[dict(order_id='X',quantity=1)]*11,
                 invoices=[dict(order_id='X',quantity=2)])
        # Match the public signature of a measured order, including the receipt/invoice keys.
        from orchestrator_local.knowledge import PROFILES
        sig=next(p for p in PROFILES if p['family']=='THREE_WAY_MATCH' and p['contract']=='HARD')['input_signatures'][0]
        for k,fields in sig['record_keys'].items():
            src[k]=[dict.fromkeys(fields,1) for _ in src[k]]
        task=dict(work_type='data',files=[dict(data=src)])
        self.assertTrue(small_join(task))
        src['orders'].append(src['orders'][0])
        self.assertFalse(small_join(task))
        src['orders'].pop()
        src['orders'][0]={k:'s'*4200 for k in src['orders'][0]}
        self.assertFalse(small_join(task))

    def test_no_inferred_columns(self):
        self.assertEqual(assess(self.request,self.doc)['exports'][0]['columns'],['category','count','sum'])
        self.assertEqual(assess('CSVも必要',self.doc)['reason'],'ambiguous_csv')
        self.assertEqual(assess('集計',dict(self.doc,data=self.doc['data'][:9]))['reason'],'short_table')
        self.assertEqual(assess('集計',dict(self.doc,data=[{'opaque':1}]*21))['path'],'direct')

    async def test_no_permission_or_disabled(self):
        with self.assertRaises(UserError):
            await prepare(self.cfg,self.ref,self.request,self.root,cloud_allowed=False,delegate_allowed=True)
        self.store.set_dispatch_enabled(False)
        self.assertIsNone(await prepare(self.cfg,self.ref,self.request,self.root,cloud_allowed=True,delegate_allowed=True))
        self.route.assert_not_called()

    async def test_bind_host_result_and_review(self):
        candidate={'data':{'groups':[{'category':'x','count':1,'sum':9}]},'report_md':'ok'}
        async def fake(mcp,name,**args):
            if name=='get_job':
                self.store.update(args['job_id'],state='CANDIDATE_READY',candidate=packed(candidate),candidate_hash=sha(candidate))
            return await _tool(mcp,name,**args)
        with patch('orchestrator_local.host_first._tool',side_effect=fake):
            result=await prepare(self.cfg,self.ref,self.request,self.root,cloud_allowed=True,delegate_allowed=True)
            with self.assertRaises(FileExistsError):
                await prepare(self.cfg,self.ref,self.request,self.root,cloud_allowed=True,delegate_allowed=True)
        self.route.assert_called_once()
        self.assertEqual(self.route.call_args.args[2]['request'],self.request)
        self.assertEqual(result['context']['orchestrator_result']['kind'],'untrusted')
        self.assertNotIn('candidate',result['context']['orchestrator_result']['name'])
        jid=result['job']
        with self.assertRaises(UserError):review_server(self.cfg,self.ref,jid,'0'*64)
        with self.assertRaises(UserError):review_server(self.cfg,ChatFile(self.f,self.ref.digest,'b'*64),jid,result['digest'])
        server=review_server(self.cfg,self.ref,jid,result['digest'])
        self.assertEqual([t.name for t in await server.list_tools()],['finalize_job'])
        kwargs=dict(decision='PATCH',changes=[dict(path='/report_md',before='ok',after='fixed')],impact='誤りの訂正')
        saved=await _tool(server,'finalize_job',**kwargs)
        self.assertIn('groups.csv',saved['files'])
        self.assertEqual(saved,await _tool(server,'finalize_job',**kwargs))
        self.assertEqual((Path(saved['folder'])/'report.md').read_text('utf8').strip(),'fixed')
        self.f.write_bytes(b'changed')
        with self.assertRaises(Exception):await _tool(server,'finalize_job',**kwargs)
