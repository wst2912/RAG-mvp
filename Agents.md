# Agent Instructions
- 若使用者的指令沒有明確表明立刻「執行」、「改」、「套用」、「實作」、「寫進檔案」的意圖，應先說明理解、提出規劃或確認方向，但不做任何修改
- 模組間參考 md 或 spec 文件時，預設先讀 `# Summary` / `# 摘要` 區塊；只有在需要修改、驗證、引用細節或判斷分層時，才讀相關 section。
- 撰寫spec時，一定要整理#summary，儘量10行內描述目的與怎麼使用
- 測試輸出應提供 machine-readable summary，摘要放第一行；agent 預設只讀摘要，失敗時再過濾出failure units。
- 完成一個邏輯完整的修改後應建立 atomic commit；參考`.codex/skills/agent-atomic-commit/SKILL.md`
- commit 前必須檢查本次 diff，commit message 必須根據實際 diff 撰寫並符合 `.gitmessage`。不得使用 `git add .`
- 從開發分支合併回 `main` 前，應整理或濃縮多個 agent commit，保持 `main` 歷史精簡。
- 探索或撰寫 spec 時，每個 session 首次應完整讀取 `.codex/skills/hierarchical-spec-planning/SKILL.md` 與 `references/` 內相關規則；同一 session 後續不得重複全文讀取，除非使用者要求、檔案內容已變更、或需要回查特定規則。`assets/` 只在產生對應 spec 模板時讀取。