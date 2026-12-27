#!/usr/bin/env bash
# ╔══════════════════════════════════════════════════════════════╗
# ║  MyAnime - universal installer (powered by XAUUSD)           ║
# ║  Termux • Linux • macOS (no Homebrew needed)                 ║
# ╚══════════════════════════════════════════════════════════════╝
#
#   Install / update :  curl -fsSL https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.sh | bash
#   Uninstall        :  curl -fsSL https://raw.githubusercontent.com/xauusd25/MyAnime/main/installer.sh | bash -s -- --uninstall
#
#   Options:
#     --update      reinstall / update MyAnime
#     --uninstall   remove MyAnime (keeps ~/myanime_data.json)
#     -h, --help    show this help
#
# Windows: use installer.ps1 (PowerShell) instead.

set -euo pipefail

ORIG_PATH="$PATH"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

# ─────────────────────────── Settings ─────────────────────────
REPO="xauusd25/MyAnime"
BRANCH="${MYANIME_BRANCH:-main}"
APP_ZIP="https://github.com/${REPO}/archive/refs/heads/${BRANCH}.zip"
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/myanime"
VENV_DIR="$INSTALL_DIR/venv"
PATH_MARK="# added by MyAnime installer"

ACTION="install"
case "${1:-}" in
    update|--update)              ACTION="update" ;;
    uninstall|--uninstall|remove) ACTION="uninstall" ;;
    -h|--help)
        sed -n '6,15p' "${BASH_SOURCE[0]:-$0}" 2>/dev/null | sed 's/^# \{0,1\}//' || true
        exit 0
        ;;
esac

# ─────────────────────────── Colors ───────────────────────────
if [ -t 1 ] && [ -z "${NO_COLOR:-}" ]; then
    N=$'\033[0m'; B=$'\033[1m'; D=$'\033[2m'
    R=$'\033[38;5;203m'; G=$'\033[38;5;78m'; Y=$'\033[38;5;220m'
    C=$'\033[38;5;81m'; W=$'\033[97m'; GRAY=$'\033[38;5;244m'
    BW=$'\033[39m'
    case "${MYANIME_THEME:-}" in
        light|LIGHT) BW=$'\033[38;5;16m' ;;
        dark|DARK)   BW=$'\033[97m' ;;
        *)
            if [ -n "${COLORFGBG:-}" ]; then
                _bg="${COLORFGBG##*;}"
                case "$_bg" in
                    7|15) BW=$'\033[38;5;16m' ;;
                    [0-9]*) BW=$'\033[97m' ;;
                esac
            fi
            ;;
    esac
else
    N=""; B=""; D=""; R=""; G=""; Y=""; C=""; W=""; GRAY=""; BW=""
fi

LOGO=(
"███╗   ███╗██╗   ██╗ █████╗ ███╗   ██╗██╗███╗   ███╗███████╗"
"████╗ ████║╚██╗ ██╔╝██╔══██╗████╗  ██║██║████╗ ████║██╔════╝"
"██╔████╔██║ ╚████╔╝ ███████║██╔██╗ ██║██║██╔████╔██║█████╗  "
"██║╚██╔╝██║  ╚██╔╝  ██╔══██║██║╚██╗██║██║██║╚██╔╝██║██╔══╝  "
"██║ ╚═╝ ██║   ██║   ██║  ██║██║ ╚████║██║██║ ╚═╝ ██║███████╗"
"╚═╝     ╚═╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝╚═╝     ╚═╝╚══════╝"
)

XAUUSD_BADGE="⚡ SarkVibez / XAUUSD  •  Universal Installer"
SUBTITLE="Never Forget Your Favorite Anime..!"

SPINNER_FRAMES=('⠋' '⠙' '⠹' '⠸' '⠼' '⠴' '⠦' '⠧' '⠇' '⠏')
TOTAL_STEPS=1
STEP=0
CUR_PID=""
OS=""
INSTALL_MODE=""   # termux | venv | uv
BIN_DIR=""
RC_FILE=""
LOCAL_SRC=""
NOTES=()

# ─────────────────────────── Helpers ──────────────────────────
get_cols() {
    local c="" r
    r=$({ stty size < /dev/tty; } 2>/dev/null) || r=""
    set -- $r
    c="${2:-}"
    if [ -z "$c" ]; then c=$({ tput cols < /dev/tty; } 2>/dev/null || true); fi
    if [ -z "$c" ]; then c="${COLUMNS:-}"; fi
    case "$c" in ''|*[!0-9]*) c=80 ;; esac
    echo "$c"
}

