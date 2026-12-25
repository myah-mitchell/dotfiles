# .bashrc: minimal bash config; hands off to zsh for interactive sessions

export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

# Exec into zsh for interactive sessions. zsh is a system package that
# dfutil doesn't install, so check PATH rather than ~/.local/bin.
# Falls back to bash if zsh isn't installed yet.
if [[ $- == *i* ]] && command -v zsh &>/dev/null; then
  exec zsh
fi
