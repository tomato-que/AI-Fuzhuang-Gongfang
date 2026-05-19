"""
数据库迁移脚本：添加 user_id 和 idempotency_key 字段

执行方式：
python backend/scripts/migrate_add_user_id.py
"""

import sys
import os

# 设置 UTF-8 编码
if sys.platform == "win32":
    import codecs
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout.detach())

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from app.db.session import engine
from app.core.config import settings

def migrate():
    """执行数据库迁移"""
    print("开始数据库迁移...")

    with engine.connect() as conn:
        # 1. 为 generation_batches 添加 user_id 字段
        print("1. 检查 generation_batches.user_id 字段...")
        result = conn.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name='generation_batches' AND column_name='user_id'
        """))
        if not result.fetchone():
            print("   添加 generation_batches.user_id 字段...")
            conn.execute(text("""
                ALTER TABLE generation_batches
                ADD COLUMN user_id VARCHAR(36)
            """))
            conn.commit()

            # 为现有数据设置默认 user_id（使用第一个 admin 用户）
            print("   为现有批次设置默认 user_id...")
            conn.execute(text("""
                UPDATE generation_batches
                SET user_id = (SELECT id FROM users WHERE role='admin' LIMIT 1)
                WHERE user_id IS NULL
            """))
            conn.commit()

            # 设置为 NOT NULL 并添加外键
            print("   设置 user_id 为 NOT NULL 并添加外键...")
            conn.execute(text("""
                ALTER TABLE generation_batches
                ALTER COLUMN user_id SET NOT NULL
            """))
            conn.execute(text("""
                CREATE INDEX ix_generation_batches_user_id
                ON generation_batches(user_id)
            """))
            conn.execute(text("""
                ALTER TABLE generation_batches
                ADD CONSTRAINT fk_generation_batches_user_id
                FOREIGN KEY (user_id) REFERENCES users(id)
            """))
            conn.commit()
            print("   ✓ generation_batches.user_id 添加完成")
        else:
            print("   ✓ generation_batches.user_id 已存在")

        # 2. 为 generation_batches 添加 idempotency_key 字段
        print("2. 检查 generation_batches.idempotency_key 字段...")
        result = conn.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name='generation_batches' AND column_name='idempotency_key'
        """))
        if not result.fetchone():
            print("   添加 generation_batches.idempotency_key 字段...")
            conn.execute(text("""
                ALTER TABLE generation_batches
                ADD COLUMN idempotency_key VARCHAR(100)
            """))
            conn.execute(text("""
                CREATE INDEX ix_generation_batches_idempotency_key
                ON generation_batches(idempotency_key)
            """))
            conn.commit()
            print("   ✓ generation_batches.idempotency_key 添加完成")
        else:
            print("   ✓ generation_batches.idempotency_key 已存在")

        # 3. 为 generation_tasks 添加 user_id 字段
        print("3. 检查 generation_tasks.user_id 字段...")
        result = conn.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name='generation_tasks' AND column_name='user_id'
        """))
        if not result.fetchone():
            print("   添加 generation_tasks.user_id 字段...")
            conn.execute(text("""
                ALTER TABLE generation_tasks
                ADD COLUMN user_id VARCHAR(36)
            """))
            conn.commit()

            # 为现有任务设置 user_id（从对应的 batch 获取）
            print("   为现有任务设置 user_id...")
            conn.execute(text("""
                UPDATE generation_tasks t
                SET user_id = b.user_id
                FROM generation_batches b
                WHERE t.batch_id = b.id AND t.user_id IS NULL
            """))
            conn.commit()

            # 设置为 NOT NULL 并添加外键
            print("   设置 user_id 为 NOT NULL 并添加外键...")
            conn.execute(text("""
                ALTER TABLE generation_tasks
                ALTER COLUMN user_id SET NOT NULL
            """))
            conn.execute(text("""
                CREATE INDEX ix_generation_tasks_user_id
                ON generation_tasks(user_id)
            """))
            conn.execute(text("""
                ALTER TABLE generation_tasks
                ADD CONSTRAINT fk_generation_tasks_user_id
                FOREIGN KEY (user_id) REFERENCES users(id)
            """))
            conn.commit()
            print("   ✓ generation_tasks.user_id 添加完成")
        else:
            print("   ✓ generation_tasks.user_id 已存在")

    print("\n数据库迁移完成！")

if __name__ == "__main__":
    try:
        migrate()
    except Exception as e:
        print(f"\n❌ 迁移失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
