# -*- coding: utf-8 -*-
r"""
第 10 步：用 Mia 情感结果重新统计“与人物共现的对话情感”。

输入：
    数据结果\人物提及_明细_v1.csv
    数据结果\小说_对白情感_Mia_v1.csv
    数据结果\动画_字幕情感_Mia_v1.csv
    数据结果\人物别名词典_v1.csv
    数据结果\人物提及_小说_前20_v1.csv
    数据结果\人物提及_动画_前20_v1.csv
输出：
    数据结果\人物情感_Mia_小说_v1.csv
    数据结果\人物情感_Mia_动画_v1.csv
    数据结果\人物情感_Mia_对比_v1.csv
    数据结果\人物情感_Mia_小说_前20_v1.csv
    数据结果\人物情感_Mia_动画_前20_v1.csv
    数据结果\情感汇总_Mia_人物提及级_v1.csv
    数据结果\人物情感_Mia_统计说明_v1.txt

说明：
    人物提及本身沿用第 1-2 步的结果，不重新判断谁在说话。
    情感标签换成 Mia 的预测结果。
"""

import csv
from collections import Counter
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"

MENTION_DETAIL = DATA_DIR / "人物提及_明细_v1.csv"
NOVEL_SENTIMENT = DATA_DIR / "小说_对白情感_Mia_v1.csv"
ANIME_SENTIMENT = DATA_DIR / "动画_字幕情感_Mia_v1.csv"
DICT_CSV = DATA_DIR / "人物别名词典_v1.csv"
NOVEL_MENTION_TOP = DATA_DIR / "人物提及_小说_前20_v1.csv"
ANIME_MENTION_TOP = DATA_DIR / "人物提及_动画_前20_v1.csv"

OUT_NOVEL = DATA_DIR / "人物情感_Mia_小说_v1.csv"
OUT_ANIME = DATA_DIR / "人物情感_Mia_动画_v1.csv"
OUT_COMPARE = DATA_DIR / "人物情感_Mia_对比_v1.csv"
OUT_NOVEL_TOP = DATA_DIR / "人物情感_Mia_小说_前20_v1.csv"
OUT_ANIME_TOP = DATA_DIR / "人物情感_Mia_动画_前20_v1.csv"
OUT_MENTION_DISTRIBUTION = DATA_DIR / "情感汇总_Mia_人物提及级_v1.csv"
OUT_REPORT = DATA_DIR / "人物情感_Mia_统计说明_v1.txt"

LABELS = ["正面", "中性", "负面"]


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def load_sentiment_lookup(path, id_field):
    rows = read_csv(path)
    return {row[id_field]: row for row in rows}, rows


def make_person_table(stats):
    rows = []
    for name, record in stats.items():
        count = record["提及"]
        rows.append({
            "人物": name,
            "情感关联提及次数": count,
            "相关对话单元数": len(record["对话单元"]),
            "正面次数": record["正面"],
            "中性次数": record["中性"],
            "负面次数": record["负面"],
            "正面占比": round(record["正面"] / count * 100, 2) if count else 0,
            "中性占比": round(record["中性"] / count * 100, 2) if count else 0,
            "负面占比": round(record["负面"] / count * 100, 2) if count else 0,
            "平均极性分": round(record["极性合计"] / count, 4) if count else 0,
            "平均置信度": round(record["置信度合计"] / count, 4) if count else 0,
            "低置信度提及次数": record["低置信度"],
        })
    rows.sort(key=lambda row: (-row["情感关联提及次数"], row["人物"]))
    return rows


