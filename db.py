import aiosqlite

DB_NAME = "molar.db"

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    cow_name TEXT NOT NULL,
    cow_type TEXT NOT NULL,
    color TEXT NOT NULL,
    insemination TEXT NOT NULL,
    address TEXT NOT NULL,
    phone TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_owner_name ON clients(owner_name);
CREATE INDEX IF NOT EXISTS idx_phone ON clients(phone);
CREATE INDEX IF NOT EXISTS idx_created_at ON clients(created_at);
"""

async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.executescript(CREATE_SQL)
        await db.commit()

async def add_client(row: dict):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            """
            INSERT INTO clients
            (created_at, owner_name, cow_name, cow_type, color, insemination, address, phone)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["created_at"],
                row["owner_name"],
                row["cow_name"],
                row["cow_type"],
                row["color"],
                row["insemination"],
                row["address"],
                row["phone"],
            ),
        )
        await db.commit()

async def search_by_name_or_phone(q: str):
    q = q.strip()
    like = f"%{q}%"
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """
            SELECT *
            FROM clients
            WHERE owner_name LIKE ? OR phone LIKE ?
            ORDER BY created_at DESC
            """,
            (like, like),
        )
        return await cur.fetchall()
