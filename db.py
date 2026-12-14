import hashlib
import os
from datetime import date
from typing import Optional, Dict, Any, List
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()


def hash_password(password: str) -> str:
    """Возвращает SHA-256 хеш пароля в hex-формате."""
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def get_connection():
    """Создаёт подключение к базе данных PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "realty_agency_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        cursor_factory=RealDictCursor,
    )


def authenticate_user(login: str, password: str, remember_me: bool = False) -> Optional[Dict[str, Any]]:
    """Проверяет логин и пароль сотрудника, при успехе обновляет remember_me."""
    clean_login = login.strip()
    pwd_hash = hash_password(password)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name, login, role, remember_me
                FROM users
                WHERE login = %s AND password_hash = %s
                """,
                (clean_login, pwd_hash),
            )
            user = cur.fetchone()
            if not user:
                return None

            cur.execute(
                """
                UPDATE users
                SET remember_me = %s
                WHERE id = %s
                """,
                (remember_me, user["id"]),
            )
            user["remember_me"] = remember_me
            return dict(user)


def verify_user_password(user_id: int, password: str) -> bool:
    """Проверяет пароль указанного пользователя по его хешу в таблице users."""
    pwd_hash = hash_password(password)
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM users WHERE id = %s AND password_hash = %s",
                (user_id, pwd_hash),
            )
            return cur.fetchone() is not None


def get_remembered_user() -> Optional[Dict[str, Any]]:
    """Возвращает пользователя с активным флагом remember_me."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name, login, role, remember_me
                FROM users
                WHERE remember_me = TRUE
                ORDER BY id
                LIMIT 1
                """
            )
            row = cur.fetchone()
            return dict(row) if row else None


def clear_remembered_user(user_id: int) -> None:
    """Сбрасывает флаг remember_me при выходе."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE users SET remember_me = FALSE WHERE id = %s", (user_id,))


def get_agents() -> List[Dict[str, Any]]:
    """Возвращает список сотрудников с ролью 'Агент'."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name, login, role
                FROM users
                WHERE role = 'Агент'
                ORDER BY full_name, id
                """
            )
            return [dict(row) for row in cur.fetchall()]


def register_agent(full_name: str, login: str, password: str) -> int:
    """Регистрирует нового сотрудника с ролью 'Агент' и возвращает его ID."""
    clean_name = full_name.strip()
    clean_login = login.strip()
    pwd_hash = hash_password(password)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (full_name, login, password_hash, role, remember_me)
                VALUES (%s, %s, %s, 'Агент', FALSE)
                RETURNING id
                """,
                (clean_name, clean_login, pwd_hash),
            )
            return int(cur.fetchone()["id"])


def update_agent(agent_id: int, full_name: str, login: str, new_password: Optional[str] = None) -> None:
    """Обновляет данные агента (без изменения id, role и remember_me; пароль — только если задан)."""
    clean_name = full_name.strip()
    clean_login = login.strip()

    with get_connection() as conn:
        with conn.cursor() as cur:
            if new_password:
                cur.execute(
                    """
                    UPDATE users
                    SET full_name = %s, login = %s, password_hash = %s
                    WHERE id = %s AND role = 'Агент'
                    """,
                    (clean_name, clean_login, hash_password(new_password), agent_id),
                )
            else:
                cur.execute(
                    """
                    UPDATE users
                    SET full_name = %s, login = %s
                    WHERE id = %s AND role = 'Агент'
                    """,
                    (clean_name, clean_login, agent_id),
                )


def delete_agent(agent_id: int) -> None:
    """Удаляет агента из таблицы users."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id = %s AND role = 'Агент'", (agent_id,))


def get_categories() -> List[Dict[str, Any]]:
    """Возвращает список категорий недвижимости."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, comfort_class, description FROM categories ORDER BY name, id")
            return [dict(row) for row in cur.fetchall()]


