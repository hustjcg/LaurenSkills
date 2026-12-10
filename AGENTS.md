# 仓库协作规则

## 合入后更新 Skill 安装包

每次将 PR 合入 `main` 后，从远端获取合入后的 `main`，在该版本的干净检出中重新构建全部 Skill 安装包。打包脚本从 Git 暂存区读取源码，因此应先确认暂存区与合入提交一致。

在仓库根目录运行以下命令。第一条使用仓库的打包函数，为每个已跟踪的 Skill 生成 `packages/<技能名>.zip`；第二条核对包清单及包内每个文件的内容。

单入口迁移后的首次发布同步中，用新主包替换旧主包，并在同一发布 PR 移除已转为参考模块的五个独立 ZIP，使发布目录与当前入口清单一致。源码 PR 的整包提测按 README 在单独的输出目录构建。

```sh
python -B -c "import sys; sys.path.insert(0, 'scripts'); import skill_packages as p; [p.rebuild(p.ROOT / 'packages' / (name + '.zip'), p.source_files(name)) for name in p.skill_names()]"
python scripts/skill_packages.py
git status --short -- packages/
```

- 校验失败时，定位并修复报错的包，再运行全量校验。
- `packages/` 有差异时，将需要更新的安装包通过 PR 提交，等必需检查通过后合入。回读远端 `main`，确认其安装包与重建结果一致。
- 全部一致时，无需重复上传或创建空提交。交付时记录核验的 `main` 提交、包数量和同步结果。
