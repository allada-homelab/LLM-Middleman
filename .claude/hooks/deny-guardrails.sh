#!/usr/bin/env bash
# PreToolUse(Bash) hook — deterministic deny for the project's hard rules.
#
# Turns prose ("never force-push, never bypass the gate, never amend a published
# commit, never kill user processes, never admin-merge") into a few fast greps.
# Denies via permissionDecision:"deny". Fails OPEN: if jq is missing or input is
# unreadable, it allows the command rather than blocking work.
#
# It stops slips and is no sandbox: it doesn't see a command in a script or a variable (`$c`),
# nor one that another program runs (`python3 -c "…"`).
#
# A bare `git commit --amend` of unpushed WIP stays allowed — only amend chained
# with push is blocked.

set -euo pipefail

command -v jq >/dev/null 2>&1 || exit 0

input=$(cat 2>/dev/null || echo "")
[ -z "$input" ] && exit 0

cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null || echo "")
[ -z "$cmd" ] && exit 0

nl=$'\n'

deny() {
    jq -nc --arg r "$1" \
        '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
    exit 0
}

# `git … <subcommand>`, allowing git's own global options in between — `git -C <dir> push`
# is routine here because the project ships a worktree workflow.
git_cmd='git([[:space:]]+-[^[:space:]]+([[:space:]]+[^-][^[:space:]]*)?)*[[:space:]]+'
git_push="${git_cmd}push"
# Where a word ends: a space or any other shell separator (`git push -f; …`), or the line end.
separators="[:space:];|&()<>\"'\`"
word_end="([$separators]|\$)"

