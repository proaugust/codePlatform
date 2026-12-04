from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from backend.services import ir
from backend.services.jsonutil import extract_json_object
from backend.services.llm import LlmError, chat_completion
from backend.services.platform_prefs import get_max_turns

logger = logging.getLogger(__name__)

RECENT_KEEP = 6  # 压缩后保留的最近原文条数（约 3 轮）
MAX_CHARS = 20000  # 原文过长时强制总结压缩
ELICIT_STATUSES = frozenset({"drafting", "planned", "closed", "concluded", "confirmed"})

# 空消息 / 纯标点 / 常见口头禅：不调 LLM
_USELESS_EXACT = frozenset(
    {
        "嗯",
        "嗯嗯",
        "啊",
        "哦",
        "呃",
        "额",
        "哈",
        "哈哈",
        "嘿嘿",
        "嗨",
        "好",
        "好的",
        "可以",
        "行",
        "是",
        "是的",
        "对",
        "对的",
        "收到",
        "谢谢",
        "感谢",
        "在吗",
        "你好",
        "您好",
        "hello",
        "hi",
        "hey",
        "ok",
        "okay",
        "yes",
        "no",
        "y",
        "n",
        "thx",
        "thanks",
        "test",
        "测试",
        "123",
        "…",
        "...",
        "。。。",
    }
)
_USELESS_RE = re.compile(
    r"^(?:嗯+|啊+|哦+|呃+|额+|哈+|嘿+|嗨+|好的*|ok+|okay|yes+|no+|谢谢+|感谢+|…+|\.+|。+|！+|!+|？+|\?+|～+|~+)$",
    re.IGNORECASE,
)
_HAS_SUBSTANCE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


def _is_useless_message(text: str) -> bool:
    t = text.strip()
    if not t:
        return True
    if len(t) <= 1:
        return True
    if not _HAS_SUBSTANCE.search(t):
        return True
    low = t.lower()
    if low in _USELESS_EXACT or t in _USELESS_EXACT:
        return True
    if _USELESS_RE.fullmatch(t):
        return True
    # 过短且无明显中文词/英文词
    if len(t) < 4 and not re.search(r"[\u4e00-\u9fff]{2,}|[A-Za-z]{3,}", t):
        return True
    return False


class ElicitorError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_session(lang: str) -> dict[str, Any]:
    return {
        "session_id": uuid.uuid4().hex[:12],
        "lang": lang,
        "status": "drafting",
        "messages": [],
        "conclusion": None,
        "rolling_summary": "",
        "plan_ready": False,
        "last_plan": None,
        "created_at": _now(),
        "updated_at": _now(),
        "confirmed_at": None,
        "closed_at": None,
    }


def _user_turn_count(messages: list[dict[str, Any]]) -> int:
    return sum(1 for m in messages if m.get("role") == "user")


def _messages_chars(messages: list[dict[str, Any]]) -> int:
    return sum(len(str(m.get("content") or "")) for m in messages)


def _normalize_session(data: dict[str, Any], lang: str) -> dict[str, Any]:
    data.setdefault("status", "drafting")
    data.setdefault("lang", lang)
    data.setdefault("messages", [])
    data.setdefault("rolling_summary", "")
    data.setdefault("plan_ready", False)
    data.setdefault("last_plan", None)
    data.setdefault("closed_at", None)
    # 旧 confirmed 不再锁死：视为已有计划，可继续聊/再计划/再执行
    if data.get("status") == "confirmed":
        data["status"] = "planned"
        data["plan_ready"] = True
        data["confirmed_at"] = None
    if data.get("status") == "concluded" and data.get("conclusion"):
        # 有结论但未跑计划管线时，仍可聊；执行需再点「分析计划」
        pass
    return data


def get_or_create_elicitation(lang: str) -> dict[str, Any]:
    data = ir.read_elicitation(lang)
    if data and isinstance(data.get("messages"), list):
        return _normalize_session(data, lang)
    data = _new_session(lang)
    ir.write_elicitation(lang, data)
    return data


def _archive_if_needed(lang: str, data: dict[str, Any]) -> None:
    messages = data.get("messages") or []
    summary = str(data.get("rolling_summary") or "").strip()
    conclusion = data.get("conclusion") if isinstance(data.get("conclusion"), dict) else None
    if not messages and not summary and not conclusion:
        return
    sid = str(data.get("session_id") or uuid.uuid4().hex[:12])
    snapshot = dict(data)
    snapshot["session_id"] = sid
    ir.write_session(lang, sid, snapshot)


def _latest_user_directives(data: dict[str, Any] | None, *, limit: int = 5) -> list[str]:
    """提取最近用户原话，作为计划/生成不可忽略的硬需求。"""
    if not data:
        return []
    out: list[str] = []
    for m in reversed(list(data.get("messages") or [])):
        if m.get("role") != "user":
            continue
        text = str(m.get("content") or "").strip()
        if not text:
            continue
        out.append(text)
        if len(out) >= limit:
            break
    out.reverse()
    return out


