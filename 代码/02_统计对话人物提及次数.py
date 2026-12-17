# -*- coding: utf-8 -*-
r"""
第 2 步：统计小说对话和动画对白中的人物提及次数。

输入：
    数据结果\小说_对话文本_v1.csv
    数据结果\动画_对话文本_v1.csv
    数据结果\人物别名词典_v1.csv
输出：
    数据结果\人物提及_小说_全部_v1.csv
    数据结果\人物提及_动画_全部_v1.csv
    数据结果\人物提及_小说_前20_v1.csv
    数据结果\人物提及_动画_前20_v1.csv
    数据结果\人物提及_对比_全部_v1.csv
    数据结果\人物提及_对比_前20并集_v1.csv
    数据结果\人物提及_按别名命中_v1.csv
    数据结果\人物提及_明细_v1.csv
    数据结果\人物提及_统计说明_v1.txt

口径：
    1. 小说、动画分别统计，不合并；
    2. 别名称呼计入对应规范名；
    3. 先统计词典中的全部人物，最后分别取前 20；
    4. 同频时按规范名的 Unicode 顺序决定先后；
    5. 每万字频率的分母使用抽取阶段的“纯文字字符数”。
"""

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "数据结果"

NOVEL_CSV = DATA_DIR / "小说_对话文本_v1.csv"
ANIME_CSV = DATA_DIR / "动画_对话文本_v1.csv"
DICT_CSV = DATA_DIR / "人物别名词典_v1.csv"

OUT_NOVEL_ALL = DATA_DIR / "人物提及_小说_全部_v1.csv"
OUT_ANIME_ALL = DATA_DIR / "人物提及_动画_全部_v1.csv"
OUT_NOVEL_TOP = DATA_DIR / "人物提及_小说_前20_v1.csv"
OUT_ANIME_TOP = DATA_DIR / "人物提及_动画_前20_v1.csv"
OUT_COMPARE_ALL = DATA_DIR / "人物提及_对比_全部_v1.csv"
OUT_COMPARE_TOP = DATA_DIR / "人物提及_对比_前20并集_v1.csv"
OUT_ALIAS = DATA_DIR / "人物提及_按别名命中_v1.csv"
OUT_DETAIL = DATA_DIR / "人物提及_明细_v1.csv"
OUT_REPORT = DATA_DIR / "人物提及_统计说明_v1.txt"

NON_TEXT_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9]")


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def normalize(text):
    """匹配用规范文本：去掉标点、空白，只保留中文、字母和数字。"""
    return NON_TEXT_RE.sub("", text)


def load_name_dictionary():
    """
    读取别名词典，返回：
        规范名顺序列表、别名到规范名的映射。
    """
    rows = read_csv(DICT_CSV)
    canonical_order = []
    alias_to_canon = {}
    for row in rows:
        canonical = row["规范名"].strip()
        alias = row["别名"].strip()
        if not canonical or not alias:
            continue
        if canonical not in canonical_order:
            canonical_order.append(canonical)
        if alias in alias_to_canon and alias_to_canon[alias] != canonical:
            raise ValueError(
                f"别名冲突：{alias} 同时属于 "
                f"{alias_to_canon[alias]} 和 {canonical}"
            )
        alias_to_canon[alias] = canonical

    # 保证每个规范名自身一定可以被匹配到。
    for canonical in canonical_order:
        alias_to_canon.setdefault(canonical, canonical)
    return canonical_order, alias_to_canon


def build_pattern(alias_to_canon):
    """最长别名优先，避免“韩道友”被“韩某”或短形式拆开计数。"""
    aliases = sorted(alias_to_canon, key=lambda item: (-len(item), item))
    return re.compile("|".join(re.escape(alias) for alias in aliases))


def count_mentions(rows, source, pattern, alias_to_canon, canonical_order):
    """
    对一张对话表逐行匹配人物，返回：
        counts: 规范名 -> 次数
        alias_counts: (规范名, 命中别名) -> 次数
        detail_rows: 逐次命中的明细
    """
    counts = Counter({name: 0 for name in canonical_order})
    alias_counts = Counter()
    detail_rows = []

    id_field = "对白编号" if source == "小说" else "字幕编号"
    location_field = "章节号" if source == "小说" else "集数"
    text_field = "对白文本" if source == "小说" else "字幕文本"

    for row in rows:
        text = normalize(row[text_field])
        for match in pattern.finditer(text):
            alias = match.group(0)
            canonical = alias_to_canon[alias]
            counts[canonical] += 1
            alias_counts[(canonical, alias)] += 1
            detail_rows.append({
                "来源": source,
                "单位编号": row[id_field],
                "章节或集数": row[location_field],
                "规范名": canonical,
                "命中别名": alias,
                "出现位置": match.start(),
                "对话文本": row[text_field],
            })
    return counts, alias_counts, detail_rows


