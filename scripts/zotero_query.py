#!/usr/bin/env python3
"""
zotero_query.py — 查询 Zotero SQLite 数据库，提取论文元数据。

用法:
    python zotero_query.py --config ../config.yaml --list-collections
    python zotero_query.py --config ../config.yaml --collection "D-mode GaN"
    python zotero_query.py --config ../config.yaml --keys "JJNFECFJ,PSVD43FR"
    python zotero_query.py --config ../config.yaml --recent 30
"""

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

import yaml


def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def copy_db_for_reading(db_path: str) -> str:
    """复制 SQLite 到临时目录，避免 WAL 锁问题。"""
    tmp_dir = tempfile.mkdtemp(prefix="zotero_")
    dst = os.path.join(tmp_dir, "zotero.sqlite")
    shutil.copy2(db_path, dst)
    for suffix in ["-wal", "-shm", "-journal"]:
        src = db_path + suffix
        if os.path.exists(src):
            shutil.copy2(src, dst + suffix)
    return dst


def get_field_map(conn):
    return {row[0]: row[1] for row in conn.execute("SELECT fieldID, fieldName FROM fields")}


def get_type_map(conn):
    return {row[0]: row[1] for row in conn.execute("SELECT itemTypeID, typeName FROM itemTypes")}


def list_collections(conn):
    """列出所有分类及论文数量。"""
    result = []
    for cid, name in conn.execute("SELECT collectionID, collectionName FROM collections"):
        total = conn.execute(
            "SELECT COUNT(*) FROM collectionItems WHERE collectionID = ?", (cid,)
        ).fetchone()[0]
        pdf_count = conn.execute(
            """
            SELECT COUNT(DISTINCT ci.itemID) FROM collectionItems ci
            JOIN itemAttachments ia ON ci.itemID = ia.parentItemID
            WHERE ci.collectionID = ? AND ia.contentType = 'application/pdf'
            """, (cid,)
        ).fetchone()[0]
        result.append({"collectionID": cid, "name": name, "total": total, "with_pdf": pdf_count})
    return sorted(result, key=lambda x: x["name"])


def get_item_metadata(conn, item_ids: list) -> list:
    """批量获取论文元数据。"""
    if not item_ids:
        return []

    field_map = get_field_map(conn)
    type_map = get_type_map(conn)
    ph = ",".join("?" * len(item_ids))

    # 字段值
    item_fields = {}
    for iid, fid, val in conn.execute(
        f"SELECT id.itemID, id.fieldID, v.value FROM itemData id "
        f"JOIN itemDataValues v ON id.valueID = v.valueID WHERE id.itemID IN ({ph})", item_ids
    ):
        item_fields.setdefault(iid, {})[field_map.get(fid, f"f{fid}")] = val

    # 作者
    item_creators = {}
    for iid, fn, ln, ct in conn.execute(
        f"SELECT ic.itemID, c.firstName, c.lastName, ct.creatorType "
        f"FROM itemCreators ic JOIN creators c ON ic.creatorID = c.creatorID "
        f"JOIN creatorTypes ct ON ic.creatorTypeID = ct.creatorTypeID "
        f"WHERE ic.itemID IN ({ph}) ORDER BY ic.itemID, ic.orderIndex", item_ids
    ):
        item_creators.setdefault(iid, []).append({"firstName": fn or "", "lastName": ln or "", "type": ct})

    # PDF 附件（只取第一个 PDF）
    item_pdf = {}
    for pid, att_key, path, link_mode in conn.execute(
        f"SELECT ia.parentItemID, i.key, ia.path, ia.linkMode "
        f"FROM itemAttachments ia JOIN items i ON ia.itemID = i.itemID "
        f"WHERE ia.parentItemID IN ({ph}) AND ia.contentType = 'application/pdf'", item_ids
    ):
        if pid not in item_pdf:
            item_pdf[pid] = {"attachment_key": att_key, "path": path, "linkMode": link_mode}

    # Item 基本信息
    items_info = {}
    for iid, key, tid, date_added in conn.execute(
        f"SELECT itemID, key, itemTypeID, dateAdded FROM items WHERE itemID IN ({ph})", item_ids
    ):
        items_info[iid] = {"itemID": iid, "itemKey": key, "typeName": type_map.get(tid, "?"), "dateAdded": date_added}

    # 组装
    results = []
    for iid in item_ids:
        if iid not in items_info:
            continue
        info = items_info[iid]
        fields = item_fields.get(iid, {})
        pdf = item_pdf.get(iid)

        results.append({
            "itemID": info["itemID"],
            "itemKey": info["itemKey"],
            "typeName": info["typeName"],
            "dateAdded": info["dateAdded"],
            "title": fields.get("title", ""),
            "doi": fields.get("DOI", ""),
            "date": fields.get("date", ""),
            "abstract": fields.get("abstractNote", ""),
            "url": fields.get("url", ""),
            "journal": fields.get("publicationTitle", "") or fields.get("proceedingsTitle", "") or fields.get("bookTitle", ""),
            "volume": fields.get("volume", ""),
            "issue": fields.get("issue", ""),
            "pages": fields.get("pages", ""),
            "creators": item_creators.get(iid, []),
            "pdf": pdf,  # None if no PDF
        })
    return results


