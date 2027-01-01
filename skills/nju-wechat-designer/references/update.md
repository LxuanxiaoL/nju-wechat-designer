# 更新失败时由 agent 独立比对和拉取

在当前会话加载的 `nju-wechat-designer` 根目录执行。Windows 可用 `py -3`，macOS 和 Linux 可用 `python3`。更新器和恢复工具按实际目录识别 Codex、Antigravity、Claude Code 和 WorkBuddy 的个人或项目安装。同一路径共享一份版本记录，其他副本分别校验。不要用另一客户端的缓存或本地源码目录代替当前安装。只核对官方仓库 `LxuanxiaoL/nju-wechat-designer` 的 `main`，不上传文案、图库、本地路径或登录信息。

新排、整篇重排或另起一版时，自动更新、确认已是最新版、独立恢复或允许的本机回退完成后，先读本期文案、Word 末尾和表格里的署名，按[开场提问](clients.md)同轮只问未定风格和署名缺项，收到答复后再检查秀米。重新读取技能时以安装目录中最新的 `SKILL.md` 为准，同一任务不重复问。

## Windows 豆包工作已有 Git 克隆副本

若客户端实际加载 `DoubaoWork/skills/nju-wechat-designer/skills/nju-wechat-designer/SKILL.md`，外层目录可能是完整 Git 仓库。只在确认这是正在使用的技能副本、仓库根与路径一致、`origin` 为本项目官方地址、分支为 `main`、工作区干净时，在外层核对远端 `main`。有更新就只做 `git pull --ff-only origin main`，随后核实本地提交与远端一致，并在内层重读 `SKILL.md`。远端查询失败按下文重试，保留本地改动，不重置、不强推、不另装同名副本。普通技能安装沿用下方更新流程。

## 1　脚本失败时至少尝试两次

运行 `python -B -X utf8 scripts/update_skill.py`。成功即停。首次失败等 2 秒再试一次，每次重新查询分支。正常运行一次已包含这两次机会。旧版或启动故障若只执行了一次，先核对安装目录和 Python 命令，再补一次。不要把只读的 `--check`、上次的版本记录、离线自检或下载开始当成更新成功。

脚本成功后重新读取安装目录的 `SKILL.md` 和所需指南，继续当前任务。两次没有成功就由 agent 立即执行下节，不能直接沿用旧版，也不用让制作人帮忙更新。

## 2　独立取得远端提交，核对本机

用 Git 直接查询公开分支，取精确匹配 `refs/heads/main` 的 40 位小写十六进制提交号。下文的 `REVISION` 由 agent 替换为这个值。`TEMP_REPO` 和 `TEMP_ZIP` 分别替换为本次临时目录内全新的绝对路径，ZIP 放在仓库外。路径含空格时保留引号。

```sh
git ls-remote --exit-code --refs https://github.com/LxuanxiaoL/nju-wechat-designer.git refs/heads/main
python -B -X utf8 scripts/recover_update.py REVISION
```

若 Git 查询超时、返回 504 或无法使用，可直接用当前获准的网页读取工具查看 `https://api.github.com/repos/LxuanxiaoL/nju-wechat-designer/commits/main`，只取响应 JSON 顶层 `sha` 的完整 40 位小写十六进制值，不取父提交或目录树编号。先用它执行上述 `recover_update.py REVISION`，需要拉取时再按下节处理。

第二条命令只读本机。退出码 0 表示提交号、发行清单和逐文件校验都一致，可继续。退出码 2 表示应独立拉取。比对工具无法运行、缓存不完整、版本不明时也要尝试拉取。不要只看本机 Git 分支或时间戳。

## 3　需要更新或无法确认时，自行拉取

在独立的临时目录运行以下命令。即使上一步查询失败，也可直接尝试浅克隆并从新克隆的 `main` 确认提交号。不要在安装目录执行 `git pull`，不要重置用户工作区。

```sh
git clone --bare --depth 1 --single-branch --branch main --no-tags https://github.com/LxuanxiaoL/nju-wechat-designer.git "TEMP_REPO"
git -C "TEMP_REPO" rev-parse --verify refs/heads/main
```

核实克隆的提交与远端一致。若分支已前进，重新查远端，以重新确认的提交为准。将下一条命令中的两处 `REVISION` 都替换成这个完整提交号，不能用缩写或 `HEAD`。用 Git 直接写 ZIP，避免经终端传输二进制。

```sh
git -C "TEMP_REPO" archive --format=zip --prefix=nju-wechat-designer-REVISION/ --output="TEMP_ZIP" REVISION -- skills/nju-wechat-designer
python -B -X utf8 scripts/recover_update.py REVISION --archive "TEMP_ZIP"
```

- Git 不可用或克隆受阻时，agent 可以从 GitHub 的仓库接口独立读取 `https://api.github.com/repos/LxuanxiaoL/nju-wechat-designer/commits/main` 的 `sha`，再取 `https://codeload.github.com/LxuanxiaoL/nju-wechat-designer/zip/REVISION`。也可用可用的 GitHub 连接器。只使用同一仓库、同一提交的发行文件。
- 恢复工具不访问网络。它核对提交号、路径和发行清单，先在临时目录自检，保留自定义文件，冲突时停写，写入失败时回滚。若本机工具缺失或损坏，先在独立目录核对从目标提交取得的清单和文件，按同样的保护措施修复安装。不要执行来源不明的脚本或覆盖冲突文件。
- 确认应用成功后，在安装目录执行 `python -B -X utf8 scripts/selfcheck.py`，重新读取新版指令并继续。独立取回的文件已经与本机全部一致时，不用重复写入。只清理本次创建的临时文件。

对于只允许界面导入的 WorkBuddy 环境，使用刚核实提交的完整技能目录，运行 `python -B -X utf8 scripts/install.py workbuddy --zip "新目录中的文件名.zip"`，输出到已有的可写目录。先检查本地编辑冲突，保留原文件。须在「添加技能 → 上传技能」实际导入、确认启用并核对副本后才算更新。若客户端无法完成安装，按下节处理。不要把整仓库 ZIP 当作技能包。

## 4　最后才允许使用本机版本

只有自动尝试和 agent 独立核对、拉取或应用都未能完成，才可退回本机。先运行 `python -B -X utf8 scripts/selfcheck.py`。通过后，简短说明自动重试和独立恢复分别卡在哪里、本机可确认的版本或版本未知，然后用可用本机版继续。不得声称已更新。若本机自检也失败，暂停依赖该 Skill 的工作，说明失败项。下次调用重新尝试更新。