center_text() {
    local text="$1" width="$2" color="${3:-}"
    local len="${#text}" pad=0
    if [ "$width" -gt "$len" ]; then pad=$(((width - len) / 2)); fi
    printf '%*s%s%s%s\n' "$pad" "" "$color" "$text" "$N"
}

rule() {
    local width="$1" color="${2:-$GRAY}" s="" i
    for ((i = 0; i < width; i++)); do s+="━"; done
    printf '%s%s%s\n' "$color" "$s" "$N"
}

has_tty() { ( : < /dev/tty ) 2>/dev/null; }

print_header() {
    local cols box_w=60
    cols="$(get_cols)"
    if [ "$cols" -lt "$box_w" ]; then box_w="$cols"; fi

    if [ -t 1 ]; then
        printf '\033[3J\033[2J\033[H'
    fi
    echo
    for line in "${LOGO[@]}"; do
        printf '%s%s%s\n' "$BW" "$line" "$N"
    done
    echo
    center_text "$SUBTITLE" "$box_w" "${BW}${B}"
    center_text "$XAUUSD_BADGE" "$box_w" "${GRAY}"
    rule "$box_w" "$GRAY"
    echo
}

render_bar() {
    local step_num="$1" width=20 filled bar="" i pct
    pct=$((step_num * 100 / TOTAL_STEPS))
    filled=$((step_num * width / TOTAL_STEPS))
    for ((i = 0; i < width; i++)); do
        if [ "$i" -lt "$filled" ]; then bar+="█"; else bar+="░"; fi
    done
    printf '%s[%s]%s %3d%%' "$C" "$bar" "$N" "$pct"
}

run_step() {
    local msg="$1" cmd="$2" rc=0 log_file frame_idx=0
    STEP=$((STEP + 1))
    log_file="$(mktemp)"

    if [ -t 1 ]; then
        bash -c "$cmd" >"$log_file" 2>&1 < /dev/null &
        CUR_PID=$!
        while kill -0 "$CUR_PID" 2>/dev/null; do
            local frame="${SPINNER_FRAMES[$frame_idx]}"
            frame_idx=$(((frame_idx + 1) % ${#SPINNER_FRAMES[@]}))
            printf '\r\033[K %s%s%s %s  %s' "$Y" "$frame" "$N" "$(render_bar "$((STEP - 1))")" "$msg"
            sleep 0.08
        done
        wait "$CUR_PID" || rc=$?
        CUR_PID=""
        if [ "$rc" -eq 0 ]; then
            printf '\r\033[K %s✔%s %s  %s\n' "$G" "$N" "$(render_bar "$STEP")" "$msg"
        else
            printf '\r\033[K %s✘%s %s  %s\n' "$R" "$N" "$(render_bar "$((STEP - 1))")" "$msg" >&2
            echo >&2
            sed 's/^/   /' "$log_file" >&2 || true
            rm -f "$log_file"
            exit 1
        fi
    else
        printf '  %s... ' "$msg"
        if bash -c "$cmd" >"$log_file" 2>&1 < /dev/null; then
            printf 'done\n'
        else
            rc=$?
            printf 'failed\n' >&2
            sed 's/^/   /' "$log_file" >&2 || true
            rm -f "$log_file"
            exit "$rc"
        fi
    fi
    rm -f "$log_file"
}

done_line() {
    STEP=$((STEP + 1))
    if [ -t 1 ]; then
        printf ' %s✔%s %s  %s\n' "$G" "$N" "$(render_bar "$STEP")" "$1"
    else
        printf '  %s... done\n' "$1"
    fi
}

cleanup() {
    if [ -n "$CUR_PID" ] && kill -0 "$CUR_PID" 2>/dev/null; then
        kill "$CUR_PID" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'printf "\n%sInstallation cancelled.%s\n" "$Y" "$N" >&2; exit 130' INT TERM

# ───────────────────── System detection ───────────────────────
detect_os() {
    if [ -n "${PREFIX:-}" ] && [[ "$PREFIX" == *com.termux* ]]; then
        OS="termux"
        BIN_DIR="$PREFIX/bin"
    else
        case "$(uname -s)" in
            Darwin) OS="macos"; BIN_DIR="$HOME/.local/bin" ;;
            Linux)  OS="linux"; BIN_DIR="$HOME/.local/bin" ;;
            *)
                printf '%sError:%s Unsupported OS (%s). On Windows, run installer.ps1 instead.\n' \
                    "$R" "$N" "$(uname -s)" >&2
                exit 1
                ;;
        esac
    fi

    if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
        local script_dir
        script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
        if [ -f "$script_dir/pyproject.toml" ] && [ -d "$script_dir/myanime" ]; then
            LOCAL_SRC="$script_dir"
        fi
    fi
}

python_ok() {
    command -v python3 >/dev/null 2>&1 || return 1
    python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1
}

venv_ok() {
    python_ok || return 1
    python3 -c 'import venv, ensurepip' >/dev/null 2>&1
}

installed_path() {
    PATH="$ORIG_PATH:$HOME/.local/bin:${PREFIX:-/usr}/bin" command -v myanime 2>/dev/null || true
}

ask_action() {
    local found choice=1
    found="$(installed_path)"
    if [ -z "$found" ] || [ "$ACTION" != "install" ]; then
        return 0
    fi
    printf ' %s●%s MyAnime is already installed at %s%s%s\n' "$GRAY" "$N" "$W" "$found" "$N"
    printf ' Choose an action: %s[1]%s Reinstall/Update  %s[2]%s Uninstall  %s[3]%s Exit: ' \
        "$C" "$N" "$C" "$N" "$C" "$N"
    if has_tty; then
        read -r choice < /dev/tty || choice=1
    else
        echo "1"
    fi
    case "$choice" in
        2) ACTION="uninstall" ;;
        3) echo; exit 0 ;;
        *) ACTION="update"; echo ;;
    esac
}

