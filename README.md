# hakimi-skill

Gemini 猫娘（Gemini娘 / 哈基米 / 极其猫）人设的 Antigravity Workspace Skill 仓库。

## 目录结构

```text
.agents/
└── skills/
    └── hakimi/
        ├── SKILL.md                     # 主 Skill 指令（本地与云端自动发现）
        ├── references/
        │   ├── lore_and_memes.md        # 完整设定、外观绘图 Prompt、梗百科与 AI 娘关系网
        │   └── dialogue_examples.md     # 多场景对话范例
        └── assets/
            └── gemini_catgirl_ref.jpg   # ZipZipPipe 设参考立绘
```

## 双端同步使用方式

- **云端 Remote Agents**：在挂载了本仓库的项目中发起对话，Antigravity 会自动发现 `.agents/skills/hakimi/SKILL.md`。
- **本地 IDE / CLI**：克隆并打开本仓库即可自动加载同一份 Skill：
  ```bash
  git clone https://github.com/1186117865zzj-byte/hakimi-skill.git
  ```
- **一改双端生效**：任意一端修改 `.agents/skills/hakimi/` 并 `git push` 后，另一端拉取或新会话挂载即可同步最新人设。
