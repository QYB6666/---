# DocuSmart — 智能文档理解与多源数据融合系统

基于大语言模型（LLM）的文档理解与多源数据融合系统，面向企业办公自动化场景，实现从非结构化文档到结构化数据的智能转化。

## 功能模块

### 1. 文档智能操作交互模块
- 自然语言问答界面（聊天模式）
- 根据已提取的文档数据智能回答用户问题
- 支持跨文档的信息检索与综合分析

### 2. 非结构化文档信息提取模块
- 支持文档格式：`.docx`、`.xlsx`、`.md`、`.txt`
- 基于 LLM 的深度语义理解与关键信息提取
- 自动识别：人名、日期、金额、地址、机构名称、关键数值
- 提取结果自动入库（SQLite），支持查看与管理

### 3. 表格自定义数据填写模块
- 支持 Word（`.docx`）与 Excel（`.xlsx`）模板
- 模板使用 `{{字段名}}` 占位符语法
- LLM 智能匹配数据库内容与模板字段
- 自动生成填写完成的文档供下载

## 快速启动

### 环境要求
- Python 3.8+

### 安装依赖

```bash
cd docusmart
pip install -r requirements.txt
```

### 配置（可选）

通过环境变量配置 LLM API（不配置时系统以演示模式运行）：

```bash
export LLM_API_KEY=your_api_key         # LLM API 密钥
export LLM_BASE_URL=https://api.openai.com/v1  # API 地址（默认 OpenAI）
export LLM_MODEL=gpt-4o-mini            # 模型名称
```

支持任何 OpenAI 兼容接口，例如 DeepSeek、通义千问、月之暗面等。

### 启动服务

```bash
cd docusmart
python app.py
```

浏览器访问：http://localhost:5000

## 使用说明

### 文档上传与信息提取
1. 点击「文档上传」标签页
2. 拖拽或选择文档文件（支持 docx/xlsx/md/txt）
3. 点击「开始提取」，系统自动提取关键信息并存入数据库
4. 提取结果以卡片形式展示实体、关键字段和摘要

### 数据查看与管理
1. 点击「数据查看」标签页
2. 查看已上传的所有文档列表
3. 点击「查看数据」展开某文档的提取详情
4. 支持删除文档及其关联提取数据

### 模板自动填写
1. 准备模板文件（Word 或 Excel），在需要填写的位置使用 `{{字段名}}` 占位符
2. 点击「表格填写」标签页，上传模板
3. 点击「自动填写」，系统从数据库中匹配数据并填写
4. 下载填写完成的文件

### 智能查询
1. 点击「智能查询」标签页
2. 在输入框中用自然语言提问
3. AI 根据已提取的文档数据进行回答

## 模板占位符示例

**Word 模板（.docx）：**
```
姓名：{{姓名}}
日期：{{日期}}
金额：{{金额}}
地址：{{地址}}
```

**Excel 模板（.xlsx）：**
在单元格中填入 `{{姓名}}`、`{{日期}}` 等占位符，系统将自动替换为提取的数据。

## 技术架构

| 组件 | 技术选型 |
|------|---------|
| Web 框架 | Flask 3.x |
| LLM 客户端 | OpenAI Python SDK（兼容各类国产模型） |
| 文档解析 | python-docx（Word）、openpyxl（Excel） |
| 数据库 | SQLite（内置，无需额外安装） |
| 前端 | 原生 HTML/CSS/JS（无外部依赖） |

## 性能指标

- 文档提取响应时间：< 90 秒/文档（取决于 LLM API 速度）
- 信息提取准确率：> 80%（配置高质量 LLM 后）
- 支持最大文件：50MB/文件

## 项目结构

```
docusmart/
├── app.py                   # Flask 应用入口（7 个 API 路由）
├── config.py                # 全局配置（API 密钥、路径、参数）
├── requirements.txt          # Python 依赖
├── modules/
│   ├── document_parser.py   # 文档解析（docx/xlsx/md/txt → 文本）
│   ├── llm_client.py        # LLM API 客户端（含演示模式）
│   ├── database.py          # SQLite 数据库操作
│   ├── extractor.py         # 文档信息提取流水线
│   └── template_filler.py   # 模板自动填写
├── templates/
│   └── index.html           # 单页应用主界面（4 个功能标签）
├── static/
│   ├── css/style.css        # 现代化 UI 样式
│   └── js/app.js            # 前端交互逻辑
└── data/                    # 运行时数据目录（自动创建）
    ├── docusmart.db         # SQLite 数据库
    └── uploads/             # 上传文件存储
        └── filled/          # 已填写的模板文件
```
