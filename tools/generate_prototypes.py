# -*- coding: utf-8 -*-
"""生成 6 张小程序和 4 张后台低保真原型图。"""
from pathlib import Path
import math
import shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "prototypes"
WEB_OUT = ROOT / "frontend" / "prototype"
OUT.mkdir(parents=True, exist_ok=True)
WEB_OUT.mkdir(parents=True, exist_ok=True)

FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
INK = "#1D2433"
MUTED = "#6D7688"
LINE = "#C9D0DE"
LIGHT = "#F3F5F9"
WHITE = "#FFFFFF"
ACCENT = "#4263EB"
ACCENT_LIGHT = "#EAF0FF"
DANGER = "#C94A4A"
SUCCESS = "#2E7D5B"
WARN = "#A66A14"


def f(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def txt(d, xy, value, size=28, color=INK, bold=False, anchor=None):
    d.text(xy, str(value), font=f(size, bold), fill=color, anchor=anchor)


def width(d, value, size=28, bold=False):
    box = d.textbbox((0, 0), str(value), font=f(size, bold))
    return box[2] - box[0]


def wrap(d, value, max_width, size=26, bold=False):
    lines, current = [], ""
    for ch in str(value):
        if ch == "\n":
            lines.append(current)
            current = ""
            continue
        candidate = current + ch
        if current and width(d, candidate, size, bold) > max_width:
            lines.append(current)
            current = ch
        else:
            current = candidate
    if current or not lines:
        lines.append(current)
    return lines


def paragraph(d, box, value, size=26, color=INK, bold=False, line_gap=10):
    x1, y1, x2, _ = box
    y = y1
    for line in wrap(d, value, x2 - x1, size, bold):
        txt(d, (x1, y), line, size, color, bold)
        y += size + line_gap
    return y


def box(d, xy, fill=WHITE, outline=LINE, radius=16, w=2):
    d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=w)


def button(d, xy, label, primary=True, size=27):
    fill = ACCENT if primary else WHITE
    color = WHITE if primary else INK
    outline = ACCENT if primary else LINE
    box(d, xy, fill, outline, 12, 2)
    x1, y1, x2, y2 = xy
    txt(d, ((x1+x2)/2, (y1+y2)/2-2), label, size, color, True, "mm")


def tag(d, x, y, label, color=ACCENT, bg=ACCENT_LIGHT, size=22):
    w = width(d, label, size, True) + 30
    box(d, (x, y, x+w, y+42), bg, bg, 20, 0)
    txt(d, (x+15, y+7), label, size, color, True)
    return w


def input_box(d, xy, label, value):
    x1, y1, x2, y2 = xy
    txt(d, (x1, y1), label, 24, MUTED)
    box(d, (x1, y1+38, x2, y2), WHITE, LINE, 10)
    txt(d, (x1+20, y1+55), value, 27, INK)
    txt(d, (x2-35, y1+55), "›", 32, MUTED)


def mobile_base(title, active=0):
    im = Image.new("RGB", (1000, 1500), LIGHT)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 1000, 104), fill=WHITE)
    txt(d, (48, 26), "9:41", 24, INK, True)
    txt(d, (500, 28), title, 34, INK, True, "ma")
    txt(d, (910, 26), "●  ▰", 22, MUTED, anchor="ma")
    d.line((0, 103, 1000, 103), fill=LINE, width=2)
    d.rectangle((0, 1370, 1000, 1500), fill=WHITE)
    d.line((0, 1370, 1000, 1370), fill=LINE, width=2)
    nav = ["空档", "预约", "信用", "我的"]
    for i, name in enumerate(nav):
        cx = 125 + i*250
        color = ACCENT if i == active else MUTED
        d.rounded_rectangle((cx-24, 1392, cx+24, 1408), radius=7, fill=color)
        txt(d, (cx, 1440), name, 25, color, i == active, "mm")
    return im, d


