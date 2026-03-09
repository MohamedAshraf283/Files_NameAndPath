import os
import tkinter as tk
from tkinter import filedialog, messagebox

def choose_folder():
    folder = filedialog.askdirectory(title="اختر المجلد")
    if folder:
        folder_path.set(folder)

def choose_save_location():
    file = filedialog.asksaveasfilename(
        title="اختر مكان حفظ ملف TXT",
        defaultextension=".txt",
        filetypes=[("ملفات نصية", "*.txt")]
    )
    if file:
        save_path.set(file)

def extract_files():
    folder = folder_path.get()
    save_file = save_path.get()
    include_subdirs = include_subdirs_var.get()

    # التحقق من الحقول المطلوبة
    if not folder or not os.path.isdir(folder):
        messagebox.showerror("خطأ", "الرجاء اختيار مجلد صحيح أولاً")
        return
    if not save_file:
        messagebox.showerror("خطأ", "الرجاء اختيار مكان حفظ الملف")
        return

    try:
        file_count = 0
        with open(save_file, "w", encoding="utf-8") as f:
            if include_subdirs:
                for root, _, files in os.walk(folder):
                    for file_name in files:
                        f.write(file_name + "\n")  # اسم الملف فقط
                        file_count += 1
            else:
                for file_name in os.listdir(folder):
                    file_path = os.path.join(folder, file_name)
                    if os.path.isfile(file_path):
                        f.write(file_name + "\n")  # اسم الملف فقط
                        file_count += 1
        
        messagebox.showinfo("تم", f"تم حفظ {file_count} من أسماء الملفات بنجاح\nفي: {save_file}")
    except Exception as e:
        messagebox.showerror("خطأ", f"حدث خطأ أثناء المعالجة:\n{str(e)}")

# إعداد النافذة
root = tk.Tk()
root.title("أداة استخراج أسماء الملفات")
root.geometry("500x300")
root.resizable(False, False)  # منع تغيير حجم النافذة

# المتغيرات
folder_path = tk.StringVar()
save_path = tk.StringVar()
include_subdirs_var = tk.BooleanVar(value=True)  # تفعيل الخيار افتراضيًا

# إنشاء إطار رئيسي للتنظيم
main_frame = tk.Frame(root, padx=20, pady=15)
main_frame.pack(fill=tk.BOTH, expand=True)

# اختيار مجلد
tk.Label(main_frame, text="مسار المجلد:", font=("Arial", 10)).grid(row=0, column=0, sticky="w", pady=5)
tk.Entry(main_frame, textvariable=folder_path, width=45, font=("Arial", 9)).grid(row=1, column=0, sticky="we")
tk.Button(main_frame, text="📂 اختيار مجلد", command=choose_folder).grid(row=1, column=1, padx=5)

# اختيار هل يشمل المجلدات الفرعية
tk.Checkbutton(
    main_frame, 
    text="تضمين الملفات داخل المجلدات الفرعية",
    variable=include_subdirs_var,
    font=("Arial", 10)
).grid(row=2, column=0, columnspan=2, sticky="w", pady=10)

# اختيار مكان الحفظ
tk.Label(main_frame, text="مسار ملف الحفظ:", font=("Arial", 10)).grid(row=3, column=0, sticky="w", pady=5)
tk.Entry(main_frame, textvariable=save_path, width=45, font=("Arial", 9)).grid(row=4, column=0, sticky="we")
tk.Button(main_frame, text="💾 اختيار مكان الحفظ", command=choose_save_location).grid(row=4, column=1, padx=5)

# زر التنفيذ
run_btn = tk.Button(
    main_frame, 
    text="▶ تشغيل العملية", 
    command=extract_files, 
    bg="#4CAF50", 
    fg="white",
    font=("Arial", 10, "bold"),
    padx=15,
    pady=8
)
run_btn.grid(row=5, column=0, columnspan=2, pady=20)

# ضبط أعمدة الإطار
main_frame.columnconfigure(0, weight=1)

root.mainloop()