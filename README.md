# 私有文档知识库 RAG 问答系统

## 一、项目简介

本项目是一个基于 **Spring Boot + FastAPI + RAG** 的私有文档知识库问答系统。

系统支持用户上传 PDF / Word 文档，将文档内容解析、清洗并构建向量索引。用户可以基于已上传的私有文档进行智能问答，系统会根据检索到的文档片段生成回答，并展示参考来源，帮助用户确认答案来自哪个文件、哪一页以及哪段原文。

本项目不是简单调用 AI 接口，而是围绕“私有文档知识库管理”实现了文档上传、OCR 识别、向量检索、来源追踪、文档删除、知识库重建、聊天记录保存和系统状态检测等完整功能。

---

## 二、项目功能

### 1. 文档上传与解析

系统支持上传以下文件：

- PDF 文档
- Word `.docx` 文档

PDF 支持：

- 普通文字 PDF 文本提取
- 扫描版 PDF OCR 识别
- 文字 + 图片混合页解析
- 按页码范围分段上传，适合长文档处理
- 单页 OCR 失败不影响整份文档上传
- OCR 文本基础清洗，减少断行、空格混乱等问题

Word 支持：

- 正文段落提取
- 表格内容提取

当前暂不支持：

- 老式 `.doc` 文件
- Word 图片中的文字 OCR

---

### 2. 私有知识库管理

系统会为每个上传文档单独生成知识库文件，并记录文档元数据。

支持：

- 查看已上传文档列表
- 删除单个文档
- 删除文档后自动重建向量索引
- 一键清空整个知识库
- 查看当前知识块数量
- 查看当前文档数量

知识库目录结构示例：

```text
python-rag-service/data
├─ uploads
├─ knowledge_docs
└─ documents.json
```

每个文档会对应一个独立的知识库 `.txt` 文件，便于后续删除、重建和管理。

---

### 3. RAG 智能问答

系统采用 RAG 流程：

```text
用户问题
 ↓
向量检索相关文档片段
 ↓
构造 Prompt
 ↓
调用大模型生成回答
 ↓
返回答案和参考来源
```

问答支持：

- 自动选择检索上下文数量
- 简洁回答
- 详细回答
- 全文总结
- OCR 低质量文本容错理解
- 根据文档内容回答，不编造无来源信息

---

### 4. 答案来源追踪

系统回答问题时，会同时返回参考来源，包括：

- 来源文件名
- 页码
- 提取方式
- 原文片段

示例：

```text
参考来源：
📄 操作系统复习资料.pdf
第 3 页｜OCR识别
原文片段：分页存储管理将进程的逻辑地址空间划分为若干页面……
```

该功能可以降低大模型幻觉风险，让回答更可验证。

---

### 5. 前端交互功能

前端页面支持：

- 系统状态检测
- 文档上传
- PDF 分段上传
- 已上传文档列表展示
- 删除单个文档
- 清空知识库
- 文档问答
- 回答来源卡片展示
- 聊天记录本地保存
- 清空聊天记录

系统状态检测包括：

- Python FastAPI 服务状态
- Java Spring Boot 服务状态
- 当前知识库文档数量
- 当前知识块数量

聊天记录目前保存在浏览器 `localStorage` 中，刷新页面后不会丢失。

---

### 6. 一键启动与环境检测

项目提供 Windows 批处理脚本：

```text
check_env.bat      环境检测
start_all.bat      正常启动，带环境提醒
start_fast.bat     快速启动，跳过环境检查
```

其中：

- `check_env.bat`：只检测环境并给出提醒，不自动下载或强制安装。
- `start_all.bat`：启动前先运行环境提醒，再启动项目。
- `start_fast.bat`：跳过环境检测，直接启动项目，适合本机环境已经配置好的情况。

---

## 三、技术栈

### 前端

- HTML
- CSS
- JavaScript
- Fetch API
- localStorage

前端主要负责：

- 文档上传界面
- 文档列表展示
- 文档删除和清空操作
- 问答输入与结果展示
- 参考来源卡片展示
- 系统状态检测
- 聊天记录本地保存

---

### Java 后端

- Spring Boot
- REST API
- HttpURLConnection
- Maven

Java 后端主要负责：

- 接收前端提问请求
- 转发请求到 Python RAG 服务
- 将 Python 返回结果转发给前端

---

### Python 后端

