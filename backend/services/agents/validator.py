from __future__ import annotations

import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from backend.core.config import settings
from backend.services import ir

logger = logging.getLogger(__name__)

# go build / javac 风格：path:line: 或 path:line:col:
_ERR_PATH_RE = re.compile(
    r"(?P<path>(?:[A-Za-z]:)?[\w./\\-]+\.(?:go|java)):\d+(?::\d+)?:",
)


class ValidatorError(RuntimeError):
    pass


_HINT_PREFIXES = (
    "command:",
    "returncode:",
    "stdout:",
    "stderr:",
    "请只修复",
    "报错文件:",
    "诊断分析:",
    "【",
)

# Go 标准库包名，undefined 时不要去工程里找同名目录
_GO_STDLIB = {
    "http",
    "json",
    "fmt",
    "errors",
    "strconv",
    "log",
    "time",
    "context",
    "io",
    "os",
    "strings",
    "bytes",
    "sync",
    "sort",
    "math",
    "net",
    "url",
    "path",
    "filepath",
    "regexp",
    "bufio",
    "encoding",
}

_GO_HELPERS = ("response.go", "errors.go", "error.go")

# Go 跨包类型引用：type *model.User / of type model.User / as *repository.BookRepository
_GO_QUALIFIED_TYPE_RE = re.compile(
    r"(?:type\s+\*?|\bof\s+type\s+\*?|\bas\s+\*?)([a-z_]\w*)\.([A-Z]\w*)"
)
# Java 缺符号所在类/目标类
_JAVA_TYPE_RE = re.compile(
    r"(?:symbol:\s*(?:class|interface)|location:\s*(?:class|variable\s+\w+\s+of\s+type))\s+(?:[\w.]+\.)?([A-Z]\w*)"
)

_DIAGNOSIS_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"has no field or method|unknown field", re.IGNORECASE),
        "【跨包字段/方法缺失】调用方访问了目标类型上不存在的字段或方法；请对照 model/目标类型定义对齐字段名，或在对应类型中补充字段。",
    ),
    (
        re.compile(
            r"assignment mismatch|not enough arguments|too many arguments|cannot use .+ as .+ in",
            re.IGNORECASE,
        ),
        "【函数签名/类型不匹配】调用方与被调用方的参数数量、返回值数量或类型不一致；请严格对照被引用包的真实函数签名。",
    ),
    (
        re.compile(r"undefined:|cannot find symbol", re.IGNORECASE),
        "【符号未定义】引用了不存在的类型/函数/变量或遗漏导入；请检查被引用包定义并修正命名或补齐缺失符号。",
    ),
    (
        re.compile(r"redeclared in this block|duplicate class", re.IGNORECASE),
        "【重复定义】同一包内存在同名符号声明；请合并或移除重复定义。",
    ),
    (
        re.compile(r"imported and not used|declared and not used", re.IGNORECASE),
        "【未使用的导入或变量】请删除多余的 import 或未使用的局部变量。",
    ),
    (
        re.compile(r"no required module provides package|package .+ does not exist", re.IGNORECASE),
        "【缺少外部依赖】禁止引入未在 go.mod/pom.xml 中声明的第三方包，请改用标准库或已有依赖。",
    ),
)


def diagnose_compile_error(text: str) -> str:
    """根据编译器报错文本归纳简明中文根因与修复建议。"""
    src = text or ""
    if not src.strip():
        return ""
    notes: list[str] = []
    for pattern, msg in _DIAGNOSIS_RULES:
        if pattern.search(src):
            notes.append(msg)
        if len(notes) >= 3:
            break
    return "\n".join(notes)


def compiler_excerpt(text: str, *, limit: int = 1500) -> str:
    """去掉 command/stdout 壳，只留编译器报错行。"""
    lines: list[str] = []
    for line in (text or "").splitlines():
        s = line.strip()
        if not s or s.startswith(_HINT_PREFIXES):
            continue
        lines.append(s)
    body = "\n".join(lines).strip()
    if len(body) > limit:
        return body[:limit].rstrip() + "…"
    return body


def _add_rel(root: Path, out: list[str], seen: set[str], rel: str, *, limit: int) -> None:
    rel = rel.replace("\\", "/").lstrip("./")
    if not rel or rel in seen or len(out) >= limit:
        return
    if not (root / rel).is_file():
        return
    seen.add(rel)
    out.append(rel)


