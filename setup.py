import os
import shutil
import subprocess

PACKAGES = ["fernz==0.0.4"]

def main(libraries):
    """Install specified packages in extension dir"""
    subprocess.run(["python", "-m", "venv", "env"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for lib in libraries:
        subprocess.run(
            ["./env/bin/python", "-m", "pip", "install", "--target=temp", lib],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    current_dir = os.getcwd()
    temp_dir = os.path.join(current_dir, "temp")
    if not os.path.exists(temp_dir):
        return
    for lib in libraries:
        lib_name = lib.split("<")[0].split(">")[0].split("=")[0]
        shutil.move(os.path.join(temp_dir, lib_name), os.path.join(current_dir, lib_name))
    shutil.rmtree(temp_dir)
    shutil.rmtree(os.path.join(current_dir, "env"))


if __name__ == "__main__":
    main(PACKAGES)
