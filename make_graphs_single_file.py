# File names of csv files indicate scheduling parameters as follows:
# the first number represents minimum per-task utilization.
# the second number represents maximum per-task utilization.
# the third number represents expected SMT vulnerability.
# the fourth number represents the SMT weakness threshold.
# the word at the end (expo or fixed) represents the SMT method.


import itertools
import os
import csv
import matplotlib.pyplot as plt
from matplotlib.pyplot import figure
from scipy.stats import norm
import numpy as np
from scipy.stats import norm
import matplotlib.backends.backend_pdf as pdf
import matplotlib.gridspec as gridspec

NUM_TRIALS = 100
# Add at the top of the file with other constants
COMBINE_METHODS = False

def wilson_interval(p, n, z=1.96):  # z=1.96 for 95% confidence
    denominator = 1 + (z**2)/n
    center = (p + z**2/(2*n))/denominator
    spread = z * np.sqrt((p*(1-p) + z**2/(4*n))/n)/denominator
    return spread

def get_relevant_files():
    csv_files = [f for f in os.listdir() if f.endswith('.csv')]
    grouped_files = {}

    for file in csv_files:
        params = file.split('-')
        if len(params) != 5:
            continue

        util_min, util_max, exp_vuln, weakness_threshold, method = params
        method = method.replace('.csv', '')


        if weakness_threshold == 'inf':
            key = f"{util_min}-{util_max}-{weakness_threshold}"
        else:
            key = f"{util_min}-{util_max}-{float(weakness_threshold) + 1}"
        if key not in grouped_files:
            grouped_files[key] = []
        grouped_files[key].append(file)

    return grouped_files


def read_csv_data(filename):
    util_mins = []
    success_rates = []

    with open(filename, 'r') as f:
        reader = csv.reader(f)
        # Skip header row
        headers = next(reader)
        
        # Process data rows
        for row in reader:
            try:
                util_min = float(row[0])
                success_rate = float(row[3])
                util_mins.append(util_min)
                success_rates.append(success_rate)
            except (ValueError, IndexError):
                continue  # Skip rows that can't be converted or are malformed

    return util_mins, success_rates


def create_graph(files_group, group_key):
    # Separate files by method
    expo_files = [f for f in files_group if f.split('-')[-1].startswith('expo')]
    fixed_files = [f for f in files_group if f.split('-')[-1].startswith('fixed')]
    
    def plot_files(files_by_method, combined=False):
        #plt.figure(figsize=(10, 6))
        plt.figure(figsize=(5,4))
        entries = []
        
        for method, files in files_by_method.items():
            for file in files:
                name = os.path.splitext(file)[0]
                parts = name.split('-')
                if len(parts) != 5:
                    continue
                util_min, util_max, exp_vuln_str, weakness_threshold, _ = parts
                try:
                    exp_vuln = float(exp_vuln_str)
                except ValueError:
                    continue
                
                method_rename = "high-variance" if method == "expo" else "low-variance"
                label = f"$E[M_i]=${exp_vuln_str}"
                if combined:
                    label = f"{method_rename}, {label}"
                
                entries.append({
                    "file": file,
                    "exp_vuln": exp_vuln,
                    "method": method,
                    "method_rename": method_rename,
                    "label": label
                })
        
        # Sort by method (if combined) and expected vulnerability
        if combined:
            # Sort by exp_vuln first
            entries.sort(key=lambda e: e["exp_vuln"])
            # Then sort by method, with 'fixed' (low-variance) first
            entries.sort(key=lambda e: e["method"] != "fixed")  # "fixed" comes before "expo"
        else:
            entries.sort(key=lambda e: e["exp_vuln"])
        
        # Define line styles, markers, and colors for variety
        if combined:
            def get_line_style(method):
                return '-' if method == "fixed" else ':'  # solid for fixed, dotted for expo
                
            markers = ['o', 's', '^', 'D', 'v', '*']
            colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b']
        else:
            # Original styles for separate graphs
            line_styles = ['-', '--', ':', '-.']
            markers = ['o', 's', '^', 'D', 'v', '*', 'p', 'h']
            colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b']

        for idx, e in enumerate(entries):
            util_mins, success_rates = read_csv_data(e["file"])
            util_plot_points = []
            util_range_size = util_mins[1] - util_mins[0]
            for u in util_mins:
                util_plot_points.append(u + util_range_size/2)

            # Calculate confidence intervals
            confidence_intervals = []
            for rate in success_rates:
                margin_error = wilson_interval(rate, NUM_TRIALS)
                confidence_intervals.append(margin_error)

            if combined:
                line_style = get_line_style(e["method"])
            else:
                line_style = line_styles[idx % len(line_styles)]

            plt.plot(util_plot_points, success_rates,
                    linestyle=line_style,
                    marker=markers[idx % len(markers)],
                    color=colors[idx % len(colors)],
                    label=f'{e["label"]}')
            
            plt.errorbar(util_plot_points, success_rates, 
                        yerr=confidence_intervals,
                        linestyle='none',
                        color=colors[idx % len(colors)],
                        capsize=5)

        plt.xlabel('Utilization')
        plt.ylabel('Schedulability Ratio')

        per_task_util = group_key.rsplit('-', 1)[0]
        h = group_key.split('-')[-1]

        if combined:
            title = f'Per-Task Util. ({per_task_util}], \n h={h}'
        else:
            method = list(files_by_method.keys())[0]
            method_rename = "high-variance" if method == "expo" else "low-variance"

            title = f'Per-Task Util. ({per_task_util}], {method_rename} approach \n h={h}'
            
        plt.title(title)
        plt.grid(True)
        
        plt.ylim(0, 1.01)
        plt.xlim(1.0, 1.425)
        plt.legend(bbox_to_anchor=(1.0, 1.0), loc='upper right')  # Restored legend position
        plt.tight_layout()
        
        if combined:
            plt.savefig(f'graph_{group_key}_combined.pdf', bbox_inches='tight')
        else:
            method = list(files_by_method.keys())[0]
            plt.savefig(f'graph_{group_key}_{method}.pdf', bbox_inches='tight')
        plt.close()
    
    # Handle plotting based on COMBINE_METHODS setting
    if COMBINE_METHODS:
        if expo_files or fixed_files:
            files_by_method = {
                'expo': expo_files,
                'fixed': fixed_files
            }
            plot_files(files_by_method, combined=True)
    else:
        if expo_files:
            plot_files({'expo': expo_files})
        if fixed_files:
            plot_files({'fixed': fixed_files})



