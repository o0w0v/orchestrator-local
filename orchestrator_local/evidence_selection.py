"""Luna identifies the contract; Host verifies public shape and compares recorded costs."""
from decimal import Decimal
from fractions import Fraction

from .knowledge import PROFILES
from .contract_candidates import candidates


def _table_name(rows):
    """Infer only a unique single-table wrapper. Never rename columns or cast CSV cells."""
    if not rows or not all(isinstance(row, dict) for row in rows):
        return None
    fields = sorted({key for row in rows for key in row})
    names = {key for p in PROFILES for sig in p['input_signatures']
             if len(sig['input_keys']) == 1 for key in sig['input_keys']
             if sig['record_keys'].get(key) == fields}
    return next(iter(names)) if len(names) == 1 else None


def input_blocks(task):
    """Return a classification view, never a replacement for the original material."""
    inputs = dict(task.get('inputs') or {})
    if isinstance(inputs.get('work_contract'), (dict, str)):
        inputs.pop('work_contract')
    files = task.get('files') or []
    if files:
        # Do not discard an additional source, guess joins, or trust a filename as a type.
        if len(files) != 1 or inputs:
            return None
        source = files[0].get('data')
        if isinstance(source, dict):
            inputs = source
        elif isinstance(source, list):
            inputs = {'rows': source}
        else:
            return None
    if set(inputs) == {'rows'} and isinstance(inputs['rows'], list):
        key = _table_name(inputs['rows'])
        if key:
            inputs = {key: inputs['rows']}
    blocks = inputs.get('blocks')
    if (set(inputs) <= {'blocks', 'output_contract'} and isinstance(blocks, list) and blocks
            and all(isinstance(b, dict) and isinstance(b.get('input'), dict) for b in blocks)):
        return [b['input'] for b in blocks]
    return [inputs]


def signature(value):
    return {'input_keys':sorted(value), 'record_keys':{
        key:sorted({field for row in rows if isinstance(row, dict) for field in row})
        for key,rows in value.items() if isinstance(rows, list) and any(isinstance(row,dict) for row in rows)}}


def public_facts(task):
    blocks = input_blocks(task)
    if blocks is None:
        return {'scope':{}, 'signatures':[], 'opaque_files':True}
    facts = {'blocks':len(blocks),'max_array':0,'path_depth':0,'reference_hops':0}
    def walk(value,key=''):
        if isinstance(value,list):
            facts['max_array']=max(facts['max_array'],len(value))
            if key=='path':facts['path_depth']=max(facts['path_depth'],len(value))
            for row in value:walk(row)
        elif isinstance(value,dict):
            if key=='tables':facts['reference_hops']=max(facts['reference_hops'],len(value))
            for k,v in value.items():walk(v,k)
    for block in blocks:walk(block)
    return {'scope':facts,'signatures':[signature(block) for block in blocks],
            'opaque_files':False}


def select_from_evidence(proposal,task):
    if task.get('work_type')!='data':
        return {**proposal,'selection_basis':{'status':'unprofiled_code','cost_advantage_verified':False}}
    facts=public_facts(task)
    profiles={p['family']+':'+p['contract']:p for p in PROFILES}
    identity=proposal.get('profile_id');profile=profiles.get(identity)
    basis={'profile_id':identity,'public_facts':facts,'cost_advantage_verified':False}
    result={**proposal,'model_proposal':{k:proposal.get(k) for k in ['route','profile_id','reason','delegation_scope','verification']},
            'route':'SOL_DIRECT','delegation_scope':'','verification':'元依頼に必要な確認を会話側で行う。','selection_basis':basis}
    def reject(status,reason):
        basis['status']=status;result['reason']=reason;return result
    if profile is None or facts['opaque_files']:
        return reject('no_compatible_profile','元条件と確認可能な観測範囲の一致を確かめられないため会話側で処理します。')
    if any(s not in profile.get('input_signatures',[]) for s in facts['signatures']):
        return reject('signature_mismatch','分類された契約と元資料の構造が一致しないため、会話側で処理します。')
    if identity not in candidates(facts, task.get('data_schema')):
        return reject('output_shape_mismatch','分類された契約と指定された出力欄が一致しないため、会話側で処理します。')
    if any(facts['scope'][key]>limit for key,limit in profile['scope_max'].items()):
        return reject('outside_observed_scope','元資料の規模が選択された契約の観測上限を超えるため、会話側で処理します。')
    if profile['requires_executable_full_check']:
        return reject('full_execution_check_required','段階丸め・固定時差の全対象を実行検算するため、会話側で処理します。')
    arms=profile['arms']
    best_quality=max(Fraction(r['exact_adopted'],r['tasks']) for r in arms.values())
    eligible=[a for a in ['A','L','G'] if Fraction(arms[a]['exact_adopted'],arms[a]['tasks'])==best_quality
              and arms[a]['cost_unknown_tasks']==0 and arms[a]['mean_known_Credits'] is not None]
    if not eligible:return reject('no_fully_measured_comparator','同条件で品質と費用を比較できる十分な記録がないため会話側で処理します。')
    chosen=min(eligible,key=lambda a:Decimal(arms[a]['mean_known_Credits']))
    result['route']={'A':'SOL_DIRECT','L':'LUNA_REVIEW','G':'GEMMA_DIRECT'}[chosen]
    result['delegation_scope']='元依頼で指定されたデータ作成のみ。' if chosen!='A' else ''
    result['verification']='元資料の必要値・対象・例外を確認し、利用に支障のある誤りだけ修正する。'
    result['reason']=f"{profile['family']}の同契約・観測規模内で、最終品質と確認修復・引取り込みの記録を比較して選びました。"
    basis.update(status='matched',selected_arm=chosen,eligible_arms=eligible,
                 observed_mean_Credits=arms[chosen]['mean_known_Credits'],
                 observed_final_exact=arms[chosen]['exact_adopted'],observed_tasks=arms[chosen]['tasks'],
                 cost_basis='historical mean with repair/fallback; no claim about current invoice')
    return result


def forced_sol(task):
    """Skip classification if no classification could change the data route."""
    if task.get('work_type') != 'data':
        return None
    evidence = {}
    facts = public_facts(task)
    for identity in candidates(facts, task.get('data_schema')):
        result = select_from_evidence({'profile_id': identity}, task)
        if result['route'] != 'SOL_DIRECT':
            return None
        evidence[identity] = result['selection_basis']['status']
    status = 'forced_sol' if evidence else 'no_compatible_profile'
    reason = '該当し得る処理はすべて、既存の検算・規模・費用条件でSol担当になります。'
    if not evidence:
        reason = ('複数の資料や未対応の形式を一つの表とみなさず、会話側で処理します。'
                  if facts['opaque_files'] else '入力構造と出力条件に合う実測分類がないため、会話側で処理します。')
    return {'state':'COMPLETE', 'route':'SOL_DIRECT', 'source':'HOST_PRECHECK',
            'reason':reason, 'profile_id':'NONE',
            'delegation_scope':'', 'verification':'元依頼に必要な確認を会話側で行う。',
            'model_called':False, 'usage':None, 'usage_capture_complete':True,
            'selection_basis':{'status':status, 'candidate_status':evidence, 'public_facts':facts}}
