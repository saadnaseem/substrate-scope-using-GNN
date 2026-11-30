# sdd/ — spec-driven development artifacts for `biolog_pubs/`

**Scope: this folder only.** The GNN root has its own separate constitution at `../../sdd/`,
governing the `substrate-gnn` model project. That constitution explicitly excludes literature
mining from its deliverables; this tree governs that excluded work. See `product/decisions.md`
ADR-001. Neither tree amends the other.

- `product/` — the constitution: mission (why), tech-stack (how), roadmap (when), decisions (ADR log).
- `specs/NNN-slug/` — one directory per feature: requirements (what), plan (how/order), validation (done?).
- `standards/` — optional extracted conventions shared across features.

Run the status script **from `biolog_pubs/`**, not from the GNN root — it resolves to the nearest
`sdd/` directory and would otherwise report on the root project:

```bash
bash ~/.claude/skills/SDD-agent/scripts/sdd-status.sh
```

These documents are the source of truth. Code is a build artifact of them.
Change the document first, then the code. Managed with the `/SDD-agent` skill.

Because this folder is **not** a git repository, `product/decisions.md` is append-only and is the
durable record of every semantic change. No generated file in `out/` is ever hand-edited.