def create_category(name: str, comfort_class: str, description: Optional[str] = None) -> int:
    """Добавляет категорию недвижимости и возвращает её ID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO categories (name, comfort_class, description)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (name.strip(), comfort_class.strip(), description.strip() if description and description.strip() else None),
            )
            return int(cur.fetchone()["id"])


def update_category(category_id: int, name: str, comfort_class: str, description: Optional[str] = None) -> None:
    """Обновляет поля категории (кроме id)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE categories
                SET name = %s, comfort_class = %s, description = %s
                WHERE id = %s
                """,
                (name.strip(), comfort_class.strip(), description.strip() if description and description.strip() else None, category_id),
            )


def delete_category(category_id: int) -> None:
    """Удаляет категорию недвижимости."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM categories WHERE id = %s", (category_id,))


def get_subjects() -> List[Dict[str, Any]]:
    """Возвращает список субъектов недвижимости."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, subject_type, phone, notes FROM subjects ORDER BY name, id")
            return [dict(row) for row in cur.fetchall()]


def create_subject(
    name: str,
    subject_type: str,
    phone: Optional[str] = None,
    notes: Optional[str] = None,
) -> int:
    """Добавляет субъект недвижимости и возвращает его ID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO subjects (name, subject_type, phone, notes)
                VALUES (%s, %s, %s, %s)
                RETURNING id
                """,
                (
                    name.strip(),
                    subject_type.strip(),
                    phone.strip() if phone and phone.strip() else None,
                    notes.strip() if notes and notes.strip() else None,
                ),
            )
            return int(cur.fetchone()["id"])


def update_subject(
    subject_id: int,
    name: str,
    subject_type: str,
    phone: Optional[str] = None,
    notes: Optional[str] = None,
) -> None:
    """Обновляет поля субъекта недвижимости (кроме id)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE subjects
                SET name = %s, subject_type = %s, phone = %s, notes = %s
                WHERE id = %s
                """,
                (
                    name.strip(),
                    subject_type.strip(),
                    phone.strip() if phone and phone.strip() else None,
                    notes.strip() if notes and notes.strip() else None,
                    subject_id,
                ),
            )


def delete_subject(subject_id: int) -> None:
    """Удаляет субъект недвижимости."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM subjects WHERE id = %s", (subject_id,))


def get_objects(
    search_text: str = "",
    category_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    status: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Возвращает список объектов недвижимости с учётом фильтров и поиска."""
    query = """
        SELECT
            o.id,
            o.title,
            o.description,
            o.price,
            o.photo_png,
            o.photo2_png,
            o.status,
            o.category_id,
            c.name AS category_name,
            c.comfort_class,
            o.subject_id,
            s.name AS subject_name,
            s.subject_type,
            s.phone AS subject_phone
        FROM objects o
        JOIN categories c ON o.category_id = c.id
        JOIN subjects s ON o.subject_id = s.id
        WHERE 1=1
    """
    params: List[Any] = []

    if search_text.strip():
        pattern = f"%{search_text.strip()}%"
        query += " AND (o.title ILIKE %s OR COALESCE(o.description, '') ILIKE %s)"
        params.extend([pattern, pattern])

    if category_id is not None:
        query += " AND o.category_id = %s"
        params.append(category_id)

    if subject_id is not None:
        query += " AND o.subject_id = %s"
        params.append(subject_id)

    if status and status != "Все":
        query += " AND o.status = %s"
        params.append(status)

    query += " ORDER BY o.id DESC"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return [dict(row) for row in cur.fetchall()]


def create_object(
    title: str,
    description: Optional[str],
    price: float,
    category_id: int,
    subject_id: int,
    photo_png: Optional[bytes] = None,
    photo2_png: Optional[bytes] = None,
    status: str = "Доступен",
) -> int:
    """Создаёт объект недвижимости (включая оба фото в BYTEA) и возвращает его ID."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO objects (title, description, price, photo_png, photo2_png, status, category_id, subject_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    title.strip(),
                    description.strip() if description and description.strip() else None,
                    price,
                    psycopg2.Binary(photo_png) if photo_png is not None else None,
                    psycopg2.Binary(photo2_png) if photo2_png is not None else None,
                    status,
                    category_id,
                    subject_id,
                ),
            )
            return int(cur.fetchone()["id"])


