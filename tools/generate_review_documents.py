# -*- coding: utf-8 -*-
"""Generate honest Chinese review workbooks for online acceptance and deployment.

Real evidence is separated from screenshot placeholders. This script never marks
cloud deployment, certificate, backup, object storage or non-member access as done.
"""
from pathlib import Path
import json

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EVIDENCE = DOCS / "evidence"
PLACEHOLDERS = EVIDENCE / "placeholders"
PREVIEW_QR = EVIDENCE / "miniprogram-preview-0.1.0.png"
GITHUB = "https://github.com/dli894673-wq/campus-venue-reservation"
BLUE = "1F4E78"
LIGHT_BLUE = "D9EAF7"
LIGHT_ORANGE = "FFF2CC"
LIGHT_RED = "FCE4D6"


def font(run, size=10.5, bold=False, color=None):
    run.font.name = "Microsoft YaHei"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(cell, color):
    tc_pr = cell._tc.get_or_add_tcPr()
    node = tc_pr.find(qn("w:shd"))
    if node is None:
        node = OxmlElement("w:shd")
        tc_pr.append(node)
    node.set(qn("w:fill"), color)


def new_document(title, subject):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin, section.bottom_margin = Cm(1.8), Cm(1.8)
    section.left_margin, section.right_margin = Cm(1.8), Cm(1.8)
    for style_name in ("Normal", "Body Text"):
        style = doc.styles[style_name]
        style.font.name = "Microsoft YaHei"
        style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(10.5)
    for name, size, color in (("Title", 26, BLUE), ("Heading 1", 17, BLUE), ("Heading 2", 13, BLUE)):
        style = doc.styles[name]
        style.font.name = "Microsoft YaHei"
        style._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
    doc.core_properties.title = title
    doc.core_properties.subject = subject
    doc.core_properties.author = "第10086组"
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    font(footer.add_run("第10086组｜审查工作稿｜真实证据与待补证据分栏管理"), 8, color="666666")
    return doc


def cover(doc, title, subtitle):
    doc.add_paragraph("专业基础实践 · 课程项目", style="Subtitle")
    doc.add_heading(title, 0)
    p = doc.add_paragraph()
    font(p.add_run(subtitle), 13, True, BLUE)
    doc.add_paragraph("任课教师：惠勇｜计算机学院软件工程｜软件工程A班｜第10086组")
    doc.add_paragraph("编制日期：2026-12-10")
    table = add_table(doc, ["审查口径", "说明"], [[
        "当前文档性质", "审查工作稿；已有真实证据与未完成事项并列展示，不代表全部上线验收通过。"
    ], [
        "禁止替代", "本机地址、Mock、开发预览二维码和截图占位框不得冒充生产 URL、体验版二维码或云端截图。"
    ]])
    doc.add_paragraph(f"公开源码仓库：{GITHUB}")
    doc.add_page_break()


def add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.autofit = False
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.text = str(header)
        shade(cell, BLUE)
        for run in cell.paragraphs[0].runs:
            font(run, 9, True, "FFFFFF")
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = str(value)
            for paragraph in cells[index].paragraphs:
                for run in paragraph.runs:
                    font(run, 9)
            text = str(value)
            if any(word in text for word in ("未", "待", "阻塞", "未通过")):
                shade(cells[index], LIGHT_ORANGE)
    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Cm(width)
    doc.add_paragraph()
    return table


def bullets(doc, items):
    for item in items:
        doc.add_paragraph(item, style="List Bullet")


def numbered(doc, items):
    for item in items:
        doc.add_paragraph(item, style="List Number")


def code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(6)
    shade_paragraph = OxmlElement("w:shd")
    shade_paragraph.set(qn("w:fill"), "F3F4F6")
    p._p.get_or_add_pPr().append(shade_paragraph)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(8)


