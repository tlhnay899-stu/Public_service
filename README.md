# 便民服务大厅

市民可以查询服务和公告，登录后提交预约、查询进度、取消未到时段的预约，并对已完成的预约提交评价。管理员通过同一套后台维护服务、公告、用户、预约和评价。预置目录沿用实验一原型的 19 条服务样例。

## 本地运行

需要 Python 3.10 或更新版本。在 PowerShell 中先进入项目目录。若项目放在其他位置，请把第一行换成实际路径。

```powershell
Set-Location -LiteralPath 'D:\RuanJianGouZao\civic-service-web'
if (-not (Test-Path '.\.venv\Scripts\python.exe')) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app create-admin operator --display-name 大厅管理员
.\.venv\Scripts\python.exe -m flask --app app run
```

如果 PowerShell 找不到 `python`，先确认 Python 的安装位置。本机可以在项目目录运行 `& 'D:\Python314\python.exe' -m venv .venv`。已创建虚拟环境时，从安装依赖开始。

浏览器打开 [本地服务大厅](http://127.0.0.1:5000/)。首次创建管理员时，终端会提示输入并确认密码。用管理员账号从同一个登录页进入后台。市民账号通过注册页建立。数据库及会话密钥默认保存到 `instance/`。重复运行初始化命令会保留已录入的数据。需要另建数据库时，启动前设置 `FLASK_DATABASE` 为其他文件路径。

## 市民端和管理员端

| 模块 | 市民端 | 管理员端 |
| --- | --- | --- |
| 用户 | 注册、登录、退出、修改显示名，按状态查本人预约 | 按账号或显示名查询，按角色与启用状态筛选，修改身份和状态 |
| 服务 | 关键词、分类和办理方式组合筛选，查看材料、地点和步骤 | 新增、编辑、上架和下架，配置开放星期、时刻、单次时长、容量及表单字段 |
| 公告 | 浏览已发布公告，关键词查询和详情 | 维护草稿，发布或撤下已发布内容 |
| 预约 | 从事项详情选日期和时段，提交资料，查看回执和状态历史，按规则取消 | 通过回执号、用户、服务和状态筛选，查看详情，确认、驳回或完成 |
| 评价 | 预约完成后提交一次评分与文字评价 | 查询和查看原评价，隐藏或恢复公开显示 |
| 后台 | 以登录账号权限访问本人数据 | 以管理员身份访问各管理入口 |

## 预约和评价流程

1. 选择可预约事项，查看明天起 14 天内的开放日期。时段余量按已占用名额计算。门诊示例还需填写科室和就诊类型。
2. 提交时，系统在 SQLite 写事务中再次核对账号、服务、日期、时段、资料、重复申请和容量。保存成功后跳转到回执，并记录“待确认”事件。
3. 管理员可以确认或驳回待确认申请。市民可在时段开始前取消自己的待确认或已确认预约。管理员可在已确认时段结束后登记完成。
4. 取消或驳回会释放名额，同一账号与同一服务时段的预约记录仍保留。已完成的预约支持一次评价。隐藏的评价继续保留在后台。

## 数据结构

| 数据表 | 用途和关系 |
| --- | --- |
| `users` | 用户名唯一，保存密码哈希、角色和启用状态 |
| `categories`、`services` | 服务与分类关联，服务编号稳定，保存办理资料及开放配置 |
| `service_slots` | 服务、日期及开始时刻联合唯一。首次预约写入本时段结束时刻与容量 |
| `bookings`、`booking_values` | 用户与时段联合唯一，回执编号唯一。附加字段随预约保存 |
| `booking_events` | 保存预约状态、操作人和写入时间 |
| `notices` | 保存正文与发布时间，空发布时间表示草稿 |
| `reviews` | 由预约关联作者和服务，预约编号对应一条评价，评分为 1 至 5 |

数据库启用外键。服务下架、用户停用和评价隐藏使用状态更新，历史预约和回执仍可查。注册只能创建市民身份。管理员入口校验角色，市民回执和评价校验记录归属。所有写入表单都检查会话表单令牌。

## 页面、接口和代码位置

| 路径 | 职责 |
| --- | --- |
| `/`、`/services`、`/services/<id>` | 首页、服务筛选和详情 |
| `/notices`、`/notices/<id>` | 公告筛选和详情 |
| `/register`、`/login`、`/logout`、`/account` | 身份会话、个人资料和预约列表 |
| `/bookings/new`、`/bookings/<number>` | 选时段、提交和查看回执。回执子路径处理取消和评价 |
| `/admin/`、`/admin/services`、`/admin/notices` | 后台概览、目录和公告管理 |
| `/admin/users`、`/admin/bookings`、`/admin/reviews` | 用户、预约状态和评价管理 |

`app/citizen.py` 与 `app/admin_portal.py` 分别注册市民和后台页面。`app/security.py` 处理登录会话、角色检查和表单令牌。`app/booking_store.py` 负责实际预约写入与状态变更，市民和管理员复用同一套规则。`app/database.py` 管理连接和写事务。`app/schema.sql` 定义数据库约束。页面模板位于 `app/templates/`。实验二的内存模块和原用例保存在 `app/modules/` 与 `tests/`，网页版使用 SQLite 持久化。

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试使用独立数据库和固定时间，覆盖原有查询和预约规则、登录与权限、后台发布、预约状态与评价、以及重启后读取历史记录。

