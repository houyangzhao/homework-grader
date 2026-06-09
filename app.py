# -*- coding: utf-8 -*-
"""
作业批改助手 · 多模型版（多会话）
------------------------------------------------------------
参照主流 AI 产品的会话模型：
  · 左栏 = 批改会话列表（历史）；每条会话是一个独立的批改窗口
  · 「新批改」= 新开一个会话窗口，不删除已有会话
  · 在当前会话里可连续批改多份作业，结果以对话气泡呈现
  · 「学情分析报告」= 勾选若干会话，一键汇总生成报告
  · 模型与 API Key 收进左栏「设置」弹层，可换厂商/型号

后端逻辑全部在 core.py（与 UI 无关、可独立测试）。
注：历史保存在浏览器会话内，刷新或关闭页面会清空（免费无账号托管的限制）。
依赖：streamlit, openai　|　运行：streamlit run app.py
"""
import time
import datetime
import streamlit as st

from core import PROVIDERS, grade_stream, report_stream


def blog(msg: str):
    print(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S} [批改后端] {msg}", flush=True)


PLACEHOLDERS = {
    "语文": "粘贴学生的《背影》读后感，回车批改…",
    "数学": "把题目和学生解答一起粘进来，回车批改…",
    "英语": "Paste the student's English composition, then press Enter…",
}

st.set_page_config(page_title="作业批改助手", page_icon="📝", layout="centered")

ss = st.session_state
if "sessions" not in ss:
    ss.sessions = []           # 每条会话：{id, title, records:[{subject, student, homework, result}]}
if "current_id" not in ss:
    ss.current_id = None
if "seq" not in ss:
    ss.seq = 0
if "view" not in ss:
    ss.view = "grade"          # "grade" 或 "report"
if "last_report" not in ss:
    ss.last_report = None


def new_session():
    ss.seq += 1
    ss.sessions.append({"id": ss.seq, "title": f"批改 {ss.seq}", "records": []})
    ss.current_id = ss.seq
    ss.view = "grade"


if not ss.sessions:
    new_session()


def current_session():
    for s in ss.sessions:
        if s["id"] == ss.current_id:
            return s
    ss.current_id = ss.sessions[-1]["id"]
    return ss.sessions[-1]


# ============ 左栏：设置 + 会话列表 + 学情入口 ============
with st.sidebar:
    st.markdown("## 📝 作业批改助手")
    with st.popover("⚙️ 设置（模型与 API Key）", use_container_width=True):
        provider = st.selectbox("大模型厂商", list(PROVIDERS.keys()))
        conf = PROVIDERS[provider]
        model = st.selectbox("模型", conf["models"])
        api_key = st.text_input("API Key", type="password", help="仅用于本次请求、不会被保存。")
        st.markdown(f"[→ 申请 {provider} 的 API Key]({conf['key_url']})")
    st.caption(f"🟢 {provider} / {model}" if api_key else f"🔴 未填 Key · {provider} / {model}")
    st.divider()

    if st.button("➕ 新批改", use_container_width=True):
        new_session()
        st.rerun()

    st.caption("批改会话")
    for s in reversed(ss.sessions):
        n = len(s["records"])
        active = (s["id"] == ss.current_id and ss.view == "grade")
        if st.button(f"{s['title']}　·　{n} 份", key=f"sess_{s['id']}",
                     use_container_width=True, type=("primary" if active else "secondary")):
            ss.current_id = s["id"]
            ss.view = "grade"
            st.rerun()

    st.divider()
    has_any = any(s["records"] for s in ss.sessions)
    if st.button("📊 学情分析报告", use_container_width=True,
                 type=("primary" if ss.view == "report" else "secondary"), disabled=not has_any):
        ss.view = "report"
        st.rerun()

# ============ 主区域 ============
if ss.view == "report":
    # ---- 学情分析：勾选会话 → 汇总 ----
    st.title("学情分析报告")
    st.caption("勾选要汇总的批改会话，点「生成报告」一键汇总（可跨多个会话）。")

    chosen = []
    for s in ss.sessions:
        n = len(s["records"])
        if n == 0:
            continue
        if st.checkbox(f"{s['title']}（{n} 份）", value=True, key=f"pick_{s['id']}"):
            chosen.append(s)

    c1, c2 = st.columns(2)
    gen = c1.button("📊 生成报告", type="primary", use_container_width=True, disabled=not chosen)
    if c2.button("← 返回批改", use_container_width=True):
        ss.view = "grade"
        st.rerun()

    report_box = st.container(border=True)
    if gen:
        if not api_key:
            with report_box:
                st.warning("请先在左侧「⚙️ 设置」里填写 API Key。")
        else:
            recs = [r for s in chosen for r in s["records"]]
            combined = "\n\n---\n\n".join(
                f"【{r['subject']} · {r['student']}】\n{r['result']}" for r in recs)
            with report_box:
                t0 = time.time()
                blog(f"收到学情报告请求 | 厂商={provider} 模型={model} 汇总份数={len(recs)}")
                full = st.write_stream(report_stream(provider, model, api_key, combined))
                blog(f"学情报告完成 | 输出字数={len(full or '')} 耗时={time.time() - t0:.1f}s")
            ss.last_report = full or ""
    elif ss.last_report:
        with report_box:
            st.markdown(ss.last_report)
    else:
        with report_box:
            st.caption("勾选上面的会话，点「生成报告」。")

else:
    # ---- 批改：当前会话的对话流 ----
    sess = current_session()
    st.title("作业批改助手")
    if not sess["records"]:
        st.markdown("##### 👋 选择学科 → 粘贴作业 → 回车批改")
        st.caption("这是一个批改窗口；批的每份会留在本窗口。左侧可新开「新批改」、切换不同会话，"
                   "或在「学情分析报告」里勾选若干会话汇总。")

    for rec in sess["records"]:
        with st.chat_message("user"):
            st.markdown(f"**📄 {rec['subject']} · {rec['student']}**")
            st.markdown(rec["homework"])
        with st.chat_message("assistant"):
            st.markdown(rec["result"])

    csub, cname = st.columns([2, 1])
    with csub:
        subject = st.pills("学科", ["语文", "数学", "英语"], default="语文",
                           selection_mode="single", label_visibility="collapsed", key="subj_pill")
    with cname:
        name_in = st.text_input("学生", placeholder="学生姓名（可选）", label_visibility="collapsed")
    subject = subject or "语文"

    prompt = st.chat_input(PLACEHOLDERS[subject])
    if prompt:
        name = name_in.strip() or f"学生{len(sess['records']) + 1}"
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
            sess["records"].append({"subject": subject, "student": name,
                                    "homework": prompt, "result": full})
            if len(sess["records"]) == 1:
                sess["title"] = f"{name} · {subject}"
            st.rerun()