def mp01():
    im, d = mobile_base("空档查询", 0)
    input_box(d, (45, 132, 480, 238), "日期", "2026-11-23  周一")
    input_box(d, (520, 132, 955, 238), "场地", "研讨间 V01  ›")
    box(d, (45, 268, 955, 340), WHITE, LINE, 12)
    txt(d, (72, 290), "可容纳 8 人   |   开放时间 08:00—22:00", 26, INK)
    txt(d, (72, 365), "图例", 24, MUTED, True)
    for x, label, color, bg in [(150,"可预约",SUCCESS,"#EAF6F0"),(330,"已占用",MUTED,"#E9ECF1"),(510,"维护",WARN,"#FFF3DF"),(690,"已选",ACCENT,ACCENT_LIGHT)]:
        tag(d, x, 350, label, color, bg, 21)
    box(d, (45, 420, 955, 1035), WHITE, LINE, 16)
    txt(d, (72, 446), "选择开始与结束时间（30 分钟粒度）", 27, INK, True)
    times = ["08:00","08:30","09:00","09:30","10:00","10:30","11:00","11:30","12:00","12:30","13:00","13:30","14:00","14:30","15:00","15:30"]
    for i, t in enumerate(times):
        row, col = divmod(i, 4)
        x1 = 72 + col*215
        y1 = 515 + row*112
        x2, y2 = x1+190, y1+78
        if t in ("09:00","09:30"):
            fill, out, color, sub = ACCENT_LIGHT, ACCENT, ACCENT, "已选"
        elif t in ("10:00","10:30"):
            fill, out, color, sub = "#E9ECF1", LINE, MUTED, "已占用"
        elif t in ("13:00","13:30","14:00","14:30"):
            fill, out, color, sub = "#FFF3DF", "#E6C48B", WARN, "维护"
        else:
            fill, out, color, sub = WHITE, LINE, INK, "可约"
        box(d, (x1,y1,x2,y2), fill, out, 10)
        txt(d, ((x1+x2)/2,y1+20), t, 25, color, True, "ma")
        txt(d, ((x1+x2)/2,y1+51), sub, 19, color, anchor="ma")
    box(d, (45, 1065, 955, 1205), ACCENT_LIGHT, ACCENT, 14)
    txt(d, (72, 1090), "已选：09:00—10:00（60 分钟）", 29, ACCENT, True)
    txt(d, (72, 1140), "相邻间隔 0 分钟；单次最长 120 分钟", 24, MUTED)
    button(d, (45, 1240, 955, 1335), "去预约", True, 31)
    return im


def mp02():
    im, d = mobile_base("预约下单", 1)
    box(d, (45, 135, 955, 330), WHITE, LINE)
    txt(d, (72, 160), "研讨间 V01", 32, INK, True)
    txt(d, (72, 213), "2026-11-23  09:00—10:00", 30, ACCENT, True)
    txt(d, (72, 270), "时长 60 分钟  |  可容纳 8 人", 24, MUTED)
    input_box(d, (45, 365, 955, 475), "预约用途（必填）", "课程研讨｜数据库课程设计")
    input_box(d, (45, 505, 475, 615), "使用人数", "4 人")
    input_box(d, (515, 505, 955, 615), "联系电话", "138****2601")
    box(d, (45, 650, 955, 920), WHITE, LINE)
    txt(d, (72, 677), "规则确认", 29, INK, True)
    rules = ["30 分钟粒度，本次 60 分钟", "单次最长 120 分钟，当前未超限", "开始前均可取消；审批通过后待签到", "签到窗口：08:45—09:15（09:15 前）", "未按时签到将记爽约并扣 10 分"]
    for i, line in enumerate(rules):
        txt(d, (76, 735+i*36), "• " + line, 23, MUTED)
    box(d, (45, 952, 955, 1055), "#FFF8E9", "#E6C48B")
    paragraph(d, (70, 972, 930, 1040), "提交后状态为待审批；同一时段以服务端最终校验为准。", 24, WARN)
    d.rectangle((55, 1095, 85, 1125), fill=ACCENT)
    txt(d, (70, 1110), "✓", 23, WHITE, True, "mm")
    txt(d, (105, 1092), "我已阅读并同意预约规则", 26, INK)
    button(d, (45, 1180, 955, 1280), "提交预约", True, 31)
    txt(d, (500, 1320), "提交成功后将跳转“我的预约”", 22, MUTED, anchor="ma")
    return im


