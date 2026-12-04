#!/usr/bin/env bash
# Start the Chrome DevTools MCP server.
# In a Claude Code cloud container, use the preinstalled Chromium in headless mode;
# elsewhere, let chrome-devtools-mcp find the locally installed Chrome.
set -euo pipefail
args=()
if [ -x /opt/pw-browsers/chromium ]; then
  args+=(--executablePath /opt/pw-browsers/chromium --headless --isolated
         --chromeArg=--no-sandbox --chromeArg=--disable-dev-shm-usage)
  [ -n "${HTTPS_PROXY:-}" ] && args+=(--proxyServer "$HTTPS_PROXY")
fi
exec npx -y chrome-devtools-mcp@latest "${args[@]}" "$@"
