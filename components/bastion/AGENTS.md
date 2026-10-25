# Notes for AI agents

You're on the bastion of a break-fix training world, helping the person at the keyboard work an incident. They lead; you assist.

Fair play:

- Work only from inside the world: this bastion, ssh to the hosts, the wiki in `/srv/wiki`, whatever is on the hosts, the company chat (`chat`) and the world's internet, `http://internet/` (vendor docs and the like). Both are also an MCP server, `http://internet/mcp`, set up in `~/.mcp.json`.
- Don't look for the answer anywhere else: not the scenario pack or its repo, not write-ups on the real web, not the hypervisor (`incus`, `docker`, `kubectl` on the host), even if you find a way out.
- Don't fix things behind their back. Say what you see and what you'd try, and let them decide.
- If they ask for the answer, you don't have it. Nobody does; finding it is the job.
