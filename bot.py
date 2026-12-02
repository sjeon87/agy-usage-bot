#!/usr/bin/env python3
"""Telegram bot that shows Antigravity (agy) quota usage.

Send /usage to the bot. The bot runs `agy usage --json` and sends the result
as readable text with a text progress bar for each quota bucket.

The bot uses only the Python standard library.
"""

from __future__ import annotations

import html
import json
import logging
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("agy-usage-bot")

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent


def load_dotenv(path: Path) -> None:
    """Read KEY=VALUE lines from a .env file into os.environ.

    Values that are already in the environment have priority.
    """
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def parse_id_list(value: str) -> set[int]:
    ids: set[int] = set()
    for part in value.replace(" ", "").split(","):
        if part:
            ids.add(int(part))
    return ids


# --------------------------------------------------------------------------
# Formatting
# --------------------------------------------------------------------------

BAR_WIDTH = 20
FULL_BLOCK = "█"
EMPTY_BLOCK = "░"
# Index N holds the block that fills N/8 of one cell.
PARTIAL_BLOCKS = ["", "▏", "▎", "▍", "▌", "▋", "▊", "▉"]

WINDOW_LABELS = {"weekly": "주간 한도", "5h": "5시간 한도"}
WEEKDAYS_KO = ["월", "화", "수", "목", "금", "토", "일"]
MODELS_PREFIX = "Models within this group:"


def progress_bar(fraction: float, width: int = BAR_WIDTH) -> str:
    """Return a fixed-width text bar. Each cell has 1/8 resolution."""
    fraction = min(max(fraction, 0.0), 1.0)
    eighths = round(fraction * width * 8)
    full, rest = divmod(eighths, 8)
    bar = FULL_BLOCK * full + PARTIAL_BLOCKS[rest]
    return bar + EMPTY_BLOCK * (width - len(bar))


def status_icon(fraction: float) -> str:
    if fraction >= 0.5:
        return "🟢"
    if fraction >= 0.2:
        return "🟡"
    if fraction > 0:
        return "🟠"
    return "🔴"


