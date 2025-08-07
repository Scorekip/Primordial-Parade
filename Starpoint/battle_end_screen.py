import tkinter as tk
import os
import json
from tkinter import ttk

class BattleEndScreen:
    def __init__(self, root, result, battle_log):
        self.root = root
        self.result = result
        self.battle_log = battle_log
        
        self.show_end_screen()
        
    def show_end_screen(self):
        """Show the battle end screen"""
        self.end_window = tk.Toplevel(self.root)
        self.end_window.title("Battle End")
        self.end_window.geometry("400x300")
        
        # Result message
        if self.result == "victory":
            result_text = "Victory!"
            color = "green"
        elif self.result == "defeat":
            result_text = "Defeat!"
            color = "red"
        else:
            result_text = "Battle Ended"
            color = "blue"
            
        result_label = tk.Label(self.end_window, text=result_text, 
                              font=("Arial", 18, "bold"), fg=color)
        result_label.pack(pady=20)
        
        # Battle log summary
        log_frame = tk.Frame(self.end_window)
        log_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        tk.Label(log_frame, text="Battle Log:", font=("Arial", 12, "bold")).pack()
        
        log_text = tk.Text(log_frame, height=10, width=40)
        log_text.pack(fill='both', expand=True)
        
        # Add recent battle log messages
        messages = self.battle_log.get_messages()[-10:]  # Last 10 messages
        for message in messages:
            log_text.insert(tk.END, message + "\n")
            
        # Buttons
        button_frame = tk.Frame(self.end_window)
        button_frame.pack(pady=10)
        
        tk.Button(button_frame, text="New Battle", 
                 command=self.new_battle).pack(side='left', padx=5)
        tk.Button(button_frame, text="Main Menu", 
                 command=self.main_menu).pack(side='left', padx=5)
        
    def new_battle(self):
        """Start a new battle"""
        self.end_window.destroy()
        # This would need to be implemented to restart battle
        
    def main_menu(self):
        """Return to main menu"""
        self.end_window.destroy()
        # This would need to be implemented to return to main menu

def get_dark_mode_setting():
    """Get the current dark mode setting."""
    return True  # Dark mode is always enabled

