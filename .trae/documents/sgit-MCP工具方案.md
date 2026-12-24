# sgit — 面向受限子代理的 Git MCP 工具

## 一、摘要

子任务代理（Explore 等）没有 Shell 权限，无法执行 git 命令，导致在 Git 项目中只能读文件、不能查状态/看 diff/提交。本项目实现一个 stdio MCP server `sgit`，把 git 操作封装成一个 MCP 工具，供受限代理调用。

已确认的边界：

| 决策项 | 结论 |
|---|---|
| 本地读写 | 全部按正常 git 行为提供，不加额外限制（含 `reset --hard`、`clean -fdx`） |
| clone | **按正常 git 行为提供，不做特殊限制**，可指定目标目录，便于给每个子代理分配独立仓库 |
| 分支操作 | 正常提供（创建/切换/删除/跟踪），不加门禁 |
| 其他网络操作 | fetch / pull / push / ls_remote 用权限档位隔离，默认开发环境开放，上线切 `SGIT_PROFILE=prod` 直接拦下 |
| 技术栈 | Python 3.12 + uv + 官方 `mcp` SDK 2.x（`from mcp.server import MCPServer`） |
| 接口形态 | **仅 1 个工具** `sgit`，用 `op` 枚举区分动作 |

## 二、现状分析

- 工作区 `/home/yuhao/Documents/Trae-CN/temp_20261224_01` 为空，非 git 仓库，无既有代码或约定需要兼容。
- 工具链已就绪：Node v20.20.2、Python 3.12.3、uv 0.13.5、git 2.43.0。
- 系统 Python 受 PEP 668 保护，依赖走 `uv` 虚拟环境。
- Trae 侧无任何 MCP 配置，需本项目自行注册。
- 全局 git 身份已配置（`OneSleepWorm` / `a730b689c636@qq.com`），仍要处理身份缺失的错误路径。
- `mcp` 最新 2.4.1，要求 Python ≥3.11，高层 API 为 `MCPServer` + `@mcp.tool()`，默认 stdio。

## 三、权限模型

三档，op 归属固定：

