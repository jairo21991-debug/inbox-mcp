# vhs tape — regenerate the README demo GIF with: vhs demo.tape
Output "demo.gif"

Set Shell "bash"
Set FontSize 17
Set Width 1140
Set Height 760
Set Padding 22
Set Theme "Catppuccin Mocha"

Hide
Type "cd /Users/john/Claude/inbox-mcp && source .venv/bin/activate && clear"
Enter
Show

Sleep 600ms
Type "python demo.py"
Enter
Sleep 15s