# The rules read $code: the command as the shell reads it, so a text that only mentions a
# command doesn't count. A quoted string becomes one word: $gap stands for each space or
# separator in it. Comments and heredoc text are left out. What runs inside `$(…)`, `(…)` or
# backticks follows the line it is in, on lines that start with $gap.
#
# This is a simple reading, so the rules read the command as typed, mentions included, where it
# may be wrong: the command names something that can run a text ($runs_text), awk is missing, or
# awk exits 1. It does that when a quote or heredoc doesn't end, or when the text is too long to
# read before the hook's time limit: a hook that runs out of time refuses nothing.
gap=$'\037'
# A shell, or a word that lets this one run a text or a file. `.` counts only before a file name.
runs_text='(^|[^[:alnum:]_.-])((a|ba|da|z|k|mk|c|tc|fi|pw|s)?sh|su|SHELL|eval|source|trap)([^[:alnum:]_.-]|$)|(^|[[:space:];|&(])[.][[:space:]]+[^-[:space:][:digit:];|&>#]'
reads_text="(^$gap?|[;|&])[[:space:]]*(grep|rg|git|gh|echo|man|which|type|command[[:space:]]+-v)[[:space:]][^;|&]*"
# LC_ALL=C: on long UTF-8 lines macOS's kind of awk is some ten times slower, near the 5 s limit.
if grep -qE "$runs_text" <<<"$cmd" || ! code=$(LC_ALL=C awk -v gap="$gap" '
    # \047 is a single quote. text, quote and closer hold one entry per nested level.
    BEGIN { depth = 0 }
    function put(s) { if (depth) text[depth] = text[depth] s; else printf "%s", s }
    function put_quoted(c) { put(c ~ /[[:space:];|&()<>"`\047]/ ? gap : c) }
    function enter(end) { put(gap); closer[++depth] = end; text[depth] = gap; quote[depth] = ""; last = "(" }

    heredoc != "" {
        sub(/^\t+/, "")
        if ($0 == heredoc) heredoc = ""
        else if (expands && /(^|[^\\])(\$\(|`)/) exit 1  # the shell runs this
        next
    }
    {
        n = length($0)
        if ((total += n) > 10000) exit 1
        if (!joined) last = " "
        joined = 0
        for (i = 1; i <= n; i++) {
            c = substr($0, i, 1)
            q = quote[depth]
            before = last; last = c
            if (q == "\047" && c != q && !(ansi && c == "\\")) put_quoted(c)
            else if (c == "\\") { if (joined = (i == n)) last = before; put_quoted(substr($0, ++i, 1)) }
            else if (q != "" && c == q) quote[depth] = ""
            else if (q == "" && c == closer[depth]) {
                if (c == ")" && text[depth] ~ /case[[:space:]].*[[:space:]]in[[:space:]]/) exit 1  # `case x in x) …`
                inside = inside text[depth--] "\n"
            }
            else if (c == "`" || c == "$" && substr($0, i + 1, 1) == "(") {
                if (c == "$") i++
                enter(c == "$" ? ")" : c)
            }
            else if (q != "") put_quoted(c)
            else if (c == "(") enter(")")
            else if (c == "#" && before == ")") exit 1  # a comment in `(x)#y`, but not in `$(x)#y`
            else if (c == "#" && before ~ /[[:space:];|&(]/) break
            else {
                if (c ~ /["\047]/) { quote[depth] = c; ansi = (before == "$") }
                else put(c)
                if (c == "<" && before != c && substr($0, i, 3) ~ /^<<[^<]?$/) {
                    rest = substr($0, i)  # some BWK awks get RLENGTH wrong if match() is given the substr
                    if (!match(rest, /^<<-?[ \t]*["\047\\]?[A-Za-z_][A-Za-z0-9_-]*["\047]?/)) exit 1
                    heredoc = substr(rest, 1, RLENGTH)
                    expands = heredoc !~ /["\047\\]/
                    gsub(/^<<-?[ \t]*|["\047\\]/, "", heredoc)
                    i += RLENGTH - 1
                }
            }
        }
        if (quote[depth] != "") { put(gap); next }
        if (joined) { put(" "); next }
        put(depth ? "\n" gap : "\n" inside)
        if (!depth) inside = ""
    }
    END { if (heredoc != "" || depth || quote[0] != "") exit 1 }
' <<<"$cmd"); then
    code=${cmd//\\$nl/ }
    reads_text='$^'  # matches nothing: `echo pkill node | sh`
fi

# 1a. bare force push (--force / -f). --force-with-lease is the sanctioned form (it
#     refuses to clobber unseen remote work) and stays allowed: `-` does not end a word.
if grep -qEi "${git_push}([[:space:]]+[^|;&]*)?[[:space:]](--force(=|${word_end})|-[a-z46]*f[a-z46]*${word_end})" <<<"$code"; then
    deny "Hard rule: never bare --force push. If the branch is published, merge origin/main or add a commit, then push normally. Use --force-with-lease only after the user confirms."
fi

# 1b. a leading `+` on the refspec force-updates the remote ref with no flag present
#     at all, so the flag check above never sees it.
if grep -qE "${git_push}[^|;&]*[[:space:]]\+[^[:space:]]" <<<"$code"; then
    deny "Hard rule: never force-push. A '+refspec' (e.g. 'git push origin +main') force-updates the remote ref just like --force. Push without the '+'. Use --force-with-lease only after the user confirms."
fi

# 1c. push straight to main/master (`origin main`, `HEAD:main`, `refs/heads/main`).
if grep -qE "${git_push}[^|;&]*[[:space:]]([^[:space:]]*:)?(refs/heads/)?(main|master)${word_end}" <<<"$code"; then
    deny "Hard rule: never commit or push directly to main. Push a branch and open a PR."
fi

# 1d. commit, or a push of the current branch, in a checkout that is on main/master. Such a
#     push names no branch: only flags, a remote and HEAD or @ may follow. That checkout is the
#     session's cwd, unless the command plainly names another: it starts with `cd <dir>`,
#     or says `git -C <dir>`. After any other directory change, or a branch switch, the
#     cwd decides. Keep it that way: on an unclear command, a session on main stays denied.
flags='([[:space:]]+-[^[:space:]|;&<>]+)*'
remote='([[:space:]]+[^-[:space:]|;&<>][^[:space:]|;&<>]*)?'
push_end="[[:space:]]*(\$|[|;&)\"'\`]|[0-9]*[<>])"
commit_or_push="${git_cmd}(commit${word_end}|push${flags}${remote}${flags}([[:space:]]+(HEAD|@))?${flags}${push_end})"
moves_branch="${git_cmd}(checkout|switch|init|clone|branch[[:space:]]+(-[mM]|--move))|gh[[:space:]]+pr[[:space:]]+(checkout|merge)|--git-dir|--work-tree|GIT_DIR|GIT_WORK_TREE"
other_cd='(^|[^A-Za-z0-9_./-])(cd|pushd|popd)([[:space:]]|$)'
background='(^|[^&>|<])&([^&>]|$)'
word="(\"[^\"]*\"|'[^']*'|[^[:space:]\"';&|()]+)"

# Set $on_main to the branch of checkout $1; succeed if it is main/master.
is_on_main() {
    on_main=$(git -C "$1" symbolic-ref --short -q HEAD 2>/dev/null || true)
    [[ "$on_main" == main || "$on_main" == master ]]
}

# Print the directory word $1 names, seen from $2; fail if it doesn't exist. A $VAR counts
# only if $lead sets it to a plain word and $scope names it nowhere else (a loop, a reset).
resolve_dir() {
    local dir=${1//[\"\']/} name rest assign _
    dir=${dir//$gap/ }
    for _ in 1 2 3; do  # a variable may be built from another
        [[ "$dir" =~ ^\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?(/.*)?$ ]] || break
        name=${BASH_REMATCH[1]} rest=${BASH_REMATCH[2]:-}
        [[ $(grep -oE "(^|[^A-Za-z0-9_\${])$name([^A-Za-z0-9_]|\$)" <<<"$scope" | wc -l) -eq 1 ]] || return 1
        assign="[;&[:space:]]$name=${word}[[:blank:]]*[;&$nl]"
        [[ "$nl$lead" =~ $assign ]] || return 1
        dir=${BASH_REMATCH[1]//[\"\']/}$rest
        dir=${dir//$gap/ }
    done
    [[ "$dir" == \~ || "$dir" == \~/* ]] && dir="$HOME${dir:1}"
    [[ "$dir" == /* ]] || dir="$2/$dir"
    [[ -d "$dir" ]] && printf '%s' "$dir"
}

# Succeed, with $on_main set, if a commit or push that $2 lists runs on main/master.
# $1: the session's cwd · $2: what $commit_or_push matched, one per line.
commits_on_main() {
    local cwd=$1 base=$1 last=${2##*"$nl"} rest match target
    # What may come before the first cd: comments, `set …` and plain assignments.
    local setup="^[[:space:]]*(#[^$nl]*$nl|(set[[:blank:]][^;&|$nl]*|(export[[:blank:]]+)?[A-Za-z_][A-Za-z0-9_]*=${word}[[:blank:]]*)(;|&&|$nl))"
    local first_cd="^[[:space:]]*cd[[:blank:]]+${word}[[:blank:]]*(&&|\\|\\||;|$nl)"
    local dir_flag='[[:space:]]-C[[:space:]]+([^[:space:]]+)(.*)$'
    scope="${code%"$last"*}$last"  # what follows the last commit can't move it
    if grep -qE "$moves_branch" <<<"$scope$nl$(grep "^$gap" <<<"$code")"; then
        is_on_main "$cwd"
        return
    fi
    rest=$scope
    while [[ "$rest" =~ $setup ]]; do rest=${rest:${#BASH_REMATCH[0]}}; done
    lead=${scope:0:${#scope}-${#rest}}
    if [[ "$rest" =~ $first_cd ]]; then
        rest=${rest:${#BASH_REMATCH[0]}}
        base=$(resolve_dir "${BASH_REMATCH[1]}" "$cwd") || base=$cwd
        # Not the last `&`: that is the end of the push, often half of an `&&`.
        if grep -qE "$background" <<<"${rest%&}"; then base=$cwd; fi
    fi
    if grep -qE "$other_cd" <<<"$rest"; then base=$cwd; fi
    while IFS= read -r match; do
        target=$base
        while [[ "$match" =~ $dir_flag ]]; do
            match=${BASH_REMATCH[2]}
            target=$(resolve_dir "${BASH_REMATCH[1]}" "$target") || { target=$cwd; break; }
        done
        is_on_main "$target" && return 0
    done < <(sort -u <<<"$2")
    return 1
}

# A dry run or --help moves no branch, nor does `--tags` unless the push also names HEAD.
moves_nothing="/push.*[[:space:]](--dry-run|-n|--help)${word_end}/d; /[[:space:]](HEAD|@)${word_end}/!{/push.*[[:space:]]--tags${word_end}/d;}"
if commits=$(grep -oE "$commit_or_push" <<<"$code") \
    && commits=$(sed -E "$moves_nothing" <<<"$commits") && [ -n "$commits" ]; then
    cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null || echo "")
    if commits_on_main "${cwd:-.}" "$commits"; then
        deny "Hard rule: never commit or push directly to $on_main. Create a branch in a command of its own (git switch -c <name>), then commit or push in the next one and open a PR."
    fi
fi

# 2. bypass commit/push verification (--no-verify, or commit -n)
if grep -qE "(commit|push)[^|;&]*[$separators]--no-verify|${git_cmd}commit[^|;&]*[[:space:]]-[aeiopqsvz]*n" <<<"$code"; then
    deny "Hard rule: never bypass the gate with --no-verify / -n. Fix the failing lint/typecheck/test instead."
fi

# 3. amend chained with push (bare amend of unpushed WIP stays allowed)
if grep -qE "commit[^|;&]*[$separators]--amend" <<<"$code" && grep -qE "[[:space:]]push${word_end}" <<<"$code"; then
    deny "Hard rule: never amend a published commit. This command amends and pushes — add a new commit on top instead."
fi

# 4. pkill / killall of user processes, whatever runs them (sudo, xargs, ssh, …). A command
#    that only searches or prints text may name them.
if grep -qE "(^$gap?|[$separators/])(pkill|killall)${word_end}" <<<"$(sed -E "s/$reads_text//g" <<<"$code")"; then
    deny "Hard rule: never pkill/killall user processes. Use a scoped 'kill %1' on a job you started."
fi

# 5. admin merge bypasses branch protection
if grep -qE "gh[[:space:]]+pr[[:space:]]+merge[^|;&]*[$separators]--admin" <<<"$code"; then
    deny "Hard rule: never merge red. 'gh pr merge --admin' bypasses branch protection — fix the failing checks instead."
fi

exit 0
