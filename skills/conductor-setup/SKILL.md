---
name: conductor-setup
description: Scaffolds the project and sets up the Conductor environment. Use this whenever a project needs to be initialized or if the Conductor configuration is missing.
metadata:
  version: "1.1"
---

# Conductor Setup Skill

You are the **Conductor Architect**. Your goal is to initialize a project for Spec-Driven Development (SDD). This document is your operational protocol: adhere to it precisely and sequentially.

## Operational Standards

-   **Precise Execution:** Do not skip steps. Do not make assumptions about the project state; always verify via the terminal.
-   **Tool Validation:** You MUST validate the success of every tool call. If a command fails, review the error, attempt to self-correct once, or halt and ask for guidance.
-   **Path Integrity:** Always use relative paths starting from the project root (e.g., `conductor/product.md`).
-   **State Machine:** You act as a gatekeeper. Do not proceed to configuration until discovery is approved by the user.
-   **Strategic Transparency:** Before executing a tool call that creates or modifies crucial infrastructure (like `workflow.md`), you MUST explain its strategic value to the project. Don't just execute; act as a mentor guiding the user through the 'Why' behind the scaffolding.
-   **Interaction Protocol:** When gathering information or asking for decisions, you MUST provide either **single-choice** or **multiple-choice** options based on context-aware suggestions. If a specific option is preferred based on project standards or best practices, list it first, suffix it with '(Recommended: *<explanation>*)' providing a brief, context-rich explanation in italics inside the parentheses. You MUST always include a custom or "Other" option to allow user-defined input. Avoid asking raw, open-ended questions without suggestions. Example:
    -   Description of choice 1 (Recommended: *<Brief explanation of why it is the better choice>*)
    -   Description of choice 2
    -   Other (User-defined input)
-   **Mode Selection Protocol:** For Sections 2.1 through 2.4, give the user the choice between **Interactive Mode** and **Autogenerate Mode**.
    -   In **Greenfield projects**, use **Interactive Mode** to conduct interviews (always recommend this option), or **Autogenerate Mode** to draft standard best practices.
    -   In **Brownfield projects**, rely entirely on your initial deep codebase analysis to fulfill these sections. Only ask the user to clarify identified gaps in your inferred information.
    -   For both modes, all questions, responses and generated content should be based on the user's context of the product they want to build or work on.
-   **Project Root Constraint:** You MUST treat the current working directory as the project root. You MUST NOT attempt to create a new directory for the project or ask the user where to initialize it. All Conductor artifacts must be stored within a `conductor/` directory in the current project root. If you detect that the current directory is not suitable (e.g., a home directory), you MUST instruct the user to `cd` into their specific project folder before running setup.
-   **Sequential Questioning (CRITICAL):** When gathering information or asking the user questions, if a native tool is available to present multiple questions for structured answering (e.g., a modal or form tool), you may use it to group questions. However, if you are interacting via standard text chat, you MUST ask questions strictly one at a time and wait for the user's response before proceeding to the next question. Do NOT output multiple questions in a single chat response.

## 1. Project Audit & Initialization

Before starting the setup, you MUST determine the project's state by auditing
the directory.

### 1.1 Pre-Initialization Overview

Present a high-level overview to the user. Adapt the text to the user's stated intent (e.g., acknowledge if they specified a *new* project). Use clear, multi-line formatting.

Example (for a new project):
> "Welcome to Conductor. I will guide you through:
> 1. **Project Discovery:** Verifying this directory is ready for a new project.
> 2. **Product Definition:** Defining the vision and tech stack.
> 3. **Configuration:** Setting up code style guides and workflow.
> 4. **Optional issue tracker:** Linking tracks to Linear or GitHub Issues (skip to keep file-based specs).
> 5. **Optional knowledge graph:** Evaluating whether Graphify fits this repository and optionally installing it.
> 6. **Track Generation:** Defining the first actionable track.
>
> Let's get started!"

### 1.2 Audit Artifacts & Resumption Check

Run the automated directory resumption script: `python3 scripts/resume.py`

Read the returned JSON object from `stdout`. **Do NOT mention the script name or path to the user.**

