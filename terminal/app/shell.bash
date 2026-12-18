# Load the user's existing environment and the approved Glass prompt.
[[ -r "$HOME/.bashrc" ]] && source "$HOME/.bashrc"
[[ -r "${XDG_CONFIG_HOME:-$HOME/.config}/gtk-3.0/glass-terminal/prompt.bash" ]] && source "${XDG_CONFIG_HOME:-$HOME/.config}/gtk-3.0/glass-terminal/prompt.bash"
