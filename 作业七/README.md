# EduAssist LLM 输出语法分析器

本目录为编译原理第七次作业提交内容，主题是为教育场景中的大模型批改反馈设计 LL(1) 文法，并实现递归下降语法分析器。

## 文件说明

- `report.docx`：实验报告，包含文法设计、FIRST/FOLLOW 集、预测分析表、Parser 实现说明、端到端系统设计和教育场景分析。
- `edu_parser.py`：词法器、递归下降 Parser、AST 结构、错误处理和结构化字典转换。
- `evaluate.py`：Prompt 设计、OpenAI-compatible API 调用、Parser 集成和一次重试逻辑。
- `test_cases/`：测试输入文本，包含正确输入、错误输入、容错格式输入和 LLM 输出样例。

## 任务二：运行 Parser 示例

```bash
python3 edu_parser.py
```

该命令会解析内置示例，打印 AST 树形结构和结构化 JSON。

## 验证测试样例

可以在 Python 交互或脚本中调用：

```bash
python3 - <<'PY'
from pathlib import Path
from edu_parser import parse_text, ast_to_dict

for path in sorted(Path("test_cases").glob("valid*.txt")):
    ast = parse_text(path.read_text(encoding="utf-8"))
    print(path.name, ast_to_dict(ast))
PY
```

错误样例会抛出 `ParseError`，错误信息包含行号、列号、Token 位置和期望的 Token 类型。

## 任务三：运行端到端脚本

```bash
export LLM_API_KEY="请填写你自己的API Key"
export LLM_BASE_URL="https://api.siliconflow.cn"
export LLM_MODEL="deepseek-ai/DeepSeek-V4-Flash"

python3 evaluate.py --code-file edu_parser.py
```


## 容错支持

Parser 在基础 LL(1) 文法之上实现了两种选做容错：

- `SCORE` 字段后的分号可以省略，但后续必须紧跟 `LEVEL` 字段。
- `ERROR(...)` 中的 `line`、`type`、`msg` 字段允许任意顺序，但三者必须都出现且不能重复。

## 任务三重试逻辑

`evaluate_submission(code_snippet)` 的流程如下：

1. 使用 System Prompt 要求 LLM 只输出 `FEEDBACK { ... }`。
2. 调用 LLM API 得到原始文本。
3. 使用 `edu_parser.py` 进行词法和语法分析。
4. 若 Parser 抛出 `LexError` 或 `ParseError`，自动追加格式错误提示并最多重试一次。
5. 成功后输出包含 `score`、`level`、`comment`、`errors`、`retry_used`、`retry_success`、`raw_output` 的字典。
