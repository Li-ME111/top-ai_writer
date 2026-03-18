## AI爆款内容生成系统（Streamlit Web版）

### 运行方式

1. 安装依赖

```bash
python -m pip install -r requirements.txt
```

2. 启动

```bash
streamlit run app.py
```

### 功能

- **标题生成**：本地模板（共鸣/干货/冲突/随机）
- **AI 文案/脚本（流式）**：DeepSeek 流式输出 + 侧边栏累计 token 统计
- **热词云图**：输入主题后自动生成热词词云（优先调用 AI 生成热词列表）

### API Key

- 推荐在侧边栏直接填写（不会写入代码）
- 旧版 `tkinter` 脚本会从环境变量读取：`DEEPSEEK_API_KEY`

