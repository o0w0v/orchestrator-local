"""Regenerate the explanation PNGs from the public data using Pillow."""
import argparse
from decimal import Decimal, ROUND_CEILING
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from 表示通貨 import usd, money, save_usd

ROOT = Path(__file__).resolve().parent
INK = "#1f304b"
MUTED = "#52647d"
EDGE = "#8293ab"
GREEN = "#23765a"
BLUE = "#3267a9"


def make_font(path, size):
    return ImageFont.truetype(str(path), size)


def text(draw, xy, value, font, fill=INK, anchor=None):
    draw.text(xy, value, font=font, fill=fill, anchor=anchor)


def node(draw, box, lines, font_path, fill="#eef4fc", outline="#a5bddb", size=30):
    draw.rounded_rectangle(box, radius=18, fill=fill, outline=outline, width=2)
    width = box[2] - box[0] - 30
    for font_size in range(size, 18, -1):
        font = make_font(font_path, font_size)
        if all(draw.textbbox((0, 0), line, font=font)[2] <= width for line in lines):
            break
    else:
        raise ValueError("Node text does not fit: " + str(lines))
    spacing = font_size + 15
    start = (box[1] + box[3]) / 2 - (len(lines) - 1) * spacing / 2
    for index, line in enumerate(lines):
        text(draw, ((box[0] + box[2]) / 2, start + index * spacing), line, font, anchor="mm")


def arrow(draw, points, color=EDGE, width=4, dashed=False):
    for start, end in zip(points, points[1:]):
        if dashed:
            distance = math.dist(start, end)
            for offset in range(0, int(distance), 17):
                a, b = offset / distance, min(offset + 9, distance) / distance
                draw.line([(start[0] + (end[0] - start[0]) * a, start[1] + (end[1] - start[1]) * a),
                           (start[0] + (end[0] - start[0]) * b, start[1] + (end[1] - start[1]) * b)],
                          fill=color, width=width)
        else:
            draw.line([start, end], fill=color, width=width)
    before, end = points[-2:]
    angle = math.atan2(end[1] - before[1], end[0] - before[0])
    wings = [(end[0] - 16 * math.cos(angle + delta), end[1] - 16 * math.sin(angle + delta))
             for delta in (-0.45, 0.45)]
    draw.polygon([end, *wings], fill=color)


