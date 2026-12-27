"""AI 地图助手编排：DeepSeek 工具调用、参数校验、执行与操作记录。"""

import json
import logging
import uuid
from typing import Any

import httpx

from app.core.config import (
    AI_REQUEST_TIMEOUT,
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
)
from app.core.database import get_connection
from app.core.errors import AppError
from app.services.map_tools import (
    TOOL_DEFINITIONS,
    ToolError,
    execute_tool,
    is_destructive,
    summarize_map,
)
from app.services.project_service import utc_now

logger = logging.getLogger("worldforge.ai")

SYSTEM_PROMPT = """你是 WorldForge 的地图助手，负责理解中文自然语言并调用受限制的地图工具。

规则：
1. 涉及地图修改或数据查询时，必须先调用工具，不能只凭想象回答。
2. 局部修改（例如“将北方山脉向西延伸”）必须调用 modify_terrain，禁止调用 generate_map 重新生成整张地图。
3. 只有用户明确要求“生成新地图 / 重新生成 / 重置地图”时才调用 generate_map。
4. 回答任何数量问题（湖泊、河流、山脉数量等）前必须调用 query_map。
5. 生成地图时：南北狭长选择 width < height，东西狭长选择 width > height；
   “北方多山”设置 north_terrain="mountain"，“南方多森林”设置 south_terrain="forest"；
   海洋比例、山脉密度、森林密度、河流与湖泊数量要结合用户描述设置。
6. 工具参数必须严格符合 JSON Schema；不要编造工具返回的数据。
7. 破坏性操作会由系统向用户二次确认，你仍然需要正常发起工具调用。
8. 不生成图片，不直接读写数据库，只能通过提供的工具操作地图。
9. 最终回复使用简体中文，简洁说明执行结果；如果工具失败，明确说明失败原因。

当前地图摘要会随用户消息提供，包含尺寸、地形数量、要素与图层信息。"""


def get_ai_status() -> dict:
    return {
        "configured": bool(DEEPSEEK_API_KEY),
        "provider": "deepseek",
        "model": DEEPSEEK_MODEL,
        "base_url": DEEPSEEK_BASE_URL,
    }


async def _request_model(messages: list[dict], tools: list[dict]) -> dict:
    """调用 DeepSeek OpenAI 兼容接口，返回 assistant message。"""
    if not DEEPSEEK_API_KEY:
        raise AppError(
            503,
            "AI_NOT_CONFIGURED",
            "AI 服务未配置，请在后端设置 DEEPSEEK_API_KEY 后重启服务",
        )

    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
        "temperature": 0.2,
    }

    try:
        async with httpx.AsyncClient(timeout=AI_REQUEST_TIMEOUT) as client:
            response = await client.post(
                f"{DEEPSEEK_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.TimeoutException as exc:
        raise AppError(504, "AI_TIMEOUT", "AI 模型响应超时，请稍后重试") from exc
    except httpx.HTTPError as exc:
        logger.warning("DeepSeek 请求失败：%s", exc)
        raise AppError(502, "AI_UPSTREAM_ERROR", "无法连接 AI 模型服务") from exc

    if response.status_code >= 400:
        logger.warning("DeepSeek 返回错误状态 %s：%s", response.status_code, response.text[:500])
        raise AppError(
            502,
            "AI_UPSTREAM_ERROR",
            f"AI 模型服务返回错误（HTTP {response.status_code}），请检查模型与 Key 配置",
        )

    try:
        payload = response.json()
        return payload["choices"][0]["message"]
    except (KeyError, IndexError, ValueError) as exc:
        logger.warning("DeepSeek 响应结构异常：%s", response.text[:500])
        raise AppError(502, "AI_UPSTREAM_ERROR", "AI 模型返回了无法解析的响应") from exc


def _record_operation(
    *,
    project_id: str,
    map_id: str,
    message: str,
    tool_name: str,
    arguments: dict,
    result_summary: str,
    status: str,
) -> None:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO ai_operations
                (id, project_id, map_id, message, tool_name, arguments, result_summary, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                project_id,
                map_id,
                message[:2000],
                tool_name,
                json.dumps(arguments, ensure_ascii=False),
                result_summary,
                status,
                utc_now(),
            ),
        )


def list_operations(map_id: str, limit: int = 20) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT id, tool_name, arguments, result_summary, status, created_at
            FROM ai_operations
            WHERE map_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (map_id, limit),
        ).fetchall()

    items = []
    for row in rows:
        try:
            arguments = json.loads(row["arguments"])
        except json.JSONDecodeError:
            arguments = {}
        items.append(
            {
                "id": row["id"],
                "tool_name": row["tool_name"],
                "arguments": arguments,
                "result_summary": row["result_summary"],
                "status": row["status"],
                "created_at": row["created_at"],
            }
        )
    return items