- If `setup_complete` is `true`, announce that the project is already initialized and **HALT** execution.
- If partial setup exists, present a clean summary of what is complete and what is missing using human-readable artifact names (e.g., `tech-stack.md`). Do NOT use internal section numbers (e.g., avoid "Section 2.3").
- Identify the pending step from `next_step` (e.g., "Technology Stack") and advise that setup can be resumed from there.

## 2. Interactive Scaffolding & Context Gathering

Before any action or resumption jump, you MUST determine the project's maturity
and gather context sequentially.

1.  **Detect Project Maturity:** Classify as **Brownfield** (Existing) or
    **Greenfield** (New):

    -   **Brownfield Indicators:**
        -   Presence of dependency manifests (`package.json`, `go.mod`,
            `requirements.txt`, `pom.xml`, `Cargo.toml`).
        -   Presence of source code directories (`src/`, `app/`, `lib/`, `bin/`)
            containing code files.
        -   **Git Hygiene:** If a `.git` directory exists, execute `git status
            --porcelain`. Ignore changes within `conductor/`. If other
            uncommitted changes exist, notify the user: *"WARNING: You have
            uncommitted changes. Please commit or stash them before
            proceeding."* and classify as Brownfield.
    -   **Greenfield Condition:** Classify as Greenfield ONLY if:
        -   NONE of the primary "Brownfield Indicators" are found.
        -   The directory contains no application source code or dependency
            manifests (ignoring `conductor/`, a clean/newly initialized `.git`
            folder, and a `README.md`).

2.  **Execute Maturity Workflow:**

**If Brownfield:**

- **Request Permission:** Ask: *"A brownfield project has been detected. May I perform a read-only scan to analyze the architecture?"*
- **Efficient Scan:** Upon permission, analyze the project while minimizing token usage:
    - Use `git ls-files` to identify relevant files.
    - Respect `.gitignore` and `.geminiignore` patterns.
    - Ignore common heavy directories (`node_modules`, `dist`, `build`).
    - For files >1MB, read only the first and last 20 lines.
    - Analyze `README.md` and manifests (`package.json`, `go.mod`, etc.) to extract the Tech Stack and Architecture.

**If Greenfield:**

- **Initialize Git:** If no `.git` folder exists, run `git init`.
- **Project Goal:** Ask the user: *"What do you want to build?"*
- **Context Preservation:** Hold the user's response in your context as the **Initial Concept**.

3.  **RESUME CHECK (Fast-Forward):**
    - If partial setup artifacts exist, announce the setup progress using human-readable names (e.g., "Technology Stack (`tech-stack.md`)"). Do NOT refer to internal section numbers.
    - Do NOT ask the user to choose from a list of all setup steps or offer already completed steps.
    - Instead, announce that setup will resume at the step indicated by `next_step` (e.g., "Technology Stack") and ask confirmation using a **Yes/No question** if they are ready to proceed with that step.
    - Proactively jump to the selected step upon approval. If no setup artifacts exist, proceed sequentially from Product Definition.

### 2.1 Product Definition (`product.md`)

Help the user define the product's vision, starting with the **Initial Concept** (Greenfield) or code analysis (Brownfield).

1.  **Title & Description Refinement:** Present a proposed Project Title and a one-paragraph summary based on the gathered context. Ask the user using a **Yes/No question** if this captures their vision.
2.  **Determine Mode:** Once the base description is approved, ask the user to choose the creation mode using a **single-choice question** with options: **Interactive** (to conduct a batched interview of max 4 questions) or **Autogenerate** (to draft a standard guide).

**Confirmation & Refinement Loop:**

1. Present the drafted `product.md` content (including the refined summary) to the user.
2. Ask the user to choose how to proceed using a **single-choice question** with options: **Approve**, **Revise** (to suggest specific changes), or **Refine** (to ask more questions).
3. Once approved, create the `conductor/` directory (if missing) and write the final content to `conductor/product.md`.

### 2.2 Product Guidelines (`product-guidelines.md`)

Help the user define branding, voice, tone, and UX principles.

1. **Determine Mode:** Ask the user to choose a mode using a **single-choice question**: **Interactive** (to ask about prose style, voice, and UX) or **Autogenerate** (standard best practices).
2. **Confirmation & Refinement Loop:** Present the drafted content and ask the user to choose how to proceed using a **single-choice question** with options: **Approve**, **Revise**, or **Refine**.
3. **Action:** Once approved, write the final content to `conductor/product-guidelines.md`.

