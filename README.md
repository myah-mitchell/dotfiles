# dotfiles

Personal dotfiles and the tools they configure: zsh, Zellij, Neovim (LazyVim), and about 50 command-line tools, all Catppuccin Mocha themed. [dfutil](https://github.com/myah-mitchell/dfutil) installs everything into `~/.local` and links the configs into `$HOME`, with no system-wide changes.

## Contents

- [Stack](#stack)
- [Prerequisites](#prerequisites)
- [Quick start](#quick-start)
- [Presets](#presets)
- [Keeping a machine up to date](#keeping-a-machine-up-to-date)
- [Remapping a laptop keyboard](#remapping-a-laptop-keyboard)
- [Migrating from install.sh](#migrating-from-installsh)
- [Layout](#layout)
- [Key bindings](#key-bindings)
- [Tools](#tools)
- [Notes](#notes)
- [License](#license)

## Stack

| Layer | Tool |
| --- | --- |
| Terminal | Any terminal emulator, or Zellij's own window with the `zellij-terminal` tool |
| Shell | [zsh](https://www.zsh.org/) |
| Prompt | [Starship](https://starship.rs/) |
| Multiplexer | [Zellij](https://zellij.dev/), with zjtabs, zjtaskbar, and zjhints bars |
| Editor | [Neovim](https://neovim.io/) (LazyVim) |
| Theme | [Catppuccin Mocha](https://catppuccin.com/) |
| Font | JetBrainsMono Nerd Font, or another you pick with `dfutil font set <name>` |

## Prerequisites

- Linux, x86_64 or aarch64, WSL2 included. The Zellij fork this repo pins publishes x86_64 builds only, so on aarch64 dfutil skips Zellij with a note and zsh starts a plain shell.
- git 2.35 or later (for the `zdiff3` merge style) and `curl`, installed through the system package manager. The `zsh` preset, and the presets that include it, also need zsh.
- A GitHub token in `GITHUB_TOKEN` for a first install, or a `gh auth login`. Unauthenticated GitHub API calls are capped at 60 an hour, and a first install looks up about 50 releases.

## Quick start

1. Download dfutil from its [latest release](https://github.com/myah-mitchell/dfutil/releases/latest) into a temporary directory. This copy only bootstraps: `dfutil apply` installs dfutil into `~/.local/bin` as one of the `base` tools, and refuses to link over a file it didn't put there.

   ```bash
   version=$(curl -fsSL https://api.github.com/repos/myah-mitchell/dfutil/releases/latest | sed -n 's/.*"tag_name": "\(.*\)".*/\1/p')
   boot=$(mktemp -d)
   curl -fsSL "https://github.com/myah-mitchell/dfutil/releases/download/$version/dfutil-$version-$(uname -m)-unknown-linux-musl.tar.gz" \
     | tar -xz -C "$boot" dfutil
   ```

2. Clone this repo to `~/.dotfiles` and record this host's presets in `~/.config/dfutil/host.toml`. Add presets after `base` with commas; see [Presets](#presets).

   ```bash
   "$boot/dfutil" init --repo https://github.com/myah-mitchell/dotfiles.git \
     --clone-to ~/.dotfiles --preset base
   ```

3. Install the tools and link the configs, then remove the bootstrap copy:

   ```bash
   "$boot/dfutil" apply
   rm -r "$boot"
   ```

   Any real file already at a config's path is moved aside as `<path>.bak.<timestamp>`.

4. Open a new terminal. The prompt, history search (`Ctrl+R`), and completions load. With the `zsh` preset, the shell is zsh. With the `zellij` preset, zsh also starts Zellij. With the `nvim` preset, Neovim installs its plugins the first time it opens.

## Presets

| Preset | Adds |
| --- | --- |
| `base` | dfutil itself, the core and CLI tools, themes, the Nerd Font on native Linux, and the config packages no other preset lists. The shell is bash, with the same prompt, history search, and completions |
| `zsh` | zsh with its plugins, aliases, and config. bash hands every interactive session to it |
| `zellij` | `zsh`, plus Zellij with its plugins and config. zsh starts it in every new terminal |
| `nvim` | Neovim with its config, and the tree-sitter CLI its parsers need. Without it, the editor is `vim`, `vi`, or `nano`, whichever the host has |
| `claude` | Claude Code, Node.js, ccstatusline, and claude-swap |
| `windows` | Under WSL2 only: the Nerd Font on the Windows side |
| `full` | `claude`, `zellij`, `nvim`, and `windows`, plus PowerShell and Neovim's heavier language servers (about 460MB) |
| `nushell` | Nushell as an optional second shell, with its config. zsh stays the login shell |
| `arch` | On Arch Linux: makepkg settings that stop AUR builds from making separate `-debug` packages |
| `nix` | For a host that has the [Nix](https://nixos.org) package manager: user settings that turn on flakes and the `nix` command. It doesn't install Nix; see [Nix](#nix) |
| `machine-git` | The GitHub CLI and git settings for Claude Code sessions on this machine: Claude's commits are signed with a key made for the machine, and pushes use a GitHub token limited to chosen repos. Your own git is unchanged |
| `kanata` | On an x86_64 laptop: [kanata](https://github.com/jtroo/kanata) with a keymap for the built-in keyboard, a tray icon that starts it at login, and the [Kanata Studio](https://github.com/helldio/kanata-studio) keymap editor. Needs the system setup in [Remapping a laptop keyboard](#remapping-a-laptop-keyboard) |
| `cargo` | Builds Rust tools from source instead of downloading them, and adds a weekly timer that cleans stale `target/` directories |

Use `full` on a Neovim workstation, `claude` on a machine that only needs Claude Code, and `base` alone on servers. Add `zsh`, `zellij`, and `nvim` to either of the last two where you want them. Change a host's presets with `dfutil preset select <name>` or `dfutil preset deselect <name>`, then run `dfutil apply`.

### Zellij in its own window

The `zellij` preset installs a build that runs inside another terminal. The `zellij-terminal` tool replaces it with a build that also opens its own window, using the same config and plugins. It needs x86_64 Linux with a desktop, glibc 2.39 or later (Ubuntu 24.04, Debian 13), and dfutil 0.1.1 or later.

Remove any launcher the current build made, since the new build doesn't overwrite one, then install the tool. It takes the place of the `zellij` tool:

```bash
ZELLIJ_DESKTOP_INTEGRATION=on zellij setup --uninstall-desktop-entry
dfutil install zellij-terminal
```

Then quit any running Zellij sessions, which are still on the old build. Open **Zellij** from the application menu, or run `zellij terminal`.

To go back, remove the launcher and uninstall the tool, which reinstalls the `zellij` tool:

```bash
ZELLIJ_DESKTOP_INTEGRATION=on zellij setup --uninstall-desktop-entry
dfutil uninstall zellij-terminal
```

### Nix

The `nix` preset links `~/.config/nix/nix.conf`, which turns on flakes and the `nix` command. It doesn't install Nix, because Nix needs a root-owned `/nix` and a system daemon, and dfutil makes no system-wide changes.

1. Install Nix. On Arch Linux, use the system package and start its daemon:

   ```bash
   sudo pacman -S nix
   sudo systemctl enable --now nix-daemon.socket
   ```

   On another distribution, run the official multi-user installer:

   ```bash
   sh <(curl --proto '=https' --tlsv1.2 -L https://nixos.org/nix/install) --daemon
   ```

2. Select the preset and apply it:

   ```bash
   dfutil preset select nix
   dfutil apply
   ```

3. Open a new terminal and run a package to check the setup:

   ```bash
   nix run nixpkgs#hello
   ```

   It prints `Hello, world!`.

zsh puts a package installed with `nix profile` ahead of the system's copy on `PATH`, and behind the tools dfutil installs.

## Keeping a machine up to date

| Command | Does |
| --- | --- |
| `dfutil` | Opens the terminal UI: tools with their installed and available versions, presets, palettes, and dotfiles |
| `dfutil status` | Lists every tool with its installed version, the newest version its pin allows, and the pin |
| `dfutil update` | Pulls this repo, then installs whatever changed |
| `dfutil sync` | Copies local edits to rendered files back into their templates, pulls, and redeploys |
| `dfutil schedule enable` | Runs `dfutil update` on a timer |
| `dfutil rollback <tool>` | Switches a tool back to the version it had before its last install |

## Remapping a laptop keyboard

The `kanata` preset makes a laptop's built-in keyboard behave like the Keyball66 keymap: layers, and keys that do one thing when tapped and another when held. [Built-in keyboard](#built-in-keyboard) lists the keys. An external keyboard is left alone.

kanata reads the keyboard and types through a virtual one, which takes group membership and a udev rule that dfutil can't install. Set those up once per laptop, then select the preset.

1. Install the library the tray icon needs. On Arch Linux:

   ```bash
   sudo pacman -S libayatana-appindicator
   ```

2. Create the `uinput` group, and add yourself to it and to `input`:

   ```bash
   sudo groupadd --system uinput
   sudo usermod -aG input,uinput "$USER"
   ```

3. Give the `uinput` group the virtual keyboard device, and load its driver at boot:

   ```bash
   echo 'KERNEL=="uinput", MODE="0660", GROUP="uinput", OPTIONS+="static_node=uinput"' \
       | sudo tee /etc/udev/rules.d/99-uinput.rules
   echo uinput | sudo tee /etc/modules-load.d/uinput.conf
   ```

4. Reboot, so the rule and your new groups take effect.
5. Check the setup:

   ```bash
   sh ~/.dotfiles/scripts/kanata-check.sh
   ```

   ```text
   kanata: system setup is complete
   ```

6. Select the preset and install it:

   ```bash
   dfutil preset select kanata
   dfutil apply
   ```

7. Log out and back in. The kanata-tray icon appears in the system tray, and holding `Space` while pressing `H` moves the cursor left.

To stop kanata when a keymap goes wrong, hold the physical `Left Ctrl`, `Space`, and `Esc` keys together. The keyboard then works unmapped. To start kanata again, choose the keymap in the kanata-tray menu.

The keymap captures one keyboard by name, `Microsoft Surface 045E:09AE`. On another laptop, run `kanata --list` and put that keyboard's name in `linux-dev-names-include` in `kanata/kanata.kbd`.

### Editing the keymap in Kanata Studio

The preset installs Kanata Studio, a visual editor, with a physical layout for the Surface Laptop 4's keyboard. The layout's top row shows what the function keys send with `Fn`.

1. Open **Kanata Studio** from the application launcher.
2. Click **Open…** and choose `~/.dotfiles/kanata/kanata.kbd`. Open the file in the repo, not the link in `~/.config/kanata`, which a save would replace with a real file.
3. Choose **Surface Laptop 4 (US)** in the *Physical layout* list.
4. Edit the keys, then click **Save**.
5. Load the saved keymap: in the kanata-tray menu, click **Built-in keyboard** to stop kanata, then click it again.

Leave Studio's *Run* and *Run on Login* options off. kanata-tray already runs kanata, and a second copy fails to start.

Studio has no button that removes a key's binding. Bind the key to itself on the base layer, or to *transparent* on another layer.

## Migrating from install.sh

A host that ran `install.sh` switches to dfutil in place. dfutil refuses to overwrite real files and links it doesn't recognize, and names the path when it does, so the files `install.sh` put outside this repo come off before the first apply, and its leftover state comes off after it. Run the steps in order.

1. Pull the latest commit, which has `dfutil.toml` and no `install.sh`:

   ```bash
   git -C ~/dotfiles pull
   ```

2. Download dfutil as in step 1 of [Quick start](#quick-start), then record this host's presets. Pick them to match the flags `install.sh` ran with. `base` is always selected, so list it first. `install.sh` always set up zsh, Zellij, and Neovim, so add `zellij` (which includes `zsh`) and `nvim` to keep them:

   | `install.sh` flag | Preset |
   | --- | --- |
   | `--claude` | `claude` |
   | `--full` | `full`, which includes `claude`, `zellij`, and `nvim` |
   | `--windows` | `windows` |
   | `--nushell` | `nushell` |
   | `--cargo` | `cargo` |

   ```bash
   "$boot/dfutil" init --repo ~/dotfiles --preset base,zellij,nvim,claude
   ```

   The example is for a host that ran with `--claude`. Separate presets with commas, or repeat `--preset`.

3. If the host ran with `--claude` or `--full`, remove the Node.js that `install.sh` merged into `~/.local` as real files. This also deletes any other global npm package in `~/.local/lib/node_modules`.

   ```bash
   rm -rf ~/.local/bin/node ~/.local/bin/npm ~/.local/bin/npx ~/.local/bin/corepack \
     ~/.local/bin/ccstatusline ~/.local/lib/node_modules ~/.local/include/node \
     ~/.local/share/doc/node ~/.local/share/man/man1/node.1 \
     ~/.local/share/systemtap/tapset/node.stp
   ```

4. If the host ran with `--claude` or `--full`, uninstall claude-swap. Its accounts are stored separately and stay.

   ```bash
   uv tool uninstall claude-swap
   ```

5. If the host ran with `--full`, remove PowerShell:

   ```bash
   rm -rf ~/.local/lib/powershell ~/.local/bin/pwsh
   ```

6. Install the tools and link the configs, then remove the bootstrap copy:

   ```bash
   "$boot/dfutil" apply
   rm -r "$boot"
   ```

   Links into the repo are replaced without `.bak` backups: the tool links in `~/.local/bin` that point into `~/dotfiles/bin/.local/bin`, and every config link. The zsh plugin directories are replaced too. Links into a different checkout, such as an older clone at another path, aren't recognized. If `dfutil apply` stops on a path, it names the path; remove it if `install.sh` created it, and run `dfutil apply` again.

7. Remove the state `install.sh` left behind: the downloaded tools in `~/dotfiles/bin` (untracked in git), the version records, the per-tool init scripts for zsh and Nushell, the git filter config, and the run log.

   ```bash
   rm -rf ~/dotfiles/bin
   rm -f ~/.local/bin/.versions ~/.local/bin/.versions-repos
   rm -f ~/.local/share/zoxide/init.zsh ~/.local/share/atuin/init.zsh \
     ~/.cache/starship/init.zsh ~/.cache/carapace/init.zsh
   rm -f ~/.local/share/zoxide/init.nu ~/.local/share/atuin/init.nu \
     ~/.cache/starship/init.nu ~/.cache/carapace/init.nu
   git -C ~/dotfiles config --remove-section filter.homepath
   rm -f ~/.local/state/dotfiles/install.log
   ```

8. Open a new terminal and check it. The prompt renders, zsh starts Zellij, and `dfutil status` lists every tool with its installed version.

## Layout

Each top-level directory with a `[packages.<name>]` entry in `dfutil.toml` is a package. dfutil links every file in it to the same path under `$HOME`, or under the package's `target` directory when its entry sets one:

```text
zsh/.zshrc                      -> ~/.zshrc
zsh/.config/zsh/aliases.zsh     -> ~/.config/zsh/aliases.zsh
git/.gitconfig                  -> ~/.gitconfig
zellij/config.kdl.tmpl          -> ~/.config/zellij/config.kdl
nvim/init.lua                   -> ~/.config/nvim/init.lua
ssh/config                      -> ~/.ssh/config
```

A package whose files all belong in one directory sets `target` and keeps them at its top level, as `zellij`, `nvim`, and `ssh` do here. The `zsh` and `git` packages set none, because their files go to more than one place.

A file ending in `.tmpl` is rendered with this host's variables and palette, and the rendered copy is linked without the suffix. A package's `.linkignore` lists files that aren't linked, one glob per line.

| Path | Holds |
| --- | --- |
| `dfutil.toml` | Tools, pins, packages, and presets |
| `palettes/` | The color names of the four Catppuccin flavors, for templates. `dfutil palette set catppuccin-latte` recolors the templated files only |
| `scripts/` | Install helpers that dfutil's script tools run, plus `yubikey-ssh-keys.sh` |
| `.github/` | The weekly workflow that opens a PR when a pinned version falls behind upstream |

## Key bindings

### Zellij

Zellij's default bindings apply, with these changes:

| Keys | Action |
| --- | --- |
| `Ctrl+h`, `Ctrl+j`, `Ctrl+k`, `Ctrl+l` | Move between Zellij panes, and between Neovim splits |
| `Alt+h`, `Alt+l` | Move focus left or right, onto the next tab at the edge |
| `Alt+j`, `Alt+k` | Move focus down or up |
| `Ctrl+w` | Move mode |
| `Ctrl+y` | Copy the selection |
| `Ctrl+g` | Lock or unlock Zellij (full passthrough to the focused app) |

Zellij's other modes keep their default keys, such as `Ctrl+p` for panes, `Ctrl+t` for tabs, `Ctrl+s` for scroll and search, and `Ctrl+o` for sessions. Its tmux mode is turned off, so `Ctrl+b` reaches the shell.

In scroll and search mode, `y` or `Ctrl+C` copies the selection and stays in the mode.

The top bar shows the tabs (zjtabs). The bottom bars show the floating panes, session name, and time (zjtaskbar), and the mode with its keybinding hints (zjhints).

### Unified pane and split navigation

`Ctrl+h/j/k/l` moves across Zellij panes and Neovim splits as one grid:

- In a terminal pane, the keys move Zellij focus.
- When nvim, fzf, zoxide, atuin, or tmux is focused, [zellij-autolock](https://github.com/fresh2dev/zellij-autolock) locks Zellij so the app gets the keys.
- In Neovim, [zellij-nav.nvim](https://github.com/swaits/zellij-nav.nvim) moves between splits, and at the edge of the window moves to the next Zellij pane.

### zsh

| Keys | Action |
| --- | --- |
| `Ctrl+R` | Search history (atuin) |
| `Ctrl+F` | Pick a file with fzf and insert its path |

### Built-in keyboard

With the `kanata` preset, these keys on the laptop's own keyboard change. Every other key is unchanged.

| Key | Tap | Hold |
| --- | --- | --- |
| `D` | D | Alt |
| `F` | F | Ctrl |
| `Space` | Space | The navigation layer |
| `Right Alt` | | The function layer |
| `` ` `` | Esc | |
| `Tab` | `` ` `` | |
| `Caps Lock` | Tab | |

A key counts as held after 200 ms. The left column matches the Keyball66, which has Esc above `` ` `` and Tab on the home row.

The navigation layer, while `Space` is held:

| Keys | Send |
| --- | --- |
| `1` to `0` | F1 to F10 |
| `` ` `` | `` ` `` |
| `H`, `J`, `K`, `L` | Left, Down, Up, Right |
| `Y`, `U`, `I`, `O` | Home, Page Down, Page Up, End |

The function layer, while `Right Alt` is held:

| Keys | Send |
| --- | --- |
| `1` to `0` | F11 to F20 |
| `J`, `K`, `L` | Left, middle, and right mouse buttons |

## Tools

### Shell and editor

`starship`, `atuin`, `zoxide`, `carapace`, and `yazi`. The `zellij`, `nvim`, and `nushell` presets add `zellij`, `nvim`, and `nu`.

### CLI tools

| Tool | Alias | Purpose |
| --- | --- | --- |
| [bat](https://github.com/sharkdp/bat) | `cat` | Syntax-highlighted cat |
| [fd](https://github.com/sharkdp/fd) | `find` | Fast find |
| [ripgrep](https://github.com/BurntSushi/ripgrep) | `grep` | Fast grep |
| [ripgrep-all](https://github.com/phiresky/ripgrep-all) | | Grep PDFs, archives, and more (x86_64 only) |
| [eza](https://github.com/eza-community/eza) | `ls` | `ls` replacement |
| [fzf](https://github.com/junegunn/fzf) | | Fuzzy finder |
| [zoxide](https://github.com/ajeetdsouza/zoxide) | `cd` | Frecency-based cd |
| [yazi](https://github.com/sxyazi/yazi) | `y` | File manager |
| [lazygit](https://github.com/jesseduffield/lazygit) | `lg` | Git TUI |
| [serpl](https://github.com/yassinebridi/serpl) | | Search and replace across files |
| [difftastic](https://github.com/Wilfred/difftastic) | `diff` | Structural diff, and git's default diff |
| [delta](https://github.com/dandavison/delta) | `gdd`, `gdds` | Syntax-highlighting pager for unified diffs |
| [diffnav](https://github.com/dlvhdr/diffnav) | `gdn`, `gdns` | File-tree diff browser built on delta |
| [procs](https://github.com/dalance/procs) | `ps` | Process viewer (x86_64 only) |
| [tailspin](https://github.com/bensadeh/tailspin) | `tail` | Highlighted log viewer |
| [viddy](https://github.com/sachaos/viddy) | `watch` | `watch` with history |
| [bottom](https://github.com/ClementTsang/bottom) (`btm`) | | System monitor |
| [gping](https://github.com/orf/gping) | | Ping with a graph |
| [trippy](https://github.com/fujiapple852/trippy) (`trip`) | | Network tracer |
| [sd](https://github.com/chmln/sd) | | Find and replace, not a `sed` alias (x86_64 only) |
| [choose](https://github.com/theryangeary/choose) | | `cut` and `awk` alternative (x86_64 only) |
| [ouch](https://github.com/ouch-org/ouch) | | Compress and decompress any format |
| [7-Zip](https://github.com/ip7z/7zip) (`7zz`) | | Archive tool |
| [jq](https://github.com/jqlang/jq) | | JSON processor |
| [glow](https://github.com/charmbracelet/glow) | | Markdown renderer |
| [mdcat](https://github.com/BIRSAx2/mdcat) | | Markdown renderer with images and links (x86_64 only) |
| [tealdeer](https://github.com/tealdeer-rs/tealdeer) (`tldr`) | | tldr pages |
| [presenterm](https://github.com/mfontanini/presenterm) | | Terminal slideshows (x86_64 only) |
| [asciinema](https://github.com/asciinema/asciinema) | | Terminal recording |
| [ruff](https://github.com/astral-sh/ruff) and [uv](https://github.com/astral-sh/uv) | | Python linting and packaging |
| [tree-sitter](https://github.com/tree-sitter/tree-sitter) | | Parser CLI for Neovim's treesitter (`nvim` preset) |

To run the system binary instead of an alias, use zsh's `command` builtin, for example `command ls -la`.

## Notes

- Neovim's AI integration is the Claude Code sidebar, [claudecode.nvim](https://github.com/coder/claudecode.nvim), on `<leader>ac`.
- VS Code's integrated terminal gets a plain shell, without Zellij.
- One ssh-agent runs per host, at `~/.ssh/agent/<host>.sock`, shared by every shell.
- To retrieve SSH keys stored on a YubiKey, run `scripts/yubikey-ssh-keys.sh` with the key plugged in. Under WSL2 the key has to be passed through with usbipd first; see `CLAUDE.md`.
- `mosh` has no release binaries, so install it through the system package manager if you want it.

## License

Copyright (c) 2026 Myah Mitchell. Licensed under the [MIT License](LICENSE).
