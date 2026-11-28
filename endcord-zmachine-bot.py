import json
import logging
import os
import queue
import threading
import time

from endcord import downloader, peripherals

import zinterface

EXT_NAME = "endcord-zmachine-bot"
EXT_VERSION = "0.1.0"
EXT_ENDCORD_VERSION = "1.6.0"
EXT_DESCRIPTION = "An extension that lets discord bot run Z-machine text adventures like Zork"
EXT_SOURCE = "https://github.com/sparklost/endcord-zmachine-bot"
logger = logging.getLogger(__name__)

IDLE_SAVE_CHECK = 30   # seconds between autosave checks when idle
GAME_EXTENSIONS = (".z1", ".z2", ".z3", ".z4", ".z5", ".z6", ".z7", ".z8")
BLOCKED_COMMANDS = ("save", "restore", "quit", "q")

RED = "#d64242"
ORANGE = "#d69642"
CYAN = "#42d6d1"
PINK = "#d64296"


class Session:
    """Session for one channel"""

    def __init__(self):
        self.game_name = None
        self.game = None
        self.unsaved = False
        self.last_save = time.time()


class Extension:
    """Main extension class"""

    def __init__(self, app):
        """Read config, prepare directories and start worker thread"""
        self.app = app
        if not self.app.token.startswith("Bot"):
            logger.info("Not running on user accounts!")
            del (type(self).on_message_event, type(self).on_message_event_is_irrelevant)
            return

        self.trigger = app.config.get("ext_zmachine_bot_trigger", "!z")
        self.channels = set(str(x) for x in app.config.get("ext_zmachine_bot_channels", []))
        self.download_users = set(str(x) for x in app.config.get("ext_zmachine_bot_download_users", []))
        self.download_roles = set(str(x) for x in app.config.get("ext_zmachine_bot_download_roles", []))
        self.save_interval = int(app.config.get("ext_zmachine_bot_save_interval", 5)) * 60   # 0 = every message

        games_dir = app.config.get("ext_zmachine_bot_games_dir", os.path.join(peripherals.config_path, "zmachine"))
        self.games_dir = os.path.expanduser(games_dir)
        self.saves_dir = os.path.join(self.games_dir, "saves")
        os.makedirs(self.saves_dir, exist_ok=True)

        self.downloader = downloader.Downloader(save_dir=self.games_dir)
        self.sessions = {}   # channel_id: Session
        self.command_queue = queue.Queue()

        threading.Thread(target=self.worker, daemon=True).start()


    def on_message_event_is_irrelevant(self, message, optext):
        """Check if message is relevant or not"""
        if optext != "MESSAGE_CREATE":
            return False
        content = message["content"]
        return content == self.trigger or content.startswith(self.trigger + " ")


    def on_message_event(self, new_message):
        """Ran when message event is received"""
        if new_message["op"] != "MESSAGE_CREATE":
            return
        data = new_message["d"]
        if data["channel_id"] not in self.channels:
            return
        if data["user_id"] == self.app.my_id or data["user_id"] in self.app.blocked:
            return
        content = data["content"]
        if not (content == self.trigger or content.startswith(self.trigger + " ")):
            return
        text = data["content"][len(self.trigger):].strip()
        self.command_queue.put((data["channel_id"], text, data["user_id"]))


    def worker(self):
        """Worker thread that runs queued commands and autosaves when idle"""
        while True:
            try:
                channel_id, text, user_id = self.command_queue.get(timeout=IDLE_SAVE_CHECK)
            except queue.Empty:
                for channel_id, session in list(self.sessions.items()):
                    self.autosave(channel_id, session)
                continue
            try:
                reply, color = self.handle(channel_id, text, user_id)
            except Exception as e:
                logger.error(f"Z-machine command failed: {e}")
                reply = "**[Internal error]**"
                color = RED
            embeds = [{
                "type": "rich",
                "description": reply,
                "color": int(color.lstrip("#"), 16),
            }]
            self.app.discord.send_message(
                channel_id=channel_id,
                message_content="",
                embeds=embeds,
            )


    def handle(self, channel_id, text, user_id):
        """Run bot command or game input for the channel and return reply text and color"""
        if channel_id not in self.sessions:
            self.sessions[channel_id] = Session()
        session = self.sessions[channel_id]

        parts = text.split(None, 1)
        if not parts:
            return self.help_text(), CYAN
        word = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if word == "help":
            return self.help_text(), CYAN

        if word == "games":
            games = self.list_games()
            if not games:
                return "No games downloaded", CYAN
            lines = []
            for filename in games:
                tags = []
                if filename == session.game_name:
                    tags.append("loaded")
                if os.path.exists(os.path.join(self.saves_dir, channel_id, filename + ".json")):
                    tags.append("saved")
                lines.append(filename + (f" ({", ".join(tags)})" if tags else ""))
            return "\n".join(lines), CYAN

        if word == "load":
            if not arg:
                return "Specify game, see games", CYAN
            filename = self.find_game(arg)
            if not filename:
                return "Game not found, see games", ORANGE
            self.save_game(channel_id, session)
            self.close_game(session)
            session.game_name = filename
            if os.path.exists(os.path.join(self.saves_dir, channel_id, filename + ".json")):
                return f"Loaded {filename}, saved progress found. Use `continue` to resume or `new` to start over", CYAN
            return self.start_new(channel_id, session), PINK

        if word == "continue":
            if not session.game_name:
                return "No game loaded, use `load`", ORANGE
            if session.game:
                return f"Already playing **{session.game_name}**", ORANGE
            path = os.path.join(self.saves_dir, channel_id, session.game_name + ".json")
            if not os.path.exists(path):
                return "No saved progress, use `new`", ORANGE
            with open(path) as f:
                data = json.load(f)
            session.game = zinterface.ZMachine(os.path.join(self.games_dir, session.game_name))
            return session.game.load(data), PINK

        if word == "new":
            if not session.game_name:
                return "No game loaded, use `load`", ORANGE
            self.close_game(session)
            return self.start_new(channel_id, session), PINK

        if word == "save":
            if not session.game:
                return "No game running", ORANGE
            self.save_game(channel_id, session)
            return "Saved", CYAN

        if word == "stop":
            if not session.game:
                return "No game running", ORANGE
            self.save_game(channel_id, session)
            self.close_game(session)
            return "Saved and stopped, use `continue` to resume", CYAN

        if word == "download":
            time.sleep(0.5)   # for gateway to fetch roles
            roles = []
            for user in self.app.current_member_roles:
                if user["user_id"] == user_id:
                    roles = user["roles"]
                    break
            if user_id not in self.download_users and not self.download_roles.intersection(roles):
                return "You are not allowed to download games", ORANGE
            if not arg.startswith(("http://", "https://")) or not arg.split("?")[0].lower().endswith(GAME_EXTENSIONS):
                return "Specify direct url to a Z-machine file (.z1 - .z8)", ORANGE
            destination, detail = self.downloader.download(arg)
            if destination is None:
                return f"Download failed: {detail}", RED
            return f"Downloaded {detail}", CYAN

        if not session.game:
            return "No game running, use games, load and continue/new", ORANGE
        if text.lower() in BLOCKED_COMMANDS:
            return f"Command {text} is disabled, use bot commands save and stop instead", ORANGE
        output = session.game.step(text)
        if session.game.done:
            self.close_game(session)
            return output + "\n[game ended, use new to play again]", ORANGE
        session.unsaved = True
        self.autosave(channel_id, session)
        return output, PINK


    def help_text(self):
        """Return help message"""
        return (
            f"**Zmachine player commands:**\n"
            f"`{self.trigger} <command>` - send command to the running game\n"
            f"`{self.trigger} games` - list downloaded games\n"
            f"`{self.trigger} load <game>` - switch to game, saves the current one\n"
            f"`{self.trigger} continue` - resume saved progress of loaded game\n"
            f"`{self.trigger} new` - start loaded game from scratch\n"
            f"`{self.trigger} save` - save now\n"
            f"`{self.trigger} stop` - save and stop the game\n"
            f"`{self.trigger} download <url>` - download game (restricted)\n"
        )


    def list_games(self):
        """Return sorted names of downloaded game files"""
        return sorted(name for name in os.listdir(self.games_dir) if name.lower().endswith(GAME_EXTENSIONS))


    def find_game(self, name):
        """Return game file name matching file name or name without extension, or None"""
        name = name.lower()
        for filename in self.list_games():
            if name in (filename.lower(), os.path.splitext(filename)[0].lower()):
                return filename
        return None


    def start_new(self, channel_id, session):
        """Start the channel's loaded game from scratch, save it and return intro text"""
        session.game = zinterface.ZMachine(os.path.join(self.games_dir, session.game_name))
        text = session.game.start()
        session.unsaved = True
        self.save_game(channel_id, session)
        return text


    def save_game(self, channel_id, session):
        """Write progress of the channel's running game to its save file"""
        if not session.game or session.game.done:
            return
        path = os.path.join(self.saves_dir, channel_id, session.game_name + ".json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(session.game.dump(), f)
        session.last_save = time.time()
        session.unsaved = False


    def autosave(self, channel_id, session):
        """Save if there is unsaved progress and save interval has passed"""
        if session.unsaved and (self.save_interval == 0 or time.time() - session.last_save >= self.save_interval):
            self.save_game(channel_id, session)


    def close_game(self, session):
        """Stop the running game without saving"""
        if session.game:
            session.game.close()
        session.game = None
        session.unsaved = False
