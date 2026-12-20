"""Describe observed contracts using public input signatures and output fields."""
from .knowledge import PROFILES


# Required result fields and the semantic distinctions the classifier must check.
CONTRACTS = {
    'ABSTENTION:BASIC': ('answers', 'Answer in question order with source evidence; leave unstated facts null.'),
    'ACTION_EXTRACTION:BASIC': ('actions', 'Extract explicit requests from notes, preserving text and order.'),
    'ACTION_EXTRACTION:HARD': ('actions', 'Use message kinds and cancellation references; preserve missing owners and assign status.'),
    'ALLOWLIST_DIFF:BASIC': ('changes blocked', 'Diff keys including absent vs null; flag disallowed changes.'),
    'CALENDAR_CAPACITY:BASIC': ('allocations remaining_units', 'Allocate units to listed eligible days up to capacity; return remainder.'),
    'CLAUSE_RETRIEVAL:BASIC': ('clauses', 'Quote complete clauses selected by category with source IDs.'),
    'COMPOSITE_DEDUP:BASIC': ('duplicate_ids', 'Keep the first normalized composite key; return duplicate IDs in order.'),
    'DECIMAL_RULE_ORDER:BASIC': ('rows sum_cents', 'Clamp amount minus deduction at zero, discount the balance, then round HALF UP to cents per row.'),
    'DECIMAL_RULE_ORDER:HARD': ('rows sum_cents', 'Keep every row. A cancelled row contributes zero with no fee. Otherwise clamp the deducted base at zero, round the discounted balance HALF UP to cents, apply tax and round the taxed balance HALF UP, then add the fee.'),
    'DEPENDENCY_LAYERS:BASIC': ('waves blocked_ids', 'Schedule waves after prerequisites; list blocked IDs.'),
    'DEPENDENCY_LAYERS:HARD': ('waves blocked_ids', 'Limit ready nodes per wave by capacity and priority; report blocked nodes.'),
    'EVENT_REVISION:BASIC': ('records', 'Select greatest sequence per entity; emit surviving latest values.'),
    'EVENT_REVISION:HARD': ('records cancelled_ids', 'Resolve revision and sequence per key; emit live records and cancelled keys.'),
    'GROUP_AGGREGATION:BASIC': ('groups', 'Group active rows; emit counts and sums per group.'),
    'GROUP_AGGREGATION:HARD': ('groups', 'Select latest revision per ID first, then emit category counts and sums.'),
    'MULTIHOP_LOOKUP:BASIC': ('mailbox evidence_ids', 'Follow catalog and team IDs to a mailbox; return traversed IDs.'),
    'MULTIHOP_LOOKUP:HARD': ('results', 'Traverse ordered named tables per request; emit status, mailbox and evidence path.'),
    'NESTED_TRANSFORM:BASIC': ('teams', 'Keep individual items inside each team alongside its total.'),
    'NESTED_TRANSFORM:HARD': ('groups', 'Build a path tree with subtree totals and individual items at each leaf.'),
    'RESOURCE_CONFLICT:BASIC': ('conflicts', 'List overlapping reservation ID pairs within a resource.'),
    'SOURCE_PRECEDENCE:BASIC': ('records unresolved_ids', 'Use source priority; identify conflicting values tied at the best priority.'),
    'THREE_WAY_MATCH:BASIC': ('results unknown_invoice_ids', 'Compare orders, received and invoices after summation; report unknown invoice IDs separately.'),
    'THREE_WAY_MATCH:HARD': ('results unknown_invoice_ids', 'Match receipt and invoice order references to orders, summing repeated quantities.'),
    'TIMEZONE_OFFSET:BASIC': ('rows', 'Convert timestamps using shared fixed offsets.'),
    'TIMEZONE_OFFSET:HARD': ('rows', 'Convert timestamps using the individual source and target offsets of each row.'),
    'UNIT_CONVERSION:BASIC': ('rows rejected_ids', 'Convert quantities into base units and list unknown unit IDs.'),
    'UNIT_CONVERSION:HARD': ('rows rejected_ids', 'Convert between source and target units by rational rates; round once to minor units.'),
    'UNPIVOT:BASIC': ('records', 'Emit one record per non-null month cell in requested order.'),
}


def closed_output_fields(schema):
    """Only exclude structurally impossible outputs for a simple, closed object."""
    if not isinstance(schema, dict):
        return None
    props = schema.get('properties', {})
    if isinstance(props, dict) and set(props) == {'results'}:
        item = props['results'].get('items', {}) if isinstance(props['results'], dict) else {}
        wrapper = item.get('properties', {}) if isinstance(item, dict) else {}
        if isinstance(wrapper, dict) and set(wrapper) == {'block_id', 'result'}:
            schema = wrapper['result']
    if (isinstance(schema, dict) and schema.get('type') == 'object'
            and schema.get('additionalProperties') is False
            and 'patternProperties' not in schema and isinstance(schema.get('properties'), dict)):
        return set(schema['properties'])
    return None


def candidates(facts, schema):
    fields = closed_output_fields(schema)
    choices = {}
    for profile in PROFILES:
        identity = profile['family'] + ':' + profile['contract']
        if facts['opaque_files'] or not all(
                s in profile['input_signatures'] for s in facts['signatures']):
            continue
        required, description = CONTRACTS[identity]
        if fields is None or set(required.split()) <= fields:
            choices[identity] = description
    return choices