def conclusion_to_chat_text(conclusion: dict[str, Any], *, task_count: int = 0) -> str:
    """聊天气泡：只留一两句摘要，结构化字段仍写入 docs，不在此展示。"""
    _ = task_count
    summary = str(conclusion.get("summary") or "").strip() or "（见文档）"
    return f"计划已更新：{summary}"


def conclusion_to_spec_text(
    conclusion: dict[str, Any],
    *,
    rolling_summary: str = "",
    user_directives: list[str] | None = None,
) -> str:
    goals = conclusion.get("goals") or []
    scope = conclusion.get("scope") or []
    out_of_scope = conclusion.get("out_of_scope") or []
    nfr = conclusion.get("nfr") or []
    open_q = conclusion.get("open_questions") or []
    lines = [
        "# 需求结论（澄清确认）",
        "",
        "## 摘要",
        str(conclusion.get("summary") or "").strip() or "（无）",
        "",
        "## 目标",
    ]
    lines.extend([f"- {g}" for g in goals] if goals else ["- （无）"])
    lines.extend(["", "## 范围"])
    lines.extend([f"- {s}" for s in scope] if scope else ["- （无）"])
    lines.extend(["", "## 不在范围"])
    lines.extend([f"- {s}" for s in out_of_scope] if out_of_scope else ["- （无）"])
    lines.extend(["", "## 非功能"])
    lines.extend([f"- {s}" for s in nfr] if nfr else ["- （无）"])
    if open_q:
        lines.extend(["", "## 待决问题（确认时已接受）"])
        lines.extend([f"- {q}" for q in open_q])
    if user_directives:
        lines.extend(["", "## 用户硬需求（最高优先级，必须体现在 docs/计划/代码中）"])
        lines.extend([f"- {d}" for d in user_directives])
    if rolling_summary.strip():
        lines.extend(["", "## 会话滚动摘要", rolling_summary.strip()])
    lines.extend(
        [
            "",
            "## 硬约束",
            "- 必须提供 GET /health",
            "- 若工程已存在：默认增量修改，禁止无故改成无关新业务系统",
            "- 用户硬需求中的接口（如 DELETE 图书）必须出现在 API 文档与实现中",
        ]
    )
    return "\n".join(lines) + "\n"


def _chat_system(lang: str) -> str:
    stack = "Java/Spring Boot" if lang == "java" else "Go net/http"
    return (
        "你是需求澄清助手（单窗）。只澄清业务需求，禁止输出代码或文件路径清单。\n"
        f"目标栈：{stack}（可从零生成，也可基于已有工程迭代）。\n"
        "输出 JSON（不要 markdown 代码围栏）：\n"
        "{\n"
        '  "reply": "对用户的下一问或确认（中文，简洁）",\n'
        '  "ready_to_plan": false\n'
        "}\n"
        "规则：\n"
        "- 每次只问 1～2 个关键问题（目标、范围、实体、接口、非功能）。\n"
        "- 信息已够时可 ready_to_plan=true，并在 reply 中提示可点「分析」看建议，或点「执行」改代码。\n"
        "- 不要一次抛出长问卷。\n"
        "- 不要编写或草拟代码。\n"
    )


def _conclude_system(lang: str) -> str:
    stack = "Java/Spring Boot" if lang == "java" else "Go net/http"
    fe_rule = (
        "- java 目标：接口变更（含 DELETE/POST/PATCH）默认须同步配套 Vue 前端操作；"
        "禁止在 out_of_scope 写「不涉及前端」若用户提到前端/页面/选择删除等。\n"
        if lang == "java"
        else "- 除非用户明确只要后端，否则不要把前端写进 out_of_scope。\n"
    )
    return (
        "你是需求澄清总结器。根据对话与历史摘要整理结构化结论，禁止输出代码。\n"
        f"目标栈：{stack}。\n"
        "输出 JSON（不要 markdown 代码围栏）：\n"
        "{\n"
        '  "summary": "一段话摘要",\n'
        '  "goals": ["业务目标"],\n'
        '  "scope": ["范围内功能"],\n'
        '  "out_of_scope": ["明确不做"],\n'
        '  "nfr": ["非功能要求"],\n'
        '  "open_questions": ["仍不清楚但可后续假设的问题"]\n'
        "}\n"
        "规则：\n"
        "- 最近一条用户原话优先级最高：summary/goals/scope 必须直接体现它（例如「增加删除图书接口」）。\n"
        "- 禁止用更早的滚动摘要覆盖/替换用户最新明确需求。\n"
        "- 若已有图书等业务工程，默认增量：补接口/前端操作，不要改成无关新系统。\n"
        f"{fe_rule}"
        "- 信息不足时做合理假设并写入 open_questions；scope 至少 2 条；必须隐含可提供 GET /health。\n"
    )


