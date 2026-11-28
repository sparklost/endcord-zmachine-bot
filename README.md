# endcord-zmachine-bot
An extension for [endcord](https://github.com/sparklost/endcord) discord TUI client, that lets discord bot run Z-machine text adventures like Zork.  
This extension is intended **for bots only**.  
Run `!z` in enabled channel for help message.  

## Installing
See [official extensions documentation](https://github.com/sparklost/endcord/blob/main/docs/extensions.md#installing-extensions) for installing instructions.
Available options:
- Git clone into `Extensions` directory located in endcord config directory.
- Run `endcord -i https://github.com/sparklost/endcord-zmachine-bot`
- Or use endcord client-side command `install_extension sparklost/endcord-zmachine-bot`

## Configuration
All extension options are under `[main]` section in endcord config. This extension options are always prefixed with `ext_zmachine_bot_`.  

### Settings options
- `ext_zmachine_bot_trigger = "!z"`  
    Trigger string for zmachine interface. Messages starting with this string will be interpreted by the bot.  
- `ext_zmachine_bot_channels = []`  
    List of channel IDs where to monitor and send messages. IDs must be strings (`"12345"`).
- `ext_zmachine_bot_download_users = []`  
    List of user IDs who are allowed to run `download` command. IDs must be strings (`"12345"`).
- `ext_zmachine_bot_download_roles = []`  
    List of role IDs who are allowed to run `download` command. IDs must be strings (`"12345"`).
- `ext_zmachine_bot_save_interval = 5`  
    How often to save game progress (in minutes). Set to 0 to save on each message.
- `ext_zmachine_bot_games_dir = ""`  
    Where to store games and saves. Default is in `<endcord_config_dir>/zmachine`.

## Disclaimer
> [!WARNING]
> Using third-party client is against Discord's Terms of Service and may cause your account to be banned!  
> **Use endcord and/or this extension at your own risk!**  
> If this extension is modified, it may be used for harmful or unintended purposes.  
> **The developer is not responsible for any misuse or for actions taken by users.**  
