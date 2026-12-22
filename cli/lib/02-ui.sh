# ============================================================================
# GUM DETECTION & UI WRAPPERS
# ============================================================================

# Detect gum availability (don't auto-install)
if gum --version >/dev/null 2>&1; then
    HAS_GUM=true
else
    HAS_GUM=false
fi

# -----------------------------------------------------------------------------
# ui_choose - Interactive selection (instant keys for short lists, filter for long lists)
#
# Arguments:
#   $1 - Prompt text
#   Remaining args or stdin - Options to choose from
#
# Outputs:
#   Selected value to stdout
#
# Returns:
#   1 if cancelled or no selection
# -----------------------------------------------------------------------------
ui_letter_key() {
    local index="$1"
    local alphabet="abcdefghijklmnopqrstuvwyz"
    local base=${#alphabet}
    local key=""
    local n="$index"

    while true; do
        local rem=$((n % base))
        key="${alphabet:rem:1}${key}"
        n=$((n / base - 1))
        [ "$n" -lt 0 ] && break
    done

    printf '%s' "$key"
}

ui_letter_list() {
    local count="${1:-0}"
    local i=0
    while [ "$i" -lt "$count" ]; do
        ui_letter_key "$i"
        i=$((i + 1))
    done
}

ui_back_label() {
    local item
    for item in "$@"; do
        if [ -n "$item" ] && ui_is_back_selection "$item"; then
            printf '%s' "$item"
            return 0
        fi
    done
    printf 'Cancel'
}

ui_text_center() {
    local text="$1"
    local width="${2:-50}"
    local text_len=${#text}

    if [ "$text_len" -ge "$width" ]; then
        printf "%s" "${text:0:$width}"
        return
    fi

    local left_pad=$(( (width - text_len) / 2 ))
    local right_pad=$(( width - text_len - left_pad ))
    printf "%*s%s%*s" "$left_pad" "" "$text" "$right_pad" ""
}

ui_list_filter() {
    local query="${1:-}"
    shift
    local item
    for item in "$@"; do
        if [ -z "$query" ] || [[ "${item,,}" == *"${query,,}"* ]]; then
            printf '%s\n' "$item"
        fi
    done
}

ui_traffic_color() {
    local status="${1:-}"
    case "$status" in
        online)        printf '🟢';;
        launching)     printf '🟠';;
        error|errored) printf '🔴';;
        stopped)       printf '🟡';;
        uninitialized) printf '⚪';;
        *)             printf '⚪';;
    esac
}

_ui_normalize_choice() {
    local choice="${1:-}"

    choice="${choice//$'\r'/}"
    case "$choice" in
        $'\e'|$'\177'|$'\b') printf 'x'; return 0 ;;
    esac

    choice="${choice#"${choice%%[![:space:]]*}"}"
    choice="${choice%"${choice##*[![:space:]]}"}"
    choice="${choice,,}"

    case "$choice" in
        esc|escape|backspace) choice="x" ;;
    esac

    if [[ "$choice" =~ ^([[:alnum:]?]+)\).*$ ]]; then
        choice="${BASH_REMATCH[1]}"
    elif [[ "$choice" =~ ^([[:alnum:]?]+)[[:space:]].*$ ]]; then
        choice="${BASH_REMATCH[1]}"
    fi

    printf '%s' "$choice"
}

# Filter queries keep their full text: unlike menu choices, whitespace does
# not reduce them to the first token. Only a sole cancel token is reserved.
_ui_normalize_filter_query() {
    local query="${1:-}"

    query="${query//$'\r'/}"
    case "$query" in
        $'\e'|$'\177'|$'\b') printf 'x'; return 0 ;;
    esac

    query="${query#"${query%%[![:space:]]*}"}"
    query="${query%"${query##*[![:space:]]}"}"
    query="${query,,}"
    case "$query" in
        esc|escape|backspace) query="x" ;;
    esac
    printf '%s' "$query"
}

