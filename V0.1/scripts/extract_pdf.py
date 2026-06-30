#!/usr/bin/env python3
"""
extract_pdf.py — 从 PDF 提取全文文本和配图。

支持从 Zotero 本地 storage 目录或坚果云 zip 文件中读取 PDF。
图片按论文中的 Figure 编号命名（如 fig2_p3.png = 论文的 Fig. 2，在第3页）。

用法:
    python extract_pdf.py --config ../config.yaml --keys "JJNFECFJ,PSVD43FR" --output ./output/
"""

import argparse
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml

try:
    import pymupdf
except ImportError:
    print("错误：需要安装 pymupdf：pip install pymupdf", file=sys.stderr)
    sys.exit(1)


def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def find_pdf(config: dict, attachment_key: str, relative_path: str) -> str | None:
    """按优先级查找 PDF：本地 storage > 坚果云 zip。"""
    storage_dir = os.path.join(config["zotero_data_dir"], "storage")
    local_path = os.path.join(storage_dir, attachment_key, relative_path)
    if os.path.exists(local_path):
        return local_path

    nutstore_dir = config.get("nutstore_dir", "")
    if nutstore_dir and os.path.exists(nutstore_dir):
        zip_path = os.path.join(nutstore_dir, f"{attachment_key}.zip")
        if os.path.exists(zip_path):
            pdf_temp = config.get("pdf_temp_dir", os.path.join(tempfile.gettempdir(), "paperpilot_pdf"))
            extract_dir = os.path.join(pdf_temp, attachment_key)
            os.makedirs(extract_dir, exist_ok=True)
            try:
                with zipfile.ZipFile(zip_path, "r") as zf:
                    for name in zf.namelist():
                        if name.lower().endswith(".pdf"):
                            zf.extract(name, extract_dir)
                            return os.path.join(extract_dir, name)
            except zipfile.BadZipFile:
                print(f"警告：损坏的 zip：{zip_path}", file=sys.stderr)
    return None


def extract_text(pdf_path: str) -> str:
    doc = pymupdf.open(pdf_path)
    parts = []
    for i in range(len(doc)):
        text = doc[i].get_text("text")
        if text.strip():
            parts.append(f"--- Page {i + 1} ---\n{text}")
    doc.close()
    return "\n\n".join(parts)


def extract_figure_captions(text: str) -> dict:
    """从全文文本中提取 Figure 编号和对应的标题。

    返回: {fig_num: caption_text, ...}
    例如: {2: "Direct drive using charge pump for a cascode device.", ...}
    """
    captions = {}
    # 匹配 Figure 标题行，格式多样：
    # "Fig. 2. Direct drive using charge pump..."
    # "Fig. 1 Cross-sectional view of a GaN MIS HEMT."
    # "Fig. 3. (a) Turn-on transient waveforms, (b) turn-off..."
    # 要求 Fig 后面跟数字，然后是可选的标点，再跟标题文本
    pattern = r'(?:Fig\.|Figure)\s+(\d+)\s*[.:]?\s+([A-Z].*?)(?:\n|$)'
    for match in re.finditer(pattern, text):
        fig_num = int(match.group(1))
        caption = match.group(2).strip()
        if caption.endswith('.'):
            caption = caption[:-1]
        # 只保留第一次出现的（标题通常在图下方第一次出现时最完整）
        if fig_num not in captions and len(caption) > 10:
            captions[fig_num] = caption
    return captions


