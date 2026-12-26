# ── Aliases: specialty Rust tools ─────────────────────────────────────────────

# bat (cat)
alias bat  = bat --style header,grid
alias cat  = bat --style header,grid

#zoxide (cd)
alias cd   = z

# fd (find)
alias find = fd

# tailspin (tail)
alias tail = tspin

# ripgrep (grep)
alias grep = rg

# difftastic (diff)
alias diff = difft

# procs (ps)
alias ps   = procs

# viddy (watch)
alias watch = viddy

# eza (ls): Catppuccin Mocha theme via $env.EZA_CONFIG_DIR/theme.yml (env.nu).
# Shadows Nu's own structured-table ls with eza's plain text output, same
# tradeoff zsh/.config/zsh/aliases.zsh makes for its ls alias.
alias ls = ^eza --icons=auto --group-directories-first

# sd: standalone, no alias override
# (use `sd` directly; does not replace sed)

# ── Aliases: nvim ────────────────────────────────────────────────────────────
# A command, not an alias: an alias can't depend on whether nvim is installed.
def --wrapped vi [...rest] {
  if (which nvim | is-empty) { ^vi ...$rest } else { ^nvim ...$rest }
}

# ── Aliases: shell nav ────────────────────────────────────────────────────────
alias lg   = lazygit
alias tldr = tldr
alias trip = trip
alias gping = gping

# ── Git shortcuts using difftastic ───────────────────────────────────────────
alias gd   = git diff
alias gds  = git diff --staged

# delta / diffnav: unified-diff viewers alongside difftastic (see the dd*/dn*
# git aliases in git/.gitconfig for why these can't just pipe `git diff`).
alias gdd  = git dd
alias gdds = git dds
alias gdn  = git dn
alias gdns = git dns
alias gsh  = git show
alias gst  = git status -sb
alias glog = git log --oneline --graph --decorate --all

# ── Random ───────────────────────────────────────────────────────────────────
# eza has no GNU-ls-style -t flag (its -t/--time picks *which* timestamp to
# show, not sort order) and --sort=modified alone already sorts oldest-first
# (newest last): the equivalent of GNU `ls -tr`, which is what this is going
# for. Adding --reverse here would flip it to newest-first instead.
# -g/--group adds the Group column (eza's -l shows owner but not group by
# default, unlike GNU ls -l); --header labels every column. Matches the
# zsh `l` alias exactly, since `ls` above resolves to the same eza call.
alias l = ls -alg --header --sort=modified
