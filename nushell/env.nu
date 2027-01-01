# env.nu: environment variables only (no output allowed here)
# Sourced before config.nu on every Nushell startup.
#
# nu is an optional secondary shell here (dfutil's nushell preset);
# zsh stays the default shell regardless. When nu is launched manually from
# inside an already-running zsh session, it inherits that session's SSH_AUTH_SOCK
# and doesn't need its own ssh-agent bootstrap; see zsh/.zshrc for that setup.

# ── PATH ─────────────────────────────────────────────────────────────────────
$env.PATH = (
  $env.PATH
  | split row (char esep)
  | prepend [
      ($env.HOME | path join ".local" "bin")
      ($env.HOME | path join ".cargo" "bin")
      ($env.HOME | path join "go" "bin")
      ($env.HOME | path join ".nix-profile" "bin")
      "/nix/var/nix/profiles/default/bin"
      "/usr/local/bin"
      "/usr/bin"
      "/bin"
    ]
  | uniq
)

# ── XDG base directories ─────────────────────────────────────────────────────
$env.XDG_CONFIG_HOME = ($env.HOME | path join ".config")
$env.XDG_DATA_HOME   = ($env.HOME | path join ".local" "share")
$env.XDG_CACHE_HOME  = ($env.HOME | path join ".cache")
$env.XDG_STATE_HOME  = ($env.HOME | path join ".local" "state")

# ── Editors ───────────────────────────────────────────────────────────────────
# Neovim comes from dfutil's nvim preset, so a host may not have it.
$env.EDITOR  = (["nvim" "vim" "vi"] | where {|e| which $e | is-not-empty } | append "nano" | first)
$env.VISUAL  = $env.EDITOR
$env.MANPAGER = "sh -c 'col -bx | bat -l man -p'"

# ── Diff / Git ────────────────────────────────────────────────────────────────
$env.GIT_EXTERNAL_DIFF = "difft"
$env.DIFFTASTIC_DISPLAY = "side-by-side-show-both"

# ── Ripgrep ───────────────────────────────────────────────────────────────────
$env.RIPGREP_CONFIG_PATH = ($env.HOME | path join ".config" "ripgrep" "ripgreprc")

# ── Bat ───────────────────────────────────────────────────────────────────────
$env.BAT_THEME = "Catppuccin Mocha"

# ── eza ───────────────────────────────────────────────────────────────────────
# Theme downloaded by dfutil from catppuccin/eza to $EZA_CONFIG_DIR/theme.yml
$env.EZA_CONFIG_DIR = ($env.HOME | path join ".config" "eza")

# ── FZF: catppuccin mocha palette ─────────────────────────────────────────────
$env.FZF_DEFAULT_COMMAND = "fd --type f --hidden --follow --exclude .git"
$env.FZF_DEFAULT_OPTS = "
  --color=bg+:#313244,bg:#1e1e2e,spinner:#f5e0dc,hl:#f38ba8
  --color=fg:#cdd6f4,header:#f38ba8,info:#cba6f7,pointer:#f5e0dc
  --color=marker:#b4befe,fg+:#cdd6f4,prompt:#cba6f7,hl+:#f38ba8
  --color=selected-bg:#45475a,border:#313244
  --layout=reverse --border=rounded --height=40%
  --preview-window=border-rounded
"

# ── Zellij auto-attach ────────────────────────────────────────────────────────
$env.ZELLIJ_AUTO_ATTACH = "true"
$env.ZELLIJ_AUTO_EXIT   = "false"

# ── Starship cache ────────────────────────────────────────────────────────────
$env.STARSHIP_CACHE = ($env.HOME | path join ".cache" "starship")

# ── Pager ─────────────────────────────────────────────────────────────────────
$env.LESS = "-R --mouse"
$env.PAGER = "less"

# ── Locale ────────────────────────────────────────────────────────────────────
$env.LANG   = "en_US.UTF-8"
$env.LC_ALL = "en_US.UTF-8"

# ── Colors ────────────────────────────────────────────────────────────────────
$env.COLORTERM = "truecolor"
$env.TERM_PROGRAM = ($env.TERM_PROGRAM? | default "")

# ── Secrets (not committed; edit ~/.config/nushell/secrets.nu) ───────────────
# e.g. $env.GITHUB_TOKEN = "ghp_..."
# dfutil's nushell-extras tool creates this file empty, since
# Nu's source is parse-time-only and errors if the file is missing (unlike
# zsh's guarded runtime source in .zshenv).
source ~/.config/nushell/secrets.nu
