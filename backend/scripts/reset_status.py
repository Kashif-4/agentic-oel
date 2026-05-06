import os
import glob
import sqlite3

# 1. Delete all extracted images
extracted_dir = os.path.join(os.path.dirname(__file__), "..", "data", "extracted_v3")
for f in glob.glob(os.path.join(extracted_dir, '*.png')):
    try:
        os.remove(f)
    except:
        pass
print('Deleted old images.')

# 2. Reset Database to PENDING
db_path = os.path.join(os.path.dirname(__file__), "..", "data", "pipeline_state.db")
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE papers SET status='PENDING', questions_extracted=0, vlm_completed=0, error_message=NULL")
    conn.commit()
    conn.close()
    print('Reset database to PENDING.')
