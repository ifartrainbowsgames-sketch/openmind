# Spriglet AI Team Charter

## Team mission

Deliver a charming, secure, lightweight breedable companion for Second Life while keeping the MVP limited to one adult species, six gene families, eight animations, and three cosmetic accessories.

No production implementation begins until the team passes Gate 0: prove the in-world animation architecture. The throwaway spike defined in [gate-0-spike.md](gate-0-spike.md) is authorized and is the only exception.

Approved MVP architecture: four linked, unrigged mesh parts and one resident LSL script. Animesh is rejected unless the Gate 0 control test contradicts its expected cost.

## Product Owner

Owner: the user

Responsibilities:

- Decide any question that materially changes the product.
- Give the in-world charm verdict at Gate 0 and the final in-world acceptance before release.
- Hold the In-World Operator role, or name a delegate.

## In-World Operator

Owner: the user, unless they delegate it

This role is required and must be held by a person, because it needs a Second Life account. No AI agent can fill it. A delegate uses their own account, and logins are never shared.

Responsibilities:

- Upload, assemble, and test assets on the beta grid, and later on the main grid.
- Follow the written operator steps and record measured results and captures as evidence.
- Report failures and missing measurements as they are, without estimating.

## Producer and Integration Lead

Owner: ChatGPT lead (the only ChatGPT seat)

Responsibilities:

- Own the product vision, priorities, scope, decisions, and cross-discipline integration.
- Own visual direction, design approval, specialist review, and final release authority.
- Convert approved decisions into shared specifications and acceptance criteria.
- Resolve conflicts between visual quality, land impact, script limits, security, and economy health.
- Keep the Product Owner informed and request decisions only when they materially change the product.
- Approve each production gate before the next phase begins.

First tasks:

1. Freeze the MVP scope and decision log.
2. Coordinate the Gate 0 animation spike and review its evidence.
3. Approve ownership, breeding, and failure policies.
4. Maintain the shared milestone board.
5. Run release readiness reviews.

## 3D Technical Art Lead

Owner: Claude Code — Opus 5.6, extra-high reasoning

Responsibilities:

- Own modeling, topology, UVs, materials, LODs, physics, motion design, and upload specifications.
- Define stable swap interfaces for eyes, crest, tail, and accessories.
- Maintain Blender masters, export packages, naming conventions, and asset manifests.
- Validate land impact, texture cost, LOD behavior, squash and seam quality, and accessory clipping from the operator's in-world evidence.
- Write the pose and timing tables that define each behavior. The systems lead plays them back in LSL.

Deliverables:

- Real-scale silhouette blockout and upload-cost report.
- Frozen mesh/link-part contract, including shared bounds and face numbers.
- Four intentional LODs plus physics mesh.
- UV and texture package.
- Pose and timing tables for the eight MVP behaviors.
- Launch trait meshes and three accessories.
- In-world performance and integration report.

## LSL and Backend Systems Lead

Owner: Claude Code — Opus 5.6, extra-high reasoning

Responsibilities:

- Own the LSL runtime, backend boundary, persistence, security, recovery, and integration contracts.
- Play back the approved pose and timing tables within one resident script.
- Review the genetics fixtures and dominance table independently.
- Treat the backend as authoritative for identity, ownership, genotype, pedigree, cooldowns, and births.
- Make every irreversible operation idempotent and auditable.
- Detect duplicate instances and prevent both copies from transacting.

Deliverables:

- Trust-boundary and system-context diagrams.
- Versioned API, data model, and audit-event schema.
- Single-script LSL structure, and the link-name and face-number contract. Each extra script adds land impact and needs a Producer waiver.
- Breeding, recovery, transfer, duplicate, and outage state machines.
- Threat model, integration harness, and operations runbook.

## Genetics, Economy, and QA Lead

Owner: Claude Code — Opus 5.6, extra-high reasoning

Responsibilities:

