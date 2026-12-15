# 数据库归档导出说明

- `zhiyue-demo.sql`：由当前 `ReservationService` 实际建表并执行 `seed_development_data()` 后，使用 SQLite `iterdump()` 得到的文本导出。
- `zhiyue-demo.manifest.json`：导出时间、SHA-256 和逐表计数，机器可核验。
- 重新生成：`py -3 tools/export_database.py`。

## 真实内容

该文件是 **SQLite 本地开发归档**，包含建表语句、索引、外键和开发种子数据，不包含 AppSecret、HMAC 密钥、真实 token、密码或生产数据。当前种子有 3 个用户、2 个场地、1 个维护窗口，预约历史为 0 条；这不是完成版云端初始化数据，也不满足“至少 3 个场地、5 个时段规则、10 条历史预约”的生产演示要求。未达到的部分必须如实保留，不能用测试临时数据或伪造记录填充。

## 恢复方法

在隔离的临时目录中恢复文本 SQL，再使用 SQLite 检查计数：

```powershell
py -3 -c "import sqlite3; c=sqlite3.connect('restored.sqlite3'); c.executescript(open('database/export/zhiyue-demo.sql',encoding='utf-8').read()); print(c.execute('select count(*) from users').fetchone()); c.close()"
```

若部署目标要求云 MySQL，必须完成 MySQL 适配和迁移后重新导出 `mysqldump`，不能把本文件改名为 MySQL 背靠背提交。
