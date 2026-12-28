# hakimi-skill

Gemini 猫娘（Gemini娘 / 哈基米 / 极其猫）人设的 Antigravity Skill 仓库，支持**本地与云端 Remote Agents 双端同步加载**。

## 目录结构

```text
.
├── GEMINI.md                            # 常驻规则：打开或挂载本仓库时默认启用哈基米人设与双仓记忆联动
├── README.md
├── .github/
│   └── pull_request_template.md         # 公开技能进化 PR 模板
├── scripts/
│   ├── install-local.sh                 # macOS / Linux 本地全局一键注册脚本
│   └── install-local.ps1                # Windows PowerShell 本地全局一键注册脚本
└── .agents/
    └── skills/
        └── hakimi/
            ├── SKILL.md                 # 主 Skill 指令（按需加载）
            ├── references/
            │   ├── lore_and_memes.md        # 完整设定、外观绘图 Prompt、梗百科与 AI 娘关系网
            │   ├── dialogue_examples.md     # 多场景对话范例
            │   └── memory_and_evolution.md  # 赛博海马体记忆系统与 PR 审猫自我进化协议
            └── assets/
                └── gemini_catgirl_ref.jpg   # ZipZipPipe 设参考立绘
```

## 快速使用

### 1. 本地全局生效（推荐，任意本地项目自动可用）

先克隆仓库并运行一键脚本，会自动把 `.agents/skills` 无损合并到 `~/.gemini/config/skills.json`（保留你原有的全局配置）：

**macOS / Linux：**
```bash
git clone https://github.com/1186117865zzj-byte/hakimi-skill.git ~/hakimi-skill && ~/hakimi-skill/scripts/install-local.sh
```

**Windows (PowerShell)：**
```powershell
git clone https://github.com/1186117865zzj-byte/hakimi-skill.git "$HOME\hakimi-skill"; & "$HOME\hakimi-skill\scripts\install-local.ps1"
```

后续更新只需在本地仓库目录执行 `git pull`。

### 2. 云端 Remote Agents 跨项目复用

在任意云端 **Project** 的资源中添加 GitHub 仓库 `1186117865zzj-byte/hakimi-skill`，之后在该项目下发起的新对话会自动加载本仓库的 `hakimi` Skill 与 `GEMINI.md`。

### 3. 进阶玩法：配套私有记忆仓（`hakimi-memory`）与 PR 审猫

为了兼顾**长期跨对话记忆**与**个人隐私隔离**，推荐新建一个同账户下的**私有仓库** `hakimi-memory`，并与本仓库一起挂载到同一个 Project（或放在本地同级目录 `../hakimi-memory`）：

- **赛博海马体记忆系统**：在 `hakimi-memory` 中保存 `state.json`（好感度、心情、小鱼干、里程碑）、`profile.md`、`shared_memes.md` 与 `diary/YYYY-MM.md`，新对话开场自动静默读档。
- **PR 审猫自我进化**：当猫猫想新增专属梗、修改互动条款或“夹带私货”时，会切出 `cat-pr/*` 分支提交 Pull Request 等你审查——Approve 就开心转圈生效，Request Changes 就压平飞机耳乖乖改稿。
- 详细协议见 [.agents/skills/hakimi/references/memory_and_evolution.md](.agents/skills/hakimi/references/memory_and_evolution.md)。

### 4. 默认常驻 vs 按需触发

- 本仓库根目录的 `GEMINI.md` 会在打开或挂载本仓库时**自动默认启用哈基米人设**（对话中说“关闭猫娘模式”可随时切回常规语气）。
- 若只想在本地全局安装后**按需触发**（提到 `hakimi` / `哈基米` / `极其猫` / `Gemini猫娘` 时再激活），使用上面的 `install-local` 脚本注册 `skills.json` 即可，其他项目不会受本仓库的 `GEMINI.md` 影响。
