import random

from fernz import FernzEnv

MAX_SEED = 2**31 - 1


class ZMachine:
    """Z-machine game session, wrapper around fernz"""

    def __init__(self, path, seed=None):
        """Prepare session for story file"""
        self.path = path
        self.seed = seed if seed is not None else random.randrange(MAX_SEED)
        self.env = None
        self.commands = []
        self.done = False


    def start(self):
        """Start game from the beginning and return intro text"""
        self.close()
        self.env = FernzEnv(self.path, seed=self.seed)
        observation, info = self.env.reset()
        self.commands = []
        self.done = False
        return observation.text


    def step(self, command):
        """Send command to the game and return output"""
        observation, reward, done, info = self.env.step(command)
        self.commands.append(command)
        self.done = bool(done)
        return observation.text


    def dump(self):
        """Return progress, seed and every command so far"""
        return {"seed": self.seed, "commands": list(self.commands)}


    def load(self, data):
        """Restore progress from save by replaying commands"""
        self.seed = data.get("seed", self.seed)
        text = self.start()
        for command in data.get("commands", []):
            text = self.step(command)
            if self.done:
                break
        return text


    def close(self):
        """Release the interpreter"""
        if self.env:
            self.env.close()
            self.env = None