def main():
    required = [
        MENTION_DETAIL, NOVEL_SENTIMENT, ANIME_SENTIMENT, DICT_CSV,
        NOVEL_MENTION_TOP, ANIME_MENTION_TOP,
    ]
    for path in required:
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")

    dictionary = read_csv(DICT_CSV)
    canonical_order = []
    for row in dictionary:
        if row["规范名"] not in canonical_order:
            canonical_order.append(row["规范名"])

    details = read_csv(MENTION_DETAIL)
    novel_lookup, novel_rows = load_sentiment_lookup(
        NOVEL_SENTIMENT, "对白编号"
    )
    anime_lookup, anime_rows = load_sentiment_lookup(
        ANIME_SENTIMENT, "字幕编号"
    )
    lookups = {"小说": novel_lookup, "动画": anime_lookup}

    stats = {
        source: {
            name: {
                "提及": 0,
                "正面": 0,
                "中性": 0,
                "负面": 0,
                "极性合计": 0.0,
                "置信度合计": 0.0,
                "低置信度": 0,
                "对话单元": set(),
            }
            for name in canonical_order
        }
        for source in ("小说", "动画")
    }

    missing = []
    for row in details:
        source = row["来源"]
        unit_id = row["单位编号"]
        canonical = row["规范名"]
        sentiment = lookups[source].get(unit_id)
        if sentiment is None:
            missing.append((source, unit_id, canonical))
            continue
        record = stats[source][canonical]
        record["提及"] += 1
        record[sentiment["情感标签"]] += 1
        record["极性合计"] += float(sentiment["极性分"])
        record["置信度合计"] += float(sentiment["置信度"])
        if sentiment.get("是否低置信度") == "是":
            record["低置信度"] += 1
        record["对话单元"].add(unit_id)
    if missing:
        raise ValueError(f"有 {len(missing)} 条人物提及找不到情感结果：{missing[:5]}")

    novel_table = make_person_table(stats["小说"])
    anime_table = make_person_table(stats["动画"])

    person_fields = [
        "人物", "情感关联提及次数", "相关对话单元数",
        "正面次数", "中性次数", "负面次数",
        "正面占比", "中性占比", "负面占比",
        "平均极性分", "平均置信度", "低置信度提及次数",
    ]
    write_csv(OUT_NOVEL, person_fields, novel_table)
    write_csv(OUT_ANIME, person_fields, anime_table)

    novel_by_name = {row["人物"]: row for row in novel_table}
    anime_by_name = {row["人物"]: row for row in anime_table}
    comparison = []
    for name in canonical_order:
        nrow = novel_by_name[name]
        arow = anime_by_name[name]
        comparison.append({
            "人物": name,
            "小说提及": nrow["情感关联提及次数"],
            "动画提及": arow["情感关联提及次数"],
            "总提及": nrow["情感关联提及次数"] + arow["情感关联提及次数"],
            "小说正面占比": nrow["正面占比"],
            "动画正面占比": arow["正面占比"],
            "小说中性占比": nrow["中性占比"],
            "动画中性占比": arow["中性占比"],
            "小说负面占比": nrow["负面占比"],
            "动画负面占比": arow["负面占比"],
            "小说平均极性分": nrow["平均极性分"],
            "动画平均极性分": arow["平均极性分"],
            "正面占比变化": round(float(arow["正面占比"]) - float(nrow["正面占比"]), 2),
            "负面占比变化": round(float(arow["负面占比"]) - float(nrow["负面占比"]), 2),
            "极性变化": round(float(arow["平均极性分"]) - float(nrow["平均极性分"]), 4),
        })
    comparison.sort(key=lambda row: (-row["总提及"], row["人物"]))
    compare_fields = [
        "人物", "小说提及", "动画提及", "总提及",
        "小说正面占比", "动画正面占比", "小说中性占比", "动画中性占比",
        "小说负面占比", "动画负面占比", "小说平均极性分", "动画平均极性分",
        "正面占比变化", "负面占比变化", "极性变化",
    ]
    write_csv(OUT_COMPARE, compare_fields, comparison)

    novel_top_names = [row["人物"] for row in read_csv(NOVEL_MENTION_TOP)]
    anime_top_names = [row["人物"] for row in read_csv(ANIME_MENTION_TOP)]
    novel_top_rows = []
    anime_top_rows = []
    for rank, name in enumerate(novel_top_names, start=1):
        row = dict(novel_by_name[name])
        row["原提及排名"] = rank
        novel_top_rows.append(row)
    for rank, name in enumerate(anime_top_names, start=1):
        row = dict(anime_by_name[name])
        row["原提及排名"] = rank
        anime_top_rows.append(row)
    top_fields = ["原提及排名"] + person_fields
    write_csv(
        OUT_NOVEL_TOP,
        top_fields,
        [{field: row.get(field, "") for field in top_fields} for row in novel_top_rows],
    )
    write_csv(
        OUT_ANIME_TOP,
        top_fields,
        [{field: row.get(field, "") for field in top_fields} for row in anime_top_rows],
    )

    mention_distribution = []
    for source, rows in (("小说", novel_table), ("动画", anime_table)):
        total = sum(row["情感关联提及次数"] for row in rows)
        counts = {
            label: sum(
                row["正面次数"] if label == "正面" else
                row["中性次数"] if label == "中性" else
                row["负面次数"]
                for row in rows
            )
            for label in LABELS
        }
        for label in LABELS:
            mention_distribution.append({
                "来源": source,
                "汇总层级": "人物提及",
                "情感标签": label,
                "数量": counts[label],
                "占比": round(counts[label] / total * 100, 2) if total else 0,
            })
    write_csv(
        OUT_MENTION_DISTRIBUTION,
        ["来源", "汇总层级", "情感标签", "数量", "占比"],
        mention_distribution,
    )

    report = [
        "人物情感关联统计说明（Mia 版，v1）",
        "",
        "模型：leafiy/mia-decider-2b",
        f"人物提及明细条数：{len(details)}",
        f"小说情感单位：{len(novel_rows)}",
        f"动画情感单位：{len(anime_rows)}",
        "",
        "含义：",
        "1. 一个人物提及继承所在对话单位的情感标签；",
        "2. 一个单位里出现多个人物时，它们共享同一个情感标签；",
        "3. “人物情感”表示与该人物共现的对话情感，不代表人物自己的情绪。",
        "",
        "匹配核对：",
        f"- 小说人物提及总数：{sum(row['情感关联提及次数'] for row in novel_table)}",
        f"- 动画人物提及总数：{sum(row['情感关联提及次数'] for row in anime_table)}",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_NOVEL}")
    print(f"已写入：{OUT_ANIME}")
    print(f"已写入：{OUT_COMPARE}")
    print(f"已写入：{OUT_NOVEL_TOP}")
    print(f"已写入：{OUT_ANIME_TOP}")
    print(f"已写入：{OUT_MENTION_DISTRIBUTION}")
    print(f"已写入：{OUT_REPORT}")


if __name__ == "__main__":
    main()
