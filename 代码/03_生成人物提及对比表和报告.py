# -*- coding: utf-8 -*-
r"""
第 3 步：把小说、动画两套人物提及统计整理成一个便于对比的 Excel，
并输出三条指定结论。

输入：
    数据结果\人物提及_小说_全部_v1.csv
    数据结果\人物提及_动画_全部_v1.csv
    数据结果\人物提及_小说_前20_v1.csv
    数据结果\人物提及_动画_前20_v1.csv
    数据结果\人物提及_对比_全部_v1.csv
    数据结果\人物提及_对比_前20并集_v1.csv
    数据结果\人物提及_按别名命中_v1.csv
    数据结果\人物别名词典_v1.csv
输出：
    数据结果\人物提及_对比_v1.xlsx
    数据结果\人物提及_分析报告_v1.txt

重点结论：
    一、改编是否更集中于韩立；
    二、哪些配角被弱化、哪些人物被强化；
    五、人物关注是否发生转移（前20名单与排名变化）。
"""

import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"

NOVEL_ALL = DATA_DIR / "人物提及_小说_全部_v1.csv"
ANIME_ALL = DATA_DIR / "人物提及_动画_全部_v1.csv"
NOVEL_TOP = DATA_DIR / "人物提及_小说_前20_v1.csv"
ANIME_TOP = DATA_DIR / "人物提及_动画_前20_v1.csv"
COMPARE_ALL = DATA_DIR / "人物提及_对比_全部_v1.csv"
COMPARE_TOP = DATA_DIR / "人物提及_对比_前20并集_v1.csv"
ALIAS_HITS = DATA_DIR / "人物提及_按别名命中_v1.csv"
DICT_CSV = DATA_DIR / "人物别名词典_v1.csv"
NOVEL_DIALOGUE = DATA_DIR / "小说_对话文本_v1.csv"
ANIME_DIALOGUE = DATA_DIR / "动画_对话文本_v1.csv"

OUT_XLSX = DATA_DIR / "人物提及_对比_v1.xlsx"
OUT_REPORT = DATA_DIR / "人物提及_分析报告_v1.txt"

REFERENCE_URL = "https://fanrenwiki.com/characters/"


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def add_table_sheet(workbook, title, rows, fields=None):
    """把一张表写进 Excel，并设置表头、筛选和粗略列宽。"""
    sheet = workbook.create_sheet(title=title)
    if not rows:
        sheet["A1"] = "暂无数据"
        return sheet
    if fields is None:
        fields = list(rows[0].keys())

    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    for column_index, field in enumerate(fields, start=1):
        cell = sheet.cell(row=1, column=column_index, value=field)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row_index, row in enumerate(rows, start=2):
        for column_index, field in enumerate(fields, start=1):
            sheet.cell(
                row=row_index,
                column=column_index,
                value=row.get(field, ""),
            )

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for column_index, field in enumerate(fields, start=1):
        max_length = len(str(field))
        for row in rows:
            max_length = max(max_length, len(str(row.get(field, ""))))
        width = min(max_length * 1.25 + 2, 45)
        sheet.column_dimensions[get_column_letter(column_index)].width = width
    return sheet


def add_text_sheet(workbook, title, lines, width=110):
    """把报告文字逐行写入 Excel。"""
    sheet = workbook.create_sheet(title=title)
    for row_index, line in enumerate(lines, start=1):
        sheet.cell(row=row_index, column=1, value=line)
    sheet.column_dimensions["A"].width = width
    sheet.sheet_view.showGridLines = False
    return sheet


def top20_share(counts, total, top_n):
    ordered = sorted(counts.values(), reverse=True)
    return sum(ordered[:top_n]) / total * 100 if total else 0


