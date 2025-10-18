Deployment quickstart (Windows)

This project is a simple aiogram v3 bot. The following steps prepare and run the bot on a Windows server (PowerShell).

1) Create a virtual environment (recommended):

   Open PowerShell in the `telegram_bot_pro` folder and run:

   .\StartBot.ps1 -CreateEnv

2) Install dependencies:

   .\StartBot.ps1 -InstallDeps

3) Configure bot token and channel ID:

    Edit `config_data/config.py` and replace the placeholder values with your bot token, channel id and admin ids. Example fields to update:

       config.tg_bot.token = "8411674472:AAH_...yourtoken..."
       config.channel.chat_id = -1003072506982
       config.tg_bot.admin_ids = [5318415057]

    Note: this repository is currently configured to use `config_data/config.py` for configuration rather than a `.env` file.

4) Run the bot:

   .\StartBot.ps1 -Run

   The script will activate the venv and start `bot.py`. It also reads a local `.env` file (simple KEY=VALUE parser).

Notes and tips

- Make sure the bot token and channel chat id are correct. If you use channel username, set `config.channel.link` accordingly.
- The bot needs to be added to the channel and ideally made an admin to allow `get_chat_member` checks.
- To run the bot as a background process or service consider using:
  - NSSM (Non-Sucking Service Manager) to run `StartBot.ps1` as a Windows service, or
  - Task Scheduler to run the script at logon.

Security

- Do NOT commit your `.env` with secrets to git. Add `.env` to `.gitignore`.
- Prefer storing tokens in environment variables managed by your hosting provider.

Troubleshooting

- If `get_chat_member` returns errors, ensure the bot has access to the channel and the `CHANNEL_CHAT_ID` is correct.
- If you see network errors reaching `api.telegram.org`, check your server's firewall and outbound HTTPS connectivity.
 - If you get `OperationalError: unable to open database file` for tests, run the included helper to create a sample tests DB:

      python scripts/create_tests_db.py

   This will create `data/tests.db` with a couple of sample subjects, topics and questions useful for development.

If you want, I can add a `service`/`nssm` example and an admin-only `/check_api` command for live API checks.
