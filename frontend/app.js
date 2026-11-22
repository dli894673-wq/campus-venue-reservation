const pages = [
  ["MP-01", "空档查询", "mobile", "筛选日期与场地，按 30 分钟展示空档、占用和维护状态。"],
  ["MP-02", "预约下单", "mobile", "确认场地、时段与用途，提交后生成 PENDING 订单。"],
  ["MP-03", "扫码签到", "mobile", "在有效签到窗口内扫描本场地动态二维码。"],
  ["MP-04", "我的预约", "mobile", "按状态查看本人预约，进入签到、取消或详情。"],
  ["MP-05", "取消与申诉", "mobile", "取消符合条件的预约，或发起爽约申诉。"],
  ["MP-06", "信用分", "mobile", "展示信用分、变动记录、有效爽约次数及停权状态。"],
  ["AD-01", "场地与时段", "admin", "维护授权场地的开放时间、状态和维护窗口。"],
  ["AD-02", "预约审批", "admin", "查看本场地订单及冲突校验结果，执行通过或驳回。"],
  ["AD-03", "用户与角色", "admin", "配置学院内账号、角色和场地授权，执行最小权限控制。"],
  ["AD-04", "爽约名单", "admin", "查看有效爽约、信用分、停权期限和申诉状态。"],
  ["AD-05", "利用率统计", "admin", "按权限范围查看利用率、完成率和爽约率。"],
  ["AD-06", "操作日志", "admin", "按数据范围查询审计事件，日志仅追加且敏感字段脱敏。"],
];
const gallery = document.querySelector("#gallery");
for (const [id, name, type, description] of pages) {
  const article = document.createElement("article");
  article.className = `card ${type}`;
  article.dataset.type = type;
  article.innerHTML = `<h2>${id} · ${name}</h2><p>${description}</p><img src="prototype/${id}.png" alt="${id} ${name}低保真原型" loading="lazy">`;
  gallery.appendChild(article);
}
document.querySelectorAll("[data-filter]").forEach((button) => {
  button.addEventListener("click", () => {
    document.querySelectorAll("[data-filter]").forEach((item) => item.classList.remove("active"));
    button.classList.add("active");
    const filter = button.dataset.filter;
    document.querySelectorAll(".card").forEach((card) => {
      card.classList.toggle("hidden", filter !== "all" && card.dataset.type !== filter);
    });
  });
});
