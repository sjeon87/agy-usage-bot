# agy-usage-bot

[English](README.md) | **한국어**

텔레그램에서 `/usage` 를 보내면 `agy usage --json` 결과를 읽기 좋은 형태(문자 프로그레스바 포함)로 답하는 봇입니다.
Python 표준 라이브러리만 사용하므로 별도 패키지 설치가 필요 없습니다.

봇 메시지는 영문으로 출력됩니다. 응답 예시:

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

- 바 너비 20칸, 칸당 1/8 단위 부분 블록(`▏▎▍▌▋▊▉`) 사용
- 상태 아이콘: 🟢 ≥50% · 🟡 ≥20% · 🟠 >0% · 🔴 소진(`exhausted`)
- `↻` 줄은 리셋 시각과 리셋까지 남은 시간입니다.
- 리셋 시각은 봇이 실행되는 머신의 로컬 시간대로 표시

## 명령어

| 명령 | 설명 |
|---|---|
| `/usage` (`/quota`) | agy 모델 할당량 조회 |
| `/help` (`/start`) | 도움말 |

## 설정

1. [@BotFather](https://t.me/BotFather) 에서 봇을 만들고 토큰을 받습니다.
2. `.env` 를 만듭니다.
   ```sh
   cp .env.example .env
   # TELEGRAM_BOT_TOKEN 입력
   ```
3. 봇을 실행하고 텔레그램에서 `/usage` 를 보냅니다. `ALLOWED_CHAT_IDS` 가 비어 있으면 봇이 거부하면서 chat id 를 알려줍니다.
4. 그 값을 `.env` 의 `ALLOWED_CHAT_IDS` 에 넣고(여러 개는 쉼표로 구분) 봇을 재시작합니다.

| 환경 변수 | 기본값 | 설명 |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | (필수) | 봇 토큰 |
| `ALLOWED_CHAT_IDS` | 빈 값 | 허용할 chat id 목록. 비어 있으면 모든 채팅을 거부 |
| `AGY_BIN` | `agy` | agy 실행 파일 경로 |
| `AGY_TIMEOUT` | `60` | `agy usage` 제한 시간(초) |
| `LOG_LEVEL` | `INFO` | 로그 레벨 |

> [!IMPORTANT]
> 봇은 실행되는 머신에 로그인된 agy 계정의 사용량을 보여줍니다. 반드시 `ALLOWED_CHAT_IDS` 로 접근을 제한하세요.

## 실행

```sh
python3 bot.py
```

### launchd 로 상시 실행 (macOS)

launchd 는 `PATH` 가 최소한으로 설정되므로, 템플릿에서 `~/.local/bin` 을 `PATH` 에 넣었습니다.
템플릿의 `/Users/you/agy-usage-bot` 은 프로젝트 경로, `/Users/you` 는 홈 디렉터리 예시입니다.
아래 명령은 프로젝트 폴더에서 실행하면 두 경로를 실제 값으로 바꿔 설치합니다.
Homebrew 가 아닌 Python 을 쓴다면 `/opt/homebrew/bin/python3` 도 `which python3` 결과로 바꾸세요.

```sh
sed "s#/Users/you/agy-usage-bot#$PWD#g; s#/Users/you#$HOME#g" agy-usage-bot.plist \
  > ~/Library/LaunchAgents/agy-usage-bot.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/agy-usage-bot.plist
# 중지
launchctl bootout gui/$(id -u)/agy-usage-bot
```

로그는 `bot.log` 에 남습니다.

## 테스트

```sh
python3 -m unittest discover -s tests -v
```

<a href="https://www.buymeacoffee.com/lungo"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me A Coffee" height="41" width="174"></a>
