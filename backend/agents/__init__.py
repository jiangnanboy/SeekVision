"""觅影 — 智能体层（L1 单智能体 + 工具调用）。

按 docs/agent-system-design.md 的 L1 方案实现：单个 LLM 编排器 + Function Calling，
把 videorag/analytics 的现有函数薄封装为 Tool，不重写底层逻辑。
"""