SHIPGLOWS_SKIP_NEXT_PAUSE=false
SHIPGLOWS_RETURN_TO_MAIN_MENU=false
if [ -z "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE:-}" ]; then
    SHIPGLOWS_SKIP_NEXT_PAUSE_FILE=$(mktemp "${TMPDIR:-/tmp}/shipglows-skip-pause.XXXXXX" 2>/dev/null || printf '%s/shipglows-skip-pause-%s' "${TMPDIR:-/tmp}" "$$")
    rm -f "$SHIPGLOWS_SKIP_NEXT_PAUSE_FILE" 2>/dev/null || true
    SHIPGLOWS_SKIP_NEXT_PAUSE_FILE="$SHIPGLOWS_SKIP_NEXT_PAUSE_FILE"
fi

ui_skip_next_pause() {
    SHIPGLOWS_SKIP_NEXT_PAUSE=true
    SHIPGLOWS_SKIP_NEXT_PAUSE=true
    if [ -n "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE:-}" ]; then
        : > "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE}" 2>/dev/null || true
    fi
}

ui_return_back() {
    ui_skip_next_pause
    return 0
}

# Request navigation out of the current grouped submenu and back to the root
# menu. This is intentionally separate from ui_return_back(), which only skips
# the pause after one action.
ui_return_to_main_menu() {
    SHIPGLOWS_RETURN_TO_MAIN_MENU=true
}

ui_should_return_to_main_menu() {
    if [ "${SHIPGLOWS_RETURN_TO_MAIN_MENU:-false}" = "true" ]; then
        SHIPGLOWS_RETURN_TO_MAIN_MENU=false
        return 0
    fi
    return 1
}

ui_should_skip_next_pause() {
    if [ "${SHIPGLOWS_SKIP_NEXT_PAUSE:-false}" = "true" ] || { [ -n "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE:-}" ] && [ -f "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE}" ]; }; then
        SHIPGLOWS_SKIP_NEXT_PAUSE=false
        SHIPGLOWS_SKIP_NEXT_PAUSE=false
        [ -n "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE:-}" ] && rm -f "${SHIPGLOWS_SKIP_NEXT_PAUSE_FILE}" 2>/dev/null || true
        return 0
    fi
    return 1
}

_ui_drain_tty_until_quiet() {
    local max_bytes="${1:-64}"
    local timeout="${2:-0.01}"
    local drained=0

    if ! { [ -r /dev/tty ] && : < /dev/tty; } 2>/dev/null; then
        return 0
    fi

    # An idle terminal returns immediately. Only open a short quiet window
    # after input is already pending, then bound the amount consumed so this
    # helper cannot wait indefinitely on a noisy terminal.
    read -rsn1 -t 0 _ < /dev/tty 2>/dev/null || return 0
    while [ "$drained" -lt "$max_bytes" ]; do
        read -rsn1 -t "$timeout" _ < /dev/tty 2>/dev/null || break
        drained=$((drained + 1))
    done
}

ui_flush_pending_input() {
    _ui_drain_tty_until_quiet 64 0.01
}

ui_is_back_choice() {
    local choice
    choice=$(_ui_normalize_choice "${1:-}")
    case "$choice" in
        x|q) return 0 ;;
        *) return 1 ;;
    esac
}

ui_is_back_selection() {
    local selection="${1:-}"
    case "$selection" in
        ""|"Cancel"|"Back"|"Back to menu"|*" Back"|*"Back "*) return 0 ;;
        *) return 1 ;;
    esac
}

ui_back_label() {
    local item
    for item in "$@"; do
        if [ -n "$item" ] && ui_is_back_selection "$item"; then
            printf '%s' "$item"
            return 0
        fi
    done
    printf 'Cancel'
}

