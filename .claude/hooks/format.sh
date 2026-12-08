#!/bin/bash
# PostToolUse hook: run Prettier on the file Claude just edited or wrote.
# Claude Code passes the tool call as JSON on stdin; the path is .tool_input.file_path.
# Only frontend files under client/ are formatted, using the client's pinned Prettier.

FILE=$(jq -r '.tool_input.file_path // empty' 2>/dev/null)
CLIENT_DIR="${CLAUDE_PROJECT_DIR:-$(pwd)}/client"

case "$FILE" in
  "$CLIENT_DIR"/*.vue|"$CLIENT_DIR"/*.js|"$CLIENT_DIR"/*.css|"$CLIENT_DIR"/*.json) ;;
  *) exit 0 ;;
esac

[ -f "$FILE" ] || exit 0
cd "$CLIENT_DIR" && npx --no-install prettier --write --log-level warn "$FILE" >/dev/null 2>&1

# Formatting problems should never block Claude's edit.
exit 0