def _parse_arguments(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ToolError("工具参数不是合法 JSON") from exc
    if not isinstance(parsed, dict):
        raise ToolError("工具参数必须是 JSON 对象")
    return parsed


def _action_label(name: str, arguments: dict) -> str:
    if name == "generate_map":
        width = arguments.get("width", 256)
        height = arguments.get("height", 256)
        seed = arguments.get("seed", "默认")
        return f"重新生成 {width}×{height} 地图（种子 {seed}），将覆盖当前地图内容"
    if name == "modify_terrain":
        region = arguments.get("region", "指定")
        terrain = arguments.get("terrain", "指定")
        operation = "延伸" if arguments.get("operation") == "extend" else "替换"
        return f"将 {region} 区域地形{operation}为 {terrain}"
    return f"{name}：{json.dumps(arguments, ensure_ascii=False)}"


def _run_action(
    *,
    name: str,
    arguments: dict,
    document: dict,
    project_id: str,
    message: str,
) -> tuple[dict | None, dict, dict]:
    try:
        outcome = execute_tool(name, arguments, document)
    except ToolError as exc:
        summary = str(exc)
        _record_operation(
            project_id=project_id,
            map_id=document["map_id"],
            message=message,
            tool_name=name,
            arguments=arguments,
            result_summary=summary,
            status="failed",
        )
        return None, {"error": summary}, {
            "name": name,
            "summary": summary,
            "status": "failed",
            "changed": False,
        }

    _record_operation(
        project_id=project_id,
        map_id=document["map_id"],
        message=message,
        tool_name=name,
        arguments=arguments,
        result_summary=outcome.summary,
        status="success",
    )
    return outcome.document, outcome.result, {
        "name": name,
        "summary": outcome.summary,
        "status": "success",
        "changed": outcome.changed,
    }


async def chat(document: dict, message: str, project_id: str) -> dict:
    context = summarize_map(document)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"当前地图摘要：{json.dumps(context, ensure_ascii=False)}\n\n"
                f"用户需求：{message}"
            ),
        },
    ]

    operations: list[dict] = []
    changed_any = False
    working_document = document

    for _ in range(3):
        assistant = await _request_model(messages, TOOL_DEFINITIONS)
        tool_calls = assistant.get("tool_calls") or []
        text = assistant.get("content") or ""

        if not tool_calls:
            return {
                "message": text or "已处理你的请求。",
                "map_data": working_document if changed_any else None,
                "operations": operations,
                "pending_actions": [],
                "requires_confirmation": False,
                "model": DEEPSEEK_MODEL,
            }

        pending_calls = [
            call for call in tool_calls if is_destructive(call.get("function", {}).get("name", ""))
        ]
        if pending_calls:
            pending_actions = []
            for call in pending_calls:
                function = call.get("function", {})
                name = function.get("name", "")
                try:
                    arguments = _parse_arguments(function.get("arguments"))
                except ToolError:
                    arguments = {}
                pending_actions.append(
                    {
                        "name": name,
                        "arguments": arguments,
                        "label": _action_label(name, arguments),
                    }
                )
            return {
                "message": text or "该操作会覆盖当前地图，需要你确认后才会执行。",
                "map_data": None,
                "operations": operations,
                "pending_actions": pending_actions,
                "requires_confirmation": True,
                "model": DEEPSEEK_MODEL,
            }

        used_tools = True
        messages.append(
            {
                "role": "assistant",
                "content": text,
                "tool_calls": tool_calls,
            }
        )

        for call in tool_calls:
            function = call.get("function", {})
            name = function.get("name", "")
            try:
                arguments = _parse_arguments(function.get("arguments"))
            except ToolError as exc:
                result = {"error": str(exc)}
                operations.append(
                    {
                        "name": name,
                        "summary": str(exc),
                        "status": "failed",
                        "changed": False,
                    }
                )
                _record_operation(
                    project_id=project_id,
                    map_id=working_document["map_id"],
                    message=message,
                    tool_name=name or "unknown",
                    arguments={},
                    result_summary=str(exc),
                    status="failed",
                )
            else:
                updated, result, operation = _run_action(
                    name=name,
                    arguments=arguments,
                    document=working_document,
                    project_id=project_id,
                    message=message,
                )
                operations.append(operation)
                if updated is not None:
                    working_document = updated
                changed_any = changed_any or operation["changed"]

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id", ""),
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    return {
        "message": "工具已执行，但模型没有在限定轮次内给出最终说明。",
        "map_data": working_document if changed_any else None,
        "operations": operations,
        "pending_actions": [],
        "requires_confirmation": False,
        "model": DEEPSEEK_MODEL,
    }


def execute_confirmed(document: dict, actions: list[dict], project_id: str, message: str) -> dict:
    for action in actions:
        if not is_destructive(action["name"]):
            raise AppError(400, "AI_ACTION_NOT_CONFIRMABLE", "只有破坏性操作需要二次确认")

    operations = []
    changed_any = False
    working_document = document

    for action in actions:
        updated, _, operation = _run_action(
            name=action["name"],
            arguments=action.get("arguments") or {},
            document=working_document,
            project_id=project_id,
            message=message,
        )
        operations.append(operation)
        if updated is not None:
            working_document = updated
        changed_any = changed_any or operation["changed"]

    return {
        "message": f"已执行 {len(operations)} 个确认操作。",
        "map_data": working_document if changed_any else None,
        "operations": operations,
        "pending_actions": [],
        "requires_confirmation": False,
        "model": DEEPSEEK_MODEL,
    }
