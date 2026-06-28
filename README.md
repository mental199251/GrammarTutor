# GrammarTutor：LLM增强的编译原理助学平台

本项目在作业二、三、四、五、七的基础上完成统一复用与增量改造：

- 复用作业五的Web平台、DFA词法分析器、文法分类、Earley语法树、推导与句柄分析。
- 复用作业七的结构化反馈语言、递归下降Parser、AST和LLM重试思路。
- 新增统一Token/Grammar/AST协议、FIRST/FOLLOW/SELECT、LL(1)分析表、冲突检测、表驱动预测分析和panic-mode。
- 新增文法约束生成、教学型语法诊断、自动修复、AST相似度评分及基础语义分析。

历史作业目录继续保留，用于证明代码演进和复用关系。最终工程代码按题目要求位于：

```text
lexer/    grammar/    parser/    llm/    ui/
```

## 快速启动

环境要求：Python 3.11或更高版本。项目核心不依赖第三方Python包。

```bash
./start.sh
```

浏览器访问：

```text
http://127.0.0.1:8000
```

默认未配置API Key时自动进入离线Mock模式，所有核心算法和演示仍可运行。

## LLM配置

本项目采用代码内持久化配置，直接编辑：

```text
llm/config.py
```

示例：

```python
LLM_MOCK = False
LLM_API_KEY = "你的API Key"
LLM_BASE_URL = "https://api.deepseek.com"
LLM_MODEL = "deepseek-chat"
LLM_TIMEOUT_SECONDS = 60
LLM_CHAT_COMPLETIONS_URL = ""
```

OpenAI-compatible接口默认路径为 `{LLM_BASE_URL}/v1/chat/completions`。如果供应商路径不同，可在
`LLM_CHAT_COMPLETIONS_URL` 中填写完整地址。配置完成后执行 `./start.sh` 即可。

## 主要页面

- 综合工作台：DFA → LL(1) → Parser → AST → Semantic完整流水线。
- DFA词法：Token、非法字符、行列号、终结符映射、DFA状态轨迹。
- 文法实验：0～3型判定、Earley语法树、最左/最右推导、二义性。
- LL(1)与诊断：FIRST/FOLLOW/SELECT、分析表、冲突、分析栈和panic-mode。
- LLM增强：逐Token约束生成与格式自动修复。
- AST评分：学生AST与参考AST的树编辑距离和差异操作。

文法约束采用“文法Token候选生成 → 独立词法校验 → LL(1)分析栈校验
→ 越界候选拒绝重试”的API兼容方案。它不是本地模型BPE logits masking，
README和实验结果中不会将两者混为一谈。

## 兼容旧接口

以下作业五接口继续保留：

```text
GET  /api/grammar/demo
POST /api/classify
POST /api/lexer
POST /api/dfa_lexer
POST /api/handle
POST /api/grammar/analyze
POST /api/grammar/form
```

新增接口：

```text
GET  /api/auth/me
POST /api/auth/register
POST /api/auth/login
POST /api/auth/logout
POST /api/ll1/analyze
POST /api/parser/analyze
POST /api/full-analysis
POST /api/ast/compare
POST /api/semantic/analyze
POST /api/llm/evaluate
POST /api/llm/constrained
POST /api/llm/repair
POST /api/diagnosis/compare
GET  /api/history
```

除 `/api/auth/*` 与 `/api/presets` 外，分析类接口需要登录后的会话 Cookie。

## 文法格式

兼容旧四元组：

```text
Vn={E};Vt={id,+,*};P={E->E + E|E * E|id};S=E
```

推荐使用无分隔符冲突的新格式：

```text
%start Expr
%nonterm Expr Term
%term id + ;

Expr -> Term | Expr + Term
Term -> id
```

## 测试

```bash
python3 -m unittest discover -s tests -v
python3 tests/run_manifest.py
```

实验脚本：

```bash
python3 experiments/run_constraints.py --mode mock
python3 experiments/run_diagnosis.py --mode mock
```

正式对照实验需要先在 `llm/config.py` 中填写真实 API，并确认：

```python
LLM_MOCK = False
LLM_API_KEY = "你的API Key"
```

然后运行：

```bash
python3 experiments/run_constraints.py \
  --mode real \
  --limit 30 \
  --output experiments/results/constraints_real.json

python3 experiments/run_diagnosis.py \
  --mode real \
  --limit 30 \
  --output experiments/results/diagnosis_real.json
```

约束实验记录无约束/约束合规率、提升幅度、耗时和拒绝候选数量。
诊断实验记录错误行、期望Token命中率，并预留人工评价字段。

题目要求的独立测试输入位于：

```text
test_cases/manifest.json
```

共15条，覆盖正确输入、词法错误、语法错误、LL(1)冲突、二义文法、
反馈格式错误、AST差异和语义错误。

## 数据持久化

分析记录自动写入：

```text
data/grammar_tutor.db
```

可通过 `GET /api/history` 查看最近记录。
