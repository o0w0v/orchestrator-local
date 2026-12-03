"""Display historical credit subtotals in one explicitly assumed currency."""
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path

from PIL.PngImagePlugin import PngInfo

CONFIG = json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
assert CONFIG['currency'] == 'USD'
USD_PER_CREDIT = Decimal(CONFIG['usd_per_credit'])
assert USD_PER_CREDIT > 0


def usd(value):
    return Decimal(str(value)) * USD_PER_CREDIT


def money(value, places=2):
    amount = usd(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return f'US${amount:,.{places}f}'


def save_usd(image, path, metadata=None):
    info = PngInfo()
    for key, value in (metadata or {}).items():
        info.add_text(key, str(value))
    info.add_text('display_currency', 'USD')
    info.add_text('usd_per_credit', str(USD_PER_CREDIT))
    info.add_text('cost_kind', 'converted_known_subtotal_not_actual_invoice')
    canonical = json.dumps(CONFIG, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    info.add_text('display_currency_config_sha256', hashlib.sha256(canonical).hexdigest())
    image.save(path, pnginfo=info)
