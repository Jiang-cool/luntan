# 我的论坛

一个使用 **Flask + SQLite + 原生 HTML/CSS/JavaScript** 构建的简单论坛项目，提供用户注册、登录、帖子发布和浏览等基础功能。

## 功能概览

- 用户注册与登录页面
- 论坛主页及帖子列表
- 发布帖子、查看帖子详情
- 关于页面
- Flask 后端 API
- SQLite 数据库存储用户和帖子数据
- 简单的健康检查接口

## 项目文件

| 文件 | 用途 |
| --- | --- |
| `app.py` | Flask 后端、API 路由及 SQLite 数据库初始化 |
| `登录.html` | 登录页面 |
| `注册.html` | 注册页面 |
| `主页.html` | 论坛首页与帖子列表 |
| `发帖.html` | 发布新帖子 |
| `帖子详情.html` | 帖子详情页面 |
| `关于.html` | 项目介绍页面 |
| `Gemini_Generated_Image_9zy9xp9zy9xp9zy9.png` | 页面使用的图片资源 |
| `requirements.txt` | Python 依赖 |
| `Procfile`、`start.sh` | 服务启动配置 |
| `railway.json`、`netlify.toml` | 部署平台配置 |
| `runtime.txt` | Python 运行时版本声明 |

## 环境要求

- Python 3.9（项目当前声明的运行时版本）
- pip

## 本地运行

1. 克隆仓库并进入项目目录：

   ```bash
   git clone https://github.com/Jiang-cool/luntan.git
   cd luntan
   ```

2. （建议）创建并启用虚拟环境：

   ```bash
   python -m venv .venv
   ```

   Windows：

   ```powershell
   .venv\Scripts\activate
   ```

   macOS / Linux：

   ```bash
   source .venv/bin/activate
   ```

3. 安装依赖：

   ```bash
   pip install -r requirements.txt
   ```

4. 启动后端：

   ```bash
   python app.py
   ```

5. 在浏览器打开：

   ```
   http://127.0.0.1:50000/
   ```

首次启动时，应用会在运行目录中创建 `database.db` 并初始化用户表和帖子表。请确保进程对该目录有写入权限。

## API 接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/app/register` | 注册用户，JSON 字段：`name`、`password` |
| GET | `/app/users` | 获取用户列表 |
| GET | `/app/health` | 后端健康检查 |
| POST | `/app/posts` | 发布帖子，JSON 字段：`title`、`content`、`author_id` |
| GET | `/app/posts` | 获取帖子列表 |
| GET | `/app/posts/<post_id>` | 获取指定帖子详情 |

健康检查示例：

```bash
curl http://127.0.0.1:50000/app/health
```

## 数据与部署说明

- SQLite 数据库文件为运行时生成的 `database.db`。部署到会重建文件系统的平台时，请确认使用持久化磁盘或外部数据库，否则实例重启或重新部署可能导致数据丢失。
- `Procfile` 使用 Gunicorn 启动应用；当前 `requirements.txt` 中如未包含 `gunicorn`，部署前需要将其加入依赖并重新安装。
- `netlify.toml` 中的静态站点重写规则不等同于完整运行 Flask 后端；前后端部署时应确认 API 服务地址及跨域配置。

## 安全提示

**当前代码适合学习和开发验证，不建议直接用于生产环境。** 在公开部署前，请先完成以下工作：

- 使用安全的密码哈希算法（如 Werkzeug 的密码哈希工具）保存密码，不要明文存储。
- 登录时验证密码；限制用户只能以自己的身份发布内容。
- 不要向客户端返回密码或密码哈希。当前用户列表接口会返回密码字段，应先修复。
- 为注册、登录和发帖接口增加输入校验、错误处理及必要的频率限制。
- 配置合适的 CORS 来源策略，并使用 HTTPS。
- 备份数据库，并验证备份恢复流程。

## 许可证

当前仓库未声明开源许可证。若计划允许他人使用、修改或分发，请补充适合的许可证文件。