add_path_line() {
    local dir="$1" rc
    case "${SHELL##*/}" in
        zsh)  rc="$HOME/.zshrc" ;;
        bash) if [ "$OS" = "macos" ]; then rc="$HOME/.bash_profile"; else rc="$HOME/.bashrc"; fi ;;
        fish) NOTES+=("fish shell: run  fish_add_path $dir"); return 0 ;;
        *)    rc="$HOME/.profile" ;;
    esac
    if [ -f "$rc" ] && grep -qsF "$PATH_MARK" "$rc"; then
        RC_FILE="$rc"
        return 0
    fi
    printf '\n%s\nexport PATH="%s:$PATH"\n' "$PATH_MARK" "$dir" >> "$rc"
    RC_FILE="$rc"
}

link_command() {
    local src="$1" linked=0

    if [ "$OS" = "termux" ]; then
        done_line "Command ready: myanime"
        return 0
    fi

    mkdir -p "$HOME/.local/bin"
    if [ "$src" != "$HOME/.local/bin/myanime" ] && [ -e "$src" ]; then
        ln -sf "$src" "$HOME/.local/bin/myanime"
    fi

    if PATH="$ORIG_PATH" command -v myanime >/dev/null 2>&1; then
        done_line "Command ready: myanime"
        return 0
    fi

    if [ -d /usr/local/bin ] && [ -w /usr/local/bin ]; then
        ln -sf "$src" /usr/local/bin/myanime
        linked=1
    fi

    if [ "$linked" -eq 1 ]; then
        done_line "Command linked to /usr/local/bin/myanime"
    else
        add_path_line "$HOME/.local/bin"
        done_line "Command added to PATH ($RC_FILE)"
        NOTES+=("Open a new terminal (or run: source $RC_FILE) so 'myanime' is available everywhere.")
    fi
}

remove_links() {
    if [ -L /usr/local/bin/myanime ]; then
        local target
        target="$(readlink /usr/local/bin/myanime 2>/dev/null || true)"
        case "$target" in
            *myanime*)
                rm -f /usr/local/bin/myanime 2>/dev/null || true
                ;;
        esac
    fi
    if [ -L "$HOME/.local/bin/myanime" ]; then
        rm -f "$HOME/.local/bin/myanime" 2>/dev/null || true
    fi
    local rc tmp line skip
    for rc in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.bash_profile" "$HOME/.profile"; do
        if [ -f "$rc" ] && grep -qF "$PATH_MARK" "$rc"; then
            tmp="$(mktemp)"
            skip=0
            while IFS= read -r line || [ -n "$line" ]; do
                if [ "$line" = "$PATH_MARK" ]; then skip=1; continue; fi
                if [ "$skip" -eq 1 ]; then skip=0; continue; fi
                printf '%s\n' "$line"
            done < "$rc" > "$tmp"
            cat "$tmp" > "$rc"
            rm -f "$tmp"
        fi
    done
}

