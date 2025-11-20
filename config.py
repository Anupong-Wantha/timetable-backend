import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-key-secret'
    
    # ถ้ามี DATABASE_URL (จาก Supabase/Railway) ให้ใช้ ถ้าไม่มีให้ใช้ SQLite
    # SQLAlchemy ต้องการ postgresql:// แทน postgres://
    db_url = os.environ.get('DATABASE_URL')
    if db_url and db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql://", 1)
        
    SQLALCHEMY_DATABASE_URI = db_url or 'sqlite:///dev.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False