def main():
    grouped_files = get_relevant_files()
    for group_key, files in grouped_files.items():
        create_graph(files, group_key)


if __name__ == "__main__":
    main()
def plot_results(experiments, output_prefix):
    # Define plotting styles
    line_styles = ['-', '--', ':', '-.']
    markers = ['o', 's', '^', 'D', 'v', '<', '>', 'p']
    colors = ['blue', 'red', 'green', 'purple', 'orange', 'brown', 'pink', 'gray']

    # Group experiments by method
    def group_key(experiment):
        return (experiment['method'], experiment['vulnerability'])

    # Sort experiments by group key
    experiments.sort(key=group_key)
    grouped_experiments = itertools.groupby(experiments, key=group_key)

    # Create separate plots for expo and fixed methods
    for method in ['expo', 'fixed']:
        #plt.figure(figsize=(10, 6))
        plt.figure(figsize=(5, 4))
        
        # Filter and plot experiments for this method
        method_experiments = [e for e in experiments if method in e['method']]
        
        for idx, exp in enumerate(method_experiments):
            util_plot_points = exp['utils']
            success_rates = exp['success_rates']
            confidence_intervals = exp['confidence_intervals']
            
            # Plot the line first for the legend
            plt.plot(util_plot_points, success_rates,
                    linestyle=line_styles[idx % len(line_styles)],
                    marker=markers[idx % len(markers)],
                    color=colors[idx % len(colors)],
                    label=f'{exp["label"]}')
            
            # Add error bars separately (won't show in legend)
            plt.errorbar(util_plot_points, success_rates, 
                        yerr=confidence_intervals,
                        linestyle='none',
                        color=colors[idx % len(colors)],
                        capsize=5)
        
        plt.xlabel('Utilization')
        plt.ylabel('Success Rate')
        #plt.title(f'Success Rate vs. Utilization ({method} method)')
        plt.grid(True)
        plt.legend(bbox_to_anchor=(1.0, 1.0), loc='upper right')
        plt.savefig(f'{output_prefix}_{method}.pdf')
        plt.close()