def _assess_system(lang: str) -> str:
    stack = "Java/Spring Boot" if lang == "java" else "Go net/http"
    return (
        "你是实现前的核对助手。综合多轮对话（不要只看最后一句）和工程扫描，判断能不能直接改代码。"
        "禁止输出代码或文件正文。\n"
        f"目标栈：{stack}。\n"
        "输出 JSON（不要 markdown 代码围栏）：\n"
        "{\n"
        '  "understood": "综合多轮后的需求，一两句",\n'
        '  "suggestion": "建议怎么改：增量或从零，一句",\n'
        '  "choices": [\n'
        '    {"label": "短标题", "detail": "一句差异", "recommended": true}\n'
        "  ],\n"
        '  "block": false,\n'
        '  "block_reason": "",\n'
        '  "summary": "结论摘要",\n'
        '  "goals": ["目标"],\n'
        '  "scope": ["范围内"],\n'
        '  "out_of_scope": [],\n'
        '  "nfr": [],\n'
        '  "open_questions": []\n'
        "}\n"
        "规则：\n"
        "- choices 给 2～4 个做法差异，恰好一个 recommended 为 true。不要写成按钮说明。\n"
        "- block 仅在大出入时为 true：多轮需求互相矛盾且无法合成一个实现；"
        "会替换或删掉用户没点名的现有主业务；目标栈和当前工程不符；"
        "关键实体或动作缺失，猜错会整批接口写错。\n"
        "- 字段是否必填、分页、命名、有合理默认的前端范围：block 为 false，"
        "把假设写进 suggestion 和 open_questions。\n"
        "- 已有工程上意图清楚的增量改动：block 为 false。\n"
        "- block 为 true 时 block_reason 写清冲突的两方。不要写「请再点执行」。\n"
        "- summary/scope 必须体现全部用户原话，不能只用更早摘要覆盖最新一句。\n"
        "- scope 至少 2 条；隐含 GET /health。\n"
    )


def _rollup_system() -> str:
    return (
        "你是会话记忆压缩器。把历史对话压缩成一段中文滚动摘要，保留：目标、范围、"
        "已确认决策、待决问题、与代码改动相关的约定。禁止输出代码。\n"
        "输出 JSON：{\"rolling_summary\": \"...\"}\n"
    )


def _context_block(data: dict[str, Any]) -> str:
    parts: list[str] = []
    directives = _latest_user_directives(data, limit=3)
    if directives:
        parts.append("## 用户硬需求（最高优先级）\n" + "\n".join(f"- {d}" for d in directives))
    summary = str(data.get("rolling_summary") or "").strip()
    if summary:
        parts.append(f"## 历史滚动摘要\n{summary}")
    messages = list(data.get("messages") or [])
    if messages:
        history = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in messages)
        parts.append(f"## 最近对话\n{history}")
    return "\n\n".join(parts) if parts else "（尚无对话）"


def _parse_conclusion(obj: dict[str, Any]) -> dict[str, Any]:
    conclusion = {
        "summary": str(obj.get("summary") or "").strip(),
        "goals": [str(x) for x in (obj.get("goals") or []) if str(x).strip()],
        "scope": [str(x) for x in (obj.get("scope") or []) if str(x).strip()],
        "out_of_scope": [str(x) for x in (obj.get("out_of_scope") or []) if str(x).strip()],
        "nfr": [str(x) for x in (obj.get("nfr") or []) if str(x).strip()],
        "open_questions": [str(x) for x in (obj.get("open_questions") or []) if str(x).strip()],
    }
    if not conclusion["summary"]:
        conclusion["summary"] = "（模型未给出摘要，请补充需求后再次分析计划）"
    if len(conclusion["scope"]) < 1:
        conclusion["scope"] = ["提供基础 REST API 与 GET /health"]
    # 范围已含前端时，去掉 out_of_scope 里的「不涉及前端」
    scope_text = " ".join(conclusion["scope"]) + conclusion["summary"]
    if any(k in scope_text for k in ("前端", "Vue", "页面")):
        conclusion["out_of_scope"] = [
            x
            for x in conclusion["out_of_scope"]
            if "不涉及前端" not in x and "不做前端" not in x and "不含前端" not in x
        ]
    return conclusion


def _merge_conclusion(
    base: dict[str, Any] | None,
    override: dict[str, Any] | None,
) -> dict[str, Any]:
    base = base if isinstance(base, dict) else {}
    if not override:
        return dict(base)
    return {
        "summary": str(override.get("summary", base.get("summary") or "")).strip(),
        "goals": [str(x) for x in (override.get("goals") or base.get("goals") or []) if str(x).strip()],
        "scope": [str(x) for x in (override.get("scope") or base.get("scope") or []) if str(x).strip()],
        "out_of_scope": [
            str(x) for x in (override.get("out_of_scope") or base.get("out_of_scope") or []) if str(x).strip()
        ],
        "nfr": [str(x) for x in (override.get("nfr") or base.get("nfr") or []) if str(x).strip()],
        "open_questions": [
            str(x)
            for x in (override.get("open_questions") or base.get("open_questions") or [])
            if str(x).strip()
        ],
    }


