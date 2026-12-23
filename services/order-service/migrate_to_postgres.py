"""Migration SQLite (orders.db) -> PostgreSQL  (Lab 8 - Q7).

Ce script :
  1. lit toutes les lignes de orders.db (SQLite),
  2. cree les tables dans PostgreSQL (schema_pg.sql),
  3. copie les lignes, puis affiche les comptes pour verification.
Il peut etre relance sans risque : les lignes deja copiees sont ignorees.
"""
import os
import sqlite3
import sys

import psycopg2

SQLITE_PATH = os.environ.get("ORDER_DB", "orders.db")
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://orders:orders_lab8_pwd@127.0.0.1:5432/ordersdb",
)
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if not os.path.exists(SQLITE_PATH):
        sys.exit(f"Fichier SQLite introuvable : {SQLITE_PATH}")

    # 1. Lecture de SQLite
    lite = sqlite3.connect(SQLITE_PATH)
    lite.row_factory = sqlite3.Row
    orders = lite.execute("SELECT * FROM orders").fetchall()
    items = lite.execute("SELECT * FROM order_items").fetchall()
    lite.close()
    print(f"SQLite     : {len(orders)} commandes, {len(items)} articles")

    # 2. Connexion PostgreSQL + creation des tables
    pg = psycopg2.connect(DATABASE_URL)
    try:
        with pg, pg.cursor() as cur:   # "with pg" = une seule transaction
            with open(os.path.join(HERE, "schema_pg.sql"), encoding="utf-8") as f:
                cur.execute(f.read())

            # 3. Copie des commandes
            for o in orders:
                cur.execute(
                    """INSERT INTO orders (id, user_id, customer_name, customer_address,
                                           customer_city, total, status, created_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (id) DO NOTHING""",
                    (o["id"], o["user_id"], o["customer_name"], o["customer_address"],
                     o["customer_city"], o["total"], o["status"], o["created_at"]),
                )
            # Copie des articles (on garde les memes id)
            for i in items:
                cur.execute(
                    """INSERT INTO order_items (id, order_id, product_id, name, price, quantity)
                       VALUES (%s,%s,%s,%s,%s,%s)
                       ON CONFLICT (id) DO NOTHING""",
                    (i["id"], i["order_id"], i["product_id"], i["name"],
                     i["price"], i["quantity"]),
                )
            # Le compteur automatique repart apres le plus grand id copie
            cur.execute(
                """SELECT setval(pg_get_serial_sequence('order_items','id'),
                                 COALESCE((SELECT MAX(id) FROM order_items), 1),
                                 (SELECT MAX(id) FROM order_items) IS NOT NULL)"""
            )
            cur.execute("SELECT COUNT(*) FROM orders")
            n_o = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM order_items")
            n_i = cur.fetchone()[0]
        print(f"PostgreSQL : {n_o} commandes, {n_i} articles")
        if n_o >= len(orders) and n_i >= len(items):
            print("Migration OK : toutes les lignes SQLite sont presentes.")
        else:
            print("ATTENTION : il manque des lignes.")
    finally:
        pg.close()


if __name__ == "__main__":
    main()
