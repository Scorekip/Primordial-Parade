# element_icons.py
# Element icon management system

import os
import tkinter as tk
from PIL import Image, ImageTk

# Map game elements to the friend's icon designs
ELEMENT_ICON_MAPPING = {
    "Neutral": "Neutral",      # Neutral element
    "Nature": "Nature",        # Nature element
    "Water": "Water",          # Water element
    "Ice": "Ice",              # Ice element
    "Wind": "Wind",            # Wind element
    "Lightning": "Lightning",  # Lightning element
    "Dark": "Dark",            # Dark element
    "Light": "Light",          # Light element
    "Celestial": "Celestial",  # Celestial element
    "Fire": "Fire"             # Fire element
}

# Icon descriptions for reference
ICON_DESCRIPTIONS = {
    "hexagon": "Light gray hexagon with darker border",
    "fire": "Orange flame with smaller red flame inside",
    "water_drop": "Blue teardrop with white highlight",
    "leaf": "Dark green leaf with stem and veins",
    "snowflake": "Light blue six-pointed snowflake",
    "wind": "Three parallel wavy teal lines",
    "lightning": "Jagged yellow lightning bolt",
    "moon": "Dark purple circle with red crescent",
    "sun": "Bright yellow six-pointed star with white center",
    "star": "Light purple star with light blue glow behind"
}

class ElementIconManager:
    def __init__(self, icon_size=24):
        self.icon_size = icon_size
        self.icons = {}
        self.icons_loaded = False
        self.assets_dir = os.path.join(os.path.dirname(__file__), 'assets', 'element_icons')
        
    def load_icons(self):
        """Load element icons from the assets directory"""
        if self.icons_loaded:
            return
            
        # Check if icons directory exists
        if not os.path.exists(self.assets_dir):
            print(f"Warning: Element icons directory not found at {self.assets_dir}")
            print("Please place your friend's element icons in the assets/element_icons/ directory")
            print("Expected files:")
            for element, icon_name in ELEMENT_ICON_MAPPING.items():
                print(f"  {element}: {icon_name}.png")
            return
            
        # Load each icon
        for element, icon_name in ELEMENT_ICON_MAPPING.items():
            # Try both .png and .png.png extensions
            icon_path = os.path.join(self.assets_dir, f"{icon_name}.png")
            if not os.path.exists(icon_path):
                icon_path = os.path.join(self.assets_dir, f"{icon_name}.png.png")
            
            if os.path.exists(icon_path):
                try:
                    image = Image.open(icon_path)
                    image = image.resize((self.icon_size, self.icon_size), Image.Resampling.LANCZOS)
                    self.icons[element] = ImageTk.PhotoImage(image)
                    print(f"Loaded icon for {element}: {icon_path}")
                except Exception as e:
                    print(f"Error loading icon for {element}: {e}")
            else:
                print(f"Warning: Icon file not found for {element}: {icon_name}.png or {icon_name}.png.png")
                
        self.icons_loaded = True
        
    def get_element_icon(self, element_name):
        """Get the icon for a specific element"""
        if not self.icons_loaded:
            self.load_icons()
            
        return self.icons.get(element_name)
        
    def get_icon(self, element_name):
        """Alias for get_element_icon for compatibility"""
        return self.get_element_icon(element_name)
        
    def create_icon_label(self, parent, element_name, size=None):
        """Create a label with the element icon"""
        if not self.icons_loaded:
            self.load_icons()
            
        icon = self.icons.get(element_name)
        if icon:
            label = tk.Label(parent, image=icon, bg=parent.cget('bg') if parent else 'white')
            return label
        else:
            # Fallback to colored text if icon not available
            from elements import ELEMENT_COLORS
            color = ELEMENT_COLORS.get(element_name, "#000000")
            label = tk.Label(parent, text=element_name, fg=color, bg=parent.cget('bg') if parent else 'white')
            return label
            
    def create_icon_with_text(self, parent, element_name, show_text=True, size=None):
        """Create a frame with icon and optionally text"""
        if not self.icons_loaded:
            self.load_icons()
            
        frame = tk.Frame(parent, bg=parent.cget('bg') if parent else 'white')
        
        icon = self.icons.get(element_name)
        if icon:
            icon_label = tk.Label(frame, image=icon, bg=frame.cget('bg'))
            icon_label.pack(side="left", padx=(0, 2))
            
            if show_text:
                from elements import ELEMENT_COLORS
                color = ELEMENT_COLORS.get(element_name, "#000000")
                text_label = tk.Label(frame, text=element_name, fg=color, bg=frame.cget('bg'))
                text_label.pack(side="left")
        else:
            # Fallback to colored text only
            from elements import ELEMENT_COLORS
            color = ELEMENT_COLORS.get(element_name, "#000000")
            text_label = tk.Label(frame, text=element_name, fg=color, bg=frame.cget('bg'))
            text_label.pack(side="left")
            
        return frame

# Global instance
element_icon_manager = ElementIconManager() 