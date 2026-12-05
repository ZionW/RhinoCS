# Run in Rhino 9 for Mac using ScriptEditor (Python 3).
from pathlib import Path
import runpy

import Eto.Drawing as ed
import Eto.Forms as ef
import Rhino
import scriptcontext
from System import Action

LAUNCHER_KEY = "RhinoArcadeQuickLauncher"
GAME_PATH = Path(__file__).resolve().with_name("Rhino_Arcade_Trilogy.py")
WORKSPACE_GAME = Path.home() / "Desktop" / "Codex" / GAME_PATH.name


def install(doc, game_path=None):
    if doc is None:
        raise RuntimeError("請先開啟 Rhino 文件。")
    previous = scriptcontext.sticky.get(LAUNCHER_KEY)
    if previous is not None:
        if previous["serial"] == doc.RuntimeSerialNumber:
            previous["form"].BringToFront()
            return previous
        previous["form"].Close()

    path = Path(game_path) if game_path else GAME_PATH
    if not path.is_file() and game_path is None:
        path = WORKSPACE_GAME
    if not path.is_file():
        raise FileNotFoundError("請將 Rhino_Arcade_Trilogy.py 放在啟動器旁。")

    form = ef.Form()
    form.Title = "Rhino Arcade"
    form.Owner = Rhino.UI.RhinoEtoApp.MainWindowForDocument(doc)
    form.Resizable = False
    form.Topmost = False
    form.Location = ed.Point(35, 100)

    button = ef.Button()
    button.Text = "啟動遊戲"
    button.MinimumSize = ed.Size(146, 38)
    layout = ef.DynamicLayout()
    layout.Padding = ed.Padding(8)
    layout.AddRow(button)
    form.Content = layout
    state = {"form": form, "button": button, "serial": doc.RuntimeSerialNumber}

    def open_game(sender=None, args=None):
        try:
            module = runpy.run_path(str(path))
            running = scriptcontext.sticky.get(module["SESSION_KEY"])
            if running is not None and not running.closed and running.doc.RuntimeSerialNumber == state["serial"]:
                running.form.BringToFront()
                return running
            return module["launch"](doc)
        except Exception as error:
            Rhino.RhinoApp.WriteLine("遊戲啟動失敗：{}".format(error))
            raise

    def closed(sender, args):
        if scriptcontext.sticky.get(LAUNCHER_KEY) is state:
            scriptcontext.sticky.pop(LAUNCHER_KEY, None)

    state["open_game"] = open_game
    button.Click += open_game
    form.Closed += closed
    form.Show()
    scriptcontext.sticky[LAUNCHER_KEY] = state
    return state


if __name__ == "__main__":
    Rhino.RhinoApp.InvokeOnUiThread(Action(lambda: install(Rhino.RhinoDoc.ActiveDoc)))
