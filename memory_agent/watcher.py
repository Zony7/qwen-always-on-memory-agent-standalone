from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from memory_agent.config import settings
from memory_agent.service import SUPPORTED_EXTENSIONS, MemoryService

log = logging.getLogger("memory-agent")


async def watch_inbox(service: MemoryService) -> None:
    inbox = settings.inbox_dir
    inbox.mkdir(parents=True, exist_ok=True)
    log.info("watching inbox: %s", inbox)
    while True:
        try:
            for item in sorted(inbox.iterdir()):
                if item.name.startswith(".") or not item.is_file():
                    continue
                if item.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    continue
                try:
                    result = service.ingest_file(item)
                    log.info("ingested %s -> %s", item.name, result["status"])
                except Exception as exc:
                    log.exception("failed to ingest %s: %s", item, exc)
        except Exception as exc:
            log.exception("watcher loop failed: %s", exc)
        await asyncio.sleep(settings.watcher_poll_seconds)


async def consolidation_loop(service: MemoryService) -> None:
    interval_seconds = settings.consolidate_interval_minutes * 60
    log.info("consolidation interval: %s minutes", settings.consolidate_interval_minutes)
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            result = service.consolidate()
            log.info("consolidation result: %s", result["status"])
        except Exception as exc:
            log.exception("consolidation failed: %s", exc)
