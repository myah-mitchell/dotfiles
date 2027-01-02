# Architecture and design decisions

This file is for Claude Code sessions working in this dotfiles repo. It records why things are set up the way they are, so a session can make changes without reading every config file first.

## Contents

- [Zellij mode architecture](#zellij-mode-architecture)
- [Unified Ctrl+hjkl navigation](#unified-ctrlhjkl-navigation)
- [Zellij status bar and plugin loading](#zellij-status-bar-and-plugin-loading)
- [Zsh](#zsh)
- [Nushell: optional secondary shell](#nushell-optional-secondary-shell)
- [dfutil](#dfutil)
- [Deliberate omissions](#deliberate-omissions)
- [Diff tools: difftastic, delta, diffnav](#diff-tools-difftastic-delta-diffnav)
- [Alias priority chain](#alias-priority-chain)
- [WSL2](#wsl2)
- [Neovim (LazyVim)](#neovim-lazyvim)
- [Claude Code integration](#claude-code-integration)
- [Theme](#theme)
- [Kanata](#kanata)
- [Nix](#nix)
- [Plugin risk notes](#plugin-risk-notes)
- [Pinned-version checks](#pinned-version-checks)
- [Keeping private strings out of the repo](#keeping-private-strings-out-of-the-repo)
- [SSH: YubiKey resident key retrieval](#ssh-yubikey-resident-key-retrieval)

## Zellij mode architecture

Zellij's default keybindings stay (`keybinds clear-defaults=false`), with a handful of changes on top. Two modes matter. Don't conflate them.

| Mode | What it is | When active |
| --- | --- | --- |
| `normal` | Default mode | All terminal use |
| `locked` | Zellij's built-in full passthrough | Managed by zellij-autolock, or `Ctrl g` by hand |

`normal` adds `Ctrl w` for move mode, because move mode's default `Ctrl h` is taken by pane focus. `Ctrl+hjkl` (pane focus) and `Ctrl g` (lock) are bound in `shared_except "locked"`, and `Alt+hjkl` and `Ctrl y` (copy) in `shared`. Zellij's other modes (pane, tab, resize, scroll, session) keep their default entry keys. In `scroll` and `search`, `y` and `Ctrl c` copy the selection without leaving the mode.

Zellij's `tmux` mode is turned off: `shared_except "locked"` unbinds its default `Ctrl b` entry key, so `Ctrl b` reaches the shell, and the config has no `tmux` block and no TMUX pill in zjstatus or zjhints. To bring it back, bind a key to `SwitchToMode "tmux"` and add a `mode_tmux` format to both bars.

`locked` mode sends every keystroke straight to the focused pane. Its only binding is the `Ctrl g` escape hatch, which also re-enables zellij-autolock; the `Ctrl g` that enters it disables autolock, so a hand lock isn't undone the next time focus moves. `zellij-autolock` switches to it based on the focused process and back out when that process closes. Don't add keybindings to `locked` beyond the escape hatch.

## Unified Ctrl+hjkl navigation

Two components work together:

1. `fresh2dev/zellij-autolock` (Zellij plugin) watches the focused process. It switches Zellij to `locked` when one of its `triggers` is focused (`nvim|hx|fzf|zoxide|atuin|tmux`, set as `lock_regex` in `zellij/config.kdl.tmpl`) and back to `normal` when it closes.
2. `swaits/zellij-nav.nvim` (Neovim plugin) handles `Ctrl+hjkl` inside Neovim. It moves between splits, and at a window edge calls `zellij action move-focus` to move to the adjacent Zellij pane.

The result: `Ctrl+hjkl` moves between Zellij panes in the terminal, between Neovim splits inside nvim, and across the boundary between the two.

## Zellij status bar and plugin loading

`zellij/layouts/default.kdl` renders a zjtabs tab bar at the top, and a zjtaskbar taskbar (floating panes, session name, clock) and a zjhints bar (mode, keybinding hints) at the bottom. Its zjstatus bar is commented out, so the weather, system info, and notification pills aren't shown. Each plugin is configured in the `plugins { ... }` block. In `config.kdl.tmpl` every color is a `{{ palette.<name> }}` placeholder that dfutil fills from `palettes/` (see [Theme](#theme)).

### Plugins load from local files

`config.kdl.tmpl` references every plugin as `file:{{ prefix }}/share/zellij/plugins/<name>.wasm`, which renders to `~/.local/share/zellij/plugins/<name>.wasm` for a user-scope install. dfutil installs each plugin as a `github` tool whose `links` entry puts its `.wasm` there. A live `https://` location, or a dead pinned tag, would block every new terminal, because these plugins load on every `zellij_autostart`.

A plugin's version is its `pin` in `dfutil.toml`, and the tool names must stay in lockstep with the plugin names used in `config.kdl.tmpl`. A pin is an exact release tag (`tag:0.3.0`), or a tag prefix ending in `*`, which installs the newest release whose tag starts with the prefix, prereleases included. A prefix pin picks up a newer release on the next `dfutil apply` or `dfutil update`. Keep prefix pins to repos you control: the weekly workflow skips them, so a release that adds a permission scope arrives unchecked (see [Plugin permission pre-seeding](#plugin-permission-pre-seeding)).

The plugins:

| Plugin | Source | Notes |
| --- | --- | --- |
| `zellij-autolock.wasm` | `fresh2dev/zellij-autolock` | Tagged release |
| `zjstatus.wasm` | `myah-mitchell/zjstatus` fork | Temporary fork; the comment above `[tools.zjstatus]` names the upstream pin to restore. Configured in `config.kdl.tmpl`, but commented out of the layout |
| `zellij-newtab-plus.wasm` | `AlexZasorin/zellij-newtab-plus` | Tagged release. Installed and granted permissions, but not loaded by `config.kdl.tmpl` or any layout, and no binding uses it |
| `zjhints.wasm` | `myah-mitchell/zjhints` | Own repo; temporarily tracks the `ea-v0.6.0-*` prerelease builds |
| `zjtabs.wasm` | `myah-mitchell/zjhints` | Tab bar. Ships in zjhints' releases, on the same `ea-v0.6.0-*` pin |
| `zjtaskbar.wasm` | `myah-mitchell/zjhints` | Taskbar for floating panes. Ships in zjhints' releases, on the same `ea-v0.6.0-*` pin |

zellij itself is also temporarily installed from the `myah-mitchell/zellij` fork (see the `TEMPORARY` comment on `[tools.zellij]`). That fork publishes only a linux-x86_64 asset, so on aarch64 dfutil skips zellij with a note, and `zellij_autostart` in `.zshrc` returns when `zellij` isn't on `PATH`, which leaves a plain shell. Its `pin` is the prefix `fork-ea-v0.46.7-*`, which tracks the fork's `ea-v0.46.7` prerelease builds, because the fork's nightlies are built from plain upstream main without the fork's patches; switch it to `nightly-*` once they include them (see [Pinning a tool](#pinning-a-tool)). zjhints needs that fork at `fork-v0.46.2` or later.

### The Zellij terminal

`zellij terminal` opens Zellij in its own window, with no other terminal emulator. Only the glibc build can do that: the static musl build that `[tools.zellij]` installs has the subcommand but exits with an error. `[tools.zellij-terminal]` installs the glibc build of the same fork, which is also the full multiplexer, and needs glibc 2.39 or later.

- Both tools link `~/.local/bin/zellij`, so a host gets one. `replaces = ["zellij"]` drops `zellij` wherever `zellij-terminal` is selected, and brings it back when it no longer is. `replaces` needs dfutil 0.1.1 or newer: 0.1.0 ignores the key, so installing `zellij-terminal` there fails with the link already taken.
- Don't add `zellij-terminal` to the `zellij` preset. It would replace `zellij` on every host with that preset, including hosts with no desktop or an older glibc. A host turns it on with `dfutil install zellij-terminal`.
- The two tools share a `repo` and `pin`. Change them together.
- The pinned release must have a `linux-gnu` archive. The fork's `builds.toml`, on its `fork-tooling` branch, lists the targets of each build series.
- `post_install` runs Zellij's own `setup --install-desktop-entry`, which writes a launcher for `~/.local/bin/zellij` and its icons. dfutil doesn't track those files, so uninstalling the tool leaves them. A launcher that already exists is left alone.

#### Font and colors

The `terminal` block in `config.kdl.tmpl` sets the window's font and its sixteen ANSI colors. Without the block, the window uses a system monospace font and the standard ANSI colors, which shows in any program that uses the terminal's own colors, such as dfutil. Programs that send exact RGB colors look right either way.

### Plugin permission pre-seeding

Each plugin's `request_permission()` needs a one-time interactive approval, shown in the plugin's own pane. zjstatus and zellij-autolock live in unfocused, size-1, borderless panes, so that prompt is easy never to see, and the plugin then sits inert with no error. Each plugin's `post_install` in `dfutil.toml` runs `scripts/zellij-seed-permissions.sh` with the plugin's scope list, which pre-writes the grants to `~/.cache/zellij/permissions.kdl` without touching grants for other plugins. If a plugin bump starts requesting new permission scopes, update that list: the next run adds any scope missing from that plugin's existing block and keeps scopes approved by hand.

### Executable scripts

The five scripts in `zellij/scripts/` (`weather.py`, `sysinfo.py`, `battery.py`, `clip-clean.py`, `resurrect-hook.sh`) must stay executable in git. zjstatus, Zellij, and Neovim's clipboard provider invoke them directly, so a missing exec bit fails silently as `Permission denied`: copy, the pills, or Claude session resurrection just stop working, with no error in the terminal.

zjstatus's `command_weather_command`, `command_sysinfo_command`, `command_battery_command`, and Zellij's `copy_command` need real absolute paths to those scripts. zjstatus execs commands directly: its `src/widgets/command.rs` splits the config string into argv and hands it to `run_command`, with no shell and no `~` or `$HOME` expansion. `config.kdl.tmpl` writes the paths with `{{ home }}`, which dfutil renders per host.

Neovim's clipboard `copy` entry in `nvim/lua/config/autocmds.lua` has the same no-shell-expansion constraint, but it's Lua, evaluated on the machine running it, so it computes the path with `vim.fn.expand("~/.config/zellij/scripts/clip-clean.py")`. If another file has this problem, check whether it's executable config that can compute its own path before reaching for a template variable.

## Zsh

zsh is the primary shell, on hosts with the `zsh` preset. Without it, `.bashrc` stays in bash, sets the few variables the `base` configs need, and sources `init.bash`. The zsh config lives in the `zsh` package, laid out flat under `$HOME` like the `bash` package rather than XDG-nested, because zsh's bootstrap files have no built-in `$XDG_CONFIG_HOME` awareness and relocating them with `ZDOTDIR` needs a fragile bootstrap trick.

| File | Deployed to | Holds |
| --- | --- | --- |
| `zsh/.zshenv` | `~/.zshenv` | Environment variables only. Sourced by every zsh invocation, including scripts. |
| `zsh/.zshrc` | `~/.zshrc` | Everything else: history and completion options, tool-init sourcing, `zellij_autostart`, the `y` and `sudo` wrappers, keybindings, plugin loading |
| `zsh/.config/zsh/aliases.zsh` | `~/.config/zsh/aliases.zsh` | Aliases, sourced from `.zshrc` |

### Tool-init scripts

Shell-init scripts are sourced from a fixed, pre-generated path rather than generated on the fly, for the same reason the Zellij plugins are local files: they're sourced on every new shell, so generating them each time would add latency to every terminal.

dfutil writes every tool's init script under `~/.local/share/dfutil/init/` and concatenates the ones for each selected shell into `init.zsh`, `init.bash`, and `init.nu` there, sourcing tools in name order (atuin, carapace, starship, zoxide). `.zshrc` sources `init.zsh` when it exists, `.bashrc` does the same with `init.bash`, and `config.nu` does the same with `init.nu`. A new tool that generates an init script declares it as `init.<shell>` in `dfutil.toml`.

### History

`.zshrc` sets `HISTFILE`, `HISTSIZE`, and `SAVEHIST` plus `setopt SHARE_HISTORY INC_APPEND_HISTORY`. That's only zsh's own backing store; atuin owns searchable history, bound to `Ctrl+R` by its init script. If per-session history isolation is ever wanted, layer it on through atuin's session filtering, since zsh has no shell-level setting for it.

### Plugins

`zsh-autosuggestions`, `zsh-syntax-highlighting`, and `zsh-you-should-use` are loaded directly, not through a framework like oh-my-zsh. Starship, atuin, zoxide, and carapace already own the prompt, history, and completion, so a framework would only add redundant machinery.

They're pinned in `dfutil.toml`, each a script tool with `versions = "tags"` and an exact tag as its `pin`. None of them publish GitHub Releases, so `scripts/install-zsh-plugin.sh` downloads the source tarball at the resolved tag (`github.com/<repo>/archive/refs/tags/<tag>.tar.gz`) into the tool directory and links it at `~/.local/share/zsh/plugins/<name>/`, replacing a real directory left there by hand. `.zshrc` sources each plugin's `.plugin.zsh` from there.

`zsh-syntax-highlighting` must be sourced last, after anything else that wraps zle widgets, or it breaks other plugins' keybindings. Both highlighting plugins are Catppuccin Mocha colored: `zsh-syntax-highlighting` through the downloaded theme (see [Theme](#theme)), `zsh-autosuggestions` through a hand-set `ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE`, since no official port exists for it.

### The sudo wrapper

`sudo`'s `secure_path` in `/etc/sudoers` replaces `PATH`, so `sudo bat` or `sudo rg` can't find tools in `~/.local/bin`. The `sudo` wrapper function in `.zshrc` re-injects `PATH` to fix that.

### The SSH agent

`.zshrc` runs one ssh-agent per host, shared by every shell on it, at `~/.ssh/agent/<host>.sock` (the short hostname). Every shell exports that path as `SSH_AUTH_SOCK`, so Zellij panes and long-lived shells keep working after the agent restarts. The per-host name gives each host its own agent even when the home directory is shared.

Each interactive shell checks that the agent answers, rather than that the socket file exists, because a crashed or killed agent leaves its socket behind. `ssh-add -l` exits 2 when nothing is listening; on that, or after three seconds without an answer, the shell kills the old agent and starts a new one.

- The three-second limit is polled in zsh with `zselect`. Coreutils `timeout` would add about 100ms to every shell start, and a healthy agent answers in a few milliseconds.
- A `zsystem flock` on `<host>.lock` serializes the check, so shells that open together, such as a resurrected Zellij session's panes, start one agent between them. `zsystem flock` doesn't create a missing lock file, so the file is touched first.
- The old agent is killed only if `/proc/<pid>/comm` says `ssh-agent`, so a recycled PID in `<host>.pid` can't kill an unrelated process.

### VS Code terminals

`zellij_autostart` skips Zellij when `TERM_PROGRAM` is `vscode`, which VS Code and its forks set in the integrated terminal, locally and over Remote-SSH. It also skips it when `VSCODE_RESOLVING_ENVIRONMENT` is set: VS Code starts a hidden interactive shell to read the environment, and Zellij would otherwise start inside it.

### Background: the move from Nushell

The primary shell was Nushell until its structured-data model proved incompatible with too many bash-oriented guides and scripts. The last Nushell-based commit is tagged `pre-zsh-migration`. Two Nushell-era helpers have no zsh equivalent because zsh doesn't need them: the `nr <tool>` escape hatch (zsh's builtin `command <tool>` or `\<tool>` bypasses an alias) and a custom `sudo!!` function (zsh's `!!` history expansion makes `sudo !!` work as is). Nushell's per-session history isolation was also left behind; see [History](#history).

## Nushell: optional secondary shell

dfutil's `nushell` preset makes `nu` available to launch by hand. zsh stays the default shell either way.

### What the preset installs

- The `nu` tool, a prebuilt binary.
- The `nushell` config package, selected only by this preset so machines that never asked for `nu` don't get an inert `~/.config/nushell`.
- The `nushell-extras` script tool. It downloads the official `catppuccin/nushell` theme into `~/.config/nushell/themes/catppuccin_mocha.nu` and creates an empty `~/.config/nushell/secrets.nu`, pre-created because Nu's `source` is resolved at parse time and errors if the file is missing.
- `shells = ["nushell"]`, so dfutil writes `init.nu` beside `init.zsh` (see [Tool-init scripts](#tool-init-scripts)).

### Package layout

The package sets `target = ".config/nushell"`, where Nu looks for its config, and holds `env.nu`, `config.nu`, and `autoload/aliases.nu` at its top level.

`env.nu` mirrors the variables in `zsh/.zshenv` (PATH with its Nix profile entries, XDG dirs, editor, diff, ripgrep, bat, eza, fzf, zellij, starship, pager, locale, color), minus four things zsh owns: sourcing Nix's profile script (see [Nix](#nix)), the ssh-agent bootstrap (any `nu` launched from zsh inherits `SSH_AUTH_SOCK`), WSL clipboard handling (done by `clip-clean.py` at the Zellij and Neovim layer; see [Clipboard](#clipboard)), and the gh login for Claude sessions (Claude Code never runs its commands through Nu; see [Git identity for Claude sessions](#git-identity-for-claude-sessions)). Keep the two in sync when either changes.

`autoload/aliases.nu` mirrors the [alias priority chain](#alias-priority-chain), including `ls` to `eza`. `l` uses the same `eza -alg --header --sort=modified` as zsh rather than Nu's `ls -t`, which means "list in parallel", not "sort by time".

### Theme sourcing order

The catppuccin theme works by mutating `$env.config.color_config` and `.explore` when sourced. `config.nu` assigns `$env.config = { ... }` wholesale for everything else, so the theme must be sourced after that assignment or its changes are overwritten. For the same reason, `config.nu`'s own `$env.config` has no `color_config` key.

### Background: cargo-only Nushell plugins

The pre-migration setup also ran three plugins (`nu_plugin_skim`, `nu_plugin_dns`, `nu_plugin_highlight`) that ship no prebuilt binary, so installing them means a Rust toolchain. The `nushell` preset doesn't build from source, so they aren't installed. To add them, define each as a `kind = "cargo"` tool in `dfutil.toml` (`cargo-clean-all` is the model), register them from a `post_install` with `nu -c "plugin add ...; plugin use ..."`, and add a `plugins:` block to `config.nu`'s `$env.config`. The last Nushell-based commit with them is tagged `pre-zsh-migration`.

## dfutil

`dfutil.toml` describes every tool, package, and preset for [dfutil](https://github.com/myah-mitchell/dfutil), the only installer for this repo. A host records its own choices (repo path, presets, palette) in `~/.config/dfutil/host.toml`, written by `dfutil init`. dfutil keeps tools under `~/.local/share/dfutil/tools`, links their binaries into `~/.local/bin`, and keeps rendered templates and init scripts under `~/.local/share/dfutil`. Its install records live in `~/.local/state/dfutil`.

| Path | Holds |
| --- | --- |
| `dfutil.toml` | Settings, packages, tools, and presets |
| `palettes/catppuccin-<flavor>.toml` | The 26 Catppuccin color names for each flavor: `latte`, `frappe`, `macchiato`, and `mocha` |
| `scripts/` | Helpers that script tools and hooks run from the repo root |
| `windows-setup.ps1` | The Windows half of the `windows-setup` tool (see [WSL2](#wsl2)) |
| `zellij/config.kdl.tmpl` | Zellij config with the home path, plugin path, and colors as placeholders |
| `starship/starship.toml.tmpl` | Starship config whose palette block renders from the active palette |

Linux only for now, x86_64 and aarch64, WSL2 included. dfutil's config accepts `macos` platform keys, but every tool here defines Linux asset globs only.

### Presets

`settings.presets` selects `base`, `settings.shells` selects `bash` and `zsh`, `settings.palette` selects `catppuccin-mocha`, and `settings.font` selects `JetBrainsMono`, which is what `dfutil init` applies when given no presets.

| Preset | Adds |
| --- | --- |
| `base` | `dfutil` itself, core and CLI tools, themes, the Nerd Font on native Linux, `ssh-dirs`, and every package no other preset lists |
| `zsh` | The three zsh plugin tools and the `zsh` package |
| `zellij` | `zsh`, plus `zellij`, its five plugin tools, and the `zellij` package |
| `nvim` | `nvim`, `tree-sitter-cli`, and the `nvim` package |
| `claude` | `claude`, `node`, `ccstatusline`, `claude-swap` |
| `full` | `claude`, `zellij`, and `nvim`, plus `pwsh`, the `full-marker` tool, and `windows-setup` |
| `windows` | `windows-setup`, which only runs under WSL2 |
| `nushell` | `nu`, `nushell-extras`, the `nushell` package, and the nushell init script |
| `arch` | The `pacman` package, for `~/.config/pacman/makepkg.conf` |
| `machine-git` | The `gh` and `machine-signing-key` tools and the `machine-git` package (see [Git identity for Claude sessions](#git-identity-for-claude-sessions)) |
| `kanata` | The `kanata`, `kanata-tray`, and `kanata-studio` tools, which bring the packages of the same names (see [Kanata](#kanata)) |
| `nix` | The `nix` package, for `~/.config/nix/nix.conf` (see [Nix](#nix)) |
| `cargo` | `build = "source"` and `cargo-clean-all` with its weekly timer (see [The cargo preset](#the-cargo-preset)) |

`full` lists `windows-setup` directly instead of extending `windows`, since the tool's `when = { wsl = true }` makes it a no-op elsewhere. `windows` is opt-in because a WSL box isn't necessarily used through a Windows terminal at all (a dev container, a CI runner, a headless instance reached over SSH), and those have no business running PowerShell.

`zellij` extends `zsh` because Zellij opens zsh in its panes and `.zshrc` is what starts it. Configs in `base` can't assume `zsh`, `zellij`, or `nvim`. `.zshenv` and `.bashrc` set `EDITOR` to the first of `nvim`, `vim`, `vi`, and `nano` on the host, `.gitconfig` sets no `core.editor` so git follows it, and zsh starts Zellij only when it's installed. In the `nvim` package, `zellij-nav.nvim` loads only when `zellij` is on `PATH`.

Use `full` on a full Neovim IDE workstation, `claude` alone on a machine that wants Claude Code without the IDE extras, and neither on servers and shared boxes that only need the shell environment. `full` adds `pwsh`, a roughly 190MB self-contained tarball needed only by the `powershell_es` LSP, and turns on Neovim's heavier Mason LSPs (see [Full-preset LSPs](#full-preset-lsps)).

### Deploying packages

Each package is a top-level directory with a `[packages.<name>]` entry in `dfutil.toml`, also listed in a preset's `packages`. A new package needs both. dfutil symlinks every file in it to the same path under `$HOME`, one file at a time. A package whose files all belong in one directory names it as `target` in its entry and keeps the files at its top level. A `.tmpl` file links to its rendered copy instead (see [Templates and palettes](#templates-and-palettes)):

```text
~/.zshrc                          -> ~/.dotfiles/zsh/.zshrc
~/.config/zsh/aliases.zsh         -> ~/.dotfiles/zsh/.config/zsh/aliases.zsh
~/.config/nvim/init.lua           -> ~/.dotfiles/nvim/init.lua
~/.claude/settings.json           -> ~/.dotfiles/claude/settings.json
```

The `bash`, `zsh`, `git`, and `kanata-studio` packages set no `target`, because their files go to more than one place. Every other package sets one.

- A package can hold a `.linkignore` (one glob per line, `#` comments) listing files not to link, as paths inside the package. `yazi/.linkignore` excludes `flavors/*` and `plugins/*`, which `ya pkg` manages at runtime (yazi's `post_install` runs `scripts/yazi-packages.sh`).
- If a real file is at a target path, dfutil moves it to `<target>.bak.<timestamp>` before linking. A link into a content repo checkout, such as one left by another installer, is replaced without a backup.
- Links dfutil made whose source file is gone are removed on the next deploy, which cleans up after a renamed or deleted config file.
- A tool install never replaces a real file or a link dfutil doesn't recognize: it fails and names the path.
- `dfutil deploy` relinks without installing. A new file in a package, a new skill under `claude/skills/` for instance, doesn't appear until a deploy or apply runs.

### Adding a tool

A tool is a `[tools.<name>]` table in `dfutil.toml`, added to a preset's `tools` list. A release tool takes:

- `repo`, and per platform an `assets.linux-x86_64` and `assets.linux-aarch64` glob. Globs match the whole asset name, case-sensitively, so check them with `dfutil plan` whenever an upstream renames its assets.
- `crate`, when the tool has a crates.io crate, so the `cargo` preset can build it. `7zz` has none.
- `bins`, only where the name inside the archive differs: `yazi` and `ya`, `nvim=bin/nvim`, `tree-sitter-cli=tree-sitter`.
- `init.<shell>`, when the tool generates a shell init script (see [Tool-init scripts](#tool-init-scripts)).

The tool name is the binary name, so `rg`, `trip`, `btm`, and `tree-sitter-cli` keep their names. Run `dfutil config validate` after editing; it rejects unknown keys and references.

A selected tool with no asset for the platform is skipped with a note that names the asset keys it tried. The tools with no aarch64 Linux asset upstream (`rga`, `choose`, `procs`, `sd`, `presenterm`, `mdcat`) also carry `when = { arch = "x86_64" }`, which skips them silently, since they don't belong on aarch64 at all.

dfutil reads `GITHUB_TOKEN`, `GH_TOKEN`, or `gh auth token`. Set one before a fresh install: unauthenticated GitHub API calls are capped at 60 an hour, and a fresh install looks up about 50 releases.

### Pinning a tool

A tool installs the newest stable release unless it has a `pin`.

| Pin | Installs |
| --- | --- |
| empty or `latest` | The newest stable release |
| `15` or `15.1` | The newest `15.x.y` or `15.1.y` |
| `15.1.0` or `v15.1.0` | That version |
| `tag:<tag>` | That exact tag |
| A prefix ending in `*`, such as `nightly-*` | The newest release whose tag starts with the prefix, prereleases included |

`dfutil apply` upgrades a tool when its pin resolves to a different version than the installed one. `dfutil status` shows each tool's installed version, the newest version its pin allows, and the pin. To bump a pin, edit it in `dfutil.toml`. The weekly workflow opens a PR for exact pins (see [Pinned-version checks](#pinned-version-checks)); `latest`, partial versions, and prefix pins resolve at install time and need no bump.

### Tools that aren't plain release downloads

| Tool | Kind | What it does |
| --- | --- | --- |
| `node` | `script` | `scripts/install-node.sh` fetches the latest LTS from nodejs.org, since `nodejs/node` releases carry no binaries. dfutil links `node`, `npm`, and `npx` from the tool directory |
| `claude` | `script` | Runs the official installer, then `post_apply` prunes old versions (see [The claude CLI](#the-claude-cli)) |
| `ccstatusline` | `npm` | Exact `pin`, requires `node` |
| `claude-swap` | `uv` | Links `cswap` and `claude-swap`, requires `uv` |
| `zsh-autosuggestions`, `zsh-syntax-highlighting`, `zsh-you-should-use` | `script` | Source tarballs at a pinned git tag (see [Plugins](#plugins)) |
| `catppuccin-themes` | `script` | Downloads the bat, eza, and zsh-syntax-highlighting themes, then runs `bat cache --build`, so it requires `bat`. Mocha only |
| `nerd-font` | built in | Defined by dfutil when `settings.font` is set, so it has no table in `dfutil.toml`. Native Linux only; WSL gets the font from `windows-setup.ps1` |
| `nushell-extras` | `script` | The Nushell theme and an empty `secrets.nu`, in the `nushell` preset |
| `full-marker` | `script` | Creates `~/.local/state/dotfiles/full-install`, which Neovim reads, and removes it on uninstall |
| `ssh-dirs` | `script` | Creates `~/.ssh/sockets` and runs `chmod 700 ~/.ssh`; `ssh/config`'s `ControlPath` needs the directory, or multiplexed connections fail |
| `windows-setup` | `script` | `when = { wsl = true }`; `scripts/windows-setup.sh` checks WSL interop, then calls `windows-setup.ps1`, which installs the Nerd Font on Windows |
| `rustup` | `script` | Rust toolchain bootstrap, selected through `settings.build_requires` |
| `cargo-clean-all` | `cargo` | Deletes stale `target/` directories; `post_install` writes its systemd timer |

Some `github` tools need more than `assets`. `nvim` links only `bin/nvim`, because Neovim finds its runtime relative to the resolved executable. `yazi` links `yazi` and `ya`, and its `post_install` installs the `ya pkg` packages. `pwsh` links the `pwsh` binary from the unpacked release.

### The cargo preset

The `cargo` preset sets `build = "source"`, so every tool with a `crate` builds with `cargo install --locked` instead of downloading a release asset. `settings.build_requires = ["rustup"]` selects `rustup`, and installs it before the builds, only on a host where something builds from source. A prebuilt host never gets it.

The preset also selects `cargo-clean-all`, which ships no release binaries and needs a Rust toolchain. Its `post_install` runs `scripts/cargo-clean-all-timer.sh install`, which schedules a weekly systemd user timer. The timer runs it non-interactively over `$HOME` and deletes the `target/` directory of every Cargo project not compiled in the last 30 days.

- `~/.local` is skipped, along with `~/.cache`, `~/.cargo`, and `~/.rustup`. Neovim plugins such as blink.cmp keep prebuilt native libraries in their own `target/` directory under `~/.local/share/nvim`, and deleting it breaks them.
- The script writes the `.service` and `.timer` files straight into `~/.config/systemd/user/` instead of deploying them from a package, because `systemctl enable` refuses unit files that are symlinks pointing outside its search path. Edits to those files are overwritten on the next install; change the heredocs in `scripts/cargo-clean-all-timer.sh` instead.
- The tool's `uninstall` runs `scripts/cargo-clean-all-timer.sh remove`, which disables the timer and deletes both unit files.
- Without a systemd user session (a WSL distro with systemd off, for example), the timer is skipped with a warning that prints the equivalent manual command.
- Check the schedule with `systemctl --user list-timers cargo-clean-all.timer`, and read past runs with `journalctl --user -u cargo-clean-all.service`.

#### Background: why not cargo-sweep

cargo-sweep is the better-known tool, but its README marks it unmaintained and recommends cargo-clean-all instead.

### Templates and palettes

dfutil renders `*.tmpl` files with `{{ name }}` placeholders and drops the suffix on deploy. The rendered file lands in `~/.local/share/dfutil/rendered/`, and the home path links to it. Edits made through the link land in the rendered copy; `dfutil capture` copies them back into the template, and `dfutil sync` and `dfutil update` capture first.

- `config.kdl.tmpl` uses `{{ home }}` for the four script paths, `{{ prefix }}` for the plugin locations, `{{ palette.<name> }}` for every color, and `{{ font.family }}` for the Zellij terminal's font.
- `starship.toml.tmpl` renders its palette block from the active palette, under the name `catppuccin`, since the block follows the active flavor.

`dfutil font set <name>` installs another Nerd Font on one host and re-renders `config.kdl.tmpl`; `dfutil font list` shows the names. The setting needs dfutil 0.0.5 or newer, and an older one refuses to load the config. The Zellij terminal asks for the Light and SemiBold weights, so a font without them (Hack, for one) shows its nearest weight instead.

VS Code's `editor.fontFamily` and `windows-setup.ps1` name JetBrainsMono directly and don't follow the setting. VS Code writes to its own settings file, and Windows installs its fonts separately.

`dfutil palette set catppuccin-latte` recolors only `config.kdl.tmpl` and `starship.toml.tmpl`. These stay Mocha, deliberately untemplated:

- `zellij/themes/catppuccin_mm.kdl` holds tweaked values such as `#bb5471`.
- `git/.gitconfig` mixes Mocha values with derived colors such as `#663f52`.
- `ripgrep/ripgreprc` uses `0xRR,0xGG,0xBB`.
- `zsh/.zshenv`'s `FZF_DEFAULT_OPTS` block, because `.zshenv` is sourced by every zsh invocation and a rendered link adds a moving part to it.
- The downloaded bat, eza, zsh-syntax-highlighting, and nushell themes.

### Gaps in dfutil

These limits shaped `dfutil.toml`. Each is a candidate dfutil feature.

- Script tools without a `repo` never see upstream updates. `node` installs the latest LTS once and reinstalls only when its recipe changes.
- Hooks only run for tools, so work like `ssh-dirs` needs a script tool.
- `catppuccin-themes` always fetches Mocha, whatever the palette.
- Leaving the `full` preset removes `pwsh` and the `full-install` marker, but not the Mason packages Neovim already downloaded. Remove those with `:MasonUninstall <package>` (see [Full-preset LSPs](#full-preset-lsps)).

### Background: install.sh

A single bash script, `install.sh`, installed these same tools and linked the same packages until it was retired. Hosts that ran it migrate with the procedure in the [README](README.md#migrating-from-installsh).

## Deliberate omissions

Don't add these.

| What | Why not |
| --- | --- |
| A `top` replacement | `btm` (bottom) is a standalone addition, not a `top` alias |
| A `sed` replacement | `sd` is a standalone tool, not a `sed` alias; the syntax differs enough to break scripts |
| A `ping` replacement | `gping` is an additional visual tool and doesn't replace `ping` |
| System package installs | Everything goes into `~/.local/`, because dfutil installs nothing system-wide in user scope. zsh, git, mosh, and Nix come from the system package manager or their own installer: Nix needs a root-owned `/nix` and a daemon (see [Nix](#nix)), `mosh` has no release binaries, zsh has no prebuilt cross-platform binary, and git needs to be 2.35 or later for the `zdiff3` merge style. `bash/.bashrc` falls back to bash when zsh is missing. |

## Diff tools: difftastic, delta, diffnav

Three tools are layered deliberately rather than one replacing another:

- difftastic (`difft`) is the default everywhere: `GIT_EXTERNAL_DIFF=difft` in `zsh/.zshenv` and `nushell/env.nu`, aliased over `diff`, plus the `dft*` git aliases. Plain `git diff` uses it.
- delta is a syntax-highlighting pager for ordinary unified diffs, for when difftastic's structural view isn't what you want. Opt in with the `dd*` git aliases or the `gdd` and `gdds` shell aliases.
- diffnav is a GitHub-style file-tree browser over a unified diff. It shells out to `delta` by name (`exec.Command("delta", ...)`) for every file, so delta is a hard prerequisite, and it wants a Nerd Font for its tree icons (installed by the `nerd-font` tool, or by `windows-setup` under WSL2). Opt in with the `dn*` git aliases or the `gdn` and `gdns` shell aliases.

### Integration details

- The `dd*` and `dn*` aliases use `--no-ext-diff`, not `-c diff.external=`. Both tools need a real unified diff on stdin, and `GIT_EXTERNAL_DIFF` takes precedence over the `diff.external` config (see `diff.external` in `git help config`), so only `--no-ext-diff` turns difftastic off. Without it, diffnav fails softly: its `isUnifiedDiff` check prints the input back and exits, which looks like "diffnav did nothing". Its `--watch-cmd` re-runs `git diff` and inherits the variable too, so pass `--watch-cmd "git diff --no-ext-diff"`.
- `color.ui = always` in `git/.gitconfig` is safe for both, even though forced color usually breaks diff parsers: delta reads git's colored output by design, and diffnav runs `ansi.Strip` over stdin before parsing.
- The `[delta]` block in `git/.gitconfig` sets colors and `syntax-theme` only, with no `side-by-side` or `line-numbers`. diffnav re-invokes delta with its own arguments and passes `--side-by-side` only when it wants it, never `--side-by-side=false`, so a config default would override its unified view, and line-number columns would eat its viewport width. Syntax highlighting comes from bat's theme cache (the `catppuccin-themes` tool runs `bat cache --build` once the Catppuccin theme is in place); `syntax-theme` is set explicitly so it applies to callers that don't have `$BAT_THEME`.

### Release asset gaps

delta publishes no aarch64 musl build and no x86_64 macOS build, so its `assets` globs are `x86_64-unknown-linux-musl` and `aarch64-unknown-linux-gnu`. Its `crate` is `git-delta` (binary `delta`), used for source builds. diffnav is Go, so it has no `crate`.

## Alias priority chain

1. Specialty tools override their equivalents in `zsh/.config/zsh/aliases.zsh`: `bat` for `cat`, `fd` for `find`, `rg` for `grep`, `difft` for `diff`, `procs` for `ps`, `viddy` for `watch`, `tspin` for `tail`, `zoxide` for `cd`, `eza` for `ls`.
2. `command <tool>` or `\<tool>` is zsh's builtin escape hatch to the system binary, bypassing the alias: `command du -sh .` runs `/usr/bin/du`.

## WSL2

### The Windows font

A Windows terminal draws with fonts installed on Windows, so the `windows-setup` tool, in the `windows` and `full` presets, installs the JetBrainsMono Nerd Font there: the `JetBrainsMonoNerdFont*` files (NF, NFM, NFP), not the NL no-ligature variant. `scripts/windows-setup.sh` checks WSL interop and calls `windows-setup.ps1`. The script never fails the run; every problem is a warning. Choose the font in the Windows terminal's own settings.

The tool's `version` never changes, so a plain `dfutil apply` doesn't rerun it. Run `dfutil reinstall windows-setup` to rerun it on one host, or raise the number in its `version` in `dfutil.toml` to rerun it on every WSL host.

### Clipboard

Two layers keep everything in sync with the Windows clipboard. Zellij and Neovim both copy through `zellij/scripts/clip-clean.py` rather than `clip.exe`, so Nerd Font glyphs in copied text (branch icons, status pills) don't paste as tofu boxes somewhere without the font.

| Layer | Setting |
| --- | --- |
| Zellij | `copy_on_select true` and `copy_command` pointing at `clip-clean.py`. `copy_clipboard "system"` stays as an inert fallback while `copy_command` is set. |
| Neovim | `vim.opt.clipboard = "unnamedplus"`, with `vim.g.clipboard.copy` pointing at `clip-clean.py` and paste through PowerShell `Get-Clipboard` (in `autocmds.lua`) |

`clip-clean.py` must stay executable, and `config.kdl.tmpl` renders its path from `{{ home }}`. A missing exec bit fails silently; see [Executable scripts](#executable-scripts).

### WSL2 detection

dfutil detects WSL2 itself. Only under WSL2 does `windows-setup` run (`when = { wsl = true }`); on native Linux, dfutil's built-in `nerd-font` tool installs the Nerd Font instead.

## Neovim (LazyVim)

The Neovim config is LazyVim-based. Keep changes idiomatic: reach for an official LazyVim extra or a standard spec pattern before hand-rolling anything, and look in `~/.local/share/nvim/lazy/LazyVim/lua/lazyvim/plugins/extras/` for one. Responsibilities are split: Zellij is the chrome (tabs, status bar, panes), Neovim is the editor.

### Layout

- File sidebar: Snacks explorer through the official `snacks_explorer` extra (imported in `lua/config/lazy.lua`), on `<leader>e`. `plugins/snacks.lua` sets `picker.sources.explorer.hidden = true`, which this repo needs because nearly everything in it is a dot-directory or dotfile; without it most package folders expand to nothing. `ignored` stays off so gitignored files don't flood the tree. `H` and `I` toggle hidden and ignored at runtime.
- Status bar: lualine is disabled (`plugins/lualine.lua`, `enabled = false`) with `laststatus=0` in `config/options.lua`, because the Zellij bars already show the mode and the clock. Per-window info comes from `incline.nvim` (`plugins/incline.lua`), a floating top-right label with filetype, line count, size, indent, diagnostics, git-diff counts, and a modified or read-only marker. It leaves out the filename because dropbar's winbar shows it.
- Location in file: `dropbar.nvim` (`plugins/dropbar.lua`) renders breadcrumbs (`folder > file > Symbol`) in each window's winbar, falling back to treesitter symbols without an LSP. The `ui.treesitter-context` extra pins the enclosing scope (function, class, loop) to the top while scrolling.
- AI sidebar: `coder/claudecode.nvim` (`plugins/claudecode.lua`, `<leader>a` prefix, toggle `<leader>ac`) speaks the same MCP/WebSocket protocol as the VS Code extension. Claude Code is the only AI integration wanted, so don't add others such as `opencode.nvim`. `claude` is on `$PATH` at `~/.local/bin/claude`, so there's no `terminal_cmd` override.
- Terminal: the snacks terminal, docked at the bottom on `<c-/>`. `zellij_autostart` in `.zshrc` checks `$NVIM`, so a terminal inside Neovim never starts a nested Zellij session.

### Language support

LazyVim `lang.*` extras are used where they exist:

- `lang.rust`: rust-analyzer, always on, no Node needed.
- `lang.python`: pinned to pyright through `vim.g.lazyvim_python_lsp` in `options.lua`, not basedpyright, which installs through pip (not available here).
- `lang.php`: intelephense, a pure-Node analyzer, so no PHP runtime is needed.
- `lang.markdown`: marksman, markdownlint-cli2, markdown-toc, prettier (see [markdownlint defaults](#markdownlint-defaults)).

HTML, CSS, Emmet, and Bash have no lang extras, so their servers are declared in `plugins/lsp-servers.lua`. Those, `pyright`, and the `lang.php` extra are all npm packages installed by Mason, which is why the `claude` preset installs a Linux Node.js through the `node` tool, linked into `~/.local/bin`. The Windows `npm` that leaks onto PATH through WSL interop would install unusable Windows binaries; `zsh/.zshenv` prepends `~/.local/bin` so the Linux one wins.

ruff is pip-based in Mason, so dfutil installs it as a standalone binary and `plugins/lsp-servers.lua` sets `ruff = { mason = false }`. It's always on.

PowerShell (`powershell_es`) runs on `pwsh`, which the `full` preset installs through the `pwsh` tool, a self-contained tarball linked as `~/.local/bin/pwsh`. It bundles its own .NET runtime, and Mason supplies the PowerShell Editor Services bundle.

Treesitter parsers for all seven languages are in `plugins/treesitter.lua`, so highlighting works even where an LSP can't be installed.

### markdownlint defaults

`markdownlint-cli2` (through `nvim-lint`) flags MD013 (line length) and MD041 (first line must be a top-level heading) by default, both too noisy to want everywhere. `plugins/lint.lua` extends the linter's args through LazyVim's `opts.linters` (see `lazyvim.plugins.linting`) to add `--config <nvim config dir>/.markdownlint.yaml`, pointing at `nvim/.markdownlint.yaml`, which turns both off. `--config` sets the base config rather than replacing discovery, so a project's own `.markdownlint.yaml` or `.markdownlint-cli2.yaml` still layers on top and can turn either rule back on. The path is computed with `vim.fn.stdpath("config")` at load time.

### Full-preset LSPs

`html`, `cssls`, `emmet_language_server`, `bashls`, `pyright`, and the `lang.php` extra come to roughly 460MB once Mason downloads them, so they're only enabled on a full IDE workstation.

- The `full-marker` tool writes the marker file `~/.local/state/dotfiles/full-install` when the `full` preset is selected, and removes it when the preset is deselected.
- `config/lazy.lua` reads the marker to decide whether to `table.insert` the `lang.php` extra into its spec.
- `plugins/lsp-servers.lua` reads it to decide whether to declare `html`, `cssls`, `emmet_language_server`, and `bashls`, and sets `servers.pyright = false` outside the `full` preset to override `lang.python`'s own pyright config. That's LazyVim's documented way to opt a server out: `false` is normalized to `{ enabled = false }` in `lazyvim.plugins.lsp.init`, which skips `vim.lsp.enable()` and removes it from `mason-lspconfig`'s `ensure_installed`.
- The marker is needed because Node is installed by the `claude` preset as well as `full`, so `vim.fn.executable("node")` can't tell the two apart.
- Changing the `full` preset changes what nvim enables on its next launch but doesn't uninstall what Mason already downloaded. Use `:MasonUninstall <package>` (see [Gaps in dfutil](#gaps-in-dfutil)).
- `lang.markdown`'s Node tooling (about 30MB) is deliberately not gated: it's small, and useful on any machine.

### Lockfile

`lazy-lock.json` is gitignored: plugin versions are deliberately not pinned across machines the way `pin` fields in `dfutil.toml` pin tools. If `:Lazy sync` fails writing it, check that the file isn't root-owned and `chown` it back.

Two things must not be removed: the catppuccin theme and the Ctrl+hjkl Zellij navigation (see [Unified Ctrl+hjkl navigation](#unified-ctrlhjkl-navigation)).

## Claude Code integration

### The `claude` CLI

The `claude` tool, in the `claude` preset, installs it with the official native installer from claude.ai. The installer manages its own launcher at `~/.local/bin/claude`, a symlink into `~/.local/share/claude/versions/<version>`, and updates itself in the background, so the tool has no `pin` and its `version` command runs `claude --version`.

The native updater puts each version in `~/.local/share/claude/versions/<version>` (300 to 350MB each) and never deletes old ones. The tool's `post_apply` runs `scripts/prune-claude-versions.sh` on every apply, which resolves the launcher and deletes every other entry in `versions/`, except one a running process was started from (a long-lived session re-executes its own binary) or one changed in the last day (a download the updater may not have switched to yet). It does nothing unless the launcher points into that directory, so an unexpected layout can't delete the version in use, and it only runs on hosts where the `claude` tool is selected.

### The `claude` package

Deployed unconditionally, since it's config only. It links:

| Source | Target | Contents |
| --- | --- | --- |
| `claude/settings.json` | `~/.claude/settings.json` | Settings, the status line, and the notification and session-tracking hooks |
| `claude/keybindings.json` | `~/.claude/keybindings.json` | Maps `alt+enter`, `shift+enter`, and `ctrl+enter` to `chat:newline` |
| `claude/rules/global.md` | `~/.claude/rules/global.md` | Global instructions for every session: pushing back on requests, codebase conventions, the `/create-commits` and `/push-changes` workflow, Conventional Commits, documentation, writing style |
| `claude/skills/*/` | `~/.claude/skills/*/` | Skills, linked one file at a time; a new skill needs a `dfutil deploy` run before it appears |

The package sets `target = ".claude"` in `dfutil.toml`, so its files sit directly in `claude/` and deploy into `~/.claude/`. That needs a dfutil newer than 0.0.5; an older one refuses to load the config.

No path in the package is one Claude Code reads as project config. A session in this repo that found a `.claude/skills` directory or a `CLAUDE.md` inside the package would load every skill and the global instructions a second time, on top of the copies in `~/.claude/`. That is why the instructions are a user-level rules file, `rules/global.md`, and not `CLAUDE.md`: Claude Code loads `~/.claude/rules/*.md` in every session, and ignores a plain `claude/rules/` directory in a repo. Don't add a `CLAUDE.md` or a `.claude` directory under `claude/`.

Only `alt+enter` actually reaches Claude Code over WSL2, Windows Terminal, and Zellij: Shift+Enter and Ctrl+Enter both arrive as bytes already claimed by something else. The other two bindings are harmless and stay in case the terminal side starts telling them apart.

Documentation standards live in the `doc-standards` skill rather than in the global instructions, so they load only when docs are being written. Its `SKILL.md` is a general, condensed version of the fleet-docs Markdown style guide, and `reference/markdown-style-guide.md` is a copy of the full guide from the fleet-docs commit named at the bottom of `SKILL.md`. Re-copy it by hand when the upstream guide changes.

### Status line

`sirmalloc/ccstatusline` (npm) renders the status line inside the Claude Code TUI: model, thinking effort, git branch and changes, context usage, compaction count, 5-hour and weekly reset timers, token breakdown. It's separate from the zjstatus pills around it. `claude/settings.json` wires it in with `"statusLine": { "command": "ccstatusline" }`.

Its layout is configured interactively (running `ccstatusline` outside a Claude Code session opens its editor) and saved to `~/.config/ccstatusline/settings.json`, which the `ccstatusline` package deploys from `ccstatusline/settings.json`. After changing the layout, copy the file back into the repo.

The `ccstatusline` tool installs it from npm, pinned to an exact version and requiring `node`. ccstatusline writes `installation.method` and `installedVersion` into its settings file and compares them against the installed npm version, so an unreviewed bump would trip its own update prompt. The weekly workflow bumps the `pin` and `installation.installedVersion` together (see [Pinned-version checks](#pinned-version-checks)); when bumping by hand, update the `installation` block in the committed settings file to match. `~/.cache/ccstatusline/` is runtime state and isn't deployed.

### Idle and permission notifications

`claude/settings.json` registers `claude/scripts/claude-notify.py` as the `Notification` hook with no matcher. Claude Code's documentation doesn't clearly guarantee matcher filtering for `Notification`, so the script filters instead: it checks the hook's `notification_type` against `NOTIFY_TYPES` at the top of the file (`{"idle_prompt", "permission_prompt"}`). Edit that line to change which notifications surface.

Matches go to zjstatus's notification pill through `zellij pipe "zjstatus::notify::<message>"`, zjstatus's own pipe protocol, which its `format_center "{notifications}"` renders. The default layout has the zjstatus bar commented out, so these messages don't show until it's loaded again. `Notification` hooks have no decision control, so the script always exits 0 and swallows every failure (no `zellij`, not in a session, malformed payload); it can never block or break a session.

### Resurrecting Claude sessions with Zellij

A resurrected Zellij session reopens each Claude Code pane as `claude --resume <uuid>`, suspended until **Enter** is pressed, so the pane comes back to the conversation it was on, including after `/clear` or `/resume`. Three pieces make that work:

1. The `claude` wrapper function in `zsh/.zshrc` starts every new interactive session with `--session-id <uuid>`, which puts the ID in the process argv. It passes through untouched for subcommands, `-p`, `-c`, `-r`/`--resume`, `--session-id`, `--from-pr`, `--teleport`, and help or version flags.
2. `post_command_discovery_hook` in `config.kdl.tmpl` runs `zellij/scripts/resurrect-hook.sh` on each pane's discovered command before it's saved. The script rewrites a `claude` argv carrying a session ID to `claude --resume <uuid>`, dropping every other flag, and prints anything else unchanged.
3. The `SessionStart` hook, `claude/scripts/claude-resurrect-map.py`, handles `/clear` and `/resume`, which switch sessions without changing argv. It walks up its parent processes to the `claude` process, reads the session ID from its argv, and writes the current session ID to `~/.local/state/claude-resurrect/<argv-id>`, or removes that file when the two match. `resurrect-hook.sh` resumes the ID in that file when it exists. Files untouched for 90 days are pruned.

Zellij gives the hook only the space-joined argv in `$RESURRECT_COMMAND`, never the PID or the session itself, which is why the ID has to be in argv. The Zellij hook runs through `sh -c`, so `~` in its path expands, unlike the script paths zjstatus execs directly (see [Executable scripts](#executable-scripts)).

Known gaps:

- A pane started with `claude -c` or the bare `claude -r` picker has no session ID in argv, so it resurrects as typed.
- A pane started with plain `command claude`, or before the wrapper existed, saves as plain `claude` and resurrects as a new session.
- The wrapper's subcommand list mirrors `claude --help`. A new subcommand missing from it gets `--session-id` prepended and may fail; add it to the first `case` in the wrapper.

### Work journal

The `journal-entry` skill writes one Markdown file per day to `~/.local/journal/<year>/<month>/<day>.md`, with a `##` section for each project worked on in Claude Code that day. `current/journal-entry` there is a symlink to the newest entry, and `current/project-<name>` to the newest entry with a section for that project. The journal lives outside every repo and is never committed.

The model writes the entry; `claude/skills/journal-entry/scripts/journal.py` does the two parts that must be exact:

- `gather` reads the day's sessions from the transcripts in `~/.claude/projects/` and groups them by project. A project is the main repo's directory name, so worktrees and subdirectories fold together, and sessions outside a git repo become `misc`. It depends on the layout of transcript records, which Claude Code doesn't document as stable. If a Claude Code update leaves the digest empty or full of non-prompts, check `record_text` and `read_session` against a current transcript first.
- `link` takes project names from the entry's `##` headings, which is why an entry can have no other `##` headings. It never moves a link to an older entry, so writing a missed day is safe.

`tests/test_journal.py` covers both; run it with `python3 -m unittest discover tests`. No CI job runs it.

### Git identity for Claude sessions

`claude/settings.json` sets `GIT_CONFIG_COUNT`, `GIT_CONFIG_KEY_0`, and `GIT_CONFIG_VALUE_0` in its `env`, which makes every git command Claude runs include `~/.config/git/machine.gitconfig`. Only the opt-in `machine-git` preset deploys that file, from the `machine-git` package. git skips a missing include file without an error, so on a machine without the preset, Claude's git behaves exactly like the user's.

The preset is opt-in because the file turns on `commit.gpgsign`, and signing fails on a machine without the key. Its `machine-signing-key` tool runs `scripts/machine-signing-key.sh`, which creates `~/.ssh/id_ed25519_machine_signing` with no passphrase if it's missing, rewrites `~/.config/git/machine-allowed-signers` from it, and prints the public key to add to GitHub as a signing key. It never replaces an existing key, and uninstalling leaves the key in place. The token is never in the repo: log in with `GH_CONFIG_DIR=~/.config/gh-machine gh auth login` once per machine.

The preset installs gh, and `machine-signing-key` requires it, so gh is there for the login. The credential helper calls gh by name because dfutil links it into `~/.local/bin`, not `/usr/bin`.

On a machine that has it, the file signs Claude's commits with that machine's own SSH key. It also rewrites GitHub SSH URLs to HTTPS and points git's credential helper at a separate gh login (`GH_CONFIG_DIR=~/.config/gh-machine`) holding the machine's fine-grained token, limited to chosen repos. The user's own terminal never loads it, so the user's commits and pushes keep their own keys.

The values sit in command-line scope, which beats `~/.gitconfig`, so `machine.gitconfig` can override global settings such as the credential helper. The `~` in the path is expanded by git, not by Claude Code, so the committed value stays machine-independent.

Claude's own gh commands, such as `gh pr create`, use the same login. `zsh/.zshenv` exports `GH_CONFIG_DIR="$HOME/.config/gh-machine"` when `CLAUDECODE` is set and that folder exists. Claude Code sets `CLAUDECODE` for the commands it runs, so gh in the user's own terminal keeps its default, and so does a host without the login.

The export isn't in `settings.json` because Claude Code passes `env` values on without expanding `~` or `$HOME`, and gh takes the path as written. A literal home path would put the username in the repo. The export reaches only commands Claude Code runs through zsh.

### Multi-account switching

`realiti4/claude-swap` (PyPI, CLI `cswap` or `claude-swap`) lets several Claude accounts share one machine and rotates between them, manually or automatically, before a rate limit hits. It isn't a dfutil package: it owns its own config and credential storage (the OS keychain where available, otherwise `0600` files mirroring Claude Code's layout).

The `claude-swap` tool installs it with `uv tool install claude-swap`, which is why it requires the `uv` tool. That's the install method `cswap upgrade` detects, so upgrade it with `cswap upgrade`; claude-swap also prompts when a new version is out. It talks only to `pypi.org` (version check) and Anthropic's `api.anthropic.com` and `platform.claude.com` (OAuth refresh and usage, with the user's own tokens), with no third-party telemetry.

## Theme

Catppuccin Mocha everywhere. Two files render from `palettes/` (see [Templates and palettes](#templates-and-palettes)); the rest hold Mocha values set by hand or downloaded. When adjusting colors, check all of these:

| Location | Holds |
| --- | --- |
| `palettes/catppuccin-<flavor>.toml` | The color names the two templates fill in |
| `git/.gitconfig` | Inline colors for diff and status output, plus the `[delta]` style keys |
| `starship/starship.toml.tmpl` | The full palette, rendered into `[palettes.catppuccin]` at the bottom |
| `ripgrep/ripgreprc` | Match and line highlight colors |
| `zsh/.zshenv` | The `FZF_DEFAULT_OPTS` colors |
| `zellij/config.kdl.tmpl` | zjstatus, zjtabs, zjtaskbar, and zjhints colors, and the Zellij terminal's sixteen ANSI colors, inline |
| `zellij/themes/catppuccin_mm.kdl` | The Zellij UI theme, a locally tweaked variant referenced as `theme "catppuccin_mm"` |
| `~/.config/zsh/themes/catppuccin_mocha-zsh-syntax-highlighting.zsh` | Downloaded by the `catppuccin-themes` tool from `catppuccin/zsh-syntax-highlighting`; not committed |
| `~/.config/bat/themes/Catppuccin Mocha.tmTheme` | Downloaded by the same tool from `catppuccin/bat`; not committed |
| `~/.config/eza/theme.yml` | Downloaded by the same tool from `catppuccin/eza`'s mauve variant; not committed |

The zsh-syntax-highlighting theme sets `ZSH_HIGHLIGHT_STYLES`, and `zsh/.zshrc` sources it before the plugin itself, because the plugin only fills in its defaults when the array is unset. The eza theme uses the mauve accent to match Starship's directory segment and Zellij's active tab, and eza finds it through `$EZA_CONFIG_DIR`, set in `zsh/.zshenv`.

## Kanata

The `kanata` preset remaps a laptop's built-in keyboard with [kanata](https://github.com/jtroo/kanata) so it has a similar layout to the Keyball66. It's opt-in: only a machine someone types on needs it, and a remap on the typing machine already reaches every SSH session from it.

| Path | Holds |
| --- | --- |
| `kanata/kanata.kbd` | The keymap, linked to `~/.config/kanata/kanata.kbd` |
| `kanata-tray/kanata-tray/kanata-tray.toml` | One kanata-tray preset that runs the keymap, with `autorun` on |
| `kanata-tray/autostart/kanata-tray.desktop.tmpl` | The login autostart entry, templated for the home and bin paths |
| `kanata-studio/.config/kanata-studio/layouts/surface-laptop-4.json` | Kanata Studio's physical layout for the Surface Laptop 4 keyboard |
| `kanata-studio/.local/share/applications/kanata-studio.desktop.tmpl` | The launcher entry for Kanata Studio |
| `scripts/kanata-check.sh` | A manual check of the system setup |

### System setup stays outside dfutil

kanata needs the user in the `input` and `uinput` groups, a udev rule that gives `/dev/uinput` to the `uinput` group, and `libayatana-appindicator` for the tray icon. dfutil installs nothing system-wide (see [Deliberate omissions](#deliberate-omissions)), and a `sudo` prompt would hang a scheduled `dfutil update`, so the README lists those commands as a one-time procedure.

`scripts/kanata-check.sh` isn't a `post_install` or `post_apply` hook. dfutil doesn't print a hook's output, so the check would be silent, and a hook that failed instead would fail every apply on a laptop that isn't set up yet.

### kanata-tray is the only runner

[kanata-tray](https://github.com/rszyma/kanata-tray) starts kanata at login, restarts it after a crash, and shows the active layer. Don't add a systemd unit or a second launcher: kanata grabs the keyboard exclusively, so a second instance fails to start.

The autostart entry sets `KANATA_TRAY_LOG_DIR` to `~/.local/state/kanata-tray`, which the tool's `post_install` creates. Without it, kanata-tray writes its log beside its own binary.

### Tool definitions

- All three tools carry `when = { os = "linux", arch = "x86_64", wsl = false }`. kanata's release zip holds `kanata_linux_x64`, a name that includes the architecture, and `bins` can't vary by platform. kanata-tray publishes no aarch64 Linux build.
- kanata has no `crate`, although crates.io has one. A source build would produce a binary named `kanata`, which the `bins` entry wouldn't find.
- `kanata-studio` installs the release's AppImage as a single file. An AppImage normally needs the `fuse2` system package, so the launcher entry sets `APPIMAGE_EXTRACT_AND_RUN=1`, which unpacks it to a temporary directory on each start instead. From a terminal, run `kanata-studio --appimage-extract-and-run`.
- The keymap sets `linux-dev-names-include` to the Surface Laptop 4's keyboard, `Microsoft Surface 045E:09AE`. Without the filter, kanata would also grab an external keyboard and stack this keymap on top of its firmware's.

### How the keymap follows the Keyball66

The layer names in `kanata.kbd` map to the Keyball's layers:

| kanata layer | Keyball layer | Held with |
| --- | --- | --- |
| `base` | 0 | |
| `nav` | 3 | `Space` |
| `fkeys` | 1 | `Right Alt` |

- `defsrc` lists only the keys that change, and `process-unmapped-keys yes` passes the others through kanata so they resolve a pending tap-hold in typed order.
- Tap-hold uses plain `tap-hold` at 200 ms, which matches QMK's default tapping term and its default of deciding by time alone.
- The left column is remapped by position: `` ` `` sends Esc, `Tab` sends `` ` ``, and `Caps Lock` sends Tab, as on the Keyball. Everything else is remapped by key name.
- The Keyball holds layer 1 with its Left arrow key. A tap-hold there would stop a held Left arrow from repeating, so the laptop uses `Right Alt`, a key the Keyball doesn't have.

These parts of the Keyball keymap have no equivalent here:

| Keyball feature | Why it's left out |
| --- | --- |
| Mouse buttons on the thumb keys | The laptop has a touchpad, and its thumb row is one Space bar |
| Up on a tapped Right Shift, with Down and Right on the keys beside it | The laptop has arrow keys |
| In layer 3: the Ctrl shortcuts on A, S, Z, X, C, and V, Shift+Tab and Tab on D and F, F11 on `\` and F12 on `'`, = on `-`, and Delete on Backspace | Left out by choice; on the laptop those keys keep their base-layer meaning while `Space` is held |
| Layer 2 and layer 7, and the keys that toggle layer 7 | Not ported |

### Editing the keymap

Check an edit before kanata-tray reloads it:

```bash
kanata --check --cfg kanata/kanata.kbd
```

### Kanata Studio

[Kanata Studio](https://github.com/helldio/kanata-studio) is a young, single-author visual editor. The tool installs its prebuilt release, which dfutil checks against the release's checksum list.

- Studio saves by renaming a new file over the old one, which replaces a link with a real file. Open `kanata/kanata.kbd` in the repo checkout, never the link in `~/.config/kanata`.
- Studio writes a `.bak` copy and `.kanata-*` temporary files beside the keymap. `.gitignore` covers both.
- Studio's *Run* and *Run on Login* options start their own kanata. Leave them off (see [kanata-tray is the only runner](#kanata-tray-is-the-only-runner)).
- Studio edits a key only when `defsrc` lists it, and adds a key to `defsrc` and to every layer the first time it's bound. It can't take one out again; do that in a text editor.

The layout file follows the format in Studio's README. Its first row isn't a physical row: it shows what F2 to F12 and Del send with `Fn` held, each above its key. The position above F1 is a passive `fn` marker, because that key toggles the keyboard backlight and kanata has no name for it. The `kanata-studio` package sets no `target`, because its files go to `~/.config` and `~/.local/share`.

## Nix

The opt-in `nix` preset is config only. It selects the `nix` package, which links `nix/nix.conf` to `~/.config/nix/nix.conf` and turns on the `nix-command` and `flakes` experimental features. No tool installs Nix: it needs a root-owned `/nix` and a system daemon, and dfutil installs nothing system-wide (see [Deliberate omissions](#deliberate-omissions)). The README lists the install commands as a one-time procedure.

The shell side lives in `zsh/.zshenv`, in the `zsh` package, so it's there with or without the preset and does nothing on a host without Nix.

- `.zshenv` sources Nix's `nix-daemon.sh` profile script from the first of two paths that exists: `/nix/var/nix/profiles/default/etc/profile.d/`, where the official installer puts it, and `/etc/profile.d/`, where Arch's package does. The installers hook only the system's login and interactive startup files, so a zsh script or `ssh host cmd` would otherwise miss `NIX_PROFILES` and `NIX_SSL_CERT_FILE`. The script guards itself with `__ETC_PROFILE_NIX_SOURCED`, so a shell that inherited the variable skips it.
- The `path` array lists `~/.nix-profile/bin` and `/nix/var/nix/profiles/default/bin` after `~/.local/bin` and before `/usr/bin`. The profile script prepends the same two directories, but only when it runs, which would put them first in some shells and last in others. Listing them fixes the order: dfutil's tools, then Nix profiles, then the system.
- `nushell/env.nu` lists the same two directories and doesn't source the script, since any `nu` launched from zsh inherits its variables.
- `nix.conf` doesn't set `use-xdg-base-directories`. With it, the profile moves to `~/.local/state/nix/profile`, and the `path` entries in both files would need to follow.

`/etc/nix/nix.conf` belongs to whatever installed Nix and holds the daemon-only settings, such as `trusted-users`. The user file can't set those.

## Plugin risk notes

Several small or young plugins, some on forks, carry navigation and the status bar:

| Plugin | Role |
| --- | --- |
| `fresh2dev/zellij-autolock` | Switches Zellij to locked mode for the autolock triggers |
| `swaits/zellij-nav.nvim` | Ctrl+hjkl in Neovim, crossing into Zellij panes |
| `coder/claudecode.nvim` | Claude Code sidebar in Neovim |
| zjstatus (`dj95/zjstatus`, temporarily the `myah-mitchell/zjstatus` fork) | Status bar |
| `AlexZasorin/zellij-newtab-plus` | Floating new-tab picker with zoxide |
| `myah-mitchell/zjhints` | Keybinding-hints bar; own repo, so releases are under direct control |

If one becomes unmaintained, its config section needs replacing. They're all small enough to fork.

## Pinned-version checks

`.github/workflows/check-pinned-versions.yml` runs weekly and on manual dispatch, and opens a PR when an exact pin in `dfutil.toml` falls behind upstream. Its `plan` job builds the matrix with `.github/scripts/pinned-tools.py`, which lists every exact pin: `tag:<tag>` or an exact version on a github tool, an exact version on an npm tool, and an exact tag on a script tool with `versions = "tags"`, such as a zsh plugin. Floating pins (`latest`, a partial version, a `*` prefix) resolve at install time and are skipped. A new exact pin is covered without editing the workflow.

For each tool, `.github/scripts/check-pinned-version.sh` queries upstream: GitHub releases, the npm registry, or, for the tag-only zsh plugin repos, the highest clean `vX.Y.Z` tag. It prefers clean tags because a plain `sort -V` gets the order wrong: in `zsh-users/zsh-syntax-highlighting`, `0.8.0-alpha1-pre-redrawhook` sorts above `0.8.0` even though it's older.

The script then rewrites the pin in `dfutil.toml`, touching only the `pin`, `install`, and `version` lines of that tool's table. For ccstatusline it also syncs `installation.installedVersion` in its settings file. Upstream values are checked against `^[A-Za-z0-9._-]+$` and reach Perl only through `%ENV`, never interpolated into the `-e` source, because tags and versions are untrusted input.

Each PR carries a review note: for a Zellij plugin, re-check its `request_permission()` scopes against the tool's `post_install` list in `dfutil.toml`. Below the note are the upstream release notes for every release since the old pin, with `@mentions` turned into code spans and every GitHub link and `#123` or `owner/repo#123` ref sent through `redirect.github.com`. The repo is public, so a direct link or qualified ref would add a "mentioned this" entry to the upstream issue's timeline, and only GitHub Support can remove one. The PRs are for review, never auto-merged.

The workflow needs the repo setting *Allow GitHub Actions to create pull requests* (under *Settings > Actions > General*). Without it, the `peter-evans/create-pull-request` step can't open the PR, even though the bump commit succeeds.

## Keeping private strings out of the repo

This repo is public. `dfutil.toml` declares `private_domain`, `private_subnet`, and `private_username` as secret variables, with no values. Each host's values live in `~/.config/dfutil/host.toml`, outside the repo. Set them, then install the hook:

```bash
dfutil var set private_domain <domain>
dfutil var set private_subnet <subnet-prefix>
dfutil var set private_username <username>
dfutil hook install
```

The pre-commit hook blocks a commit whose added lines contain one of the values, and names the file and variable without printing the value. It matches case exactly, and doesn't check file names or commit messages. A host with no values set checks nothing, and `dfutil hook install` covers only the checkout in `host.toml`'s `repo`, so copy `.git/hooks/pre-commit` to any other clone.

Private SSH rules go in `~/.ssh/config.local`, which `ssh/config` includes and the repo doesn't track. VS Code's Remote - SSH extension writes each host it connects to into the tracked `settings.json`; discard those lines, since the `*` entry already covers them.

## SSH: YubiKey resident key retrieval

`scripts/yubikey-ssh-keys.sh` retrieves SSH keys already stored as FIDO2 resident keys on a YubiKey (or any FIDO2 authenticator) with `ssh-keygen -K`, which writes them into `~/.ssh/`. It only retrieves: if the key has no resident key yet, provision one first with `ssh-keygen -t ed25519-sk -O resident`. It's a standalone script, not a dfutil tool, because it needs the physical key and a person to touch it.

`ssh-keygen -K` names its output files from what's stored on the key, so they land in `~/.ssh/` directly. The committed `ssh/config` only knows `~/.ssh/id_ed25519` and `id_rsa`, so the script prints a reminder to add an `IdentityFile` line by hand rather than guessing a filename to write into committed config.

### Design choices

- FIDO2 resident keys rather than PIV/PKCS#11 (`ykcs11.so`, key used live through `PKCS11Provider`) or gpg-agent's SSH support. `ssh-keygen -K` is the standard OpenSSH 8.2+ way to set up an existing identity on a new machine, and it needs only an OpenSSH client with security-key support: no yubico-piv-tool, pcscd, or gpg-agent.
- No dependency preflight and no `apt install`. Detecting FIDO2 support up front is fragile (package names, whether libfido2 is linked in or loaded as an external provider, and provider search paths all vary by distro), so the script runs the real operation and classifies any failure from its output. See [Deliberate omissions](#deliberate-omissions) for the system packages dfutil leaves to the package manager.
- Streamed output. Retrieval needs a physical touch and may prompt for a PIN, so `ssh-keygen -K`'s output goes straight to the terminal through `tee`, with the copy kept only to classify a failure afterwards. The script runs without `set -e` and reads `ssh-keygen`'s exit status from `PIPESTATUS[0]`, because under `set -e` the expected "no key plugged in" failure would abort it before classification runs.
- Classification order. An OpenSSH 10.x client with FIDO2 linked in prints `Provider "internal" returned failure -4` and `Unable to load resident keys: device not found` when no key is plugged in. The broad `provider` match for "libfido2 is missing" must be checked after the specific "device not found" pattern, or the common case is misreported as a missing library.

### WSL2 USB passthrough

WSL2 is a VM, so a plugged-in YubiKey is invisible to it until bridged over with usbipd. This isn't automated by the `windows` preset: binding needs the physical key, a `BUSID` only a person can read off, and a one-time Windows admin elevation. Set it up once by hand:

1. On Windows, run `winget install usbipd`, then `usbipd list` with the YubiKey plugged in and note its `BUSID`.
2. On Windows, once per device, run `usbipd bind --busid <busid>` as admin.
3. On Windows, each session the key is needed, run `usbipd attach --wsl --busid <busid>`. Adding `--auto-attach` reattaches on reconnect but doesn't survive a reboot without extra Windows-side scheduling.
4. In WSL2, `lsusb` shows the Yubico device. `scripts/yubikey-ssh-keys.sh`, `ssh-keygen -t ed25519-sk -O resident`, and ordinary `ssh` or `git` with an sk key then work as on native Linux. This works on stock Ubuntu-on-WSL2 with no custom kernel, per [Daniel Nashed's writeup](https://blog.nashcom.de/nashcomblog.nsf/dx/using-fido2-yubikey-on-wsl-for-ssh.htm).

Two problems seen in some setups, not all, so try without these fixes first:

- If `/dev/hidraw*` is root-owned, `ssh-keygen` needs `sudo` until a udev rule grants access, for example `KERNEL=="hidraw*", SUBSYSTEM=="hidraw", TAG+="uaccess", MODE="0666"`. That's from [this FIDO2-on-WSL2 writeup](https://lgug2z.com/articles/yubikey-passthrough-on-wsl2-with-full-fido2-support/), which also built a custom kernel with `HIDRAW` and `HIDDEV` enabled; the stock-kernel setup above didn't need that.
- `-O resident` needs a FIDO2 PIN set on the YubiKey, and none is set by default (same source).