async def _compress_messages(data: dict[str, Any]) -> None:
    """把较旧原文并入 rolling_summary，只留 recent。"""
    messages: list[dict[str, Any]] = list(data.get("messages") or [])
    if len(messages) <= RECENT_KEEP and _messages_chars(messages) < MAX_CHARS:
        return

    older = messages[:-RECENT_KEEP] if len(messages) > RECENT_KEEP else messages
    recent = messages[-RECENT_KEEP:] if len(messages) > RECENT_KEEP else []
    prev = str(data.get("rolling_summary") or "").strip()
    older_text = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in older)
    user_msg = (
        f"## 已有滚动摘要\n{prev or '（无）'}\n\n"
        f"## 待压缩对话\n{older_text}\n\n请输出压缩后的 rolling_summary JSON。"
    )
    try:
        raw = await chat_completion(system=_rollup_system(), user=user_msg)
        obj = extract_json_object(raw)
        rolled = str(obj.get("rolling_summary") or "").strip()
    except (LlmError, ValueError) as e:
        logger.warning("滚动摘要失败，使用截断拼接: %s", e)
        rolled = (prev + "\n" + older_text).strip()[:4000]

    if rolled:
        data["rolling_summary"] = rolled
    data["messages"] = recent if recent else messages[-RECENT_KEEP:]


async def _close_session(lang: str, data: dict[str, Any], *, reason: str) -> dict[str, Any]:
    await _compress_messages(data)
    # 再滚一次：关闭时尽量把剩余 recent 也并进摘要
    messages = list(data.get("messages") or [])
    if messages:
        prev = str(data.get("rolling_summary") or "").strip()
        text = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in messages)
        user_msg = (
            f"## 已有滚动摘要\n{prev or '（无）'}\n\n"
            f"## 关闭前剩余对话\n{text}\n\n请输出最终 rolling_summary JSON。"
        )
        try:
            raw = await chat_completion(system=_rollup_system(), user=user_msg)
            obj = extract_json_object(raw)
            rolled = str(obj.get("rolling_summary") or "").strip()
            if rolled:
                data["rolling_summary"] = rolled
        except (LlmError, ValueError) as e:
            logger.warning("关闭总结失败: %s", e)
            if not prev:
                data["rolling_summary"] = text[:4000]
        # 关闭后只保留摘要 + 极短 recent（空），减少全文堆积
        data["messages"] = []

    data["status"] = "closed"
    data["closed_at"] = _now()
    data["plan_ready"] = False
    data["updated_at"] = _now()
    note = f"会话已关闭并总结（{reason}）。请「新开窗口」继续；历史可从左侧恢复摘要。"
    data.setdefault("messages", [])
    # 给 UI 一条系统提示（存进归档前写一条 assistant）
    data["messages"] = [{"role": "assistant", "content": note, "at": _now(), "mode": "system"}]
    _archive_if_needed(lang, data)
    ir.write_elicitation(lang, data)
    return data


def _ensure_open(data: dict[str, Any]) -> None:
    if (data.get("status") or "") == "closed":
        raise ElicitorError("当前会话已关闭（达上限或已归档），请「新开窗口」或从历史恢复后再聊")


async def send_message(lang: str, content: str) -> dict[str, Any]:
    text = content.strip()
    if not text:
        raise ElicitorError("消息不能为空")
    if _is_useless_message(text):
        raise ElicitorError("请描述具体需求（目标、功能、接口等），无意义短句不会调用模型")

    data = get_or_create_elicitation(lang)
    _ensure_open(data)

    messages: list[dict[str, Any]] = list(data.get("messages") or [])
    if _user_turn_count(messages) >= get_max_turns():
        data = await _close_session(lang, data, reason=f"已达 {get_max_turns()} 轮")
        raise ElicitorError(f"已达最大轮数 {get_max_turns()}，会话已关闭并总结，请新开窗口")

    messages.append({"role": "user", "content": text, "at": _now(), "mode": "chat"})
    data["messages"] = messages
    data["plan_ready"] = False
    data["status"] = "drafting"
    data["updated_at"] = _now()

    if _messages_chars(messages) >= MAX_CHARS:
        await _compress_messages(data)
        messages = list(data.get("messages") or [])

    user_msg = f"{_context_block(data)}\n\n请给出下一句澄清回复（JSON）。"
    try:
        raw = await chat_completion(system=_chat_system(lang), user=user_msg)
        obj = extract_json_object(raw)
        reply = str(obj.get("reply") or "").strip()
        ready = bool(obj.get("ready_to_plan") or obj.get("ready_to_conclude"))
    except (LlmError, ValueError) as e:
        logger.warning("elicit message LLM 失败: %s", e)
        reply = "收到。请补充：核心业务对象、主要操作（增删改查）、以及必须有的接口？"
        ready = _user_turn_count(messages) >= 3

    if not reply:
        reply = "请再描述一下你希望系统完成的核心能力。"

    messages = list(data.get("messages") or [])
    messages.append({"role": "assistant", "content": reply, "at": _now(), "mode": "chat"})
    data["messages"] = messages
    data["updated_at"] = _now()

    turns = _user_turn_count(messages)
    if turns >= get_max_turns():
        data = await _close_session(lang, data, reason=f"已达 {get_max_turns()} 轮")
        return {
            "elicitation": data,
            "reply": reply + f"\n\n（已达 {get_max_turns()} 轮，会话已关闭并总结，请新开窗口）",
            "ready_to_conclude": False,
            "ready_to_plan": False,
            "user_turns": turns,
            "max_turns": get_max_turns(),
            "session_closed": True,
        }

    ir.write_elicitation(lang, data)
    return {
        "elicitation": data,
        "reply": reply,
        "ready_to_conclude": ready,
        "ready_to_plan": ready,
        "user_turns": turns,
        "max_turns": get_max_turns(),
        "session_closed": False,
    }


