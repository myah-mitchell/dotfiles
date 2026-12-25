# ── Aliases: specialty Rust tools ─────────────────────────────────────────────

# bat (cat)
alias bat='bat --style header,grid'
alias cat='bat --style header,grid'

# zoxide (cd)
alias cd='z'

# fd (find)
alias find='fd'

# tailspin (tail)
alias tail='tspin'

# ripgrep (grep)
alias grep='rg'

# difftastic (diff)
alias diff='difft'

# procs (ps)
alias ps='procs'

# viddy (watch)
alias watch='viddy'

# bottom
alias btm='btm'

# eza (ls): Catppuccin Mocha theme via $EZA_CONFIG_DIR/theme.yml (zsh/.zshenv)
# Only when eza is installed, so a missing eza never leaves `ls` broken.
(( $+commands[eza] )) && alias ls='eza --icons=auto --group-directories-first'

# sd: standalone, no alias override
# (use `sd` directly; does not replace sed)

# ── Aliases: nvim ────────────────────────────────────────────────────────────
(( $+commands[nvim] )) && alias vi='nvim'

# ── Aliases: shell nav ────────────────────────────────────────────────────────
alias lg='lazygit'
alias tldr='tldr'
alias trip='trip'
alias gping='gping'

# ── Git shortcuts using difftastic ───────────────────────────────────────────
alias gd='git diff'
alias gds='git diff --staged'

# delta / diffnav: unified-diff viewers alongside difftastic (see the dd*/dn*
# git aliases in git/.gitconfig for why these can't just pipe `git diff`).
alias gdd='git dd'
alias gdds='git dds'
alias gdn='git dn'
alias gdns='git dns'
alias gsh='git show'
alias gst='git status -sb'
alias glog='git log --oneline --graph --decorate --all'

# ── Random ───────────────────────────────────────────────────────────────────
# eza has no GNU-ls-style -t flag (its -t/--time picks *which* timestamp to
# show, not sort order) and --sort=modified alone already sorts oldest-first
# (newest last), the equivalent of GNU `ls -tr`, which is what this is going
# for. Adding --reverse here would flip it to newest-first instead.
# -g/--group adds the Group column (eza's -l shows owner but not group by
# default, unlike GNU ls -l); --header labels every column.
# Without eza, `ls` is GNU ls, so fall back to its equivalent.
if (( $+commands[eza] )); then
  alias l='ls -alg --header --sort=modified'
else
  alias l='ls -altr'
fi
