# Graph Report - Twitter-Threads-automation  (2026-11-22)

## Corpus Check
- Corpus is ~17,726 words - fits in a single context window. You may not need a graph.

## Summary
- 362 nodes · 592 edges · 14 communities (13 shown, 1 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 43 edges (avg confidence: 0.88)
- Token cost: 0 input · 101,367 output

## Community Hubs (Navigation)
- Shared Helpers And Imports
- Post Generator And Lint
- System Rules And Weekly Routine
- Generate Workflow Config
- Niche Research And Hooks
- Metrics Workflow Config
- X Connect Workflow
- Post Workflow Config
- Opinions And Reply Kit
- Key Check Workflow
- Mikey Story And CTAs
- Account Setup Scripts
- Workflow Step Secrets
- Save Changes Script

## God Nodes (most connected - your core abstractions)
1. `main()` - 21 edges
2. `CLAUDE.md (notes for Claude)` - 16 edges
3. `Niche research` - 16 edges
4. `main()` - 15 edges
5. `Brand: story bank + voice` - 14 edges
6. `post_text()` - 13 edges
7. `Playbook: what works on X and Threads` - 13 edges
8. `Generate posts prompt` - 11 edges
9. `Post generation pipeline` - 11 edges
10. `Story spine timeline` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Front lever easier for light, short body` --semantically_similar_to--> `Light body and short levers, not talent`  [INFERRED] [semantically similar]
  inputs/used/2026-11-10-lets-come-clean-front-lever.txt → brand/brand.md
- `Writing rules (anti AI sound)` --semantically_similar_to--> `AI-tell check with one rewrite pass`  [INFERRED] [semantically similar]
  prompts/generate.md → CLAUDE.md
- `Length rules and mix` --semantically_similar_to--> `X thread splitting for >280 chars`  [INFERRED] [semantically similar]
  prompts/generate.md → CLAUDE.md
- `How he talks (voice)` --semantically_similar_to--> `Writing rules (anti AI sound)`  [INFERRED] [semantically similar]
  brand/brand.md → prompts/generate.md
- `Truth rules` --semantically_similar_to--> `Never mention client numbers`  [INFERRED] [semantically similar]
  prompts/generate.md → brand/brand.md

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Post generation flow: inputs -> Claude -> lint -> queue** — prompts_generate_prompt_inputs, claude_generation_pipeline, claude_ai_tell_check, claude_duplicate_guard_story_cooldown, claude_queue_json, brand_brand, brand_niche_research, brand_questions [EXTRACTED 1.00]
- **Injury and comeback story arc** — brand_brand_overtraining, brand_brand_injury_dec_2024, brand_brand_dark_year, brand_brand_comeback_2026, brand_brand_current_level, brand_brand_lessons [EXTRACTED 1.00]
- **FRONT keyword funnel: lead magnet, offer, DM handling** — brand_brand_free_80_second_video, brand_brand_direct_offer_dm_front, prompts_generate_cta_posts, docs_growth_plan_dm_front_handling, brand_playbook_cta_policy [INFERRED 0.85]

## Communities (14 total, 1 thin omitted)

### Community 0 - "Shared Helpers And Imports"
Cohesion: 0.10
Nodes (22): is_dry_run(), load_queue(), load_settings(), load_state(), now_in(), post_text(), save_queue(), save_state() (+14 more)

### Community 1 - "Post Generator And Lint"
Cohesion: 0.09
Nodes (26): capitalize(), strip_comments(), text_problems(), build_prompt(), call_claude(), engagement(), format_report(), length_bucket() (+18 more)

### Community 2 - "System Rules And Weekly Routine"
Cohesion: 0.08
Nodes (17): Real audience questions, Verbatim audience questions, CLAUDE.md (notes for Claude), auto_approve, Generate posts GitHub workflow, processed_drive_files.json ledger, queue/queue.json, Weekly research (fallback) (+9 more)

### Community 3 - "Generate Workflow Config"
Cohesion: 0.06
Nodes (32): concurrency, cancel-in-progress, group, default, description, type, ANTHROPIC_API_KEY, DRY_RUN (+24 more)

### Community 4 - "Niche Research And Hooks"
Cohesion: 0.08
Nodes (21): Niche research, Anton (calisthenics coach), Dan Go, Front lever pain points, Hook templates, Marcos Ruiz, Plea / vulnerability hook (please hear me out), Post structures (+13 more)

### Community 5 - "Metrics Workflow Config"
Cohesion: 0.07
Nodes (27): concurrency, cancel-in-progress, group, THREADS_ACCESS_TOKEN, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET, X_API_KEY, X_API_SECRET (+19 more)

### Community 6 - "X Connect Workflow"
Cohesion: 0.08
Nodes (25): runs-on, steps, GH_PAT, PIN, X_API_KEY, X_API_SECRET, X_REQUEST_TOKEN, X_REQUEST_TOKEN_SECRET (+17 more)

### Community 7 - "Post Workflow Config"
Cohesion: 0.09
Nodes (22): concurrency, cancel-in-progress, group, default, description, type, dry_run, post_now (+14 more)

### Community 8 - "Opinions And Reply Kit"
Cohesion: 0.11
Nodes (8): Mindset pain points, Reply kit, Accounts to watch, Real facts to use, Reply templates R1-R5, Growth plan, One-time profile setup (bio, pinned post), Weekly numbers review

### Community 9 - "Key Check Workflow"
Cohesion: 0.10
Nodes (19): runs-on, steps, THREADS_ACCESS_TOKEN, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET, X_API_KEY, X_API_SECRET, jobs (+11 more)

### Community 10 - "Mikey Story And CTAs"
Cohesion: 0.19
Nodes (15): Brand: story bank + voice, Short and skinny bullied kid, Comeback 2026, Current level: wide touch holds, chasing SAT, The dark year, Direct offer: DM me FRONT, Free 80-second video lead magnet, Full front lever after ~1 month (2024) (+7 more)

### Community 11 - "Account Setup Scripts"
Cohesion: 0.22
Nodes (8): consumer(), finish(), save_secret(), start(), connect(), refresh(), save_secret(), username()

### Community 12 - "Workflow Step Secrets"
Cohesion: 0.13
Nodes (15): DRY_RUN, THREADS_ACCESS_TOKEN, X_ACCESS_TOKEN, X_ACCESS_TOKEN_SECRET, X_API_KEY, X_API_SECRET, steps, env (+7 more)

## Knowledge Gaps
- **13 isolated node(s):** `auto_approve`, `Started calisthenics 2023 at 15`, `Target audience: stuck calisthenics athletes`, `Pull-up strength doesn't transfer`, `Topic bank` (+8 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 147 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **1 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Post generation pipeline` connect `System Rules And Weekly Routine` to `Post Generator And Lint`, `Mikey Story And CTAs`, `Niche Research And Hooks`?**
  _High betweenness centrality (0.125) - this node is a cross-community bridge._
- **What connects `auto_approve`, `Started calisthenics 2023 at 15`, `Target audience: stuck calisthenics athletes` to the rest of the system?**
  _13 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Shared Helpers And Imports` be split into smaller, more focused modules?**
  _Cohesion score 0.10338164251207729 - nodes in this community are weakly interconnected._
- **Why does `Brand: story bank + voice` connect `Mikey Story And CTAs` to `Opinions And Reply Kit`, `System Rules And Weekly Routine`, `Niche Research And Hooks`?**
  _High betweenness centrality (0.066) - this node is a cross-community bridge._
- **Should `Post Generator And Lint` be split into smaller, more focused modules?**
  _Cohesion score 0.08585858585858586 - nodes in this community are weakly interconnected._
- **Why does `CLAUDE.md (notes for Claude)` connect `System Rules And Weekly Routine` to `Shared Helpers And Imports`?**
  _High betweenness centrality (0.051) - this node is a cross-community bridge._
- **Should `System Rules And Weekly Routine` be split into smaller, more focused modules?**
  _Cohesion score 0.08095238095238096 - nodes in this community are weakly interconnected._