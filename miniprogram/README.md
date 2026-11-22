# 智约微信小程序

本目录是可导入微信开发者工具的原生小程序工程，包含学生端 6 页。AppID 已由用户提供；默认 `mock` 仅用于本地演示，不代表已接入正式后端、已发布或已能在微信搜索到。

## 页面

| 页面 | 路由 | 功能 |
|---|---|---|
| MP-01 | `pages/search/index` | 空档查询、AI 候选与普通筛选降级 |
| MP-02 | `pages/booking/index` | 预约信息、规则预检、提交与错误反馈 |
| MP-03 | `pages/checkin/index` | 微信扫码／手动演示码、签到窗口校验 |
| MP-04 | `pages/reservations/index` | 本人预约、状态筛选与操作入口 |
| MP-05 | `pages/actions/index` | 开始前取消、48 小时爽约申诉 |
| MP-06 | `pages/credit/index` | 信用分、滚动爽约次数、停权与变动记录 |

## 导入与演示

1. 打开微信开发者工具，选择“导入项目”，目录选择本 `miniprogram/`。
2. 当前 `project.config.json` 使用用户于 2026-11-22 确认的 AppID `wx26eccdf74c0a2424`。上传前仍须在公众平台核对主体、类目、权限和版本，不得把本地 Mock 当成正式服务。
3. 保持 `config/index.js` 中 `mode: 'mock'`，编译即可浏览。开发阶段的 `urlCheck: false` 只用于本地，不是发布配置。
4. 可测试“明天下午三点，两个人，安静一点”；Mock 是确定性关键词解析，不声称接入大模型。
5. 手动签到演示码为 `ZHIYUE:V01:demo`，但演示预约在未来时会按规则返回 `CHECKIN_NOT_OPEN`，这是正确行为。

## 切换正式接口

- 将 `mode` 改为 `rest`，把 `apiBaseUrl` 改为本组已备案并加入小程序合法域名的 HTTPS 地址。
- 服务端必须实现 `docs/miniprogram-api-contract.md` 中的登录、场地、空档、预约、签到、申诉、信用和 AI 接口。
- `utils/request.js` 使用 `wx.login` 换取 Bearer token；前端不接受客户端传入的角色或数据范围。
- 所有可约性、权限、停权、冲突和状态结论均由服务端决定；前端规则只做预检。
- 完整上传、审核、发布和搜索步骤见 `docs/微信小程序发布与搜索.md`。

## 测试

需要 Node.js 18 或更高版本：

```bash
node --test tests/*.test.js
```

测试覆盖时间粒度、120 分钟上限、168 小时窗口、半开区间、签到与自动爽约，以及 Mock 下单、冲突、取消、申诉、信用和 AI 候选；另有 8 个 REST 客户端契约测试覆盖 accessToken、分页、幂等键、qrPayload、信用和 AI query。它们不替代微信开发者工具编译、iOS/Android 真机和服务端 22 条完整验收。