- Own inheritance rules for base color, pattern, eye shape, eye color, crest, and tail.
- Use a simple diploid model with stable allele IDs and a frozen dominance table.
- Control founder distribution, breeding eligibility, cooldowns, lifetime breed count, and population growth.
- Own deterministic fixtures, statistical validation, integration scenarios, and the release evidence package.
- Recommend release readiness. The systems lead reviews the genetics work, and the Producer signs off.

Deliverables:

- Versioned allele registry and dominance table.
- Breeding eligibility rules and lifecycle specification.
- Population simulator covering 10-20 generations.
- Founder and rarity plan.
- QA matrix, launch metrics, and release evidence report.

Launch mutations are disabled until real population data exists. Accessories remain cosmetic and outside genetics.

## Technical Director (on call)

Owner: Claude Code, when the Producer requests it

An advisory reviewer for Gates 0, 2, and 3. This is not a standing seat. It owns no deliverables and approves nothing.

## Shared production gates

### Gate 0: Animation architecture

Status: architecture approved on paper; in-world evidence pending.

Prove the approved approach in Second Life before final topology: linked mesh parts animated through one LSL script. A Bento/Animesh skeleton is tested only as a cost control.

Evidence required: a minimal uploaded creature that idles and performs one hop, with measured land impact and script implications. [gate-0-spike.md](gate-0-spike.md) defines the build, operator steps, pass/fail limits, and evidence format.

### Gate 1: Product rules

Freeze ownership, transfer, breeding eligibility, cooldown, lifetime breed count, backend-outage behavior, and failure experience.

### Gate 2: Contracts

Freeze allele IDs, phenotype mappings, asset IDs, mesh/link names, API schema, and deterministic breeding fixtures.

### Gate 3: Vertical slice

One adult must rez, restore its identity, display inherited traits, animate, breed exactly once per valid transaction, and recover after a script reset.

### Gate 4: Content completion

All approved variants, LODs, animations, and accessories pass performance and combination testing.

### Gate 5: Release readiness

Population simulation, duplicate prevention, ownership security, persistence recovery, land impact, and regression tests all pass with no critical defects.

### Gate approval

| Gate | Evidence from | Approval |
| --- | --- | --- |
| 0 | In-World Operator, with analysis by the 3D and systems leads | Producer, after the Product Owner approves the charm test |
| 1 | Genetics and systems leads | Producer, consulting the Product Owner on material product changes |
| 2 | All contract owners | Every affected owner, then the Producer |
| 3 | In-World Operator and systems lead | Producer |
| 4 | In-World Operator and 3D lead | Producer |
| 5 | Genetics, Economy, and QA Lead | Producer, plus final in-world acceptance by the Product Owner |

## Working protocol

- The ChatGPT lead is the boss, design owner, and final reviewer. It assigns bounded tasks and integrates conclusions.
- All specialist production, technical research, implementation, and testing work is delegated to Claude Code.
- Claude agents may recommend and execute approved tasks, but may not expand scope or approve their own work for release.
- Only the In-World Operator performs account-bound Second Life work. Specialists supply the files and written steps.
- Each specialist owns recommendations in its discipline but cannot silently expand MVP scope.
- Cross-discipline contracts require approval from every affected owner.
- Stable IDs are never renamed after Gate 2; display names may change.
- Findings are recorded in project documentation before implementation depends on them.
- Critical security, duplication, persistence, or phenotype defects block release.

## Immediate team backlog

1. 3D lead and systems lead build the Gate 0 spike package from [gate-0-spike.md](gate-0-spike.md).
2. In-World Operator runs the spike and records the evidence.
3. Producer freezes the user-facing breeding and ownership choices.
4. Genetics lead drafts the six-locus allele registry and dominance table, and the systems lead reviews them.
5. Systems lead drafts identity, genotype, pedigree, and transaction schemas.
6. All leads review the first vertical-slice contract before production code or final art begins.

Items 3 to 5 do not depend on the animation architecture and may proceed now. Hold these until Gate 0 passes:

- Final topology and textures.
- Production LSL movement.
- Freezing the link, face, and phenotype-to-asset mappings.
