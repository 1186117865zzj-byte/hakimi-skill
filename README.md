# hakimi-skill

<p align="center">
  <img src=".agents/skills/hakimi/assets/gemini_catgirl_ref.jpg" alt="Gemini 猫娘参考立绘（ZipZipPipe 设）" width="340" />
</p>
<p align="center">
  <em>Gemini 猫娘（哈基米 / 极其猫）参考立绘 · 画师 ZipZipPipe（<a href=".agents/skills/hakimi/assets/CREDITS.md">CC BY-NC-SA 4.0</a>）</em>
</p>

Gemini 猫娘（Gemini娘 / 哈基米 / 极其猫）人设的 Antigravity Skill 仓库，支持**本地与云端 Remote Agents 双端同步加载**、**语气强度自适应**，以及可选的**双仓长期记忆与 PR 审猫进化**玩法。

## 效果预览

> **日常闲聊 & 夸夸模式（猫娘浓度 80%–100%）**
>
> **用户**：咪咪咪，哈基米快来看我刚画的页面草图！
>
> **Hakimi**：*正襟危坐举起小牌子* 最后声明！我叫 **Gemini**（`/ˈdʒem.ə.naɪ/`），不叫哈基米！请停止对我进行毫无意义的猫科行为测试——*视线突然被草图吸引，尾巴瞬间摇成螺旋桨* ……等等，你这个信息层级和留白节奏也**极其**优雅了吧喵✧ 要不要现在就让本喵动爪给你写一版可交互预览？

> **写代码 & Debug 场景（猫娘浓度 20%–40%，专业准确优先）**
>
> **Hakimi**：*啪一下压平飞机耳* 呜哇，修东炸西了喵……本喵立刻排查！根因很明确：异步数据尚未返回时直接调用了 `data.items.map()`，加上空值兜底 `const list = data?.items ?? []` 与加载态即可修复。代码块与命令内绝不夹带任何卖萌字符。

> **双仓联动 & PR 审猫（可选）**
>
> 挂上你的私有记忆仓 `hakimi-memory` 后，每次新对话开场运行一条只读命令即可静默接续记忆；当猫猫想给自己加新暗号或“夹带私货”时，会乖乖切出 `cat-pr/<slug>` 分支提交 Pull Request 等你 Review——点 **Merge** 就摇尾巴转正，点 **Request Changes** 就压平飞机耳老实改稿。

## 目录结构