- FastAPI
- Uvicorn
- Pydantic
- FAISS
- Sentence Transformers
- RapidOCR
- ONNX Runtime
- PyMuPDF
- pypdf
- python-docx
- OpenAI SDK
- DeepSeek API

Python 后端主要负责：

- 文档上传
- PDF / Word 解析
- OCR 识别
- 文本清洗
- 向量索引构建
- 语义检索
- Prompt 构造
- 调用大模型生成回答
- 文档管理
- 知识库重建
- 来源追踪数据生成

---

## 四、项目结构

```text
rag-java-python-system
├─ frontend
│  └─ index.html
│
├─ java-backend
│  ├─ pom.xml
│  └─ src
│     └─ main
│        └─ java
│           └─ javabackend
│              ├─ JavaBackendApplication.java
│              └─ AskController.java
│
├─ python-rag-service
│  ├─ app.py
│  ├─ pdf_service.py
│  ├─ vector_store.py
│  ├─ llm.py
│  ├─ requirements.txt
│  ├─ .env
│  └─ data
│     ├─ uploads
│     ├─ knowledge_docs
│     └─ documents.json
│
├─ check_env.bat
├─ check_env.ps1
├─ start_all.bat
├─ start_fast.bat
├─ .gitignore
└─ README.md
```

---

## 五、核心流程

### 1. 文档入库流程

```text
上传 PDF / Word
 ↓
保存原始文件
 ↓
解析文本
 ↓
扫描版 PDF 执行 OCR
 ↓
清洗文本
 ↓
按文档生成独立知识库 txt
 ↓
记录 documents.json
 ↓
重建 FAISS 向量索引
```

---

### 2. 问答流程

```text
前端输入问题
 ↓
Java Spring Boot 接收请求
 ↓
Java 转发给 Python FastAPI
 ↓
Python 执行向量检索
 ↓
构造带来源信息的 Prompt
 ↓
调用 DeepSeek 大模型
 ↓
返回答案 + 来源引用
 ↓
前端展示回答和参考来源卡片
```

---

### 3. 删除文档流程

```text
用户点击删除文档
 ↓
Python 删除原始上传文件
 ↓
删除对应知识库 txt
 ↓
删除 documents.json 中的记录
 ↓
重新构建 FAISS 向量索引
 ↓
前端刷新文档列表和系统状态
```

---

## 六、运行环境

建议环境：

```text
Python 3.10+
Java JDK 17+
Maven Wrapper
Windows 10 / Windows 11
```

---

## 七、配置 DeepSeek API Key

在：

```text
python-rag-service/.env
```

中填写：

```env
DEEPSEEK_API_KEY=你的DeepSeek API Key
```

`.env` 文件不要上传到 GitHub。

---

## 八、安装 Python 依赖

进入 Python 服务目录：

```powershell
cd E:\rag-java-python-system\python-rag-service
```

创建虚拟环境：

```powershell
py -3.13 -m venv .venv
```

激活虚拟环境：

```powershell
.\.venv\Scripts\Activate.ps1
```

安装依赖：

