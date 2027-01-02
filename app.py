from datetime import datetime, timedelta
from flask import Flask, jsonify, request, send_from_directory, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import hmac
import sqlite3
import os

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY')
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=os.environ.get('FLASK_COOKIE_SECURE', 'true').lower() == 'true', SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=timedelta(hours=12))
CORS(app)
DATABASE = 'database.db'
ADMIN_API_KEY = os.environ.get('ADMIN_API_KEY', '')


def admin_required(view):
    """Protect account-management endpoints with a server-side admin key."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not ADMIN_API_KEY:
            return jsonify({'success': False, 'message': '管理员密钥尚未在服务器配置'}), 503
        supplied_key = request.headers.get('X-Admin-Key', '')
        if not supplied_key or not hmac.compare_digest(supplied_key, ADMIN_API_KEY):
            return jsonify({'success': False, 'message': '无权执行此操作'}), 401
        return view(*args, **kwargs)
    return wrapped

def login_required(view):
    """Require an authenticated user identified by the signed session cookie."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'message': '请先登录'}), 401
        conn = get_db_connection()
        try:
            user = conn.execute('SELECT id FROM users WHERE id = ?', (user_id,)).fetchone()
        finally:
            conn.close()
        if user is None:
            session.clear()
            return jsonify({'success': False, 'message': '登录状态已失效，请重新登录'}), 401
        return view(*args, **kwargs)
    return wrapped


def session_user_id():
    return session.get('user_id')


def get_db_connection():
    """获取 SQLite 数据库连接"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """初始化数据库和表"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 创建用户表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            author_id INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (author_id) REFERENCES users (id)
        )
    ''')

    # ↓↓↓ 新增：私聊消息表 ↓↓↓
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sender_id INTEGER NOT NULL,
            receiver_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sender_id) REFERENCES users (id),
            FOREIGN KEY (receiver_id) REFERENCES users (id)
        )
    ''')
    # ↑↑↑ 新增结束 ↑↑↑

    conn.commit()
    
    # 检查是否需要添加示例数据
    cursor.execute('SELECT COUNT(*) FROM posts')
    post_count = cursor.fetchone()[0]
    
    if post_count == 0:
        
        # 添加欢迎帖子
        cursor.execute('''
            INSERT INTO posts (title, content, author_id) 
            VALUES (?, ?, ?)
        ''', (
            '欢迎来到论坛！', 
            '这是一个欢迎帖子，欢迎大家一起交流！\n\n我是论坛的作者，这个论坛是我一手操办的。\n这里我就不多说了，愿大家使用快乐！\n如发现有问题或建议，可当面通知，亦可通过关于页面的电子邮箱向我发送邮件。\n\n愿大家常怀感恩之心，努力学习，报效祖国！\n\n作者致辞', 
            1
        ))
        
        conn.commit()
        print("✅ 示例数据添加成功")
    
    conn.close()
    print("✅ 数据库成功初始化")

# 静态文件服务
@app.route('/')
def serve_index():
    return send_from_directory('.', 'index.html')

@app.route('/<path:filename>')
def serve_static(filename):
    if filename.endswith('.html') or filename.endswith('.png'):
        return send_from_directory('.', filename)
    return '文件未找到', 404

