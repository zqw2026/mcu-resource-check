"""Read the netlist of an active schematic via the official desktop CLI."""

import json
import subprocess
from pathlib import Path


EXPORT_NETLIST = """
const file = await eda.sch_ManufactureData.getNetlistFile('mcu-check', 'Protel2');
if (!file) throw new Error('No netlist. Open a schematic page in this session.');
return { name: file.name, text: await file.text() };
"""


def _call(executable: str, *args: str) -> object:
    try:
        result = subprocess.run(
            [executable, *args],
            capture_output=True,
            encoding="utf-8-sig",
            errors="replace",
            timeout=45,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ValueError(
            "找不到嘉立创 EDA CLI。请使用专业版桌面客户端，"
            "或用 --eda-cli 指定 lceda-pro.exe 的路径。"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError("EDA CLI 调用超时。请确认编辑器已打开且图页可操作。") from exc
    try:
        response = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        detail = result.stderr.strip() or "没有收到有效的 JSON"
        raise ValueError(f"EDA CLI 未返回可读结果：{detail}") from exc
    if not isinstance(response, dict):
        raise ValueError("EDA CLI 返回格式异常，预期为 JSON 对象。")
    if response.get("ok") is not True or result.returncode != 0:
        error = response.get("error")
        if isinstance(error, dict):
            detail = error.get("message") or error.get("code")
        else:
            detail = result.stderr.strip()
        raise ValueError(f"EDA CLI 调用失败：{detail or '未知错误'}")
    return response.get("value")


def list_sessions(executable: str) -> list[dict[str, object]]:
    value = _call(executable, "session", "list")
    if not isinstance(value, list) or any(
        not isinstance(item, dict) or not isinstance(item.get("sessionId"), (str, int))
        for item in value
    ):
        raise ValueError("EDA 会话列表格式异常。请运行 lceda-pro session list 查看。")
    return value


def read_schematic(executable: str, session: str) -> tuple[str, str]:
    value = _call(
        executable,
        "invoke",
        "--session",
        session,
        "--code",
        EXPORT_NETLIST,
        "--timeout",
        "30000",
    )
    if not isinstance(value, dict):
        raise ValueError("EDA 没有返回网表。请在指定会话中打开原理图图页。")
    name, content = value.get("name"), value.get("text")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("EDA 返回了空网表。请确认当前图页含有有效连线。")
    return str(name or "mcu-check.net"), content


def read_netlist_file(path: Path) -> str:
    content = path.read_bytes()
    encoding = "utf-16" if content.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        return content.decode(encoding)
    except UnicodeDecodeError as exc:
        raise ValueError(f"无法读取网表编码，请另存为 UTF-8 或带 BOM 的 UTF-16：{path}") from exc
