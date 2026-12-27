import sys
import os
from datetime import date, timedelta

# Allow importing from src/
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.db.postgres import get_pg_connection, init_postgres


def seed_database():
    init_postgres()
    conn = get_pg_connection()
    cur = conn.cursor()

    # Clear existing data for a clean re-run
    cur.execute("TRUNCATE TABLE final_schedule, call_responses, waiting_list, visits, technicians, customers RESTART IDENTITY CASCADE;")

    # 1. Insert 3 Technicians
    technicians = [
        ("Rajesh Sharma", "AC & Cooling"),
        ("Amit Verma", "Washing Machine & Refrigerator"),
        ("Suresh Patel", "All Appliances"),
    ]
    cur.executemany(
        "INSERT INTO technicians (name, specialty) VALUES (%s, %s);",
        technicians,
    )

    # 2. Insert 14 Customers (10 booked for tomorrow + 4 on waiting list)
    customers = [
        ("Aarav Mehta", "+919800000001", "Flat 201, Green Park", "Near City Mall"),
        ("Priya Nair", "+919800000002", "14 Rose Villa", "Opposite Metro Gate 2"),
        ("Rohan Gupta", "+919800000003", "B-12 Sector 5", "Near SBI ATM"),
        ("Sneha Joshi", "+919800000004", "304 Sunrise Apts", "Behind Apollo Pharmacy"),
        ("Vikram Singh", "+919800000005", "House 9, Lane 4", "Near Central School"),
        ("Ananya Desai", "+919800000006", "702 Lakeview Tower", "Beside Big Bazaar"),
        ("Karan Malhotra", "+919800000007", "22 Model Town", "Near Shiv Temple"),
        ("Neha Kulkarni", "+919800000008", "105 Palm Grove", "Opposite Post Office"),
        ("Arjun Reddy", "+919800000009", "45 Jubilee Road", "Near Petrol Pump"),
        ("Meera Iyer", "+919800000010", "88 Oakwood Residency", "Next to Axis Bank"),
        # Waiting list (4 customers)
        ("Siddharth Rao", "+919800000011", "19 Civil Lines", "Near Bus Stand"),
        ("Kavita Bhat", "+919800000012", "501 Hilltop Apts", "Behind HDFC Bank"),
        ("Manish Tiwari", "+919800000013", "77 Shanti Nagar", "Near Water Tank"),
        ("Divya Menon", "+919800000014", "12 Garden Enclave", "Opposite Park Gate"),
    ]
    cur.executemany(
        "INSERT INTO customers (name, phone, address, landmark) VALUES (%s, %s, %s, %s);",
        customers,
    )

    tomorrow = date.today() + timedelta(days=1)

    # 3. Insert 10 Visits for tomorrow (customer IDs 1..10)
    visits = [
        (1, tomorrow, "10AM-12PM", "AC not cooling properly"),
        (2, tomorrow, "10AM-12PM", "Washing machine not draining"),
        (3, tomorrow, "10AM-12PM", "Refrigerator making loud noise"),
        (4, tomorrow, "12PM-2PM", "AC leaking water indoors"),
        (5, tomorrow, "12PM-2PM", "Microwave not heating"),
        (6, tomorrow, "12PM-2PM", "Burning smell from washing machine"),
        (7, tomorrow, "2PM-4PM", "Fridge door not sealing"),
        (8, tomorrow, "2PM-4PM", "AC remote not responding"),
        (9, tomorrow, "4PM-6PM", "Washing machine spinning slowly"),
        (10, tomorrow, "4PM-6PM", "General AC servicing"),
    ]
    cur.executemany(
        "INSERT INTO visits (customer_id, visit_date, requested_slot, appliance_problem) VALUES (%s, %s, %s, %s);",
        visits,
    )

    # 4. Insert 4 Waiting List entries (customer IDs 11..14)
    waitlist = [
        (11, "10AM-12PM", "AC gas refill needed", 1),
        (12, "12PM-2PM", "Washing machine vibration issue", 2),
        (13, "2PM-4PM", "Refrigerator cooling coil frost", 3),
        (14, "4PM-6PM", "Microwave touchpad stuck", 4),
    ]
    cur.executemany(
        "INSERT INTO waiting_list (customer_id, preferred_slot, appliance_problem, priority) VALUES (%s, %s, %s, %s);",
        waitlist,
    )

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Seeded 3 technicians, 14 customers, 10 visits for tomorrow, and 4 waitlist entries.")


if __name__ == "__main__":
    seed_database()