def main():
    required = [
        NOVEL_ALL, ANIME_ALL, NOVEL_TOP, ANIME_TOP, COMPARE_ALL,
        COMPARE_TOP, ALIAS_HITS, DICT_CSV, NOVEL_DIALOGUE, ANIME_DIALOGUE,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")

    novel_all = read_csv(NOVEL_ALL)
    anime_all = read_csv(ANIME_ALL)
    novel_top = read_csv(NOVEL_TOP)
    anime_top = read_csv(ANIME_TOP)
    compare_all = read_csv(COMPARE_ALL)
    compare_top = read_csv(COMPARE_TOP)
    alias_hits = read_csv(ALIAS_HITS)
    dictionary = read_csv(DICT_CSV)
    novel_dialogue = read_csv(NOVEL_DIALOGUE)
    anime_dialogue = read_csv(ANIME_DIALOGUE)

    novel_total = sum(int(row["提及次数"]) for row in novel_all)
    anime_total = sum(int(row["提及次数"]) for row in anime_all)
    novel_chars = sum(int(row["纯文字字符数"]) for row in novel_dialogue)
    anime_chars = sum(int(row["纯文字字符数"]) for row in anime_dialogue)
    novel_counts = {row["人物"]: int(row["提及次数"]) for row in novel_all}
    anime_counts = {row["人物"]: int(row["提及次数"]) for row in anime_all}

    # 结论一：韩立中心度与整体头部集中度。
    hanli = next(row for row in compare_all if row["人物"] == "韩立")
    hanli_novel_count = int(hanli["小说次数"])
    hanli_anime_count = int(hanli["动画次数"])
    hanli_novel_share = float(hanli["小说占比"])
    hanli_anime_share = float(hanli["动画占比"])
    hanli_rate_change = float(hanli["每万字变化"])
    hanli_rank_change = int(hanli["排名变化"])
    novel_top5_share = top20_share(novel_counts, novel_total, 5)
    anime_top5_share = top20_share(anime_counts, anime_total, 5)
    novel_top10_share = top20_share(novel_counts, novel_total, 10)
    anime_top10_share = top20_share(anime_counts, anime_total, 10)

    # 结论二：只看至少出现过 3 次的人物，减少低频词噪声。
    eligible = [
        row for row in compare_all
        if row["人物"] != "韩立"
        and max(int(row["小说次数"]), int(row["动画次数"])) >= 3
    ]
    gains = sorted(
        eligible,
        key=lambda row: (-float(row["每万字变化"]), row["人物"]),
    )[:10]
    losses = sorted(
        eligible,
        key=lambda row: (float(row["每万字变化"]), row["人物"]),
    )[:10]

    # 结论五：前 20 名单和排名变化。
    novel_top_names = {row["人物"] for row in novel_top}
    anime_top_names = {row["人物"] for row in anime_top}
    shared_top = novel_top_names & anime_top_names
    only_novel_top = novel_top_names - anime_top_names
    only_anime_top = anime_top_names - novel_top_names
    overlap_rate = len(shared_top) / 20 * 100
    jaccard = (
        len(shared_top) / len(novel_top_names | anime_top_names) * 100
        if novel_top_names | anime_top_names else 0
    )
    shared_with_ranks = [
        row for row in compare_all
        if row["人物"] in shared_top
        and str(row["小说排名"]).isdigit()
        and str(row["动画排名"]).isdigit()
    ]
    shared_with_ranks.sort(
        key=lambda row: (
            -abs(int(row["排名变化"])),
            row["人物"],
        )
    )
    top20_boundary_tie = [
        row for row in novel_all
        if row["是否进入前20"] == "否"
        and row["提及次数"] == novel_top[-1]["提及次数"]
    ]

    # 写报告
    report_lines = [
        "《凡人修仙传》小说—动画对话人物提及对比报告（v1）",
        "",
        "一、数据与口径",
        "1. 小说统计双引号内对话；动画统计 SRT 对白字幕；",
        "2. 人名按规范名合并，别名计入对应人物；",
        "3. 数据同时给出原始次数、每万字频率、人物提及占比和排名；",
        "4. 每万字频率使用“纯文字字符数”作为分母；",
        "5. 动画没有说话人字段，不判断谁在说话。",
        f"人物别名词典参考人物资料并人工补充：{REFERENCE_URL}",
        "",
        "二、总体数据",
        f"- 小说对话纯文字字数：{novel_chars}",
        f"- 动画对话纯文字字数：{anime_chars}",
        f"- 小说人物提及总数：{novel_total}",
        f"- 动画人物提及总数：{anime_total}",
        f"- 小说前5名人物累计占比：{novel_top5_share:.2f}%",
        f"- 动画前5名人物累计占比：{anime_top5_share:.2f}%",
        f"- 小说前10名人物累计占比：{novel_top10_share:.2f}%",
        f"- 动画前10名人物累计占比：{anime_top10_share:.2f}%",
        "",
        "结论一：改编是否更集中于韩立",
        f"- 韩立提及次数：小说 {hanli_novel_count} 次，动画 {hanli_anime_count} 次；",
        f"- 韩立人物提及占比：小说 {hanli_novel_share:.2f}%，动画 {hanli_anime_share:.2f}%；",
        f"- 韩立每万字频率变化：{hanli_rate_change:+.2f}（每万字）；",
        f"- 韩立排名变化：小说第 {hanli['小说排名']} 名，动画第 {hanli['动画排名']} 名，"
        f"排名变化 {hanli_rank_change:+d}；",
    ]

    share_diff = hanli_anime_share - hanli_novel_share
    if abs(share_diff) < 1:
        report_lines.append(
            f"- 解读：韩立的提及占比变化仅 {share_diff:+.2f} 个百分点，"
            "基本持平；动画的每万字提及频率变化应结合对话体量理解。"
        )
    elif share_diff > 0:
        report_lines.append(
            f"- 解读：韩立的提及占比上升 {share_diff:+.2f} 个百分点，"
            "说明动画对话注意力有向韩立集中的倾向。"
        )
    else:
        report_lines.append(
            f"- 解读：韩立的提及占比下降 {share_diff:+.2f} 个百分点，"
            "说明动画对话注意力相对分散。"
        )

    report_lines += [
        "",
        "结论二：哪些配角被弱化、哪些人物被强化",
        "（以下按每万字提及频率变化排序；为避免低频噪声，只列出现至少3次的人物）",
        "强化/新增：",
    ]
    for row in gains:
        report_lines.append(
            f"- {row['人物']}：小说 {row['小说次数']} 次，动画 {row['动画次数']} 次；"
            f"每万字 {row['小说每万字']} → {row['动画每万字']}，"
            f"变化 {float(row['每万字变化']):+.2f}；{row['变化类型']}"
        )
    report_lines.append("弱化/未出现：")
    for row in losses:
        report_lines.append(
            f"- {row['人物']}：小说 {row['小说次数']} 次，动画 {row['动画次数']} 次；"
            f"每万字 {row['小说每万字']} → {row['动画每万字']}，"
            f"变化 {float(row['每万字变化']):+.2f}；{row['变化类型']}"
        )

    report_lines += [
        "",
        "结论五：人物关注是否发生转移",
        f"- 前20名重合：{len(shared_top)} / 20（{overlap_rate:.1f}%）；",
        f"- 前20名单 Jaccard 相似度：{jaccard:.1f}%；",
        f"- 小说前20独有：{'、'.join(sorted(only_novel_top)) or '无'}；",
        f"- 动画前20独有：{'、'.join(sorted(only_anime_top)) or '无'}；",
        "- 共同人物中排名变化较大的：",
    ]
    for row in shared_with_ranks[:10]:
        report_lines.append(
            f"  {row['人物']}：小说第 {row['小说排名']} 名 → 动画第 {row['动画排名']} 名"
        )
    if top20_boundary_tie:
        names = "、".join(row["人物"] for row in top20_boundary_tie)
        report_lines.append(
            f"- 提示：小说前20第20名存在同频人物：{names}；"
            "本表按规范名排序截取，需在正文中说明并列情况。"
        )

    report_lines += [
        "",
        "限制说明",
        "1. 这是对话文本中的“提及”，不是发言次数，也不判断说话人；",
        "2. 动画没有说话人字段，也不能据此判断说话方向；",
        "3. 提及次数受对话篇幅影响，跨文本比较时应优先看每万字频率和占比；",
        "4. 别名词表由人工整理，仍可能有未覆盖的称呼或同名歧义。",
    ]
    OUT_REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    # 写 Excel：把分开的源表、对比表、前20表和别名表放在同一个工作簿。
    workbook = Workbook()
    workbook.remove(workbook.active)
    add_text_sheet(workbook, "说明", report_lines[:20], width=120)
    add_text_sheet(workbook, "结论一二五", report_lines[20:], width=120)
    add_table_sheet(workbook, "小说_前20", novel_top)
    add_table_sheet(workbook, "动画_前20", anime_top)
    add_table_sheet(workbook, "对比_前20并集", compare_top)
    add_table_sheet(workbook, "对比_全部", compare_all)
    add_table_sheet(workbook, "小说_全部", novel_all)
    add_table_sheet(workbook, "动画_全部", anime_all)
    add_table_sheet(workbook, "别名_命中", alias_hits)
    add_table_sheet(workbook, "人物别名词典", dictionary)
    workbook.save(OUT_XLSX)

    print(f"已写入：{OUT_XLSX}")
    print(f"已写入：{OUT_REPORT}")
    print(
        f"前20重合：{len(shared_top)}/20；"
        f"小说前20独有 {len(only_novel_top)} 人；"
        f"动画前20独有 {len(only_anime_top)} 人"
    )


if __name__ == "__main__":
    main()
