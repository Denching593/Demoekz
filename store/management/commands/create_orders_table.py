from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = 'Создаёт таблицу Orders, если её нет в базе данных.'

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            # Проверяем, существует ли таблица Orders
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_name = 'Orders'
                )
            """)
            exists = cursor.fetchone()[0]

            if exists:
                # Таблица уже есть — проверяем, есть ли все нужные колонки
                cursor.execute("""
                    SELECT column_name FROM information_schema.columns
                    WHERE table_name = 'Orders'
                """)
                columns = {row[0] for row in cursor.fetchall()}

                added = []

                if 'Status' not in columns:
                    cursor.execute(
                        "ALTER TABLE \"Orders\" ADD COLUMN \"Status\" VARCHAR(20) DEFAULT 'new'"
                    )
                    added.append('Status')

                if 'Pickup_Address' not in columns:
                    cursor.execute(
                        "ALTER TABLE \"Orders\" ADD COLUMN \"Pickup_Address\" VARCHAR(500) DEFAULT ''"
                    )
                    added.append('Pickup_Address')

                if 'Delivery_Date' not in columns:
                    cursor.execute(
                        "ALTER TABLE \"Orders\" ADD COLUMN \"Delivery_Date\" TIMESTAMP NULL"
                    )
                    added.append('Delivery_Date')

                if added:
                    self.stdout.write(self.style.SUCCESS(
                        f'Таблица Orders уже существовала. Добавлены колонки: {", ".join(added)}'
                    ))
                else:
                    self.stdout.write(self.style.SUCCESS(
                        'Таблица Orders уже существует со всеми колонками. Ничего не сделано.'
                    ))
                return

            # Таблицы нет — создаём с нуля
            cursor.execute("""
                CREATE TABLE "Orders" (
                    "ID" SERIAL PRIMARY KEY,
                    "User_ID" INTEGER NOT NULL
                        REFERENCES "Users"("ID") ON DELETE CASCADE,
                    "Product_ID" VARCHAR(50) NOT NULL
                        REFERENCES "Products"("Article") ON DELETE CASCADE,
                    "Quantity" INTEGER NOT NULL,
                    "Order_Date" TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                    "Status" VARCHAR(20) NOT NULL DEFAULT 'new',
                    "Pickup_Address" VARCHAR(500) NOT NULL DEFAULT '',
                    "Delivery_Date" TIMESTAMP NULL
                )
            """)

            self.stdout.write(self.style.SUCCESS(
                'Таблица Orders успешно создана.'
            ))