async def conclude(lang: str) -> dict[str, Any]:
    """兼容旧接口：仅整理结论，不写 docs、不生成代码。"""
    data = get_or_create_elicitation(lang)
    _ensure_open(data)
    messages: list[dict[str, Any]] = list(data.get("messages") or [])
    if not messages and not str(data.get("rolling_summary") or "").strip():
        raise ElicitorError("尚无对话，无法总结")

    user_msg = f"{_context_block(data)}\n\n请输出结论 JSON。"
    try:
        raw = await chat_completion(system=_conclude_system(lang), user=user_msg)
        obj = extract_json_object(raw)
    except (LlmError, ValueError) as e:
        raise ElicitorError(f"总结失败: {e}") from e

    data["conclusion"] = _parse_conclusion(obj)
    data["status"] = "drafting"
    data["plan_ready"] = False
    data["updated_at"] = _now()
    ir.write_elicitation(lang, data)
    return {"elicitation": data}


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "是"}
    return False


def _normalize_choices(raw: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if isinstance(raw, list):
        for choice in raw:
            if isinstance(choice, str) and choice.strip():
                items.append({"label": choice.strip(), "detail": "", "recommended": False})
                continue
            if not isinstance(choice, dict):
                continue
            label = str(choice.get("label") or choice.get("title") or "").strip()
            if not label:
                continue
            items.append(
                {
                    "label": label,
                    "detail": str(choice.get("detail") or "").strip(),
                    "recommended": _as_bool(choice.get("recommended")),
                }
            )
    items = items[:4]
    if not items:
        return items
    recommended = [i for i, item in enumerate(items) if item["recommended"]]
    if not recommended:
        items[0]["recommended"] = True
    else:
        keep = recommended[0]
        for i, item in enumerate(items):
            item["recommended"] = i == keep
    return items


def advice_to_chat_text(assessment: dict[str, Any], *, for_execute: bool) -> str:
    """分析气泡：理解、建议、可选项。执行被拦住时先写冲突，不提示再点一次。"""
    lines: list[str] = []
    if assessment.get("block"):
        if for_execute:
            lines.append("先停一下，还没改代码。多轮对话和现有工程对不上，继续写会整批偏掉。")
        else:
            lines.append("有明显冲突。这次只给出分析，没有改代码。")
        reason = str(assessment.get("block_reason") or "").strip()
        if reason:
            lines.append(f"冲突：{reason}")
    lines.append(f"理解：{assessment.get('understood') or '（无）'}")
    lines.append(f"建议：{assessment.get('suggestion') or '（无）'}")
    choices = assessment.get("choices") or []
    if choices:
        lines.append("可选：")
        for i, choice in enumerate(choices, 1):
            mark = "（推荐）" if choice.get("recommended") else ""
            detail = str(choice.get("detail") or "").strip()
            tail = f" — {detail}" if detail else ""
            lines.append(f"{i}. {mark}{choice.get('label')}{tail}")
    return "\n".join(lines)


def _dialogue_for_assess(data: dict[str, Any]) -> str:
    """滚动摘要 + 多轮原文。过长时丢掉最早的几条，保留最近对话。"""
    directives = _latest_user_directives(data, limit=8)
    summary = str(data.get("rolling_summary") or "").strip()
    kept = list(data.get("messages") or [])
    while len(kept) > 8 and sum(len(str(m.get("content") or "")) for m in kept) > 8000:
        kept = kept[1:]
    parts: list[str] = []
    if directives:
        parts.append("## 用户原话（多轮，后说的优先）\n" + "\n".join(f"- {d}" for d in directives))
    if summary:
        parts.append(f"## 更早对话摘要\n{summary}")
    if kept:
        history = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in kept)
        parts.append(f"## 对话\n{history}")
    return "\n\n".join(parts) if parts else "（尚无对话）"


