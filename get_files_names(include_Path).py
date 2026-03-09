import os
import tkinter as tk
from tkinter import filedialog, messagebox

def choose_folder():
    """Open a dialog to select a folder and update the folder path variable."""
    folder = filedialog.askdirectory(title="Select Folder")
    if folder:
        folder_path.set(folder)

def choose_save_location():
    """Open a dialog to choose where to save the TXT file."""
    file = filedialog.asksaveasfilename(
        title="Select Save Location",
        defaultextension=".txt",
        filetypes=[("Text Files", "*.txt")]
    )
    if file:
        save_path.set(file)

def extract_files():
    """Extract file paths from the chosen folder and save them into a TXT file."""
    folder = folder_path.get()
    save_file = save_path.get()
    include_subdirs = include_subdirs_var.get()

    # Validate required fields
    if not folder or not os.path.isdir(folder):
        messagebox.showerror("Error", "Please select a valid folder first.")
        return
    if not save_file:
        messagebox.showerror("Error", "Please specify a save location for the file.")
        return

    try:
        file_count = 0
        with open(save_file, "w", encoding="utf-8") as f:
            if include_subdirs:
                for root, _, files in os.walk(folder):
                    for file_name in files:
                        f.write(os.path.join(root, file_name) + "\n")
                        file_count += 1
            else:
                for file_name in os.listdir(folder):
                    file_path = os.path.join(folder, file_name)
                    if os.path.isfile(file_path):
                        f.write(file_path + "\n")
                        file_count += 1
        
        messagebox.showinfo("Success", f"Successfully saved {file_count} file names.\nLocation: {save_file}")
    except Exception as e:
        messagebox.showerror("Error", f"An error occurred during processing:\n{str(e)}")

# Setup main window
root = tk.Tk()
root.title("File Name Extractor Tool")
root.geometry("500x300")
root.resizable(False, False)  # Disable window resizing

# Tkinter variables
folder_path = tk.StringVar()
save_path = tk.StringVar()
include_subdirs_var = tk.BooleanVar(value=True)  # Enabled by default

# Create main frame for layout
main_frame = tk.Frame(root, padx=20, pady=15)
main_frame.pack(fill=tk.BOTH, expand=True)

# Folder selection
tk.Label(main_frame, text="Folder Path:", font=("Arial", 10)).grid(row=0, column=0, sticky="w", pady=5)
tk.Entry(main_frame, textvariable=folder_path, width=45, font=("Arial", 9)).grid(row=1, column=0, sticky="we")
tk.Button(main_frame, text="Select Folder", command=choose_folder).grid(row=1, column=1, padx=5)

# Include subdirectories option
tk.Checkbutton(
    main_frame, 
    text="Include files from subdirectories",
    variable=include_subdirs_var,
    font=("Arial", 10)
).grid(row=2, column=0, columnspan=2, sticky="w", pady=10)

# Save location selection
tk.Label(main_frame, text="Save File Path:", font=("Arial", 10)).grid(row=3, column=0, sticky="w", pady=5)
tk.Entry(main_frame, textvariable=save_path, width=45, font=("Arial", 9)).grid(row=4, column=0, sticky="we")
tk.Button(main_frame, text="Select Save Location", command=choose_save_location).grid(row=4, column=1, padx=5)

# Run button
run_btn = tk.Button(
    main_frame, 
    text="Run Extraction", 
    command=extract_files, 
    bg="#4CAF50", 
    fg="white",
    font=("Arial", 10, "bold"),
    padx=15,
    pady=8
)
run_btn.grid(row=5, column=0, columnspan=2, pady=20)

# Configure column weights
main_frame.columnconfigure(0, weight=1)

root.mainloop()