def create_graphs():
    grouped_files = get_relevant_files()
    
    # Create PDF
    pdf_pages = pdf.PdfPages('all_graphs.pdf')
    
    # Group files by util range for organization
    util_range_groups = {}
    for group_key, files in grouped_files.items():
        util_min, util_max, _ = group_key.split('-')
        util_range = f"{util_min}-{util_max}"
        if util_range not in util_range_groups:
            util_range_groups[util_range] = []
        util_range_groups[util_range].append((group_key, files))

    # Sort util ranges for consistent organization
    sorted_util_ranges = sorted(util_range_groups.keys(), 
                              key=lambda x: (float(x.split('-')[0]), float(x.split('-')[1])))

    for util_range in sorted_util_ranges:
        # Create a section title page
        fig = plt.figure(figsize=(8.5, 11))
        plt.text(0.5, 0.5, f"Utilization Range: {util_range}",
                ha='center', va='center', fontsize=16)
        plt.axis('off')
        pdf_pages.savefig(fig)
        plt.close()

        # Process all h values for this util range
        group_list = sorted(util_range_groups[util_range],
                          key=lambda x: float(x[0].split('-')[2]))  # Sort by h value

        for group_key, files in group_list:
            # Extract h value
            h_value = float(group_key.split('-')[2])
            
            # Create figure with subplot for combined and individual method graphs
            fig = plt.figure(figsize=(8.5, 11))
            gs = gridspec.GridSpec(3, 1, height_ratios=[0.1, 1, 1])
            
            # Add title for this h value
            #title_ax = plt.subplot(gs[0])
            #title_ax.text(0.5, 0.5, f"h = {h_value}",
            #             ha='center', va='center', fontsize=14)
            #title_ax.axis('off')

            # Separate files by method
            expo_files = [f for f in files if f.split('-')[-1].startswith('expo')]
            fixed_files = [f for f in files if f.split('-')[-1].startswith('fixed')]

            # Plot combined graph
            plt.subplot(gs[1])
            plot_single_graph({'expo': expo_files, 'fixed': fixed_files}, 
                            group_key, h_value, combined=True)

            # Plot individual method graphs
            #plt.subplot(gs[2])
            #if expo_files:
            #    plot_single_graph({'expo': expo_files}, group_key, h_value)
            
            # Save the page
            pdf_pages.savefig(fig, bbox_inches='tight')
            plt.close()

    pdf_pages.close()

def plot_single_graph(files_by_method, group_key, h_value, combined=False):
    entries = []
    
    for method, files in files_by_method.items():
        for file in files:
            name = os.path.splitext(file)[0]
            parts = name.split('-')
            if len(parts) != 5:
                continue
            util_min, util_max, exp_vuln_str, weakness_threshold, _ = parts
            try:
                exp_vuln = float(exp_vuln_str)
            except ValueError:
                continue
            
            # Read CSV data and check if it's empty
            util_mins, success_rates = read_csv_data(file)
            if not util_mins or not success_rates:  # Skip empty files
                print(f"Warning: Skipping empty file {file}")
                continue
                
            method_rename = "high-variance" if method == "expo" else "low-variance"
            label = f"$E[M_i]=${exp_vuln_str}"
            if combined:
                label = f"{method_rename}, {label}"
            
            entries.append({
                "file": file,
                "exp_vuln": exp_vuln,
                "method": method,
                "method_rename": method_rename,
                "label": label,
                "util_mins": util_mins,
                "success_rates": success_rates
            })
    
    if not entries:  # If no valid entries were found, return early
        print(f"Warning: No valid data to plot for group {group_key}")
        return
    
    if combined:
        entries.sort(key=lambda e: e["exp_vuln"])
        entries.sort(key=lambda e: e["method"] != "fixed")
    else:
        entries.sort(key=lambda e: e["exp_vuln"])
    
    # Define styles
    if combined:
        def get_line_style(method):
            return '-' if method == "fixed" else ':'
    else:
        line_styles = ['-', '--', ':', '-.']
    
    markers = ['o', 's', '^', 'D', 'v', '*']
    colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b']

    for idx, e in enumerate(entries):
        util_mins = e["util_mins"]
        success_rates = e["success_rates"]
        util_plot_points = []
        util_range_size = util_mins[1] - util_mins[0]
        for u in util_mins:
            util_plot_points.append(u + util_range_size/2)

        confidence_intervals = [wilson_interval(rate, NUM_TRIALS) for rate in success_rates]

        line_style = get_line_style(e["method"]) if combined else line_styles[idx % len(line_styles)]

        plt.plot(util_plot_points, success_rates,
                linestyle=line_style,
                marker=markers[idx % len(markers)],
                color=colors[idx % len(colors)],
                label=f'{e["label"]}')
        
        plt.errorbar(util_plot_points, success_rates, 
                    yerr=confidence_intervals,
                    linestyle='none',
                    color=colors[idx % len(colors)],
                    capsize=5)

    plt.xlabel('Utilization')
    plt.ylabel('Schedulability Ratio')
    
    util_min, util_max, _ = group_key.split('-')
    if combined:
        title = f'Per-Task Util. ({util_min},{util_max}] \n h={h_value}'
    else:
        method = list(files_by_method.keys())[0]
        method_rename = "high-variance" if method == "expo" else "low-variance"
        title = f'Per-Task Util. ({util_min},{util_max}], {method_rename} approach \n h={h_value}'
        
    plt.title(title)
    plt.grid(True)
    plt.ylim(0, 1.01)
    plt.xlim(1.0, 1.425)
    plt.legend(bbox_to_anchor=(1.0, 1.0), loc='upper right')
    plt.tight_layout()

def main():
    create_graphs()

if __name__ == "__main__":
    main()