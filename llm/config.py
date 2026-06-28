"""Persistent LLM configuration for GrammarTutor.

直接在本文件中填写大模型 API 配置。项目启动时会读取这里的值，
不再要求每次在终端 export 环境变量。

注意：如果要把作业代码提交到公开仓库，不要提交真实 API Key。
"""

# 是否强制使用离线 Mock。提交作业演示真实 API 时设为 False。
LLM_MOCK = False

# 在这里填写你的 API Key。留空时系统会自动退回离线 Mock 模式。
LLM_API_KEY = "sk-d00e0b0a173e45bd9c79c657d4975555"

# OpenAI-compatible 服务地址。DeepSeek 默认如下。
LLM_BASE_URL = "https://api.deepseek.com"

# 模型名称。
LLM_MODEL = "deepseek-v4-flash"

# 请求超时时间，单位秒。
LLM_TIMEOUT_SECONDS = 60

# 默认会拼接为：{LLM_BASE_URL}/v1/chat/completions。
# 如果你的供应商路径不同，可以在这里写完整地址；留空表示自动拼接。
LLM_CHAT_COMPLETIONS_URL = ""
