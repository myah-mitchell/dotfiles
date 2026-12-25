# .bashrc: hands off to zsh for interactive sessions, or sets up bash on a host
# without dfutil's zsh preset

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

# Exec into zsh for interactive sessions. zsh is a system package that
# dfutil doesn't install, so check PATH rather than ~/.local/bin. Without the
# zsh preset there's no ~/.zshrc, and zsh would open its first-run setup.
if [[ $- == *i* && -r "$HOME/.zshrc" ]] && command -v zsh &>/dev/null; then
  exec zsh
fi

# ── Environment (the parts of zsh/.zshenv the base configs need) ─────────────
for EDITOR in nvim vim vi nano; do
  command -v "$EDITOR" &>/dev/null && break
done
export EDITOR
export VISUAL="$EDITOR"
export RIPGREP_CONFIG_PATH="$HOME/.config/ripgrep/ripgreprc"
export BAT_THEME="Catppuccin Mocha"
export EZA_CONFIG_DIR="$HOME/.config/eza"

# ── Tool integrations ────────────────────────────────────────────────────────
# dfutil writes one script that sources every tool's init.
if [[ $- == *i* && "$TERM" != "dumb" && -f ~/.local/share/dfutil/init/init.bash ]]; then
  source ~/.local/share/dfutil/init/init.bash
fi
