"""
通用工具函数：CIDR 随机 IP 生成、端口选取、IP 转十六进制。
"""

from __future__ import annotations

import ipaddress
import random


def generate_random_ip_from_cidr(cidr: str) -> str:
    """在给定 CIDR 网段内随机生成一个 IP 地址（IPv4 / IPv6 自动识别）。"""
    network = ipaddress.ip_network(cidr, strict=False)
    offset = random.randint(0, network.num_addresses - 1)
    return str(network[offset])


def get_random_port(ports: list[int]) -> int:
    """从端口列表中随机返回一个端口。"""
    return random.choice(ports)


def ip_to_hex(ip: str) -> str:
    """
    将 IP 转换为测速域名前缀标签。

    IPv4: 8 位大写十六进制（与 JS 版本一致）。
    IPv6: 8 组去前导零的小写十六进制以 '-' 连接，如 2620-117-bfb8-4d50-c734-dcf0-579b-caae。
    """
    if ":" in ip:
        groups = ipaddress.IPv6Address(ip).exploded.split(":")
        return "-".join(f"{int(g, 16):x}" for g in groups)
    return "".join(f"{int(octet):02X}" for octet in ip.split("."))