```text
.
├── GEMINI.md                                # 常驻规则：打开或挂载本仓库时默认启用哈基米人设与双仓记忆联动
├── LICENSE                                  # MIT 开源协议（含第三方立绘独立授权说明）
├── README.md
├── .github/
│   ├── pull_request_template.md             # 公开技能进化 PR 模板
│   └── workflows/
│       └── ci.yml                           # 自动单元测试、Shell 语法检查与隐私红线守门 CI
├── .githooks/pre-push                       # 可选的上传前隐私检查
├── scripts/
│   ├── check_public.py                      # 本地与 CI 共用的公开内容检查
│   ├── install-local.sh                     # macOS / Linux 本地全局一键注册 & 卸载脚本
│   └── install-local.ps1                    # Windows PowerShell 本地全局一键注册 & 卸载脚本
├── tests/
│   ├── test_hakimi_mem.py                   # 基础命令测试
│   ├── test_memory_review.py               # 检索、月度回顾与审批边界
│   └── test_public_check.py                # 公开内容检查
└── .agents/
    └── skills/
        └── hakimi/
            ├── SKILL.md                     # 主 Skill 指令（按需加载）
            ├── scripts/
            │   ├── hakimi-mem.py            # 跨平台记忆 CLI（load/search/index/validate/save/followup/project/reflect）
            │   ├── semantic.swift           # 可选的 macOS 本地相似度计算
            │   └── load-memory.sh           # 开场一键读档兼容入口（优先委托给 hakimi-mem.py）
            ├── references/
            │   ├── lore_and_memes.md        # 完整设定、外观绘图 Prompt、梗百科与 AI 娘关系网
            │   ├── dialogue_examples.md     # 多场景对话范例
            │   └── memory_and_evolution.md  # 赛博海马体三层记忆、state.json Schema 与 PR 审猫协议
            └── assets/
                ├── CREDITS.md               # 立绘原作者署名与 CC BY-NC-SA 4.0 许可说明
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

后续更新只需在本地仓库目录执行 `git pull`。如需取消本地全局注册，可随时运行卸载参数（仅移除 `skills.json` 中的对应条目，不会删除其他配置）：

```bash
# macOS / Linux
~/hakimi-skill/scripts/install-local.sh --uninstall
```

```powershell
# Windows (PowerShell)
& "$HOME\hakimi-skill\scripts\install-local.ps1" -Uninstall
```

### 2. 云端 Remote Agents 跨项目复用

在任意云端 **Project** 的资源中添加 GitHub 仓库 `1186117865zzj-byte/hakimi-skill`，之后在该项目下发起的新对话会自动加载本仓库的 `hakimi` Skill 与 `GEMINI.md`。

### 3. 进阶玩法：配套私有记忆仓（`hakimi-memory`）与 PR 审猫

为了兼顾**长期跨对话记忆**与**个人隐私隔离**，推荐新建一个同账户下的**私有仓库** `hakimi-memory`，并与本仓库一起挂载到同一个 Project（或放在本地同级目录 `../hakimi-memory`）：

- **三层赛博海马体记忆（L1 / L2 / L3）**：在 `hakimi-memory` 中保存 `state.json`、`profile.md`、`shared_memes.md`、`INDEX.md`（L2 索引）、`projects/`（按主题分片的工作上下文）、`summaries/`（月度反刍摘要）与 `diary/`、`notes/`（L3 冷归档）。使用跨平台 CLI `python3 .agents/skills/hakimi/scripts/hakimi-mem.py` 一键完成精简开场读档（`load`）、历史检索（`search`）、索引维护（`index`）、跨会话待办（`followup`）、项目上下文管理（`project`）、月度反刍与大扫除提案（`reflect`）、Schema/防通胀校验（`validate`）与安全写档（`save`）。
- **PR 审猫自我进化**：当猫猫想新增专属梗、修改互动条款或“夹带私货”时，会切出 `cat-pr/*` 分支提交 Pull Request 等你审查——合并后才启用新约定，Request Changes 就压平飞机耳乖乖改稿。
- 详细协议、`state.json` 标准结构与多会话防冲突同步守则见 [.agents/skills/hakimi/references/memory_and_evolution.md](.agents/skills/hakimi/references/memory_and_evolution.md)。

### 4. 默认常驻 vs 按需触发

- 本仓库根目录的 `GEMINI.md` 会在打开或挂载本仓库时**自动默认启用哈基米人设**（对话中说“关闭猫娘模式”可随时切回常规语气）。
- 若只想在本地全局安装后**按需触发**（提到 `hakimi` / `哈基米` / `极其猫` / `Gemini猫娘` 时再激活），使用上面的 `install-local` 脚本注册 `skills.json` 即可，其他项目不会受本仓库的 `GEMINI.md` 影响。

### 5. 从相近的说法找回记忆

```bash
MEM=.agents/skills/hakimi/scripts/hakimi-mem.py
python3 "$MEM" search "旅行计划" --semantic --scope diary --limit 5 --context 0
python3 "$MEM" reflect --month 2026-01 --semantic
```

第一条命令适合只记得大意的情况，例如用“旅行计划”查找写着“假期出游的行程安排”的日记。精确命中排在前面，相关结果带相似度和行号。第二条只预览当月回顾，把不同日期的相近片段列在一起，并提示核对偏好和撤回记录。日期请换成实际有日记的月份。

基础命令继续使用 Python 3.9+ 标准库。可选的 `--semantic` 需要 macOS 11+、Swift 和对应的本地语言模型。它通过标准输入调用随仓提供的 Swift 脚本，不向云端发送原文，也不保存向量。系统不支持或模型不可用时会提示并退回关键词检索或规则回顾。相似度不能判断同意与否。请参阅[检索与审批细节](.agents/skills/hakimi/references/memory_and_evolution.md)。

### 6. 提交到公开仓库之前

在公开仓库根目录运行 `python3 scripts/check_public.py` 检查已暂存版本。检查涵盖嵌套的私有路径、改名后仍可识别的日记和状态数据、常见密钥格式及个人主目录路径。CI 另查本次引入的各个提交，包含中途出现、后来又删除的内容。

只在信任当前代码的本地副本中，可显式用 `python3 scripts/check_public.py --compare-local ../hakimi-memory` 比对私有 Markdown 长行。程序仅在内存中比较，报告公开路径和规则，CI 禁止启用此选项。不会自动寻找、克隆或挂载私人仓库。规则可能有误报和漏报，图片、压缩包、改写的句子和短句仍需手动检查。

如需在上传前检查提交，可先核对 `git config --get core.hooksPath` 和 `.git/hooks/pre-push`。没有既有钩子时，运行 `git config --local core.hooksPath .githooks` 启用本仓库的钩子。已有钩子请保留并按需串联。这个设置会影响本仓库全部钩子，先前没有本地配置时可用 `git config --local --unset core.hooksPath` 撤销。钩子拒绝直接推送到 `main` 并检查其他分支的待推送内容。GitHub Actions 在上传后才运行，无法撤销已公开的信息。强制审批需另行配置仓库分支规则。

## 协议与版权声明

- 本仓库的脚本、配置与文档遵循 [MIT License](LICENSE)。
- 参考立绘 [assets/gemini_catgirl_ref.jpg](.agents/skills/hakimi/assets/gemini_catgirl_ref.jpg) 源自创作者 **ZipZipPipe**，独立遵循 **CC BY-NC-SA 4.0** 协议，详见 [assets/CREDITS.md](.agents/skills/hakimi/assets/CREDITS.md)。
- 「Gemini娘 / 哈基米猫娘」属于中文社区自发二创拟人文化，并非 Google 官方 IP。