def positive_ranking(counts):
    """
    返回排名和边界信息。
    同频时按规范名排序，保证结果稳定；同时记录第 20 名同频情况。
    """
    positive = [
        (name, count) for name, count in counts.items() if count > 0
    ]
    ordered = sorted(positive, key=lambda item: (-item[1], item[0]))
    rank_map = {name: index for index, (name, _) in enumerate(ordered, start=1)}
    top20 = ordered[:20]
    top20_names = {name for name, _ in top20}

    if top20:
        cutoff_count = top20[-1][1]
        outside_same = [
            name for name, count in ordered[20:]
            if count == cutoff_count
        ]
    else:
        cutoff_count = 0
        outside_same = []

    boundary_ties = {name: 0 for name, _ in top20}
    if outside_same:
        boundary_ties[top20[-1][0]] = len(outside_same)

    return ordered, rank_map, top20_names, cutoff_count, boundary_ties, outside_same


def make_all_table(
    source, counts, alias_counts, canonical_order, total_chars, total_mentions
):
    ordered, rank_map, top20_names, cutoff, boundary_ties, outside_same = (
        positive_ranking(counts)
    )
    rows = []
    for name in canonical_order:
        count = counts.get(name, 0)
        rows.append({
            "排名": rank_map.get(name, ""),
            "人物": name,
            "提及次数": count,
            "每万字提及次数": round(count / total_chars * 10000, 2) if total_chars else 0,
            "占全部人物提及比例": round(count / total_mentions * 100, 4) if total_mentions else 0,
            "是否进入前20": "是" if name in top20_names else "否",
            "是否出现": "是" if count > 0 else "否",
        })
    rows.sort(key=lambda row: (
        0 if row["是否出现"] == "是" else 1,
        -int(row["提及次数"]),
        row["人物"],
    ))

    top_rows = []
    for index, (name, count) in enumerate(ordered[:20], start=1):
        top_rows.append({
            "排名": index,
            "人物": name,
            "提及次数": count,
            "每万字提及次数": round(count / total_chars * 10000, 2) if total_chars else 0,
            "占全部人物提及比例": round(count / total_mentions * 100, 4) if total_mentions else 0,
            "榜外同频人数": boundary_ties.get(name, 0),
        })
    return rows, top_rows, pinfo(
        source, cutoff, outside_same, len(ordered), total_mentions, total_chars
    )


def pinfo(source, cutoff, outside_same, positive_count, total_mentions, total_chars):
    """生成汇总信息，供后面的报告使用。"""
    return {
        "来源": source,
        "出现人物数": positive_count,
        "人物提及总数": total_mentions,
        "对话纯文字字数": total_chars,
        "第20名提及次数": cutoff,
        "第20名榜外同频": outside_same,
    }


