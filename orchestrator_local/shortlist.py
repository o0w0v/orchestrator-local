"""High precision shortcuts for one parsed attachment.

Never infer the operation from a filename or row values. The historical selector
still enforces quality, scope and measured costs even when the contract is clear.
"""
from __future__ import annotations
import re
from .contract_candidates import candidates, CONTRACTS
from .evidence_selection import public_facts, select_from_evidence

from .core import packed

VERSION = 'attached_contract_v3'


def _word(text, name):
    return bool(re.search(r'(?<![a-z0-9_])'+re.escape(name)+r'(?![a-z0-9_])',text,re.I))


def shortcut(task):
    """Return (single compatible profile, evidence), or None for normal classification."""
    files=task.get('files') or []
    if (task.get('work_type')!='data' or task.get('inputs') or len(files)!=1
        or not structured_file(files[0])):
        return None
    # Do not use an output constraint invented by the host to make the signature unique.
    facts=public_facts(task)
    options=candidates(facts,None)
    if facts['scope'].get('blocks')!=1 or len(options)!=1:
        return None
    key=next(iter(options))
    text=task['request'].replace(files[0]['name'],'')
    if not _word(text,'JSON') or re.search(
        r'代わり|ではなく|でなく|不要|無視|しないで|求めない|除かず|含めないで|最小|最古|'
        r'中央値|平均|割合|集計しない|上位|順序を変|(?:not|ignore)\b',text,re.I):
        return None
    def words(*items):return all(_word(text,k) for k in items)
    def concepts(*items):return all(re.search(x,text,re.I) for x in items)
    if not words(*CONTRACTS[key][0].split()):
        return None
    # Some common operations have enough explicit cues. Keep the semantic classifier
    # for scheduling policies, novel rules and uncertain descriptions.
    if key=='GROUP_AGGREGATION:HARD':
        clear=(words('id','revision','category','count','sum','cancelled')
               and concepts(r'revision.{0,8}最大|最大.{0,8}revision',r'取消|除外',
                            r'category別|categoryごと|category単位',r'件数',r'金額合計|合計金額'))
    elif key=='EVENT_REVISION:HARD':
        clear=(words('key','revision','sequence','value','cancelled')
               and concepts(r'keyごと|key別',r'revision.{0,8}最大|最大.{0,8}revision',
                            r'同じ|同率|同値|同点',r'sequence.{0,8}最大|最大.{0,8}sequence',r'取消|除外'))
    elif key=='THREE_WAY_MATCH:HARD':
        clear=(words('orders','receipts','invoices','order_id','quantity','OK','DIFF')
               and concepts(r'三点照合',r'合算|合計|足し',r'未登録|発注にない',r'一致|同じ'))
    elif key=='UNIT_CONVERSION:HARD':
        clear=(words('from_unit','to_unit','units_to_base','quantity')
               and concepts(r'換算|変換',r'未登録|不明|未知',r'丸め|四捨五入|端数'))
    else:
        return None
    if not clear or key not in candidates(facts,task.get('data_schema')):
        return None
    return key,VERSION


def status_not_requested(task):
    """Only opt out for an explicit output list, never silently add status."""
    if list(candidates(public_facts(task),None))!=['ACTION_EXTRACTION:HARD']:
        return False
    text=task['request'].replace(task['files'][0]['name'],'')
    if _word(text,'status') or re.search('状態|ステータス',text):
        return False
    m=re.search(r'([a-zA-Z_]\w*(?:\s*[,、]\s*[a-zA-Z_]\w*)+)\s*を含む\s*actions配列',text,re.ASCII)
    return bool(m and 'id' in re.split(r'\s*[,、]\s*',m[1]))


def local_choice(task):
    hit=shortcut(task)
    if not hit:return None
    key,version=hit
    result=select_from_evidence(dict(profile_id=key,source='HOST_PRECHECK',state='COMPLETE',
        reason='形式と依頼の操作が一致',model_called=False,usage=None,usage_capture_complete=True),task)
    result['selection_basis']['classification']=version
    return result



def limited_gain(task):
    """Pre-classification exclusions for one small structured input.

    A capacity-constrained graph must be replayed from scratch to verify all
    dependencies and priorities. For short transformations, the data fit a
    single small table even if the external container is an object.
    """
    files = task.get('files', [])
    if len(files) != 1 or task.get('inputs') or task.get('work_type') != 'data':
        return None
    doc = files[0]
    src = doc.get('data')
    if not isinstance(src, dict) or not structured_file(doc):
        return None
    profiles = candidates(public_facts(task), None)
    if len(profiles) != 1:
        return None
    key = next(iter(profiles))
    if key == 'DEPENDENCY_LAYERS:HARD' and 0 < len(src['nodes']) <= 16:
        return 'graph_requires_replay'
    driver = {'UNIT_CONVERSION:HARD':'rows','EVENT_REVISION:HARD':'events'}.get(key)
    if driver and 0 < len(src[driver]) <= 10:
        return 'short_transform'
    return None

def structured_file(doc):
    # Files are parsed by the server from the allowed inbox, attachment text
    # or a host-bound snapshot. This check never grants access to a path.
    return (doc.get('source') in (None, 'chat_text', 'chat_file')
            and doc.get('name', '').lower().endswith(('.csv', '.json')))


# No knowledge of filenames, trial IDs, answers, or requested numeric values.
def small_join(task, limit=10):
    """Count the driving table, not the largest of several lookup tables."""
    docs = task.get('files') or []
    if len(docs) != 1 or task.get('inputs') or task.get('work_type') != 'data':
        return False
    src = docs[0]['data']
    if not isinstance(src, dict) or len(packed(src).encode('utf8')) > 4096:
        return False
    profiles = candidates(public_facts(task), task.get('data_schema'))
    drivers = {'THREE_WAY_MATCH':'orders','MULTIHOP_LOOKUP':'requests'}
    if not profiles:
        return False
    for profile in profiles:
        key = drivers.get(profile.partition(':')[0])
        rows = src.get(key)
        if not isinstance(rows, list) or not 0 < len(rows) <= limit:
            return False
    return True


def single_groups(task, exports, hit):
    text = task['request'].replace(task['files'][0]['name'], '')
    return (hit[0]=='GROUP_AGGREGATION:HARD' and len(exports)==1
                and exports[0]['pointer']=='/data/groups'
                and exports[0]['columns']==['category','count','sum']
                and re.search('groups配列のJSON',text,re.I) and len(re.findall('json',text,re.I))==1
                and not re.search('追加|別の配列|ほかに|他に|明細|含む|加え|フィールド|含めて', text))


def direct_reason(task):
    if task.get('inputs') or len(task.get('files', [])) != 1 or task['work_type'] != 'data':
        return None
    if not structured_file(task['files'][0]):
        return None
    if small_join(task):
        return 'short_join'
    return limited_gain(task) or ('unrequested_status' if status_not_requested(task) else None)
