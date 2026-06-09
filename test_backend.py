# -*- coding: utf-8 -*-
"""
后端冒烟测试（无 UI）—— 真实调用大模型，验证 core.py 的批改 + 学情报告链路。

用法（Key 由环境变量传入，脚本不打印 Key）：
    PROVIDER=DeepSeek MODEL=deepseek-chat API_KEY=sk-xxx ./.venv/bin/python test_backend.py

PROVIDER/MODEL 可省略，默认 DeepSeek / deepseek-chat。
"""
import os
import sys
import time

import core

PROVIDER = os.environ.get("PROVIDER", "DeepSeek")
MODEL = os.environ.get("MODEL", "deepseek-chat")
API_KEY = os.environ.get("API_KEY", "")

# 三道用例（含一道“漏解”数学题，考察是否能定位第3步）
MATH = ("题目：解不等式 x^2-5x+6>0。\n"
        "解答：第1步 x^2-5x+6>0；第2步 (x-2)(x-3)>0；"
        "第3步 所以 x-2>0 且 x-3>0；第4步 x>3，解集{x|x>3}。")
ENGLISH = ("Last weekend, I go to the park with my friends. The weather are very nice. "
           "We have a lot of funs. My friend Tom run very fast.")


def run_stream(title, gen):
    print(f"\n{'=' * 60}\n▶ {title}\n{'=' * 60}")
    t0 = time.time()
    buf = []
    for piece in gen:
        buf.append(piece)
        sys.stdout.write(piece)
        sys.stdout.flush()
    full = "".join(buf)
    print(f"\n\n[完成] 输出 {len(full)} 字，耗时 {time.time() - t0:.1f}s")
    return full


def main():
    if not API_KEY:
        print("✗ 未提供 API_KEY 环境变量。请用："
              "\n  PROVIDER=DeepSeek MODEL=deepseek-chat API_KEY=sk-xxx ./.venv/bin/python test_backend.py")
        sys.exit(1)

    print(f"后端冒烟测试 | 厂商={PROVIDER} 模型={MODEL}")

    r1 = run_stream("用例1 · 数学批改（应定位第3步漏解，给出 {x|x<2 或 x>3}）",
                    core.grade_stream(PROVIDER, MODEL, API_KEY, "数学", MATH))
    r2 = run_stream("用例2 · 英语批改（应列出 go/weather are/funs/Tom run 等错误）",
                    core.grade_stream(PROVIDER, MODEL, API_KEY, "英语", ENGLISH))

    combined = f"【数学 · 学生甲】\n{r1}\n\n---\n\n【英语 · 学生乙】\n{r2}"
    run_stream("用例3 · 学情分析报告（汇总上面两份）",
               core.report_stream(PROVIDER, MODEL, API_KEY, combined))

    # 简单断言：数学批改应判为有误并提到“第3步”/“漏解”
    ok = ("误" in r1 or "❌" in r1) and ("第3步" in r1 or "漏解" in r1 or "x<2" in r1)
    print(f"\n\n{'=' * 60}\n自动判定：数学漏解用例 {'✅ 通过' if ok else '⚠ 需人工核对'}\n{'=' * 60}")


if __name__ == "__main__":
    main()
