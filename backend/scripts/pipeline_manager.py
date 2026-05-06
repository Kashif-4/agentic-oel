import sqlite3
import os
import glob
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
DB_PATH = os.path.join(DATA_DIR, "pipeline_state.db")

def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS papers (
            filename TEXT PRIMARY KEY,
            status TEXT DEFAULT 'PENDING',
            questions_extracted INTEGER DEFAULT 0,
            vlm_completed INTEGER DEFAULT 0,
            error_message TEXT,
            last_updated DATETIME
        )
    ''')
    conn.commit()
    conn.close()

def scan_for_new_pdfs():
    """Scans the data directory for new PDFs and adds them to the tracker."""
    import glob
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check all subdirectories in data/ recursively for PDFs
    pdf_files = glob.glob(os.path.join(DATA_DIR, "**", "*.pdf"), recursive=True)
    
    added_count = 0
    for file_path in pdf_files:
        # Ignore things in weird environments like venv
        if "venv" in file_path or "site-packages" in file_path:
             continue
             
        filename = os.path.basename(file_path)
        timestamp = datetime.now().isoformat()
        
        try:
            cursor.execute('''
                INSERT INTO papers (filename, status, last_updated) 
                VALUES (?, ?, ?)
            ''', (filename, 'PENDING', timestamp))
            added_count += 1
        except sqlite3.IntegrityError:
            pass # Already exists
            
    conn.commit()
    conn.close()
    return added_count

def update_status(filename, status, questions_extracted=None, vlm_completed=None, error_message=None):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    timestamp = datetime.now().isoformat()
    
    # Dynamic update query
    updates = ["status = ?", "last_updated = ?"]
    params = [status, timestamp]
    
    if questions_extracted is not None:
        updates.append("questions_extracted = ?")
        params.append(questions_extracted)
    if vlm_completed is not None:
        updates.append("vlm_completed = ?")
        params.append(vlm_completed)
    if error_message is not None:
        updates.append("error_message = ?")
        params.append(error_message)
        
    params.append(filename)
    
    query = f"UPDATE papers SET {', '.join(updates)} WHERE filename = ?"
    cursor.execute(query, tuple(params))
    conn.commit()
    conn.close()

def get_status_report():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT status, COUNT(*) FROM papers GROUP BY status")
    counts = dict(cursor.fetchall())
    
    cursor.execute("SELECT filename, status, questions_extracted, vlm_completed FROM papers ORDER BY last_updated DESC LIMIT 10")
    recent = cursor.fetchall()
    conn.close()
    
    print("\n" + "="*50)
    print(" PIPELINE STATE REPORT ".center(50, "="))
    print("="*50)
    print("TOTAL PAPERS TRACKED:", sum(counts.values()))
    for status, count in counts.items():
        print(f" - {status}: {count}")
    
    print("\nRecent Activity:")
    print(f"{'Filename':<25} | {'Status':<15} | {'Extracted':<10} | {'VLM Done':<10}")
    print("-" * 70)
    for row in recent:
        print(f"{row[0][:23]:<25} | {row[1]:<15} | {row[2]:<10} | {row[3]:<10}")
    print("="*50 + "\n")

if __name__ == "__main__":
    init_db()
    added = scan_for_new_pdfs()
    if added > 0:
        print(f"Scanned directory and found {added} new PDFs to track.")
    get_status_report()
