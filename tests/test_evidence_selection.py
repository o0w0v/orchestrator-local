"""Check observed-shape boundaries and exact cost ranking, without inference."""
import unittest

from orchestrator_local.evidence_selection import public_facts,select_from_evidence

def task(value):
    return {'work_type':'data','files':[],'inputs':{'blocks':[{'input':value}]}}

def proposal(identity,route='SOL_DIRECT'):
    return {'profile_id':identity,'route':route,'reason':'モデルの提案','delegation_scope':'','verification':'元条件で確認'}

class EvidenceSelectionTests(unittest.TestCase):
    def test_cloud_response_schema_requires_every_property(self):
        from orchestrator_local.routing import SCHEMA
        self.assertEqual(set(SCHEMA['required']),set(SCHEMA['properties']))
        self.assertFalse(SCHEMA['additionalProperties'])

    def test_matching_revision_aggregation_uses_recorded_total_cost_not_model_guess(self):
        t=task({'events':[{'id':'x','revision':2,'category':'a','amount':0,'cancelled':False}]})
        result=select_from_evidence(proposal('GROUP_AGGREGATION:HARD'),t)
        self.assertEqual(result['route'],'GEMMA_DIRECT')
        self.assertEqual(result['model_proposal']['route'],'SOL_DIRECT')
        self.assertEqual(result['selection_basis']['observed_tasks'],60)

    def test_oversize_and_different_structure_cannot_borrow_better_statistics(self):
        row={'id':'x','revision':2,'category':'a','amount':0,'cancelled':False}
        t=task({'events':[dict(row,id=str(i)) for i in range(33)]})
        r=select_from_evidence(proposal('GROUP_AGGREGATION:HARD','GEMMA_DIRECT'),t)
        self.assertEqual(r['route'],'SOL_DIRECT')
        self.assertEqual(r['selection_basis']['status'],'outside_observed_scope')
        r=select_from_evidence(proposal('COMPOSITE_DEDUP:BASIC','GEMMA_DIRECT'),task({'events':[row]}))
        self.assertEqual(r['route'],'SOL_DIRECT')
        self.assertEqual(r['selection_basis']['status'],'signature_mismatch')

    def test_nested_path_depth_is_counted_instead_of_trusting_the_reason(self):
        t=task({'rows':[{'id':'x','path':['a']*6,'amount':1,'enabled':True}]})
        r=select_from_evidence(proposal('NESTED_TRANSFORM:HARD','GEMMA_DIRECT'),t)
        self.assertEqual(public_facts(t)['scope']['path_depth'],6)
        self.assertEqual(r['route'],'SOL_DIRECT')
        self.assertEqual(r['selection_basis']['status'],'outside_observed_scope')

    def test_unknown_and_missing_profile_do_not_delegate(self):
        for p in [proposal('invented:HARD','GEMMA_DIRECT'),{'route':'GEMMA_DIRECT'}]:
            self.assertEqual(select_from_evidence(p,task({'rows':[]}))['route'],'SOL_DIRECT')

    def test_code_proposal_is_not_ranked_using_data_profiles(self):
        r=select_from_evidence(proposal('NONE','SOL_DESIGN_GEMMA'),{'work_type':'code'})
        self.assertEqual(r['route'],'SOL_DESIGN_GEMMA')
        self.assertEqual(r['selection_basis']['status'],'unprofiled_code')

if __name__=='__main__':unittest.main()