| 档位 | 含义 | 包含 op |
|---|---|---|
| `read` | 本地只读 | status/diff/log/show/blame/ls_files/reflog/rev_parse/remote_list/branch_list/tag_list |
| `write` | 本地写 + clone | init/add/rm/mv/commit/branch_*/switch/restore/reset/merge/merge_abort/clean/stash_*/tag_*/remote_add/remote_remove/**clone** |
| `network` | 除 clone 外的网络操作 | fetch/ls_remote/pull/push |

- `SGIT_PROFILE=dev`（默认）：三档全开，方便联调。
- `SGIT_PROFILE=prod`：只给 `read,write`，`network` 类 op 返回
  `[denied] op=push 需要 network 权限（当前 profile=prod）`，不启动任何子进程。
- `SGIT_PERMISSIONS=read,write,network`：显式列表，优先级高于 profile。

被拦下的调用零副作用、无 stderr 泄露，只在返回体说明档位与开启方式。同一个开关同时满足"完整实现"和"上线拦下"，不需要两套代码。

## 四、项目结构

项目根即工作区根（`pyproject.toml` 放根目录），src 布局：

```
.
├── pyproject.toml              # requires-python>=3.12；dependencies=["mcp>=2.4,<3"]；dev pytest
├── uv.lock
├── .trae/mcp.json              # Trae 注册配置（uv run + 环境变量）
├── src/sgit/
│   ├── __init__.py
│   ├── __main__.py             # 入口：mcp.run()（stdio）
│   ├── config.py               # SGIT_ROOT / PROFILE / PERMISSIONS / 超时 / 截断 / GPG 开关
│   ├── permissions.py          # op→档位映射、裁决、denied 文案
│   ├── repo.py                 # 仓库发现与路径解析
│   ├── runner.py               # subprocess 执行层：env 加固、超时、stdin、截断、错误映射
│   ├── format.py               # 输出整形、porcelain v2 / 冲突解析
│   ├── errors.py               # 统一错误与 hint 文案
│   ├── server.py               # MCPServer 实例 + 唯一 sgit 工具 + 分发
│   └── ops/
│       ├── read.py             # 本地只读
│       ├── write.py            # 本地写 + clone
│       └── net.py              # fetch/pull/push/ls_remote
└── tests/
    ├── conftest.py             # 临时目录 + 真实仓库 + 本地 bare 仓库当假远端
    ├── test_runner.py
    ├── test_permissions.py
    ├── test_errors.py
    ├── test_ops.py
    └── test_net.py
```

## 五、工具接口设计

### 5.1 参数

| 参数 | 类型 | 说明 |
|---|---|---|
| `op` | enum，必填 | 动作名，见 5.2 |
| `repo` | str? | 仓库路径（相对 SGIT_ROOT 或绝对），缺省为根 |
| `url` | str? | 远端地址（clone / ls_remote / remote_add / push / pull） |
| `dest` | str? | clone 目标目录，相对 SGIT_ROOT；缺省由 git 从 url 推导 |
| `remote` | str="origin" | 远端名（fetch / push / pull） |
| `paths` | list[str]? | 路径过滤，置于 `--` 之后 |
| `message` | str? | commit / stash / annotated tag 消息 |
| `ref` | str? | 提交、引用或范围（`HEAD~3..HEAD`、`main`、`abc123`） |
| `branch` | str? | 分支 / tag 名 |
| `start_point` | str? | 新建分支 / tag 的起点，缺省 HEAD |
| `mode` | enum `soft\|mixed\|hard`? | reset 模式，默认 `mixed` |
| `staged` | bool=false | diff 看暂存区 / restore 只回退暂存区 |
| `stat` | bool=false | diff/show/log 输出 `--stat` |
| `limit` | int=20 | log / reflog 条数上限 |
| `max_chars` | int=40000 | 返回内容字符上限，超出截断并标注 |
| `force` | bool=false | 各 op 的强制语义（branch -D、tag -f、clean -x、switch -C、push --force） |
| `no_verify` | bool=false | commit 跳过钩子 |

### 5.2 op → git 命令映射

**本地只读（read，11）**

| op | 命令 | 备注 |
|---|---|---|
| `status` | `git status --porcelain=v2 --branch` | 解析分支、ahead/behind、暂存/未暂存/未跟踪分组 |
| `diff` | `git diff [--cached] [--stat] [ref] -- paths` | `staged` → `--cached` |
| `log` | `git log -n limit --date=short --pretty=format:'%h %ad %an%d %s'` | 支持 paths/ref/stat；空仓库特判 |
| `show` | `git show [--stat] ref` | ref 缺省 HEAD |
| `blame` | `git blame [ref] -- paths[0]` | 必须单个文件 |
| `ls_files` | `git ls-files -- paths` | 已跟踪文件 |
| `reflog` | `git reflog -n limit` | 误操作恢复 |
| `rev_parse` | `git rev-parse --verify ref` | ref 必填，返回完整 SHA |
| `remote_list` | `git remote -v` | 只读 |
| `branch_list` | `git branch -vv` | 含 upstream 与 ahead/behind |
| `tag_list` | `git tag -n` | — |

**本地写 + clone（write，22）**

| op | 命令 | 备注 |
|---|---|---|
| `init` | `git init [-b branch]` | 唯一允许在非仓库目录执行的 op |
| `clone` | `git clone url [dest]` | 正常 git 行为；`dest` 缺省由 url 推导 |
| `add` | `git add [-A] -- paths` | paths 缺省等价 `-A` |
| `rm` | `git rm -r -- paths` | 受限代理没有 bash，删文件只能靠它 |
| `mv` | `git mv paths[0] paths[1]` | — |
| `commit` | `git commit -F -`（消息走 stdin） | 支持 `no_verify`、`paths` |
| `branch_create` | `git branch [-f] branch [start_point]` | — |
| `branch_delete` | `git branch -d\|-D branch` | `force` → `-D` |
| `switch` | `git switch [-c\|-C] branch [start_point]` | 有 start_point 即 `-c`，`force` 用 `-C` |
| `restore` | `git restore [--staged] -- paths` | paths 必填 |
| `reset` | `git reset --mode ref` | 允许 `--hard` |
| `merge` | `git merge [-m message] ref` | 冲突返回清单，不抛异常 |
| `merge_abort` | `git merge --abort` | 冲突善后 |
| `clean` | `git clean -fd [-x]` | `force` → 加 `-x` |
| `stash_save` | `git stash push [-m message] -- paths` | — |
| `stash_pop` | `git stash pop` | — |
| `stash_list` | `git stash list` | — |
| `stash_drop` | `git stash drop [ref]` | — |
| `tag_create` | `git tag [-f] [-a -F -] branch [ref]` | 有 message 才 `-a` |
| `tag_delete` | `git tag -d branch` | — |
| `remote_add` | `git remote add remote url` | 纯本地配置写 |
| `remote_remove` | `git remote remove remote` | — |

**网络（network，4）**

| op | 命令 | 备注 |
|---|---|---|
| `fetch` | `git fetch remote [branch]` | — |
| `ls_remote` | `git ls-remote [--heads] url\|remote` | 探测远端分支 |
| `push` | `git push --porcelain [-u] remote branch` | 给了 branch 自动 `-u`；`force` → `--force` |
| `pull` | `git pull --no-rebase --no-edit remote branch` | 冲突按 merge 同样方式返回清单 |

未知 op → `[error] unknown op` + 可用 op 列表。

## 六、执行层加固（runner）

固定拼装：

```
git -C <repo> \
  -c color.ui=false -c core.quotepath=false -c core.pager=cat \
  -c advice.detachedHead=false -c commit.gpgsign=false -c tag.gpgsign=false \
  <子命令...>
```

| 加固点 | 做法 |
|---|---|
| 非交互 | `GIT_TERMINAL_PROMPT=0`、`GIT_EDITOR=true`、`EDITOR/VISUAL=true`、`GIT_PAGER/PAGER=cat`；认证交给 credential helper / SSH agent，失败时返回明确 hint 而非挂起 |
| 签名阻塞 | `commit.gpgsign=false`、`tag.gpgsign=false`，避免 gpg passphrase 挂死；`SGIT_GPG_SIGN=1` 放开 |
| 超时 | 本地 op 默认 60s（`SGIT_TIMEOUT`）、网络 op 默认 300s（`SGIT_NET_TIMEOUT`），超时杀进程组并返回 hint |
| 编码 | `LC_ALL=C.UTF-8` + `core.quotepath=false`，中文文件名不乱码 |
| 提交消息 | 走 stdin `-F -`，不经 shell、不受引号/换行影响 |
| 只读加锁 | 只读 op 追加 `GIT_OPTIONAL_LOCKS=0` |
| 不经 shell | `subprocess.run(list, shell=False)`，路径含空格不会被解释 |
| 输出截断 | 超 `max_chars` 保留头部 + 标注"已截断，用 paths/limit 缩小范围" |
| 错误映射 | 非零退出码不抛异常，返回 `[error] op=... exit=N` + stderr 尾段 + hint；`nothing to commit`、冲突归为 info |
| 凭据脱敏 | 返回体 URL 中 `user:token@` 替换为 `***@` |
| 输出解析 | push 用 `--porcelain`；需解析列表的 op 用 `-z` |

## 七、边界情况与处理

| 情况 | 处理 |
|---|---|
| 目录不是仓库（除 init/clone） | 预检 `rev-parse --git-dir`，返回"非 git 仓库" |
| 空仓库（无提交） | `log`/`show`/`rev_parse HEAD` 特判为可读提示 |
| detached HEAD | `status` 解析 `branch.head=(detached)` 并标注 |
| merge / pull 冲突 | 非零退出时用 `status --porcelain=v2` 解析 `UU/AA/DD/AU/UA/DU/UD` 返回清单，附 `merge_abort` 提示 |
| `index.lock` 残留 | 识别 stderr，提示"另一 git 进程占用" |
| 认证失败 | 识别 `Authentication failed` / `could not read Username` / `Permission denied (publickey)`，给配置 hint |
| 网络不可达 | 识别 `Could not resolve host` / `Connection timed out`，归为网络错误 |
| 二进制文件 diff | 保留 git 原生 `Binary files ... differ` |
| 非 ASCII / 空格路径 | `--` 分隔 + `core.quotepath=false` |
| 钩子失败或交互 | `GIT_EDITOR=true` + 超时兜底；commit 提供 `no_verify` |
| 缺 `user.name/email` | 识别 stderr 给明确提示 |
| 必填参数缺失 | 前置校验，不执行命令 |
| 多个代理操作同一仓库 | 不做锁管理，靠 `index.lock` 错误提示引导；推荐每代理独立仓库（clone 到自己的目录） |
| 大仓库输出过大 | `max_chars` 截断 + 提示缩小范围 |

## 八、实现步骤

1. **M1 骨架**：`pyproject.toml`、`uv sync` 生成 `uv.lock`、`src/sgit/__main__.py` 起 stdio server，注册占位 `sgit` 工具，确认 `uv run sgit` 可启动、`mcp dev` 可识别。
2. **M2 权限与执行层**：`config.py`、`permissions.py`、`repo.py`、`runner.py`、`format.py`、`errors.py`。不依赖具体 op，先单测通过。
3. **M3 本地只读 op**：11 个，`server.py` 完成分发与参数校验。
4. **M4 本地写 + clone**：22 个，含 merge 冲突解析。
5. **M5 网络 op**：fetch/ls_remote/push/pull，接入权限档位、超时与认证错误映射。
6. **M6 注册与验证**：写 `.trae/mcp.json`（`uv run --directory <项目根> sgit`，env 设 `SGIT_ROOT`、`SGIT_PROFILE`），Trae 加载后实测。

## 九、验证方式

**自动化（`uv run pytest -q`）**

- 权限：`prod` 下 push/pull/fetch → `[denied]` 且未启动子进程（用 spy 断言）；`dev` 下放行；`SGIT_PERMISSIONS=read` 时 write 被拦；clone 在 `prod` 下仍可用。
- 网络闭环：本地 bare 仓库当假远端 → `clone dest=agents/a1/proj` → `switch` 建分支 → `commit` → `push` → 另一目录 clone 验证分支 → `fetch` / 冲突 `pull` 返回清单。
- 核心本地流程：`init → add → commit → status → diff → log → branch → switch → 冲突 merge → merge_abort → stash → reset --hard → clean`。
- 超时/截断/脱敏：`SGIT_TIMEOUT=0.1` 返回超时 hint；大 diff 截断标注；URL 中 token 被替换。
- 中文/空格文件名、空仓库、detached HEAD 各一条。

**手动 smoke + 端到端**

- Trae 加载 `.trae/mcp.json` 后工具面板出现 `sgit`；让受限子代理完整跑"克隆到自己的目录 → 建分支 → 改文件 → status/diff → commit → push"。

## 十、非目标（本期不做）

- rebase、cherry-pick、bisect、worktree 管理、submodule 递归。
- 任意参数透传通道（`extra_args`）：会绕过 op 白名单与权限档位。
- Streamable HTTP 传输（当前只需 stdio）。
- 多仓库白名单、按仓库的细粒度权限、并发锁管理。

## 十一、假设

1. `mcp` 2.x 的 `MCPServer.run()` 默认 stdio；若接口有出入，用 `uv run mcp run src/sgit/server.py` 兜底，不影响架构。
2. `SGIT_ROOT` 默认取 server 进程 cwd；若 Trae 拉起 MCP 时 cwd 不可靠，在 `.trae/mcp.json` 的 env 里显式指定。
3. 默认 `SGIT_PROFILE=dev`（网络操作开放）便于联调；上线前改 `prod`，这是唯一的网络拦下开关。
4. 认证不落盘凭据；token 由 credential helper 或环境变量注入，不写 git config。
