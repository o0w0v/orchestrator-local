"""Render within-study historical comparisons from aggregate, public data."""
from decimal import Decimal, ROUND_CEILING
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo
from 表示通貨 import money, save_usd

ROOT = Path(__file__).resolve().parent
INK = '#1f304b'
MUTED = '#52647d'
GREEN = '#23765a'
ORANGE = '#9b591f'
RED = '#ab383e'


def font(path, size):
    return ImageFont.truetype(str(path), size)


def write(draw, xy, value, f, fill=INK, anchor=None):
    draw.text(xy, value, font=f, fill=fill, anchor=anchor)


def wrap(draw, value, f, width):
    lines, line = [], ''
    for char in value:
        if line and draw.textlength(line + char, font=f) > width:
            lines.append(line)
            line = ''
        line += char
    if line:
        lines.append(line)
    return lines


def change_label(value):
    percent = Decimal(value)
    return f'{abs(percent):.2f}%' + ('減' if percent >= 0 else '増')


def display_note(value):
    # These source annotations contain credit amounts inside prose.
    for raw in ('16.60040', '14.78828', '1.66665', '39.181'):
        value = value.replace(raw, money(raw, 3))
    return value.replace('表示費用は原報告の小数3桁。', '原報告の丸め済み費用をUSD換算。')


def draw_panel(panel, font_path, data_hash, token_mode=False):
    width = 1900
    scratch = ImageDraw.Draw(Image.new('RGB', (width, 10)))
    note_font = font(font_path, 24)
    blocks = []
    for study in panel['studies']:
        notes = wrap(scratch, study['note'] if token_mode else display_note(study['note']), note_font, width - 140)
        height = 119 + 79 * len(study['alternatives']) + 34 * len(notes) + 33
        blocks.append((study, notes, height))
    height = 260 + sum(item[2] for item in blocks) + 155
    image = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(image)
    write(draw, (65, 38), panel['title'], font(font_path, 41))
    write(draw, (65, 106), panel['subtitle'], font(font_path, 25), MUTED)
    metadata = json.loads((ROOT / '過去比較データ.json').read_text(encoding='utf8'))
    cumulative = json.loads((ROOT / metadata['completed_batches_aggregate']).read_text(encoding='utf8'))
    caption = f"{metadata['as_of_jst']}｜各段の条件を明記。第1〜第{len(cumulative['included_completed_batches'])}バッチの合算は、累計{cumulative['tasks_per_arm']:,}課題の主図に掲載。"
    write(draw, (65, 150), caption, font(font_path, 23), MUTED)
    ratios = [Decimal(a['baseline_index']) for s in panel['studies'] for a in s['alternatives']]
    axis_max = max(Decimal(100), (max(ratios) / 25).to_integral_value(rounding=ROUND_CEILING) * 25)
    # A modest right margin makes the endpoint and its label readable.
    if axis_max == max(ratios):
        axis_max += 25
    left, plot_width, info = 540, 665, 1240
    ticks = [0, 100] + ([200] if axis_max >= 200 else []) + ([400] if axis_max >= 400 else [])
    if axis_max not in ticks:
        ticks.append(axis_max)
    for tick in ticks:
        x = left + float(Decimal(tick) / axis_max) * plot_width
        write(draw, (x, 215), str(int(tick)), font(font_path, 22), MUTED, 'mm')
    write(draw, (info, 204), '総tokensの差 ／ 総tokens' if token_mode else '小計の差 ／ USD換算小計（米ドル）', font(font_path, 23), MUTED)
    y = 250
    for study, notes, block_height in blocks:
        draw.rounded_rectangle((40, y, width - 40, y + block_height - 13), radius=16, fill='#f5f7fa')
        tags = ('｜† 未計測分あり' if '未計測消費あり' in study['flags'] else '')
        header = f"{study['label']}  {study['tasks']}件 {tags}"
        write(draw, (65, y + 15), header, font(font_path, 30))
        baseline = study['baseline']
        number = (f"{int(baseline['Credits']):,}" if token_mode else money(baseline['Credits'], 3))
        unit = 'tokens' if token_mode else ''
        summary = f"基準100：{baseline['label']}｜{number} {unit}｜{baseline['quality']}"
        write(draw, (65, y + 62), summary, font(font_path, 24), MUTED)
        for index, arm in enumerate(study['alternatives']):
            row = y + 112 + 79 * index
            label_lines = wrap(draw, arm['label'], font(font_path, 26), left - 90)
            assert len(label_lines) <= 2, arm['label']
            for offset, label in enumerate(label_lines):
                write(draw, (65, row + 27 * offset), label, font(font_path, 26))
            draw.rounded_rectangle((left, row + 9, left + plot_width, row + 46), radius=6, fill='#e5eaf1')
            reduction = Decimal(arm['subtotal_reduction_percent'])
            color = RED if reduction < 0 else ('#bc874a' if arm['quality_warning'] else '#4e8eae')
            end = left + float(Decimal(arm['baseline_index']) / axis_max) * plot_width
            draw.rounded_rectangle((left, row + 9, max(left + 5, end), row + 46), radius=5, fill=color)
            reference = left + float(Decimal(100) / axis_max) * plot_width
            draw.line((reference, row + 2, reference, row + 55), fill='#4c5f78', width=3)
            amount = f"{int(arm['Credits']):,}" if token_mode else money(arm['Credits'], 3)
            write(draw, (info, row - 2), f"{change_label(reduction)}｜{amount}", font(font_path, 29), RED if reduction < 0 else GREEN)
            detail = arm['quality']
            if arm.get('additional_cost_note'):
                detail += '｜' + arm['additional_cost_note']
            assert draw.textlength(detail, font=font(font_path, 24)) <= width - info - 55, detail
            write(draw, (info, row + 38), detail, font(font_path, 24), ORANGE if arm['quality_warning'] else MUTED)
        row = y + 119 + 79 * len(study['alternatives'])
        for line in notes:
            write(draw, (65, row), line, note_font, MUTED)
            row += 34
        y += block_height
    foot = ('入力＋出力tokens。cacheは入力内数、reasoningは出力内数。Credits削減率へ換算しない。'
            if token_mode else '1 Credit＝US$0.04の表示換算。比較範囲は各段に記載。実請求・電力費は未測定。')
    write(draw, (65, y + 20), foot, font(font_path, 23), MUTED)
    write(draw, (65, y + 60), '† 欠測を0とした総額ではない。品質欄は各試験の指標で、全文章・未知課題の同等性を保証しない。', font(font_path, 22), MUTED)
    write(draw, (65, y + 99), '詳細・出典SHA-256：説明資料/過去の比較.md・過去比較データ.json', font(font_path, 22), MUTED)
    metadata = PngInfo()
    metadata.add_text('aggregate_data_sha256', data_hash)
    metadata.add_text('aggregate_data_hash_method', 'canonical-json-utf8-sorted-compact')
    path = ROOT / '図' / (panel['slug'] + '.png')
    if token_mode:
        image.save(path, pnginfo=metadata)
    else:
        save_usd(image, path, {'aggregate_data_sha256': data_hash, 'aggregate_data_hash_method': 'canonical-json-utf8-sorted-compact'})


