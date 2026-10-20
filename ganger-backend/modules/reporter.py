import pandas as pd
import os
from datetime import datetime

class MigrationReporter:
    def __init__(self, log_file='migration_report.csv'):
        self.log_file = log_file

    def log_migration(self, project_name, total_files, xml_count, kotlin_count):
        log_entry = {
            'timestamp': [datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
            'project_name': [project_name],
            'total_files': [total_files],
            'xml_files': [xml_count],
            'kotlin_files': [kotlin_count]
        }
        df_new = pd.DataFrame(log_entry)
        if os.path.exists(self.log_file):
            df_existing = pd.read_csv(self.log_file)
            df_combined = pd.concat([df_existing, df_new], ignore_index=True)
            df_combined.to_csv(self.log_file, index=False)
        else:
            df_new.to_csv(self.log_file, index=False)