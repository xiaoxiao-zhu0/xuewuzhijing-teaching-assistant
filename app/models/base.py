"""共享 SQLAlchemy 声明基类，确保所有模型在同一 metadata 中注册。"""

from sqlalchemy.orm import declarative_base

Base = declarative_base()