def merge_related_repair_files(root: Path, text: str, paths: list[str], *, limit: int = 6) -> list[str]:
    """报错文件优先；仅在缺符号时补同目录 helper，并带入跨包类型定义文件。"""
    out: list[str] = []
    seen: set[str] = set()
    for raw in paths:
        _add_rel(root, out, seen, str(raw or ""), limit=limit)

    src_text = text or ""
    # 只有缺同包符号（undefined: foo）时才带同目录 helper（如 response.go / errors.go），
    # 避免单文件签名错把无关文件拖进修复批次
    if re.search(r"undefined:\s*[A-Za-z_]\w*", src_text):
        for rel in list(out):
            parent = Path(rel).parent
            for name in _GO_HELPERS:
                helper = name if str(parent) in {".", ""} else f"{parent.as_posix()}/{name}"
                _add_rel(root, out, seen, helper, limit=limit)

    # undefined: service.ServiceError 或 undefined: service（缺包）
    # 以及跨包类型报错：type *model.User has no field or method BookCount
    pkgs = re.findall(r"undefined:\s+([A-Za-z_]\w*)", src_text)
    pkg_syms: dict[str, set[str]] = {}
    for pkg, sym in _GO_QUALIFIED_TYPE_RE.findall(src_text):
        if pkg not in _GO_STDLIB:
            pkg_syms.setdefault(pkg, set()).add(sym)
    wanted = {p for p in pkgs if p not in _GO_STDLIB} | set(pkg_syms.keys())
    if wanted:
        matches: list[tuple[int, int, str, Path]] = []
        for path in root.rglob("*.go"):
            if any(part in {"vendor", "node_modules", ".git"} for part in path.parts):
                continue
            if path.name.endswith("_test.go"):
                continue
            parent_name = path.parent.name
            if parent_name in wanted:
                # 若命中具体类型名（如 User），优先匹配包含该类型名或同名文件（如 user.go）
                syms = pkg_syms.get(parent_name) or set()
                sym_rank = 1
                if syms:
                    stem = path.stem.lower()
                    if any(s.lower() in stem or stem in s.lower() for s in syms):
                        sym_rank = 0
                    else:
                        try:
                            src = path.read_text(encoding="utf-8", errors="ignore")
                            if any(f"type {s} " in src for s in syms):
                                sym_rank = 0
                        except OSError:
                            pass
                internal_rank = 0 if "internal" in path.parts else 1
                matches.append((sym_rank, internal_rank, path.as_posix(), path))
        matches.sort(key=lambda item: (item[0], item[1], item[2]))
        for _, _, _, path in matches:
            _add_rel(root, out, seen, path.relative_to(root).as_posix(), limit=limit)

    # Java 缺符号/跨类报错：补入对应类型定义文件
    java_types = set(_JAVA_TYPE_RE.findall(text or ""))
    if java_types and len(out) < limit:
        for path in root.rglob("*.java"):
            if any(part in {"target", ".git", "node_modules"} for part in path.parts):
                continue
            if path.stem in java_types:
                _add_rel(root, out, seen, path.relative_to(root).as_posix(), limit=limit)
    return out


def parse_error_paths(text: str) -> list[str]:
    """从编译 stderr/stdout 提取相对源文件路径（去重保序）。"""
    found: list[str] = []
    seen: set[str] = set()
    for m in _ERR_PATH_RE.finditer(text or ""):
        raw = m.group("path").replace("\\", "/")
        # 丢掉绝对路径前缀，尽量落到工程相对路径
        if re.match(r"^[A-Za-z]:/", raw):
            # Windows 绝对路径：取最后带 src/ 或 internal/ 的后缀，否则取 basename 所在相对段
            parts = Path(raw).parts
            for i, part in enumerate(parts):
                if part in {"internal", "src", "cmd", "pkg"}:
                    raw = "/".join(parts[i:])
                    break
            else:
                raw = Path(raw).name
        raw = raw.lstrip("./")
        if raw and raw not in seen:
            seen.add(raw)
            found.append(raw)
    return found


def _run_cmd(cmd: list[str], cwd: Path, timeout: float = 120.0) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired as e:
        return {
            "cmd": cmd,
            "ok": False,
            "returncode": -1,
            "stdout": (e.stdout or "")[:4000] if isinstance(e.stdout, str) else "",
            "stderr": f"timeout after {timeout}s",
        }
    except OSError as e:
        return {
            "cmd": cmd,
            "ok": False,
            "returncode": -1,
            "stdout": "",
            "stderr": str(e),
        }
    out = (proc.stdout or "")[-4000:]
    err = (proc.stderr or "")[-4000:]
    return {
        "cmd": cmd,
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout": out,
        "stderr": err,
    }


