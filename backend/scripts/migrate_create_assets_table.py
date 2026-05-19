"""
数据库迁移脚本：创建 assets 表

执行方式：
python backend/scripts/migrate_create_assets_table.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from app.db.session import engine

def migrate():
    """执行数据库迁移"""
    print("开始创建 assets 表...")

    with engine.connect() as conn:
        # 检查表是否已存在
        result = conn.execute(text("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_name='assets'
        """))
        if result.fetchone():
            print("✓ assets 表已存在")
            return

        # 创建 assets 表
        print("创建 assets 表...")
        conn.execute(text("""
            CREATE TABLE assets (
                id VARCHAR(36) PRIMARY KEY,
                user_id VARCHAR(36) NOT NULL,
                asset_type VARCHAR(50) NOT NULL,
                bucket VARCHAR(100) NOT NULL,
                object_key VARCHAR(500) NOT NULL UNIQUE,
                filename VARCHAR(500) NOT NULL,
                content_type VARCHAR(100) NOT NULL,
                file_size INTEGER NOT NULL,
                width INTEGER,
                height INTEGER,
                duration_seconds DOUBLE PRECISION,
                fps INTEGER,
                checksum VARCHAR(64),
                source VARCHAR(50) NOT NULL,
                related_batch_id VARCHAR(36),
                related_task_id VARCHAR(36),
                is_deleted BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP WITH TIME ZONE NOT NULL,
                updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """))

        # 创建索引
        print("创建索引...")
        conn.execute(text("CREATE INDEX ix_assets_user_id ON assets(user_id)"))
        conn.execute(text("CREATE INDEX ix_assets_asset_type ON assets(asset_type)"))
        conn.execute(text("CREATE INDEX ix_assets_object_key ON assets(object_key)"))
        conn.execute(text("CREATE INDEX ix_assets_source ON assets(source)"))
        conn.execute(text("CREATE INDEX ix_assets_related_batch_id ON assets(related_batch_id)"))
        conn.execute(text("CREATE INDEX ix_assets_related_task_id ON assets(related_task_id)"))
        conn.execute(text("CREATE INDEX ix_assets_is_deleted ON assets(is_deleted)"))

        conn.commit()
        print("✓ assets 表创建完成")

    print("\n数据库迁移完成！")

if __name__ == "__main__":
    try:
        migrate()
    except Exception as e:
        print(f"\n❌ 迁移失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