def mp03():
    im, d = mobile_base("扫码签到", 1)
    box(d, (45, 135, 955, 310), WHITE, LINE)
    tag(d, 72, 158, "已审批", SUCCESS, "#EAF6F0")
    txt(d, (72, 220), "研讨间 V01  |  10:00—11:00", 30, INK, True)
    txt(d, (72, 267), "可签到：09:45 ≤ 当前时间 < 10:15", 24, MUTED)
    box(d, (200, 350, 800, 950), WHITE, ACCENT, 22, 4)
    # 扫描框四角
    for x, y, sx, sy in [(240,400,1,1),(760,400,-1,1),(240,900,1,-1),(760,900,-1,-1)]:
        d.line((x,y,x+sx*95,y), fill=ACCENT, width=10)
        d.line((x,y,x,y+sy*95), fill=ACCENT, width=10)
    # 简化二维码占位
    for r in range(13):
        for c in range(13):
            if (r*c + r + 2*c) % 5 in (0,1) or (r in (1,2,10,11) and c in (1,2,10,11)):
                d.rectangle((365+c*22,520+r*22,382+c*22,537+r*22), fill=INK)
    txt(d, (500, 820), "将场地二维码放入框内", 28, MUTED, anchor="ma")
    box(d, (45, 990, 955, 1105), ACCENT_LIGHT, ACCENT)
    txt(d, (72, 1015), "当前 09:55，距离签到截止还有 20 分钟", 25, ACCENT, True)
    txt(d, (72, 1058), "仅本人、本场地、有效动态码可签到", 22, MUTED)
    button(d, (45, 1150, 955, 1250), "模拟扫码并签到", True, 30)
    button(d, (45, 1275, 955, 1345), "签到遇到问题？查看订单", False, 24)
    return im


def reservation_card(d, y, status, status_color, title, time, actions):
    box(d, (45, y, 955, y+260), WHITE, LINE)
    txt(d, (72,y+24), title, 29, INK, True)
    tag(d, 740, y+18, status, status_color, ACCENT_LIGHT if status_color==ACCENT else "#EAF6F0", 21)
    txt(d, (72,y+80), time, 27, INK)
    txt(d, (72,y+128), "用途：课程研讨  |  4 人", 23, MUTED)
    x = 520
    for label, primary in actions:
        w = 180 if len(label)<=4 else 220
        button(d, (x,y+180,x+w,y+235), label, primary, 22)
        x += w+20


def mp04():
    im, d = mobile_base("我的预约", 3)
    tabs = [("全部",True),("待审批",False),("已预约",False),("历史",False)]
    for i,(label,active) in enumerate(tabs):
        x=45+i*228
        box(d,(x,135,x+210,200),ACCENT_LIGHT if active else WHITE,ACCENT if active else LINE,10)
        txt(d,(x+105,166),label,25,ACCENT if active else MUTED,active,"mm")
    reservation_card(d,235,"待审批",WARN,"研讨间 V01","11-23  09:00—10:00",[("取消",False)])
    reservation_card(d,525,"已审批",SUCCESS,"研讨间 V01","11-23  10:00—11:00",[("取消",False),("去签到",True)])
    reservation_card(d,815,"已完成",MUTED,"自习室 A03","11-20  14:00—15:00",[("详情",False)])
    box(d,(45,1110,955,1250),LIGHT,LINE)
    txt(d,(72,1135),"仅显示本人预约",25,MUTED,True)
    paragraph(d,(72,1180,920,1240),"订单状态变化后请刷新；重复操作不会重复扣分或释放。",23,MUTED)
    return im


