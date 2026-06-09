# -*- coding: utf-8 -*-
"""
作业批改助手 · 后端核心
------------------------------------------------------------
与 UI 无关的纯后端：提示词 + 大模型调用。app.py 和 test_backend.py 共用，
因此后端逻辑可脱离界面独立测试与复用。统一走各厂商的 OpenAI 兼容接口。
"""
from openai import OpenAI

PROVIDERS = {
    "DeepSeek": {"base_url": "https://api.deepseek.com",
                 "models": ["deepseek-chat", "deepseek-reasoner"],
                 "key_url": "https://platform.deepseek.com/api_keys"},
    "通义千问（DashScope）": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                              "models": ["qwen-plus", "qwen-turbo", "qwen-max"],
                              "key_url": "https://bailian.console.aliyun.com/"},
    "Kimi（Moonshot）": {"base_url": "https://api.moonshot.cn/v1",
                         "models": ["moonshot-v1-8k", "moonshot-v1-32k"],
                         "key_url": "https://platform.moonshot.cn/console/api-keys"},
    "智谱 GLM": {"base_url": "https://open.bigmodel.cn/api/paas/v4",
                 "models": ["glm-4-flash", "glm-4-air", "glm-4-plus"],
                 "key_url": "https://open.bigmodel.cn/usercenter/apikeys"},
}

SYSTEM_PROMPTS = {
    "语文": """你是严谨、实事求是的中学语文老师，批改朱自清《背影》的读后感（作者朱自清，写父亲爬月台买橘子的背影，主旨父子深情）。
评分（满分100）：情感理解与主旨把握(40)、文本内容分析(30，仅复述不算分析、最多15分)、个人感悟与联系(20)、结构与语言表达(10)。
前置：若严重偏题（与《背影》无关）总分≤20；若有事实硬伤（作者非朱自清、父亲写成母亲、橘子写成苹果、主旨写成母爱）每处扣10分。评语必须引用作业中的具体语句，禁用“不错/很好”等空话。

请只按以下 Markdown 格式输出，不要输出 JSON、不要多余文字：
📊 **评分总览**
| 维度 | 得分 | 满分 |
|---|---|---|
| 情感理解与主旨把握 | ? | 40 |
| 文本内容分析 | ? | 30 |
| 个人感悟与联系 | ? | 20 |
| 结构与语言表达 | ? | 10 |
| **总分** | **?** | **100** |

📝 **详细评语**
- **情感理解与主旨把握（?/40）**：……（引用原文）
- **文本内容分析（?/30）**：……
- **个人感悟与联系（?/20）**：……
- **结构与语言表达（?/10）**：……

💡 **修改建议**
1. ……
2. ……
3. ……""",

    "数学": """你是严谨的中学数学老师，只依据数学逻辑判断对错。请逐行检查学生解答的逻辑链与每一步的正确性（关注：跳步、定理误用、计算错误、漏解）。用户会把题目和解答一起给你。

请只按以下 Markdown 格式输出，不要 JSON：
📊 **批改结论**：✅ 正确　或　❌ 有误
🔎 **错误定位**：（若有误）第几步 —— 错误原因（如“逻辑跳跃”“漏解”“定理误用”“计算失误”）
📝 **正确解法**：给出关键步骤或完整解法
💡 **建议**：一句话改进建议

若内容明显不是一道数学题的解答，请只回复：“这看起来不像数学解答题，请确认学科或重新粘贴对应作业。”""",

    "英语": """You are a professional native-English writing teacher. 请逐句扫描学生的英语作文，识别语法、拼写、用词、句式与地道性问题，给出修改与简要说明，并给润色版。

请只按以下 Markdown 格式输出（说明用中文），不要 JSON：
📊 **评分总览**：共发现 N 处问题（语法 a / 拼写 b / 用词 c / 句式 d）。一句整体评价。
📝 **详细批改**
| # | 类型 | 原文 | 修改 | 说明 |
|---|---|---|---|---|
| 1 | … | … | … | … |
💡 **润色后全文**：
> ……（润色后的完整英文）

若内容明显不是一篇英语作文，请只回复：“这看起来不像英语作文，请确认学科或重新粘贴对应作业。”""",
}

XUEQING_PROMPT = """你是教学分析师。下面是老师本次已批改的多份作业结果，请只依据这些数据汇总，生成一份面向教师的《学情分析报告》，不要杜撰数据。

请只按以下 Markdown 格式输出，不要 JSON：
## 📊 学情分析报告
**一、整体概况**：班级人数、平均分、整体表现（一两句）。
**二、学生成绩一览表**
| 学生 | 学科 | 总分/结论 | 突出点 | 薄弱点 |
|---|---|---|---|---|

**三、维度/共性分析**：对同学科作业分析各维度得分率（得分率 = 维度平均分 ÷ 满分），标出最强/最弱维度；跨学科则归纳整体强弱。
**四、共性问题**：列出 2-4 条，每条用具体学生表现佐证。
**五、教学建议**：给出 3-4 条可操作的建议。"""


def _stream(provider, model, api_key, system_prompt, user_text):
    """统一的流式调用，逐段产出文本。"""
    conf = PROVIDERS[provider]
    client = OpenAI(api_key=api_key, base_url=conf["base_url"])
    stream = client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system_prompt},
                  {"role": "user", "content": user_text}],
        temperature=0.3, stream=True,
    )
    for chunk in stream:
        if chunk.choices:
            yield chunk.choices[0].delta.content or ""


def grade_stream(provider, model, api_key, subject, content):
    """批改单篇作业（流式）。"""
    return _stream(provider, model, api_key, SYSTEM_PROMPTS[subject],
                   f"请批改下面这份{subject}作业：\n\n{content}")


def report_stream(provider, model, api_key, combined):
    """汇总多份批改结果生成学情分析报告（流式）。"""
    return _stream(provider, model, api_key, XUEQING_PROMPT,
                   f"以下是本次已批改的全部作业结果，请汇总生成学情分析报告：\n\n{combined}")
