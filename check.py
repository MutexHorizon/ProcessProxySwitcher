"""Read-only checks. No service writes or network connections."""
import runpy
from pathlib import Path

app = runpy.run_path(str(Path(__file__).with_name("app.pyw")))
match = app["covered"]
rules = app["patterns"]("Codex")
assert match("ChatGPT.exe", rules)
assert match(r"Z:\WindowsApps\OpenAI.Codex_99_x64__2p2nqsd0c76g0\app\helper.exe", rules)
assert not match(r"Z:\WindowsApps\Unrelated\app\helper.exe", rules)
assert not match(r"Z:\Other\node.exe", app["tools"]["Node.js · Codex"])
assert app["describe"]([1, 1, 0, 0, 1, 0]) == "分流转发"
print("Checks passed")
