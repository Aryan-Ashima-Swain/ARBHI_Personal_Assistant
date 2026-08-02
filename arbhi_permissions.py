import os
import json
import tkinter as tk
from tkinter import messagebox

PERMISSIONS_FILE = os.path.abspath("arbhi_permissions.json")

def load_permissions() -> dict:
    if os.path.exists(PERMISSIONS_FILE):
        try:
            with open(PERMISSIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"whitelisted_paths": [], "always_allow_all": False}
    return {"whitelisted_paths": [], "always_allow_all": False}

def save_permissions(data: dict):
    with open(PERMISSIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def is_path_whitelisted(target_path: str) -> bool:
    data = load_permissions()
    if data.get("always_allow_all", False):
        return True
    
    target_abs = os.path.abspath(target_path)
    for path in data.get("whitelisted_paths", []):
        whitelisted_abs = os.path.abspath(path)
        if target_abs == whitelisted_abs or target_abs.startswith(whitelisted_abs + os.sep):
            return True
    return False

def show_permission_dialog(action: str, target_path: str) -> str:
    """
    Displays a custom GUI dialog with 3 options:
    'yes', 'no', 'yes_always'
    """
    result = {"choice": "no"}

    root = tk.Tk()
    root.title("ARBHI Security Permission Request")
    root.geometry("450x220")
    root.resizable(False, False)
    root.attributes("-topmost", True)  # Keep window on top

    # Center window
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f"{width}x{height}+{x}+{y}")

    label_title = tk.Label(root, text="🛡️ ARBHI Security Prompt", font=("Arial", 12, "bold"), fg="#1a73e8")
    label_title.pack(pady=(15, 5))

    msg = f"ARBHI is requesting permission to:\n[{action}]\n\nTarget: {target_path}"
    label_msg = tk.Label(root, text=msg, font=("Arial", 9), wraplength=420, justify="center")
    label_msg.pack(pady=5)

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=15)

    def on_yes():
        result["choice"] = "yes"
        root.destroy()

    def on_no():
        result["choice"] = "no"
        root.destroy()

    def on_yes_always():
        result["choice"] = "yes_always"
        root.destroy()

    btn_yes = tk.Button(btn_frame, text="Yes", width=10, bg="#4CAF50", fg="white", font=("Arial", 9, "bold"), command=on_yes)
    btn_yes.grid(row=0, column=0, padx=5)

    btn_no = tk.Button(btn_frame, text="No", width=10, bg="#f44336", fg="white", font=("Arial", 9, "bold"), command=on_no)
    btn_no.grid(row=0, column=1, padx=5)

    btn_always = tk.Button(btn_frame, text="Yes, don't ask again", width=18, bg="#2196F3", fg="white", font=("Arial", 9, "bold"), command=on_yes_always)
    btn_always.grid(row=0, column=2, padx=5)

    root.protocol("WM_DELETE_WINDOW", on_no)
    root.mainloop()

    return result["choice"]

def check_or_request_permission(action: str, target_path: str) -> bool:
    """
    Checks if path is whitelisted. If not, prompts user visually.
    Options:
    - Yes: returns True once
    - No: returns False
    - Yes, don't ask again: saves directory to whitelisted_paths and returns True
    """
    if is_path_whitelisted(target_path):
        print(f"[SECURITY] Whitelisted access granted for: {target_path}")
        return True

    print(f"[SECURITY] Requesting user permission for: {target_path}")
    choice = show_permission_dialog(action, target_path)

    if choice == "yes":
        print("[SECURITY] Granted one-time access.")
        return True
    elif choice == "yes_always":
        print("[SECURITY] Granted permanent access & whitelisted.")
        data = load_permissions()
        target_dir = target_path if os.path.isdir(target_path) else os.path.dirname(os.path.abspath(target_path))
        if target_dir and target_dir not in data.get("whitelisted_paths", []):
            data.setdefault("whitelisted_paths", []).append(target_dir)
            save_permissions(data)
        return True
    else:
        print("[SECURITY] Access denied by user.")
        return False

if __name__ == "__main__":
    # Test permission prompt
    test_path = os.path.abspath("./test_folder")
    granted = check_or_request_permission("Read Local Directory", test_path)
    print(f"Permission Granted: {granted}")
