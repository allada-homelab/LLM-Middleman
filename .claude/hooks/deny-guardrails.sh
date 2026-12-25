#!/usr/bin/env bash
# PreToolUse(Bash) hook — deterministic deny for the project's hard rules.
#
# Turns prose ("never force-push, never bypass the gate, never amend a published
# commit, never kill user processes, never admin-merge") into a few fast greps.
# Denies via permissionDecision:"deny". Fails OPEN: if jq is missing or input is
# unreadable, it allows the command rather than blocking work.
#
# A bare `git commit --amend` of unpushed WIP stays allowed — only amend chained
# with push is blocked.

set -euo pipefail

command -v jq >/dev/null 2>&1 || exit 0

input=$(cat 2>/dev/null || echo "")
[ -z "$input" ] && exit 0

cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null || echo "")
[ -z "$cmd" ] && exit 0

deny() {
    jq -nc --arg r "$1" \
        '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
    exit 0
}

# `git … <subcommand>`, allowing git's own global options in between — `git -C <dir> push`
# is routine here because the project ships a worktree workflow.
git_cmd='git([[:space:]]+-[^[:space:]]+([[:space:]]+[^-][^[:space:]]*)?)*[[:space:]]+'
git_push="${git_cmd}push"

# 1a. bare force push (--force / -f). --force-with-lease is the sanctioned form (it
#     refuses to clobber unseen remote work) and stays allowed — the `[=[:space:]]|$`
#     guard is what lets it through.
if grep -qEi "${git_push}([[:space:]]+[^|;&]*)?[[:space:]](--force([=[:space:]]|\$)|-f([[:space:]]|\$))" <<<"$cmd"; then
    deny "Hard rule: never bare --force push. Use --force-with-lease, or rebase onto origin/main and push normally; if the branch is published, add a new commit instead."
fi

# 1b. a leading `+` on the refspec force-updates the remote ref with no flag present
#     at all, so the flag check above never sees it.
if grep -qE "${git_push}[^|;&]*[[:space:]]\+[^[:space:]]" <<<"$cmd"; then
    deny "Hard rule: never force-push. A '+refspec' (e.g. 'git push origin +main') force-updates the remote ref just like --force. Push without the '+', or use --force-with-lease if you must overwrite."
fi

# 1c. push straight to main/master (`origin main`, `HEAD:main`, `refs/heads/main`).
if grep -qE "${git_push}[^|;&]*[[:space:]]([^[:space:]]*:)?(refs/heads/)?(main|master)([[:space:]]|$)" <<<"$cmd"; then
    deny "Hard rule: never commit or push directly to main. Push a branch and open a PR."
fi

# 1d. commit, or a bare push, in a checkout that is on main/master. That checkout is the
#     session's cwd, unless the command plainly names another: it starts with `cd <dir>`,
#     or says `git -C <dir>`. After any other directory change, or a branch switch, the
#     cwd decides. Keep it that way: on an unclear command, a session on main stays denied.
commit_or_push="${git_cmd}(commit([[:space:]]|\$)|push[[:space:]]*(\$|[|;&]))"
moves_branch="${git_cmd}(checkout|switch|init|clone|branch[[:space:]]+(-[mM]|--move))|gh[[:space:]]+pr[[:space:]]+(checkout|merge)|--git-dir|--work-tree|GIT_DIR|GIT_WORK_TREE"
other_cd='(^|[^A-Za-z0-9_./-])(cd|pushd|popd)([[:space:]]|$)'
background='(^|[^&>|<])&([^&>]|$)'
word="(\"[^\"]*\"|'[^']*'|[^[:space:]\"';&|()]+)"
nl=$'\n'

# Set $on_main to the branch of checkout $1; succeed if it is main/master.
is_on_main() {
    on_main=$(git -C "$1" symbolic-ref --short -q HEAD 2>/dev/null || true)
    [[ "$on_main" == main || "$on_main" == master ]]
}