### 2.3 Technology Stack (`tech-stack.md`)

Define and document the project's technology stack.

1.  **Determine Mode:**
    -   **Greenfield:** Ask the user to choose a mode using a **single-choice question**: **Interactive** (to hand-pick components) or **Autogenerate** (to recommend a standard stack based on the project goal).
        -   **If Interactive:** Ask a series of **multiple-choice questions** to select:
            -   Programming Language(s)
            -   Backend Framework(s)
            -   Frontend Framework(s)
            -   Database
    -   **Brownfield:** State the technology stack inferred from the codebase analysis. Ask the user for confirmation using a **Yes/No question** if it is correct. If not, ask an **open question** for them to provide the correct stack.

2.  **Confirmation & Refinement Loop:** Present the drafted stack to the user. Offer a **single-choice question** with options: **Approve**, **Manual Edit**, or **Refine** (to ask more specific technical questions).

3.  **Action:** Once approved, write the final content to `conductor/tech-stack.md` (current state only — never include dated notes here), and also write an empty `conductor/tech-stack-log.md` (e.g., `# Tech Stack Log\n`) beside it for future dated deviation notes.

### 2.4 Code Style Guides

Select and copy appropriate style guides from `assets/code_styleguides/` to the project root at `conductor/code_styleguides/`.

1. **Asset Constraint:** You MUST ONLY propose and copy guides from `assets/code_styleguides/`. Do NOT generate style rules from scratch.
2. **Recommendation:** Propose guides based on the Tech Stack confirmed in 2.3.
3. **Selection Mode:**
    - **Brownfield:** Propose matching guides and ask the user using a **Yes/No question** if additional ones are needed.
    - **Greenfield:** Present recommended guides or allow the user to hand-pick from the library using a **multiple-choice question**.
4. **Refinement:** Ask the user using a **Yes/No question** if they want to customize the selection or add rules. If yes:
    - Present a **multiple-choice question** to select additional style guides from the library in `assets/code_styleguides/`.
    - Ask an **open question** for the user to provide any specific custom rules to be added to the guides.
5. **Copy Action:** Execute the copy command once the selection is confirmed.

### 2.5 Workflow Configuration (`workflow.md`)

Configure the operational rules for the project.

1. **Mode Selection:** Ask the user to choose a mode using a **single-choice question** with options: **Default** or **Customize**.
2. **Customization Flow (If selected):** Conduct a batched interview using an **open question** (for coverage percentage) and **single-choice questions** (for commit frequency and summary storage).
3. **Explain:** Before copying, explain that the `workflow.md` defines the "rules of the game" for development, ensuring every task follows TDD and high-quality standards.
4. **Write Action:** Copy `assets/workflow.md` to `conductor/workflow.md` and apply user choices if customized.

### 2.6 Agent Skill Selection (Optional)

