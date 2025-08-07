import tkinter as tk
from tkinter import ttk, messagebox
import json
import os

class AffectionSystem:
    def __init__(self):
        self.affection_data = {}
        self.load_affection_data()
        
    def load_affection_data(self):
        """Load affection data from file"""
        try:
            with open('data/affection_data.json', 'r') as f:
                self.affection_data = json.load(f)
        except FileNotFoundError:
            self.affection_data = {}
            
    def save_affection_data(self):
        """Save affection data to file"""
        os.makedirs('data', exist_ok=True)
        with open('data/affection_data.json', 'w') as f:
            json.dump(self.affection_data, f, indent=2)
            
    def get_affection(self, character_id):
        """Get affection level for a character"""
        return self.affection_data.get(character_id, 0)
        
    def add_affection(self, character_id, amount):
        """Add affection points to a character"""
        current = self.get_affection(character_id)
        self.affection_data[character_id] = min(100, current + amount)
        self.save_affection_data()
        
    def get_affection_level(self, character_id):
        """Get affection level name"""
        affection = self.get_affection(character_id)
        if affection >= 90:
            return "Love"
        elif affection >= 70:
            return "Like"
        elif affection >= 50:
            return "Neutral"
        elif affection >= 30:
            return "Dislike"
        else:
            return "Hate"
            
    def show_ui(self, root, back_callback):
        """Show the affection system UI"""
        self.ui_frame = tk.Frame(root)
        self.ui_frame.pack(expand=True, fill='both')
        
        # Title
        title = tk.Label(self.ui_frame, text="Affection System", font=("Arial", 18))
        title.pack(pady=10)
        
        # Character list
        char_frame = tk.Frame(self.ui_frame)
        char_frame.pack(expand=True, fill='both', padx=20, pady=10)
        
        # Load characters
        try:
            with open('data/characters.json', 'r') as f:
                characters = json.load(f)
        except FileNotFoundError:
            characters = {}
            
        for char_id, char_data in characters.items():
            char_button = tk.Button(char_frame, 
                                  text=f"{char_data['name']} - {self.get_affection_level(char_id)}",
                                  command=lambda c=char_id: self.show_character_affection(c, char_data))
            char_button.pack(pady=2)
            
        # Back button
        back_button = tk.Button(self.ui_frame, text="Back to Menu", command=back_callback)
        back_button.pack(pady=10)
        
    def show_character_affection(self, char_id, char_data):
        """Show detailed affection for a character"""
        affection_window = tk.Toplevel(self.ui_frame)
        affection_window.title(f"{char_data['name']} Affection")
        affection_window.geometry("300x200")
        
        affection = self.get_affection(char_id)
        level = self.get_affection_level(char_id)
        
        tk.Label(affection_window, text=char_data['name'], font=("Arial", 16, "bold")).pack()
        tk.Label(affection_window, text=f"Affection: {affection}/100").pack()
        tk.Label(affection_window, text=f"Level: {level}").pack()
        
        # Progress bar
        progress_frame = tk.Frame(affection_window)
        progress_frame.pack(pady=10)
        
        progress = ttk.Progressbar(progress_frame, length=200, maximum=100, value=affection)
        progress.pack()
        
        # Add affection button
        add_button = tk.Button(affection_window, text="Add Affection (+10)",
                              command=lambda: self.add_affection_and_update(char_id, 10, affection_window))
        add_button.pack(pady=5)
        
    def add_affection_and_update(self, char_id, amount, window):
        """Add affection and update the window"""
        self.add_affection(char_id, amount)
        messagebox.showinfo("Affection", f"Added {amount} affection points!")
        window.destroy()
        # Refresh the UI
        self.show_ui(self.ui_frame.master, lambda: None) 