import os
from datetime import date, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

load_dotenv()

POSTGRES_URI = os.getenv("POSTGRES_URI")


def get_pg_connection():
    """Return a new PostgreSQL connection."""
    return psycopg2.connect(POSTGRES_URI)


def init_postgres():
    """Create all required tables in PostgreSQL."""
    conn = get_pg_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            phone VARCHAR(20) NOT NULL UNIQUE,
            address TEXT,
            landmark TEXT,
            do_not_call BOOLEAN DEFAULT FALSE
        );

        CREATE TABLE IF NOT EXISTS technicians (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            specialty VARCHAR(100)
        );

        CREATE TABLE IF NOT EXISTS visits (
            id SERIAL PRIMARY KEY,
            customer_id INT REFERENCES customers(id) ON DELETE CASCADE,
            visit_date DATE NOT NULL,
            requested_slot VARCHAR(50) NOT NULL,
            appliance_problem TEXT,
            status VARCHAR(30) DEFAULT 'pending'
        );

        CREATE TABLE IF NOT EXISTS waiting_list (
            id SERIAL PRIMARY KEY,
            customer_id INT REFERENCES customers(id) ON DELETE CASCADE,
            preferred_slot VARCHAR(50),
            appliance_problem TEXT,
            priority INT DEFAULT 1,
            assigned BOOLEAN DEFAULT FALSE
        );

        CREATE TABLE IF NOT EXISTS call_responses (
            id SERIAL PRIMARY KEY,
            customer_id INT REFERENCES customers(id) ON DELETE CASCADE,
            dtmf_key VARCHAR(10),
            response_status VARCHAR(50) NOT NULL,
            called_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS final_schedule (
            id SERIAL PRIMARY KEY,
            technician_id INT REFERENCES technicians(id) ON DELETE CASCADE,
            customer_id INT REFERENCES customers(id) ON DELETE CASCADE,
            visit_date DATE NOT NULL,
            time_slot VARCHAR(50) NOT NULL,
            status VARCHAR(30) NOT NULL,
            reason TEXT,
            CONSTRAINT unique_tech_slot UNIQUE (technician_id, time_slot, visit_date),
            CONSTRAINT unique_customer_slot UNIQUE (customer_id, time_slot, visit_date)
        );
    """)

    # Add constraint safely if final_schedule already existed before this update
    cur.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM pg_constraint
                WHERE conname = 'unique_customer_slot'
                  AND conrelid = 'final_schedule'::regclass
            ) THEN
                ALTER TABLE final_schedule
                ADD CONSTRAINT unique_customer_slot UNIQUE (customer_id, time_slot, visit_date);
            END IF;
        END $$;
    """)

    conn.commit()
    cur.close()
    conn.close()
    print("✅ PostgreSQL tables initialized.")


def get_tomorrow_schedule_by_technician():
    """Demo SQL query: list tomorrow's final schedule grouped by technician."""
    tomorrow = date.today() + timedelta(days=1)
    conn = get_pg_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute("""
        SELECT
            t.name AS technician,
            s.time_slot,
            c.name AS customer,
            s.status,
            s.reason
        FROM final_schedule s
        JOIN technicians t ON s.technician_id = t.id
        JOIN customers c ON s.customer_id = c.id
        WHERE s.visit_date = %s
        ORDER BY t.name, s.time_slot;
    """, (tomorrow,))

    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


if __name__ == "__main__":
    init_postgres()