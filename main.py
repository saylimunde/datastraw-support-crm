from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List
import sqlite3

app = FastAPI()

# Enable frontend-backend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_FILE = "crm_database.db"

# FUNCTION: Connects to SQLite and creates the table if it doesn't exist yet
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Create the tickets table exactly matching the assignment requirement
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT UNIQUE,
            customer_name TEXT,
            customer_email TEXT,
            subject TEXT,
            description TEXT,
            status TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

# Initialize the database file when the server starts
init_db()

# Pydantic validation schemas
class TicketCreate(BaseModel):
    customer_name: str
    customer_email: str
    subject: str
    description: str

class TicketUpdate(BaseModel):
    status: str
    note: Optional[str] = None

# 1. ENDPOINT: Create a new ticket and save to database
@app.post("/api/tickets")
def create_ticket(ticket: TicketCreate):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Find out how many tickets exist to generate the next ID (TKT-001, TKT-002...)
    cursor.execute("SELECT COUNT(*) FROM tickets")
    count = cursor.fetchone()[0]
    formatted_id = f"TKT-{count + 1:03d}"
    
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # SQL query to insert data safely into our table rows
    cursor.execute("""
        INSERT INTO tickets (ticket_id, customer_name, customer_email, subject, description, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (formatted_id, ticket.customer_name, ticket.customer_email, ticket.subject, ticket.description, "Open", created_at))
    
    conn.commit()
    conn.close()
    return {"ticket_id": formatted_id, "created_at": created_at}

# 2. ENDPOINT: Read and filter tickets from the database
@app.get("/api/tickets")
def get_tickets(status: Optional[str] = None, search: Optional[str] = None):
    conn = sqlite3.connect(DB_FILE)
    # This row setup converts raw SQL database outputs automatically into clean Python dictionaries
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Base SQL command to pull everything
    query = "SELECT * FROM tickets WHERE 1=1"
    params = []
    
    # If a status filter is chosen, append a dynamic SQL constraint
    if status:
        query += " AND LOWER(status) = ?"
        params.append(status.lower())
        
    # If text is entered into the search bar, inject a text search constraint
    if search:
        query += """ AND (
            LOWER(customer_name) LIKE ? OR 
            LOWER(customer_email) LIKE ? OR 
            LOWER(subject) LIKE ? OR 
            LOWER(description) LIKE ? OR 
            LOWER(ticket_id) LIKE ?
        )"""
        search_param = f"%{search.lower()}%"
        params.extend([search_param, search_param, search_param, search_param, search_param])
        
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    
    # Return data formatted perfectly for your index.html webpage
    return [dict(row) for row in rows]

# 3. ENDPOINT: Get detailed view of a single ticket
@app.get("/api/tickets/{ticket_id}")
def get_ticket_detail(ticket_id: str):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    raise HTTPException(status_code=404, detail="Ticket not found")

# 4. ENDPOINT: Change ticket status in the database
@app.put("/api/tickets/{ticket_id}")
def update_ticket(ticket_id: str, data: TicketUpdate):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Ticket not found")
        
    cursor.execute("UPDATE tickets SET status = ? WHERE ticket_id = ?", (data.status, ticket_id))
    conn.commit()
    conn.close()
    
    return {"success": True, "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}