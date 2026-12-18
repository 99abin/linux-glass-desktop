# Compact two-line glass terminal prompt. Loaded only by the Glass profile.
[[ $- == *i* && ${TERM:-dumb} != dumb && ${GLASS_TERMINAL:-} == 1 ]] || return 0
# Bash expands \w and \A safely; no subprocess is needed for each prompt.
PS1='\[\e]0;Terminal — \w\a\]\[\e[1;97;48;2;124;58;237m\] ⌂ \[\e[48;2;167;139;250m\] \w \[\e[48;2;124;58;237m\] \A \[\e[0m\]\n\[\e[1;97m\]❯\[\e[0m\] '