def placeholder_image(key, title, reason):
    PLACEHOLDERS.mkdir(parents=True, exist_ok=True)
    path = PLACEHOLDERS / f"NOT-EVIDENCE-{key}.png"
    image = Image.new("RGB", (1400, 760), "#F8FAFC")
    draw = ImageDraw.Draw(image)
    regular = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 32)
    large = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 54)
    small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 25)
    draw.rectangle((8, 8, 1392, 752), outline="#C2410C", width=8)
    draw.rectangle((30, 30, 1370, 150), fill="#FFF2CC")
    draw.text((70, 55), "待补真实截图（非验收证据）", font=large, fill="#9A3412")
    draw.text((70, 200), title, font=regular, fill="#1F2937")
    draw.multiline_text((70, 285), reason, font=regular, fill="#4B5563", spacing=18)
    draw.multiline_text(
        (70, 550),
        "替换要求：截图须来自实际云控制台／服务器／浏览器，包含可核对的地址、\n状态或时间；替换后删除本占位图片，不得编辑图片伪造通过结果。",
        font=small, fill="#6B7280", spacing=12,
    )
    image.save(path)
    return path


def add_image(doc, path, caption, width=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    font(cap.add_run(caption), 9, True, "9A3412" if "待补" in caption or "非体验版" in caption else BLUE)


def build_online_record(placeholders):
    doc = new_document("智约上线记录单", "六项任务、线上地址、演示账号、初始化数据与截图证据")
    cover(doc, "「智约」上线记录单", "六项任务逐项核对 · 真实截图附录 · 审查工作稿")

    doc.add_heading("1. 线上地址与审查导航", 1)
    add_table(doc, ["项目", "当前填写", "审查结论"], [
        ["管理后台 URL", "未部署；不得填写 127.0.0.1 作为线上地址", "待完成"],
        ["小程序体验版", "用户已确认将开发版本 0.1.0 设为体验版", "体验版二维码待下载"],
        ["开发预览二维码", "docs/evidence/miniprogram-preview-0.1.0.png", "真实存在，但不是体验版"],
        ["源码仓库", GITHUB, "公开仓库已创建并推送"],
        ["生产后端／数据库", "无云服务器；当前为本地 SQLite 原型", "未上线"],
    ], [3.2, 9.4, 4.2])

    doc.add_heading("2. 三角色演示账号", 1)
    doc.add_paragraph("以下账号必须在正式环境实际可用。当前本地 dev 登录码不是生产账号密码，因此不伪造用户名或密码。")
    add_table(doc, ["角色", "演示账号", "密码", "权限检查", "状态"], [
        ["学生 STUDENT", "待正式环境创建", "待写入私下提交版", "本人预约、签到、取消、申诉、信用", "未创建"],
        ["场地管理员 VENUE_ADMIN", "待正式环境创建", "待写入私下提交版", "授权场地审批、驳回、二维码签发", "未创建"],
        ["学院管理员 COLLEGE_ADMIN", "待正式环境创建", "待写入私下提交版", "学院范围管理与审计", "未创建"],
    ])
    bullets(doc, [
        "评审期间固定账号和密码，不得修改；密码不得提交到公开 GitHub。",
        "私下提交的最终记录单可填写真实密码；公开版本保留 <PASSWORD> 占位符。",
        "验收时分别执行登录、越权拒绝和退出登录，不只检查账号存在于数据库。",
    ])

    doc.add_heading("3. 六项任务逐项勾选", 1)
    add_table(doc, ["任务", "已完成的真实事项", "未完成／风险", "当前勾选"], [
        ["1. 微信小程序", "CLI 登录、项目打开、0.1.0 上传成功（65,382 字节）；用户确认设为体验版", "体验版二维码未归档；非成员扫开发预览码无权限；生产功能未完成；审核未提交", "[ ]"],
        ["2. 域名与证书", "无；本项按作业说明可在无条件时豁免", "备案域名、HTTPS、证书有效期和微信白名单均未配置", "[ ]"],
        ["3. 后端服务", "本地 REST/SQLite 自动测试通过", "没有云服务器或云托管；未部署", "[ ]"],
        ["4. 云数据库", "当前 SQLite 表结构和事务已有文档", "MySQL 未部署，当前代码也未完成 MySQL 适配；无备份恢复证据", "[ ]"],
        ["5. 管理后台", "已有六模块低保真原型和管理员审批 API", "无生产管理前端构建；Nginx、同域 /api 和子路由刷新未实测", "[ ]"],
        ["6. 对象存储", "无真实对象存储上传记录", "签到照片／场地图片上传、访问 URL 和数据库仅存元数据均未验收", "[ ]"],
    ], [2.8, 6.2, 6.4, 1.5])

    doc.add_heading("4. 初始化数据核对", 1)
    add_table(doc, ["数据类别", "最低要求", "当前实际", "审查结论"], [
        ["场地", "至少 3 个", "本地开发种子 2 个：创新研讨室、共享实验室", "未达到"],
        ["时段规则", "至少 5 个", "冻结规则参数已有，但没有 5 条可审查的生产时段规则初始化记录", "未达到"],
        ["历史预约", "至少 10 条", "生产库未建立；本地测试临时数据不等于交付初始化数据", "未达到"],
        ["演示页面", "页面非空且各状态可演示", "Mock 有演示数据，但不能代替云端初始化", "待云端验收"],
    ])
    bullets(doc, [
        "建议历史预约覆盖 PENDING、APPROVED、CHECKED_IN、COMPLETED、CANCELLED、REJECTED、NO_SHOW。",
        "初始化脚本必须可重复执行且不会重复占用；历史预约与当前占用应区分。",
        "最终应附初始化命令输出、数据库计数查询和三个角色登录后的页面截图。",
    ])

    doc.add_heading("5. 真实证据：开发预览二维码", 1)
    if PREVIEW_QR.is_file():
        add_image(doc, PREVIEW_QR, "图 1　真实开发预览二维码（非体验版；非项目成员无权限）", 7.5)
    code(doc, 'CLI 结果：upload 成功；version=0.1.0；TOTAL=65382 bytes。\n原始输出：docs/evidence/miniprogram-upload-0.1.0.json')
    doc.add_paragraph("首次扫码记录：非本组成员扫描开发预览码，微信提示无权限。该结果只记录预览权限限制，不作为体验版失败或通过结论。")

    doc.add_heading("6. 关键截图附录", 1)
    captions = {
        "certificate": "图 2　待补：HTTPS 证书与浏览器锁标志",
        "whitelist": "图 3　待补：小程序合法域名白名单",
        "backup": "图 4　待补：MySQL 备份与恢复验证",
        "nginx": "图 5　待补：Nginx 配置、/api 反代和子路由刷新",
        "storage": "图 6　待补：对象存储上传成功及可访问 URL",
        "experience": "图 7　待补：体验版二维码与非本组成员扫码结果",
    }
    for key in ("certificate", "whitelist", "backup", "nginx", "storage", "experience"):
        add_image(doc, placeholders[key], captions[key])

    doc.add_heading("7. 审查签字与结论", 1)
    add_table(doc, ["审查人", "审查日期", "实际抽测项目", "结论／签字"], [
        ["", "", "", ""], ["", "", "", ""],
    ])
    doc.add_paragraph("说明：只有真实证据齐全、线上复测通过的项目才能在最终版勾选。所有占位框必须替换或明确列为未完成。")
    output = DOCS / "09_上线记录单.docx"
    doc.save(output)
    return output


def build_deployment_record():
    doc = new_document("智约部署与初始化数据记录", "空服务器操作单、环境变量、Nginx、备份恢复与初始化验收")
    cover(doc, "部署与初始化数据记录", "从空服务器到可访问 · 环境变量占位符 · 待实测工作稿")

    doc.add_heading("1. 当前可复现与生产边界", 1)
    add_table(doc, ["范围", "当前真实状态", "能否作为生产验收"], [
        ["本地 REST 后端", "Python 标准库 + SQLite；45 项后端测试通过", "不能替代云部署"],
        ["小程序客户端", "六页原生工程；开发版本 0.1.0 上传成功", "不能替代体验版非成员验收"],
        ["管理后台", "目前为低保真原型展示，不是生产管理前端", "不能"],
        ["MySQL", "当前代码未适配，云端实例未创建", "不能"],
        ["对象存储", "未实现真实上传", "不能"],
    ])
    doc.add_paragraph("本记录提供可执行的目标操作单和审查位置，但当前不是“已部署完成”的证明。MySQL、生产管理前端和对象存储适配完成前，不应把目标命令写成已经跑通。")

    doc.add_heading("2. 空服务器与账号准备", 1)
    add_table(doc, ["资源", "建议配置", "实际填写"], [
        ["云服务器", "Ubuntu 24.04 LTS；2 vCPU／2 GiB 起；公网 IP；安全组仅按需开放 22／80／443", "待填写"],
        ["MySQL", "MySQL 8.0，独立业务账号，禁止 root 远程登录", "待填写"],
        ["域名与证书", "按课程豁免条款；若启用则完成备案、DNS 和受信任证书", "待填写／不适用须说明"],
        ["对象存储", "COS／OSS 等私有桶；服务端签名上传；返回受控 URL", "待填写"],
        ["正式小程序", "已注册主体；当前用户具有开发／上传／版本管理权限", "待核对"],
    ])
    numbered(doc, [
        "在云控制台创建服务器并记录公网 IP，密码或私钥只保存在本机。",
        "使用 SSH 连接服务器，创建非 root 部署用户并更新操作系统。",
        "安装 Nginx、MySQL、Python 和证书工具；数据库不暴露公网 3306。",
        "完成代码适配后克隆仓库、创建环境变量文件、执行迁移与初始化。",
        "配置 systemd、Nginx、HTTPS 和对象存储，再逐项执行验收命令并截图。",
    ])
    code(doc, "sudo apt update\nsudo apt install -y python3 python3-venv nginx mysql-server certbot python3-certbot-nginx\nsudo install -d -m 750 /opt/zhiyue /var/lib/zhiyue /var/www/zhiyue-admin\n# 实际执行日期、公网 IP 和命令输出须写入最终记录。")

    doc.add_heading("3. 环境变量清单（公开版只用占位符）", 1)
    add_table(doc, ["变量", "用途", "公开示例／状态"], [
        ["RESERVATION_DATABASE", "当前 SQLite 文件路径", "/var/lib/zhiyue/reservation.sqlite3；不满足 MySQL 要求"],
        ["RESERVATION_TOKEN_TTL_SECONDS", "Bearer token 有效期", "7200"],
        ["RESERVATION_ALLOW_DEV_LOGIN", "本地开发登录", "生产必须为 0"],
        ["WECHAT_APPID", "正式小程序 AppID", "<WECHAT_APPID>"],
        ["WECHAT_APPSECRET", "code2session", "<WECHAT_APPSECRET>，不得提交真实值"],
        ["QR_HMAC_SECRET", "动态二维码签名", "<至少32字节随机密钥>"],
        ["IDEMPOTENCY_HMAC_SECRET", "幂等请求摘要", "<至少32字节独立随机密钥>"],
        ["AI_SERVICE_URL", "可选 AI HTTP 适配器", "<AI_SERVICE_URL>；留空走规则降级"],
        ["AI_SERVICE_API_KEY", "AI 服务密钥", "<AI_SERVICE_API_KEY>"],
        ["MYSQL_DSN（目标）", "MySQL 连接", "待代码适配；当前后端不识别此变量"],
        ["OBJECT_STORAGE_*（目标）", "对象存储桶、地域和密钥", "待实现；不得提交 SecretId／SecretKey"],
    ], [5.2, 5.0, 6.6])
    code(doc, "sudo chmod 600 /etc/zhiyue.env\n# 审查时截图只显示变量名和占位符，不显示密码、私钥或 token。")

    doc.add_heading("4. 当前本地验证命令（已验证范围）", 1)
    code(doc, "py -3 -m unittest discover -s backend -p \"test_*.py\" -v\npy -3 tools/test_miniprogram_rest_integration.py\npy -3 tools/validate_miniprogram.py\npy -3 tools/validate_assignment.py")
    doc.add_paragraph("这些命令验证本地代码与文档，不访问云数据库，也不证明线上部署成功。")

    doc.add_heading("5. MySQL 初始化、备份与恢复（待适配后实测）", 1)
    code(doc, "sudo mysql\nCREATE DATABASE zhiyue CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;\nCREATE USER 'zhiyue'@'localhost' IDENTIFIED BY '<MYSQL_PASSWORD>';\nGRANT SELECT,INSERT,UPDATE,DELETE,CREATE,INDEX,ALTER,REFERENCES ON zhiyue.* TO 'zhiyue'@'localhost';\n\nmysqldump -u zhiyue -p --single-transaction --routines --triggers zhiyue > backup.sql\nmysql -u zhiyue -p zhiyue < backup.sql")
    bullets(doc, [
        "先在隔离的恢复库验证备份，不能覆盖唯一生产库后再宣称成功。",
        "备份截图应包含文件时间、大小和恢复后的表计数；隐藏密码。",
        "MySQL 唯一占用键、事务隔离和外键必须重新做并发测试，不能直接沿用 SQLite 结论。",
    ])

    doc.add_heading("6. 管理后台与 Nginx 目标配置", 1)
    doc.add_paragraph("以下配置体现同域和子路由回退要求；只有管理前端实际构建到 /var/www/zhiyue-admin 后才可验收。")
    code(doc, "server {\n    listen 80;\n    server_name <DOMAIN_OR_PUBLIC_IP>;\n    root /var/www/zhiyue-admin;\n    index index.html;\n\n    location / {\n        try_files $uri $uri/ /index.html;\n    }\n\n    location /api/ {\n        proxy_pass http://127.0.0.1:8001;\n        proxy_set_header Host $host;\n        proxy_set_header X-Forwarded-Proto $scheme;\n        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;\n    }\n}\n\nsudo nginx -t && sudo systemctl reload nginx\ncurl -i https://<DOMAIN>/api/venues\ncurl -I https://<DOMAIN>/reservations")
    doc.add_paragraph("验收时打开管理后台子路由后按 F5，不能返回 404；浏览器 Network 中 API 必须与管理后台同域，不能出现 CORS 错误。")

    doc.add_heading("7. HTTPS、白名单与对象存储（待实际执行）", 1)
    code(doc, "sudo certbot --nginx -d <DOMAIN>\nsudo certbot renew --dry-run\n# 微信公众平台：开发管理 → 服务器域名 → request 合法域名\n# 上传签到照片／场地图片后保存对象 key 和受控 URL，数据库不保存二进制。")
    bullets(doc, [
        "证书截图须包含域名、颁发者和有效期；白名单截图须包含同一 HTTPS 域名。",
        "对象存储默认私有，优先短时签名 URL；若使用公开 URL，须说明审查期和敏感数据风险。",
        "不得把 Base64 图片或 BLOB 存入 MySQL 冒充对象存储。",
    ])

    doc.add_heading("8. 初始化数据与三角色验收记录", 1)
    add_table(doc, ["验收项", "预期", "实际命令／截图编号", "结果"], [
        ["场地计数", "COUNT(*) >= 3", "待填写 SQL 输出和截图", "[ ]"],
        ["时段规则计数", "至少 5 条明确规则", "待填写 SQL 输出和截图", "[ ]"],
        ["历史预约计数", "COUNT(*) >= 10，覆盖各状态", "待填写 SQL 输出和截图", "[ ]"],
        ["学生账号", "登录、本人数据隔离、预约与签到", "待填写", "[ ]"],
        ["场地管理员", "授权范围内审批、驳回、签发二维码", "待填写", "[ ]"],
        ["学院管理员", "学院范围统计、审计与权限控制", "待填写", "[ ]"],
        ["备份恢复", "恢复到隔离库并核对计数", "待填写", "[ ]"],
        ["非本组成员", "添加体验成员后扫体验版二维码进入", "待填写", "[ ]"],
    ])

    doc.add_heading("9. 故障排查与回滚", 1)
    add_table(doc, ["现象", "检查", "处理"], [
        ["502 Bad Gateway", "后端进程、127.0.0.1:8001、Nginx error.log", "先恢复后端，再检查 proxy_pass"],
        ["子路由刷新 404", "try_files 是否包含 /index.html", "修正后 nginx -t 并 reload"],
        ["CORS", "浏览器实际请求域名与端口", "统一走管理后台同域 /api，不靠放开 * 掩盖"],
        ["MySQL 连接失败", "DSN、权限、监听地址、安全组", "仅允许本机或私网，不向公网开放 3306"],
        ["证书续期失败", "DNS、80/443、certbot 日志", "修复后执行 renew --dry-run"],
        ["图片无法访问", "桶权限、key、签名 URL 过期时间", "重新签发受控 URL，不提交存储密钥"],
    ])
    doc.add_paragraph("回滚前保留日志和数据库备份；回滚到上一版本后重新执行登录、预约、审批、签到和统计冒烟测试。")

    output = DOCS / "10_部署与初始化数据记录.docx"
    doc.save(output)
    return output


def validate_document(path, required_terms, minimum_images):
    doc = Document(path)
    chunks = [paragraph.text for paragraph in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            chunks.extend(cell.text for cell in row.cells)
    text = "\n".join(chunks)
    for term in required_terms:
        assert term in text, (path.name, term)
    assert len(doc.inline_shapes) >= minimum_images, (path.name, len(doc.inline_shapes))
    assert "结论：全部上线验收通过" not in text
    return {"file": path.name, "paragraphs": len(doc.paragraphs), "tables": len(doc.tables), "images": len(doc.inline_shapes)}


def main():
    if not PREVIEW_QR.is_file():
        raise FileNotFoundError(f"Missing real preview QR: {PREVIEW_QR}")
    placeholders = {
        "certificate": placeholder_image("certificate", "HTTPS 证书与有效期", "当前没有已备案域名和云端证书。\n最终截图应包含域名、颁发者、有效期及浏览器锁标志。"),
        "whitelist": placeholder_image("whitelist", "小程序合法域名白名单", "当前未完成合法域名配置。\n最终截图应来自微信公众平台，并与证书域名一致。"),
        "backup": placeholder_image("mysql-backup", "MySQL 备份与恢复", "当前没有云 MySQL。\n最终应附备份文件信息和隔离恢复后的表计数。"),
        "nginx": placeholder_image("nginx", "Nginx 同域与 /api 反代", "当前没有生产管理后台或 Nginx 部署。\n最终应附 nginx -t、配置文件及子路由刷新结果。"),
        "storage": placeholder_image("object-storage", "对象存储上传与 URL", "当前没有真实对象存储上传。\n最终应附对象 key、上传结果和受控访问 URL。"),
        "experience": placeholder_image("experience-qr", "体验版与非本组成员扫码", "当前仅有开发预览码，非成员扫描提示无权限。\n最终须添加体验成员并用真实体验版二维码复验。"),
    }
    online = build_online_record(placeholders)
    deployment = build_deployment_record()
    results = [
        validate_document(online, ["六项任务逐项勾选", "三角色演示账号", "开发预览二维码", "MySQL 备份", "非本组成员"], 7),
        validate_document(deployment, ["空服务器", "环境变量清单", "try_files", "mysqldump", "COUNT(*) >= 10"], 0),
    ]
    print(json.dumps({"documents": results, "visualInspection": "not performed"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