def get_items_by_collection(conn, collection_name: str) -> list:
    return [r[0] for r in conn.execute(
        "SELECT ci.itemID FROM collectionItems ci JOIN collections c ON ci.collectionID = c.collectionID "
        "WHERE c.collectionName = ?", (collection_name,)
    )]


def get_items_by_keys(conn, keys: list) -> list:
    ph = ",".join("?" * len(keys))
    return [r[0] for r in conn.execute(f"SELECT itemID FROM items WHERE key IN ({ph})", keys)]


def get_recent_items(conn, days: int) -> list:
    return [r[0] for r in conn.execute(
        f"SELECT itemID FROM items WHERE dateAdded >= datetime('now', '-{days} days') "
        f"AND itemTypeID IN (SELECT itemTypeID FROM itemTypes "
        f"WHERE typeName IN ('journalArticle', 'conferencePaper', 'preprint')) "
        f"ORDER BY dateAdded DESC"
    )]


def main():
    parser = argparse.ArgumentParser(description="查询 Zotero 数据库")
    parser.add_argument("--config", required=True, help="配置文件路径")
    parser.add_argument("--list-collections", action="store_true", help="列出所有分类")
    parser.add_argument("--collection", help="按分类名称查询")
    parser.add_argument("--keys", help="按 itemKey 查询（逗号分隔）")
    parser.add_argument("--recent", type=int, help="查询最近 N 天新增")
    parser.add_argument("--output", help="输出 JSON 路径（默认 stdout）")
    args = parser.parse_args()

    config = load_config(args.config)
    db_path = config["zotero_db"]
    if not os.path.exists(db_path):
        print(f"错误：数据库不存在：{db_path}", file=sys.stderr)
        sys.exit(1)

    tmp_db = copy_db_for_reading(db_path)
    try:
        conn = sqlite3.connect(tmp_db)

        if args.list_collections:
            output = {"collections": list_collections(conn)}
        elif args.collection:
            item_ids = get_items_by_collection(conn, args.collection)
            if not item_ids:
                print(f"错误：未找到分类 '{args.collection}'", file=sys.stderr)
                sys.exit(1)
            output = {"collection": args.collection, "count": len(item_ids),
                      "items": get_item_metadata(conn, item_ids)}
        elif args.keys:
            keys = [k.strip() for k in args.keys.split(",")]
            item_ids = get_items_by_keys(conn, keys)
            output = {"count": len(item_ids), "items": get_item_metadata(conn, item_ids)}
        elif args.recent:
            item_ids = get_recent_items(conn, args.recent)
            output = {"days": args.recent, "count": len(item_ids),
                      "items": get_item_metadata(conn, item_ids)}
        else:
            parser.print_help()
            sys.exit(1)

        conn.close()
        result = json.dumps(output, ensure_ascii=False, indent=2)
        if args.output:
            os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(result)
            print(f"结果已写入：{args.output}", file=sys.stderr)
        else:
            print(result)
    finally:
        shutil.rmtree(os.path.dirname(tmp_db), ignore_errors=True)


if __name__ == "__main__":
    main()
