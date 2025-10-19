from datetime import datetime, timezone, timedelta
from flask import Flask, jsonify, request
from flask_cors import CORS
import sqlite3
import os

app = Flask(__name__)
CORS(app)
DATABASE = 'database.db'

def get_db_connection():
    """获取数据库连接"""
    DATABASE_URL = os.environ.get('DATABASE_URL', 'database.db')
    
    if DATABASE_URL.startswith('postgres://'):
        DATABASE_URL = DATABASE_URL.replace('postgres://', 'postgresql://', 1)
    
    if DATABASE_URL.startswith('postgresql://'):
        # Railway PostgreSQL
        import psycopg2
        from psycopg2.extras import RealDictCursor
        conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
        return conn
    else:
        # 本地 SQLite
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row
        return conn

def init_db():
    """初始化数据库和表"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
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
    
    conn.commit()
    conn.close()
    print("✅ 数据库成功初始化")

# 注册接口
@app.route('/app/register', methods=['POST'])
def register():
    try:
        # 接收前端发来的信息
        data = request.get_json()
        print(f'📨 收到注册请求: {data}')
        
        # 验证必要字段
        if not data or 'name' not in data or 'password' not in data:
            return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
        
        name = data['name']
        password = data['password']
        
        conn = get_db_connection()
        cursor = conn.cursor()

        # 检查用户名是否已存在
        cursor.execute('SELECT id FROM users WHERE name = ?', (name,))
        existing_user = cursor.fetchone()

        if existing_user:
            conn.close()
            return jsonify({'success': False, 'message': '用户名已存在'}), 400

        # 插入新用户
        cursor.execute('INSERT INTO users (name, password) VALUES (?, ?)', (name, password))
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()

        print(f'✅ 用户 {name} 注册成功，用户ID: {user_id}')

        # 返回成功响应（统一格式）
        return jsonify({
            'success': True, 
            'message': '注册成功', 
            'user_id': user_id
        }), 201
        
    except Exception as e:
        print(f'❌ 注册失败: {e}')
        return jsonify({'success': False, 'message': '注册失败'}), 500

# 获取所有用户接口
@app.route('/app/users', methods=['GET'])
def get_users():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users ORDER BY id')
        users = cursor.fetchall()
        
        users_list = []
        for user in users:
            users_list.append({
                'id': user['id'],
                'name': user['name'],
                'password': user['password']
            })
        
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
def create_post():
    try:
        data = request.get_json()
        print(f'📨 收到发帖请求: {data}')

        # 插入新帖子
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
        INSERT INTO posts (title, content, author_id)
            VALUES (?, ?, ?)
        ''', (data['title'], data['content'], data['author_id']))
        conn.commit()
        post_id = cursor.lastrowid
        conn.close()
        author_id = data['author_id']
        print(f'✅ 用户 {author_id} 帖子发布成功，帖子ID: {post_id}')
        return jsonify({'success': True, 'message': '帖子发布成功', 'post_id': post_id}), 201
    except Exception as e:
        print(f'❌ 帖子发布失败: {e}')
        return jsonify({'success': False, 'message': '帖子发布失败'}), 500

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

# 添加启动代码
if __name__ == '__main__':
    # 初始化数据库
    init_db()
    
    # 配置端口
    port = int(os.environ.get('PORT', 5000))  # Railway 提供 PORT
    
    print(f"🚀 服务器启动在: http://localhost:{port}")
    print("🔗 可用接口:")
    print(f"   POST http://localhost:{port}/app/register  - 用户注册")
    print(f"   GET  http://localhost:{port}/app/users     - 获取用户列表")
    print(f"   GET  http://localhost:{port}/app/health    - 健康检查")
    print(f"   POST http://localhost:{port}/app/posts     - 发布帖子")
    print(f"   GET  http://localhost:{port}/app/posts     - 查询帖子")
    
    # 启动Flask应用
    app.run(debug=True, port=port, host='0.0.0.0')