def extract_images(pdf_path: str, output_dir: str, min_size: int = 100) -> list:
    """提取 PDF 中的配图，按论文 Figure 编号命名。

    命名规则：fig{N}_p{page}.{ext}
    - N = 论文中的 Figure 编号（从全文中解析）
    - page = 图片在 PDF 中的页码
    - 如果无法确定 Figure 编号，使用 fig_unknown_{idx}_p{page}.{ext}
    """
    os.makedirs(output_dir, exist_ok=True)
    doc = pymupdf.open(pdf_path)

    # 先提取全文文本用于解析 Figure 编号
    full_text = ""
    for i in range(len(doc)):
        full_text += doc[i].get_text("text") + "\n"

    captions = extract_figure_captions(full_text)

    # 提取所有图片
    raw_images = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        for img_info in page.get_images(full=True):
            try:
                base = doc.extract_image(img_info[0])
                if not base or base["width"] < min_size or base["height"] < min_size:
                    continue
                raw_images.append({
                    "page": page_num + 1,
                    "ext": base["ext"],
                    "image_bytes": base["image"],
                    "width": base["width"],
                    "height": base["height"],
                })
            except Exception:
                continue

    # 按 Figure 编号排序，按顺序与提取的图片匹配
    sorted_fig_nums = sorted(captions.keys())

    images = []
    fig_idx = 0

    for img in raw_images:
        page = img["page"]

        if fig_idx < len(sorted_fig_nums):
            fig_num = sorted_fig_nums[fig_idx]
            fig_idx += 1
            fname = f"fig{fig_num}_p{page}.{img['ext']}"
        else:
            # 多出的图片没有对应的 Figure 编号
            fname = f"fig_extra_{fig_idx - len(sorted_fig_nums) + 1}_p{page}.{img['ext']}"
            fig_num = None

        fpath = os.path.join(output_dir, fname)
        with open(fpath, "wb") as f:
            f.write(img["image_bytes"])

        images.append({
            "figure_number": fig_num,
            "page": page,
            "filename": fname,
            "caption": captions.get(fig_num, ""),
            "width": img["width"],
            "height": img["height"],
        })

    doc.close()
    return images


def main():
    parser = argparse.ArgumentParser(description="从 PDF 提取全文和配图")
    parser.add_argument("--config", required=True)
    parser.add_argument("--keys", help="论文 itemKey（逗号分隔）")
    parser.add_argument("--pdf-path", help="直接指定 PDF 路径")
    parser.add_argument("--output", required=True, help="输出目录")
    args = parser.parse_args()

    config = load_config(args.config)
    output_dir = args.output
    os.makedirs(output_dir, exist_ok=True)

    if args.pdf_path:
        text = extract_text(args.pdf_path)
        images = extract_images(args.pdf_path, os.path.join(output_dir, "figures"))
        text_file = os.path.join(output_dir, "text.txt")
        with open(text_file, "w", encoding="utf-8") as f:
            f.write(text)
        print(json.dumps({"success": True, "text_file": text_file,
                           "text_length": len(text), "image_count": len(images),
                           "images": images}, ensure_ascii=False, indent=2))
        return

    if not args.keys:
        parser.print_help()
        sys.exit(1)

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from zotero_query import copy_db_for_reading, get_item_metadata, get_items_by_keys

    db_path = config["zotero_db"]
    tmp_db = copy_db_for_reading(db_path)
    try:
        conn = sqlite3.connect(tmp_db)
        keys = [k.strip() for k in args.keys.split(",")]
        item_ids = get_items_by_keys(conn, keys)
        items = get_item_metadata(conn, item_ids)
        conn.close()

        results = []
        for item in items:
            item_key = item["itemKey"]

            if not item["pdf"]:
                results.append({"itemKey": item_key, "title": item["title"],
                                "success": False, "error": "无 PDF 附件"})
                continue

            att_key = item["pdf"]["attachment_key"]
            rel_path = item["pdf"]["path"]

            item_output_dir = os.path.join(output_dir, item_key)
            pdf_path = find_pdf(config, att_key, rel_path)

            if not pdf_path:
                results.append({"itemKey": item_key, "title": item["title"],
                                "success": False, "error": f"找不到 PDF（attachment_key={att_key}）"})
                continue

            try:
                text = extract_text(pdf_path)
                images = extract_images(pdf_path, os.path.join(item_output_dir, "figures"))
                text_file = os.path.join(item_output_dir, "text.txt")
                os.makedirs(item_output_dir, exist_ok=True)
                with open(text_file, "w", encoding="utf-8") as f:
                    f.write(text)
                results.append({"itemKey": item_key, "title": item["title"],
                                "success": True, "text_file": text_file,
                                "text_length": len(text), "image_count": len(images),
                                "images": images})
            except Exception as e:
                results.append({"itemKey": item_key, "title": item["title"],
                                "success": False, "error": str(e)})

        output = {"count": len(results), "results": results}
    finally:
        shutil.rmtree(os.path.dirname(tmp_db), ignore_errors=True)

    json_file = os.path.join(output_dir, "extraction_result.json")
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"提取完成，结果写入：{json_file}", file=sys.stderr)


if __name__ == "__main__":
    main()
