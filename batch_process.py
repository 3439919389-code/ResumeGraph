"""
轻量级并发批处理：asyncio + LangGraph ainvoke

用法：
    # 批量处理目录下所有简历
    python batch_process.py "D:/resumes/"

    # 指定并发数（默认 5）
    python batch_process.py "D:/resumes/" --concurrency 10

    # 指定文件列表
    python batch_process.py file1.pdf file2.pdf file3.docx
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')

import asyncio
import time
import argparse
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from graph_workflow import build_graph, FIXED_APP_TOKEN, FIXED_TABLE_ID

# =========================
# 并发控制
# =========================
MAX_CONCURRENCY = 5
LLM_RATE_LIMIT_DELAY = 0.5  # 每个任务启动间隔，避免打爆 API

# =========================
# 支持的文件类型
# =========================
SUPPORTED_SUFFIXES = {".pdf", ".docx"}


def collect_files(paths):
    """收集所有待处理的简历文件"""
    files = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            for suffix in SUPPORTED_SUFFIXES:
                files.extend(path.glob(f"*{suffix}"))
        elif path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            files.append(path)
    return sorted(set(files))


async def process_one(sem, app, file_path, index, total):
    """处理单份简历（带信号量限流）"""
    async with sem:
        start = time.time()
        file_path_str = str(file_path)
        file_name = file_path.name

        print(f"\n[{index}/{total}] 📄 {file_name}")

        try:
            # 信号量间隔，避免 LLM API 瞬间并发过高
            await asyncio.sleep(LLM_RATE_LIMIT_DELAY * (index % MAX_CONCURRENCY))

            state = await app.ainvoke({
                "app_token": FIXED_APP_TOKEN,
                "table_id": FIXED_TABLE_ID,
                "resume_file_path": file_path_str,
            })

            elapsed = time.time() - start
            score = state.get("score_json", {}).get("总分", 0)
            decision = state.get("decision", "?")
            matched_job = state.get("matched_job", "-")
            archived = state.get("archived", False)
            interview = state.get("interview_sent", False)
            written = state.get("batch_create_success", False)

            if archived:
                status = f"📦 归档 ({score}分)"
            elif interview and written:
                status = f"📨 面试+入库 ({score}分, {matched_job})"
            elif written:
                status = f"✅ 入库 ({score}分, {matched_job})"
            else:
                status = f"⚠️ 部分完成 ({score}分)"

            print(f"   {status} | {elapsed:.1f}s")

            return {
                "file": file_name,
                "status": status,
                "score": score,
                "decision": decision,
                "matched_job": matched_job,
                "elapsed": elapsed,
                "error": None,
            }

        except Exception as e:
            elapsed = time.time() - start
            print(f"   ❌ 失败: {e} | {elapsed:.1f}s")
            return {
                "file": file_name,
                "status": "❌ 失败",
                "score": 0,
                "decision": "error",
                "matched_job": None,
                "elapsed": elapsed,
                "error": str(e),
            }


async def batch_process(file_paths, concurrency=MAX_CONCURRENCY):
    """并发批量处理简历"""
    app = build_graph()
    sem = asyncio.Semaphore(concurrency)
    total = len(file_paths)

    print("=" * 60)
    print(f"🚀 批量处理启动: {total} 份简历, 并发数 = {concurrency}")
    print(f"   主表: https://vcn08gypx2il.feishu.cn/base/{FIXED_APP_TOKEN}?table={FIXED_TABLE_ID}")
    print("=" * 60)

    t0 = time.time()

    tasks = [
        process_one(sem, app, fp, i + 1, total)
        for i, fp in enumerate(file_paths)
    ]
    results = await asyncio.gather(*tasks)

    # =========================
    # 汇总
    # =========================
    total_elapsed = time.time() - t0
    success = sum(1 for r in results if r["error"] is None)
    failed = sum(1 for r in results if r["error"] is not None)
    archived = sum(1 for r in results if r["decision"] == "archive")
    interviewed = sum(1 for r in results if r["decision"] == "interview")
    normal = sum(1 for r in results if r["decision"] == "normal")

    print("\n" + "=" * 60)
    print("📊 批处理汇总")
    print("=" * 60)
    print(f"   总数: {total} 份")
    print(f"   成功: {success} | 失败: {failed}")
    print(f"   归档(<60): {archived} | 面试(>=85): {interviewed} | 入库(60-84): {normal}")
    print(f"   总耗时: {total_elapsed:.1f}s")
    if total > 0:
        print(f"   平均: {total_elapsed/total:.1f}s/份")
    print(f"   主表: https://vcn08gypx2il.feishu.cn/base/{FIXED_APP_TOKEN}?table={FIXED_TABLE_ID}")

    # 失败列表
    if failed:
        print("\n⚠️ 失败文件:")
        for r in results:
            if r["error"]:
                print(f"   - {r['file']}: {r['error']}")

    return results


# =========================
# CLI
# =========================

def main():
    parser = argparse.ArgumentParser(description="轻量级简历批量处理")
    parser.add_argument(
        "paths", nargs="+",
        help="简历文件路径或目录"
    )
    parser.add_argument(
        "--concurrency", "-c", type=int, default=MAX_CONCURRENCY,
        help=f"最大并发数（默认 {MAX_CONCURRENCY}）"
    )
    args = parser.parse_args()

    files = collect_files(args.paths)

    if not files:
        print("❌ 未找到 PDF/DOCX 简历文件")
        return

    asyncio.run(batch_process(files, args.concurrency))


if __name__ == "__main__":
    main()