def main():
    for path in (NOVEL_CSV, ANIME_CSV, DICT_CSV):
        if not path.exists():
            raise FileNotFoundError(f"找不到输入文件：{path}")
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    canonical_order, alias_to_canon = load_name_dictionary()
    novel_rows = read_csv(NOVEL_CSV)
    anime_rows = read_csv(ANIME_CSV)
    pattern = build_pattern(alias_to_canon)

    novel_counts, novel_alias_counts, novel_detail = count_mentions(
        novel_rows, "小说", pattern, alias_to_canon, canonical_order
    )
    anime_counts, anime_alias_counts, anime_detail = count_mentions(
        anime_rows, "动画", pattern, alias_to_canon, canonical_order
    )

    novel_chars = sum(int(row["纯文字字符数"]) for row in novel_rows)
    anime_chars = sum(int(row["纯文字字符数"]) for row in anime_rows)
    novel_total = sum(novel_counts.values())
    anime_total = sum(anime_counts.values())

    # 全部人物表
    novel_all, novel_top, novel_info = make_all_table(
        "小说", novel_counts, novel_alias_counts, canonical_order,
        novel_chars, novel_total
    )
    anime_all, anime_top, anime_info = make_all_table(
        "动画", anime_counts, anime_alias_counts, canonical_order,
        anime_chars, anime_total
    )

    all_fields = [
        "排名", "人物", "提及次数", "每万字提及次数",
        "占全部人物提及比例", "是否进入前20", "是否出现",
    ]
    top_fields = [
        "排名", "人物", "提及次数", "每万字提及次数",
        "占全部人物提及比例", "榜外同频人数",
    ]
    write_csv(OUT_NOVEL_ALL, all_fields, novel_all)
    write_csv(OUT_ANIME_ALL, all_fields, anime_all)
    write_csv(OUT_NOVEL_TOP, top_fields, novel_top)
    write_csv(OUT_ANIME_TOP, top_fields, anime_top)

    # 对比表：全部人物 + 前20并集
    novel_by_name = {row["人物"]: row for row in novel_all}
    anime_by_name = {row["人物"]: row for row in anime_all}
    comparison_all = []
    for name in canonical_order:
        nrow = novel_by_name[name]
        arow = anime_by_name[name]
        n_count = int(nrow["提及次数"])
        a_count = int(arow["提及次数"])
        n_rate = float(nrow["每万字提及次数"])
        a_rate = float(arow["每万字提及次数"])
        n_rank = nrow["排名"]
        a_rank = arow["排名"]
        rank_change = (
            int(n_rank) - int(a_rank)
            if str(n_rank).isdigit() and str(a_rank).isdigit()
            else ""
        )
        if n_rate > 0:
            rate_change = round((a_rate - n_rate) / n_rate * 100, 2)
        else:
            rate_change = ""
        if n_count == 0 and a_count > 0:
            special = "动画单独出现"
        elif n_count > 0 and a_count == 0:
            special = "动画未出现"
        else:
            special = ""
        comparison_all.append({
            "人物": name,
            "小说次数": n_count,
            "动画次数": a_count,
            "总次数": n_count + a_count,
            "小说每万字": n_rate,
            "动画每万字": a_rate,
            "小说占比": float(nrow["占全部人物提及比例"]),
            "动画占比": float(arow["占全部人物提及比例"]),
            "小说排名": n_rank,
            "动画排名": a_rank,
            "小说前20": nrow["是否进入前20"],
            "动画前20": arow["是否进入前20"],
            "每万字变化": round(a_rate - n_rate, 2),
            "每万字变化率%": rate_change,
            "排名变化": rank_change,
            "变化类型": special,
        })
    comparison_all.sort(key=lambda row: (-row["总次数"], row["人物"]))

    compare_fields = [
        "人物", "小说次数", "动画次数", "总次数", "小说每万字", "动画每万字",
        "小说占比", "动画占比", "小说排名", "动画排名", "小说前20", "动画前20",
        "每万字变化", "每万字变化率%", "排名变化", "变化类型",
    ]
    write_csv(OUT_COMPARE_ALL, compare_fields, comparison_all)

    union_top = {
        row["人物"] for row in novel_top
    } | {
        row["人物"] for row in anime_top
    }
    comparison_top = [
        row for row in comparison_all if row["人物"] in union_top
    ]
    write_csv(OUT_COMPARE_TOP, compare_fields, comparison_top)

    # 别名命中表
    alias_rows = []
    for canonical, alias in sorted(
        set(novel_alias_counts) | set(anime_alias_counts),
        key=lambda item: (
            -(novel_alias_counts.get(item, 0) + anime_alias_counts.get(item, 0)),
            item[0], item[1],
        ),
    ):
        alias_rows.append({
            "规范名": canonical,
            "命中别名": alias,
            "小说次数": novel_alias_counts.get((canonical, alias), 0),
            "动画次数": anime_alias_counts.get((canonical, alias), 0),
        })
    write_csv(
        OUT_ALIAS,
        ["规范名", "命中别名", "小说次数", "动画次数"],
        alias_rows,
    )

    detail_rows = novel_detail + anime_detail
    write_csv(
        OUT_DETAIL,
        ["来源", "单位编号", "章节或集数", "规范名", "命中别名", "出现位置", "对话文本"],
        detail_rows,
    )

    report = [
        "人物对话提及次数统计说明（v1）",
        "",
        f"词典中的规范名：{len(canonical_order)}",
        f"词典中的别名/称谓：{len(alias_to_canon)}",
        f"小说对白条数：{len(novel_rows)}",
        f"动画字幕条数：{len(anime_rows)}",
        f"小说对话纯文字字数：{novel_chars}",
        f"动画对话纯文字字数：{anime_chars}",
        f"小说人物提及总数：{novel_total}",
        f"动画人物提及总数：{anime_total}",
        "",
        "匹配规则：",
        "1. 按别名词典做最长匹配；",
        "2. 同频时按规范名排序，保证输出稳定；",
        "3. 前20名的第20名同频情况如下：",
    ]
    for info in (novel_info, anime_info):
        tie = info["第20名榜外同频"]
        report.append(
            f"- {info['来源']}：第20名提及次数 {info['第20名提及次数']}，"
            f"榜外同频人物：{('、'.join(tie) if tie else '无')}"
        )
    report += [
        "",
        "注意：",
        "1. 说话人身份不参与统计；这里只统计“对话文本里提到谁”；",
        "2. 动画没有说话人字段，不能据此判断谁在说话；",
        "3. “韩某”等自称号按词表映射，可能与极少数同名语境的说话人重叠。",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_NOVEL_ALL}")
    print(f"已写入：{OUT_ANIME_ALL}")
    print(f"已写入：{OUT_NOVEL_TOP}")
    print(f"已写入：{OUT_ANIME_TOP}")
    print(f"已写入：{OUT_COMPARE_ALL}")
    print(f"已写入：{OUT_COMPARE_TOP}")
    print(f"已写入：{OUT_ALIAS}")
    print(f"已写入：{OUT_DETAIL}")
    print(f"已写入：{OUT_REPORT}")
    print(
        f"小说人物提及总数：{novel_total}；动画人物提及总数：{anime_total}"
    )


if __name__ == "__main__":
    main()
