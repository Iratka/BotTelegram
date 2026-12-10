import asyncio
import sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uvicorn

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

BOT_TOKEN = "9126944846:AAFhqCgnRQ-YfRBi96wSFYaAH2j_Fboc3gU"
TEACHER_ID = 6733556925
WEBAPP_URL = "https://ТВОЙ_HTTPS_ДОМЕН.ngrok-free.app"

app = FastAPI()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def init_db():
    conn = sqlite3.connect("homework.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            description TEXT,
            link TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS user_tasks (
            user_id INTEGER,
            task_id INTEGER,
            is_done BOOLEAN DEFAULT 0,
            PRIMARY KEY (user_id, task_id)
        )
    """)
    conn.commit()
    conn.close()


class NewTask(BaseModel):
    user_id: int
    title: str
    description: str
    link: str = ""


class ToggleTask(BaseModel):
    user_id: int
    task_id: int


@app.get("/")
async def serve_frontend():
    return FileResponse("static/index.html")


@app.get("/api/tasks")
async def get_tasks(user_id: int):
    conn = sqlite3.connect("homework.db")
    cur = conn.cursor()
    cur.execute("""
        SELECT t.id, t.title, t.description, t.link, COALESCE(ut.is_done, 0)
        FROM tasks t
        LEFT JOIN user_tasks ut ON t.id = ut.task_id AND ut.user_id = ?
        ORDER BY t.id DESC
    """, (user_id,))
    rows = cur.fetchall()
    conn.close()

    tasks = [
        {
            "id": r[0],
            "title": r[1],
            "description": r[2],
            "link": r[3],
            "is_done": bool(r[4])
        }
        for r in rows
    ]
    return {"is_teacher": user_id == TEACHER_ID, "tasks": tasks}


@app.post("/api/tasks")
async def create_task(item: NewTask):
    if item.user_id != TEACHER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    conn = sqlite3.connect("homework.db")
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO tasks (title, description, link) VALUES (?, ?, ?)",
        (item.title, item.description, item.link)
    )
    conn.commit()
    conn.close()
    return {"status": "ok"}


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: int, user_id: int):
    if user_id != TEACHER_ID:
        raise HTTPException(status_code=403, detail="Access denied")
    conn = sqlite3.connect("homework.db")
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    cur.execute("DELETE FROM user_tasks WHERE task_id = ?", (task_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}


@app.post("/api/toggle")
async def toggle_task(item: ToggleTask):
    conn = sqlite3.connect("homework.db")
    cur = conn.cursor()
    cur.execute("SELECT is_done FROM user_tasks WHERE user_id = ? AND task_id = ?", (item.user_id, item.task_id))
    row = cur.fetchone()
    new_status = 0 if (row and row[0] == 1) else 1
    cur.execute("""
        INSERT INTO user_tasks (user_id, task_id, is_done) VALUES (?, ?, ?)
        ON CONFLICT(user_id, task_id) DO UPDATE SET is_done = excluded.is_done
    """, (item.user_id, item.task_id, new_status))
    conn.commit()
    conn.close()
    return {"status": "ok"}


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📱 Открыть задания", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    await message.answer("Нажми кнопку ниже, чтобы открыть список заданий:", reply_markup=kb)


async def main():
    init_db()
    config = uvicorn.Config(app, host="0.0.0.0", port=8000)
    server = uvicorn.Server(config)
    await asyncio.gather(
        server.serve(),
        dp.start_polling(bot)
    )


if __name__ == "__main__":
    asyncio.run(main())
