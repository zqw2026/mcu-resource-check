"""Command-line interface for the MCU resource checker."""

import argparse
import json
import sys
from pathlib import Path

from .checker import check_resources
from .eda import list_sessions, read_netlist_file, read_schematic
from .netlist import parse_netlist


STATUS_TEXT = {"pass": "检查通过", "issues": "发现问题", "incomplete": "检查未完成"}
EXIT_CODES = {"pass": 0, "issues": 1, "incomplete": 2}


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"资源配置里有重复字段：{key}")
        result[key] = value
    return result


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="核对嘉立创 EDA 中的 MCU 接线和 DMA 资源")
    commands = parser.add_subparsers(dest="command", required=True)
    sessions = commands.add_parser("sessions", help="列出嘉立创 EDA 当前会话")
    check = commands.add_parser("check", help="检查一个原理图及其资源配置")
    for command in (sessions, check):
        command.add_argument("--eda-cli", default="lceda-pro", help="嘉立创 EDA CLI 路径")
        command.add_argument("--format", choices=("text", "json"), default="text", help="输出格式")
    source = check.add_mutually_exclusive_group(required=True)
    source.add_argument("--session", help="读取此 EDA 会话中当前打开的原理图")
    source.add_argument("--netlist", type=Path, help="从 Protel2 格式网表文件读取")
    check.add_argument("--config", type=Path, required=True, help="资源配置 JSON 文件")
    return parser.parse_args(argv)


def _print_report(report: dict, output_format: str) -> None:
    if output_format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    print(STATUS_TEXT[report["status"]])
    source = report.get("source")
    if source:
        print(f"网表来源：{source['name']}")
    for finding in report["findings"]:
        print(f"- [{finding['code']}] {finding['message']}")
        suggestion = finding.get("suggestion")
        if suggestion:
            print(f"  建议：{suggestion}")
        reference = finding.get("source")
        if isinstance(reference, str):
            print(f"  依据：{reference}")
    if report["status"] == "pass":
        print("在所声明的资源和已支持的规则范围内，未发现冲突。")


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    try:
        if args.command == "sessions":
            sessions = list_sessions(args.eda_cli)
            if args.format == "json":
                print(json.dumps(sessions, ensure_ascii=False, indent=2))
            elif not sessions:
                print("当前没有可用会话。请在嘉立创 EDA 专业版桌面客户端打开工程原理图。")
            else:
                for session in sessions:
                    label = session.get("title") or session.get("path") or "未命名会话"
                    print(f"{session['sessionId']}  {label}")
            return 0

        config = json.loads(
            args.config.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_unique_json_object,
        )
        if args.session is not None:
            name, content = read_schematic(args.eda_cli, args.session)
            source = {"kind": "eda_session", "name": name, "session": args.session}
        else:
            content = read_netlist_file(args.netlist)
            source = {"kind": "netlist_file", "name": str(args.netlist)}
        report = check_resources(config, parse_netlist(content))
        report["source"] = source
    except (OSError, ValueError) as exc:
        report = {
            "status": "incomplete",
            "findings": [{"code": "input_error", "severity": "incomplete", "message": str(exc)}],
        }

    _print_report(report, args.format)
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