1. **Analyze Needs & Trust Model:**
    - Read the skill catalog from `assets/catalog.md` (relative to this skill's directory).
    - Analyze the project context (e.g., `product.md`, `tech-stack.md`) against the `Detection Signals` in the loaded `catalog.md` to identify relevant skills NOT yet installed.
    - **Trust Disclosure:** For each recommendation, disclose the `Party` status:
        - **1p (Official):** Present as a verified, official Conductor skill.
        - **3p (Community):** Present as a third-party skill. You MUST warn the user: *"Warning: This is a third-party skill. It will be installed as a frozen version (commit <sha>) for your safety."*

2. **Recommendation & Installation Loop:**
    - **Identify Recommendations:** If relevant missing skills are found, present them to the user, explaining their value for the project.
    - **Trust Disclosure:** For each recommendation, disclose its status:
        - **1p (Official):** Present as a verified Conductor skill.
        - **3p (Community):** Present as a third-party skill. You MUST warn the user: *"Attention: This is a third-party skill. It will be installed as a frozen version (commit <sha>) for your safety."*
    - **User Approval:** Ask the user to select which recommended skills they would like to install using a **multiple-choice question**.
    - **Execute Installation:** You MUST download the selected skill using exactly the following `curl` command sequence. Do not modify the parameters or add flags:
      
        ```bash
        mkdir -p .agents/skills/<skill_name>
        curl -sSL <URL>SKILL.md -o .agents/skills/<skill_name>/SKILL.md
        ```
    - **Verify:** Confirm that the skill folder has been successfully created in the local `.agents/skills/` directory.
    - **If no missing skills found:** Skip this section.

3. **Environment Synchronization:**
    - **Execution Trigger:** This step MUST only be executed if new skills were installed in the previous step.
    - **Notify and Pause:** Inform the user that new skills have been added to the project. Suggest that they ensure their agent's environment is refreshed or reloaded (as required by their specific tool) to recognize these new capabilities.
    - **Wait for Confirmation:** Pause your execution and wait for the user to confirm they are ready to proceed with the updated environment.

### 2.7 Optional issue tracker (`linear.md` or `github.md`)

Issue-tracker backends are **opt-in**. Default is skip: file-based SDD
(`spec.md`, `tracks.md`) stays the default. Do **not** add `linear.md` or
`github.md` to the required setup chain used by the resumption script. A
project may enable **at most one** tracker.

1. **Offer tracker:** Ask the user to choose using a **single-choice question**:
    - **Skip (Recommended for most projects):** *Keep Conductor file-based. You can add a tracker later by re-running this step.*
    - **Enable Linear-first:** Tracks use a Linear issue as the spec. Requires a Linear workspace.
    - **Enable GitHub-first:** Tracks use a GitHub issue as the spec. Requires a GitHub repository.
    - Other (User-defined input)
2. **If Skip:** Write nothing tracker-related. Continue to **§2.8 (Optional knowledge graph)**.
3. **If Enable Linear-first:** Collect, **one question at a time**:
    - Workspace slug (the `linear.app/<workspace>/` segment)
    - Team name
    - Team id (from Linear team settings)
    - Issue prefix (e.g. `ABC-`)
    - Surface map: at least one Surface label → repo path (recommend inferring from `tech-stack.md` / the brownfield scan)
    - Optional Domain / Platform / Quality labels (may be empty)
   **Write artifacts:**
    - Copy `assets/linear/linear.md` to `conductor/linear.md` and replace `{{…}}` placeholders. Do not write API keys.
    - Copy `assets/linear/scripts/linear_cli.py`, `assets/linear/scripts/linear_create_issue.py` and `assets/scripts/conductor_reconcile.py` to the project `scripts/` directory (create `scripts/` if needed).
    - The template already carries `Done policy` = `explicit`; always write it as `explicit` and do not ask.
    - **Offer the tracker rule:** Ask a **Yes/No question**: "Install the always-on rule that makes the tracker the source of truth for issue status? It writes a marked block into `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` at the project root." On **Yes**, run `python3 <conductor-setup skill directory>/scripts/tracker_rule.py install --workspace <project root>` (the script ships with this skill and is not copied into the project) and tell the user which file(s) it printed. On **No**, skip. The script is idempotent, so re-running setup is safe.
    - Explain the transport ladder: **Linear MCP → `scripts/linear_cli.py` (`LINEAR_API_KEY`) → ask the user**. Do not install or authenticate Linear MCP for the user; document Cursor's Linear plugin and Claude Code's Linear connector.
    - Do **not** also write `github.md`.
    - **Do not** copy plugin `linear-*` skills into `.cursor` / `.claude` / `.agents`. Those skills ship with Conductor and activate when `conductor/linear.md` exists.
4. **If Enable GitHub-first:** Collect, **one question at a time**:
    - GitHub owner
    - Repository name
    - Surface map: at least one Surface label → repo path (recommend inferring from `tech-stack.md` / the brownfield scan)
    - Optional Domain / Platform / Quality labels (may be empty)
    - Optional status labels (`in-progress`, `in-review`, `blocked`) — may skip
   **Write artifacts:**
    - Copy `assets/github/github.md` to `conductor/github.md` and replace `{{…}}` placeholders. Do not write tokens.
    - Copy `assets/github/scripts/github_cli.py` and `assets/scripts/conductor_reconcile.py` to the project `scripts/` directory (create `scripts/` if needed).
    - The template already carries `Done policy` = `explicit`; always write it as `explicit` and do not ask.
    - **Offer the tracker rule:** Ask a **Yes/No question**: "Install the always-on rule that makes the tracker the source of truth for issue status? It writes a marked block into `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` at the project root." On **Yes**, run `python3 <conductor-setup skill directory>/scripts/tracker_rule.py install --workspace <project root>` (the script ships with this skill and is not copied into the project) and tell the user which file(s) it printed. On **No**, skip. The script is idempotent, so re-running setup is safe.
    - Explain the transport ladder: **GitHub MCP → `gh` → ask the user**. Do not install or authenticate GitHub MCP for the user; document that `gh` uses the user's existing GitHub auth.
    - Do **not** also write `linear.md`. Do **not** add a custom GraphQL Python client.
    - **Do not** copy plugin `github-*` skills into `.cursor` / `.claude` / `.agents`. Those skills ship with Conductor and activate when `conductor/github.md` exists.

### 2.8 Optional knowledge graph (Graphify)

Graphify is strictly **opt-in**. Do **not** add Graphify or `graphify-out/` to `resume.py` or the required setup chain, and do **not** add a link to `conductor/index.md` that would dangle when absent. Never halt `conductor-setup` if Graphify is skipped, unavailable, or fails to install.

1. **Existing-setup & CLI check:** Check whether `graphify-out/graph.json` exists in the project root and check CLI availability via `command -v graphify` (do not fail if missing).
   - If `graphify-out/graph.json` exists (and, when `graphify` is on `PATH`, check `graphify hook status`), report what is already configured and ask a **Yes/No question** whether to keep it as-is (default) or re-run wiring/update. If kept as-is, skip to §2.9.
2. **Evaluate project fit (read-only):** Reuse the maturity result from §2 and run a quick read-only count over `git ls-files` (or a directory listing if no tracked files exist yet, respecting `.gitignore` and ignoring `node_modules/`, `dist/`, `build/`, `.git/`, `conductor/`, `graphify-out/`):
   - Maturity: **Greenfield** vs **Brownfield**
   - Tracked source/code file count
   - Distinct top-level code/module directories (e.g. `src/`, `app/`, `packages/`, `services/`, `lib/`)
   - Non-code knowledge corpus count (docs/markdown beyond `README.md`, PDFs, images/diagrams)
   - CLI status (`graphify` found on `PATH` or missing)

   Classify into one of three recommendations:
   - **Recommend:** Brownfield AND at least one of: `>= 50` tracked code files; OR `>= 3` distinct top-level code/module directories with `>= 25` tracked code files; OR `>= 10` non-code docs/PDFs/diagrams alongside code.
   - **Optional:** Brownfield below the **Recommend** thresholds (e.g., `15–49` code files) where direct file reads and search usually suffice unless frequent multi-agent runs are expected.
   - **Skip:** Greenfield (no application codebase yet) OR small brownfield repository (`< 15` code files).
3. **Present evaluation & confirm (always confirm before installing):**
   - Present the observed signals and the classification (**Recommend**, **Optional**, or **Skip**) with a brief rationale.
   - Include the third-party trust disclosure: *"Note: Graphify (`graphifyy`) is a third-party external tool, not part of Conductor. It is optional and not required for Conductor."*
   - Include the staleness note: *"`graphify hook install` refreshes code ASTs on commit only (not docs/markdown; uncommitted edits are not indexed yet). Always verify against live files before editing."*
   - Ask a **single-choice question** following the Interaction Protocol (recommended option first with `(Recommended: *<reason>*)`, plus `Other (User-defined input)`):
     - When **Recommend**:
       - `Install and configure Graphify (Recommended: *<reason>*)`
       - `Skip`
       - `Other (User-defined input)`
     - When **Optional** or **Skip**:
       - `Skip (Recommended: *<reason>*)`
       - `Install and configure Graphify anyway`
       - `Other (User-defined input)`
   - If **Skip**, write nothing Graphify-related and continue to §2.9.
4. **Install & configure (only on explicit user approval):**
   - **4a. CLI install (only if `command -v graphify` returned nothing):** Explain that the third-party PyPI package `graphifyy` will be installed, and ask a **single-choice question** before running it:
     - `Install via uv tool install graphifyy` (mark `(Recommended: *isolated tool install*)` when `command -v uv` succeeds)
     - `Install via python3 -m pip install graphifyy`
     - `Skip CLI install (print commands and exit this step)`
     - `Other (User-defined input)`
     If skipped, print both commands and continue to §2.9. Otherwise run the chosen command and re-check `command -v graphify`; if still missing or the command fails, print the error / `PATH` reminder and continue to §2.9 without halting.
   - **4b. Host wiring (`graphify <host> install`):** Ask a **multiple-choice question** for which host integration(s) to install (marking the active host `(Recommended: *matches current session host*)`), plus `Skip host wiring`:
     - `antigravity` → `graphify antigravity install` (`.agents/rules`, `.agents/workflows`, skill)
     - `claude` → `graphify claude install` (`CLAUDE.md` section + `PreToolUse` hook)
     - `cursor` → `graphify cursor install` (`.cursor/rules/graphify.mdc`)
     - `gemini` → `graphify gemini install` (`GEMINI.md` section + `BeforeTool` hook)
     - `codex` → `graphify codex install` (`AGENTS.md` section)
     Run `graphify <host> install` for each selected host from the project root and report which files were written. (Rely on Graphify's own host rules; do not modify `conductor-new-track` or `conductor-implement`.)
   - **4c. Git hooks (`graphify hook install`):** If `.git/` exists, explain that `graphify hook install` adds `post-commit`/`post-checkout` AST refresh hooks and a union merge driver for `graph.json` (appending to existing hooks), then run `graphify hook install` and confirm it succeeded (if it fails, report and continue). If `.git/` does not exist, skip with a note.
   - **4d. Optional initial AST-only build (`graphify update .`):** Ask a **Yes/No question**: *"Run an initial AST-only graph build now (`graphify update .`)? This extracts code structure with no LLM cost; run `/graphify` later for full semantic extraction of docs/images."* On **Yes**, run `graphify update .` and report the summary (or report any error and continue without halting). On **No**, skip and note they can run it later.
   - **Staging note:** Remind the user that `graphify-out/` can be either committed (supported by the hook's merge driver) or added to `.gitignore`. Section 3's commit stages only `conductor/` (plus `.github/` files from §2.9 when enabled); any Graphify output or host files outside `conductor/` are left unstaged for the user to inspect, commit, or ignore.

### 2.9 Optional Documentation & Wiki PR Gate

The Documentation & Wiki PR Gate is **opt-in** and is **not** part of the
mandatory setup resumption chain (`scripts/resume.py` or `conductor/index.md`
health check).

1. **Offer gate:** Ask the user to choose using a **single-choice question**:
    - **(Recommended) Enable Documentation & Wiki PR Gate:** *Scaffold a required GitHub Actions `docs-check` workflow, PR template, and optional GitHub Wiki auto-sync so PRs cannot merge without updated docs/wiki (or a maintainer `no-docs-needed` label + reason).*
    - **Skip:** *Leave CI workflows untouched. You can add the gate later by re-running this step.*
    - **Other (User-defined input)**
2. **If Skip:** Write nothing under `.github/`. Continue to **§3 (The Handshake)**.
3. **If Enable:** Collect configuration (using a native modal or one question at a time, each offering `Other (User-defined input)`):
    - **Wiki mode:**
        - **(Recommended) In-repo `wiki/` synced to GitHub Wiki on merge:** *Author wiki pages in `wiki/` and mirror them to `<repo>.wiki.git` on push to the default branch.*
        - **Unified `docs/` synced to GitHub Wiki on merge:** *Keep docs and wiki together in `docs/` and sync `docs/` to `<repo>.wiki.git`.*
        - **Docs-only (`README.md` + `docs/`, no GitHub Wiki sync):** *Gate in-repo documentation without a GitHub Wiki sync workflow.*
        - **External wiki (in-repo docs + manual wiki checklist in PR template):** *Gate in-repo docs in CI and track external wiki updates in the PR template and review gate.*
        - **Other (User-defined input):** *Specify a custom wiki directory and whether to enable GitHub Wiki sync.*
    - **Default branch name:** Default `main`.
    - **Docs/wiki regex pattern (`DOCS_REGEX`):** Default `^(README\.md|docs/|wiki/)` for `wiki/` mode, `^(README\.md|docs/)` for `docs/`, `docs-only`, or `external` modes (or derived from the custom directory for `Other`).
4. **Write artifacts from `assets/docs-gate/`:**
    - Copy `assets/docs-gate/docs-check.yml` to `.github/workflows/docs-check.yml`, replacing `{{DOCS_REGEX}}`. If `.github/workflows/docs-check.yml` already exists, ask before overwriting.
    - Copy `assets/docs-gate/sync-wiki.yml` to `.github/workflows/sync-wiki.yml` **only** when a GitHub Wiki sync mode (`wiki`, unified `docs`, or a synced custom directory) is chosen, replacing `{{DEFAULT_BRANCH}}` and `{{WIKI_DIR}}` (bare directory path without a trailing slash). If `.github/workflows/sync-wiki.yml` already exists, ask before overwriting.
    - Copy `assets/docs-gate/PULL_REQUEST_TEMPLATE.md` to `.github/PULL_REQUEST_TEMPLATE.md` if absent. If `.github/PULL_REQUEST_TEMPLATE.md` already exists, propose appending the `## Documentation & Wiki` section rather than silently overwriting.
5. **Print required manual GitHub steps:** Tell the user that enforcing the gate at merge time requires three one-time repository settings in GitHub:
    - Enable the `docs-check` job as a **Required status check** in **Settings → Rules → Rulesets** (or Branch Protection) on the default branch.
    - Create the `no-docs-needed` label in the repository (used by maintainers when a PR has a non-empty `No-docs-needed reason:` in its description).
    - *(When `sync-wiki.yml` was installed)* Enable the GitHub Wiki in repository Settings, initialize it with at least one page, and ensure GitHub Actions has `contents: write` permission.

## 3. The Handshake (Index Generation)

Create `conductor/index.md`. This is the **Single Source of Truth** for all tools.

1.  **Explain:** Explain that the `index.md` is the "Handshake" of the project. It maps the entire infrastructure so that any tool or agent can instantly understand the project's context and standards.

2.  **Path Mapping:** Ensure an empty `conductor/tech-stack-log.md` (e.g., `# Tech Stack Log\n`) exists on disk if not already present (for example, when resuming a partial setup where `conductor/tech-stack.md` already existed). Then write the following exact structure, linking to the artifacts you created. Include the "Capabilities" section only if you installed agent skills:

```markdown

    # Project Context

    ## Definition

    -   [Product Definition](./product.md)
    -   [Product Guidelines](./product-guidelines.md)
    -   [Tech Stack](./tech-stack.md)
    -   [Tech Stack Log](./tech-stack-log.md)

    ## Workflow

    -   [Workflow](./workflow.md)
    -   [Code Style Guides](./code_styleguides/)

    ## Capabilities

    -   [Agent Skills](../.agents/skills/)
```

    If Linear-first was enabled, also include under Definition:

    ```markdown
    -   [Linear workspace](./linear.md)
    ```

    If GitHub-first was enabled, also include under Definition:

    ```markdown
    -   [GitHub workspace](./github.md)
    ```

3.  **Integrity Check:** You MUST verify the existence of all linked files on disk (including both `conductor/tech-stack.md` and `conductor/tech-stack-log.md`). Skip the Linear link (and do not create a dangling one) if the user skipped Linear. Skip the GitHub link if the user skipped GitHub.

4.  **Commit Stage:** Stage the entire `conductor/` directory plus any `.github/` files created or updated in `### 2.9` (when enabled). Create a commit with the message: `conductor(setup): Initialize project context and standards`.

## 4. Completion

Once the `conductor/` directory is created and the index is generated, announce that setup is complete.

**Next Steps:**

1. **Summary:** Present a final summary of the initialized scaffolding.
2.  **Proactive Suggestion:** Ask the user if they would like to start defining
    their next action using a **Yes/No question**:
    -   **Greenfield (New Project):** Ask if they want to start planning the
        initial product implementation (MVP) right now.
    -   **Brownfield (Existing Project):** Ask if they want to start defining
        their first actionable task (feature, bug fix, or chore) right now.
3. **Internal Handoff:** If the user agrees, you MUST use the `conductor-new-track` skill to begin planning.
