"""觅影 — 快速路径：无 LLM 时的规则路由。

把用户输入用关键词/正则直接映射到工具调用，作为「可配可不配 LLM」的兜底：
不配 key 时完全靠这里；配了 key 时也优先走这里（省 token、更快），
匹配不上再交给 LLM 生成详细回答。
"""

import json
import re


def fast_route(message: str):
    """返回 (tool_name, args) 或 None。"""
    if not message or not message.strip():
        return None
    low = message.strip().lower()

    # 1. 索引状态（需先于"索引"匹配）
    if re.search(r'(索引|index).{0,6}(状态|进度|情况|怎么样|如何)|(状态|进度).{0,4}(索引|index)', low):
        return ("index_status", {})

    # 2. 列出文件
    if re.search(r'(有哪些|列出|所有).{0,4}(文件|视频|图片)|(文件|视频|图片).{0,4}(列表|有哪些)|几个文件|多少文件', low):
        return ("list_files", {})

    # 3. 活动监控会话列表
    if re.search(r'(监控|会话).{0,4}(列表|有哪些|状态|情况|几个)|实时监控|有哪些监控', low):
        return ("list_monitors", {})

    # 4. 执行索引（排除状态/进度语义）
    if re.search(r'(索引|index|建立索引|帮我.*索)', low) and not re.search(r'(状态|进度|情况)', low):
        return ("run_index", {})

    # 5. 搜索（"找/搜/检索/查 + 内容"）
    m = re.search(r'(?:找|搜|检索|查|看看|有没有|帮我找|find|search)[:：\s，,。]*(.+)', low)
    if m and m.group(1).strip():
        return ("search_text", {"query": m.group(1).strip()})

    # 6. 分析/监控（需画线/区域）→ 引导到 GUI，不尝试代劳
    if re.search(r'(分析|交通|停车|安全区|告警|计数|流量|监控)', low):
        return ("_guide_draw", {
            "message": (
                "分析/监控类任务需要在画面上画计数线或区域（坐标无法用文字描述）。"
                "请到「智能分析」或「实时监控」页选择视频后，点击「绘制线/区域」进行绘制，画完再开始。"
            ),
        })

    return None


def format_quick_answer(name: str, result: dict) -> str:
    """把工具结果转成人类可读的中文回答（无 LLM 时用）。"""
    if result.get("needs_drawing") and result.get("message"):
        return result["message"]
    if not result.get("ok") and result.get("error"):
        return f"执行失败：{result['error']}"

    if name == "search_text":
        if result.get("message"):
            return result["message"]
        n = result.get("count", 0)
        if n == 0:
            return "没有找到匹配结果"
        lines = [f"共 {n} 条结果："]
        for r in result.get("results", []):
            score = (r.get("score", 0) or 0) * 100
            label = f"（{r['label']}）" if r.get("label") else ""
            ts = f" 时间 {r['timestamp']}" if r.get("timestamp") else ""
            lines.append(f"- {r['filename']} 相似度 {score:.1f}%{label}{ts}")
        return "\n".join(lines)

    if name == "list_files":
        files = result.get("files", [])
        if not files:
            return "项目还没有文件，请先上传"
        return "项目文件：\n" + "\n".join(
            f"- id={f['id']} {f['filename']}（{'视频' if f['type'] == 'video' else '图片'}，"
            f"{'已索引' if f['indexed'] else '未索引'}）"
            for f in files
        )

    if name == "index_status":
        return (f"索引状态：共 {result.get('total_files', 0)} 个文件，"
                f"已索引 {result.get('indexed_files', 0)} 个，"
                f"未索引 {result.get('unindexed_files', 0)} 个，"
                f"检测区域 {result.get('regions', 0)} 个")

    if name == "run_index":
        return result.get("message") or f"索引已启动，待索引 {result.get('pending_files', 0)} 个文件"

    if name == "list_monitors":
        sessions = result.get("sessions", [])
        if not sessions:
            return "当前没有运行中的实时监控会话"
        return "活动监控会话：\n" + "\n".join(
            f"- #{s.get('session_id', '')[:6]} {s.get('kind', '')}（状态 {s.get('status', '')}）"
            for s in sessions
        )

    if name == "get_monitor_stats":
        st = result.get("stats", {})
        sid = str(st.get("session_id", ""))[:6]
        return (f"监控 #{sid} 状态：{st.get('status')}，"
                f"处理 {st.get('fps', 0)} 帧/秒，"
                f"已处理 {st.get('frames', 0)} 帧，事件 {len(st.get('events', []))} 条")

    if name == "stop_monitor":
        return result.get("message") or "监控已停止"

    if name == "start_monitor":
        return result.get("message") or f"监控已启动 #{result.get('session_id', '')[:6]}"

    if name == "get_analysis_job":
        job = result.get("job", {})
        return f"分析任务状态：{job.get('status')}"

    if name in ("analyze_traffic", "analyze_parking", "analyze_zone"):
        return result.get("message") or f"分析已启动 #{result.get('job_id', '')[:6]}"

    return json.dumps(result, ensure_ascii=False)