def historical_charts(font_path):
    raw = (ROOT / '過去比較データ.json').read_bytes()
    data = json.loads(raw)
    canonical = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf8')
    digest = hashlib.sha256(canonical).hexdigest()
    ids = [s['id'] for panel in data['panels'] for s in panel['studies']]
    assert len(ids) == len(set(ids))
    for panel in data['panels']:
        for study in panel['studies']:
            for arm in [study['baseline'], *study['alternatives']]:
                ratio = Decimal(arm['Credits']) / Decimal(study['baseline']['Credits']) * 100
                assert Decimal(arm['baseline_index']) == ratio
                assert Decimal(arm['subtotal_reduction_percent']) == 100 - ratio
        draw_panel(panel, font_path, digest)
    draw_panel(dict(slug='08_経路費の再分析', title='同じ100件を使った経路費の再分析',
                    subtitle='Luna＋Sol確認＝100。新規実験ではなく、既存記録の再分析。',
                    studies=data['reanalyses']), font_path, digest)
    studies = []
    for item in data['token_only']:
        a = item['direct_total_tokens']
        b = item['delegated_total_tokens']
        ratio = Decimal(b) / Decimal(a) * 100
        studies.append(dict(label=item['label'], tasks=1, flags=[], note=item['note'],
                            baseline=dict(label='Sol単独', Credits=str(a), quality='当時の記録範囲'),
                            alternatives=[dict(label='Gemma分担＋Sol', Credits=str(b),
                                               baseline_index=str(ratio), subtotal_reduction_percent=str(100 - ratio),
                                               quality='費用・品質の範囲に留保', quality_warning=True)]))
    draw_panel(dict(slug='09_トークン限定比較', title='トークンだけの測定はCreditsと分ける',
                    subtitle='各試験のSol総tokens＝100。未計測の修復や試験側の不備を明記。', studies=studies),
               font_path, digest, token_mode=True)


if __name__ == '__main__':
    historical_charts(Path('C:/Windows/Fonts/meiryo.ttc'))
