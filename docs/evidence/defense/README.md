# 新版答辩截图素材（PPT 5 分钟）

这些图片由 `tools/generate_defense_screenshots.py` 从当前仓库源码和真实命令输出生成，用于 `docs/15_答辩PPT_5分钟.pptx`。

| 文件 | 内容 | 来源 |
|---|---|---|
| `code_structure.png` | 客户端/后端/AI 的调用结构 | 当前仓库文件名与调用链 |
| `create_transaction.png` | `create_reservation` 幂等与写事务 | `backend/reservation_service.py:925-957` |
| `slot_guard.png` | 维护、占用槽、主记录与唯一约束 | `backend/reservation_service.py:958-997` |
| `checkin.png` | 签到窗口、凭证、条件更新 | `backend/reservation_service.py:1172-1206` |
| `create_reservation.png` | 整个片段复核图 | `backend/reservation_service.py:925-997` |
| `ai_code.png` | HttpAICaller 白名单请求与响应边界 | `backend/reservation_service.py:255-288` |
| `tests_backend.png` | 45 项后端测试的真实输出节选 | 本次实际运行 `unittest` |
| `tests_defense_demo.png` | 11 项边界演示的真实输出 | 本次实际运行 `tools/defense_demo.py` |
| `tests_client.png` | 26 Node、12 联调、5 辅助测试汇总 | 本次实际运行 `validate_miniprogram.py` |
| `parameter-perturbation.diff` | 参数扰动准备补丁（20 分钟等） | 当前源码差异 |

## 使用边界

- `tests_backend.png` 和 `tests_client.png` 的标题标明“节选”，正文只显示实际输出中的关键行和最终汇总，未把未运行的测试写成通过。
- `code_structure.png` 是依据当前文件/函数生成的视觉截图，不是 IDE 原始屏幕截图；代码截图均标明真实文件与行号。
- 当前线上限制仍为测试号/无云服务器；手机演示以当前 DevTools 预览二维码和 Mock 页面为主，不声称正式体验版或生产部署完成。

重新生成：

```powershell
py -3 tools/generate_defense_screenshots.py
```