def aggregate_batches(data):
    """Sum task counts and costs before calculating any cumulative rate."""
    batches = data['batches']
    assert [b['batch'] for b in batches] == [1, 2, 3, 4, 5, 6]
    assert len({b['source_id'] for b in batches}) == len(batches)
    arm_names = ('A', 'L', 'G', 'AUTO')
    result = {
        'as_of_jst': data['as_of_jst'],
        'source': '集計データ.json',
        'source_sha256_normalized_json': hashlib.sha256(json.dumps(
            data, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf8')).hexdigest(),
        'included_completed_batches': [b['batch'] for b in batches],
        'source_ids': [b['source_id'] for b in batches],
        'method': 'Sum costs and quality counts over the six completed batches; calculate rates from summed costs, not the mean of batch percentages.',
        'scope': 'Observed cumulative results of the policies and difficulty mixtures used in batches 1-6; not a rerun of all 3000 tasks under the latest policy.',
        'policy_note': 'AUTO used three Gemma families in batch 1 and two in batches 2-6. Batches 4-6 used declared legacy arithmetic checks. Batches 5/6 each have 200 legacy-level and 300 harder tasks.',
        'batch_5_exact_mismatch_review': batches[-2]['exact_mismatch_review'],
        'batch_6_exact_mismatch_review': batches[-1]['exact_mismatch_review'],
        'batch_5_condition': batches[-2]['condition'],
        'batch_6_condition': batches[-1]['condition'],
        'arms': {},
    }
    for b in batches:
        assert {v['tasks'] for v in b['arms'].values()} == {500}
    for name in arm_names:
        records = [b['arms'][name] for b in batches]
        values = {key: sum(r[key] for r in records) for key in (
            'tasks', 'exact_adopted', 'wrong_adopted_data', 'not_adopted',
            'Sol_fallback', 'uncertain_usage_tasks')}
        amount = sum((Decimal(r['Credits']) for r in records), Decimal(0))
        values.update(Credits=str(amount),
                      exact_adopted_percent=str(Decimal(values['exact_adopted']) / values['tasks'] * 100),
                      Credits_per_exact_adopted=str(amount / values['exact_adopted']),
                      Local_job_observed_seconds=str(sum((Decimal(str(r['Local_job_observed_seconds'])) for r in records), Decimal(0))))
        assert values['exact_adopted'] + values['wrong_adopted_data'] + values['not_adopted'] == values['tasks']
        result['arms'][name] = values
    result['tasks_per_arm'] = result['arms']['A']['tasks']
    result['logical_arm_results'] = result['tasks_per_arm'] * len(arm_names)
    result['paired_auto_vs_luna'] = {key: sum(b['paired_auto_vs_luna'].get(key, 0) for b in batches)
                                    for key in ('BOTH', 'ALTERNATIVE_ONLY', 'LUNA_ONLY', 'NEITHER', 'cheaper', 'same_cost', 'more_expensive', 'cost_unknown')}
    for name, values in result['arms'].items():
        values['subtotal_reduction_vs_Sol_percent'] = str((1 - Decimal(values['Credits']) / Decimal(result['arms']['A']['Credits'])) * 100)
        values['subtotal_reduction_vs_Luna_percent'] = str((1 - Decimal(values['Credits']) / Decimal(result['arms']['L']['Credits'])) * 100)
    result['AUTO_less_than_Luna_Credits'] = str(Decimal(result['arms']['L']['Credits']) - Decimal(result['arms']['AUTO']['Credits']))
    result.update(actual_invoice=None, electricity=None, strict_total_cost_reduction_percent=None,
                  quality_metric=data['quality_metric'], batch_5='COMPLETE_INCLUDED', batch_6='COMPLETE_INCLUDED')
    assert result['tasks_per_arm'] == 3000
    assert sum(result['paired_auto_vs_luna'][k] for k in ('BOTH','ALTERNATIVE_ONLY','LUNA_ONLY','NEITHER')) == 3000
    return result


def cost_chart(total, font_path, filename='01_クレジット比較.png'):
    image = Image.new('RGB', (2000, 1380), 'white')
    draw = ImageDraw.Draw(image)
    arms = total['arms']; count = total['tasks_per_arm']; batches = len(total['included_completed_batches'])
    text(draw, (80, 48), f'累計{count:,}課題・4方式の費用比較（USD換算）', make_font(font_path, 48))
    text(draw, (80, 130), f'第1〜第{batches}バッチ：各500課題を合算。作成・確認・必要な修復込み。', make_font(font_path, 30), MUTED)
    draw.rounded_rectangle((80, 195, 1920, 277), radius=15, fill='#e9f5ef')
    reduction_a = Decimal(arms['AUTO']['subtotal_reduction_vs_Sol_percent'])
    reduction_l = Decimal(arms['AUTO']['subtotal_reduction_vs_Luna_percent'])
    text(draw, (110, 215), f'自動分担の既知小計：Sol単独比 {reduction_a:.2f}%減 ／ Luna＋Sol比 {reduction_l:.2f}%減', make_font(font_path, 34), GREEN)
    counts = ' ／ '.join(f"{label} {arms[name]['exact_adopted']:,}" for name, label in [('A','Sol'),('L','Luna＋Sol'),('G','Gemma＋Sol'),('AUTO','自動')])
    text(draw, (80, 309), '採用データ完全一致：' + counts, make_font(font_path, 28), '#96531d')
    left, plot_width, bottom = 420, 1040, 910
    axis_max = int((usd(arms['A']['Credits']) / 20).to_integral_value(rounding=ROUND_CEILING)) * 20
    labels = {'A': ['Sol単独'], 'L': ['Luna＋Sol確認'], 'G': ['Gemma＋Sol確認'], 'AUTO': ['自動分担', '各バッチの実施時ルール']}
    colors = {'A': '#8794a8', 'L': '#5c7db5', 'G': '#ba8b46', 'AUTO': '#2e8a68'}
    for tick in range(0, axis_max + 1, 20):
        x = left + tick / axis_max * plot_width
        draw.line((x, 389, x, bottom), fill='#e4eaf1', width=2)
        text(draw, (x, bottom + 16), f'${tick}', make_font(font_path, 24), MUTED, anchor='mt')
    text(draw, (1660, 365), '完全一致／課題数', make_font(font_path, 25), MUTED)
    for index, name in enumerate(('A', 'L', 'G', 'AUTO')):
        y = 412 + index * 130; values = arms[name]
        for k, label in enumerate(labels[name]):
            text(draw, (80, y + 39 * k), label, make_font(font_path, 30 if k == 0 else 22), INK if k == 0 else MUTED)
        end = left + float(usd(values['Credits'])) / axis_max * plot_width
        draw.rounded_rectangle((left, y, end, y + 61), radius=8, fill=colors[name])
        suffix = ' †' if values['uncertain_usage_tasks'] else ''
        text(draw, (end + 17, y + 12), money(values['Credits']) + suffix, make_font(font_path, 29))
        text(draw, (1660, y + 2), f"{values['exact_adopted']:,}/{values['tasks']:,}", make_font(font_path, 29))
        text(draw, (1660, y + 43), f"不一致の採用 {values['wrong_adopted_data']}件", make_font(font_path, 23), MUTED)
    text(draw, (left + plot_width / 2, 990), '比較用の費用小計（米ドル / USD）', make_font(font_path, 29), MUTED, anchor='mm')
    text(draw, (80, 1040), f"自動分担とLuna＋Solの小計差は {money(total['AUTO_less_than_Luna_Credits'])}。削減率は表示丸め前の値から算出。", make_font(font_path, 26), MUTED)
    if count >= 2500:
        note = f"Gemmaの不一致{arms['G']['wrong_adopted_data']}件には、第5バッチの句点差5件を含む。すべてを重大な誤りとは扱わない。"
    else:
        note = '既知型の合成入力を反復した比較。データ一致は、全文章の品質や未知課題での同等性を保証しない。'
    text(draw, (80, 1090), note, make_font(font_path, 24), MUTED)
    counts = ' ／ '.join(f"{label}{arms[name]['uncertain_usage_tasks']}件" for name, label in [('A','Sol'),('L','Luna'),('G','Gemma'),('AUTO','自動')])
    text(draw, (80, 1140), '† 費用不明の課題数：' + counts + '。欠測を0にした総額ではない。', make_font(font_path, 24), MUTED)
    note = f'第1は3型、第2〜第{batches}は2型をGemmaへ送る固定ルール。'
    if batches >= 5:
        note += '第5以降は各200課題が従来級、300課題が難化。'
    text(draw, (80, 1190), note, make_font(font_path, 24), MUTED)
    text(draw, (80, 1240), '表示換算：1 Credit＝US$0.04。比較用の既知小計で、実請求額・電力費ではない。', make_font(font_path, 24), MUTED)
    text(draw, (80, 1290), f"{total['as_of_jst']}時点の完了結果。{count:,}課題×4方式。Lunaの自由な依頼分類の費用は未測定。", make_font(font_path, 24), MUTED)
    save_usd(image, ROOT / '図' / filename, {'source_aggregate_sha256': total['source_sha256_normalized_json']})


def batch_cost_chart(data, font_path):
    image = Image.new("RGB", (1800, 1120), "white")
    draw = ImageDraw.Draw(image)
    batch = next(b for b in data["batches"] if b['batch'] == 4)
    arms = batch["arms"]
    text(draw, (80, 52), "第4バッチ・同じ500課題の費用比較（USD換算）", make_font(font_path, 48))
    text(draw, (80, 128), "4方式とも採用データは500/500件で完全一致", make_font(font_path, 30), MUTED)
    draw.rounded_rectangle((80, 193, 1720, 270), radius=15, fill="#e9f5ef")
    reduction = Decimal(batch["auto_less_than_Luna_percent"])
    delta = Decimal(batch["auto_less_than_Luna_Credits"])
    text(draw, (112, 215), f"自動分担はLuna＋Sol比 {reduction:.2f}%減（{money(delta)}）",
         make_font(font_path, 32), GREEN)
    left, top, width, bottom = 430, 320, 1100, 838
    for tick in range(0, 17, 4):
        x = left + tick / 16 * width
        draw.line((x, top, x, bottom), fill="#e4eaf1", width=2)
        text(draw, (x, bottom + 20), f"${tick}", make_font(font_path, 25), MUTED, anchor="mt")
    labels = {"A": ["Sol単独"], "L": ["Luna＋Sol確認"], "G": ["Gemma＋Sol確認"],
              "AUTO": ["自動分担", "Gemma100件・Luna400件"]}
    colors = {"A": "#8794a8", "L": "#5c7db5", "G": "#ba8b46", "AUTO": "#2e8a68"}
    for index, arm in enumerate(("A", "L", "G", "AUTO")):
        y = 345 + index * 125
        for line_index, line in enumerate(labels[arm]):
            text(draw, (80, y + line_index * 39), line,
                 make_font(font_path, 30 if line_index == 0 else 22), INK if line_index == 0 else MUTED)
        amount = Decimal(arms[arm]["Credits"])
        right = left + float(usd(amount)) / 16 * width
        draw.rounded_rectangle((left, y, right, y + 58), radius=9, fill=colors[arm])
        suffix = " †" if arm == "A" else ""
        text(draw, (right + 18, y + 9), money(amount) + suffix, make_font(font_path, 29))
    text(draw, (left + width / 2, 909), "比較用の費用小計（米ドル / USD）", make_font(font_path, 28), MUTED, anchor="mm")
    text(draw, (80, 974), "作成・確認・修復・必要なSol引き取り込み。表示換算：1 Credit＝US$0.04。",
         make_font(font_path, 25), MUTED)
    text(draw, (80, 1020), "† Sol単独の1課題に未計測消費あり。実請求・電力費・会話全体の削減率は未測定。",
         make_font(font_path, 23), MUTED)
    text(draw, (80, 1065), "第4バッチ単独の参考図。実請求額ではない。累計3,000課題は図01を参照。",
         make_font(font_path, 22), MUTED)
    save_usd(image, ROOT / "図/10_第4バッチ詳細.png")


def mcp_flow(font_path):
    image = Image.new("RGB", (1800, 1740), "white")
    draw = ImageDraw.Draw(image)
    title_font = make_font(font_path, 37)
    small = make_font(font_path, 23)
    text(draw, (80, 30), "MCPがつなぐ依頼・分担・確認・保存", title_font)
    node(draw, (650, 100, 1200, 190), ["利用者がいつものチャットで依頼"], font_path, "#edf6f0", "#a4cbb8", 29)
    node(draw, (550, 255, 1300, 355), ["会話側で元依頼・資料・条件を整理"], font_path)
    node(draw, (650, 430, 1200, 550), ["MCP  route_task", "Luna lowが1回振り分け"], font_path)
    node(draw, (1320, 345, 1730, 490), ["同梱の版付き知識", "品質・確認修復込み費用"], font_path, "#fff6df", "#dcc28c", 26)
    node(draw, (100, 720, 540, 890), ["会話側で処理", "SOL_DIRECT"], font_path, "#eef0f5", "#b7c1d0", 31)
    node(draw, (650, 720, 1200, 890), ["start_luna_job", "Luna mediumで作成", "Cloud"], font_path, size=29)
    node(draw, (1300, 720, 1730, 890), ["start_job / start_code_job", "Gemma4 26B thinking", "PC内で作成"], font_path, "#edf6f0", "#a4cbb8", 27)
    node(draw, (740, 1000, 1610, 1090), ["get_jobで候補と同じ元条件を取得"], font_path)
    node(draw, (740, 1150, 1610, 1280), ["会話側が元資料と照合（この構成ではSol）", "使える原物は採用・実用上の誤りだけ差分修正"], font_path, size=29)
    node(draw, (100, 1150, 540, 1280), ["会話側で仕上げる", "必要な計算・修復・実行確認"], font_path, "#eef0f5", "#b7c1d0", 25)
    node(draw, (740, 1360, 1610, 1460), ["finalize_jobで確認済みの成果物を保存", "CSV / JSON / Markdown / コード案"], font_path, size=28)
    node(draw, (650, 1570, 1200, 1650), ["利用者へ成果物を返す"], font_path, "#edf6f0", "#a4cbb8", 30)
    arrow(draw, [(925, 190), (925, 255)])
    arrow(draw, [(925, 355), (925, 430)])
    arrow(draw, [(550, 305), (65, 305), (65, 805), (100, 805)])
    text(draw, (95, 438), "OFF・小仕事・確認が重い", small, MUTED)
    arrow(draw, [(1320, 420), (1230, 420), (1200, 470)], "#b99855", dashed=True)
    arrow(draw, [(925, 550), (925, 625), (320, 625), (320, 720)])
    text(draw, (365, 647), "SOL_DIRECT", small, MUTED)
    arrow(draw, [(925, 550), (925, 720)])
    text(draw, (695, 667), "LUNA_REVIEW", small, BLUE)
    arrow(draw, [(925, 550), (925, 625), (1515, 625), (1515, 720)])
    text(draw, (1220, 650), "GEMMA_DIRECT", make_font(font_path, 20), GREEN)
    text(draw, (1190, 683), "必要時はSOL_DESIGN_GEMMA", make_font(font_path, 20), GREEN)
    arrow(draw, [(925, 890), (925, 947), (1175, 947), (1175, 1000)])
    arrow(draw, [(1515, 890), (1515, 947), (1175, 947), (1175, 1000)])
    arrow(draw, [(1175, 1090), (1175, 1150)])
    arrow(draw, [(740, 1215), (540, 1215)], "#bf8751")
    text(draw, (565, 1175), "未解決・失敗", make_font(font_path, 21), "#9d652e")
    arrow(draw, [(320, 890), (320, 1150)])
    arrow(draw, [(1175, 1280), (1175, 1360)])
    text(draw, (1220, 1310), "ACCEPT／必要なPATCH", small, GREEN)
    arrow(draw, [(1175, 1460), (1175, 1515), (925, 1515), (925, 1570)])
    arrow(draw, [(320, 1280), (320, 1515), (925, 1515), (925, 1570)])
    text(draw, (80, 1690), "Orchestrator Local 0.8.0。候補の採用判断とコードの実行確認は、現在の会話モデルが担当。",
         make_font(font_path, 24), MUTED)
    image.save(ROOT / "図/02_MCPフロー.png")



def batch_six_chart(data, font_path):
    batch=data['batches'][-1]; arms=batch['arms']
    image=Image.new('RGB',(2000,1260),'white'); draw=ImageDraw.Draw(image)
    text(draw,(80,40),'第6バッチ・同じ500課題の品質と費用（USD換算）',make_font(font_path,48))
    text(draw,(80,123),'従来級200件＋難化300件。作成・確認・修復・Sol引取り込み。',make_font(font_path,29),MUTED)
    text(draw,(80,190),f"固定自動分担：Luna＋Sol比 {Decimal(batch['auto_less_than_Luna_percent']):.2f}%少ない既知小計。最終一致は498/500。",make_font(font_path,30),GREEN)
    left,width=420,1000
    for n in range(0,21,5):
        x=left+n/20*width;draw.line((x,280,x,835),fill='#e4eaf1',width=2)
        text(draw,(x,855),f'${n}',make_font(font_path,23),MUTED,anchor='mt')
    labels={'A':'Sol単独','L':'Luna＋Sol確認','G':'Gemma＋Sol確認','AUTO':'固定自動分担'}
    colors={'A':'#8794a8','L':'#5c7db5','G':'#ba8b46','AUTO':'#2e8a68'}
    for i,a in enumerate(('A','L','G','AUTO')):
        y=305+i*132;v=arms[a];amount=Decimal(v['Credits']);end=left+float(usd(amount))/20*width
        text(draw,(80,y+10),labels[a],make_font(font_path,31))
        draw.rounded_rectangle((left,y,end,y+65),radius=9,fill=colors[a])
        text(draw,(end+18,y+13),money(amount) + (' †' if v['uncertain_usage_tasks'] else ''),make_font(font_path,29))
        text(draw,(1610,y+1),f"一致 {v['exact_adopted']}/500",make_font(font_path,29))
        text(draw,(1610,y+42),f"不一致 {v['wrong_adopted_data']}件",make_font(font_path,24),MUTED)
    text(draw,(left+width/2,920),'比較用の費用小計（米ドル / USD）',make_font(font_path,28),MUTED,anchor='mm')
    text(draw,(80,970),'Gemma：初稿427 → Sol確認後478 → 引取り22件を含め最終500。',make_font(font_path,29))
    text(draw,(80,1020),'Luna：初稿195 → Sol確認後456 → 引取り41件を含め最終497。',make_font(font_path,29))
    text(draw,(80,1070),'自動にも依存波の実施順の誤りが2件残った。安さだけで品質維持の成功とは扱わない。',make_font(font_path,26),'#96531d')
    text(draw,(80,1120),'Gの1課題に未計測消費あり。実請求・電力は未測定。全文章の独立監査は行っていない。',make_font(font_path,24),MUTED)
    text(draw,(80,1165),'元資料からのLuna分類を測ったバッチではなく、2型をGemmaへ送る固定ルールの比較。',make_font(font_path,24),MUTED)
    text(draw,(80,1210),'表示換算：1 Credit＝US$0.04。実請求額ではなく、記録された使用量の比較用小計。',make_font(font_path,24),MUTED)
    save_usd(image, ROOT/'図/13_第6バッチ詳細.png')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/meiryo.ttc"))
    args = parser.parse_args()
    if not args.font.is_file():
        parser.error("日本語フォントを --font で指定してください")
    data = json.loads((ROOT / "集計データ.json").read_text(encoding="utf8"))
    assert data["included_completed_batches"] == [1, 2, 3, 4, 5, 6]
    total = aggregate_batches(data)
    (ROOT / '累計3000課題.json').write_text(json.dumps(total, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    cost_chart(total, args.font)
    for count, filename in [(2000, '11_累計2000課題_旧集計.png'), (2500, '12_累計2500課題_旧集計.png')]:
        snapshot = json.loads((ROOT / f'累計{count}課題.json').read_text(encoding='utf8'))
        cost_chart(snapshot, args.font, filename)
    batch_cost_chart(data, args.font)
    batch_six_chart(data, args.font)
    mcp_flow(args.font)
    from 過去の図を生成 import historical_charts
    historical_charts(args.font)
    print("Generated USD cost comparisons, historical panels and MCP flow PNGs")


if __name__ == "__main__":
    main()
