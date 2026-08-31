# Sentinel CLI Reference

Live sources when anything looks stale: `sentinel --help`, `sentinel <command> --help`,
https://sentinel-agent.nousresearch.com/docs/reference/cli-commands

### Global Flags

```
sentinel [flags] [command]        (no subcommand = interactive chat)

  --version, -V             Show version
  -z, --oneshot PROMPT      One-shot: print ONLY the final response (for scripts/pipes)
  -m MODEL  --provider P    Model/provider override for this invocation
  -t, --toolsets LIST       Comma-separated toolsets for this invocation
  --resume, -r SESSION      Resume session by ID or title
  --continue, -c [NAME]     Resume by name, or most recent session
  --worktree, -w            Isolated git worktree mode (parallel agents)
  --skills, -s SKILL        Preload skills (comma-separate or repeat)
  --profile, -p NAME        Use a named profile
  --yolo                    Skip dangerous command approval
  --tui / --cli             Force the Ink TUI / classic REPL
  --ignore-rules            Skip AGENTS.md/SOUL.md/memory/skill injection
  --safe-mode               Disable ALL customizations (troubleshooting)
  --pass-session-id         Include session ID in system prompt
```

### Chat

```
sentinel chat [flags]
  -q, --query TEXT          Single query, non-interactive
  --image PATH              Attach a local image to a single query
  -Q, --quiet               Suppress banner, spinner, tool previews
  --checkpoints             Enable filesystem checkpoints (/rollback)
  --max-turns N             Cap tool-calling iterations
  --source TAG              Session source tag (default: cli)
```
(plus the global flags above)

### Configuration

```
sentinel setup [section]      Wizard (model|tts|terminal|gateway|tools|agent)
sentinel model                Interactive model/provider picker
sentinel fallback [add|remove|list]  Fallback provider chain
sentinel config [show|edit|get|set|unset|path|env-path|check|migrate]
sentinel login / logout       OAuth sign-in / clear stored auth
sentinel doctor [--fix]       Check dependencies and config
sentinel status [--all]       Component status
```

### Tools & Skills

```
sentinel tools [list|enable NAME|disable NAME]   Per-platform toolsets (curses UI with no args)

sentinel skills list|browse|search QUERY|inspect ID
sentinel skills install ID    Hub identifier OR a direct https://…/SKILL.md URL
sentinel skills config        Enable/disable skills per platform
sentinel skills check|update|uninstall|publish PATH
sentinel skills tap add REPO  Add a GitHub repo as a skill source
sentinel bundles              Skill bundles (one /<name> alias loads several skills)
```

### MCP Servers

```
sentinel mcp add NAME (--url or --command) | remove | list | test NAME
sentinel mcp catalog | install NAME     Curated catalog install
sentinel mcp configure NAME             Toggle tool selection
sentinel mcp serve                      Run Sentinel as an MCP server
```
Details (transport, tool discovery, catalog): `references/native-mcp.md`.

### Gateway (Messaging Platforms)

```
sentinel gateway run|install|start|stop|restart|status|setup
```

20+ platforms: Telegram, Discord, Slack, WhatsApp (Baileys + Business Cloud API), iMessage (Photon — `sentinel photon setup`), Signal, Email, SMS, Matrix, Mattermost, Teams, LINE, SimpleX, ntfy, Google Chat, Home Assistant, DingTalk, Feishu, WeCom, Weixin, API Server, Webhooks. Open WebUI connects via the API Server adapter. Most adapters ship under `plugins/platforms/`.
Docs: https://sentinel-agent.nousresearch.com/docs/user-guide/messaging/

### Sessions

```
sentinel sessions list|browse|rename ID TITLE|delete ID|export OUT|prune|stats
```

### Cron / Webhooks

```
sentinel cron list|create SCHED|edit ID|pause|resume|run ID|remove|status
    Schedules: '30m', 'every 2h', '0 9 * * *', ISO timestamp
sentinel webhook subscribe NAME|list|remove NAME|test NAME
```
Webhook payloads/routes: `references/webhooks.md`.

### Profiles

```
sentinel profile list|create NAME (--clone|--clone-all|--clone-from)|use|show|delete
sentinel profile rename A B | alias NAME | export NAME | import FILE
```

### Credentials & Pools

```
sentinel auth                 Interactive credential manager
sentinel auth add [PROVIDER]  Add OAuth or API-key credential (nous, openai-codex, qwen-oauth, …)
sentinel auth list|remove P IDX|reset PROVIDER|status
```
Multiple credentials per provider form a pool that rotates automatically and skips exhausted keys.

### Other

```
sentinel desktop / gui        Native desktop app
sentinel dashboard            Web admin panel + embedded chat (--stop / --status)
sentinel proxy                OpenAI-compatible local proxy backed by an OAuth provider
sentinel portal               Quick setup / sign in via Nous Portal
sentinel kanban <verb>        Multi-agent work-queue board
sentinel project              Named multi-folder workspaces
sentinel skin list|use|set    Switch/tweak skins (see references/themes.md)
sentinel pets <verb>          Pet mascots (see references/petdex.md)
sentinel memory setup|status|off|reset   Memory provider
sentinel secrets bitwarden|onepassword   External secret stores
sentinel moa                  Mixture-of-Agents slots
sentinel hooks / security / backup / import / checkpoints / console
sentinel logs [-f] [errors]   View agent/error logs
sentinel send                 One-off message through a gateway platform
sentinel pairing / plugins / insights / journey / computer-use
sentinel acp                  ACP server (IDE integration)
sentinel completion bash|zsh|fish
sentinel update / uninstall / claw migrate
```

Plugin- and provider-supplied subcommands (e.g. `sentinel photon setup`) only appear once their plugin is installed/active.

### Where to Find Things

| Looking for... | Location |
|---|---|
| Config options | `sentinel config edit` · [Configuration docs](https://sentinel-agent.nousresearch.com/docs/user-guide/configuration) |
| Tools / toolsets | `sentinel tools list` · [Tools reference](https://sentinel-agent.nousresearch.com/docs/reference/tools-reference) |
| Skills catalog | `sentinel skills browse` · [Skills catalog](https://sentinel-agent.nousresearch.com/docs/reference/skills-catalog) |
| Provider setup | `sentinel model` · [Providers guide](https://sentinel-agent.nousresearch.com/docs/integrations/providers) |
| Env variables | `sentinel config env-path` · [Env vars reference](https://sentinel-agent.nousresearch.com/docs/reference/environment-variables) |
| Gateway logs | `~/.sentinel/logs/gateway.log` (or `sentinel logs`) |
| Sessions | `sentinel sessions browse` (reads state.db) |
