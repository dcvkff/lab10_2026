import psycopg2
from faker import Faker
from tabulate import tabulate
import random

fake = Faker('uk_UA')

DB_HOST = "localhost"
DB_PORT = "5432"
DB_NAME = "lab_database"
DB_USER = "admin"
DB_PASS = "adminpassword"

def connect_db():
    return psycopg2.connect(host=DB_HOST, port=DB_PORT, database=DB_NAME, user=DB_USER, password=DB_PASS)

def create_tables(conn):
    cursor = conn.cursor()
    
    cursor.execute("DROP TABLE IF EXISTS sales, products, clients CASCADE;")

    cursor.execute("""
        CREATE TABLE clients (
            client_id SERIAL PRIMARY KEY,
            company_name VARCHAR(255) NOT NULL,
            entity_type VARCHAR(50) CHECK (entity_type IN ('юридична особа', 'фізична особа')),
            address TEXT,
            phone VARCHAR(20),
            contact_person VARCHAR(100),
            bank_account VARCHAR(50)
        )
    """)

    cursor.execute("""
        CREATE TABLE products (
            product_id SERIAL PRIMARY KEY,
            product_name VARCHAR(255) NOT NULL,
            price DECIMAL(10, 2) NOT NULL,
            stock_quantity INT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE sales (
            sale_id SERIAL PRIMARY KEY,
            sale_date DATE NOT NULL,
            client_id INT REFERENCES clients(client_id),
            product_id INT REFERENCES products(product_id),
            sold_quantity INT NOT NULL,
            discount INT CHECK (discount >= 3 AND discount <= 20),
            payment_method VARCHAR(50) CHECK (payment_method IN ('готівковий', 'безготівковий')),
            needs_delivery BOOLEAN,
            delivery_cost DECIMAL(10, 2)
        )
    """)
    conn.commit()
    cursor.close()
    print("✅ Таблиці успішно створено!")

def insert_fake_data(conn):
    cursor = conn.cursor()
    
    for _ in range(4):
        cursor.execute("""
            INSERT INTO clients (company_name, entity_type, address, phone, contact_person, bank_account)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            fake.company(),
            random.choice(['юридична особа', 'фізична особа']),
            fake.address(),
            fake.phone_number(),
            fake.name(),
            fake.iban()
        ))

    products_list = ['Ноутбук', 'Мишка', 'Клавіатура', 'Монітор', 'Принтер', 'Кабель HDMI', 'Навушники', 'Веб-камера', 'Килимок', 'Флешка']
    for p_name in products_list:
        cursor.execute("""
            INSERT INTO products (product_name, price, stock_quantity)
            VALUES (%s, %s, %s)
        """, (p_name, round(random.uniform(500.0, 45000.0), 2), random.randint(5, 100)))

    for _ in range(19):
        needs_delivery = fake.boolean()
        cursor.execute("""
            INSERT INTO sales (sale_date, client_id, product_id, sold_quantity, discount, payment_method, needs_delivery, delivery_cost)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            fake.date_between(start_date='-1y', end_date='today'),
            random.randint(1, 4),  # client_id від 1 до 4
            random.randint(1, 10), # product_id від 1 до 10
            random.randint(1, 5),  # кількість
            random.randint(3, 20), # знижка 3-20%
            random.choice(['готівковий', 'безготівковий']),
            needs_delivery,
            round(random.uniform(100.0, 500.0), 2) if needs_delivery else 0.0
        ))

    conn.commit()
    cursor.close()
    print("✅ Фейкові дані (4 клієнта, 10 товарів, 19 продажів) успішно додано!\n")

def run_query(cursor, query, title, params=None):
    print(f"\n{'-'*10} {title} {'-'*10}")
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    if not rows:
        print("Немає даних за цим запитом.")
        return

    colnames = [desc[0] for desc in cursor.description]
    print(tabulate(rows, headers=colnames, tablefmt="psql"))

def execute_queries(conn):
    cursor = conn.cursor()

    query1 = """
        SELECT c.company_name, p.product_name, s.sale_date, s.payment_method
        FROM sales s
        JOIN clients c ON s.client_id = c.client_id
        JOIN products p ON s.product_id = p.product_id
        WHERE s.payment_method = 'готівковий'
        ORDER BY c.company_name ASC;
    """
    run_query(cursor, query1, "1. Продажі готівкою (сортування за назвою клієнта)")

    query2 = """
        SELECT s.sale_id, c.company_name, p.product_name, s.delivery_cost
        FROM sales s
        JOIN clients c ON s.client_id = c.client_id
        JOIN products p ON s.product_id = p.product_id
        WHERE s.needs_delivery = TRUE;
    """
    run_query(cursor, query2, "2. Продажі, по яких потрібна була доставка")

    query3 = """
        SELECT c.company_name,
               SUM(s.sold_quantity * p.price) as total_sum,
               SUM((s.sold_quantity * p.price) * (1 - s.discount / 100.0)) as discounted_sum
        FROM sales s
        JOIN clients c ON s.client_id = c.client_id
        JOIN products p ON s.product_id = p.product_id
        GROUP BY c.company_name;
    """
    run_query(cursor, query3, "3. Сума та сума зі знижкою для кожного клієнта")

    query4 = """
        SELECT c.company_name, p.product_name, s.sale_date, s.sold_quantity
        FROM sales s
        JOIN clients c ON s.client_id = c.client_id
        JOIN products p ON s.product_id = p.product_id
        WHERE s.client_id = %s;
    """
    run_query(cursor, query4, "4. Всі покупки вказаного клієнта (ID = 1)", (1,))

    query5 = """
        SELECT c.company_name, COUNT(s.sale_id) as total_purchases
        FROM sales s
        JOIN clients c ON s.client_id = c.client_id
        GROUP BY c.company_name;
    """
    run_query(cursor, query5, "5. Кількість покупок кожного клієнта")

    query6 = """
        SELECT c.company_name,
               SUM(CASE WHEN s.payment_method = 'готівковий' THEN (s.sold_quantity * p.price) * (1 - s.discount / 100.0) ELSE 0 END) as cash_total,
               SUM(CASE WHEN s.payment_method = 'безготівковий' THEN (s.sold_quantity * p.price) * (1 - s.discount / 100.0) ELSE 0 END) as cashless_total
        FROM sales s
        JOIN clients c ON s.client_id = c.client_id
        JOIN products p ON s.product_id = p.product_id
        GROUP BY c.company_name;
    """
    run_query(cursor, query6, "6. Сума сплат за готівковим та безготівковим розрахунком")

    cursor.close()

if __name__ == "__main__":
    connection = None
    try:
        connection = connect_db()
        create_tables(connection)
        insert_fake_data(connection)
        execute_queries(connection)
    except Exception as e:
        print(f"❌ Помилка: {e}")
    finally:
        if connection:
            connection.close()