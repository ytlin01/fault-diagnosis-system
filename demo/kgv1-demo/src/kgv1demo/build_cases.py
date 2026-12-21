"""Offline, demo-only projection. No raw text or source paths go to the model."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile

import numpy as np
from openpyxl import load_workbook

from .cases import DB, model_id, embed

# Only these literal terms survive. Never reconstruct sentences from partial text.
TERMS = """
报警 设备 默停 螺丝 卡死 主流线 回流线 流线 软件 工位 载具 异常 平台 取料 供料器 供料
不到位 到位 超时 顶升 上料 料盘 盖板 激光 测高 气缸 停止 机械手 料仓 频繁 中转 闪退
超限 连续 扫码 压力 无法 取螺丝 物流 信号 无动作 动作 失败 放置 歪斜 未到位 上升
抛料 等待 原位 真空 停机 连板 夹爪 机器人 掉线 打螺丝 传感器 不报警 连接 计算
感应器 感应 电批 排查 通讯 通信 批头 变形 卡顿 松动 更换 磨损 高度 点位 位置 回零
吸嘴 不足 操作 流道 程序 工控机 待确认 确认 偏位 读取 空吸 文件 分析 吸取 有料
人为 控制 配方 清料 重启 重新 复位 启动 初始化 生产 调整 恢复 优化 手动 取出 清除
人工 清理 增加 消磁 换新 更新 添加 皮带 降低 清洁 相机 电机 安全门 限位 气压 通道
光纤 卡料 断开 断线 堵料 拧紧 复归 治具 锁付 滑牙 浮高 漏锁 不良 偏移 校准 参数
断电 电源 网络 故障 碰撞 过载 磁性 吸附 失效 损坏 变更 复测 误触发 重连 怀疑 未知
""".split()
ALIASES = dict(zip("報設備絲軟轉異無機夾感應號點復啟動產確認維調氣壓線讀取連",
                   "报设备丝软转异无机夹感应号点复启动产确认维调气压线读取连", strict=True))
PATTERN = re.compile("|".join(sorted(TERMS, key=len, reverse=True)))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).lower()


def project(text):
    # Emit only dictionary entries in order of occurrence, never unmatched substrings.
    return " · ".join(dict.fromkeys(PATTERN.findall(text.translate(str.maketrans(ALIASES)))))


def collect(book, baseline):
    if baseline["metadata"]["schema_version"] != "structured_fp_join_v1_baseline":
        raise ValueError("Unexpected baseline schema")
    allowed = {norm(v) for g in baseline["unmatched"]["downtime_fps"]
               for v in g["field_fp_variants"] if norm(v)}
    counts = Counter()
    groups = defaultdict(list)
    seen = set()
    for line, header in enumerate([2, 2, 2, 4, 1], 1):
        sheet, = [s for s in book if s.title.strip() == f"CG DT L{line} Raw Data"]
        rows = sheet.iter_rows(min_row=header, max_col=24, values_only=True)
        fields = list(map(norm, next(rows)))
        keys = ("異常描敘", "原因", "維修動作")
        if any(fields.count(k) != 1 for k in keys):
            raise ValueError(f"Unexpected diagnostic columns on L{line}")
        indices = [fields.index(k) for k in keys]
        for number, row in enumerate(rows, header + 1):
            counts["rows"] += 1
            values = tuple(norm(row[j]) for j in indices)
            if values[0] not in allowed:
                counts["outside_filter_or_blank"] += 1
                continue
            seen.add(values[0])
            triple = tuple(map(project, values))
            if not all(triple):
                counts["incomplete_after_projection"] += 1
                continue
            groups[triple].append([line, number])
            counts["included_rows"] += 1
    counts.update(matched_variants=len(seen), baseline_variants=len(allowed), cases=len(groups))
    if not groups:
        raise ValueError("No complete projected cases")
    return groups, dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    source = root / "raw/C1STN_error_data/field_downtime/Valkyrie CG Link DT_0904最終版.xlsx"
    baseline = root / "processed/index/CAD/aggregates/structured_fp_join_v1_baseline.json"
    hashes = [digest(p.read_bytes()) for p in (source, baseline)]
    book = load_workbook(source, read_only=True, data_only=True)
    try:
        groups, counts = collect(book, json.loads(baseline.read_text(encoding="utf-8-sig")))
    finally:
        book.close()
    if hashes != [digest(p.read_bytes()) for p in (source, baseline)]:
        raise ValueError("Source changed during extraction")
    print(counts, flush=True)
    model = model_id()
    meta = dict(snapshot="DT_0904", workbook_sha256=hashes[0], baseline_sha256=hashes[1],
                masking="technical_dictionary_only_v1", builder_sha256=digest(Path(__file__).read_bytes()),
                model=model, counts=counts, use="local_demo_only", review="pending",
                publication_status="candidate_only", serving_safe=False)
    symptoms = sorted({t[0] for t in groups})
    vectors = embed(symptoms)
    if len(vectors) != len(symptoms) or not np.isfinite(vectors).all() or np.any(np.linalg.norm(vectors, axis=1)==0):
        raise ValueError("Invalid embeddings")
    with tempfile.TemporaryDirectory(dir=DB.parent) as folder:
        tmp = Path(folder) / DB.name
        db = sqlite3.connect(tmp)
        try:
            db.execute("CREATE TABLE manifest(payload TEXT)")
            db.execute("INSERT INTO manifest VALUES (?)", (json.dumps(meta),))
            db.execute("CREATE TABLE symptoms(fp TEXT PRIMARY KEY, vector BLOB)")
            db.executemany("INSERT INTO symptoms VALUES (?,?)",
                           [(s, v.tobytes()) for s,v in zip(symptoms, vectors, strict=True)])
            db.execute("CREATE TABLE cases(id TEXT PRIMARY KEY, fp TEXT, rc TEXT, pa TEXT, refs TEXT)")
            for triple, refs in sorted(groups.items()):
                key = "DEMO_" + digest(json.dumps(triple).encode())[:16]
                db.execute("INSERT INTO cases VALUES (?,?,?,?,?)", (key, *triple, json.dumps(refs)))
            db.commit()
        finally:
            db.close()
        tmp.replace(DB)
    print(DB.name, len(symptoms), "vectors", model)


if __name__ == "__main__":
    main()