def mp05():
    im, d = mobile_base("取消与申诉", 3)
    button(d,(45,135,485,205),"取消预约",True,26)
    button(d,(515,135,955,205),"爽约申诉",False,26)
    box(d,(45,240,955,410),WHITE,LINE)
    txt(d,(72,265),"研讨间 V01",30,INK,True)
    txt(d,(72,320),"11-23  10:00—11:00  |  已审批",26,INK)
    txt(d,(72,365),"当前 09:30，早于开始时间，可取消",23,SUCCESS)
    txt(d,(45,450),"取消原因（必选）",28,INK,True)
    reasons=["课程安排变化","时间选择错误","不再需要场地","其他原因"]
    for i,r in enumerate(reasons):
        y=510+i*75
        d.ellipse((55,y,85,y+30),outline=ACCENT if i==0 else LINE,width=3,fill=ACCENT if i==0 else WHITE)
        txt(d,(110,y-3),r,26,INK)
    box(d,(45,825,955,985),"#FFF8E9","#E6C48B")
    txt(d,(72,850),"取消规则",26,WARN,True)
    paragraph(d,(72,895,925,970),"开始前可取消 PENDING / APPROVED 订单；成功后时段立即释放。已开始订单不可直接取消。",23,WARN)
    button(d,(45,1030,955,1130),"确认取消并释放时段",True,29)
    button(d,(45,1160,955,1235),"我有爽约记录，需要申诉",False,25)
    txt(d,(500,1300),"爽约后 48 小时内可提交一次申诉",23,MUTED,anchor="ma")
    return im


def mp06():
    im, d = mobile_base("信用分", 2)
    box(d,(45,135,955,470),WHITE,LINE)
    txt(d,(72,165),"我的信用分",28,MUTED)
    d.ellipse((85,220,345,480),fill=ACCENT_LIGHT,outline=ACCENT,width=5)
    txt(d,(215,315),"90",76,ACCENT,True,"mm")
    txt(d,(215,385),"信用良好",26,SUCCESS,True,"mm")
    txt(d,(400,235),"新预约资格",23,MUTED)
    tag(d,400,270,"正常",SUCCESS,"#EAF6F0",23)
    txt(d,(400,345),"近 30 天有效爽约",23,MUTED)
    txt(d,(400,385),"1 / 3 次",34,INK,True)
    txt(d,(400,435),"达到 3 次将停权 7 天",22,WARN)
    stats=[("正常完成","12 次"),("有效爽约","1 次"),("停权状态","未停权")]
    for i,(a,b) in enumerate(stats):
        x=45+i*305
        box(d,(x,510,x+285,640),WHITE,LINE)
        txt(d,(x+22,535),a,22,MUTED)
        txt(d,(x+22,580),b,28,INK,True)
    txt(d,(45,690),"最近变动",29,INK,True)
    records=[("11-22 10:15","未按时签到","-10",DANGER),("11-20 15:00","正常完成预约","+1",SUCCESS),("11-18 16:00","正常完成预约","+1",SUCCESS)]
    for i,(date,reason,score,color) in enumerate(records):
        y=745+i*105
        box(d,(45,y,955,y+88),WHITE,LINE)
        txt(d,(70,y+16),date,21,MUTED)
        txt(d,(300,y+16),reason,24,INK)
        txt(d,(875,y+24),score,28,color,True,"ma")
    box(d,(45,1090,955,1305),LIGHT,LINE)
    txt(d,(70,1115),"计分与停权说明",25,INK,True)
    paragraph(d,(70,1160,920,1285),"初始 100 分；爽约 -10，完成 +1，分值 0—100。停权按有效爽约次数判定，申诉通过会返还分数并重新计算停权。",22,MUTED)
    return im


def admin_base(title, active):
    im = Image.new("RGB", (1600, 1000), LIGHT)
    d = ImageDraw.Draw(im)
    d.rectangle((0,0,245,1000),fill="#20293A")
    txt(d,(32,35),"场地预约管理",31,WHITE,True)
    txt(d,(32,82),"学院管理后台",20,"#B8C1D1")
    items=["场地与时段","预约审批","用户与角色","爽约名单","利用率统计","操作日志"]
    for i,name in enumerate(items):
        y=160+i*72
        if i==active:
            d.rounded_rectangle((18,y-8,227,y+48),radius=9,fill=ACCENT)
        txt(d,(42,y+4),name,24,WHITE if i==active else "#C8D0DD",i==active)
    txt(d,(32,925),"当前角色",20,"#9BA7BA")
    txt(d,(32,960),"场地管理员 M01",22,WHITE,True)
    d.rectangle((245,0,1600,82),fill=WHITE)
    txt(d,(280,25),title,30,INK,True)
    txt(d,(1510,28),"消息  |  M01 ▾",22,MUTED,anchor="ra")
    return im,d