def parse_time(value: str) -> datetime | None:
    """Parse an RFC 3339 time. Return None if the value is not valid."""
    if not value:
        return None
    text = value.strip().replace("Z", "+00:00")
    # datetime.fromisoformat() accepts a maximum of 6 fraction digits.
    text = re.sub(r"(\.\d{6})\d+", r"\1", text)
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def humanize_remaining(seconds: float) -> str:
    """Return Korean text for a time span, for example '5일 15시간'."""
    if seconds < 60:
        return "1분 미만"
    minutes = int(seconds // 60)
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    parts = []
    if days:
        parts.append(f"{days}일")
    if hours:
        parts.append(f"{hours}시간")
    if minutes and not days:
        parts.append(f"{minutes}분")
    return " ".join(parts)


def format_reset(reset: datetime, now: datetime) -> str:
    local = reset.astimezone(now.tzinfo)
    stamp = f"{local:%m/%d} ({WEEKDAYS_KO[local.weekday()]}) {local:%H:%M}"
    delta = (reset - now).total_seconds()
    if delta <= 0:
        return f"↻ {stamp} · 리셋 완료"
    return f"↻ {stamp} · {humanize_remaining(delta)} 후 리셋"


def format_bucket(bucket: dict[str, Any], now: datetime) -> list[str]:
    window = bucket.get("window", "")
    name = bucket.get("name", "") or window
    label = WINDOW_LABELS.get(window) or name.replace(" Remaining", "")
    label = html.escape(label)

    lines: list[str] = []
    fraction = bucket.get("remaining_fraction")
    amount = bucket.get("remaining_amount")

    if bucket.get("disabled"):
        lines.append(f"⚪ <b>{label}</b> · 사용 안 함")
    elif isinstance(fraction, (int, float)):
        percent = round(fraction * 100)
        suffix = " · 소진" if fraction <= 0 else ""
        lines.append(f"{status_icon(fraction)} <b>{label}</b>{suffix}")
        lines.append(f"<code>{progress_bar(fraction)}</code> {percent}% 남음")
    elif amount is not None:
        lines.append(f"🔹 <b>{label}</b> · {html.escape(str(amount))} 남음")
    else:
        lines.append(f"❔ <b>{label}</b> · 알 수 없음")

    reset = parse_time(bucket.get("reset_time", ""))
    if reset is not None:
        lines.append(format_reset(reset, now))
    return lines


def format_usage(payload: dict[str, Any], now: datetime | None = None) -> str:
    """Make a Telegram HTML message from `agy usage --json` output."""
    now = now or datetime.now().astimezone()
    data = (payload.get("command") or {}).get("data") or {}
    groups = data.get("groups") or []

    out = ["<b>📊 Antigravity 사용량</b>"]
    if not groups:
        out.append("")
        out.append("할당량 정보가 없습니다.")
        raw = (payload.get("response") or "").strip()
        if raw:
            out.append(f"<pre>{html.escape(raw)}</pre>")

    for group in groups:
        out.append("")
        out.append(f"<b>▌{html.escape(group.get('name', '알 수 없는 그룹'))}</b>")
        desc = group.get("description", "")
        if desc.startswith(MODELS_PREFIX):
            models = desc[len(MODELS_PREFIX):].strip()
            out.append(f"<i>{html.escape(models)}</i>")
        for bucket in group.get("buckets") or []:
            out.extend(format_bucket(bucket, now))

    out.append("")
    out.append(f"<i>조회 시각: {now:%Y-%m-%d %H:%M:%S}</i>")
    return "\n".join(out)


# --------------------------------------------------------------------------
# agy
# --------------------------------------------------------------------------


class UsageError(Exception):
    pass


def fetch_usage(agy_bin: str, timeout: float) -> dict[str, Any]:
    """Run `agy usage --json` and return the parsed JSON object."""
    try:
        proc = subprocess.run(
            [agy_bin, "usage", "--json"],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except FileNotFoundError as exc:
        raise UsageError(f"agy 실행 파일을 찾을 수 없습니다: {agy_bin}") from exc
    except subprocess.TimeoutExpired as exc:
        raise UsageError(f"agy usage 가 {timeout:.0f}초 안에 끝나지 않았습니다.") from exc

    stdout = proc.stdout.strip()
    if proc.returncode != 0:
        detail = (proc.stderr or stdout).strip()[-500:]
        raise UsageError(f"agy usage 실패 (exit {proc.returncode}):\n{detail}")

    # Use the last line that is a JSON object. This skips other log lines.
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            break
    else:
        raise UsageError(f"agy usage 출력을 JSON 으로 읽을 수 없습니다:\n{stdout[-500:]}")

    status = payload.get("status")
    if status and status != "SUCCESS":
        raise UsageError(f"agy usage 상태: {status}\n{payload.get('response', '')}")
    return payload


# --------------------------------------------------------------------------
# Telegram
# --------------------------------------------------------------------------


class TelegramError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class Telegram:
    def __init__(self, token: str):
        self._base = f"https://api.telegram.org/bot{token}/"

    def call(self, method: str, params: dict[str, Any] | None = None,
             timeout: float = 30) -> Any:
        body = json.dumps(params or {}).encode("utf-8")
        req = urllib.request.Request(
            self._base + method,
            data=body,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            # Do not log the URL. The URL contains the bot token.
            raise TelegramError(f"{method}: HTTP {exc.code} {detail}", exc.code) from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise TelegramError(f"{method}: {exc.__class__.__name__}: {exc}") from None
        if not result.get("ok"):
            raise TelegramError(f"{method}: {result.get('description')}")
        return result.get("result")

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> None:
        params: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        }
        if reply_to is not None:
            params["reply_parameters"] = {
                "message_id": reply_to,
                "allow_sending_without_reply": True,
            }
        self.call("sendMessage", params)


HELP_TEXT = (
    "<b>Antigravity 사용량 봇</b>\n\n"
    "/usage — agy 모델 할당량 사용량 보기\n"
    "/help — 이 도움말"
)


class Bot:
    def __init__(self, tg: Telegram, allowed: set[int], agy_bin: str,
                 agy_timeout: float):
        self.tg = tg
        self.allowed = allowed
        self.agy_bin = agy_bin
        self.agy_timeout = agy_timeout
        self.username = ""

    def start(self) -> None:
        me = self.tg.call("getMe")
        self.username = (me.get("username") or "").lower()
        log.info("Bot started as @%s", self.username)
        try:
            self.tg.call("setMyCommands", {"commands": [
                {"command": "usage", "description": "agy 할당량 사용량 보기"},
                {"command": "help", "description": "도움말"},
            ]})
        except TelegramError as exc:
            log.warning("setMyCommands failed: %s", exc)
        if not self.allowed:
            log.warning("ALLOWED_CHAT_IDS is empty. The bot refuses all chats "
                        "and replies with the chat ID.")

    def parse_command(self, text: str) -> str | None:
        if not text.startswith("/"):
            return None
        word = text.split()[0][1:]
        command, _, target = word.partition("@")
        if target and target.lower() != self.username:
            return None  # The command is for a different bot.
        return command.lower()

    def handle(self, message: dict[str, Any]) -> None:
        command = self.parse_command(message.get("text") or "")
        if command is None:
            return
        chat_id = message["chat"]["id"]
        msg_id = message.get("message_id")

        if chat_id not in self.allowed:
            log.info("Refused chat %s (command /%s)", chat_id, command)
            self.tg.send(chat_id, f"⛔ 허용되지 않은 채팅입니다.\nchat id: <code>{chat_id}</code>",
                         reply_to=msg_id)
            return

        if command in ("usage", "quota"):
            self.reply_usage(chat_id, msg_id)
        elif command in ("start", "help"):
            self.tg.send(chat_id, HELP_TEXT, reply_to=msg_id)

    def reply_usage(self, chat_id: int, msg_id: int | None) -> None:
        try:
            self.tg.call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
        except TelegramError as exc:
            log.debug("sendChatAction failed: %s", exc)
        try:
            payload = fetch_usage(self.agy_bin, self.agy_timeout)
            text = format_usage(payload)
        except UsageError as exc:
            log.error("Usage request failed: %s", exc)
            text = f"⚠️ 사용량을 가져오지 못했습니다.\n<pre>{html.escape(str(exc))}</pre>"
        self.tg.send(chat_id, text, reply_to=msg_id)

    def run_forever(self) -> None:
        offset: int | None = None
        backoff = 1.0
        while True:
            try:
                params: dict[str, Any] = {"timeout": 50, "allowed_updates": ["message"]}
                if offset is not None:
                    params["offset"] = offset
                updates = self.tg.call("getUpdates", params, timeout=60)
                backoff = 1.0
            except TelegramError as exc:
                log.warning("getUpdates failed: %s (retry in %.0fs)", exc, backoff)
                time.sleep(backoff)
                backoff = min(backoff * 2, 60)
                continue

            for update in updates:
                offset = update["update_id"] + 1
                message = update.get("message")
                if not message:
                    continue
                try:
                    self.handle(message)
                except Exception:  # Keep the poll loop alive.
                    log.exception("Failed to handle update %s", update["update_id"])


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    load_dotenv(BASE_DIR / ".env")

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        log.error("Set TELEGRAM_BOT_TOKEN in the environment or in .env.")
        return 2
    try:
        allowed = parse_id_list(os.environ.get("ALLOWED_CHAT_IDS", ""))
    except ValueError:
        log.error("ALLOWED_CHAT_IDS must be a comma-separated list of integers.")
        return 2

    bot = Bot(
        Telegram(token),
        allowed=allowed,
        agy_bin=os.environ.get("AGY_BIN", "agy"),
        agy_timeout=float(os.environ.get("AGY_TIMEOUT", "60")),
    )
    try:
        bot.start()
        bot.run_forever()
    except KeyboardInterrupt:
        log.info("Stopped.")
    except TelegramError as exc:
        log.error("Telegram error: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