def _which(name: str) -> str | None:
    return shutil.which(name)


async def run_validator(lang: str, *, repair_count: int = 0) -> dict[str, Any]:
    root = settings.auto_code_dir(lang)
    commands: list[dict[str, Any]] = []
    skipped: list[str] = []

    if lang == "java":
        mvn = _which("mvn") or _which("mvn.cmd")
        if not mvn:
            skipped.append("未找到 mvn，跳过编译检查")
        elif not (root / "pom.xml").is_file():
            return _finish(
                lang,
                ok=False,
                skipped=skipped,
                commands=commands,
                repair_count=repair_count,
                repair_hints="缺少 pom.xml，请生成完整 Maven 工程。",
            )
        else:
            commands.append(_run_cmd([mvn, "-q", "-DskipTests", "compile"], root))
    else:
        go = _which("go") or _which("go.exe")
        if not go:
            skipped.append("未找到 go，跳过编译检查")
        elif not (root / "go.mod").is_file():
            return _finish(
                lang,
                ok=False,
                skipped=skipped,
                commands=commands,
                repair_count=repair_count,
                repair_hints="缺少 go.mod，请生成完整 Go 工程。",
            )
        else:
            commands.append(_run_cmd([go, "build", "./..."], root))

    if not commands and skipped:
        return _finish(
            lang,
            ok=True,
            skipped=skipped,
            commands=commands,
            repair_count=repair_count,
            repair_hints="",
            note="工具链缺失，校验跳过视为通过（demo）",
        )

    failed = [c for c in commands if not c.get("ok")]
    if failed:
        hints = []
        blob_parts: list[str] = []
        for c in failed:
            stderr = c.get("stderr") or ""
            stdout = c.get("stdout") or ""
            blob_parts.extend([stderr, stdout])
            hints.append(
                f"command: {' '.join(c.get('cmd') or [])}\n"
                f"returncode: {c.get('returncode')}\n"
                f"stderr:\n{stderr}\n"
                f"stdout:\n{stdout}\n"
            )
        blob = "\n".join(blob_parts)
        repair_files = merge_related_repair_files(root, blob, parse_error_paths(blob))
        diagnosis = diagnose_compile_error(blob)
        diag_block = f"诊断分析:\n{diagnosis}\n" if diagnosis else ""
        return _finish(
            lang,
            ok=False,
            skipped=skipped,
            commands=commands,
            repair_count=repair_count,
            repair_hints=(
                "\n".join(hints)
                + f"\n{diag_block}"
                + "请只修复报错涉及的文件；同包可补充缺失 helper（如 undefined 的函数），"
                "跨包报错请严格对照只读参考文件中的真实字段与签名，不要重写无关文件。输出 JSON files。\n"
                + (f"报错文件: {repair_files}\n" if repair_files else "")
            ),
            repair_files=repair_files,
        )

    return _finish(
        lang,
        ok=True,
        skipped=skipped,
        commands=commands,
        repair_count=repair_count,
        repair_hints="",
        repair_files=[],
    )


def _finish(
    lang: str,
    *,
    ok: bool,
    skipped: list[str],
    commands: list[dict[str, Any]],
    repair_count: int,
    repair_hints: str,
    note: str = "",
    repair_files: list[str] | None = None,
) -> dict[str, Any]:
    # 不把完整 cmd list 原样塞进 JSON 时转换一下
    cmds_out = []
    for c in commands:
        cmds_out.append(
            {
                "cmd": " ".join(c.get("cmd") or []),
                "ok": c.get("ok"),
                "returncode": c.get("returncode"),
                "stdout": c.get("stdout") or "",
                "stderr": c.get("stderr") or "",
            }
        )
    payload = {
        "lang": lang,
        "ok": ok,
        "skipped": skipped,
        "commands": cmds_out,
        "repair_count": repair_count,
        "repair_hints": repair_hints,
        "repair_files": list(repair_files or []),
        "note": note,
    }
    path = ir.write_validation(lang, payload)
    logger.info(
        "Validator lang=%s ok=%s repairs=%s files=%s path=%s",
        lang,
        ok,
        repair_count,
        payload["repair_files"],
        path,
    )
    return payload
