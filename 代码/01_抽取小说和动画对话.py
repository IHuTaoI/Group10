# -*- coding: utf-8 -*-
r"""
第 1 步：从原始小说 txt 和动画 SRT 中抽取“只包含对话”的文本。

输入：
    小说627_707_完整版.txt
    动漫153-176_SRT\*.srt
输出：
    数据结果\小说_对话文本_v1.csv
    数据结果\动画_对话文本_v1.csv
    数据结果\对话抽取报告_v1.txt

规则：
    1. 小说只保留中文双引号“……”里的对白；引号外不统计。
    2. 动画保留 SRT 对白字幕，去掉标题、纯括号说明和空字幕；
       混合字幕中的括号内容也会去掉。
    3. 动画字幕没有说话人字段，本步骤不判断谁在说话。
    4. 字数同时输出“原始字符数”和“纯文字字符数”；
       后续计算每万字频率时使用“纯文字字符数”，减少标点差异影响。
"""

import csv
import re
from collections import Counter
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
NOVEL_TXT = PROJECT_DIR / "小说627_707_完整版.txt"
SRT_DIR = PROJECT_DIR / "动漫153-176_SRT"
OUT_DIR = PROJECT_DIR / "数据结果"
OUT_NOVEL = OUT_DIR / "小说_对话文本_v1.csv"
OUT_ANIME = OUT_DIR / "动画_对话文本_v1.csv"
OUT_REPORT = OUT_DIR / "对话抽取报告_v1.txt"

CHAPTER_RE = re.compile(r"^第(\d+)章\s*(.*)$")
QUOTE_RE = re.compile(r"“([^”]*)”")
PARENTHETICAL_RE = re.compile(r"[（(][^）)]*[）)]")
NON_TEXT_RE = re.compile(r"[^\u4e00-\u9fffA-Za-z0-9]")
SRT_BLOCK_RE = re.compile(r"\n\s*\n")
TIMESTAMP_RE = re.compile(r"\d{2}:\d{2}:\d{2},\d{3}\s*-->")


def pure_text_length(text):
    """去掉标点、空白后的字数，用于计算每万字频率。"""
    return len(NON_TEXT_RE.sub("", text))


def extract_novel_dialogues():
    """按章节、段落抽取小说双引号对白。"""
    if not NOVEL_TXT.exists():
        raise FileNotFoundError(f"找不到小说文件：{NOVEL_TXT}")

    lines = NOVEL_TXT.read_text(encoding="utf-8-sig").splitlines()
    rows = []
    chapter_no = ""
    chapter_title = ""
    paragraph_no = 0
    quote_no = 0
    chapter_count = 0

    for line in lines:
        text = line.strip()
        if not text:
            continue
        heading = CHAPTER_RE.match(text)
        if heading:
            chapter_count += 1
            chapter_no = heading.group(1)
            chapter_title = heading.group(2).strip()
            paragraph_no = 0
            continue
        if not chapter_no:
            continue

        paragraph_no += 1
        # 一段里可能有多句对白，按出现顺序编号。
        for match in QUOTE_RE.finditer(text):
            dialogue = match.group(1).strip()
            if not dialogue:
                continue
            quote_no += 1
            rows.append({
                "对白编号": f"N{quote_no:05d}",
                "章节号": chapter_no,
                "章节标题": chapter_title,
                "段落号": paragraph_no,
                "段内对白序号": len([
                    m for m in QUOTE_RE.finditer(text)
                    if m.start() <= match.start()
                ]),
                "对白文本": dialogue,
                "原始字符数": len(dialogue),
                "纯文字字符数": pure_text_length(dialogue),
            })

    return rows, chapter_count