# ──────────────────────────── Actions ────────────────────────────
do_install() {
    local pkg_spec="$APP_ZIP"
    if [ -n "$LOCAL_SRC" ]; then
        pkg_spec="$LOCAL_SRC"
    fi

    if [ "$OS" = "termux" ]; then
        INSTALL_MODE="termux"
        TOTAL_STEPS=3
        run_step "Updating Termux packages & installing Python" \
            "pkg update -y && pkg install -y python"
        run_step "Installing MyAnime" \
            "pip install --force-reinstall --no-deps '$pkg_spec' || pip install --force-reinstall --no-deps --break-system-packages '$pkg_spec'"
        done_line "Command ready: myanime"
        return 0
    fi

    if command -v uv >/dev/null 2>&1; then
        INSTALL_MODE="uv"
        TOTAL_STEPS=2
        run_step "Installing MyAnime via uv" \
            "uv tool install --force --reinstall 'myanime @ $pkg_spec'"
        local uv_bin
        uv_bin="$(uv tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")"
        link_command "$uv_bin/myanime"
        return 0
    fi

    if venv_ok; then
        INSTALL_MODE="venv"
        TOTAL_STEPS=3
        run_step "Creating isolated Python environment" \
            "rm -rf '$VENV_DIR' && mkdir -p '$INSTALL_DIR' && python3 -m venv '$VENV_DIR'"
        run_step "Installing MyAnime" \
            "'$VENV_DIR/bin/pip' install --upgrade pip && '$VENV_DIR/bin/pip' install --force-reinstall --no-deps '$pkg_spec'"
        link_command "$VENV_DIR/bin/myanime"
        return 0
    fi

    # Fallback: install uv (downloads standalone Python, zero Homebrew needed!)
    INSTALL_MODE="uv"
    TOTAL_STEPS=3
    run_step "Installing uv (no Homebrew needed)" \
        "curl -LsSf https://astral.sh/uv/install.sh | UV_NO_MODIFY_PATH=1 sh"
    run_step "Installing MyAnime via uv" \
        "'$HOME/.local/bin/uv' tool install --force --reinstall --python 3.12 'myanime @ $pkg_spec'"
    local uv_bin
    uv_bin="$("$HOME/.local/bin/uv" tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")"
    link_command "$uv_bin/myanime"
}

do_uninstall() {
    TOTAL_STEPS=2
    if [ "$OS" = "termux" ]; then
        run_step "Removing MyAnime package" \
            "pip uninstall -y myanime || pip uninstall -y --break-system-packages myanime || true"
        done_line "Cleaned up command"
    else
        run_step "Removing MyAnime installation" \
            "if command -v uv >/dev/null 2>&1; then uv tool uninstall myanime || true; fi; rm -rf '$INSTALL_DIR'"
        remove_links
        done_line "Removed command links and PATH entry"
    fi

    echo
    rule 48 "$G"
    printf ' %s✔%s MyAnime removed successfully\n' "$G" "$N"
    rule 48 "$G"
    echo
    printf ' %sYour saved anime list was left untouched at:%s %s\n\n' "$GRAY" "$N" "$HOME/myanime_data.json"
}

# ────────────────────────────── Main ──────────────────────────────
main() {
    detect_os
    print_header
    ask_action

    if [ "$ACTION" = "uninstall" ]; then
        do_uninstall
        return 0
    fi

    local start_ts elapsed
    start_ts="$(date +%s)"
    do_install
    elapsed=$(( $(date +%s) - start_ts ))

    echo
    rule 48 "$G"
    printf ' %s✔%s Installation completed successfully  %s(%ss)%s\n' "$G" "$N" "$GRAY" "$elapsed" "$N"
    rule 48 "$G"
    echo
    printf ' %s▶%s Start MyAnime by typing:\n' "$Y" "$N"
    printf '   %s%smyanime%s\n\n' "$C" "$B" "$N"
    printf ' %sCommands:%s myanime -l  •  myanime --watched  •  myanime --watching  •  myanime -H\n' "$GRAY" "$N"
    printf ' %sData file:%s %s\n' "$GRAY" "$N" "$HOME/myanime_data.json"
    printf ' %sBrand:%s %s\n' "$GRAY" "$N" "SarkVibez / XAUUSD"

    local note
    if [ "${#NOTES[@]}" -gt 0 ]; then
        for note in "${NOTES[@]}"; do
            [ -n "$note" ] || continue
            echo
            printf ' %s▸%s %s\n' "$Y" "$N" "$note"
        done
    fi
    echo
}

main "$@"
