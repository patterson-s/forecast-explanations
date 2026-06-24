#!/usr/bin/env python3

from pathlib import Path
import shutil

def copy_data_files():
    # Re-run this if a newer raw data drop appears in the original FAST repo;
    # destination is this script's own folder (prep/), where
    # extract_forecast_data.py expects to find its source files.
    source_dir = Path(r"C:\Users\spatt\Desktop\FAST\data")
    dest_dir = Path(__file__).parent

    dest_dir.mkdir(exist_ok=True)
    
    files_to_copy = [
        "FAST-Forecast-2025-09-23.parquet",
        "violence_cm_updated.xlsx",
        "cy_covariates.json",
        "ptb_promptv2.json"
    ]
    
    print(f"Copying files from {source_dir} to {dest_dir}")
    print()
    
    for filename in files_to_copy:
        source_file = source_dir / filename
        dest_file = dest_dir / filename
        
        if not source_file.exists():
            print(f"ERROR: Source file not found: {source_file}")
            continue
        
        shutil.copy2(source_file, dest_file)
        print(f"Copied: {filename}")
    
    print()
    print(f"Data copy complete. Files are in: {dest_dir}")

if __name__ == "__main__":
    copy_data_files()