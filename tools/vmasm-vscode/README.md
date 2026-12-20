# LostMod VM Assembly syntax

This VS Code language extension registers `.vmasm` files and highlights VM
instructions, `EXE` commands, function labels, comments, immediates, RAM
symbols, and current/target object fields. The color palette is in
`settings.example.json`; copy its settings into the workspace or user settings
to use the same colors in another checkout. This repo ignores `.vscode/`, so
the current workspace settings are local.

To package and install the local extension:

```sh
cd tools/vmasm-vscode
npx --yes @vscode/vsce package --out /tmp/lostmod-vmasm.vsix
code --install-extension /tmp/lostmod-vmasm.vsix
```

Reload the VS Code window after installation if an open `.vmasm` file is not
highlighted immediately.
