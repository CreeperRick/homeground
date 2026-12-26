# Home Ground mod bot

1. Discord Developer Portal: new application > Bot. Copy the token. Turn on **Server Members Intent** and **Message Content Intent**.
2. OAuth2 URL Generator: scopes `bot` and `applications.commands`, permission Administrator. Open the link and invite it.
3. In Server Settings > Roles, drag the bot's role above Online, Booting Up and all member roles.
4. On Ubuntu: `unzip homeground-bot.zip && cd homeground-bot && bash install.sh`
5. `nano .env` (token and server ID), then `sudo systemctl start homeground-bot`.
6. In Discord run `/setup` once (again after adding channels).
7. Drag the new Quarantine role below the bot's role if needed.

Logs: `journalctl -u homeground-bot -f`
