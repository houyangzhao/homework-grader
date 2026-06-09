# -*- coding: utf-8 -*-
"""
作业批改助手 · 多模型版（对话式 UI）
------------------------------------------------------------
参考主流 AI 产品（DeepSeek / ChatGPT）的布局：
  · 主区域 = 对话流：选学科（药丸）→ 粘作业 → 批改结果以气泡呈现，历史天然留在对话里
  · 模型与 API Key = 收进左栏「⚙️ 设置」弹层，只配一次、不常驻占地
  · 学情分析报告 = 左栏一键生成，自动汇总本次所有批改，无需复制粘贴

后端逻辑全部在 core.py（与 UI 无关、可独立测试）。
依赖：streamlit, openai　|　运行：streamlit run app.py
"""
import time
import datetime
import streamlit as st

from core import PROVIDERS, grade_stream, report_stream


def blog(msg: str):
    """把后端事件打到进程日志（stdout），便于在服务端观察每次调用。"""
    print(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} [批改后端] {msg}", flush=True)


PLACEHOLDERS = {
    "语文": "粘贴学生的《背影》读后感，回车批改…",
    "数学": "把题目和学生解答一起粘进来，回车批改…",
    "英语": "Paste the student's English composition, then press Enter…",
}

# ============ 页面 ============
st.set_page_config(page_title="作业批改助手", page_icon="📝", layout="centered")
if "records" not in st.session_state:
    st.session_state.records = []        # [{type:"grade"/"report", subject, student, homework, result}]
if "gen_report" not in st.session_state:
    st.session_state.gen_report = False

# ---- 左栏：设置（弹层）+ 操作 ----
with st.sidebar:
    st.markdown("## 📝 作业批改助手")
    with st.popover("⚙️ 设置（模型与 API Key）", use_container_width=True):
        provider = st.selectbox("大模型厂商", list(PROVIDERS.keys()))
        conf = PROVIDERS[provider]
        model = st.selectbox("模型", conf["models"])
        api_key = st.text_input("API Key", type="password",
                                help="仅用于本次请求、不会被保存。")
        st.markdown(f"[→ 申请 {provider} 的 API Key]({conf['key_url']})")

    st.caption((f"🟢 {provider} / {model}" if api_key else f"🔴 未填 Key · {provider} / {model}"))
    st.divider()

    grades = [r for r in st.session_state.records if r["type"] == "grade"]
    if st.button("➕ 新批改（清空记录）", use_container_width=True):
        st.session_state.records = []
        st.rerun()
    if st.button("📊 生成学情分析报告", use_container_width=True, disabled=not grades):
        st.session_state.gen_report = True
        st.rerun()
    st.caption(f"本次已批改 {len(grades)} 份")

# ---- 主区域：对话流 ----
st.title("作业批改助手")
if not st.session_state.records:
    st.markdown("##### 👋 选择学科 → 粘贴作业 → 回车批改")
    st.caption("批改记录会留在本页对话里；随时点左侧「生成学情分析报告」一键汇总，无需复制粘贴。")

for rec in st.session_state.records:
    if rec["type"] == "grade":
        with st.chat_message("user"):
            st.markdown(f"**📄 {rec['subject']} · {rec['student']}**")
            st.markdown(rec["homework"])
        with st.chat_message("assistant"):
            st.markdown(rec["result"])
    else:
        with st.chat_message("assistant", avatar="📊"):
            st.markdown(rec["result"])

# ---- 学情报告（左栏触发） ----
if st.session_state.gen_report:
    st.session_state.gen_report = False
    if not api_key:
        st.warning("请先在左侧「⚙️ 设置」里填写 API Key。")
    else:
        combined = "\n\n---\n\n".join(
            f"【{r['subject']} · {r['student']}】\n{r['result']}" for r in grades)
        with st.chat_message("assistant", avatar="📊"):
            t0 = time.time()
            blog(f"收到学情报告请求 | 厂商={provider} 模型={model} 汇总份数={len(grades)}")
            full = st.write_stream(report_stream(provider, model, api_key, combined))
            blog(f"学情报告完成 | 输出字数={len(full or '')} 耗时={time.time() - t0:.1f}s")
        st.session_state.records.append({"type": "report", "result": full or ""})

# ---- 底部输入区：学科药丸 + 学生 + 输入框 ----
csub, cname = st.columns([2, 1])
with csub:
    subject = st.pills("学科", ["语文", "数学", "英语"], default="语文",
                       selection_mode="single", label_visibility="collapsed")
with cname:
    name_in = st.text_input("学生", placeholder="学生姓名（可选）", label_visibility="collapsed")
subject = subject or "语文"

prompt = st.chat_input(PLACEHOLDERS[subject])
if prompt:
    name = name_in.strip() or f"学生{len(grades) + 1}"
    with st.chat_message("user"):
        st.markdown(f"**📄 {subject} · {name}**")
        st.markdown(prompt)
    with st.chat_message("assistant"):
        if not api_key:
            st.warning("请先在左侧「⚙️ 设置」里填写 API Key 再批改。")
            full = ""
        else:
            try:
                t0 = time.time()
                blog(f"收到批改请求 | 厂商={provider} 模型={model} 学科={subject} 作业字数={len(prompt)}")
                full = st.write_stream(grade_stream(provider, model, api_key, subject, prompt))
                blog(f"批改完成 | 学科={subject} 输出字数={len(full or '')} 耗时={time.time() - t0:.1f}s")
            except Exception as e:
                blog(f"调用失败 | 厂商={provider} 模型={model} | {e}")
                st.error(f"调用失败：{e}")
                st.info("常见原因：Key 不对或额度用尽、模型该厂商不支持、网络不通。可在设置里换模型/厂商。")
                full = ""
    if full:
        st.session_state.records.append({
            "type": "grade", "subject": subject, "student": name,
            "homework": prompt, "result": full})
