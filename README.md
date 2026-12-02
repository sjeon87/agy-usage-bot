# agy-usage-bot

**English** | [한국어](README.ko.md)

A Telegram bot that shows your Antigravity (`agy`) quota usage.
Send `/usage` to the bot. The bot runs `agy usage --json` and replies with readable text and a text progress bar for each quota bucket.
The bot uses only the Python standard library. You do not need to install packages.

Example reply:

```
📊 Antigravity usage

▌Gemini Models
Gemini 4 Neon, Gemini 4 Carbon, ...
🟢 Weekly limit
████████████████▌░░░ 83% left
↻ Tue 12/08 16:22 · resets in 5d 8h
🟢 5-hour limit
████████████████████ 100% left
↻ Thu 12/03 12:36 · resets in 4h 59m

▌Claude and GPT models
Claude Opus 5.5, Claude Sonnet 5.5
🟡 Weekly limit
████████▏░░░░░░░░░░░ 41% left
↻ Thu 12/03 13:09 · resets in 5h 33m

Checked at 2026-12-03 07:36:01

☕ If this bot helps you, please buy me a coffee.
```

The `↻` line shows the reset time and the time until the reset.

- The bar has 20 cells. Each cell uses partial blocks (`▏▎▍▌▋▊▉`) with 1/8 resolution.
- Status icons: 🟢 ≥50% · 🟡 ≥20% · 🟠 >0% · 🔴 exhausted.
- The bot shows reset times in the local time zone of the machine that runs the bot.

## Commands

| Command | Description |
|---|---|
| `/usage` (`/quota`) | Show the agy model quota usage. |
| `/help` (`/start`) | Show help. |

## Setup

1. Create a bot with [@BotFather](https://t.me/BotFather) and get the bot token.
2. Create the `.env` file:
   ```sh
   cp .env.example .env
   # Set TELEGRAM_BOT_TOKEN
   ```
3. Start the bot and send `/usage` in Telegram. If `ALLOWED_CHAT_IDS` is empty, the bot refuses the request and replies with your chat ID.
4. Add that chat ID to `ALLOWED_CHAT_IDS` in `.env`. Use commas to separate more than one ID. Then restart the bot.

| Environment variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | (required) | The bot token. |
| `ALLOWED_CHAT_IDS` | empty | Chat IDs that can use the bot. If the list is empty, the bot refuses all chats. |
| `AGY_BIN` | `agy` | Path to the agy executable. |
| `AGY_TIMEOUT` | `60` | Time limit for `agy usage`, in seconds. |
| `LOG_LEVEL` | `INFO` | Log level. |

> [!IMPORTANT]
> The bot shows the usage of the agy account that you use on the machine that runs the bot. Always set `ALLOWED_CHAT_IDS` to limit access.

## Run

```sh
python3 bot.py
```

### Run all the time with launchd (macOS)

launchd starts programs with a minimal `PATH`. Thus the template adds `~/.local/bin` to `PATH`.
In the template, `/Users/you/agy-usage-bot` is an example project path and `/Users/you` is an example home directory.
Run the commands below from the project folder. The `sed` command replaces the two example paths with your real paths.
If your Python is not from Homebrew, also replace `/opt/homebrew/bin/python3` with the output of `which python3`.

```sh
sed "s#/Users/you/agy-usage-bot#$PWD#g; s#/Users/you#$HOME#g" agy-usage-bot.plist \
  > ~/Library/LaunchAgents/agy-usage-bot.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/agy-usage-bot.plist
# Stop
launchctl bootout gui/$(id -u)/agy-usage-bot
```

The bot writes its log to `bot.log`.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

<a href="https://www.buymeacoffee.com/lungo"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="41" width="174"></a>
