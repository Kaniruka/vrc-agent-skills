# Direct Scripted VRCSeeker Client Configured via `.env`

Instead of assuming every agent host (Antigravity, Claude Code, Codex, etc.) has the remote VRCSeeker / BOOTH Lens MCP manually registered in host settings, the skill ships a Python script client that connects directly to the VRCSeeker MCP endpoint using credentials loaded from a local `.env` file (`VRCSEEKER_API_KEY`, alongside `BOOTH_COOKIE`), with graceful degradation to local BOOTH search when no key is configured.

## Considered Options

- **Host-managed MCP configuration only**: Rejected because each agent runtime configures remote Streamable HTTP MCP + Bearer headers differently, creating high setup friction and breaking cross-host portability.

## Consequences

- The skill distributes a `.env.example` template and ignores `.env` from version control to prevent credential leaks.
- Hosts without built-in image generation still remain functional by degrading **Anchored Dressing** to a script-generated visual Lookboard PNG plus ready-to-use external try-on prompt packs.
