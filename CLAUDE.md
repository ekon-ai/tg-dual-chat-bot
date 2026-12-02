# CLAUDE.md

## Skills
- For Telegram bot scaffolds using Yandex AI Studio, use the `tg-yandex-bot-scaffold` skill.
- For Telegram bot scaffolds using GigaChat, use the `tg-gigachat-bot-scaffold` skill.
- When a skill exists for the task, follow it verbatim. Do NOT browse vendor docs sites
  (developers.sber.ru, yandex.cloud, etc.) — they are behind anti-bot pages and waste tokens.

## Rules
- Never fetch a URL unless the user explicitly asks you to.
- Prefer the snippets already inside the skill over anything you would search for.
- Do not install or upgrade dependencies unless the skill says to.
- This project uses `uv`. Add packages with `uv add <package>`, never `pip install`.
  Never generate a `requirements.txt`.
- Secrets live in `.env` only. Never print, commit, or echo `.env` contents.
- Keep replies short; no preamble, no restating the plan unless asked.
- Memory: create once at skill selection (skill name + hard constraints).
  Do not compact during planning/generation. Compact at bot→bot handoff to a
  5-line delta stub, and after any failed generation (capture failure+fix) before retry.

## Done means
- Code runs as written; `.env.example` present; `.env` gitignored; README notes
  any cert/SSL step (GigaChat: Минцифры root CA).