def table(d, x, y, widths, headers, rows, row_h=64, font_size=20):
    total=sum(widths)
    d.rectangle((x,y,x+total,y+row_h),fill="#E9EDF4")
    cx=x
    for w,h in zip(widths,headers):
        txt(d,(cx+12,y+18),h,font_size,INK,True)
        cx+=w
    for r,row in enumerate(rows):
        yy=y+(r+1)*row_h
        d.rectangle((x,yy,x+total,yy+row_h),fill=WHITE)
        d.line((x,yy+row_h,x+total,yy+row_h),fill=LINE,width=1)
        cx=x
        for w,val in zip(widths,row):
            color=INK
            if str(val) in ("待审批","已停权"): color=WARN if val=="待审批" else DANGER
            if str(val) in ("正常","开放","已审批","已通过"): color=SUCCESS
            txt(d,(cx+12,yy+18),val,font_size,color,str(val) in ("待审批","已停权"))
            cx+=w
    d.rectangle((x,y,x+total,y+(len(rows)+1)*row_h),outline=LINE,width=2)


def ad01():
    im,d=admin_base("场地与时段",0)
    # 筛选区
    box(d,(280,112,1560,195),WHITE,LINE)
    txt(d,(305,133),"场地：研讨间 V01",23,INK)
    txt(d,(650,133),"日期：2026-11-23",23,INK)
    button(d,(1270,122,1390,180),"查询",False,22)
    button(d,(1410,122,1535,180),"新增场地",True,22)
    rows=[
        ["V01","研讨间","08:00—22:00","开放","编辑"],
        ["V02","研讨间","08:00—22:00","开放","编辑"],
        ["A03","自习室","08:00—22:00","开放","编辑"],
        ["B01","活动室","08:00—22:00","维护","编辑"],
    ]
    txt(d,(280,225),"场地配置",27,INK,True)
    table(d,280,270,[120,180,270,150,130],["编号","类型","开放时间","状态","操作"],rows,66,21)
    txt(d,(280,645),"维护窗口",27,INK,True)
    box(d,(280,690,1110,920),WHITE,LINE)
    txt(d,(305,720),"V01  2026-11-23  13:00—15:00",25,INK,True)
    txt(d,(305,770),"公开说明：设备维护",22,MUTED)
    txt(d,(305,815),"重叠预约返回 MAINTENANCE_CONFLICT",21,WARN)
    button(d,(830,835,1080,895),"编辑维护窗口",False,22)
    box(d,(1140,645,1560,920),ACCENT_LIGHT,ACCENT)
    txt(d,(1170,680),"时段规则",25,ACCENT,True)
    paragraph(d,(1170,730,1530,890),"30 分钟粒度\n单次最长 120 分钟\n相邻间隔 0 分钟\n半开区间 [start,end)",22,INK,line_gap=16)
    return im


def ad02():
    im,d=admin_base("预约审批",1)
    box(d,(280,112,1560,190),WHITE,LINE)
    txt(d,(305,133),"状态：待审批  |  场地：V01  |  日期：11-23",23,INK)
    button(d,(1370,120,1535,178),"查询",False,22)
    rows=[
        ["R1024","张*","V01","09:00—10:00","课程研讨","待审批"],
        ["R1025","李*","V01","11:00—12:00","社团讨论","待审批"],
        ["R1026","王*","V02","14:00—15:00","项目会议","待审批"],
    ]
    table(d,280,225,[130,110,100,210,190,150],["订单号","学生","场地","时段","用途","状态"],rows,70,20)
    box(d,(280,555,1020,925),WHITE,LINE)
    txt(d,(305,585),"订单详情  R1024",27,INK,True)
    details=["学生：张*  /  学号：2026****01","时段：2026-11-23 09:00—10:00","人数：4 人  /  联系方式：138****2601","粒度校验：通过  |  时长校验：60 分钟","冲突校验：无预约重叠、无维护冲突"]
    for i,line in enumerate(details):
        txt(d,(305,645+i*48),line,22,MUTED if i<3 else SUCCESS)
    box(d,(1050,555,1560,925),WHITE,LINE)
    txt(d,(1080,585),"审批意见",25,INK,True)
    box(d,(1080,640,1530,760),WHITE,LINE,8)
    txt(d,(1100,660),"场地与时段可用，同意预约。",21,MUTED)
    button(d,(1080,810,1285,885),"驳回",False,25)
    button(d,(1310,810,1530,885),"审批通过",True,25)
    return im


