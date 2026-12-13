from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator
from sqlalchemy import create_engine, Column, Integer, String, text
from sqlalchemy.orm import sessionmaker, declarative_base, Session
import os

# --- НАСТРОЙКА БАЗЫ ДАННЫХ ---
# Говорим Python'у создать файл базы данных notes.db в папке с проектом
SQLALCHEMY_DATABASE_URL = "sqlite:///./notes.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- МОДЕЛЬ ДЛЯ БАЗЫ ДАННЫХ ---
# Это описание таблицы, в которой будут храниться заявки клиентов
ALLOWED_STATUSES = ["New", "In Progress", "Completed"]


class ClientRequestDB(Base):
    __tablename__ = "client_requests"
    id = Column(Integer, primary_key=True, index=True)
    client_name = Column(String, index=True)
    phone_number = Column(String, index=True)
    request_text = Column(String)
    status = Column(String, default="New")
    reply_text = Column(String, default="")


# Эта строчка создает саму базу данных и таблицу при запуске
Base.metadata.create_all(bind=engine)


# Добавляем недостающие колонки, если база уже существовала со старой схемой
def ensure_extra_columns():
    try:
        with engine.begin() as conn:
            cols = {r[1] for r in conn.execute(text("PRAGMA table_info(client_requests)")).fetchall()}
            if "reply_text" not in cols:
                conn.execute(text("ALTER TABLE client_requests ADD COLUMN reply_text VARCHAR"))
    except Exception as e:
        print("Schema ensure warning:", e)


ensure_extra_columns()

# --- СХЕМЫ ДЛЯ FASTAPI (Pydantic) ---
class ClientRequestCreate(BaseModel):
    client_name: str
    phone_number: str
    request_text: str
    status: str = "New"

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        if v not in ALLOWED_STATUSES:
            raise ValueError(f"status must be one of {ALLOWED_STATUSES}")
        return v

    @field_validator("client_name", "phone_number", "request_text")
    @classmethod
    def validate_not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("this field is required and cannot be empty")
        return v


class ClientRequestUpdate(BaseModel):
    client_name: str | None = None
    phone_number: str | None = None
    request_text: str | None = None
    status: str | None = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v):
        if v is not None and v not in ALLOWED_STATUSES:
            raise ValueError(f"status must be one of {ALLOWED_STATUSES}")
        return v


class ClientRequestResponse(BaseModel):
    id: int
    client_name: str
    phone_number: str
    request_text: str
    status: str
    reply_text: str = ""

    class Config:
        from_attributes = True  # Разрешаем FastAPI читать данные из SQLAlchemy


# --- ГЕНЕРАЦИЯ ОТВЕТА (AI) ---
# Если задан OPENAI_API_KEY и установлен пакет openai — используем OpenAI.
# Иначе используем вежливый шаблонный ответ на русском (mock).
def generate_reply_sms(client_name: str, request_text: str) -> str:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key)
            completion = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Ты — вежливый ассистент стоматологической клиники. "
                            "Сгенерируй короткое вежливое SMS-сообщение на русском языке в ответ на обращение клиента. "
                            "Поблагодари за обращение, подтверди, что заявка принята, и сообщи, что клиника свяжется в ближайшее время. "
                            "Не длиннее 2-3 предложений. Без кавычек и markdown."
                        ),
                    },
                    {"role": "user", "content": request_text},
                ],
                max_tokens=200,
                temperature=0.7,
            )
            content = completion.choices[0].message.content
            if content and content.strip():
                return content.strip()
        except Exception:
            pass
    return mock_reply_sms(client_name, request_text)


def mock_reply_sms(client_name: str, request_text: str) -> str:
    name_part = f"{client_name}, " if client_name else ""
    return (
        f"Здравствуйте, {name_part}это стоматологическая клиника. "
        f"Спасибо за ваше обращение: «{request_text}». "
        f"Мы приняли заявку и свяжемся с вами в ближайшее время для уточнения деталей. С уважением, команда клиники."
    )


# --- САМО ПРИЛОЖЕНИЕ ---
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],  # Разрешил оба порта на всякий случай
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Функция для подключения к базе данных при каждом запросе
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# 1. Получаем все заявки ИЗ БАЗЫ ДАННЫХ
@app.get("/api/requests")
def get_requests(db: Session = Depends(get_db)):
    requests = db.query(ClientRequestDB).all()
    return {"requests": requests}


# 2. Создаем новую заявку В БАЗУ ДАННЫХ
@app.post("/api/requests")
def create_request(request: ClientRequestCreate, db: Session = Depends(get_db)):
    new_request = ClientRequestDB(
        client_name=request.client_name.strip(),
        phone_number=request.phone_number.strip(),
        request_text=request.request_text.strip(),
        status=request.status,
    )
    db.add(new_request)
    db.commit()  # Сохраняем изменения
    db.refresh(new_request)  # Обновляем данные из базы
    requests = db.query(ClientRequestDB).all()
    return {"requests": requests}


# 3. Обновляем заявку по ID (включая статус)
@app.put("/api/requests/{request_id}")
def update_request(request_id: int, request: ClientRequestUpdate, db: Session = Depends(get_db)):
    existing = db.query(ClientRequestDB).filter(ClientRequestDB.id == request_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Request not found")
    if request.client_name is not None:
        existing.client_name = request.client_name.strip()
    if request.phone_number is not None:
        existing.phone_number = request.phone_number.strip()
    if request.request_text is not None:
        existing.request_text = request.request_text.strip()
    if request.status is not None:
        existing.status = request.status
    db.commit()
    db.refresh(existing)
    requests = db.query(ClientRequestDB).all()
    return {"requests": requests}


# 4. Генерируем AI-ответ на заявку (SMS на русском)
@app.post("/api/requests/{request_id}/generate_reply")
def generate_reply(request_id: int, db: Session = Depends(get_db)):
    existing = db.query(ClientRequestDB).filter(ClientRequestDB.id == request_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Request not found")
    reply = generate_reply_sms(existing.client_name or "", existing.request_text or "")
    existing.reply_text = reply
    db.commit()
    db.refresh(existing)
    return {"id": existing.id, "reply": reply}


# 5. Удаление заявки по ID
@app.delete("/api/requests/{request_id}")
def delete_request(request_id: int, db: Session = Depends(get_db)):
    request = db.query(ClientRequestDB).filter(ClientRequestDB.id == request_id).first()
    if not request:
        raise HTTPException(status_code=404, detail="Request not found")
    db.delete(request)
    db.commit()
    requests = db.query(ClientRequestDB).all()
    return {"requests": requests}


@app.get("/api/hello")
def read_root():
    return {"message": "Привет из Python! Связь работает!"}
