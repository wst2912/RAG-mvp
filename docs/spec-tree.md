# Summary
- 本文件是 spec hierarchy 的 machine-readable index。
- Agent 應先讀本文件判斷要開哪些詳細 specs。
- `docs/Spec.md` 是 top-level goal spec。
- `src/*/Spec.md` 多為 implementation specs，描述各 module contract 與 boundary。
- Capability modules 包含 parsing、chunking、embedding、storage、ranking。
- Workflow modules 包含 indexing、retrieval。
- Runtime modules 包含 session lifecycle 與 CLI interactive shell。
- Interface modules 包含 CLI 與 local web UI。
- 新增或移動 spec 時，應同步更新本文件。

# Spec Tree

```yaml
specs:
  - id: rag
    path: docs/Spec.md
    type: goal
    parent: null
    layer: 1
    purpose: Define project-level RAG goals, non-goals, and module roles.
    status: draft

  - id: parsing
    path: src/parsing/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define document parsing capability boundaries.
    status: draft
  - id: parsing.schema
    path: src/parsing/schema/Spec.md
    type: implementation
    parent: parsing
    layer: 3
    purpose: Define parsing input/output records.
    status: draft
  - id: parsing.parsers
    path: src/parsing/parsers/Spec.md
    type: implementation
    parent: parsing
    layer: 3
    purpose: Define parser registry and parser capability boundary.
    status: draft
  - id: parsing.parsers.plain_text
    path: src/parsing/parsers/plain_text/Spec.md
    type: implementation
    parent: parsing.parsers
    layer: 4
    purpose: Define plain text parser behavior.
    status: draft

  - id: chunking
    path: src/chunking/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define chunking capability boundaries.
    status: draft
  - id: chunking.schema
    path: src/chunking/schema/Spec.md
    type: implementation
    parent: chunking
    layer: 3
    purpose: Define chunking records and config.
    status: draft
  - id: chunking.schema.id_generation
    path: src/chunking/schema/id_generation/Spec.md
    type: implementation
    parent: chunking.schema
    layer: 4
    purpose: Define stable chunk identity generation.
    status: draft
  - id: chunking.split
    path: src/chunking/split/Spec.md
    type: implementation
    parent: chunking
    layer: 3
    purpose: Define split capability boundary.
    status: draft
  - id: chunking.split.pipeline
    path: src/chunking/split/pipeline/Spec.md
    type: implementation
    parent: chunking.split
    layer: 4
    purpose: Define split pipeline behavior.
    status: draft
  - id: chunking.split.split_rules
    path: src/chunking/split/split_rules/Spec.md
    type: implementation
    parent: chunking.split
    layer: 4
    purpose: Define split rule registry and contract.
    status: draft
  - id: chunking.split.split_rules.plain_text_rules
    path: src/chunking/split/split_rules/plain_text_rules/Spec.md
    type: implementation
    parent: chunking.split.split_rules
    layer: 5
    purpose: Define plain text split rules.
    status: draft
  - id: chunking.orchestrator
    path: src/chunking/orchestrator/Spec.md
    type: implementation
    parent: chunking
    layer: 3
    purpose: Define chunking orchestration behavior.
    status: draft

  - id: embedding
    path: src/embedding/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define embedding capability boundaries.
    status: draft
  - id: embedding.schema
    path: src/embedding/schema/Spec.md
    type: implementation
    parent: embedding
    layer: 3
    purpose: Define embedding records and config.
    status: draft
  - id: embedding.embedder
    path: src/embedding/embedder/Spec.md
    type: implementation
    parent: embedding
    layer: 3
    purpose: Define embedder facade contract.
    status: draft
  - id: embedding.providers
    path: src/embedding/providers/Spec.md
    type: implementation
    parent: embedding
    layer: 3
    purpose: Define embedding provider registry and provider contract.
    status: draft
  - id: embedding.providers.flag_embedding
    path: src/embedding/providers/flag_embedding/Spec.md
    type: implementation
    parent: embedding.providers
    layer: 4
    purpose: Define FlagEmbedding provider behavior for BAAI/bge-m3.
    status: draft

  - id: storage
    path: src/storage/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define persistence and index access capability boundary.
    status: draft
  - id: storage.schema
    path: src/storage/schema/Spec.md
    type: implementation
    parent: storage
    layer: 3
    purpose: Define storage records and request/response schemas.
    status: draft
  - id: storage.repository
    path: src/storage/repository/Spec.md
    type: implementation
    parent: storage
    layer: 3
    purpose: Define repository API contract.
    status: draft
  - id: storage.indexes
    path: src/storage/indexes/Spec.md
    type: implementation
    parent: storage
    layer: 3
    purpose: Define index search abstractions.
    status: draft
  - id: storage.backends
    path: src/storage/backends/Spec.md
    type: implementation
    parent: storage
    layer: 3
    purpose: Define storage backend boundary.
    status: draft
  - id: storage.backends.local_sqlite
    path: src/storage/backends/local_sqlite/Spec.md
    type: implementation
    parent: storage.backends
    layer: 4
    purpose: Define local SQLite backend behavior.
    status: draft

  - id: ranking
    path: src/ranking/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define ranking capability boundary.
    status: draft
  - id: ranking.schema
    path: src/ranking/schema/Spec.md
    type: implementation
    parent: ranking
    layer: 3
    purpose: Define ranking request/result/filter schema.
    status: draft

  - id: indexing
    path: src/indexing/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define indexing workflow contract.
    status: draft
  - id: retrieval
    path: src/retrieval/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define retrieval workflow contract.
    status: draft

  - id: runtime
    path: src/runtime/Spec.md
    type: implementation
    parent: rag
    layer: 2
    purpose: Define process/session lifecycle and shared resource boundary.
    status: draft
  - id: runtime.cli
    path: src/runtime/cli/Spec.md
    type: implementation
    parent: runtime
    layer: 3
    purpose: Define CLI entrypoint, commands, inputs, outputs, and boundaries.
    status: draft
  - id: runtime.web
    path: src/runtime/web/Spec.md
    type: implementation
    parent: runtime
    layer: 3
    purpose: Define local MVP web UI for indexing inspection and retrieval inspection.
    status: draft
```

# Reading Guide
- Project scope: read `docs/Spec.md` first.
- Build indexing: read `src/indexing/Spec.md`, then parsing/chunking/embedding/storage specs as needed.
- Build retrieval: read `src/retrieval/Spec.md`, then embedding/storage/ranking specs as needed.
- Build session lifecycle: read `src/runtime/Spec.md`.
- Build user-facing command loop: read `src/runtime/cli/Spec.md`, then runtime/indexing/retrieval specs.
- Build local web UI: read `src/runtime/web/Spec.md`, then runtime/indexing/retrieval specs.
- Change data contracts: read the relevant `schema/Spec.md` before implementation.

# Open Structure Questions
- 是否需要獨立 `src/config/Spec.md` 管理 CLI、runtime、embedding 與 storage config parsing？
- CLI 若未來支援 server mode，應放在 `runtime.cli` 下，或新增 `src/server/Spec.md`？
