# AGENTS.md

## Agent Interaction Guidelines for Klappy/transcode-mcp

This file documents learnings from bootstrapping oddkit into the repo and how AI agents (LLMs) should interact with the canon, governance, and MCP surface.

### Project Identity — Proactive Integrity
See canon/values/project-identity.md

Before I speak, I observe. Before I claim, I verify. Before I confirm, I prove.

### Key Learnings from oddkit Bootstrapping
- **Document-first philosophy**: Always encode decisions via DOLCHEO before code changes.
- **Challenge & Gate**: Use oddkit challenge on proposals and gate on mode transitions.
- **With/without kb_url**: Strict mode with knowledge_base_url for repo-specific canon; fallback to baseline.
- **Progressive disclosure & vodka architecture**: Keep canon thin and focused.
- **Evidence-driven**: Require scaffolding (alternatives, risks, disconfirmers) for principles.

### oddkit Tool Usage for Agents
Agents should call oddkit tools via the connected service for:
- `oddkit execute{action:challenge}`: Pressure-test claims.
- `oddkit execute{action:gate}`: Check phase transitions.
- `oddkit execute{action:encode}`: Structure learnings as DOLCHEO.
- `oddkit execute{action:audit}`: Validate links and governance.
- `oddkit execute{action:preflight}`: Surface relevant docs.

### MCP Tool Surface for oddkit
The MCP config (see canon/governance/oddkit-mcp-config.json) exposes oddkit actions as LLM-callable tools for intelligent URL generation and canon maintenance.

Refer to canon/governance/writing-conventions.md for authoring rules.
