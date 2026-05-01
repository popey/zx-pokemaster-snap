from pathlib import Path
import re


path = Path("functions/paths.py")
text = path.read_text(encoding="utf-8")
pattern = re.compile(
    r"def getAppDataFolder\(\):\n"
    r"\s+if sys\.platform == 'win32':\n"
    r"\s+app_data_folder = winreg\.ExpandEnvironmentStrings\(\"%appdata%\"\)\n"
    r"\s+else:\s+# mac\n"
    r"\s+app_data_folder = os\.path\.join\(os\.path\.expanduser\(\"~\"\),\n"
    r"\s+\"Library\",\s+\"Application Support\"\)\n"
    r"\s+return app_data_folder\n",
    re.MULTILINE,
)
replacement = """def getAppDataFolder():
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
new_text, count = pattern.subn(replacement, text, count=1)
if count != 1:
    raise SystemExit("Could not find getAppDataFolder() block to patch")
path.write_text(new_text, encoding="utf-8")
