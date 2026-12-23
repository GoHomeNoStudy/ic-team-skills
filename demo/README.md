# 演示 Hub（Demo Hub）

`demo/hub/` 是 **本地生成** 的完整演示环境，包含真实的 Git 仓库、`worktree`、分支/标签、运行记录与本地私有依赖。它**不纳入 Git 版本控制**，原因：

- 内含嵌套 Git 仓库（`main-repo/.git`、`local-repos/*/.git`、worktree 的 `.git` 指针），无法作为普通文件直接提交；
- registry/config 与 worktree 元数据包含本机绝对路径，换机器会失效；
- 任何平台都可用生成器在数秒内重建，且与当前工具版本保持一致。

## 生成

环境要求：Python 3.10+、本机可用的 `git`（放在 PATH 中）。

```bash
# 在仓库根目录执行；默认输出 demo/hub/
python tools/build_demo.py

# 或指定其他目录
python tools/build_demo.py path/to/demo-hub
```

> 注意：目标目录若已存在会先被删除并重建；不要在 `demo/hub/` 中保存需要保留的手工修改。

## 查看

```bash
python tools/run_ic_team_viewer.py demo/hub
# 或
python -m tools.ic_team_viewer demo/hub
```

也可以不手动生成，直接运行：

```bash
python tools/run_ic_team_viewer.py --demo
```

`--demo` 默认生成到系统临时目录下的 `ic_team_viewer_demo_hub`，并在生成后打开查看器。

## 场景覆盖

演示数据包含 6 个团队，覆盖：

- 已合入 / 已关闭（merged / closed）；
- 等待 H0 / H1 人工决策；
- 进行中（Phase 2 并行设计验证）；
- 已终止（archive）；
- 已被新 cycle 取代（superseded）；
- 新 cycle（waiting human，尚未打 tag）。

同时演示 manifest 快照、gate 决策、轮次台账与升级记录、关键事项推导、交付物预览、Git 快照/标签与本地私有依赖锁定。

界面截图见 [`docs/screenshots/`](../docs/screenshots/)。