def _scan_brief(lang: str) -> str:
    """本地扫一眼工程，不写业务代码、不写文档。"""
    from backend.services.structure import scan_project

    scan = scan_project(lang).to_dict()
    lines = [f"lang={scan.get('lang')} has_code={scan.get('has_code')}"]
    apis = scan.get("apis") or []
    if apis:
        lines.append("apis:")
        for api in apis[:20]:
            lines.append(f"- {api.get('method') or '*'} {api.get('path') or '/'}")
    tree = scan.get("tree") or []
    if tree:
        lines.append("tree:")
        lines.extend(f"- {item}" for item in tree[:30])
    notes = scan.get("notes") or []
    if notes:
        lines.append("notes: " + "; ".join(str(note) for note in notes[:6]))
    return "\n".join(lines)[:4000]


async def _append_user_note(lang: str, data: dict[str, Any], content: str | None, *, mode: str) -> dict[str, Any]:
    text = (content or "").strip()
    if text and _is_useless_message(text):
        text = ""
    messages: list[dict[str, Any]] = list(data.get("messages") or [])
    if text:
        if _user_turn_count(messages) >= get_max_turns():
            await _close_session(lang, data, reason=f"已达 {get_max_turns()} 轮")
            raise ElicitorError(f"已达最大轮数 {get_max_turns()}，会话已关闭并总结，请新开窗口")
        messages.append({"role": "user", "content": text, "at": _now(), "mode": mode})
        data["messages"] = messages
    if not messages and not str(data.get("rolling_summary") or "").strip():
        raise ElicitorError("请先描述需求，再点「分析」或「执行」")
    return data


async def _assess(lang: str, data: dict[str, Any]) -> dict[str, Any]:
    """一次模型调用：读多轮对话 + 本地扫描，判断有没有大出入。"""
    user_msg = f"{_dialogue_for_assess(data)}\n\n## 工程扫描（本地，未改代码）\n{_scan_brief(lang)}\n"
    try:
        raw = await chat_completion(system=_assess_system(lang), user=user_msg)
        obj = extract_json_object(raw)
    except (LlmError, ValueError) as e:
        raise ElicitorError(f"核对对话失败: {e}") from e
    if not isinstance(obj, dict):
        raise ElicitorError("核对对话失败: 模型没有返回 JSON 对象")
    if not str(obj.get("summary") or "").strip():
        obj = dict(obj)
        obj["summary"] = str(obj.get("understood") or "").strip()
    conclusion = _parse_conclusion(obj)
    understood = str(obj.get("understood") or conclusion["summary"]).strip()
    suggestion = str(obj.get("suggestion") or "").strip() or understood
    block = _as_bool(obj.get("block"))
    reason = str(obj.get("block_reason") or "").strip()
    if block and not reason:
        reason = "多轮需求或与现有工程不一致，需要先定方向。"
    if not block:
        reason = ""
    logger.info("核对完成 lang=%s block=%s", lang, block)
    return {
        "understood": understood,
        "suggestion": suggestion,
        "choices": _normalize_choices(obj.get("choices")),
        "block": block,
        "block_reason": reason,
        "conclusion": conclusion,
    }


def _advice_analyze(lang: str, summary: str) -> dict[str, Any]:
    from backend.services.analyze import docs_dir

    return {
        "lang": lang,
        "docs_root": str(docs_dir(lang)),
        "files": [],
        "run_state": "ADVICE",
        "plan_approved": False,
        "plan_summary": (summary or "")[:500],
        "task_count": 0,
    }


async def _store_assistant(
    lang: str,
    data: dict[str, Any],
    reply: str,
    *,
    mode: str,
    plan_ready: bool,
    status: str,
) -> dict[str, Any]:
    messages = list(data.get("messages") or [])
    messages.append({"role": "assistant", "content": reply, "at": _now(), "mode": mode})
    data["messages"] = messages
    data["plan_ready"] = plan_ready
    data["status"] = status
    data["updated_at"] = _now()
    await _compress_messages(data)
    if _user_turn_count(list(data.get("messages") or [])) >= get_max_turns():
        ir.write_elicitation(lang, data)
        closed = await _close_session(lang, data, reason=f"已达 {get_max_turns()} 轮")
        return closed
    ir.write_elicitation(lang, data)
    return data


async def _materialize_plan(lang: str, data: dict[str, Any], merged: dict[str, Any]) -> dict[str, Any]:
    """把已核对的结论写成 docs 和 change_plan。不追加确认文案。"""
    from backend.services.analyze import AnalyzeError, analyze_requirements

    data["conclusion"] = merged
    spec_text = conclusion_to_spec_text(
        merged,
        rolling_summary=str(data.get("rolling_summary") or ""),
        user_directives=_latest_user_directives(data),
    )
    try:
        return await analyze_requirements(lang, spec_text)
    except AnalyzeError as e:
        raise ElicitorError(f"分析计划失败: {e}") from e


