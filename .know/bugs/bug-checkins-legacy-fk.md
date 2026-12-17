---
id: bug-checkins-legacy-fk
title: 打卡全量 500 根因：checkins 遗留外键指向已删 sub_goals
summary: r37 删除 SubGoal 模型并 DROP sub_goals 表，但 checkins 仍带 sub_goal_id 外键；sqlite foreign_keys=ON 下任何 INSERT INTO checkins 报 "no such table: main.sub_goals"，打卡 500「服务开小差了」
type: bug
project: challengePlanet
date: 2026-12-17
tags: [bug, fix, migration, sqlite]
scope: project
related: []
---

# 打卡全量 500 根因：checkins 遗留外键指向已删 sub_goals

报错现象: 用户打开星轨挑战后打卡/记录报「服务开小差了」；journal 连续 500，异常 `sqlite3.OperationalError: no such table: main.sub_goals`，语句为 `INSERT INTO checkins (...)`；/health 与页面 200 全绿，仅写路径崩。

根因分析: r37 幽灵面根治把 SubGoal 模型删除、`_drop_orphan_tables` 每次启动 DROP `sub_goals`，但 checkins 表建于模型删列之前，仍保留 `sub_goal_id INTEGER ... FOREIGN KEY(sub_goal_id) REFERENCES sub_goals(id)`。nexus `sqlite_pragma=True` 打开 `PRAGMA foreign_keys=ON`，父表不存在时 INSERT 触发 FK 解析直接报 no such table。SQLite 不能用 `ALTER TABLE DROP COLUMN` 删除被外键引用的列，所以单纯加 `_ensure_column` 式迁移无效。

修复方法: `run_migrations` 在弃表前新增 `_rebuild_checkins_drop_legacy_fk`——检测 checkins 是否仍有指向 `_ORPHAN_TABLES` 的外键；命中则改名旧表→删同名旧索引→按当前 `CheckIn.__table__` 重建→只回灌 `challenges` 父行存在的行→按真孤儿数（NOT EXISTS challenges）决定保留 `checkins_legacy_fk`（数据零丢失）或 DROP。部署走 update-code 原地更新，启动迁移自动完成。

防范: ① 删模型/弃表必须同批核对全库 `PRAGMA foreign_key_list`，凡指向弃表的列必须在弃表前重建；② SQLite 外键列删除走"改名-重建-回灌"而非 DROP COLUMN；③ 数据应用迁移必须幂等（二次启动无副作用）且孤儿行保留可回溯。

验证: 先在 prod 冷备份快照上跑两遍迁移（幂等、FK 只剩 challenges、68 行校验和一致、INSERT 探针通过），再 update-code 部署（pid 1816849→1817176），线上实拍：`sub_goal_id` 列 0 命中、68 行数据在位、`PRAGMA foreign_keys=ON` 事务内 INSERT 探针成功、/health 200、页面引用 nexus-ui v2.127.4。备份 `backups/cp_20261217_225856_pre_fkfix.db`。