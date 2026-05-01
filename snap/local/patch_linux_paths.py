from pathlib import Path


path = Path("functions/paths.py")
text = path.read_text(encoding="utf-8")
old = """def getAppDataFolder():
    if sys.platform == 'win32':
            app_data_folder = winreg.ExpandEnvironmentStrings("%appdata%")
    else:  # mac
        app_data_folder = os.path.join(os.path.expanduser("~"),
                                           "Library", "Application Support")
    return app_data_folder
"""
new = """def getAppDataFolder():
    if sys.platform == 'win32':
            app_data_folder = winreg.ExpandEnvironmentStrings("%appdata%")
    elif sys.platform == 'darwin':
        app_data_folder = os.path.join(os.path.expanduser("~"),
                                           "Library", "Application Support")
    else:
        app_data_folder = os.environ.get(
            "XDG_CONFIG_HOME",
            os.path.join(os.path.expanduser("~"), ".config"),
        )
    return app_data_folder
"""

if old not in text:
    raise SystemExit("Could not find getAppDataFolder() block to patch")

path.write_text(text.replace(old, new), encoding="utf-8")