def _approve_plan_for_execute(lang: str) -> dict[str, Any]:
    """核对已通过且用户点了执行：批准 change_plan，不再停在未批准。"""
    plan = ir.read_change_plan(lang)
    if not plan:
        raise ElicitorError("核对通过，但没有 change_plan，无法生成")
    if not plan.get("approved"):
        plan["approved"] = True
        ir.write_change_plan(lang, plan)
    return plan


async def _finish_advice(lang: str, data: dict[str, Any]) -> dict[str, Any]:
    assessment = await _assess(lang, data)
    data["conclusion"] = assessment["conclusion"]
    reply = advice_to_chat_text(assessment, for_execute=False)
    before = data.get("status")
    data = await _store_assistant(
        lang,
        data,
        reply,
        mode="plan",
        plan_ready=False,
        status="drafting",
    )
    closed = (data.get("status") or "") == "closed" and before != "closed"
    return {
        "elicitation": data,
        "analyze": _advice_analyze(lang, str(assessment.get("understood") or "")),
        "plan_ready": False,
        "session_closed": closed,
    }


async def run_plan(
    lang: str,
    *,
    content: str | None = None,
    conclusion: dict[str, Any] | None = None,
    mode: str = "full",
) -> dict[str, Any]:
    """advice：一次核对，只出建议。full：写 docs/change_plan，不写业务代码。"""
    mode_name = (mode or "full").strip().lower()
    if mode_name not in {"advice", "full"}:
        raise ElicitorError("mode 只能是 advice 或 full")

    data = get_or_create_elicitation(lang)
    _ensure_open(data)
    note = (content or "").strip()
    if note and _is_useless_message(note):
        note = ""
    data = await _append_user_note(lang, data, note, mode="plan")
    ir.write_elicitation(lang, data)
    if mode_name == "advice":
        return await _finish_advice(lang, data)

    existing = data.get("conclusion") if isinstance(data.get("conclusion"), dict) else None
    if conclusion and str(conclusion.get("summary") or "").strip():
        merged = _merge_conclusion(existing or {}, conclusion)
    elif not note and existing and str(existing.get("summary") or "").strip():
        merged = existing
    else:
        user_msg = f"{_context_block(data)}\n\n请输出结论 JSON（用于制定变更计划）。"
        try:
            raw = await chat_completion(system=_conclude_system(lang), user=user_msg)
            obj = extract_json_object(raw)
            merged = _parse_conclusion(obj)
        except (LlmError, ValueError) as e:
            raise ElicitorError(f"分析计划：整理结论失败: {e}") from e

    analyze_result = await _materialize_plan(lang, data, merged)
    plan = ir.read_change_plan(lang) or {}
    last_plan = {
        "summary": str(plan.get("summary") or merged.get("summary") or "").strip(),
        "task_count": len(plan.get("tasks") or []),
        "at": _now(),
    }
    reply = conclusion_to_chat_text(merged, task_count=int(last_plan["task_count"]))
    data["last_plan"] = last_plan
    before = data.get("status")
    data = await _store_assistant(lang, data, reply, mode="plan", plan_ready=True, status="planned")
    closed = (data.get("status") or "") == "closed" and before != "closed"
    return {
        "elicitation": data,
        "analyze": analyze_result,
        "plan_ready": False if closed else True,
        "last_plan": last_plan,
        "session_closed": closed,
    }


