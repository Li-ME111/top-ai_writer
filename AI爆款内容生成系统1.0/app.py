from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

import streamlit as st

from modules.local_titles import generate_local_titles
from modules.wordcloud_module import make_wordcloud_from_topic
from services.deepseek_client import DeepSeekClient, Usage
from services.unsplash_client import UnsplashClient, UnsplashImage


APP_TITLE = "AI爆款内容生成系统（Web版）"
DEFAULT_MODEL = "deepseek-chat"


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, layout="wide")
    _inject_css()
    st.markdown(_render_banner(APP_TITLE), unsafe_allow_html=True)
    st.markdown(f"<div class='app-title'>{APP_TITLE}</div>", unsafe_allow_html=True)
    st.caption("Web 版（Streamlit）：支持流式输出、Token 统计、热词云图")

    _init_state()

    with st.sidebar:
        st.markdown("<div class='side-title'>⚙️ 配置</div>", unsafe_allow_html=True)
        api_key = st.text_input("DeepSeek API Key", type="password", value=st.session_state.api_key)
        st.session_state.api_key = api_key

        unsplash_key = st.text_input("Unsplash Access Key", type="password", value=st.session_state.unsplash_access_key)
        st.session_state.unsplash_access_key = unsplash_key

        model = st.text_input("模型", value=st.session_state.model)
        st.session_state.model = model.strip() or DEFAULT_MODEL

        temperature = st.slider("temperature", 0.0, 1.5, float(st.session_state.temperature), 0.05)
        st.session_state.temperature = float(temperature)

        max_tokens = st.number_input("max_tokens", min_value=128, max_value=8192, value=int(st.session_state.max_tokens), step=128)
        st.session_state.max_tokens = int(max_tokens)

        st.divider()
        st.markdown("<div class='side-subtitle'>📊 Token 统计（累计）</div>", unsafe_allow_html=True)
        usage: Usage = st.session_state.usage_total
        st.markdown(
            f"""
            <div class='kpi-grid'>
              <div class='kpi'><div class='kpi-label'>prompt</div><div class='kpi-val'>{usage.prompt_tokens}</div></div>
              <div class='kpi'><div class='kpi-label'>completion</div><div class='kpi-val'>{usage.completion_tokens}</div></div>
              <div class='kpi'><div class='kpi-label'>total</div><div class='kpi-val'>{usage.total_tokens}</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("清零统计"):
            st.session_state.usage_total = Usage()
            st.session_state.usage_last = Usage()

        st.divider()
        st.markdown("<div class='side-subtitle'>🔄 单次请求（最近）</div>", unsafe_allow_html=True)
        usage_last: Usage = st.session_state.usage_last
        st.markdown(
            f"""
            <div class='kpi-grid'>
              <div class='kpi'><div class='kpi-label'>prompt</div><div class='kpi-val'>{usage_last.prompt_tokens}</div></div>
              <div class='kpi'><div class='kpi-label'>completion</div><div class='kpi-val'>{usage_last.completion_tokens}</div></div>
              <div class='kpi'><div class='kpi-label'>total</div><div class='kpi-val'>{usage_last.total_tokens}</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    tab1, tab2, tab3, tab4 = st.tabs(["标题生成", "AI 文案/脚本（流式）", "热词云图", "多模态配图"])

    with tab1:
        st.markdown("<div class='card'><div class='card-title'>本地模板标题生成</div>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns([2, 1, 1])
        with col1:
            topic = st.text_input("主题", key="topic_titles")
        with col2:
            style = st.selectbox("风格", ["随机", "共鸣", "干货", "冲突"], index=0)
        with col3:
            count = st.number_input("数量", min_value=1, max_value=50, value=10, step=1)

        if st.button("生成本地标题"):
            if not topic.strip():
                st.warning("请输入主题")
            else:
                lines = generate_local_titles(topic.strip(), style, int(count))
                st.session_state.last_titles = "\n".join(lines)
                _save_txt("titles", topic, style, lines)

        st.text_area("结果", value=st.session_state.last_titles, height=260)
        st.markdown("</div>", unsafe_allow_html=True)

    with tab2:
        st.markdown("<div class='card'><div class='card-title'>AI 生成（支持流式输出）</div>", unsafe_allow_html=True)
        topic2 = st.text_input("主题", key="topic_ai")
        task = st.selectbox("任务类型", ["生成10个爆款标题", "生成100字文案", "生成短视频脚本"], index=0)

        prompt = _build_prompt(task, topic2.strip())
        st.caption(f"Prompt: {prompt}" if prompt else "")

        output_box = st.empty()
        output_box.markdown(_render_white_card(st.session_state.last_ai_output), unsafe_allow_html=True)

        colA, colB = st.columns([1, 1])
        with colA:
            run = st.button("开始生成（流式）", type="primary")
        with colB:
            export = st.button("导出TXT（导出当前输出）")

        if run:
            if not topic2.strip():
                st.warning("请输入主题")
            elif not st.session_state.api_key.strip():
                st.warning("请在侧边栏填写 DeepSeek API Key（不会写入代码）")
            else:
                _run_stream(prompt, task_label=task, topic=topic2.strip(), output_box=output_box)

        if export:
            content = (st.session_state.last_ai_output or "").strip()
            if not content:
                st.warning("当前没有可导出的内容")
            else:
                _save_txt("ai_output", topic2.strip() or "topic", task, content.splitlines())
                st.success("已导出到当前目录 txt 文件")

        with st.expander("查看/复制纯文本（用于粘贴与导出）", expanded=False):
            st.caption("提示：下面代码块右上角自带“复制”按钮。")
            st.code(st.session_state.last_ai_output or "", language="text")
        st.markdown("</div>", unsafe_allow_html=True)

    with tab3:
        st.markdown("<div class='card'><div class='card-title'>热词云图（输入主题自动生成）</div>", unsafe_allow_html=True)
        topic3 = st.text_input("主题", key="topic_wc")
        auto = st.checkbox("主题变化时自动生成", value=True)
        st.caption("默认会调用 AI 生成热词列表（逗号分隔），再渲染词云。")

        font_path = _default_chinese_font()
        st.write(f"- **字体**: {font_path or '自动（可能对中文不友好）'}")

        if auto and topic3.strip():
            _ensure_wordcloud(topic3.strip(), font_path)

        if st.button("生成热词云图"):
            if not topic3.strip():
                st.warning("请输入主题")
            else:
                _ensure_wordcloud(topic3.strip(), font_path)

        if st.session_state.last_wc_fig is not None:
            st.pyplot(st.session_state.last_wc_fig, clear_figure=False)
            st.write("热词：", "、".join(st.session_state.last_wc_words[:40]))
        st.markdown("</div>", unsafe_allow_html=True)

    with tab4:
        st.markdown("<div class='card'><div class='card-title'>多模态配图（Unsplash）</div>", unsafe_allow_html=True)
        topic4 = st.text_input("主题", key="topic_unsplash")
        st.caption("根据输入主题，调用 Unsplash API 搜索相关图片")

        if st.button("匹配配图"):
            if not topic4.strip():
                st.warning("请输入主题")
            elif not st.session_state.unsplash_access_key.strip():
                st.warning("请在侧边栏填写 Unsplash Access Key")
            else:
                try:
                    client = UnsplashClient(access_key=st.session_state.unsplash_access_key)
                    images = client.search_photos(query=topic4.strip(), per_page=9)
                    st.session_state.last_unsplash_images = images
                    st.success(f"成功获取 {len(images)} 张图片")
                except Exception as e:
                    st.error(f"请求失败：{e}")

        if st.session_state.last_unsplash_images:
            cols = st.columns(3)
            for i, image in enumerate(st.session_state.last_unsplash_images):
                with cols[i % 3]:
                    st.image(image.url, use_column_width=True)
                    st.caption(f"摄影师：{image.photographer}")
        st.markdown("</div>", unsafe_allow_html=True)


def _inject_css() -> None:
    st.markdown(
        """
        <style>
          @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&family=Roboto:wght@400;500;700;900&display=swap');
          :root{
            --bg0:#050a1a;
            --bg1:#07133a;
            --bg2:#071b55;
            --neonA:#00e5ff;
            --neonB:#ff2fd6;
            --neonC:#7c4dff;
            --text:#eaf2ff;
            --muted:rgba(234,242,255,.72);
          }
          html, body, [class*="css"]{
            font-family: Inter, Roboto, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", Arial, sans-serif !important;
          }
          .stApp{
            background:
              radial-gradient(1100px 700px at 15% -10%, rgba(0,229,255,.25), transparent 60%),
              radial-gradient(900px 650px at 95% 10%, rgba(255,47,214,.18), transparent 55%),
              radial-gradient(900px 700px at 60% 110%, rgba(124,77,255,.22), transparent 60%),
              linear-gradient(180deg, var(--bg0) 0%, var(--bg1) 45%, var(--bg2) 100%);
          }
          /* subtle grid */
          .stApp::before{
            content:"";
            position: fixed;
            inset: 0;
            pointer-events: none;
            background:
              linear-gradient(rgba(255,255,255,.05) 1px, transparent 1px),
              linear-gradient(90deg, rgba(255,255,255,.04) 1px, transparent 1px);
            background-size: 44px 44px;
            opacity: .22;
            mix-blend-mode: overlay;
          }

          /* full-width banner */
          .banner{
            width: 100%;
            border-radius: 18px;
            border: 1px solid rgba(0,229,255,0.20);
            background: linear-gradient(120deg, rgba(0,229,255,.18), rgba(124,77,255,.14), rgba(255,47,214,.14));
            background-size: 220% 220%;
            animation: bannerShift 8s ease-in-out infinite;
            padding: 14px 16px;
            box-shadow:
              0 0 0 1px rgba(255,47,214,0.10) inset,
              0 18px 44px rgba(0,0,0,.35);
            position: relative;
            overflow: hidden;
            margin-bottom: 12px;
          }
          .banner::after{
            content:"";
            position:absolute;
            inset:-40%;
            background:
              radial-gradient(closest-side, rgba(0,229,255,.30), transparent 70%),
              radial-gradient(closest-side, rgba(255,47,214,.22), transparent 70%);
            filter: blur(18px);
            transform: rotate(12deg);
            opacity: .75;
            pointer-events:none;
          }
          .banner-row{
            display:flex;
            align-items:center;
            justify-content:space-between;
            gap: 12px;
            position: relative;
            z-index: 1;
          }
          .brand{
            display:flex;
            align-items:center;
            gap: 10px;
          }
          .brand-badge{
            width: 40px;
            height: 40px;
            border-radius: 14px;
            background: rgba(255,255,255,0.10);
            border: 1px solid rgba(0,229,255,0.25);
            box-shadow: 0 0 18px rgba(0,229,255,.18);
            display:flex;
            align-items:center;
            justify-content:center;
            font-weight: 900;
            color: rgba(234,242,255,.95);
            letter-spacing: .5px;
          }
          .brand-title{
            font-weight: 900;
            font-size: 15px;
            color: rgba(234,242,255,.96);
            letter-spacing: .6px;
            text-transform: uppercase;
          }
          .brand-sub{
            margin-top: 2px;
            font-size: 12px;
            color: rgba(234,242,255,.75);
          }
          .banner-tag{
            font-size: 12px;
            color: rgba(234,242,255,.82);
            border: 1px solid rgba(255,255,255,.14);
            background: rgba(0,0,0,.14);
            padding: 6px 10px;
            border-radius: 999px;
            backdrop-filter: blur(10px);
            box-shadow: 0 0 0 1px rgba(0,229,255,.08) inset;
            white-space: nowrap;
          }
          @keyframes bannerShift{
            0%{ background-position: 0% 50%; }
            50%{ background-position: 100% 50%; }
            100%{ background-position: 0% 50%; }
          }

          [data-testid="stSidebar"]{
            background:
              radial-gradient(600px 420px at 20% 0%, rgba(0,229,255,.18), transparent 55%),
              linear-gradient(180deg, rgba(7,10,26,.92), rgba(7,19,58,.92));
            border-right: 1px solid rgba(0,229,255,0.18);
            box-shadow: 0 0 0 1px rgba(255,47,214,0.08) inset;
          }

          .app-title{
            font-size: 30px;
            font-weight: 900;
            letter-spacing: .6px;
            color: var(--text);
            margin: 6px 0 2px 0;
            text-shadow:
              0 0 14px rgba(0,229,255,.22),
              0 0 22px rgba(255,47,214,.16);
          }
          .stCaption{ color: var(--muted) !important; }
          .side-title{ font-size: 18px; font-weight: 800; color: var(--text); margin-bottom: 8px; }
          .side-subtitle{ font-size: 14px; font-weight: 800; color: rgba(234,242,255,.92); margin: 10px 0 6px 0; }

          .card{
            background: rgba(255,255,255,0.05);
            border: 1px solid rgba(0,229,255,0.18);
            border-radius: 18px;
            padding: 16px 16px 10px 16px;
            box-shadow:
              0 0 0 1px rgba(255,47,214,0.10) inset,
              0 10px 30px rgba(0,0,0,.35);
          }
          .card-title{
            font-size: 16px; font-weight: 800;
            color: rgba(234,242,255,.95);
            margin-bottom: 8px;
          }
          .kpi-grid{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 6px 0 8px 0; }
          .kpi{
            background: rgba(255,255,255,0.06);
            border: 1px solid rgba(0,229,255,0.18);
            border-radius: 14px;
            padding: 10px 10px 8px 10px;
          }
          .kpi-label{ font-size: 11px; color: rgba(234,242,255,.72); }
          .kpi-val{
            font-size: 18px;
            font-weight: 900;
            color: #ffffff;
            margin-top: 2px;
            text-shadow: 0 0 16px rgba(0,229,255,.22);
          }

          /* buttons: rounded + hover glow */
          .stButton > button{
            border-radius: 14px !important;
            border: 1px solid rgba(0,229,255,.40) !important;
            background: linear-gradient(135deg, rgba(0,229,255,.16), rgba(255,47,214,.12)) !important;
            color: var(--text) !important;
            font-weight: 800 !important;
            transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease, filter .18s ease;
            box-shadow:
              0 0 0 1px rgba(255,47,214,.10) inset,
              0 10px 26px rgba(0,0,0,.32);
          }
          .stButton > button:hover{
            transform: translateY(-1px);
            border-color: rgba(255,47,214,.55) !important;
            filter: brightness(1.08);
            box-shadow:
              0 0 0 1px rgba(0,229,255,.25) inset,
              0 0 18px rgba(0,229,255,.22),
              0 0 22px rgba(255,47,214,.16),
              0 14px 34px rgba(0,0,0,.40);
          }

          /* inputs */
          .stTextInput input, .stNumberInput input{
            background: rgba(255,255,255,0.06) !important;
            border: 1px solid rgba(0,229,255,0.18) !important;
            color: rgba(234,242,255,0.95) !important;
            border-radius: 12px !important;
          }
          .stTextInput input:focus, .stNumberInput input:focus{
            box-shadow: 0 0 0 3px rgba(0,229,255,.18) !important;
            border-color: rgba(0,229,255,.45) !important;
          }

          /* OUTPUT: white card container for generated copy */
          div[data-testid="stTextArea"] textarea{
            background: #ffffff !important;
            color: #0a1635 !important;
            border: 1px solid rgba(10,22,53,0.16) !important;
            border-radius: 16px !important;
            box-shadow:
              0 10px 30px rgba(0,0,0,.18),
              0 0 0 1px rgba(0,229,255,.12) inset;
          }
          div[data-testid="stTextArea"] label{
            color: rgba(234,242,255,.90) !important;
            font-weight: 800 !important;
          }

          /* streaming output white card */
          .white-card{
            background: #ffffff;
            color: #0a1635;
            border-radius: 18px;
            border: 1px solid rgba(10,22,53,0.14);
            box-shadow:
              0 12px 34px rgba(0,0,0,.18),
              0 0 0 1px rgba(0,229,255,.12) inset;
            padding: 14px 16px;
            min-height: 360px;
            line-height: 1.65;
            overflow-wrap: anywhere;
          }

          .stSelectbox div[data-baseweb="select"] > div{
            background: rgba(255,255,255,0.06) !important;
            border: 1px solid rgba(0,229,255,0.18) !important;
            color: rgba(234,242,255,0.95) !important;
            border-radius: 12px !important;
          }
          /* tabs */
          button[role="tab"]{
            color: rgba(234,242,255,.72) !important;
            border-radius: 999px !important;
          }
          button[role="tab"][aria-selected="true"]{
            color: #ffffff !important;
            text-shadow: 0 0 14px rgba(0,229,255,.22);
          }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_banner(title: str) -> str:
    return f"""
    <div class="banner">
      <div class="banner-row">
        <div class="brand">
          <div class="brand-badge">AI</div>
          <div>
            <div class="brand-title">{title}</div>
            <div class="brand-sub">Midnight Blue · Stream · Tokens · WordCloud</div>
          </div>
        </div>
        <div class="banner-tag">⚡ High-Tech UI</div>
      </div>
    </div>
    """


def _init_state() -> None:
    st.session_state.setdefault("api_key", "")
    st.session_state.setdefault("unsplash_access_key", "")
    st.session_state.setdefault("model", DEFAULT_MODEL)
    st.session_state.setdefault("temperature", 0.7)
    st.session_state.setdefault("max_tokens", 1024)
    st.session_state.setdefault("usage_total", Usage())
    st.session_state.setdefault("usage_last", Usage())
    st.session_state.setdefault("last_titles", "")
    st.session_state.setdefault("last_ai_output", "")
    st.session_state.setdefault("last_wc_topic", "")
    st.session_state.setdefault("last_wc_words", [])
    st.session_state.setdefault("last_wc_fig", None)
    st.session_state.setdefault("last_unsplash_images", [])


def _build_prompt(task: str, topic: str) -> str:
    if not topic:
        return ""
    if task == "生成10个爆款标题":
        return f"帮我生成10个关于《{topic}》的爆款标题，编号输出。"
    if task == "生成100字文案":
        return f"写一篇关于《{topic}》的自媒体短文案，约100字，吸引人，直接输出正文。"
    if task == "生成短视频脚本":
        return f"帮我写一个关于《{topic}》的短视频脚本，包含开头、中间、结尾，结构清晰。"
    return f"围绕《{topic}》输出内容。"


def _run_stream(prompt: str, *, task_label: str, topic: str, output_box) -> None:
    client = DeepSeekClient(api_key=st.session_state.api_key)
    buf = ""
    final_usage: Optional[Usage] = None

    try:
        for delta, usage in client.chat_completions_stream(
            model=st.session_state.model,
            user_content=prompt,
            temperature=st.session_state.temperature,
            max_tokens=st.session_state.max_tokens,
        ):
            if delta:
                buf += delta
                output_box.markdown(_render_white_card(buf), unsafe_allow_html=True)
            if usage is not None:
                final_usage = usage
    except Exception as e:
        st.error(f"请求失败：{e}")
        return

    st.session_state.last_ai_output = buf
    if final_usage:
        st.session_state.usage_last = final_usage
        st.session_state.usage_total = _merge_usage(st.session_state.usage_total, final_usage)
        _save_txt("ai_stream", topic, task_label, buf.splitlines(), extra_usage=final_usage)


def _merge_usage(total: Usage, inc: Usage) -> Usage:
    return Usage(
        prompt_tokens=total.prompt_tokens + inc.prompt_tokens,
        completion_tokens=total.completion_tokens + inc.completion_tokens,
        total_tokens=total.total_tokens + inc.total_tokens,
    )


def _ensure_wordcloud(topic: str, font_path: Optional[str]) -> None:
    if topic == st.session_state.last_wc_topic and st.session_state.last_wc_fig is not None:
        return

    keywords = ""
    if st.session_state.api_key.strip():
        try:
            keywords = _get_keywords_from_ai(topic)
        except Exception:
            keywords = ""

    if not keywords:
        keywords = f"{topic},爆款,标题,文案,脚本,方法,技巧,避坑,案例,工具,模板,增长,转化,流量"

    res = make_wordcloud_from_topic(topic=topic, keywords_csv=keywords, font_path=font_path)
    st.session_state.last_wc_topic = topic
    st.session_state.last_wc_words = res.words
    st.session_state.last_wc_fig = res.fig


def _get_keywords_from_ai(topic: str) -> str:
    client = DeepSeekClient(api_key=st.session_state.api_key)
    prompt = f"请输出与《{topic}》强相关的30个中文热词，用逗号分隔，只输出热词列表，不要解释。"
    buf = ""
    final_usage: Optional[Usage] = None
    for delta, usage in client.chat_completions_stream(
        model=st.session_state.model,
        user_content=prompt,
        temperature=0.7,
        max_tokens=256,
    ):
        buf += delta
        if usage is not None:
            final_usage = usage
    if final_usage:
        st.session_state.usage_total = _merge_usage(st.session_state.usage_total, final_usage)
    return buf.strip()


def _save_txt(prefix: str, topic: str, style_or_task: str, lines, extra_usage: Optional[Usage] = None) -> None:
    now = datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    fname = f"{prefix}_{now.strftime('%Y%m%d_%H%M%S')}.txt"
    path = Path.cwd() / fname

    content_lines = [
        f"主题：{topic}",
        f"类型：{style_or_task}",
        "-" * 32,
    ]
    content_lines.extend(list(lines))
    content_lines.append("-" * 32)
    if extra_usage:
        content_lines.append(f"usage.prompt_tokens={extra_usage.prompt_tokens}")
        content_lines.append(f"usage.completion_tokens={extra_usage.completion_tokens}")
        content_lines.append(f"usage.total_tokens={extra_usage.total_tokens}")
    content_lines.append(f"生成时间：{now_str}")

    path.write_text("\n".join(content_lines), encoding="utf-8")


def _default_chinese_font() -> Optional[str]:
    # Windows 常见字体
    candidates = [
        r"C:\Windows\Fonts\msyh.ttc",  # 微软雅黑
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",  # 黑体
        r"C:\Windows\Fonts\simsun.ttc",  # 宋体
    ]
    for p in candidates:
        if Path(p).exists():
            return p
    return None


def _render_white_card(text: str) -> str:
    safe = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe = safe.replace("\n", "<br/>")
    if not safe.strip():
        safe = "<span style='color: rgba(10,22,53,.55)'>这里会实时显示 AI 生成内容（流式输出）…</span>"
    return f"""<div class="white-card">{safe}</div>"""


if __name__ == "__main__":
    main()

