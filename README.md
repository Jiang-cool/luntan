# 我的论坛

一个使用 **Flask、SQLite 和原生 HTML/CSS/JavaScript** 构建的论坛项目，包含用户注册与登录、帖子浏览与发布、用户资料管理和私聊等页面及 API。

> **项目状态：开发中。** 当前版本已加入密码哈希存储和部分管理员接口密钥校验，但普通用户身份认证、管理员登录和部分数据访问权限仍需进一步加固。请勿将当前版本视为已经完成安全加固的生产级论坛。

## 功能概览

- 用户注册与密码验证
- 论坛首页、帖子列表和帖子详情
- 发布帖子
- 用户信息展示
- 私聊消息发送、读取及会话列表
- 管理员操作页面：删除用户、修改用户名、重置用户密码
- Flask 后端 API 与 SQLite 数据存储
- 健康检查接口

## 项目文件

| 文件 | 用途 |
| --- | --- |
| `app.py` | Flask 后端、API 路由和 SQLite 数据库初始化 |
| `登录.html`、`注册.html` | 用户登录与注册页面 |
| `主页.html` | 论坛首页及帖子列表 |
| `发帖.html`、`帖子详情.html` | 发布和查看帖子 |
| `个人主页登录.html`、`个人主页.html` | 个人主页相关页面 |
| `私聊向导.html`、`私聊.html` | 私聊入口及聊天页面 |
| `管理员向导.html` | 管理员操作入口及管理员密钥设置 |
| `用户控制.html`、`删除用户.html` | 用户管理页面 |
| `更改用户名.html`、`更改用户密码.html` | 修改用户名及重置密码页面 |
| `关于.html` | 项目介绍页面 |
| `requirements.txt` | Python 依赖 |
| `Procfile`、`start.sh` | 其他部署环境的启动配置 |
| `railway.json`、`netlify.toml`、`runtime.txt` | 部署相关配置文件（使用前需按目标平台验证） |

## 环境要求

- Python 3.9 或与项目依赖兼容的版本
- pip
- Git（用于克隆仓库和同步代码）

## 本地运行

在 Windows 命令提示符中执行：

1. 克隆仓库并进入项目目录：

   ```bash
   git clone https://github.com/Jiang-cool/luntan.git
   cd luntan
   ```

2. 创建并启用虚拟环境（建议）：

   ```bash
   python -m venv .venv
   .venv\\Scripts\\activate
   ```

   macOS / Linux：

   ```bash
   source .venv/bin/activate
   ```

3. 安装依赖：

   ```bash
   pip install -r requirements.txt
   ```

4. 在当前命令提示符窗口设置本地会话密钥（先生成随机值，再将生成的值粘贴到命令中）：

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   set FLASK_SECRET_KEY=将这里替换为刚生成的随机值
   set FLASK_COOKIE_SECURE=false
   ```

   `FLASK_COOKIE_SECURE=false` 仅用于本地 HTTP 测试；生产环境必须使用 HTTPS 并保持默认安全设置。

5. 启动 Flask 应用：

   ```bash
   python app.py
   ```

6. 根据终端输出的端口，在浏览器打开本地地址。当前代码默认使用端口 `5000`，通常为：

   ```text
   http://127.0.0.1:50000/
   ```

首次直接运行应用时，代码会调用数据库初始化逻辑并创建所需表。请确保应用进程对数据库所在目录有读写权限。

## PythonAnywhere 部署说明

本项目目前使用 Flask WSGI 应用方式部署时，应在 PythonAnywhere 的 **Web** 页面配置 WSGI 文件，并确保 WSGI 文件在导入 Flask 应用之前设置环境变量。

用户登录会话和管理员接口分别需要以下环境变量：

```text
FLASK_SECRET_KEY
ADMIN_API_KEY
```

`FLASK_SECRET_KEY` 用于签名用户登录会话 Cookie，必须是随机且保密的字符串。

在 WSGI 配置文件中设置（将占位文字替换为你自己生成的随机 ASCII 密钥）：

```python
import os
os.environ["FLASK_SECRET_KEY"] = "请替换为你自己生成的随机会话密钥"
os.environ["ADMIN_API_KEY"] = "请替换为你自己的随机管理员密钥"

