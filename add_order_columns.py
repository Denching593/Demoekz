import os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'demoekz_project.settings'
django.setup()
from django.db import connection

with connection.cursor() as cursor:
    cursor.execute("""
        SELECT column_name FROM information_schema.columns 
        WHERE table_name = 'Orders' 
        AND column_name IN ('Status', 'Pickup_Address', 'Delivery_Date')
    """)
    existing = {row[0] for row in cursor.fetchall()}
    print('Существующие колонки:', existing)

    if 'Status' not in existing:
        cursor.execute('ALTER TABLE "Orders" ADD COLUMN "Status" VARCHAR(20) DEFAULT \'new\'')
        print('Добавлена колонка Status')

    if 'Pickup_Address' not in existing:
        cursor.execute('ALTER TABLE "Orders" ADD COLUMN "Pickup_Address" VARCHAR(500) DEFAULT \'\'')
        print('Добавлена колонка Pickup_Address')

    if 'Delivery_Date' not in existing:
        cursor.execute('ALTER TABLE "Orders" ADD COLUMN "Delivery_Date" TIMESTAMP NULL')
        print('Добавлена колонка Delivery_Date')

print('Готово.')
