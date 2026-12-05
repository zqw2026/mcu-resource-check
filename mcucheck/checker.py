"""Check the default USART0 and SPI1 pin mapping on the GD32F303CCT6."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass


CHIP = "GD32F303CCT6"
PIN_SOURCE = "https://www.gd32mcu.com/data/documents/datasheet/GD32F303xx%20Datasheet_Rev3.3.pdf#page=43"
DMA_SOURCE = "https://www.gd32mcu.com/data/documents/userManual/GD32F30x_User_Manual_Rev2.9.pdf#page=219"

# LQFP48 pinout, limited to the supported routes and nearby pins used to diagnose them.
PIN_NAMES = {27: "PB14", 28: "PB15", 29: "PA8", 30: "PA9", 31: "PA10"}

# SPI1 runs in master mode so the MISO pin is the receive side.
SIGNAL_RULES = {
    "USART0_TX": (30, "DMA0_CH3"),
    "USART0_RX": (31, "DMA0_CH4"),
    "SPI1_RX": (27, "DMA0_CH3"),
    "SPI1_TX": (28, "DMA0_CH4"),
}
SIGNAL_ALIASES = {"SPI1_MISO": "SPI1_RX", "SPI1_MOSI": "SPI1_TX"}


@dataclass(frozen=True)
class Request:
    net: str
    signal: str
    mode: str
    concurrent_group: str | None


def _nonempty_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} 必须是非空字符串。")
    return value.strip()


def _parse_config(config: object) -> tuple[str, list[Request]]:
    if not isinstance(config, dict) or set(config) != {"mcu", "designator", "signals"}:
        raise ValueError("配置必须包含 mcu、designator 和 signals 三个字段。")
    chip = _nonempty_text(config["mcu"], "mcu").upper()
    if chip != CHIP:
        raise ValueError(f"首版仅支持 {CHIP}（LQFP48）。")
    designator = _nonempty_text(config["designator"], "designator").upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", designator):
        raise ValueError("designator 必须是 U1 这类位号。")
    entries = config["signals"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("signals 必须包含至少一个待核对的外设信号。")

    requests = []
    seen_nets = set()
    seen_signals = set()
    fields = {"net", "signal", "mode"}
    for index, entry in enumerate(entries, 1):
        location = f"signals 第 {index} 项"
        if (
            not isinstance(entry, dict)
            or not fields.issubset(entry)
            or set(entry) - fields - {"concurrent_group"}
        ):
            raise ValueError(f"{location}需要 net、signal 和 mode，可填写 concurrent_group。")
        net = _nonempty_text(entry["net"], f"{location}的 net")
        signal = _nonempty_text(entry["signal"], f"{location}的 signal").upper()
        signal = SIGNAL_ALIASES.get(signal, signal)
        mode = _nonempty_text(entry["mode"], f"{location}的 mode").lower()
        if mode not in {"dma", "polling"}:
            raise ValueError(f"{location}的 mode 必须是 dma 或 polling。")
        group = None
        if mode == "dma" or "concurrent_group" in entry:
            group = _nonempty_text(entry.get("concurrent_group"), f"{location}的 concurrent_group")
        if net in seen_nets or signal in seen_signals:
            raise ValueError(f"{location}重复声明了网络 {net} 或信号 {signal}。")
        seen_nets.add(net)
        seen_signals.add(signal)
        requests.append(Request(net, signal, mode, group))
    return designator, requests


def _check_dma(dma_requests: dict[str, list[Request]]) -> list[dict]:
    findings = []
    for channel, requests in dma_requests.items():
        groups = defaultdict(list)
        for request in requests:
            groups[request.concurrent_group].append(request)
        for group, peers in groups.items():
            if len(peers) < 2:
                continue
            signals = [request.signal for request in peers]
            findings.append({
                "code": "dma_conflict",
                "severity": "error",
                "channel": channel,
                "signals": signals,
                "nets": [request.net for request in peers],
                "concurrent_group": group,
                "message": f"{'、'.join(signals)} 同时启用时共用 {channel}。",
                "suggestion": "如果时序允许，可将其中一路改为轮询，或确保同一时刻只启用一路 DMA 请求，再复查。",
                "source": DMA_SOURCE,
            })
        if len(groups) > 1:
            findings.append({
                "code": "dma_overlap_unknown",
                "severity": "incomplete",
                "channel": channel,
                "signals": [request.signal for request in requests],
                "nets": [request.net for request in requests],
                "concurrent_groups": list(groups),
                "message": f"多个分组共用 {channel}，分组名无法证明请求互斥。",
                "suggestion": "如果这些请求可能同时启用，请标为同一并发组。",
                "source": DMA_SOURCE,
            })
    return findings


def check_resources(config: object, nets: dict[str, set[str]]) -> dict:
    """Compare a declared configuration with a parsed Protel2 netlist."""
    designator, requests = _parse_config(config)
    pin_pattern = re.compile(rf"{re.escape(designator)}-([0-9]+)", re.IGNORECASE)
    chip_pins = {
        net: sorted({int(match[1]) for endpoint in endpoints if (match := pin_pattern.fullmatch(endpoint))})
        for net, endpoints in nets.items()
    }
    has_chip = any(chip_pins.values())
    findings = []
    if not has_chip:
        findings.append({
            "code": "mcu_missing",
            "severity": "incomplete",
            "message": f"网表未找到 {designator} 的已连接物理引脚，请核对原理图和位号。",
        })

    checks = []
    dma_requests = defaultdict(list)
    for request in requests:
        rule = SIGNAL_RULES.get(request.signal)
        if rule is None:
            findings.append({
                "code": "signal_unsupported",
                "severity": "incomplete",
                "net": request.net,
                "signal": request.signal,
                "message": f"{request.signal} 尚无首版芯片规则，无法核验。",
            })
            continue
        expected_pin, channel = rule
        expected_gpio = PIN_NAMES[expected_pin]
        actual_pins = chip_pins.get(request.net, [])
        actual_gpios = [PIN_NAMES.get(pin) for pin in actual_pins]
        details = {
            "net": request.net,
            "signal": request.signal,
            "expected_pin": expected_pin,
            "expected_gpio": expected_gpio,
            "actual_pins": actual_pins,
            "actual_gpios": actual_gpios,
        }
        checks.append({
            **details,
            "mode": request.mode,
            "dma_channel": channel if request.mode == "dma" else None,
            "concurrent_group": request.concurrent_group,
        })
        if request.mode == "dma":
            dma_requests[channel].append(request)

        if request.net not in chip_pins:
            findings.append({
                **details,
                "code": "net_missing",
                "severity": "incomplete",
                "message": f"网表缺少网络 {request.net}，无法核对 {request.signal}。",
            })
        elif has_chip and actual_pins != [expected_pin]:
            names = [
                f"{designator}-{pin} ({gpio})" if gpio else f"{designator}-{pin}"
                for pin, gpio in zip(actual_pins, actual_gpios)
            ]
            actual = "、".join(names) or f"未连到 {designator}"
            findings.append({
                **details,
                "code": "pin_mismatch",
                "severity": "error",
                "message": f"{request.net} 实际为 {actual}，默认复用预期 {designator}-{expected_pin} ({expected_gpio})。",
                "source": PIN_SOURCE,
            })

    findings.extend(_check_dma(dma_requests))
    status = "pass"
    if any(finding["severity"] == "incomplete" for finding in findings):
        status = "incomplete"
    elif findings:
        status = "issues"
    return {
        "status": status,
        "mcu": CHIP,
        "designator": designator,
        "checks": checks,
        "findings": findings,
        "sources": {"pins": PIN_SOURCE, "dma": DMA_SOURCE},
    }