# 注册接口
@app.route('/app/register', methods=['POST'])
def register():
    try:
        data = request.get_json()
        
        if not data or 'name' not in data or 'password' not in data:
            return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
        
        name = str(data['name']).strip()
        password = data['password']
        if not name or not isinstance(password, str) or len(password) < 8:
            return jsonify({'success': False, 'message': '用户名不能为空，密码至少需要8位'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()

        # 检查用户名是否已存在
        cursor.execute('SELECT id FROM users WHERE name = ?', (name,))
        existing_user = cursor.fetchone()

        if existing_user:
            conn.close()
            return jsonify({'success': False, 'message': '用户名已存在'}), 400

        # 对密码进行盐哈希处理
        password = generate_password_hash(password)
        # 插入新用户
        cursor.execute('INSERT INTO users (name, password) VALUES (?, ?)', (name, password))
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        print(f'✅ 用户 {name} 注册成功，用户ID: {user_id}')
        return jsonify({
            'success': True, 
            'message': '注册成功', 
            'user_id': user_id
        }), 201
        
    except Exception as e:
        print(f'❌ 注册失败: {e}')
        return jsonify({'success': False, 'message': '注册失败'}), 500

# 盐哈希后的密码验证接口
@app.route('/app/login', methods=['POST'])
def login():
    if not app.secret_key:
        return jsonify({'success': False, 'message': '服务器尚未配置 FLASK_SECRET_KEY'}), 503
    data = request.get_json(silent=True) or {}
    name = data.get('name')
    password = data.get('password')
    if not isinstance(name, str) or not name.strip() or not isinstance(password, str) or not password:
        return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
    conn = get_db_connection()
    try:
        user = conn.execute('SELECT id, name, password FROM users WHERE name = ?', (name.strip(),)).fetchone()
    finally:
        conn.close()
    if user is None or not check_password_hash(user['password'], password):
        return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
    session.clear()
    session['user_id'] = user['id']
    session.permanent = True
    return jsonify({'success': True, 'message': '登录成功', 'user': {'id': user['id'], 'name': user['name']}}), 200


@app.route('/app/me', methods=['GET'])
@login_required
def current_user():
    conn = get_db_connection()
    try:
        user = conn.execute('SELECT id, name FROM users WHERE id = ?', (session_user_id(),)).fetchone()
    finally:
        conn.close()
    return jsonify({'success': True, 'data': {'id': user['id'], 'name': user['name']}})


@app.route('/app/logout', methods=['POST'])
def logout():
    if not app.secret_key:
        return jsonify({'success': False, 'message': '服务器尚未配置 FLASK_SECRET_KEY'}), 503
    session.clear()
    return jsonify({'success': True, 'message': '已退出登录'})


# 获取所有用户接口
@app.route('/app/users', methods=['GET'])
def get_users():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, name FROM users ORDER BY id')
        users = cursor.fetchall()
        users_list = [{'id': user['id'], 'name': user['name']} for user in users]
        
        conn.close()
        return jsonify({'success': True, 'data': users_list})
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# 健康检查接口
@app.route('/app/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok', 'message': '后端服务运行正常'})

# 发布帖子接口
@app.route('/app/posts', methods=['POST'])
@login_required
def create_post():
    data = request.get_json(silent=True) or {}
    title = data.get('title')
    content = data.get('content')
    if not isinstance(title, str) or not title.strip() or len(title) > 100:
        return jsonify({'success': False, 'message': '标题不能为空且不能超过100个字符'}), 400
    if not isinstance(content, str) or not content.strip():
        return jsonify({'success': False, 'message': '帖子内容不能为空'}), 400
    author_id = session_user_id()
    conn = get_db_connection()
    try:
        cursor = conn.execute('INSERT INTO posts (title, content, author_id) VALUES (?, ?, ?)', (title.strip(), content.strip(), author_id))
        conn.commit()
        post_id = cursor.lastrowid
    finally:
        conn.close()
    return jsonify({'success': True, 'message': '帖子发布成功', 'post_id': post_id}), 201


# 获取帖子列表接口
@app.route('/app/posts')
def get_posts():
    try:
        # 连接数据库
        conn = get_db_connection()
        cursor = conn.cursor()

        # SQL 查询
        cursor.execute('''
            SELECT 
                posts.id,
                posts.title,
                posts.content,
                posts.author_id,
                users.name as author_name,
                posts.created_at
            FROM posts
            JOIN users ON posts.author_id = users.id
            ORDER BY posts.created_at DESC
        ''')

        # 获取所有查询结果
        posts = cursor.fetchall()

        # 处理查询结果
        posts_list = []
        for post in posts:
            # 处理时间，转换为本地时间（UTC+8）
            created_at = post['created_at']
            formatted_time = created_at  # 默认使用原始时间
            
            if created_at:
                try:
                    if isinstance(created_at, str):
                        # 方法1: 直接解析 SQLite 时间格式
                        dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                        # 假设这个时间是 UTC 时间，转换为北京时间 (UTC+8)
                        beijing_time = dt + timedelta(hours=8)
                        formatted_time = beijing_time.strftime('%Y-%m-%d %H:%M:%S')
                        
                    elif isinstance(created_at, datetime):
                        # 如果已经是 datetime 对象
                        beijing_time = created_at + timedelta(hours=8)
                        formatted_time = beijing_time.strftime('%Y-%m-%d %H:%M:%S')
                        
                except Exception as time_error:
                    print(f"时间转换错误: {time_error}")
                    formatted_time = created_at  # 如果转换失败，使用原始时间

            content_preview = post['content']
            if len(content_preview) > 100:
                content_preview = content_preview[:100] + '...'

            # 构建帖子字典
            posts_list.append({
                'id': post['id'],                    # 帖子ID
                'title': post['title'],              # 帖子标题
                'content_preview': content_preview,  # 内容预览（缩短版）
                'content': post['content'],          # 完整内容
                'author_id': post['author_id'],      # 作者ID
                'author_name': post['author_name'],  # 作者姓名
                'created_at': formatted_time     # 创建时间
            })

        # 关闭数据库连接
        conn.close()

        # 返回成功响应
        return jsonify({
            'success': True, 
            'data': posts_list,
            'count': len(posts_list)
        })

    except Exception as e:
        # 错误处理
        print(f'❌ 获取帖子列表失败: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

# 获取单个帖子接口
@app.route('/app/posts/<int:post_id>', methods=['GET'])
def get_post(post_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                posts.id,
                posts.title,
                posts.content,
                posts.author_id,
                users.name as author_name,
                posts.created_at
            FROM posts
            JOIN users ON posts.author_id = users.id
            WHERE posts.id = ?
        ''', (post_id,))
        
        post = cursor.fetchone()
        conn.close()
        
        if post is None:
            return jsonify({'success': False, 'message': '帖子未找到'}), 404

        # 处理时间，转换为本地时间（UTC+8）
        created_at = post['created_at']
        formatted_time = created_at  # 默认使用原始时间
            
        if created_at:
            try:
                if isinstance(created_at, str):
                    # 方法1: 直接解析 SQLite 时间格式
                    dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                    # 假设这个时间是 UTC 时间，转换为北京时间 (UTC+8)
                    beijing_time = dt + timedelta(hours=8)
                    formatted_time = beijing_time.strftime('%Y-%m-%d %H:%M:%S')
                        
                elif isinstance(created_at, datetime):
                    # 如果已经是 datetime 对象
                    beijing_time = created_at + timedelta(hours=8)
                    formatted_time = beijing_time.strftime('%Y-%m-%d %H:%M:%S')
                        
            except Exception as time_error:
                print(f"时间转换错误: {time_error}")
                formatted_time = created_at  # 如果转换失败，使用原始时间

        # 构建帖子详情字典
        post_detail = {
            'id': post['id'],                    # 帖子ID
            'title': post['title'],              # 帖子标题
            'content': post['content'],          # 完整内容
            'author_id': post['author_id'],      # 作者ID
            'author_name': post['author_name'],  # 作者姓名
            'created_at': formatted_time         # 创建时间
        }
        
        return jsonify({
            'success': True,
            'data': post_detail
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# 删除用户接口
@app.route('/app/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    # 删除数据库中的用户数据并将其帖子一起删除
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 删除用户的帖子
        cursor.execute('DELETE FROM posts WHERE author_id = ?', (user_id,))
        
        # 删除用户
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': '用户及其帖子已删除'}),200
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# 更改用户名接口
@app.route('/app/users/name/<int:user_id>', methods=['PUT'])
@admin_required
def update_username(user_id):
    try:
        data = request.get_json()
        new_name = data.get('name')
        
        if not new_name:
            return jsonify({'success': False, 'message': '新用户名不能为空'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 检查新用户名是否已存在
        cursor.execute('SELECT id FROM users WHERE name = ?', (new_name,))
        existing_user = cursor.fetchone()
        if existing_user:
            conn.close()
            return jsonify({'success': False, 'message': '用户名已存在'}), 400
        # 更新用户名
        cursor.execute('UPDATE users SET name = ? WHERE id = ?', (new_name, user_id))
        # 更新帖子的显示名
        cursor.execute('UPDATE posts SET author_id = ? WHERE author_id = ?', (user_id, user_id))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': '用户名已更新'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# 更改用户密码接口
@app.route('/app/users/password/<int:user_id>', methods=['PUT'])
@admin_required
def update_password(user_id):
    try:
        data = request.get_json(silent=True) or {}
        new_password = data.get('password')
        
        if not isinstance(new_password, str) or len(new_password) < 8:
            return jsonify({'success': False, 'message': '新密码至少需要8位'}), 400
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # 始终只保存密码哈希，不保存明文密码
        password_hash = generate_password_hash(new_password)
        cursor.execute('UPDATE users SET password = ? WHERE id = ?', (password_hash, user_id))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': '密码已更新'}), 200
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== 私聊功能接口（新增） ==========

# 发送私聊消息
@app.route('/app/messages', methods=['POST'])
@login_required
def send_message():
    data = request.get_json(silent=True) or {}
    receiver_id = data.get('receiver_id')
    content = data.get('content')
    if not receiver_id or not isinstance(content, str) or not content.strip():
        return jsonify({'success': False, 'message': '接收者和消息内容不能为空'}), 400
    try:
        receiver_id = int(receiver_id)
    except (TypeError, ValueError):
        return jsonify({'success': False, 'message': '接收者ID格式错误'}), 400
    sender_id = session_user_id()
    if sender_id == receiver_id:
        return jsonify({'success': False, 'message': '不能给自己发送消息'}), 400
    content = content.strip()
    if len(content) > 2000:
        return jsonify({'success': False, 'message': '消息内容不能超过2000字'}), 400
    conn = get_db_connection()
    try:
        receiver = conn.execute('SELECT id FROM users WHERE id = ?', (receiver_id,)).fetchone()
        if receiver is None:
            return jsonify({'success': False, 'message': '接收用户不存在'}), 404
        cursor = conn.execute('INSERT INTO messages (sender_id, receiver_id, content) VALUES (?, ?, ?)', (sender_id, receiver_id, content))
        conn.commit()
        message_id = cursor.lastrowid
    finally:
        conn.close()
    return jsonify({'success': True, 'message': '发送成功', 'message_id': message_id}), 201


# 获取两个用户之间的聊天记录
@app.route('/app/messages/<int:user1>/<int:user2>', methods=['GET'])
@login_required
def get_messages(user1, user2):
    if session_user_id() not in (user1, user2):
        return jsonify({'success': False, 'message': '无权查看此聊天记录'}), 403
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT
                messages.id,
                messages.sender_id,
                messages.receiver_id,
                messages.content,
                messages.created_at,
                users.name as sender_name
            FROM messages
            JOIN users ON messages.sender_id = users.id
            WHERE (messages.sender_id = ? AND messages.receiver_id = ?)
               OR (messages.sender_id = ? AND messages.receiver_id = ?)
            ORDER BY messages.created_at ASC
        ''', (user1, user2, user2, user1))

        rows = cursor.fetchall()
        conn.close()

        messages_list = []
        for row in rows:
            created_at = row['created_at']
            formatted_time = created_at
            if created_at:
                try:
                    if isinstance(created_at, str):
                        dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                        formatted_time = (dt + timedelta(hours=8)).strftime('%Y-%m-%d %H:%M:%S')
                    elif isinstance(created_at, datetime):
                        formatted_time = (created_at + timedelta(hours=8)).strftime('%Y-%m-%d %H:%M:%S')
                except Exception as time_error:
                    print(f"时间转换错误: {time_error}")

            messages_list.append({
                'id': row['id'],
                'sender_id': row['sender_id'],
                'receiver_id': row['receiver_id'],
                'sender_name': row['sender_name'],
                'content': row['content'],
                'created_at': formatted_time
            })

        return jsonify({'success': True, 'data': messages_list, 'count': len(messages_list)})

    except Exception as e:
        print(f'❌ 获取私聊消息失败: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500


# 获取某个用户的会话列表（最近联系人）
@app.route('/app/messages/conversations/<int:user_id>', methods=['GET'])
@login_required
def get_conversations(user_id):
    if user_id != session_user_id():
        return jsonify({'success': False, 'message': '无权查看此会话列表'}), 403
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT
                CASE WHEN sender_id = ? THEN receiver_id ELSE sender_id END AS other_id,
                MAX(created_at) AS last_time
            FROM messages
            WHERE sender_id = ? OR receiver_id = ?
            GROUP BY other_id
            ORDER BY last_time DESC
        ''', (user_id, user_id, user_id))

        rows = cursor.fetchall()
        conversations = []
        for row in rows:
            cursor.execute('SELECT name FROM users WHERE id = ?', (row['other_id'],))
            user = cursor.fetchone()
            if user:
                conversations.append({
                    'user_id': row['other_id'],
                    'user_name': user['name'],
                    'last_time': row['last_time']
                })

        conn.close()
        return jsonify({'success': True, 'data': conversations, 'count': len(conversations)})

    except Exception as e:
        print(f'❌ 获取会话列表失败: {e}')
        return jsonify({'success': False, 'error': str(e)}), 500

# ========== 私聊功能接口结束 ==========

# 添加启动代码
if __name__ == '__main__':
    # 初始化数据库
    init_db()
    
    # 配置端口
    port = int(os.environ.get('PORT', 5000))
    
    print(f"🚀 服务器启动在: http://0.0.0.0:{port}")
    print("🔗 可用接口:")
    print(f"   POST /app/register  - 用户注册")
    print(f"   GET  /app/users     - 获取用户列表")
    print(f"   GET  /app/health    - 健康检查")
    print(f"   POST /app/posts     - 发布帖子")
    print(f"   GET  /app/posts     - 查询帖子")
    
    # 启动Flask应用
    app.run(debug=False, port=port, host='0.0.0.0')