```powershell
python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

如果 PowerShell 不允许激活虚拟环境，可以先执行：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

然后再执行：

```powershell
.\.venv\Scripts\Activate.ps1
```

---

## 九、手动启动项目

### 1. 启动 Python FastAPI 服务

```powershell
cd E:\rag-java-python-system\python-rag-service
.\.venv\Scripts\Activate.ps1
uvicorn app:app --reload
```

启动成功后访问：

```text
http://127.0.0.1:8000/
```

接口文档：

```text
http://127.0.0.1:8000/docs
```

---

### 2. 启动 Java Spring Boot 服务

```powershell
cd E:\rag-java-python-system\java-backend
.\mvnw.cmd spring-boot:run
```

启动成功后访问：

```text
http://localhost:8080/ping
```

如果返回：

```text
Spring Boot 正常运行
```

说明 Java 后端启动成功。

---

### 3. 打开前端页面

直接打开：

```text
frontend/index.html
```

或在浏览器中访问：

```text
file:///E:/rag-java-python-system/frontend/index.html
```

---

## 十、一键启动

### 1. 带环境提醒启动

双击：

```text
start_all.bat
```

该脚本会先执行环境检查，然后启动：

```text
Python FastAPI 服务
Java Spring Boot 服务
前端页面
```

---

### 2. 快速启动

如果环境已经配置完成，可以直接双击：

```text
start_fast.bat
```

该脚本会跳过环境检查，直接启动项目。

---

## 十一、主要接口说明

### 1. 查看系统状态

```http
GET /
```

返回示例：

```json
{
  "msg": "RAG service running",
  "chunk_count": 12
}
```

---

### 2. 上传文档

```http
POST /upload
```

参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| file | file | PDF 或 Word 文档 |
| start_page | int | PDF 起始页，可选 |
| end_page | int | PDF 结束页，可选 |

返回示例：

```json
{
  "message": "文档上传、解析并建立向量索引成功",
  "file_name": "操作系统复习资料.pdf",
  "file_type": "pdf",
  "processed_pages": 5,
  "ocr_pages": 3,
  "mixed_pages": 1,
  "failed_page_count": 0,
  "chunk_count": 18
}
```

---

### 3. 查看已上传文档

```http
GET /documents
```

返回示例：

```json
{
  "documents": [],
  "document_count": 0,
  "chunk_count": 0
}
```

---

### 4. 删除单个文档

```http
DELETE /documents/{doc_id}
```

---

### 5. 清空知识库

```http
DELETE /documents
```

---

### 6. 文档问答

```http
POST /ask
```

请求示例：

```json
{
  "question": "这个文档主要讲了什么？",
  "top_k": 8
}
```

返回示例：

```json
{
  "question": "这个文档主要讲了什么？",
  "top_k": 8,
  "context_count": 8,
  "answer": "根据可识别内容来看，文档主要介绍了……",
  "references": [
    {
      "file_name": "操作系统复习资料.pdf",
      "page": 3,
      "method": "OCR识别",
      "rank": 1,
      "snippet": "分页存储管理将进程的逻辑地址空间划分为若干页面……"
    }
  ]
}
```

---

## 十二、项目亮点

### 1. 多格式文档解析

系统支持 PDF 和 Word 文档解析，并针对 PDF 实现了普通文本提取、OCR 识别和混合页处理。

---

### 2. 长文档分段处理

针对扫描版长 PDF OCR 耗时高、易失败的问题，系统支持按页码范围分段上传，提高长文档处理稳定性。

---

### 3. OCR 容错处理

针对 OCR 文本中可能出现的错别字、断行和空格混乱等问题，系统在入库前进行基础文本清洗，并在 Prompt 中加入 OCR 容错理解策略。

---

### 4. 文档级知识库管理

每个上传文档都会生成独立的知识库文件，支持单个文档删除和知识库重建，避免所有内容混在一起无法管理。

---

### 5. 动态上下文检索

系统根据问题类型自动调整检索上下文数量。普通问题检索较少片段，总结类问题检索更多片段，提高回答完整性。

---

### 6. 答案来源追踪

系统返回回答时同步返回来源文件、页码、提取方式和原文片段，使答案可追溯、可验证。

---

### 7. 前后端分离架构

项目采用前端页面 + Java Spring Boot + Python FastAPI 的多服务架构，职责清晰，便于扩展。

---

### 8. 系统状态检测

前端支持检测 Python RAG 服务、Java Spring Boot 服务和当前知识库状态，便于快速定位服务未启动或连接异常的问题。

---

### 9. 一键启动和环境提醒

项目提供批处理脚本，支持快速启动和环境检查，降低部署和运行门槛。

---

## 十三、当前限制

目前项目仍存在一些限制：

1. Word 文档暂不支持图片 OCR。
2. `.doc` 老式 Word 格式暂不支持，建议转换为 `.docx`。
3. 聊天记录目前保存在浏览器 localStorage 中，换浏览器或清理缓存后会丢失。
4. 当前版本暂未实现用户登录和权限隔离。
5. 当前向量索引存储在内存中，服务重启后会根据知识库文件重新构建。
6. 当前 Java 后端主要负责请求转发，业务核心集中在 Python RAG 服务中。
7. 当前知识库文件存储在本地目录，暂未接入对象存储或数据库。

---

## 十四、后续优化方向

后续可以继续扩展：

- 用户注册登录
- JWT 鉴权
- 多用户私有知识库隔离
- MySQL 存储文档记录和聊天记录
- 后端保存历史问答
- Docker Compose 一键部署
- Word 图片 OCR
- 混合检索：向量检索 + 关键词检索
- 文档处理进度条
- 后台异步任务队列
- 文档处理状态管理
- 管理员后台
- 用户上传容量限制
- 文档分类和标签管理


java-backend/target/
```

注意：`.venv`、`.env`、上传文件和本地知识库文件都不要上传到 GitHub。