# Print the directory word $1 names, seen from $2; fail if it doesn't exist. A $VAR counts
# only if $lead sets it to a plain word and $scope names it nowhere else (a loop, a reset).
resolve_dir() {
    local dir=${1//[\"\']/} name rest assign _
    for _ in 1 2 3; do  # a variable may be built from another
        [[ "$dir" =~ ^\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?(/.*)?$ ]] || break
        name=${BASH_REMATCH[1]} rest=${BASH_REMATCH[2]:-}
        [[ $(grep -oE "(^|[^A-Za-z0-9_\${])$name([^A-Za-z0-9_]|\$)" <<<"$scope" | wc -l) -eq 1 ]] || return 1
        assign="[;&[:space:]]$name=${word}[[:blank:]]*[;&$nl]"
        [[ "$nl$lead" =~ $assign ]] || return 1
        dir="${BASH_REMATCH[1]//[\"\']/}$rest"
    done
    [[ "$dir" == \~ || "$dir" == \~/* ]] && dir="$HOME${dir:1}"
    [[ "$dir" == /* ]] || dir="$2/$dir"
    [[ -d "$dir" ]] && printf '%s' "$dir"
}

# Succeed, with $on_main set, if a commit or bare push in $cmd runs on main/master.
# $1: the session's cwd · $2: what $commit_or_push matched, one per line.
commits_on_main() {
    local cwd=$1 base=$1 last=${2##*"$nl"} rest match target
    # What may come before the first cd: comments, `set …` and plain assignments.
    local setup="^[[:space:]]*(#[^$nl]*$nl|(set[[:blank:]][^;&|$nl]*|(export[[:blank:]]+)?[A-Za-z_][A-Za-z0-9_]*=${word}[[:blank:]]*)(;|&&|$nl))"
    local first_cd="^[[:space:]]*cd[[:blank:]]+${word}[[:blank:]]*(&&|\\|\\||;|$nl)"
    local dir_flag='[[:space:]]-C[[:space:]]+([^[:space:]]+)(.*)$'
    scope="${cmd%"$last"*}$last"  # what follows the last commit can't move it
    if grep -qE "$moves_branch" <<<"$scope"; then
        is_on_main "$cwd"
        return
    fi
    rest=$scope
    while [[ "$rest" =~ $setup ]]; do rest=${rest:${#BASH_REMATCH[0]}}; done
    lead=${scope:0:${#scope}-${#rest}}
    if [[ "$rest" =~ $first_cd ]]; then
        rest=${rest:${#BASH_REMATCH[0]}}
        base=$(resolve_dir "${BASH_REMATCH[1]}" "$cwd") || base=$cwd
        if grep -qE "$background" <<<"$rest"; then base=$cwd; fi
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

if commits=$(grep -oE "$commit_or_push" <<<"$cmd"); then
    cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null || echo "")
    if commits_on_main "${cwd:-.}" "$commits"; then
        deny "Hard rule: never commit directly to $on_main. Create a branch first (git switch -c <name>), then commit and open a PR."
    fi
fi

# 2. bypass commit/push verification (--no-verify, or commit -n)
if grep -qE '(commit|push)[^|;&]*--no-verify' <<<"$cmd" \
    || grep -qE 'commit[^|;&]*[[:space:]]-n([[:space:]]|$)' <<<"$cmd"; then
    deny "Hard rule: never bypass the gate with --no-verify / -n. Fix the failing lint/typecheck/test instead."
fi

# 3. amend chained with push (bare amend of unpushed WIP stays allowed)
if grep -qE 'commit[^|;&]*--amend' <<<"$cmd" && grep -qE 'push' <<<"$cmd"; then
    deny "Hard rule: never amend a published commit. This command amends and pushes — add a new commit on top instead."
fi

# 4. pkill / killall of user processes
if grep -qE '\b(pkill|killall)\b' <<<"$cmd"; then
    deny "Hard rule: never pkill/killall user processes. Use a scoped 'kill %1' on a job you started."
fi

# 5. admin merge bypasses branch protection
if grep -qE 'gh[[:space:]]+pr[[:space:]]+merge[^|;&]*--admin' <<<"$cmd"; then
    deny "Hard rule: never merge red. 'gh pr merge --admin' bypasses branch protection — fix the failing checks instead."
fi

exit 0
