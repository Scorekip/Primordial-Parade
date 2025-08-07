import tkinter as tk
import ui
 
if __name__ == "__main__":
    root = tk.Tk()
    try:
        root.state('zoomed')  # Windows: maximize window
    except Exception:
        # Fallback for other OS: set to screen size
        root.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}")
    ui.setup_ui(root)
    root.mainloop() 