def parse_srt_blocks(raw_text):
    """把 SRT 文本拆成字幕块，并取出时间轴后的文字。"""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.lstrip("\ufeff").strip()
    if not text:
        return []

    parsed = []
    for block in SRT_BLOCK_RE.split(text):
        lines = [line.strip() for line in block.splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            continue
        timestamp_index = None
        for index, line in enumerate(lines):
            if TIMESTAMP_RE.search(line):
                timestamp_index = index
                break
        if timestamp_index is None:
            continue
        subtitle_no = lines[0] if lines[0].isdigit() else ""
        raw_subtitle = "".join(lines[timestamp_index + 1:])
        parsed.append((subtitle_no, raw_subtitle))
    return parsed


def extract_anime_dialogues():
    """解析全部 SRT，抽取去掉括号说明后的对白字幕。"""
    if not SRT_DIR.exists():
        raise FileNotFoundError(f"找不到字幕目录：{SRT_DIR}")

    srt_files = sorted(
        SRT_DIR.glob("*.srt"),
        key=lambda path: int(path.name.split("_")[0]),
    )
    rows = []
    subtitle_count = 0
    block_count = 0
    dropped_block_count = 0
    dropped_texts = Counter()

    for srt_path in srt_files:
        episode = str(int(srt_path.name.split("_")[0]))
        episode_title = srt_path.stem
        parsed = parse_srt_blocks(srt_path.read_text(encoding="utf-8-sig"))
        for subtitle_no, raw_subtitle in parsed:
            block_count += 1
            cleaned = PARENTHETICAL_RE.sub("", raw_subtitle)
            cleaned = cleaned.replace("\ufeff", "").strip()
            if not cleaned:
                dropped_block_count += 1
                dropped_texts["纯括号或空字幕"] += 1
                continue
            subtitle_count += 1
            rows.append({
                "字幕编号": f"A{subtitle_count:05d}",
                "集数": episode,
                "集标题": episode_title,
                "字幕序号": subtitle_no,
                "字幕文本": cleaned,
                "原始字符数": len(cleaned),
                "纯文字字符数": pure_text_length(cleaned),
            })

    return rows, len(srt_files), block_count, dropped_block_count, dropped_texts


def write_csv(path, fieldnames, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    novel_rows, chapter_count = extract_novel_dialogues()
    anime_rows, episode_count, block_count, dropped_count, dropped_texts = (
        extract_anime_dialogues()
    )

    novel_fields = [
        "对白编号", "章节号", "章节标题", "段落号", "段内对白序号",
        "对白文本", "原始字符数", "纯文字字符数",
    ]
    anime_fields = [
        "字幕编号", "集数", "集标题", "字幕序号", "字幕文本",
        "原始字符数", "纯文字字符数",
    ]
    write_csv(OUT_NOVEL, novel_fields, novel_rows)
    write_csv(OUT_ANIME, anime_fields, anime_rows)

    report = [
        "小说—动画对话文本抽取报告（v1）",
        "",
        "一、小说",
        f"章节数：{chapter_count}",
        f"对白条数：{len(novel_rows)}",
        f"原始字符数：{sum(int(r['原始字符数']) for r in novel_rows)}",
        f"纯文字字符数：{sum(int(r['纯文字字符数']) for r in novel_rows)}",
        "",
        "二、动画",
        f"集数：{episode_count}",
        f"SRT 字幕块总数：{block_count}",
        f"保留对白条数：{len(anime_rows)}",
        f"剔除纯括号/空字幕：{dropped_count}",
        f"原始字符数：{sum(int(r['原始字符数']) for r in anime_rows)}",
        f"纯文字字符数：{sum(int(r['纯文字字符数']) for r in anime_rows)}",
        "",
        "三、说明",
        "1. 小说只统计双引号内的对白，单引号书名/术名不作为对白来源；",
        "2. 动画移除了整条括号说明，并移除了字幕行内的括号片段；",
        "3. 动画没有说话人字段，不能据此判断谁在说话；",
        "4. 后续每万字频率的分母使用“纯文字字符数”。",
    ]
    OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

    print(f"已写入：{OUT_NOVEL}（{len(novel_rows)} 条）")
    print(f"已写入：{OUT_ANIME}（{len(anime_rows)} 条）")
    print(f"已写入：{OUT_REPORT}")


if __name__ == "__main__":
    main()
