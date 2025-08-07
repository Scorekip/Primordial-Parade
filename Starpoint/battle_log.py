import tkinter as tk

class BattleLogger:
    def __init__(self, log_widget, debug_mode_getter=None):
        """
        log_widget: Tkinter Text widget for displaying logs
        debug_mode_getter: Callable that returns True if debug mode is enabled
        """
        self.log_widget = log_widget
        self.log_lines = []
        self.debug_mode_getter = debug_mode_getter or (lambda: False)
        self.characters = {}  # Store character data for element colors
        self._setup_tags()
    
    def set_characters(self, characters):
        """Set character data for element-based turn message colors"""
        self.characters = {char.name: char.element for char in characters}

    def _setup_tags(self):
        # Configure tags for formatting
        self.log_widget.tag_configure('bold', font=('Consolas', 11, 'bold'))
        self.log_widget.tag_configure('red', font=('Consolas', 11, 'bold'), foreground='white')
        self.log_widget.tag_configure('turn', font=('Consolas', 11, 'bold'), foreground='#FFD700')  # Gold for turn messages
        self.log_widget.tag_configure('enemy_turn', font=('Consolas', 11, 'bold'), foreground='#CC0000')  # Darker red for enemy turns
        
        # Element-specific turn message tags
        self.log_widget.tag_configure('turn_neutral', font=('Consolas', 11, 'bold'), foreground='#696969')
        self.log_widget.tag_configure('turn_nature', font=('Consolas', 11, 'bold'), foreground='#188705')
        self.log_widget.tag_configure('turn_water', font=('Consolas', 11, 'bold'), foreground='#1e90ff')
        self.log_widget.tag_configure('turn_ice', font=('Consolas', 11, 'bold'), foreground='#02dbd8')
        self.log_widget.tag_configure('turn_wind', font=('Consolas', 11, 'bold'), foreground='#08bf4c')
        self.log_widget.tag_configure('turn_lightning', font=('Consolas', 11, 'bold'), foreground='#eda509')
        self.log_widget.tag_configure('turn_dark', font=('Consolas', 11, 'bold'), foreground='#24045a')
        self.log_widget.tag_configure('turn_light', font=('Consolas', 11, 'bold'), foreground='#f5e905')
        self.log_widget.tag_configure('turn_celestial', font=('Consolas', 11, 'bold'), foreground='#d35af9')
        self.log_widget.tag_configure('turn_fire', font=('Consolas', 11, 'bold'), foreground='#ff4500')

    def log_msg(self, msg, is_crit=False):
        # Handle tuples from battle system (message, is_crit)
        if isinstance(msg, tuple):
            message, is_crit = msg
            self.log_lines.append((message, is_crit))
        else:
            self.log_lines.append((msg, is_crit))
        
        self.log_widget.config(state='normal')
        self.log_widget.delete(1.0, 'end')
        
        # Dark mode is always enabled
        dark_mode = True
        
        for line in self.log_lines:
            if isinstance(line, tuple):
                message, line_is_crit = line
                if line_is_crit:
                    # Show crits in red and bold
                    self.log_widget.insert('end', message + '\n', ('bold', 'red'))
                else:
                    # Check for turn messages
                    if "'s turn!" in message:
                        # Check if this is a character turn and use their element color
                        character_name = message.split("'s turn!")[0]
                        if character_name in self.characters:
                            element = self.characters[character_name].lower()
                            tag_name = f'turn_{element}'
                            if tag_name in ['turn_neutral', 'turn_nature', 'turn_water', 'turn_ice', 'turn_wind', 'turn_lightning', 'turn_dark', 'turn_light', 'turn_celestial', 'turn_fire']:
                                self.log_widget.insert('end', message + '\n', tag_name)
                            else:
                                self.log_widget.insert('end', message + '\n', 'turn')
                        else:
                            self.log_widget.insert('end', message + '\n', 'turn')
                    elif "turn!" in message and not "cannot act this turn!" in message:
                        self.log_widget.insert('end', message + '\n', 'enemy_turn')
                    else:
                        self.log_widget.insert('end', message + '\n')
            elif isinstance(line, str) and line.startswith('**') and line.endswith('**'):
                # Legacy: bold entire line if wrapped in **
                self.log_widget.insert('end', line.strip('*') + '\n', 'bold')
            else:
                # Check for turn messages in string format
                if "'s turn!" in line:
                    # Check if this is a character turn and use their element color
                    character_name = line.split("'s turn!")[0]
                    if character_name in self.characters:
                        element = self.characters[character_name].lower()
                        tag_name = f'turn_{element}'
                        if tag_name in ['turn_neutral', 'turn_nature', 'turn_water', 'turn_ice', 'turn_wind', 'turn_lightning', 'turn_dark', 'turn_light', 'turn_celestial', 'turn_fire']:
                            self.log_widget.insert('end', line + '\n', tag_name)
                        else:
                            self.log_widget.insert('end', line + '\n', 'turn')
                    else:
                        self.log_widget.insert('end', line + '\n', 'turn')
                elif "turn!" in line and not "cannot act this turn!" in line:
                    self.log_widget.insert('end', line + '\n', 'enemy_turn')
                else:
                    self.log_widget.insert('end', line + '\n')
        self.log_widget.config(state='disabled')
        self.log_widget.see('end')

    def debug_log(self, msg):
        if self.debug_mode_getter():
            self.log_msg(f"[DEBUG] {msg}") 