def ad05_utilization():
    im,d=admin_base("利用率统计",4)
    cards=[("场地利用率","68.4%"),("预约总量","326"),("正常完成率","91.2%"),("爽约率","3.8%")]
    for i,(name,val) in enumerate(cards):
        x=280+i*320
        box(d,(x,115,x+295,240),WHITE,LINE)
        txt(d,(x+20,138),name,21,MUTED)
        txt(d,(x+20,177),val,36,ACCENT if i==0 else INK,True)
    box(d,(280,275,1040,650),WHITE,LINE)
    txt(d,(305,300),"分时段利用率（最近 7 天）",25,INK,True)
    vals=[35,48,62,78,88,72,55]
    labels=["08","10","12","14","16","18","20"]
    for i,(v,label) in enumerate(zip(vals,labels)):
        x=350+i*90
        h=int(v*2.6)
        d.rectangle((x,580-h,x+45,580),fill=ACCENT if i!=4 else "#7C96F2")
        txt(d,(x+22,565-h),f"{v}%",18,MUTED,anchor="ma")
        txt(d,(x+22,600),label,20,MUTED,anchor="ma")
    d.line((325,580,990,580),fill=LINE,width=2)
    box(d,(1070,275,1560,650),WHITE,LINE)
    txt(d,(1095,300),"统计口径",25,INK,True)
    paragraph(d,(1095,355,1530,590),"利用率 = 已占用分钟数 ÷ 可开放分钟数 × 100%。\n\nPENDING、APPROVED、CHECKED_IN 计入占用；维护时间从可开放分钟数中扣除。\n\n当前范围：本场地。",21,MUTED,line_gap=12)
    rows=[["V01","142","72.5%","94.1%"],["V02","108","65.8%","89.6%"],["A03","76","61.2%","90.0%"]]
    table(d,280,700,[190,190,220,220],["场地","预约量","利用率","完成率"],rows,58,20)
    button(d,(1320,705,1555,765),"导出脱敏报表",True,22)
    return im


def ad04():
    im,d=admin_base("爽约名单",3)
    cards=[("近 30 天有效爽约","18 人次"),("当前停权","3 人"),("待处理申诉","2 件")]
    for i,(name,val) in enumerate(cards):
        x=280+i*390
        box(d,(x,115,x+365,225),WHITE,LINE)
        txt(d,(x+22,140),name,21,MUTED)
        txt(d,(x+250,138),val,28,DANGER if i==1 else INK,True)
    box(d,(280,255,1560,330),WHITE,LINE)
    txt(d,(305,280),"场地：V01  |  时间：近 30 天  |  申诉状态：全部",22,INK)
    button(d,(1370,265,1535,320),"查询",False,21)
    rows=[
        ["2026****01","张*","V01","2","80","正常","无"],
        ["2026****02","李*","V01","3","70","已停权","待审核"],
        ["2026****03","王*","V02","1","90","正常","已通过"],
        ["2026****04","赵*","V01","3","70","已停权","无"],
    ]
    table(d,280,370,[190,120,120,140,130,170,160],["学号","姓名","场地","30天爽约","信用分","预约资格","申诉"],rows,70,20)
    box(d,(280,785,1560,925),WHITE,LINE)
    txt(d,(305,810),"停权详情：李*",24,INK,True)
    txt(d,(305,855),"第三次有效爽约：11-22 10:15  |  恢复新预约：11-29 10:15",22,DANGER)
    button(d,(1280,825,1530,895),"查看并处理申诉",True,22)
    return im


