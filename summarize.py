import csv
import os

OUTPUT_FILE = "summary_output.csv"

# row headers
UTIL_MIN = 0
ATTEMPTED = 1
SUCCESS = 2
SUCCESS_RATE = 3
TOTAL_AVG_UTIL = 4
SUCCESS_AVG_UTIL = 5
AVG_TIME = 6
MAX_TIME = 7
RSA = 8

# Get all CSV files in the current directory
csv_files = [f for f in os.listdir() if f.endswith('.csv') and f != OUTPUT_FILE]
summary_all = []

# Process each CSV file
for file_name in csv_files:
    scenario_summary = file_name.split("-")
    # strip the .csv from the last token in the file name so we're left w/ only actual params
    scenario_summary[-1] = scenario_summary[-1][:-4]
    
    with open(file_name, 'r', newline='') as f:
        csv_reader = csv.reader(f)

        # Read and skip header row
        headers = next(csv_reader)
        print(f"Headers: {headers}")

        # Store all rows in a list (excluding header)
        rows = list(csv_reader)
        num_rows = len(rows)
        
        if num_rows < 2:  # Check if we have enough rows
            continue
            
        # Calculate area starting from 1
        area = 1
        bin_size = float(rows[1][UTIL_MIN]) - float(rows[0][UTIL_MIN])
        
        for row in rows[:-1]:
            try:
                success_rate = float(row[SUCCESS_RATE])
                area = area + bin_size * success_rate
            except (ValueError, IndexError):
                print(f"Warning: Invalid data in row: {row}")
                continue
                
        scenario_summary.append(area)
        summary_all.append(scenario_summary)

# write parameters and areas to summary file
with open(OUTPUT_FILE, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(["utilMin", "utilMax", "expectedWeakness", "weaknessThreshold", "distro", "RSA"])
    # RSA is short for relative schedulable area
    # Gives area under each curve assuming all systems with U<=1 are schedulable
    for s in summary_all:
        writer.writerow(s)