# 保留 PythonAnywhere 原有的路径设置等配置，
# 并确保以上环境变量设置发生在导入 app 之前。
```

保存 WSGI 文件后，在 PythonAnywhere 的 **Web** 页面点击 **Reload**。然后在论坛的管理员向导页面输入 `ADMIN_API_KEY` 对应的密钥并保存。不要把真实密钥提交到 GitHub，也不要将密钥发送给他人。可在 Windows 命令提示符中用 `python -c "import secrets; print(secrets.token_urlsafe(48))"` 生成随机密钥；两项环境变量应分别生成不同的值。

> 管理员密钥目前只用于保护部分管理 API，并不等同于完整的管理员账号登录或角色权限系统。若密钥未配置，受保护的管理接口会拒绝执行操作。



### 登录会话配置

当前登录使用 Flask 签名会话 Cookie：Cookie 设置为 `HttpOnly`、`SameSite=Lax`，生产环境默认启用 `Secure`，有效期为 12 小时。部署前必须设置 `FLASK_SECRET_KEY`，否则登录接口会返回配置错误。不要沿用示例占位文字。

本地通过 HTTP 测试时，可在当前命令提示符窗口设置 `FLASK_COOKIE_SECURE=false`；PythonAnywhere 的 HTTPS 生产环境不要设置为 `false`。

当前版本已移除旧的 `/app/verify-password` 登录方式。发帖和私聊发送/读取接口要求有效登录会话；私聊读取只允许会话用户本人参与的对话。

### 数据库注意事项

- 数据库文件名为 `database.db`，由应用运行时使用。
- 请确认 PythonAnywhere 上数据库文件的实际位置、读写权限和持久化策略。
- 更新代码前备份数据库；部署或同步代码时不要用仓库中的文件覆盖生产数据库。
- 不要将生产数据库、密码、密钥或其他私密配置提交到 GitHub。
- 当前数据库路径使用相对路径，运行目录变化可能导致应用访问到不同位置的数据库；正式部署前应改为明确且持久化的路径。

## API 接口概览

以下为当前代码中主要 API 路由。请求和响应字段应以 `app.py` 的实际实现为准。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/app/register` | 注册用户；请求包含用户名和密码 |
| POST | `/app/login` | 使用用户名和密码登录并建立会话 |
| GET | `/app/me` | 获取当前登录用户信息（需要会话） |
| POST | `/app/logout` | 退出登录并清除会话 |
| GET | `/app/users` | 获取用户公开信息列表 |
| GET | `/app/health` | 后端健康检查 |
| POST | `/app/posts` | 发布帖子（需要登录，会话决定作者身份） |
| GET | `/app/posts` | 获取帖子列表 |
| GET | `/app/posts/<post_id>` | 获取指定帖子详情 |
| DELETE | `/app/users/<user_id>` | 删除用户（需要管理员密钥） |
| PUT | `/app/users/name/<user_id>` | 修改用户名（需要管理员密钥） |
| PUT | `/app/users/password/<user_id>` | 重置用户密码（需要管理员密钥） |
| POST | `/app/messages` | 发送私聊消息（需要登录，会话决定发送者身份） |
| GET | `/app/messages/<user1>/<user2>` | 获取两个用户之间的消息 |
| GET | `/app/messages/conversations/<user_id>` | 获取指定用户的会话列表 |

健康检查示例：

```bash
curl http://127.0.0.1:50000/app/health
```

## 当前安全状态与待办事项

已经实现的部分措施：

- 注册密码至少需要 8 位。
- 使用 Werkzeug 密码哈希工具保存新注册密码和重置后的密码。
- 用户列表接口不再返回密码哈希。
- 删除用户、修改用户名和重置密码接口要求通过 `X-Admin-Key` 请求头提供管理员密钥。
- 管理员密钥从服务器环境变量 `ADMIN_API_KEY` 读取；管理员页面将输入的密钥保存在当前浏览器标签页的会话存储中。

仍需完成的安全工作：

- 将普通用户登录改为服务器端会话或可靠令牌认证；不能把浏览器 `localStorage` 中的用户 ID 当作身份凭证。
- 将管理员登录和管理员角色校验放在服务器端，移除前端硬编码管理员账号或密码。
- 对发帖、私聊发送、私聊读取及会话列表等接口实施身份认证和对象级权限检查。
- 审核所有输出用户内容的页面，避免将未经转义的用户输入直接插入 `innerHTML)，防止 XSS。
- 为登录、注册和其他敏感接口增加速率限制及更完善的输入校验。
- 限制 CORS 到实际需要的可信来源。
- 完善数据库路径、外键、事务、连接关闭和数据迁移管理。
- 增加自动化测试、错误日志和数据库备份恢复验证。

在上述工作完成并经过测试前，不建议将论坛用于存放敏感个人信息或作为具有真实安全保障的公开社区服务。

## 开发与同步

进入本地克隆目录后，可使用以下命令获取 GitHub `main` 分支的最新提交：

```bash
git pull origin main
```

执行拉取前，请先保存或备份本地未提交的修改。更新代码时请特别保护 `database.db`、环境变量和其他本地私密文件。

## 许可证

当前仓库未声明开源许可证。若计划允许他人使用、修改或分发，请根据项目需求补充合适的许可证文件。
