"""
IP 地理信息查询：通过 Cloudflare 数据中心位置表（镜像 https://locations.nicoo.dpdns.org）
将 colo/iata 机场码映射为 countryCode / region。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List

import httpx
from pydantic import BaseModel

from models import TestResult
from utils.logging import get_logger

logger = get_logger(__name__)

# 地理信息来源：Cloudflare 数据中心位置表镜像
_LOCATIONS_URL = "https://locations.nicoo.dpdns.org"
_LOCAL_LOCATIONS = Path(__file__).resolve().parent.parent / "config" / "locations.json"  # 在线查询失败时的本地兜底
_MAX_RETRIES = 3        # 最多重试次数
_REQUEST_TIMEOUT = 10.0   # 单次请求超时时间（秒）


class GeoInfo(BaseModel):
    query: str          # 查询的 IP
    status: str         # "success" | "fail"
    country_code: str = ""
    region: str = ""

    @property
    def label(self) -> str:
        """生成 remark 标签，格式：(CN-GD) 或 (US)。"""
        if not self.country_code:
            return ""
        return self.country_code


async def batch_geo_lookup(
    ips: List[TestResult]
) -> Dict[str, GeoInfo]:
    """
    Returns:
        dict[ip -> GeoInfo]，方便 O(1) 取值。
    """
    logger.info("开始批量查询地理信息: 共 {} 个 IP", len(ips))

    result: Dict[str, GeoInfo] = {}

    async with httpx.AsyncClient(follow_redirects=True, timeout=_REQUEST_TIMEOUT) as client:
        data: List[Dict[str, Any]] = []
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                resp = await client.get(_LOCATIONS_URL, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept': 'application/json',
                })
                resp.raise_for_status()
                data = resp.json()
                break
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning(
                    "地理信息查询失败 (第 {}/{} 次): {}", attempt, _MAX_RETRIES, exc
                )
                if attempt == _MAX_RETRIES:
                    logger.error("地理信息查询重试 {} 次后仍失败，改用本地 locations.json", _MAX_RETRIES)
                    data = json.loads(_LOCAL_LOCATIONS.read_text(encoding="utf-8"))
                    break
                await asyncio.sleep(2 ** (attempt - 1))  # 退避: 1s, 2s

        for item in ips:
            location = next((loc for loc in data if loc['iata'] == item.colo), None)
            if location:
                result[item.ip] = GeoInfo(
                    query=item.ip,
                    status="success",
                    country_code=location['cca2'],
                    region=location['region'],
                )
            else:
                result[item.ip] = GeoInfo(
                    query=item.ip,
                    status="success",
                    country_code=item.colo,
                    region='',
                )

    success = sum(1 for v in result.values() if v.status == "success")
    logger.info("地理信息查询完成: 成功 {} / 总计 {}", success, len(ips))
    return result
