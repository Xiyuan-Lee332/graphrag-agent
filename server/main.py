from services.agent_service import agent_manager
from server_config.settings import UVICORN_CONFIG
from server_config.database import get_db_manager
from routers import api_router
from fastapi import FastAPI
import uvicorn
import os
from pathlib import Path
from dotenv import load_dotenv
# 获取项目根目录下的 .env 路径
env_path = Path(__file__).resolve().parent / ".env"
# override=True 确保强制覆盖终端中残留的旧配置
load_dotenv(dotenv_path=env_path, override=True)

# 初始化 FastAPI 应用
app = FastAPI(title="知识图谱问答系统", description="基于知识图谱的智能问答系统后端API")

# 添加路由
app.include_router(api_router)

# 获取数据库连接
db_manager = get_db_manager()
driver = db_manager.driver


@app.on_event("shutdown")
def shutdown_event():
    """应用关闭时清理资源"""
    # 关闭所有Agent资源
    agent_manager.close_all()

    # 关闭Neo4j连接
    if driver:
        driver.close()
        print("已关闭Neo4j连接")


# 启动服务器
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, workers=1)
