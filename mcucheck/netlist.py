"""Read the connectivity section of a Protel2 schematic netlist."""

import re


_BLOCK_ENDS = {"[": "]", "(": ")", "{": "}"}
_BLOCK_MARKERS = set(_BLOCK_ENDS) | set(_BLOCK_ENDS.values())
_PIN_ENDPOINT = re.compile(r"(?P<designator>[\w.?:]+(?:-[\w.?:]+)*)-(?P<pin>[\w.?:]+)")


def parse_netlist(text: str) -> dict[str, set[str]]:
    """Return exact net names and their connected, designator-qualified pins.

    Protel2 pin rows may include a part/pin description and an electrical type.
    Only the leading designator-pin token identifies a connection.
    """
    nets: dict[str, set[str]] = {}
    pin_nets: dict[str, str] = {}
    block_end = None
    net_name = None
    first_content = True
    for number, raw_line in enumerate(text.removeprefix("\ufeff").splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        if first_content:
            first_content = False
            if line.upper() == "PROTEL NETLIST 2.0":
                continue

        if block_end is None:
            if line not in _BLOCK_ENDS:
                raise ValueError(f"网表第 {number} 行不是 Protel 器件、网络或布局规则块。")
            block_end = _BLOCK_ENDS[line]
            continue

        if line == block_end:
            if block_end == ")" and (net_name is None or not nets[net_name]):
                raise ValueError(f"网表第 {number} 行结束的网络块缺少名称或引脚。")
            block_end = None
            net_name = None
            continue
        if line in _BLOCK_MARKERS:
            raise ValueError(f"网表第 {number} 行有未匹配的块标记 {line}。")
        if block_end != ")":
            continue

        if net_name is None:
            if line in nets:
                raise ValueError(f"网表第 {number} 行重复定义网络 {line}。")
            net_name = line
            nets[net_name] = set()
            continue

        token = line.split(maxsplit=1)[0]
        match = _PIN_ENDPOINT.fullmatch(token)
        if match is None:
            raise ValueError(f"网表第 {number} 行的连接点格式无效：{token}。")
        endpoint = f"{match['designator'].upper()}-{match['pin']}"
        previous_net = pin_nets.setdefault(endpoint, net_name)
        if previous_net != net_name:
            raise ValueError(f"网表引脚 {endpoint} 同时出现在 {previous_net} 和 {net_name}。")
        nets[net_name].add(endpoint)

    if block_end is not None:
        raise ValueError(f"网表结束前缺少闭合标记 {block_end}。")
    if not nets:
        raise ValueError("网表没有可检查的网络。请从已打开的原理图导出 Protel2 网表。")
    return nets