def update_object(
    object_id: int,
    title: str,
    description: Optional[str],
    price: float,
    status: str,
    category_id: int,
    subject_id: int,
    photo_png: Optional[bytes] = None,
    photo2_png: Optional[bytes] = None,
) -> None:
    """Обновляет поля объекта недвижимости (кроме id), включая оба фото."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE objects
                SET title = %s,
                    description = %s,
                    price = %s,
                    status = %s,
                    category_id = %s,
                    subject_id = %s,
                    photo_png = %s,
                    photo2_png = %s
                WHERE id = %s
                """,
                (
                    title.strip(),
                    description.strip() if description and description.strip() else None,
                    price,
                    status,
                    category_id,
                    subject_id,
                    psycopg2.Binary(photo_png) if photo_png is not None else None,
                    psycopg2.Binary(photo2_png) if photo2_png is not None else None,
                    object_id,
                ),
            )


def delete_object(object_id: int) -> None:
    """Удаляет объект недвижимости."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM objects WHERE id = %s", (object_id,))


def create_deal_transaction(
    object_id: int,
    user_id: int,
    client_name: str,
    client_phone: str,
    new_object_status: str = "В сделке",
) -> int:
    """Транзакционно создаёт заявку/сделку и обновляет статус объекта недвижимости."""
    with get_connection() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, status
                    FROM objects
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (object_id,),
                )
                obj = cur.fetchone()
                if not obj:
                    raise ValueError("Выбранный объект не найден в базе данных.")
                if obj["status"] != "Доступен":
                    raise ValueError(f"Объект недоступен для оформления заявки (текущий статус: {obj['status']}).")

                cur.execute(
                    """
                    INSERT INTO deals (object_id, user_id, client_name, client_phone, status)
                    VALUES (%s, %s, %s, %s, 'Новая заявка')
                    RETURNING id
                    """,
                    (object_id, user_id, client_name.strip(), client_phone.strip()),
                )
                deal_id = int(cur.fetchone()["id"])

                cur.execute(
                    """
                    UPDATE objects
                    SET status = %s
                    WHERE id = %s
                    """,
                    (new_object_status, object_id),
                )
            conn.commit()
            return deal_id
        except Exception:
            conn.rollback()
            raise


def get_deals(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    user_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Возвращает список сделок/заявок с возможностью фильтрации по датам и сотруднику."""
    query = """
        SELECT
            d.id,
            d.object_id,
            o.title AS object_title,
            d.user_id,
            u.full_name AS user_name,
            u.login AS user_login,
            d.client_name,
            d.client_phone,
            d.created_at,
            d.status
        FROM deals d
        JOIN objects o ON d.object_id = o.id
        JOIN users u ON d.user_id = u.id
        WHERE 1=1
    """
    params: List[Any] = []

    if date_from is not None:
        query += " AND d.created_at::date >= %s"
        params.append(date_from)

    if date_to is not None:
        query += " AND d.created_at::date <= %s"
        params.append(date_to)

    if user_id is not None:
        query += " AND d.user_id = %s"
        params.append(user_id)

    query += " ORDER BY d.created_at DESC, d.id DESC"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return [dict(row) for row in cur.fetchall()]


def update_deal_status(deal_id: int, new_status: str) -> None:
    """Обновляет статус заявки/сделки и синхронизирует статус объекта."""
    with get_connection() as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, object_id FROM deals WHERE id = %s FOR UPDATE", (deal_id,))
                deal = cur.fetchone()
                if not deal:
                    raise ValueError("Сделка не найдена.")

                cur.execute(
                    "UPDATE deals SET status = %s WHERE id = %s",
                    (new_status, deal_id),
                )

                if new_status == "Сделка завершена":
                    cur.execute("UPDATE objects SET status = 'Продано' WHERE id = %s", (deal["object_id"],))
                elif new_status == "Отклонена":
                    cur.execute("UPDATE objects SET status = 'Доступен' WHERE id = %s", (deal["object_id"],))
                elif new_status in ("Новая заявка", "В работе"):
                    cur.execute("UPDATE objects SET status = 'В сделке' WHERE id = %s", (deal["object_id"],))
            conn.commit()
        except Exception:
            conn.rollback()
            raise