async def run_execute(lang: str, content: str | None = None) -> dict[str, Any]:
    """先核对多轮对话。有大出入就停下并写出分析；没有则写文档并生成代码，不插入确认文案。"""
    from backend.services.codegen import CodegenError
    from backend.services.frontend_codegen import FRONTEND_PORT
    from backend.services.orchestrator import OrchestratorError, run_generate
    from backend.services.runtime import kill_port, smoke_after_generate

    data = get_or_create_elicitation(lang)
    _ensure_open(data)
    note = (content or "").strip()
    if note and _is_useless_message(note):
        note = ""
    data = await _append_user_note(lang, data, note, mode="execute")
    ir.write_elicitation(lang, data)
    assessment = await _assess(lang, data)
    if assessment["block"]:
        data["conclusion"] = assessment["conclusion"]
        reply = advice_to_chat_text(assessment, for_execute=True)
        data = await _store_assistant(
            lang,
            data,
            reply,
            mode="plan",
            plan_ready=False,
            status="drafting",
        )
        return {"elicitation": data, "generate": None, "smoke": None, "stopped": True}

    await _materialize_plan(lang, data, assessment["conclusion"])
    plan = _approve_plan_for_execute(lang)
    data["last_plan"] = {
        "summary": str(plan.get("summary") or assessment["conclusion"].get("summary") or "").strip(),
        "task_count": len(plan.get("tasks") or []),
        "at": _now(),
    }

    # 执行前停前端，避免清空 frontend/node_modules 时 WinError 5
    try:
        kill_port(FRONTEND_PORT)
    except Exception as e:
        logger.warning("执行前停止前端端口失败（继续生成）: %s", e)

    try:
        gen = await run_generate(lang, None, use_docs=True)
    except (OrchestratorError, CodegenError) as e:
        raise ElicitorError(f"执行生成失败: {e}") from e

    smoke = smoke_after_generate(lang, plan=plan, endpoints=gen.get("endpoints") or [])
    fe_ok = gen.get("frontend_ok")
    fe_err = str(gen.get("frontend_error") or "").strip()
    reply = (
        f"代码已生成/更新。后端文件 {len(gen.get('files') or [])} 个。"
        + (
            f" 前端：{'成功' if fe_ok else '跳过/失败'}。"
            if gen.get("frontend_port") is not None or fe_ok is not None
            else ""
        )
    )
    if fe_err and not fe_ok:
        reply += f" 前端错误：{fe_err[:200]}。"
    reply += f" 冒烟：{smoke.get('message') or '未执行'}。"
    reply += " 请用「运行」页启动后端/前端；可继续聊天后再次点「执行」。"
    data = await _store_assistant(lang, data, reply, mode="execute", plan_ready=True, status="planned")
    return {"elicitation": data, "generate": gen, "smoke": smoke, "stopped": False}


async def confirm(lang: str, conclusion: dict[str, Any] | None = None) -> dict[str, Any]:
    """兼容旧接口：等同「分析计划」（不生成代码）。"""
    result = await run_plan(lang, conclusion=conclusion)
    return {"elicitation": result["elicitation"], "analyze": result["analyze"]}


async def new_session(lang: str) -> dict[str, Any]:
    current = ir.read_elicitation(lang)
    if current and (
        current.get("messages")
        or current.get("conclusion")
        or str(current.get("rolling_summary") or "").strip()
    ):
        current = _normalize_session(current, lang)
        if (current.get("status") or "") != "closed":
            try:
                await _compress_messages(current)
            except Exception as e:  # noqa: BLE001 — 切换会话不因摘要失败阻断
                logger.warning("新开会话前压缩失败: %s", e)
            current["status"] = "closed"
            current["closed_at"] = _now()
            current["updated_at"] = _now()
        _archive_if_needed(lang, current)
    data = _new_session(lang)
    ir.write_elicitation(lang, data)
    return {"elicitation": data}


def restore_session(lang: str, session_id: str) -> dict[str, Any]:
    snap = ir.read_session(lang, session_id)
    if not snap:
        raise ElicitorError(f"会话不存在: {session_id}")
    current = ir.read_elicitation(lang)
    if current and (
        current.get("messages")
        or current.get("conclusion")
        or str(current.get("rolling_summary") or "").strip()
    ):
        if current.get("session_id") != snap.get("session_id"):
            cur = _normalize_session(dict(current), lang)
            if (cur.get("status") or "") != "closed":
                cur["status"] = "closed"
                cur["closed_at"] = _now()
                cur["updated_at"] = _now()
            _archive_if_needed(lang, cur)
    restored = _normalize_session(dict(snap), lang)
    restored["lang"] = lang
    restored["updated_at"] = _now()
    # 恢复后允许继续：closed/confirmed → drafting/planned
    if restored.get("status") == "closed":
        restored["status"] = "planned" if restored.get("plan_ready") or restored.get("conclusion") else "drafting"
        restored["closed_at"] = None
        # 恢复时以摘要为主；若无 recent 原文，放一条提示
        if not restored.get("messages"):
            summary = str(restored.get("rolling_summary") or "").strip()
            tip = "已从历史恢复。" + (f" 摘要：{summary[:500]}" if summary else " 可继续补充需求后「分析计划」。")
            restored["messages"] = [{"role": "assistant", "content": tip, "at": _now(), "mode": "system"}]
    ir.write_elicitation(lang, restored)
    return {"elicitation": restored}


def list_history(lang: str) -> dict[str, Any]:
    return {"lang": lang, "sessions": ir.list_sessions(lang)}


async def close_current_session(lang: str) -> dict[str, Any]:
    data = get_or_create_elicitation(lang)
    if (data.get("status") or "") == "closed":
        return {"elicitation": data}
    data = await _close_session(lang, data, reason="用户手动关闭")
    return {"elicitation": data}


def delete_history_session(lang: str, session_id: str) -> dict[str, Any]:
    ok = ir.delete_session(lang, session_id)
    if not ok:
        raise ElicitorError(f"会话不存在: {session_id}")
    return {"lang": lang, "session_id": session_id, "deleted": True}
