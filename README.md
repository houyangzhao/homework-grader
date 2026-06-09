# 教师作业批改助手 · 多模型版

一个可自选 **学科** 与 **大模型** 的作业批改 Web 应用（Streamlit）。

- **选学科**：语文 / 数学 / 英语
- **选大模型**：DeepSeek / 通义千问 / Kimi / 智谱（预留多家，在界面里选厂商 + 填自己的 Key）
- **贴作业 → 批改**：输出「📊 评分总览 + 📝 详细评语 + 💡 修改建议」
- 模型不自建，统一走各厂商的 **OpenAI 兼容接口**；Key 在界面现填、不落盘。

## 本地运行

```bash
pip install -r requirements.txt
streamlit run app.py
```

浏览器会自动打开 `http://localhost:8501`。在左侧选厂商、选模型、填入你自己的 API Key，再选学科、粘贴作业，点「开始批改」。

> 申请免费 Key：DeepSeek `platform.deepseek.com` · 通义千问 `bailian.console.aliyun.com` · Kimi `platform.moonshot.cn` · 智谱 `open.bigmodel.cn`。

## 部署成公开链接（Streamlit Community Cloud，免费）

因为 Key 由访问者在界面里现填、仓库内无任何密钥，可安全公开部署：

1. 把本目录推到一个**公开的 GitHub 仓库**；
2. 打开 <https://share.streamlit.io>，用 GitHub 登录；
3. New app → 选该仓库、分支与 `app.py` → Deploy；
4. 得到形如 `https://<your-app>.streamlit.app` 的公开地址。
