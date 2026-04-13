# CQP MCP Server

基于 [MCP 协议](https://modelcontextprotocol.io/)的 [CQP](https://cwb.sourceforge.io/) 语料库查询服务器。让任何兼容 MCP 的 AI Agent 能够自主查询、统计和分析标注语料库，实现 **Agent 驱动的语料库语言学研究**。

## 可用语料库

| 语料库 | 词数 | 时间跨度 | 体裁 | POS 标注 |
|--------|------|----------|------|----------|
| **CLMET**（晚期现代英语语料库 3.1） | ~4000万（~3400万非标点） | 1710--1920（3个70年时期） | 叙事小说、叙事非虚构、戏剧、书信、论著等 | Penn Treebank (`pos` + `class`) |
| **GUTENBERGTEST2**（古腾堡英语文学） | ~500万 | 跨多个世纪 | 13个类别（神话、宗教、政治、诗歌等） | spaCy (`pos` + `tag`，含依存关系和NER） |

## 快速接入

1. **获取 Token** -- 发邮件至 `yujia@zisu.edu.cn` 或在本仓库提 issue
2. **在 MCP 客户端中添加配置**（如 `.mcp.json`）：

```json
{
  "mcpServers": {
    "cqp-corpus": {
      "type": "sse",
      "url": "https://corpus.zisu.edu.cn/mcp/sse",
      "headers": {
        "Authorization": "Bearer 你的TOKEN"
      }
    }
  }
}
```

3. 即可查询，无需本地安装。

## 工具一览

| 工具 | 用途 |
|------|------|
| `list_corpora` | 列出所有可用语料库 |
| `corpus_info` | 获取语料库结构 -- 字段名、元数据、POS 标记集、查询示例 |
| `cqp_query` | 索引行检索（KWIC），支持元数据筛选和分页 |
| `cqp_frequency` | 频率统计，支持交叉制表和归一化（每百万词） |
| `cqp_collocation` | 搭配分析（MI、t-score、Dice、log-likelihood） |
| `define_subcorpus` | 定义命名子语料库（保存筛选条件以复用） |
| `list_subcorpora` | 列出已定义的子语料库 |

## 研究工作流

推荐 AI Agent 按以下流程进行语料库研究：

### 1. 了解语料库

```
list_corpora()
corpus_info(corpus="CLMET")
```

务必先调用 `corpus_info` -- 它会告诉你每个语料库的字段名、元数据属性、POS 标记集和查询语法。

### 2. 索引行探索

```
cqp_query(
    query='[word="terribly"] [pos="JJ"]',
    corpus="CLMET",
    max_results=10,
    show_attributes="pos lemma"
)
```

先用少量结果（`max_results=5-10`）看看数据长什么样，再扩大规模。

### 3. 频率统计与对比

```
cqp_frequency(
    query='[word="very"] [pos="JJ"]',
    corpus="CLMET",
    count_by="word",
    anchor="matchend",
    group_by="match text_period",
    normalize=true
)
```

用 `group_by` 按时期、体裁或作者做分布分析。跨子语料库对比时设 `normalize=true`。

### 4. 搭配分析

```
cqp_collocation(
    query='[lemma="make"]',
    corpus="CLMET",
    statistic="t-score",
    window=5
)
```

- **t-score**：高频典型搭配
- **MI**：排他性特征搭配
- **Dice**：平衡度量
- **log-likelihood**：统计显著性检验

### 5. 定义子语料库

```
define_subcorpus(
    name="drama-early",
    corpus="CLMET",
    metadata_filter='match.text_genre="Drama" & match.text_period="1710-1780"',
    description="1710-1780年的戏剧文本"
)

# 后续用 @名称 引用：
cqp_frequency(query='[lemma="shall"]', corpus="CLMET", metadata_filter="@drama-early")
```

## CQP 语法速查

### 词级查询

```cql
[word="running"]              -- 精确词形
[lemma="run"]                 -- 按词元
[pos="JJ"]                    -- 按 POS
[word="very"] [pos="JJ"]      -- 序列：very + 形容词
[lemma="go"] []{0,3} [pos="NN"]  -- go ... 名词，中间0-3个词
"shall" | "will"              -- 可选项
```

### 元数据约束

```cql
-- 查询约束（::）中用点号：
[word="very"] :: match.text_period="1710-1780"
[word="shall"] :: match.text_genre="Drama"

-- group_by 中用空格：
group_by="match text_period"
group_by="match text_genre"
```

### CLMET 元数据

| 属性 | 取值 |
|------|------|
| `text_period` | `1710-1780`、`1780-1850`、`1850-1920` |
| `text_genre` | `Narrative fiction`、`Narrative non-fiction`、`Drama`、`LET`、`Treatise`、`Other` |
| `text_year` | 出版年份 |
| `text_author` | 作者名 |
| `text_gender` | 作者性别 |

### GUTENBERGTEST2 元数据

| 属性 | 取值 |
|------|------|
| `text_period` | `ancient`、`medieval`、`early_modern`、`18C`、`early_19C`、`late_19C`、`early_20C`、`late_20C` |
| `text_category` | `Poetry`、`Politics`、`Religion_Spirituality` 等 |
| `text_author` | 作者名 |
| `s_sentiment` | 句级情感 |
| `s_clause_type` | 句子从句类型 |

## 研究示例：英语强化词历时演变

以下展示了一个完整的研究工作流，使用 CLMET 研究 1710--1920 年间英语强化词（intensifier）的语义演变：

```python
# 1. "terribly" 的频率如何随时间变化？
cqp_frequency(
    query='[word="terribly"]',
    corpus="CLMET",
    group_by="match text_period",
    normalize=true
)

# 2. "terribly + 形容词"（强化词用法）是否相对于 "terribly + 动词"（方式副词用法）增加？
cqp_frequency(query='[word="terribly"] [pos="JJ"]', corpus="CLMET",
              group_by="match text_period", normalize=true)
cqp_frequency(query='[word="terribly"] [class="VERB"]', corpus="CLMET",
              group_by="match text_period", normalize=true)

# 3. "terribly" 在不同时期搭配了哪些形容词？
cqp_collocation(query='[word="terribly"] [pos="JJ"]', corpus="CLMET",
                statistic="t-score", window=1,
                metadata_filter='match.text_period="1710-1780"')
cqp_collocation(query='[word="terribly"] [pos="JJ"]', corpus="CLMET",
                statistic="t-score", window=1,
                metadata_filter='match.text_period="1850-1920"')

# 4. 索引行示例（定性分析）
cqp_query(query='[word="terribly"] [pos="JJ"]', corpus="CLMET",
          metadata_filter='match.text_period="1850-1920"', max_results=20)
```

完整可运行脚本见 `examples/` 目录。

## 自行部署

如需使用自己的 CWB 语料库运行独立实例：

### 前置条件

- Python 3.11+，[uv](https://docs.astral.sh/uv/)
- [CWB](https://cwb.sourceforge.io/)，`cqp` 命令在 PATH 中
- 一个或多个 CWB 索引语料库

### 启动

```bash
uv sync

# STDIO 模式（本地单用户）
python cqp_server.py

# SSE 模式（远程多用户）
MCP_TRANSPORT=sse MCP_AUTH_TOKEN=$(python -c "import secrets; print(secrets.token_urlsafe(32))") python cqp_server.py
```

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `CQP_REGISTRY` | `/data/cqpweb/data/registry` | CWB 注册表目录 |
| `CQP_CORPUS` | `GUTENBERGTEST2` | 默认语料库 |
| `MCP_TRANSPORT` | `stdio` | 传输模式：`stdio` 或 `sse` |
| `FASTMCP_HOST` | `0.0.0.0` | 监听地址（SSE） |
| `FASTMCP_PORT` | `8000` | 监听端口（SSE） |
| `MCP_AUTH_TOKEN` | *(空)* | Bearer Token（SSE） |
| `MCP_AUTH_TOKENS` | *(空)* | 多 Token JSON `{"token": "user_id"}` |

### systemd 服务

```bash
cp deploy/cqp-mcp.service /etc/systemd/system/
cp deploy/env.example /opt/cqp-mcp-server/.env  # 修改为实际值
systemctl enable --now cqp-mcp
```

## 关于

本项目由[浙江外国语学院](https://www.zisu.edu.cn/)（ZISU）开发，是 Agent 驱动语料库语言学研究的一部分，探索 AI Agent 如何自主开展基于语料库的语言研究。

## 引用

如果您在研究中使用了本项目，请引用：

> Jia Yu, Weiwei Yu, Pengfei Xiao, Fukun Xing. *Agent-Driven Corpus Linguistics: A Framework for Autonomous Linguistic Discovery*. arXiv:2604.07189, 2026. [[论文链接]](https://arxiv.org/abs/2604.07189)

```bibtex
@article{yu2026agent,
  title={Agent-Driven Corpus Linguistics: A Framework for Autonomous Linguistic Discovery},
  author={Yu, Jia and Yu, Weiwei and Xiao, Pengfei and Xing, Fukun},
  journal={arXiv preprint arXiv:2604.07189},
  year={2026},
  doi={10.48550/arXiv.2604.07189}
}
```

## 许可证

MIT
