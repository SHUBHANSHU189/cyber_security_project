import sqlite3

conn = sqlite3.connect("file_integrity.db")

cursor = conn.cursor()

cursor.execute("SELECT * FROM files")

records = cursor.fetchall()

print("Stored Records:")

for record in records:
    print(record)

conn.close()