def ad03_users():
    im,d=admin_base("用户与角色",2)
    box(d,(280,112,1560,190),WHITE,LINE)
    txt(d,(305,133),"角色：全部  |  场地：全部  |  状态：启用",23,INK)
    button(d,(1190,120,1350,178),"查询",False,22)
    button(d,(1370,120,1535,178),"新增授权",True,22)
    rows=[
        ["2026****01","张*","学生","本院","正常"],
        ["2026****02","李*","场地管理员","V01、V02","正常"],
        ["2026****03","王*","场地管理员","A03","正常"],
        ["2026****04","赵*","学院管理员","本学院","正常"],
    ]
    table(d,280,225,[190,130,220,240,150],["学号","姓名","角色","数据范围","状态"],rows,70,20)
    box(d,(280,610,1020,925),WHITE,LINE)
    txt(d,(305,640),"授权详情：李*",26,INK,True)
    details=["角色：场地管理员","授权场地：V01、V02","可执行：场地维护、预约审批、本场地报表","不可执行：跨场地审批、角色配置、全院日志"]
    for i,line in enumerate(details):
        txt(d,(305,700+i*47),line,22,MUTED if i<2 else SUCCESS if i==2 else DANGER)
    box(d,(1050,610,1560,925),ACCENT_LIGHT,ACCENT)
    txt(d,(1080,640),"最小权限检查",25,ACCENT,True)
    paragraph(d,(1080,700,1530,875),"授权必须绑定 college_id 与 venue_id。\n\n角色变更立即写操作日志；回收授权后，既有登录会话也需重新校验。\n\n学生角色不能由学生自行修改。",21,INK,line_gap=12)
    button(d,(1190,835,1530,895),"保存并写审计日志",True,22)
    return im


def ad06():
    im,d=admin_base("操作日志",5)
    box(d,(280,112,1560,190),WHITE,LINE)
    txt(d,(305,133),"时间：最近 7 天  |  操作：全部  |  结果：全部",23,INK)
    button(d,(1180,120,1340,178),"查询",False,22)
    button(d,(1360,120,1535,178),"脱敏导出",True,22)
    rows=[
        ["11-22 10:15:00","SYSTEM","自动任务","R1024 置 NO_SHOW","成功"],
        ["11-22 10:20:31","M01","场地管理员","审批 R1025","成功"],
        ["11-22 10:23:08","S01","学生","访问 V02 预约","已拒绝"],
        ["11-22 10:30:45","A01","学院管理员","修改 V01 维护窗口","成功"],
        ["11-22 10:35:12","A01","学院管理员","导出全院统计","成功"],
    ]
    table(d,280,225,[220,160,190,350,150],["时间","操作人","角色","操作对象","结果"],rows,62,19)
    box(d,(280,680,1030,925),WHITE,LINE)
    txt(d,(305,710),"日志详情",25,INK,True)
    details=["request_id：req_01J...","操作人：S01（令牌解析）","请求：GET /api/admin/reservations?venueId=V02","结果：403 / FORBIDDEN","数据范围：学生本人，不包含 V02"]
    for i,line in enumerate(details):
        txt(d,(305,765+i*34),line,20,DANGER if i==3 else MUTED)
    box(d,(1060,680,1560,925),"#FFF8E9","#E6C48B")
    txt(d,(1090,710),"审计约束",25,WARN,True)
    paragraph(d,(1090,765,1530,890),"日志仅追加，不提供修改或删除按钮。\n\n学生不可访问本模块；场地管理员仅本场地；学院管理员仅本学院。\n\n敏感参数与完整手机号不得写入日志。",21,WARN,line_gap=12)
    return im


GENERATORS = [
    ("MP-01", mp01), ("MP-02", mp02), ("MP-03", mp03),
    ("MP-04", mp04), ("MP-05", mp05), ("MP-06", mp06),
    ("AD-01", ad01), ("AD-02", ad02), ("AD-03", ad03_users), ("AD-04", ad04),
    ("AD-05", ad05_utilization), ("AD-06", ad06),
]


def main():
    for page_id, generator in GENERATORS:
        image = generator()
        target = OUT / f"{page_id}.png"
        image.save(target, format="PNG", optimize=True)
        shutil.copy2(target, WEB_OUT / target.name)
        print(f"generated {target.name} {image.size}")


if __name__ == "__main__":
    main()