def calculate_stars(party, battle_data=None):
    """
    Calculate stars based on new criteria:
    - 1 star for completing the level
    - 1 star if no character dies (revived characters don't count as dead)
    - 1 star if less than 3 characters die
    """
    stars = 0
    
    # 1 star for completing the level (always awarded)
    stars += 1
    
    # Get death tracking data
    if battle_data and 'character_deaths' in battle_data:
        deaths = battle_data['character_deaths']
        revives = battle_data.get('character_revives', set())
        total_deaths = len(deaths)
        
        print(f"[STAR CALC] Deaths: {deaths}, Revives: {revives}, Total deaths: {total_deaths}")
        
        # 1 star if no character dies
        if total_deaths == 0:
            stars += 1
            print(f"[STAR CALC] +1 star for no deaths")
        
        # 1 star if less than 3 characters die
        if total_deaths < 3:
            stars += 1
            print(f"[STAR CALC] +1 star for less than 3 deaths")
    else:
        # Fallback: if no death tracking, use old system
        total = len(party)
        alive = sum(1 for c in party if c.hp > 0)
        print(f"[STAR CALC] Using fallback system: {alive}/{total} alive")
        if alive == total:
            stars = 3
        elif alive >= max(1, total // 2):
            stars = 2
        elif alive > 0:
            stars = 1
        else:
            stars = 0
    
    print(f"[STAR CALC] Final stars: {stars}")
    return stars

def show_battle_stats(party, enemies, content_frame, level=None, battle_data=None):
    """Display battle statistics after victory."""
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Update unlock progress if this was a level completion
    stars_earned = 0
    if level is not None:
        try:
            DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
            unlock_path = os.path.join(DATA_DIR, 'unlock_progress.json')
            with open(unlock_path, 'r', encoding='utf-8') as f:
                unlocks = json.load(f)
            level_id = level.get('id')
            if level_id:
                stars_per_level = unlocks.get('stars_per_level', {})
                # Calculate stars for this run
                stars_earned = calculate_stars(party, battle_data)
                prev_stars = stars_per_level.get(str(level_id), 0)
                print(f"[BATTLE END] Level {level_id}: earned {stars_earned} stars, previous: {prev_stars}")
                # Always keep the highest stars achieved
                if stars_earned > prev_stars:
                    stars_per_level[str(level_id)] = stars_earned
                    unlocks['stars_per_level'] = stars_per_level
                    print(f"[BATTLE END] Updated stars for level {level_id} to {stars_earned}")
                # Mark as completed
                if str(level_id) not in unlocks.get('completed_levels', []):
                    unlocks.setdefault('completed_levels', []).append(str(level_id))
                    print(f"[BATTLE END] Marked level {level_id} as completed")
                # Remove level_stars if present (cleanup)
                if 'level_stars' in unlocks:
                    del unlocks['level_stars']
                

            with open(unlock_path, 'w', encoding='utf-8') as f:
                json.dump(unlocks, f, indent=2)
                print(f"[BATTLE END] Saved unlock progress")
        except Exception as e:
            print(f"Error updating unlock progress: {e}")
            import traceback
            traceback.print_exc()
    
    # Clear the content frame
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Calculate total damage dealt
    total_damage_dealt = sum(c.total_damage_dealt for c in party)
    
    # Main frame for stats
    main_frame = tk.Frame(content_frame, bg="black" if dark_mode else "#f0f0f0")
    main_frame.pack(fill="both", expand=True, padx=40, pady=40)
    
    # Title
    title_label = tk.Label(main_frame, text="BATTLE SUMMARY", 
                          font=("Arial", 28, "bold"), bg="black" if dark_mode else "#f0f0f0", fg="white" if dark_mode else "#2c3e50")
    title_label.pack(pady=(0, 30))
    
    # Stars earned display
    if level is not None:
        stars_frame = tk.Frame(main_frame, bg="black" if dark_mode else "#ecf0f1", relief="groove", borderwidth=4)
        stars_frame.pack(fill="x", pady=20, padx=30)
        stars_label = tk.Label(stars_frame, text=f"⭐ Stars Earned: {stars_earned}/3 ⭐", 
                              font=("Arial", 18, "bold"), bg="black" if dark_mode else "#ecf0f1", fg="#FFD700")
        stars_label.pack(pady=12)
    
    # Damage Dealt Section
    section_frame = tk.Frame(main_frame, bg="black" if dark_mode else "#ecf0f1", relief="groove", borderwidth=4)
    section_frame.pack(fill="x", pady=30, padx=30)
    header_label = tk.Label(section_frame, text="Damage Dealt", 
                           font=("Arial", 20, "bold"), bg="black" if dark_mode else "#ecf0f1", fg="#c0392b")
    header_label.pack(pady=12)
    total_label = tk.Label(section_frame, text=f"Total: {total_damage_dealt:,}", 
                          font=("Arial", 18, "bold"), bg="black" if dark_mode else "#ecf0f1", fg="#e67e22")
    total_label.pack(pady=8)
    
    # Individual character stats
    for char in party:
        char_label = tk.Label(section_frame, text=f"{char.name}: {char.total_damage_dealt:,}", 
                             font=("Arial", 16), bg="black" if dark_mode else "#ecf0f1", fg="white" if dark_mode else "#34495e")
        char_label.pack(pady=4)
    
    # Shards earned display (if level was completed)
    if level is not None:
        try:
            print(f"[BATTLE END] Calling award_shards for level {level.get('id')} with {stars_earned} stars")
            shards_earned = award_shards(level.get('id'), stars_earned)
            print(f"[BATTLE END] award_shards returned {shards_earned} shards")
            
            # Save the updated unlock progress after awarding shards
            try:
                from ui import save_unlock_progress
                save_unlock_progress(unlocks)
                print(f"[BATTLE END] Saved unlock progress after awarding shards")
            except Exception as e:
                print(f"[BATTLE END] Error saving unlock progress: {e}")
            currency_frame = tk.Frame(main_frame, bg="black" if dark_mode else "#ecf0f1", relief="groove", borderwidth=4)
            currency_frame.pack(fill="x", pady=20, padx=30)
            if shards_earned > 0:
                currency_label = tk.Label(currency_frame, text=f"🎉 Earned {shards_earned} Shards of Omnipresence! 🎉", 
                                        font=("Arial", 16, "bold"), bg="black" if dark_mode else "#ecf0f1", fg="#FFD700")
                currency_label.pack(pady=12)
            else:
                currency_label = tk.Label(currency_frame, text="No new stars earned - no shards awarded", 
                                        font=("Arial", 14), bg="black" if dark_mode else "#ecf0f1", fg="white" if dark_mode else "#7f8c8d")
                currency_label.pack(pady=12)
        except Exception as e:
            print(f"Error awarding shards: {e}")
            import traceback
            traceback.print_exc()
    
    # Return to level selector button
    return_btn = tk.Button(main_frame, text="Return to Level Selector", 
                          command=lambda: show_level_selector(content_frame), font=("Arial", 16),
                          bg="#333" if dark_mode else "#3498db", fg="white", relief="raised", borderwidth=3)
    return_btn.pack(pady=40) 