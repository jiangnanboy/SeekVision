"""觅影 — L1 单智能体编排器（Function Calling 循环）。

流程：system prompt（注入项目上下文）→ 用户输入 → LLM 决定调用工具 → 执行 → 结果回填
→ 循环直到 LLM 决定结束 → 生成最终中文回答。
"""

import json

from . import llm
from .fast_route import fast_route, format_quick_answer
from .tools import TOOL_SCHEMAS, execute_tool

MAX_STEPS = 8
_TOOL_RESULT_LIMIT = 4000  # 回填给 LLM 的工具结果截断长度，避免超出上下文


def chat(project, files, user_query: str, ctx) -> dict:
    """统一入口：快速路径优先；未配 LLM 时仅走快速路径，配了 LLM 未命中再走 LLM。

    返回 {"answer": str, "tool_calls": list, "llm_used": bool}。
    """
    override = getattr(ctx, "llm_config", None) or {}

    # 1. 快速路径（配不配 key 都先试，省 token、更快）
    fr = fast_route(user_query)
    if fr:
        name, args = fr
        # 几何类任务直接引导到 GUI，不调工具、不编坐标
        if name == "_guide_draw":
            return {"answer": args.get("message", ""), "tool_calls": [], "llm_used": False}
        result = execute_tool(name, args, ctx)
        return {
            "answer": format_quick_answer(name, result),
            "tool_calls": [{"tool": name, "args": args, "result": result}],
            "llm_used": False,
        }

    # 2. 未配 LLM：只能走规则，未命中则给出提示
    if not llm.is_configured(override):
        return {
            "answer": (
                "未配置 LLM，无法理解复杂问题。支持的口令：\n"
                "- 搜索：找 / 搜 / 检索 + 内容（如：找红色的杯子）\n"
                "- 文件：列出文件 / 有哪些文件\n"
                "- 索引：索引状态 / 执行索引\n"
                "- 监控：列出监控\n"
                "分析/监控类任务需要在画面上画线/区域，请到「智能分析」或「实时监控」页操作。\n"
                "点击右上角「⚙️ 配置」填写 LLM Key 后可进行更自然的对话。"
            ),
            "tool_calls": [],
            "llm_used": False,
        }

    # 3. 配了 LLM：走 Function Calling，回答更详细
    result = run(project, files, user_query, ctx, override)
    result["llm_used"] = True
    return result


def _system_prompt(project, files) -> str:
    file_lines = "\n".join(
        f"- id={f.id} {f.filename}（{'视频' if f.file_type == 'video' else '图片'}，"
        f"{'已索引' if f.indexed else '未索引'}）"
        for f in files[:100]
    ) or "（暂无文件）"

    return f"""你是「觅影」智能助手，帮助用户用自然语言检索图片/视频、管理索引、发起智能分析。

项目信息：
- 名称：{project.name}
- 描述：{project.description or '无'}
- 存储引擎：{project.store_type}
- OCR：{'开启' if project.ocr_enabled else '关闭'}
- 多模态模型：{project.multimodal_model or '未配置'}

项目文件列表（file_id 供分析/监控使用）：
{file_lines}

规则：
1. 优先使用工具完成任务；检索类需求先确认项目已索引（用 index_status）。
2. 分析/监控类需求必须先从 list_files 获取确切的 file_id，不要凭空编造。
3. 分析（交通计数/停车/安全区）与实时监控都需要用户在画面上绘制计数线或区域，坐标无法用语言描述。若工具返回 needs_drawing 引导，请直接转达该引导，严禁编造坐标。
4. 用简体中文简洁回答；检索命中时给出文件名、相似度、标签等关键信息。
5. 若工具返回错误或缺少参数，如实告知用户如何解决，不要编造结果。
6. 无法完成的任务，明确说明原因。
"""


def run(project, files, user_query: str, ctx, override: dict = None) -> dict:
    """LLM Function Calling 循环，返回 {answer, tool_calls}。"""
    messages = [
        {"role": "system", "content": _system_prompt(project, files)},
        {"role": "user", "content": user_query},
    ]

    tool_calls_log = []
    for _ in range(MAX_STEPS):
        resp = llm.chat(messages, tools=TOOL_SCHEMAS, override=override)
        msg = resp["choices"][0]["message"]

        if not msg.get("tool_calls"):
            return {
                "answer": msg.get("content") or "",
                "tool_calls": tool_calls_log,
            }

        # 记录 assistant 的 tool_calls 消息
        messages.append({
            "role": "assistant",
            "content": msg.get("content"),
            "tool_calls": msg["tool_calls"],
        })

        for tc in msg["tool_calls"]:
            name = tc["function"]["name"]
            try:
                args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                args = {}
            result = execute_tool(name, args, ctx)
            tool_calls_log.append({"tool": name, "args": args, "result": result})
            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": json.dumps(result, ensure_ascii=False)[:_TOOL_RESULT_LIMIT],
            })

    # 步数耗尽，再请求一次最终回答（不带 tools）
    try:
        resp = llm.chat(messages, override=override)
        answer = resp["choices"][0]["message"].get("content") or ""
    except Exception:
        answer = "（助手已达到最大推理步数，请换一种问法）"
    return {"answer": answer, "tool_calls": tool_calls_log}
