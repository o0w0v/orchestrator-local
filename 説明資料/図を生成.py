"""Regenerate the explanation PNGs from the public data using Pillow."""
import argparse
from decimal import Decimal
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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


def cost_chart(data, font_path):
    image = Image.new("RGB", (1800, 1120), "white")
    draw = ImageDraw.Draw(image)
    batch = data["batches"][-1]
    arms = batch["arms"]
    text(draw, (80, 52), "第4バッチ・同じ500課題のクレジット比較", make_font(font_path, 48))
    text(draw, (80, 128), "4方式とも採用データは500/500件で完全一致", make_font(font_path, 30), MUTED)
    draw.rounded_rectangle((80, 193, 1720, 270), radius=15, fill="#e9f5ef")
    reduction = Decimal(batch["auto_less_than_Luna_percent"])
    delta = Decimal(batch["auto_less_than_Luna_Credits"])
    text(draw, (112, 215), f"自動分担はLuna＋Sol比 {reduction:.2f}%減（{delta:.3f} Credits相当）",
         make_font(font_path, 32), GREEN)
    left, top, width, bottom = 430, 320, 1100, 838
    for tick in range(0, 401, 100):
        x = left + tick / 400 * width
        draw.line((x, top, x, bottom), fill="#e4eaf1", width=2)
        text(draw, (x, bottom + 20), str(tick), make_font(font_path, 25), MUTED, anchor="mt")
    labels = {"A": ["Sol単独"], "L": ["Luna＋Sol確認"], "G": ["Gemma＋Sol確認"],
              "AUTO": ["自動分担", "Gemma100件・Luna400件"]}
    colors = {"A": "#8794a8", "L": "#5c7db5", "G": "#ba8b46", "AUTO": "#2e8a68"}
    for index, arm in enumerate(("A", "L", "G", "AUTO")):
        y = 345 + index * 125
        for line_index, line in enumerate(labels[arm]):
            text(draw, (80, y + line_index * 39), line,
                 make_font(font_path, 30 if line_index == 0 else 22), INK if line_index == 0 else MUTED)
        amount = Decimal(arms[arm]["Credits"])
        right = left + float(amount) / 400 * width
        draw.rounded_rectangle((left, y, right, y + 58), radius=9, fill=colors[arm])
        suffix = " †" if arm == "A" else ""
        text(draw, (right + 18, y + 9), f"{amount:.3f}" + suffix, make_font(font_path, 29))
    text(draw, (left + width / 2, 909), "報告使用量のCredits換算小計", make_font(font_path, 28), MUTED, anchor="mm")
    text(draw, (80, 974), "作成・確認・修復・必要なSol引き取り込み。固定Standardレートで換算。",
         make_font(font_path, 25), MUTED)
    text(draw, (80, 1020), "† Sol単独の1課題に未計測消費あり。実請求・電力費・会話全体の削減率は未測定。",
         make_font(font_path, 23), MUTED)
    text(draw, (80, 1065), "2026-11-30時点の完了済み結果。実行中の第5バッチは含まない。",
         make_font(font_path, 22), MUTED)
    image.save(ROOT / "図/01_クレジット比較.png")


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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--font", type=Path, default=Path("C:/Windows/Fonts/meiryo.ttc"))
    args = parser.parse_args()
    if not args.font.is_file():
        parser.error("日本語フォントを --font で指定してください")
    data = json.loads((ROOT / "集計データ.json").read_text(encoding="utf8"))
    assert data["included_completed_batches"] == [1, 2, 3, 4]
    assert all(value["exact_adopted"] == 500 for value in data["batches"][-1]["arms"].values())
    cost_chart(data, args.font)
    mcp_flow(args.font)
    from 過去の図を生成 import historical_charts
    historical_charts(args.font)
    print("Generated credit comparisons, historical panels and MCP flow PNGs")


if __name__ == "__main__":
    main()
