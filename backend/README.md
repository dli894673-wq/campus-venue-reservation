# 后端说明

- `app.py`：Python 标准库原型预览服务，提供 `/api/health` 和 `/api/rules`。
- `venue_rules.py`：六项核心规则的参考实现，包含半开区间、粒度、时长、窗口、签到和自动爽约判断。
- `test_venue_rules.py`：规则冒烟单元测试。

在仓库根目录运行：

```powershell
py -3 -m unittest discover -s backend -p "test_*.py" -v
py -3 backend/app.py --port 8000
```

本目录不是完整业务后端。账号鉴权、数据库事务、权限过滤、审批和并发排除约束须在后续功能分支实现，并以需求说明书中的 22 条验收用例验收。