ui_read_key() {
    local __target_var="$1"
    local __value=""

    if [ -r /dev/tty ] && { : < /dev/tty; } 2>/dev/null; then
        read -rsn1 __value < /dev/tty
        _ui_drain_tty_until_quiet 64 0.01
        printf '\r\n' >&2
    else
        read -r __value
    fi

    printf -v "$__target_var" '%s' "$__value"
}

ui_box_header() {
    # Deprecated: use ui_screen_header or ui_text_center instead.
    # Kept for backward compatibility with external scripts.
    local title="$1"
    local border_color="${2:-$CYAN}"
    local title_color="${3:-$YELLOW}"
    local content_width="${4:-50}"

    if [ ${#title} -gt "$content_width" ]; then
        title="${title:0:$content_width}"
    fi

    local rule=""
    local i
    for ((i=0; i<content_width; i++)); do
        rule+="═"
    done
    local left_pad=$(( (content_width - ${#title}) / 2 ))
    local right_pad=$(( content_width - ${#title} - left_pad ))

    printf "%b╔%s╗%b\n" "$border_color" "$rule" "$NC"
    printf "%b║%b%*s%s%*s%b║%b\n" "$border_color" "$title_color" "$left_pad" "" "$title" "$right_pad" "" "$border_color" "$NC"
    printf "%b╚%s╝%b\n" "$border_color" "$rule" "$NC"
}

center_fixed_width() {
    ui_text_center "$1" "${2:-46}"
}

ui_screen_header() {
    local title="$1"
    local variant="${2:-default}"
    local border_color="$CYAN"
    local title_color="$YELLOW"
    local gum_border_color="212"
    local brand="ShipGlows DevServer"
    local content_width=50
    local inner_width=46

    case "$variant" in
        danger)
            border_color="$RED"
            title_color="$YELLOW"
            gum_border_color="196"
            ;;
        success)
            border_color="$GREEN"
            title_color="$GREEN"
            gum_border_color="46"
            ;;
    esac

    if [ ${#title} -gt "$inner_width" ]; then
        title="${title:0:$inner_width}"
    fi

    if [ "$HAS_GUM" = true ] && command -v gum >/dev/null 2>&1; then
        local brand_line
        local title_line
        local colored_brand_line
        local colored_title_line
        brand_line="$(center_fixed_width "$brand" "$inner_width")"
        title_line="$(center_fixed_width "$title" "$inner_width")"
        printf -v colored_brand_line "%b%s%b" "$YELLOW" "$brand_line" "$NC"
        printf -v colored_title_line "%b%s%b" "$title_color" "$title_line" "$NC"

        gum style \
            --foreground 212 --border-foreground "$gum_border_color" --border double \
            --align left --width 50 --margin "1 2" --padding "1 2" \
            "$colored_brand_line" "$colored_title_line"
        echo ""
        return 0
    fi

    local rule=""
    local i
    for ((i=0; i<content_width; i++)); do
        rule+="═"
    done

    local brand_left=$(( (inner_width - ${#brand}) / 2 ))
    local brand_right=$(( inner_width - ${#brand} - brand_left ))
    local title_left=$(( (inner_width - ${#title}) / 2 ))
    local title_right=$(( inner_width - ${#title} - title_left ))

    printf "%b╔%s╗%b\n" "$border_color" "$rule" "$NC"
    printf "%b║%50s║%b\n" "$border_color" "" "$NC"
    printf "%b║  %b%*s%s%*s%b  ║%b\n" "$border_color" "$YELLOW" "$brand_left" "" "$brand" "$brand_right" "" "$border_color" "$NC"
    printf "%b║  %b%*s%s%*s%b  ║%b\n" "$border_color" "$title_color" "$title_left" "" "$title" "$title_right" "" "$border_color" "$NC"
    printf "%b║%50s║%b\n" "$border_color" "" "$NC"
    printf "%b╚%s╝%b\n" "$border_color" "$rule" "$NC"
    echo ""
}

ui_action_header() {
    # Deprecated: alias kept for backward compatibility.
    ui_screen_header "$@"
}

ui_read_choice() {
    local __target_var="$1"
    local __raw_choice=""

    ui_read_key __raw_choice
    __raw_choice=$(_ui_normalize_choice "$__raw_choice")

    printf -v "$__target_var" '%s' "$__raw_choice"
}

ui_run_menu_action() {
    local _label="${1:-}"
    local action="${2:-}"
    local display_mode="${3:-screen}"

    [ -z "$action" ] && return 1

    case "$display_mode" in
        screen|clear)
            clear
            ;;
        inline|"")
            ;;
        *)
            clear
            ;;
    esac

    "$action"
}

ui_read_line() {
    local __target_var="$1"
    local __value=""

    if [ -r /dev/tty ] && { : < /dev/tty; } 2>/dev/null; then
        read -r __value < /dev/tty
    else
        read -r __value
    fi

    printf -v "$__target_var" '%s' "$__value"
}

ui_filter_choose() {
    local prompt="$1"
    shift

    local items=()
    if [ $# -gt 0 ]; then
        items=("$@")
    else
        while IFS= read -r line; do
            items+=("$line")
        done
    fi

    if [ ${#items[@]} -eq 0 ]; then
        return 1
    fi

    if [ "$HAS_GUM" = true ] && command -v gum >/dev/null 2>&1; then
        ui_flush_pending_input
        local selected
        selected=$(printf '%s\n' "${items[@]}" | gum filter --header "ShipGlows DevServer · $prompt" --placeholder "Type to search · Esc/Ctrl-C to cancel")
        local rc=$?
        if [ $rc -ne 0 ]; then
            ui_skip_next_pause
            return $rc
        fi
        printf '%s\n' "$selected"
        return 0
    fi

    if command -v fzf >/dev/null 2>&1; then
        ui_flush_pending_input
        local selected
        selected=$(printf '%s\n' "${items[@]}" | FZF_DEFAULT_OPTS= fzf \
            --prompt "ShipGlows DevServer · $prompt > " \
            --height "${SHIPGLOWS_FZF_HEIGHT:-70%}" \
            --layout reverse \
            --border \
            --cycle \
            --header "Type to search · Esc/Ctrl-C to cancel" \
            --bind "enter:accept")
        local rc=$?
        if [ $rc -ne 0 ]; then
            ui_skip_next_pause
            return $rc
        fi
        printf '%s\n' "$selected"
        return 0
    fi

    local query=""
    local matches=()
    while true; do
        echo -e "${YELLOW}ShipGlows DevServer · $prompt${NC}" >&2
        echo -e "${YELLOW}Search:${NC} \c" >&2
        ui_flush_pending_input
        ui_read_line query
        query=$(_ui_normalize_filter_query "$query")

        case "$query" in
            x|q)
                ui_skip_next_pause
                return 1
                ;;
        esac

        matches=()
        local item
        while IFS= read -r item; do
            [ -n "$item" ] && matches+=("$item")
        done < <(ui_list_filter "$query" "${items[@]}")

        if [ ${#matches[@]} -eq 0 ]; then
            echo -e "${RED}No match${NC}" >&2
            continue
        fi

        if [ ${#matches[@]} -eq 1 ]; then
            echo "${matches[0]}"
            return 0
        fi

        if [ ${#matches[@]} -gt 9 ]; then
            echo -e "${YELLOW}${#matches[@]} matches. Type more letters to narrow the list.${NC}" >&2
            continue
        fi

        local keys=()
        local i=0
        for item in "${matches[@]}"; do
            local key
            key=$(ui_letter_key "$i")
            keys+=("$key")
            echo -e "  ${CYAN}$key)${NC} $item" >&2
            ((i++))
        done
        echo -e "  ${CYAN}x)${NC} Cancel" >&2
        echo "" >&2
        echo -e "${YELLOW}Choose:${NC} \c" >&2

        local choice
        ui_read_choice choice
        if ui_is_back_choice "$choice" || [ -z "$choice" ]; then
            ui_skip_next_pause
            return 1
        fi
        for ((i=0; i<${#keys[@]}; i++)); do
            if [ "$choice" = "${keys[$i]}" ]; then
                echo "${matches[$i]}"
                return 0
            fi
        done
        echo -e "${RED}Invalid choice${NC}" >&2
    done
}

_ui_choose_short_list() {
    local folders_mode=false
    if [ "$1" = --folders ]; then folders_mode=true; shift; fi
    local prompt="$1"
    local back_label="$2"
    shift 2
    local items=("$@")

    if [ ${#items[@]} -eq 0 ]; then
        return 1
    fi

    echo -e "${YELLOW}$prompt${NC}" >&2
    echo "" >&2
    local keys=()
    local i=0
    for item in "${items[@]}"; do
        keys+=("$(ui_letter_key "$i")")
        echo -e "  ${CYAN}${keys[$i]})${NC} $item" >&2
        ((i++))
    done
    echo "" >&2
    echo -e "  ${CYAN}x)${NC} $back_label" >&2
    echo "" >&2
    echo -e "${YELLOW}Choose:${NC} \c" >&2

    local choice
    if [ "$folders_mode" = true ]; then
        # A folder name can start with a shortcut. Resolve it only on Enter.
        ui_read_line choice
        choice=$(_ui_normalize_filter_query "$choice")
    else
        ui_read_choice choice
    fi

    if ui_is_back_choice "$choice" || [ -z "$choice" ]; then
        ui_skip_next_pause
        if [ "$back_label" != "Cancel" ]; then
            echo "$back_label"
            return 0
        fi
        return 1
    fi

    for ((i=0; i<${#keys[@]}; i++)); do
        if [ "$choice" = "${keys[$i]}" ]; then
            echo "${items[$i]}"
            return 0
        fi
    done

    if [ "$folders_mode" = true ]; then
        local folder
        for item in "${items[@]}"; do
            folder=${item##*/}
            if [[ "${folder,,}" == "$choice" || "${item,,}" == "$choice" ]]; then
                printf '%s\n' "$item"
                return 0
            fi
        done
        return 1
    fi

    for ((i=0; i<${#items[@]}; i++)); do
        local match_candidate=${items[$i]}
        match_candidate=$(printf '%s' "$match_candidate" | sed 's/^[^ ]* //')
        if [ "${match_candidate,,}" = "${choice}" ]; then
            echo "${items[$i]}"
            return 0
        fi
    done

    echo -e "${RED}Invalid choice${NC}" >&2
    return 1
}

ui_choose() {
    if [ "$1" = --folders ]; then
        shift
        if [ "$#" -le 6 ]; then
            shift
            _ui_choose_short_list --folders "Folder name or letter + Enter" Cancel "$@"
            return $?
        fi
    fi
    local prompt="$1"
    shift

    if [ "$HAS_GUM" = true ]; then
        # Collect items
        local items=()
        if [ $# -gt 0 ]; then
            items=("$@")
        else
            while IFS= read -r line; do
                items+=("$line")
            done
        fi

        if [ ${#items[@]} -le 5 ]; then
            local filtered_items=()
            local has_back_item=false
            local back_label
            back_label=$(ui_back_label "${items[@]}")
            local item
            for item in "${items[@]}"; do
                if [ -n "$item" ] && ui_is_back_selection "$item"; then
                    has_back_item=true
                    continue
                fi
                filtered_items+=("$item")
            done

            gum style --foreground 11 "$prompt" >&2
            echo "" >&2
            local keys=()
            local i=0
            for item in "${filtered_items[@]}"; do
                local key
                key=$(ui_letter_key "$i")
                keys+=("$key")
                printf '  %s %s\n' "$(gum style --foreground 212 "${key})")" "$item" >&2
                ((i++))
            done
            echo "" >&2
            printf '  %s %s\n' "$(gum style --foreground 212 "x)")" "$back_label" >&2
            echo "" >&2
            printf '%s' "$(gum style --foreground 11 "Choose: ")" >&2

            local choice
            ui_read_choice choice

            if ui_is_back_choice "$choice" || [ -z "$choice" ]; then
                ui_skip_next_pause
                if [ "$has_back_item" = true ]; then
                echo "$back_label"
                return 0
            fi
            return 1
        fi

        for ((i=0; i<${#keys[@]}; i++)); do
            if [ "$choice" = "${keys[$i]}" ]; then
                echo "${filtered_items[$i]}"
                return 0
            fi
        done

        for ((i=0; i<${#filtered_items[@]}; i++)); do
            local match_candidate=${filtered_items[$i]}
            match_candidate=$(printf '%s' "$match_candidate" | sed 's/^[^ ]* //')
            if [ "${match_candidate,,}" = "${choice}" ]; then
                echo "${filtered_items[$i]}"
                return 0
            fi
        done

                echo -e "${RED}Invalid choice${NC}" >&2
                return 1
        else
            local selected
            selected=$(ui_filter_choose "$prompt" "${items[@]}")
            local rc=$?
            [ $rc -ne 0 ] && return $rc
            if ui_is_back_selection "$selected"; then
                ui_skip_next_pause
            fi
            printf '%s\n' "$selected"
            return 0
        fi
    else
        # Lettered list fallback
        local options=()
        if [ $# -gt 0 ]; then
            options=("$@")
        else
            while IFS= read -r line; do
                options+=("$line")
            done
        fi

        if [ ${#options[@]} -gt 5 ]; then
            local selected
            selected=$(ui_filter_choose "$prompt" "${options[@]}")
            local rc=$?
            [ $rc -ne 0 ] && return $rc
            if ui_is_back_selection "$selected"; then
                ui_skip_next_pause
            fi
            printf '%s\n' "$selected"
            return 0
        fi

        _ui_choose_short_list "$prompt" "$(ui_back_label "${options[@]}")" "${options[@]}"
    fi
}

# -----------------------------------------------------------------------------
# ui_input - Text input (gum input || read)
#
# Arguments:
#   $1 - Prompt text
#   $2 - Placeholder text (optional)
#   $3 - "--password" for hidden input (optional)
#
# Outputs:
#   User input to stdout
# -----------------------------------------------------------------------------
ui_input() {
    local prompt="$1"
    local placeholder="${2:-}"
    local password_flag="${3:-}"

    if [ "$HAS_GUM" = true ]; then
        if [ "$password_flag" = "--password" ]; then
            gum input --placeholder "$placeholder" --password
        elif [ -n "$placeholder" ]; then
            gum input --placeholder "$placeholder"
        else
            gum input --placeholder "$prompt"
        fi
    else
        if [ "$password_flag" = "--password" ]; then
            echo -e "${YELLOW}${prompt}${NC} \c" >&2
            read -rs value
            echo "" >&2
            echo "$value"
        else
            echo -e "${YELLOW}${prompt}${NC} \c" >&2
            read -r value
            echo "$value"
        fi
    fi
}

# -----------------------------------------------------------------------------
# ui_confirm - Yes/no confirmation with one-key input
#
# Arguments:
#   $1 - Prompt text
#
# Returns:
#   0 for yes, 1 for no
# -----------------------------------------------------------------------------
ui_confirm() {
    local prompt="$1"
    local answer=""

    if [ "$HAS_GUM" = true ]; then
        printf '%s' "$(gum style --foreground 11 "${prompt} (y/o/N): ")" >&2
    else
        echo -e "${YELLOW}${prompt} (y/o/N):${NC} \c" >&2
    fi

    ui_read_choice answer

    case "$answer" in
        y|yes|o|oui) return 0 ;;
        *) return 1 ;;
    esac
}

# -----------------------------------------------------------------------------
# ui_header - Styled header (gum style || ANSI echo)
#
# Arguments:
#   $1 - Title text
#   $2 - Subtitle (optional)
#   $3 - Status left (optional, shown at top-left)
#   $4 - Status right (optional, shown at top-right)
#   $5 - Extra header block (optional, newline-delimited)
# -----------------------------------------------------------------------------
ui_header() {
    local title="$1"
    local subtitle="${2:-}"
    local status_left="${3:-}"
    local status_right="${4:-}"
    local extra_block="${5:-}"
    local width=50
    local content_width=46

    local status_line=""
    if [ -n "$status_left" ] || [ -n "$status_right" ]; then
        if [ -n "$status_left" ] && [ -n "$status_right" ]; then
            status_line="${status_left} |  ${status_right}"
        else
            status_line="${status_left}${status_right}"
        fi
        if [ ${#status_line} -gt "$content_width" ]; then
            status_line="${status_line:0:$content_width}"
        else
            local status_pad=$(( (content_width - ${#status_line}) / 2 ))
            status_line="$(printf '%*s%s' "$status_pad" '' "$status_line")"
        fi
    fi

    if [ "$HAS_GUM" = true ]; then
        local header_lines=()
        local title_line
        local colored_title_line
        if [ -n "$status_line" ]; then
            header_lines+=("$status_line" "")
        fi
        title_line=$(ui_text_center "$title" "$content_width")
        printf -v colored_title_line "%b%s%b" "$YELLOW" "$title_line" "$NC"
        header_lines+=("$colored_title_line")
        if [ -n "$subtitle" ]; then
            header_lines+=("$(ui_text_center "$subtitle" "$content_width")")
        fi
        if [ -n "$extra_block" ]; then
            while IFS= read -r extra_line; do
                header_lines+=("$extra_line")
            done <<< "$extra_block"
        fi

        gum style \
            --foreground 212 --border-foreground 212 --border double \
            --align left --width 50 --margin "1 2" --padding "1 2 0 2" \
            "${header_lines[@]}"
    else
        echo -e "${CYAN}══════════════════════════════════════════════════${NC}"
        if [ -n "$status_line" ]; then
            echo -e " ${GREEN}${status_line}${NC}"
            echo -e "${CYAN}--------------------------------------------------${NC}"
        fi
        printf " %b%s%b\n" "$YELLOW" "$(ui_text_center "$title" "$content_width")" "$NC"
        if [ -n "$subtitle" ]; then
            printf " %b%s%b\n" "$BLUE" "$(ui_text_center "$subtitle" "$content_width")" "$NC"
        fi
        if [ -n "$extra_block" ]; then
            while IFS= read -r extra_line; do
                printf " %b\n" "$extra_line"
            done <<< "$extra_block"
        fi
        echo -e "${CYAN}══════════════════════════════════════════════════${NC}"
    fi
}

# -----------------------------------------------------------------------------
# ui_spinner - Loading indicator (gum spin || echo + run)
#
# Arguments:
#   $1 - Title/message
#   $2+ - Command to run
# -----------------------------------------------------------------------------
ui_spinner() {
    local title="$1"
    shift

    if [ "$HAS_GUM" = true ]; then
        gum spin --spinner dot --title "$title" -- "$@"
    else
        echo -e "${BLUE}${title}${NC}" >&2
        "$@"
    fi
}

# -----------------------------------------------------------------------------
# ui_pause - wait for one keypress with dual-mode support
#
# Arguments:
#   $1 - Optional message (default: "Appuie sur une touche pour continuer...")
# -----------------------------------------------------------------------------
ui_pause() {
    local msg="${1:-Appuie sur une touche pour continuer...}"
    local pause_key=""

    msg="${msg//Entrée/une touche}"
    msg="${msg//Enter/any key}"

    if [ "$HAS_GUM" = true ]; then
        echo ""
        gum style --foreground 240 "$msg" >&2
    else
        echo ""
        echo -e "${YELLOW}${msg}${NC}"
    fi

    ui_read_key pause_key
}

