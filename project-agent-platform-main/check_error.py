import sqlite3

def fix():
    conn = sqlite3.connect('app.db')
    c = conn.cursor()
    c.execute('UPDATE todos SET status="WAITING_FOR_REPLY" WHERE status="EXECUTING"')
    c.execute('UPDATE executions SET status="FAILED", error_message="Process restarted" WHERE status IN ("PENDING", "RUNNING")')
    conn.commit()
    print("Fixed database state")

if __name__ == "__main__":
    fix()
