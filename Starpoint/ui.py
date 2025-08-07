import tkinter as tk
import json
import os
from battle import start_battle
import math
import time
from elements import ELEMENT_COLORS

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

# Utility functions to load data from JSON files
def load_json(filename):
    with open(os.path.join(DATA_DIR, filename), 'r', encoding='utf-8') as f:
        return json.load(f)

def save_json(filename, data):
    with open(os.path.join(DATA_DIR, filename), 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

def get_characters():
    return load_json('characters.json')

def get_artifacts():
    return load_json('artifacts.json')

def get_levels():
    return load_json('levels.json')

def get_party():
    return load_json('partyslots.json')

def get_unlock_progress():
    return load_json('unlock_progress.json')

def get_gacha_data():
    return load_json('gacha_data.json')

def save_unlock_progress(data):
    save_json('unlock_progress.json', data)

def get_ascension_cost(ascension_level):
    """Calculate the soul fragment cost for the next ascension level"""
    # A1: 20, A2: 40, A3: 60, A4: 80, A5: 100
    return (ascension_level + 1) * 20

def check_and_process_automatic_ascensions():
    """Check all characters for automatic ascensions and process them"""
    unlocks = get_unlock_progress()
    soul_fragments = unlocks.get('soul_fragments', {})
    character_ascensions = unlocks.get('character_ascensions', {})
    
    for character_name, fragments in soul_fragments.items():
        if character_name in unlocks['unlocked_characters']:
            current_ascension = character_ascensions.get(character_name, 0)
            if current_ascension < 5:  # Not at max ascension
                ascension_cost = get_ascension_cost(current_ascension)
                if fragments >= ascension_cost:
                    # Auto-ascend and consume fragments
                    character_ascensions[character_name] = current_ascension + 1
                    soul_fragments[character_name] = fragments - ascension_cost
    
    # Save the updated progress
    save_unlock_progress(unlocks)

def get_class_aggro(character_class):
    """Get aggro value based on character class"""
    aggro_values = {
        "Tank": 6,
        "Warrior": 5,
        "Summon": 5,
        "Healer": 4,
        "Support": 4,
        "Saboteur": 4,
        "Assassin": 3,
        "Caster": 3
    }
    return aggro_values.get(character_class, 3)  # Default to 3 for unknown classes

def perform_gacha_pull(banner_type, pull_type="single"):
    """Perform a gacha pull and return the result"""
    import random
    
    unlocks = get_unlock_progress()
    gacha_data = get_gacha_data()
    
    # Get banner data
    banner = gacha_data['gacha_pools'][banner_type]
    cost = banner['ten_cost'] if pull_type == "ten" else banner['single_cost']
    
    # Check if player has enough currency
    if unlocks['shards'] < cost:
        return None
    
    # Deduct currency
    unlocks['shards'] -= cost
    
    # Get pity counters
    pity = unlocks['gacha_pity']
    
    # Perform pulls
    results = []
    if pull_type == "ten":
        # Perform 10 individual single pulls with proper pity tracking
        for i in range(10):
            result = perform_single_pull(banner, pity)
            results.append(result)
            # Update pity counters after each individual pull
            update_pity_counters(unlocks, banner_type, 1)
    else:
        results = [perform_single_pull(banner, pity)]
        # Update pity counters
        update_pity_counters(unlocks, banner_type, 1)
    
    # Process results and add quantity information for fragments
    processed_results = []
    for result in results:
        item, rarity = result
        quantity = 1  # Default quantity for non-fragments
        
        if "Fragment" in item:
            # Handle soul fragments
            character_name = item.replace("'s Soul Fragment", "")
            current_fragments = unlocks.get('soul_fragments', {}).get(character_name, 0)
            
            # Determine fragment quantity (1-3)
            fragment_quantities = banner.get('fragment_quantities', {})
            roll = random.randint(1, 100)
            if roll <= fragment_quantities.get('1_fragment', 70):
                quantity = 1
            elif roll <= fragment_quantities.get('1_fragment', 70) + fragment_quantities.get('2_fragments', 25):
                quantity = 2
            else:
                quantity = 3
            
            # Check if character is maxed
            if character_name in unlocks['unlocked_characters']:
                current_ascension = unlocks['character_ascensions'].get(character_name, 0)
                if current_ascension >= 5:
                    # Character is maxed, give compensation shards
                    compensation_rates = banner.get('fragment_compensation', {})
                    if "rare" in rarity or character_name in ["Skip", "Noel", "Nimrod", "Ike"]:
                        shards_per_fragment = compensation_rates.get('rare', 10)
                    elif "super_rare" in rarity or character_name in ["Tighnari"]:
                        shards_per_fragment = compensation_rates.get('super_rare', 20)
                    elif "ultra_rare" in rarity or character_name in ["Sunday"]:
                        shards_per_fragment = compensation_rates.get('ultra_rare', 30)
                    elif "primordial" in rarity:
                        shards_per_fragment = compensation_rates.get('primordial', 50)
                    else:
                        shards_per_fragment = 10  # Default
                    
                    unlocks['shards'] += shards_per_fragment * quantity
                else:
                    # Character not maxed, add fragments
                    if 'soul_fragments' not in unlocks:
                        unlocks['soul_fragments'] = {}
                    unlocks['soul_fragments'][character_name] = current_fragments + quantity
                    
                    # Check if we have enough fragments to ascend
                    current_ascension = unlocks['character_ascensions'].get(character_name, 0)
                    ascension_cost = get_ascension_cost(current_ascension)
                    if unlocks['soul_fragments'][character_name] >= ascension_cost:
                        # Ascend character and consume fragments
                        unlocks['character_ascensions'][character_name] = current_ascension + 1
                        unlocks['soul_fragments'][character_name] -= ascension_cost
            else:
                # Character not unlocked, add fragments
                if 'soul_fragments' not in unlocks:
                    unlocks['soul_fragments'] = {}
                unlocks['soul_fragments'][character_name] = current_fragments + quantity
                
                # Check if we have enough fragments to unlock
                if unlocks['soul_fragments'][character_name] >= 20:
                    # Unlock character and consume fragments
                    unlocks['unlocked_characters'].append(character_name)
                    unlocks['character_ascensions'][character_name] = 0
                    unlocks['soul_fragments'][character_name] -= 20
        elif rarity in ["rare", "super_rare", "ultra_rare", "primordial"]:
            # Check if it's a character
            if item in ["Skip", "Noel", "Nimrod", "Ike", "Tighnari", "Sunday"]:
                # Reset pity for the rarity of the character obtained
                pity = unlocks['gacha_pity']
                if rarity == "rare":
                    pity['ten_pull_counter'] = 0
                elif rarity == "super_rare":
                    pity['thirty_pull_counter'] = 0
                elif rarity == "ultra_rare":
                    pity['hundred_pull_counter'] = 0
                elif rarity == "primordial":
                    pity['three_hundred_pull_counter'] = 0
                
                # Check if character is already unlocked
                if item not in unlocks['unlocked_characters']:
                    # First time getting this character - unlock directly
                    unlocks['unlocked_characters'].append(item)
                    unlocks['character_ascensions'][item] = 0
                    
                    # Check if there were existing soul fragments and apply them to ascension
                    if 'soul_fragments' in unlocks and item in unlocks['soul_fragments']:
                        existing_fragments = unlocks['soul_fragments'][item]
                        if existing_fragments > 0:
                            # Apply existing fragments to ascension
                            ascension_cost = get_ascension_cost(0)  # Cost for ascension 0->1
                            if existing_fragments >= ascension_cost:
                                unlocks['character_ascensions'][item] = 1
                                unlocks['soul_fragments'][item] = existing_fragments - ascension_cost
                            else:
                                # Keep remaining fragments for later
                                unlocks['soul_fragments'][item] = existing_fragments
                else:
                    # Character is already unlocked - give 20 soul fragments
                    if 'soul_fragments' not in unlocks:
                        unlocks['soul_fragments'] = {}
                    current_fragments = unlocks['soul_fragments'].get(item, 0)
                    unlocks['soul_fragments'][item] = current_fragments + 20
        elif "Material" in item:
            # Add material to inventory
            material_type = item.split("(")[1].split(")")[0].lower()
            unlocks['artifact_materials'][material_type] = unlocks['artifact_materials'].get(material_type, 0) + 1
        
        # Add quantity information to the result
        processed_results.append((item, rarity, quantity))
    
    # Save progress
    save_unlock_progress(unlocks)
    
    return processed_results

def perform_single_pull(banner, pity):
    """Perform a single gacha pull"""
    import random
    
    # Check guarantees (rarer guarantees take priority)
    if pity['three_hundred_pull_counter'] >= 299:  # 300th pull (Primordial)
        return get_guaranteed_item(banner, "primordial"), "primordial"
    elif pity['hundred_pull_counter'] >= 99:  # 100th pull (Ultra Rare)
        return get_guaranteed_item(banner, "ultra_rare"), "ultra_rare"
    elif pity['thirty_pull_counter'] >= 29:  # 30th pull (Super Rare)
        return get_guaranteed_item(banner, "super_rare"), "super_rare"
    elif pity['ten_pull_counter'] >= 9:  # 10th pull (Rare)
        return get_guaranteed_item(banner, "rare"), "rare"
    
    # Normal pull
    rarity = determine_rarity(banner)
    item = get_item_from_pool(banner, rarity)
    return item, rarity



def determine_rarity(banner):
    """Determine the rarity of the pull based on rates"""
    import random
    
    rates = banner['rates']
    roll = random.randint(1, 100)
    
    cumulative = 0
    for rarity, rate in rates.items():
        cumulative += rate
        if roll <= cumulative:
            return rarity
    
    return "common_mat"  # Fallback

def get_item_from_pool(banner, rarity):
    """Get a random item from the specified rarity pool"""
    import random
    
    items = banner['items'][rarity]
    if not items:
        # Fallback to common material if pool is empty
        return "Artifact Upgrade Material (Common)"
    return random.choice(items)

def get_guaranteed_item(banner, rarity):
    """Get a guaranteed item of the specified rarity"""
    items = banner['items'][rarity]
    if not items:
        # Fallback to a lower rarity if the guaranteed pool is empty
        if rarity == "primordial":
            return get_guaranteed_item(banner, "ultra_rare")
        elif rarity == "ultra_rare":
            return get_guaranteed_item(banner, "super_rare")
        elif rarity == "super_rare":
            return get_guaranteed_item(banner, "rare")
        else:
            return "Artifact Upgrade Material (Common)"
    return items[0]  # Return first item of that rarity

def update_pity_counters(unlocks, banner_type, pull_count):
    """Update pity counters after pulls"""
    pity = unlocks['gacha_pity']
    
    # Update all counters
    pity['ten_pull_counter'] += pull_count
    pity['thirty_pull_counter'] += pull_count
    pity['hundred_pull_counter'] += pull_count
    pity['three_hundred_pull_counter'] += pull_count
    
    # Reset counters when guarantees are triggered
    if pity['ten_pull_counter'] >= 10:
        pity['ten_pull_counter'] = 0
    if pity['thirty_pull_counter'] >= 30:
        pity['thirty_pull_counter'] = 0
    if pity['hundred_pull_counter'] >= 100:
        pity['hundred_pull_counter'] = 0
    if pity['three_hundred_pull_counter'] >= 300:
        pity['three_hundred_pull_counter'] = 0

def get_enemies():
    return load_json('enemies.json')

def save_party_slots(party):
    DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
    party_path = os.path.join(DATA_DIR, 'partyslots.json')
    with open(party_path, 'w', encoding='utf-8') as f:
        json.dump({'current_party': party}, f, indent=2)

def save_equipped_artifacts(equipped_data):
    DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
    equipped_path = os.path.join(DATA_DIR, 'equipped_artifacts.json')
    with open(equipped_path, 'w', encoding='utf-8') as f:
        json.dump(equipped_data, f, indent=2)

def get_equipped_artifacts():
    DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
    equipped_path = os.path.join(DATA_DIR, 'equipped_artifacts.json')
    try:
        with open(equipped_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def get_dark_mode_setting():
    """Check if dark mode is enabled in settings."""
    return True  # Dark mode is always enabled

def can_equip_artifact(artifact, character_name):
    """Check if a character can equip a specific artifact based on restrictions."""
    characters = get_characters()
    char = next((c for c in characters if c['name'] == character_name), None)
    if not char:
        return False
    
    # Check class restrictions
    if artifact.get('allowed_classes') and char.get('classtype') not in artifact['allowed_classes']:
        return False
    
    # Check element restrictions
    if artifact.get('allowed_elements') and char.get('element') not in artifact['allowed_elements']:
        return False
    
    # Check name restrictions
    if artifact.get('allowed_names') and character_name not in artifact['allowed_names']:
        return False
    
    return True

# --- Animated Loading Screen ---
_loading_screen = None
_loading_animating = False

ELEMENT_ORDER = [
    "Neutral", "Nature", "Water", "Ice", "Wind",
    "Lightning", "Dark", "Light", "Celestial", "Fire"
]

# Map element hex colors to Tkinter
ELEMENT_HEX = [ELEMENT_COLORS[e] for e in ELEMENT_ORDER]

DOT_ELEMENT_IDX = [0, 1, 2]  # Use first three elements for dots


def show_loading_screen(root, message="LOADING", duration=None):
    """
    Shows an animated loading screen overlay. Call hide_loading_screen() to remove.
    If duration is set, auto-hides after that many seconds.
    """
    global _loading_screen, _loading_animating
    if _loading_screen is not None:
        return  # Already showing
    _loading_screen = tk.Toplevel(root)
    _loading_screen.overrideredirect(True)
    _loading_screen.attributes("-topmost", True)
    _loading_screen.geometry(f"{root.winfo_width()}x{root.winfo_height()}+{root.winfo_rootx()}+{root.winfo_rooty()}")
    _loading_screen.configure(bg="#222", cursor="watch")
    _loading_screen.lift()
    _loading_screen.transient(root)
    # Center frame
    frame = tk.Frame(_loading_screen, bg="#222")
    frame.place(relx=0.5, rely=0.5, anchor="center")
    # Canvas for stars and text
    canvas = tk.Canvas(frame, width=400, height=220, bg="#222", highlightthickness=0)
    canvas.pack()
    # Animation state
    state = {
        "dot_count": 0,
        "star_offset": 0,
        "frame": 0,
        "max_dots": 3,
        "message": message,
        "canvas": canvas,
        "running": True,
    }
    def animate():
        if not state["running"]:
            return
        canvas.delete("all")
        # Draw rotating stars in a circle
        cx, cy, r = 200, 90, 70
        for i in range(10):
            angle = 2 * math.pi * ((i + state["star_offset"]) % 10) / 10
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            canvas.create_text(x, y, text="★", font=("Arial", 22, "bold"), fill=ELEMENT_HEX[i], anchor="center")
        # Draw LOADING
        canvas.create_text(cx, 150, text=state["message"], font=("Arial", 32, "bold"), fill="#fff", anchor="e")
        # Draw animated dots
        dot_x = cx + 80
        for d in range(state["dot_count"]):
            canvas.create_text(dot_x + d * 18, 150, text=".", font=("Arial", 32, "bold"), fill=ELEMENT_HEX[DOT_ELEMENT_IDX[d]], anchor="w")
        # Animate dots and stars
        state["frame"] += 1
        if state["frame"] % 8 == 0:
            state["dot_count"] = (state["dot_count"] + 1) % (state["max_dots"] + 1)
            if state["dot_count"] == 0:
                state["dot_count"] = 1
            state["star_offset"] = (state["star_offset"] + 1) % 10
        canvas.after(80, animate)
    _loading_animating = True
    animate()
    if duration:
        _loading_screen.after(int(duration * 1000), hide_loading_screen)

def hide_loading_screen():
    """Removes the loading screen overlay if present."""
    global _loading_screen, _loading_animating
    if _loading_screen is not None:
        _loading_animating = False
        _loading_screen.destroy()
        _loading_screen = None

def award_shards(level_id, stars_earned):
    """Award shards for completing a level - progressive system based on highest stars earned"""
    unlocks = get_unlock_progress()
    gacha_data = get_gacha_data()
    
    # Get the highest stars previously earned for this level
    highest_stars_earned = unlocks.get('highest_stars_earned', {})
    prev_highest = highest_stars_earned.get(str(level_id), 0)
    
    # Calculate shards for the new stars only
    # 1 star = 100 shards, 2 stars = 200 shards, 3 stars = 300 shards
    new_stars = max(0, stars_earned - prev_highest)
    shards_earned = new_stars * 100
    
    # Debug logging
    print(f"DEBUG: Level {level_id} completed with {stars_earned} stars (previous highest: {prev_highest})")
    print(f"DEBUG: New stars earned: {new_stars} - Awarding {shards_earned} shards")
    print(f"DEBUG: Full unlocks data: {unlocks}")
    
    # Add to player's shards
    unlocks['shards'] += shards_earned
    
    # Update the highest stars earned for this level
    if stars_earned > prev_highest:
        highest_stars_earned[str(level_id)] = stars_earned
        unlocks['highest_stars_earned'] = highest_stars_earned
    
    # Check if area is completed (all levels 1-12 with 3 stars)
    if level_id == 12:  # Last level of Critter Pass
        check_area_completion(unlocks)
    
    # Save progress
    save_unlock_progress(unlocks)
    
    return shards_earned

def check_area_completion(unlocks):
    """Check if Critter Pass area is completed and award bonus"""
    stars_per_level = unlocks.get('stars_per_level', {})
    total_stars = sum(stars_per_level.get(str(i), 0) for i in range(1, 13))
    
    # Check if all levels 1-12 have 3 stars
    if total_stars >= 36:  # 12 levels * 3 stars
        if "critter_pass" not in unlocks.get('completed_areas', []):
            unlocks['shards'] += 1000  # Area completion bonus
            unlocks.setdefault('completed_areas', []).append("critter_pass")
            return 1000
    return 0

# Main UI setup
def setup_ui(root):
    root.title("Primordial Parade")
    root.geometry("1000x700")

    # Apply dark mode (always enabled)
    root.configure(bg='black')

    menu_frame = tk.Frame(root, bg='black')
    menu_frame.pack(side="left", fill="y", padx=15, pady=15)
    
    content_frame = tk.Frame(root, bg='black')
    content_frame.pack(side="left", fill="both", expand=True, padx=10, pady=10)
    
    title_label = tk.Label(menu_frame, text="Primordial Parade", font=("Arial", 20, "bold"), bg='black', fg='white')
    title_label.pack(pady=10)
    
    char_button = tk.Button(menu_frame, text="Character", width=20, command=lambda: show_character_menu(content_frame), bg='#333', fg='white')
    char_button.pack(pady=5)
    
    party_button = tk.Button(menu_frame, text="Party", width=20, command=lambda: show_party_menu(content_frame), bg='#333', fg='white')
    party_button.pack(pady=5)
    
    level_button = tk.Button(menu_frame, text="Level Selector", width=20, command=lambda: show_level_selector(content_frame), bg='#333', fg='white')
    level_button.pack(pady=5)
    
    gacha_button = tk.Button(menu_frame, text="Gacha", width=20, command=lambda: show_gacha_menu(content_frame), bg='#333', fg='white')
    gacha_button.pack(pady=5)
    
    artifact_button = tk.Button(menu_frame, text="Artifacts", width=20, command=lambda: show_artifact_menu(content_frame), bg='#333', fg='white')
    artifact_button.pack(pady=5)
    
    info_button = tk.Button(menu_frame, text="Info", width=20, command=lambda: show_info(content_frame), bg='#333', fg='white')
    info_button.pack(pady=5)
    
    redeem_button = tk.Button(menu_frame, text="Redeem Code", width=20, command=lambda: show_redeem_code(content_frame), bg='#333', fg='white')
    redeem_button.pack(pady=5)
    
    settings_button = tk.Button(menu_frame, text="Settings", width=20, command=lambda: show_settings_menu(content_frame), bg='#333', fg='white')
    settings_button.pack(pady=5)
    
    exit_button = tk.Button(menu_frame, text="Exit", width=20, command=root.destroy, bg='#333', fg='white')
    exit_button.pack(pady=5)

    show_character_menu(content_frame)

# --- Fix for artifact equipment menu title duplication and proper UI refresh ---

def show_equip_dialog(artifact, content_frame):
    from tkinter import Frame, Label, Button
    # Clear the content frame and show equipment options
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Title
    title_label = Label(content_frame, text=f"Equip {artifact['name']} to:", font=("Arial", 12, "bold"))
    title_label.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Create character selection frame
    char_selection_frame = Frame(content_frame)
    char_selection_frame.pack(fill="x", padx=8, pady=5)
    if dark_mode:
        char_selection_frame.configure(bg='black')
    characters = get_characters()
    unlocks = get_unlock_progress()
    unlocked_chars = unlocks.get('unlocked_characters', [])
    equipped_data = get_equipped_artifacts()
    def can_equip_artifact(artifact, character_name):
        characters = get_characters()
        char = next((c for c in characters if c['name'] == character_name), None)
        if not char:
            return False
        if artifact.get('allowed_classes') and char.get('classtype') not in artifact['allowed_classes']:
            return False
        if artifact.get('allowed_elements') and char.get('element') not in artifact['allowed_elements']:
            return False
        if artifact.get('allowed_names') and character_name not in artifact['allowed_names']:
            return False
        return True
    def equip_artifact(artifact_name, character_name):
        # Fix: Don't modify dict while iterating
        to_delete = [char_name for char_name, equipped_artifact in equipped_data.items()
                    if equipped_artifact == artifact_name and char_name != character_name]
        for char_name in to_delete:
                del equipped_data[char_name]
        equipped_data[character_name] = artifact_name
        save_equipped_artifacts(equipped_data)
        show_artifact_menu(content_frame)
    def unequip_artifact(character_name):
        if character_name in equipped_data:
            del equipped_data[character_name]
            save_equipped_artifacts(equipped_data)
            show_artifact_menu(content_frame)
    for char in characters:
        if char['name'] in unlocked_chars:
            char_frame = Frame(char_selection_frame, relief="groove", borderwidth=1)
            char_frame.pack(fill="x", padx=2, pady=1)
            if dark_mode:
                char_frame.configure(bg='black')
            
            can_equip = can_equip_artifact(artifact, char['name'])
            current_equipped = equipped_data.get(char['name'])
            name_text = f"{char['name']} ({char.get('classtype', 'Unknown')})"
            name_color = "#000" if can_equip else "#888"
            name_label = Label(char_frame, text=name_text, font=("Arial", 10, "bold"), fg=name_color)
            name_label.pack(anchor="w", padx=5, pady=1)
            if dark_mode:
                name_label.configure(bg='black', fg='white' if can_equip else '#888')
            if current_equipped:
                status_text = f"Currently equipped: {current_equipped}"
                status_label = Label(char_frame, text=status_text, font=("Arial", 8, "italic"), fg="#666")
                status_label.pack(anchor="w", padx=5)
                if dark_mode:
                    status_label.configure(bg='black', fg='white')
            if can_equip:
                if current_equipped == artifact['name']:
                    unequip_btn = Button(char_frame, text="Unequip", command=lambda c=char['name']: [unequip_artifact(c), show_artifact_menu(content_frame)], 
                           bg="#ff6b6b", fg="white", font=("Arial", 8))
                    unequip_btn.pack(anchor="w", padx=5, pady=1)
                    if dark_mode:
                        unequip_btn.configure(bg='#333', fg='white')
                else:
                    already_equipped_to = None
                    for char_name, equipped_artifact in equipped_data.items():
                        if equipped_artifact == artifact['name'] and char_name != char['name']:
                            already_equipped_to = char_name
                            break
                    if already_equipped_to:
                        equip_btn = Button(char_frame, text=f"Equip (will unequip from {already_equipped_to})", 
                               command=lambda c=char['name']: [equip_artifact(artifact['name'], c), show_artifact_menu(content_frame)], 
                               bg="#ff9800", fg="white", font=("Arial", 8))
                        equip_btn.pack(anchor="w", padx=5, pady=1)
                        if dark_mode:
                            equip_btn.configure(bg='#333', fg='white')
                    else:
                        equip_btn = Button(char_frame, text="Equip", command=lambda c=char['name']: [equip_artifact(artifact['name'], c), show_artifact_menu(content_frame)], 
                               bg="#4CAF50", fg="white", font=("Arial", 8))
                        equip_btn.pack(anchor="w", padx=5, pady=1)
                        if dark_mode:
                            equip_btn.configure(bg='#333', fg='white')
            else:
                cannot_label = Label(char_frame, text="Cannot equip", font=("Arial", 8, "italic"), fg="#888")
                cannot_label.pack(anchor="w", padx=5, pady=1)
                if dark_mode:
                    cannot_label.configure(bg='black', fg='#888')
    back_button = Button(content_frame, text="Back to Artifacts", command=lambda: show_artifact_menu(content_frame), 
           bg="#2196F3", fg="white", font=("Arial", 9))
    back_button.pack(anchor="w", padx=8, pady=5)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_character_menu(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for automatic ascensions first
    check_and_process_automatic_ascensions()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Characters", font=("Arial", 16, "bold"))
    title_label.pack(pady=5)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    btn_frame = tk.Frame(content_frame)
    btn_frame.pack(pady=5)
    if dark_mode:
        btn_frame.configure(bg='black')
    
    # Create main content frame with 50/50 split
    main_content_frame = tk.Frame(content_frame)
    main_content_frame.pack(fill="both", expand=True, padx=10, pady=5)
    if dark_mode:
        main_content_frame.configure(bg='black')
    
    # Left side: Stats and ascension bonuses (50%)
    left_frame = tk.Frame(main_content_frame)
    left_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
    if dark_mode:
        left_frame.configure(bg='black')
    
    # Right side: Abilities (50%)
    right_frame = tk.Frame(main_content_frame)
    right_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
    if dark_mode:
        right_frame.configure(bg='black')
    characters = get_characters()
    unlocks = get_unlock_progress()
    unlocked = unlocks.get('unlocked_characters', [])
    # Desired order
    desired_order = ["Skip", "Noel", "Nimrod", "Sunday", "Tighnari", "Ike"]
    char_dict = {c['name']: c for c in characters}
    ordered_chars = [char_dict[name] for name in desired_order if name in char_dict]
    def show_char_info(char):
        # Clear both frames
        for widget in left_frame.winfo_children():
            widget.destroy()
        for widget in right_frame.winfo_children():
            widget.destroy()
        
        # Get character ascension level for stat calculations
        unlocks = get_unlock_progress()
        character_ascensions = unlocks.get('character_ascensions', {})
        ascension_level = character_ascensions.get(char['name'], 0)
        
        # Calculate enhanced stats with ascension bonuses and artifacts
        base_hp = char.get('max_hp', 0)
        base_atk = char.get('atk', 0)
        base_def = char.get('defense', 0)
        
        # Apply ascension bonuses
        if ascension_level >= 1:
            # Determine ascension bonus based on character rarity (same as battle system)
            ascension_bonus = 1.10  # Default 10% for rare characters
            
            # Super rare characters get 15% bonus
            if char['name'] in ["Tighnari"]:
                ascension_bonus = 1.15
            
            # Ultra rare and primordial characters get 20% bonus
            if char['name'] in ["Sunday", "Placeholder Primordial"]:
                ascension_bonus = 1.20
            
            # Rare characters get 10% bonus (default)
            # No special case needed since all rare characters get 10% by default
            
            base_hp = int(base_hp * ascension_bonus)
            base_atk = int(base_atk * ascension_bonus)
            base_def = int(base_def * ascension_bonus)
        
        # Apply character-specific 3rd ascension bonuses
        if ascension_level >= 3:
            if char['name'] == "Skip":
                base_hp = int(base_hp * 1.15)  # Additional 15% HP
            elif char['name'] == "Noel":
                base_def = int(base_def * 1.15)  # Additional 15% DEF
            elif char['name'] == "Nimrod":
                base_atk = int(base_atk * 1.15)  # Additional 15% ATK
            elif char['name'] == "Ike":
                base_atk = int(base_atk * 1.15)  # Additional 15% ATK
            # Note: Tighnari and Sunday have different 3rd ascension effects (debuff hit rate and next attack boost)
        
        # Check for equipped artifacts
        equipped_artifacts = get_equipped_artifacts()
        equipped_artifact = equipped_artifacts.get(char['name'])
        
        if equipped_artifact:
            # Load artifact data
            artifacts = get_artifacts()
            artifact_data = next((a for a in artifacts if a['name'] == equipped_artifact), None)
            
            if artifact_data:
                # Get artifact upgrade level
                artifact_upgrades = unlocks.get('artifact_upgrades', {})
                upgrade_level = artifact_upgrades.get(equipped_artifact, 0)
                
                # Apply artifact effects
                for effect in artifact_data.get('effects', []):
                    if effect['type'] == 'max_hp_bonus':
                        # Apply upgrade scaling: base value to doubled at max level
                        base_value = effect['value']
                        upgrade_multiplier = 1 + (upgrade_level * 0.1)  # Each level adds 10%
                        hp_bonus = base_value * upgrade_multiplier
                        base_hp = int(base_hp * (1 + hp_bonus))
        
        # Determine character rarity
        def get_character_rarity(char_name):
            if char_name in ["Skip", "Noel", "Nimrod", "Ike"]:
                return "R"  # Rare
            elif char_name == "Tighnari":
                return "SR"  # Super Rare
            elif char_name == "Sunday":
                return "UR"  # Ultra Rare
            else:
                return "P"  # Primordial (default)
        
        rarity = get_character_rarity(char['name'])
        
        # Import element icon manager
        from element_icons import element_icon_manager
        
        # === LEFT SIDE: Stats and Character Info ===
        # Name and Rarity
        name_label = tk.Label(left_frame, text=f"{char['name']}", font=("Arial", 16, "bold"))
        name_label.pack(anchor="w", pady=(0, 5))
        if dark_mode:
            name_label.configure(bg='black', fg='white')
        
        rarity_label = tk.Label(left_frame, text=f"Rarity: {rarity}", font=("Arial", 12))
        rarity_label.pack(anchor="w", pady=(0, 10))
        if dark_mode:
            rarity_label.configure(bg='black', fg='white')
        
        # Element with icon
        element_name = char.get('element', '-')
        element_icon = element_icon_manager.get_element_icon(element_name)
        
        element_frame = tk.Frame(left_frame)
        element_frame.pack(anchor="w", pady=(0, 10))
        if dark_mode:
            element_frame.configure(bg='black')
        
        element_text = tk.Label(element_frame, text=f"Element: {element_name}", font=("Arial", 12))
        element_text.pack(side="left")
        if dark_mode:
            element_text.configure(bg='black', fg='white')
        
        if element_icon:
            icon_label = tk.Label(element_frame, image=element_icon, bg='black' if dark_mode else 'white')
            icon_label.pack(side="left", padx=(5, 0))
            icon_label.image = element_icon
        
        # Class
        class_label = tk.Label(left_frame, text=f"Class: {char.get('classtype', '-')}", font=("Arial", 12))
        class_label.pack(anchor="w", pady=(0, 10))
        if dark_mode:
            class_label.configure(bg='black', fg='white')
        
        # Stats
        stats_frame = tk.Frame(left_frame, relief="groove", borderwidth=2)
        stats_frame.pack(fill="x", pady=(0, 10))
        if dark_mode:
            stats_frame.configure(bg='black')
        
        stats_title = tk.Label(stats_frame, text="STATS", font=("Arial", 14, "bold"))
        stats_title.pack(anchor="w", padx=10, pady=5)
        if dark_mode:
            stats_title.configure(bg='black', fg='white')
        
        stats_text = (
            f"Max HP: {base_hp}\n"
            f"ATK: {base_atk}\n"
            f"DEF: {base_def}"
        )
        stats_label = tk.Label(stats_frame, text=stats_text, font=("Arial", 12), anchor="w", justify="left")
        stats_label.pack(anchor="w", padx=10, pady=(0, 10))
        if dark_mode:
            stats_label.configure(bg='black', fg='white')
        
        # Ascension and Soul Fragments
        ascension_frame = tk.Frame(left_frame, relief="groove", borderwidth=2)
        ascension_frame.pack(fill="x", pady=(0, 10))
        if dark_mode:
            ascension_frame.configure(bg='black')
        
        ascension_title = tk.Label(ascension_frame, text="ASCENSION", font=("Arial", 14, "bold"))
        ascension_title.pack(anchor="w", padx=10, pady=5)
        if dark_mode:
            ascension_title.configure(bg='black', fg='white')
        
        # Ascension level display
        star_display = "★" * ascension_level
        ascension_text = f"Level: {star_display} ({ascension_level}/5)"
        ascension_label = tk.Label(ascension_frame, text=ascension_text, font=("Arial", 12))
        ascension_label.pack(anchor="w", padx=10, pady=(0, 5))
        if dark_mode:
            ascension_label.configure(bg='black', fg='light blue')
        
        # Soul fragment display
        soul_fragments = unlocks.get('soul_fragments', {}).get(char['name'], 0)
        if ascension_level < 5:
            next_ascension_cost = get_ascension_cost(ascension_level)
            fragment_text = f"Soul Fragments: {soul_fragments}/{next_ascension_cost}"
            fragment_label = tk.Label(ascension_frame, text=fragment_text, font=("Arial", 12))
            fragment_label.pack(anchor="w", padx=10, pady=(0, 10))
            if dark_mode:
                fragment_label.configure(bg='black', fg='purple')
        
        # Ascension Bonuses
        if ascension_level > 0:
            bonus_frame = tk.Frame(left_frame, relief="groove", borderwidth=2)
            bonus_frame.pack(fill="x", pady=(0, 10))
            if dark_mode:
                bonus_frame.configure(bg='black')
            
            bonus_title = tk.Label(bonus_frame, text="ASCENSION BONUSES", font=("Arial", 14, "bold"))
            bonus_title.pack(anchor="w", padx=10, pady=5)
            if dark_mode:
                bonus_title.configure(bg='black', fg='#FF6B35')
            
            bonuses = []
            if ascension_level >= 1:
                # Determine ascension bonus based on character rarity
                if char['name'] in ["Tighnari"]:
                    bonuses.append("+15% to all base stats (HP, ATK, DEF)")
                elif char['name'] in ["Sunday", "Placeholder Primordial"]:
                    bonuses.append("+20% to all base stats (HP, ATK, DEF)")
                else:
                    bonuses.append("+10% to all base stats (HP, ATK, DEF)")
            if ascension_level >= 2:
                bonuses.append("+20% to basic attack and skill multipliers")
            if ascension_level >= 3:
                # Character-specific 3rd ascension effects
                if char['name'] == "Skip":
                    bonuses.append("+15% max HP")
                elif char['name'] == "Noel":
                    bonuses.append("+15% defense")
                elif char['name'] == "Nimrod":
                    bonuses.append("+15% attack")
                elif char['name'] == "Ike":
                    bonuses.append("+15% attack")
                elif char['name'] == "Tighnari":
                    bonuses.append("+15% debuff hit rate")
                elif char['name'] == "Sunday":
                    bonuses.append("using skill on an ally makes their next attack deal 25% more dmg")
            if ascension_level >= 4:
                bonuses.append("+20% to ultimate and stellar ultimate multipliers")
            if ascension_level >= 5:
                # Character-specific 5th ascension effects
                if char['name'] == "Skip":
                    bonuses.append("+15% outgoing healing")
                elif char['name'] == "Noel":
                    bonuses.append("+15% shield effect")
                elif char['name'] == "Nimrod":
                    bonuses.append("+15% ult dmg bonus")
                elif char['name'] == "Ike":
                    bonuses.append("+15% energy gain bonus")
                elif char['name'] == "Tighnari":
                    bonuses.append("while tighnari is in the party all allies get a 10% incoming healing boost")
                elif char['name'] == "Sunday":
                    bonuses.append("using skill on an ally increases their atk by 1% for every 100 atk Sunday has for 3 turns")
            
            for bonus in bonuses:
                bonus_label = tk.Label(bonus_frame, text=f"• {bonus}", font=("Arial", 10))
                bonus_label.pack(anchor="w", padx=16, pady=1)
                if dark_mode:
                    bonus_label.configure(bg='black', fg='#666')
        
        # === RIGHT SIDE: Abilities ===
        abilities_title = tk.Label(right_frame, text="ABILITIES", font=("Arial", 16, "bold"))
        abilities_title.pack(anchor="w", pady=(0, 10))
        if dark_mode:
            abilities_title.configure(bg='black', fg='white')
        
        # Load character skills from skills.json
        import os, json
        DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
        with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
            all_skills = json.load(f)
        skill_lookup = {s['name']: s for s in all_skills}
        
        # Get character skills
        skills = char.get('skills', [])
        
        # Display each skill
        for skill in skills:
            skill_data = skill_lookup.get(skill, {'name': skill, 'desc': 'No description'})
            skill_name = skill_data.get('name', 'Unknown')
            skill_desc = skill_data.get('desc', 'No description')
            
            # Update skill descriptions to show actual multiplier values with ascension bonuses
            if ascension_level >= 2 and ('Basic Attack' in skill_name or 'Skill' in skill_name):
                # Find and update multiplier values in the description
                import re
                # Look for patterns like "deals X damage" or "heals X HP" and increase by 20%
                def update_multiplier(match):
                    try:
                        value = int(match.group(1))
                        new_value = int(value * 1.2)  # 20% increase
                        return f"{new_value}"
                    except:
                        return match.group(0)
                
                # Update damage/healing values in the description
                skill_desc = re.sub(r'(\d+)', update_multiplier, skill_desc)
            elif ascension_level >= 4 and ('Ultimate' in skill_name or 'Stellar Ultimate' in skill_name):
                # Find and update multiplier values in the description
                import re
                # Look for patterns like "deals X damage" or "heals X HP" and increase by 20%
                def update_multiplier(match):
                    try:
                        value = int(match.group(1))
                        new_value = int(value * 1.2)  # 20% increase
                        return f"{new_value}"
                    except:
                        return match.group(0)
                
                # Update damage/healing values in the description
                skill_desc = re.sub(r'(\d+)', update_multiplier, skill_desc)
            
            # For Sunday, add the extra effect to the Stellar Ultimate description
            if skill_name == "Sunday's Stellar Ultimate":
                skill_desc += "\nRestores 20 Stellar Charge to the target."
            
            skill_frame = tk.Frame(right_frame, relief="groove", borderwidth=2)
            skill_frame.pack(fill="x", pady=(0, 10))
            if dark_mode:
                skill_frame.configure(bg='black')
            
            skill_name_label = tk.Label(skill_frame, text=skill_name, font=("Arial", 12, "bold"))
            skill_name_label.pack(anchor="w", padx=10, pady=5)
            if dark_mode:
                skill_name_label.configure(bg='black', fg='white')
            
            skill_desc_label = tk.Label(skill_frame, text=skill_desc, font=("Arial", 10), wraplength=450, justify="left")
            skill_desc_label.pack(anchor="w", padx=10, pady=(0, 5))
            if dark_mode:
                skill_desc_label.configure(bg='black', fg='white')
            
            # Show correct cost from skills.json
            cost_parts = []
            if 'cost' in skill_data:
                if 'stellar_charge' in skill_data['cost']:
                    cost_parts.append(f"{skill_data['cost']['stellar_charge']} Stellar Charge")
                if 'energy' in skill_data['cost']:
                    cost_parts.append(f"{skill_data['cost']['energy']} energy")
                if 'sp' in skill_data['cost']:
                    cost_parts.append(f"{skill_data['cost']['sp']} SP")
            elif "Skill" in skill_name:
                cost_parts.append("1 SP")
            elif "Basic Attack" in skill_name:
                cost_parts.append("gives 1 sp")
            
            if cost_parts:
                cost_text = f"Cost: {' + '.join(cost_parts)}"
                cost_label = tk.Label(skill_frame, text=cost_text, font=("Arial", 9, "italic"), fg="blue")
                cost_label.pack(anchor="w", padx=10, pady=(0, 5))
                if dark_mode:
                    cost_label.configure(bg='black', fg='light blue')
        
        # Add passive description after all skills
        if char.get('passive'):
            passive_frame = tk.Frame(right_frame, relief="groove", borderwidth=2)
            passive_frame.pack(fill="x", pady=(0, 10))
            if dark_mode:
                passive_frame.configure(bg='black')
            
            passive_name_label = tk.Label(passive_frame, text=f"{char['name']}'s Passive", font=("Arial", 12, "bold"))
            passive_name_label.pack(anchor="w", padx=10, pady=5)
            if dark_mode:
                passive_name_label.configure(bg='black', fg='white')
            
            passive_desc_label = tk.Label(passive_frame, text=char['passive'], font=("Arial", 10), wraplength=450, justify="left")
            passive_desc_label.pack(anchor="w", padx=10, pady=(0, 5))
            if dark_mode:
                passive_desc_label.configure(bg='black', fg='white')
        
        # Detailed Stats Button
        detailed_stats_button = tk.Button(left_frame, text="Detailed Stats", font=("Arial", 10),
                                        command=lambda: show_detailed_stats(char, dark_mode))
        detailed_stats_button.pack(anchor="w", pady=5)
        if dark_mode:
            detailed_stats_button.configure(bg='#333', fg='white')
        
        def show_detailed_stats(char, dark_mode):
            detailed_window = tk.Toplevel()
            detailed_window.title(f"{char['name']} - Detailed Combat Stats")
            detailed_window.geometry("500x600")
            detailed_window.configure(bg="#f0f0f0" if not dark_mode else "black")
            
            # Create scrollable frame for detailed stats
            canvas = tk.Canvas(detailed_window)
            if dark_mode:
                canvas.configure(bg='black')
            scrollbar = tk.Scrollbar(detailed_window, orient="vertical", command=canvas.yview)
            if dark_mode:
                scrollbar.configure(bg='#333')
            scrollable_frame = tk.Frame(canvas)
            if dark_mode:
                scrollable_frame.configure(bg='black')
            
            scrollable_frame.bind(
                "<Configure>",
                lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
            )
            
            canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
            canvas.configure(yscrollcommand=scrollbar.set)
            
            # Title
            title_label = tk.Label(scrollable_frame, text=f"{char['name']} - Detailed Combat Stats", 
                    font=("Arial", 16, "bold"))
            title_label.pack(pady=10)
            if dark_mode:
                title_label.configure(bg='black', fg='white')
            
            # Get character ascension level for stat calculations
            unlocks = get_unlock_progress()
            character_ascensions = unlocks.get('character_ascensions', {})
            ascension_level = character_ascensions.get(char['name'], 0)
            
            # Calculate detailed stats
            stats = {
                "Incoming Healing Bonus": 0,
                "Outgoing Healing Bonus": 0,
                "Crit Rate": 10,  # Default 10%
                "Crit Damage": 50,  # Default 50%
                "Energy Gain Bonus": char.get('energy_gain_bonus', 0),
                "Stellar Charge Gain Bonus": char.get('stellar_charge_gain_bonus', 0),
                "Debuff Hit Rate": char.get('debuff_hit_rate', 0),
                "Debuff Resist": char.get('debuff_resist', 0),
                "Neutral DMG Bonus": 0,
                "Nature DMG Bonus": 0,
                "Water DMG Bonus": 0,
                "Ice DMG Bonus": 0,
                "Wind DMG Bonus": 0,
                "Lightning DMG Bonus": 0,
                "Dark DMG Bonus": 0,
                "Light DMG Bonus": 0,
                "Celestial DMG Bonus": 0,
                "Fire DMG Bonus": 0,
                "Basic Attack DMG Bonus": 0,
                "Skill DMG Bonus": 0,
                "Ultimate DMG Bonus": 0,
                "Stellar Ultimate DMG Bonus": 0,
                "Follow Up Attack DMG Bonus": 0,
                "Summon DMG Bonus": 0
            }
            
            # Apply character-specific bonuses
            if char['name'] == "Skip":
                stats["Outgoing Healing Bonus"] = 0  # Skip has no outgoing healing bonus in base kit
                # Skip's passive gives incoming healing bonus when allies are below 50% HP
                # This is conditional, so we'll note it separately
            elif char['name'] == "Tighnari":
                if ascension_level >= 3:
                    stats["Debuff Hit Rate"] += 15  # Tighnari's 3rd ascension gives debuff bonus
            
            # Apply ascension bonuses to damage type bonuses
            if ascension_level >= 2:
                stats["Basic Attack DMG Bonus"] += 20  # A2: +20% to basic attack and skill multipliers
                stats["Skill DMG Bonus"] += 20
            if ascension_level >= 4:
                stats["Ultimate DMG Bonus"] += 20  # A4: +20% to ultimate and stellar ultimate multipliers
                stats["Stellar Ultimate DMG Bonus"] += 20
            
            # Apply artifact bonuses
            equipped_artifacts = get_equipped_artifacts()
            equipped_artifact = equipped_artifacts.get(char['name'])
            
            if equipped_artifact:
                artifacts = get_artifacts()
                artifact_data = next((a for a in artifacts if a['name'] == equipped_artifact), None)
                
                if artifact_data:
                    artifact_upgrades = unlocks.get('artifact_upgrades', {})
                    upgrade_level = artifact_upgrades.get(equipped_artifact, 0)
                    
                    for effect in artifact_data.get('effects', []):
                        if effect['type'] == 'healing_bonus':
                            base_value = effect['value']
                            upgrade_multiplier = 1 + (upgrade_level * 0.1)
                            healing_bonus = base_value * upgrade_multiplier
                            stats["Outgoing Healing Bonus"] += healing_bonus
                        elif effect['type'] == 'ult_dmg_bonus':
                            base_value = effect['value']
                            upgrade_multiplier = 1 + (upgrade_level * 0.1)
                            ult_dmg_bonus = base_value * upgrade_multiplier
                            stats["Ultimate DMG Bonus"] += ult_dmg_bonus
            
            # Display stats in organized sections
            # Healing Stats
            healing_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2)
            healing_frame.pack(fill="x", padx=10, pady=5)
            if dark_mode:
                healing_frame.configure(bg='black')
            
            healing_title = tk.Label(healing_frame, text="Healing Stats", font=("Arial", 12, "bold"))
            healing_title.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                healing_title.configure(bg='black', fg='white')
            
            healing_stats = ["Incoming Healing Bonus", "Outgoing Healing Bonus"]
            for stat in healing_stats:
                if stat in stats:
                    stat_label = tk.Label(healing_frame, text=f"{stat}: {stats[stat]}%", font=("Arial", 10))
                    stat_label.pack(anchor="w", padx=16, pady=1)
                    if dark_mode:
                        stat_label.configure(bg='black', fg='white')
            
            # Critical Stats
            crit_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2)
            crit_frame.pack(fill="x", padx=10, pady=5)
            if dark_mode:
                crit_frame.configure(bg='black')
            
            crit_title = tk.Label(crit_frame, text="Critical Stats", font=("Arial", 12, "bold"))
            crit_title.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                crit_title.configure(bg='black', fg='white')
            
            crit_stats = ["Crit Rate", "Crit Damage"]
            for stat in crit_stats:
                if stat in stats:
                    stat_label = tk.Label(crit_frame, text=f"{stat}: {stats[stat]}%", font=("Arial", 10))
                    stat_label.pack(anchor="w", padx=16, pady=1)
                    if dark_mode:
                        stat_label.configure(bg='black', fg='white')
            
            # Effect Stats
            effect_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2)
            effect_frame.pack(fill="x", padx=10, pady=5)
            if dark_mode:
                effect_frame.configure(bg='black')
            
            effect_title = tk.Label(effect_frame, text="Effect Stats", font=("Arial", 12, "bold"))
            effect_title.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                effect_title.configure(bg='black', fg='white')
            
            effect_stats = ["Debuff Hit Rate", "Debuff Resist"]
            for stat in effect_stats:
                if stat in stats:
                    stat_label = tk.Label(effect_frame, text=f"{stat}: {stats[stat]}%", font=("Arial", 10))
                    stat_label.pack(anchor="w", padx=16, pady=1)
                    if dark_mode:
                        stat_label.configure(bg='black', fg='white')
            
            # Resource Stats
            resource_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2)
            resource_frame.pack(fill="x", padx=10, pady=5)
            if dark_mode:
                resource_frame.configure(bg='black')
            
            resource_title = tk.Label(resource_frame, text="Resource Stats", font=("Arial", 12, "bold"))
            resource_title.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                resource_title.configure(bg='black', fg='white')
            
            resource_stats = ["Energy Gain Bonus", "Stellar Charge Gain Bonus"]
            for stat in resource_stats:
                if stat in stats:
                    stat_label = tk.Label(resource_frame, text=f"{stat}: {stats[stat]}%", font=("Arial", 10))
                    stat_label.pack(anchor="w", padx=16, pady=1)
                    if dark_mode:
                        stat_label.configure(bg='black', fg='white')
            
            # Elemental DMG Bonuses
            dmg_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2)
            dmg_frame.pack(fill="x", padx=10, pady=5)
            if dark_mode:
                dmg_frame.configure(bg='black')
            
            dmg_title = tk.Label(dmg_frame, text="Elemental DMG Bonuses", font=("Arial", 12, "bold"))
            dmg_title.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                dmg_title.configure(bg='black', fg='white')
            
            dmg_stats = ["Neutral DMG Bonus", "Nature DMG Bonus", "Water DMG Bonus", "Ice DMG Bonus", 
                        "Wind DMG Bonus", "Lightning DMG Bonus", "Dark DMG Bonus", "Light DMG Bonus", 
                        "Celestial DMG Bonus", "Fire DMG Bonus"]
            for stat in dmg_stats:
                if stat in stats:
                    stat_label = tk.Label(dmg_frame, text=f"{stat}: {stats[stat]}%", font=("Arial", 10))
                    stat_label.pack(anchor="w", padx=16, pady=1)
                    if dark_mode:
                        stat_label.configure(bg='black', fg='white')
            
            # Damage Type Bonuses
            dmg_type_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2)
            dmg_type_frame.pack(fill="x", padx=10, pady=5)
            if dark_mode:
                dmg_type_frame.configure(bg='black')
            
            dmg_type_title = tk.Label(dmg_type_frame, text="Damage Type Bonuses", font=("Arial", 12, "bold"))
            dmg_type_title.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                dmg_type_title.configure(bg='black', fg='white')
            
            dmg_type_stats = ["Basic Attack DMG Bonus", "Skill DMG Bonus", "Ultimate DMG Bonus", 
                             "Stellar Ultimate DMG Bonus", "Follow Up Attack DMG Bonus", "Summon DMG Bonus"]
            for stat in dmg_type_stats:
                if stat in stats:
                    stat_label = tk.Label(dmg_type_frame, text=f"{stat}: {stats[stat]}%", font=("Arial", 10))
                    stat_label.pack(anchor="w", padx=16, pady=1)
                    if dark_mode:
                        stat_label.configure(bg='black', fg='white')
            
            # Pack canvas and scrollbar
            canvas.pack(side="left", fill="both", expand=True)
            scrollbar.pack(side="right", fill="y")
            
            # Configure scrolling
            detailed_window.bind("<MouseWheel>", lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
            
            # Close button
            close_button = tk.Button(detailed_window, text="Close", command=detailed_window.destroy)
            close_button.pack(pady=10)
            if dark_mode:
                close_button.configure(bg='#333', fg='white')

        

    for char in ordered_chars:
        if char['name'] in unlocked:
            # Show stars next to character name based on ascension level
            character_ascensions = unlocks.get('character_ascensions', {})
            ascension_level = character_ascensions.get(char['name'], 0)
            star_display = "★" * ascension_level
            display_name = f"{char['name']} {star_display}"
            char_button = tk.Button(btn_frame, text=display_name, width=15,
                      command=lambda c=char: show_char_info(c))
            char_button.pack(side="left", padx=5)
            if dark_mode:
                char_button.configure(bg='#333', fg='white')
        else:
            locked_button = tk.Button(btn_frame, text=f"{char['name']} (Locked)", width=15,
                      command=lambda n=char['name']: show_locked_message(content_frame, n))
            locked_button.pack(side="left", padx=5)
            if dark_mode:
                locked_button.configure(bg='#333', fg='white')
    if unlocked:
        show_char_info(ordered_chars[0])

def show_locked_message(content_frame, char_name):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Get current soul fragments for this character
    unlocks = get_unlock_progress()
    soul_fragments = unlocks.get('soul_fragments', {}).get(char_name, 0)
    fragments_needed = 20 - soul_fragments
    
    title_label = tk.Label(content_frame, text=f"{char_name} is locked!", font=("Arial", 16, "bold"))
    title_label.pack(pady=20)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Show current progress
    progress_text = f"Current Soul Fragments: {soul_fragments}/20"
    progress_label = tk.Label(content_frame, text=progress_text, font=("Arial", 12))
    progress_label.pack(pady=5)
    if dark_mode:
        progress_label.configure(bg='black', fg='white')
    
    # Show fragments needed
    if fragments_needed > 0:
        needed_text = f"Need {fragments_needed} more soul fragments to unlock!"
        needed_label = tk.Label(content_frame, text=needed_text, font=("Arial", 12))
        needed_label.pack(pady=5)
        if dark_mode:
            needed_label.configure(bg='black', fg='white')
    else:
        unlock_text = "Ready to unlock! Pull this character from gacha."
        unlock_label = tk.Label(content_frame, text=unlock_text, font=("Arial", 12))
        unlock_label.pack(pady=5)
        if dark_mode:
            unlock_label.configure(bg='black', fg='white')
    
    message_label = tk.Label(content_frame, text="Unlock this character through gacha!", font=("Arial", 12))
    message_label.pack(pady=10)
    if dark_mode:
        message_label.configure(bg='black', fg='white')
    
    back_button = tk.Button(content_frame, text="Back to Characters", command=lambda: show_character_menu(content_frame))
    back_button.pack(pady=10)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_party_menu(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Party Menu", font=("Arial", 16, "bold"))
    title_label.pack(pady=8)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    unlocks = get_unlock_progress()
    unlocked = unlocks.get('unlocked_characters', [])
    party_data = get_party()
    party_slots = party_data.get('current_party', [None]*5)
    slot_vars = [tk.StringVar(value=party_slots[i] if party_slots[i] is not None else "Empty") for i in range(5)]

    def update_party_slot(idx, *args):
        chosen = [v.get() for v in slot_vars if v.get() != "Empty"]
        for i, var in enumerate(slot_vars):
            menu = slot_optionmenus[i]["menu"]
            menu.delete(0, "end")
            available_chars = [n for n in unlocked if n not in chosen or n == var.get()]
            for name in ["Empty"] + available_chars:
                menu.add_command(label=name, command=lambda v=var, n=name: v.set(n))
        for i in range(5):
            val = slot_vars[i].get()
            party_slots[i] = val if val != "Empty" else None
        save_party_slots(party_slots)
        if any(slot is not None and slot != "Empty" for slot in party_slots):
            start_btn.config(state="normal")
        else:
            start_btn.config(state="disabled")

    slot_optionmenus = []
    for i in range(5):
        frame = tk.Frame(content_frame)
        frame.pack(pady=4)
        if dark_mode:
            frame.configure(bg='black')
        
        slot_label = tk.Label(frame, text=f"Slot {i+1}: ", font=("Arial", 12))
        slot_label.pack(side="left")
        if dark_mode:
            slot_label.configure(bg='black', fg='white')
        
        var = slot_vars[i]
        om = tk.OptionMenu(frame, var, *["Empty"] + unlocked)
        om.config(width=12)
        if dark_mode:
            om.configure(bg='#333', fg='white')
        om.pack(side="left")
        var.trace("w", lambda *_ , idx=i: update_party_slot(idx))
        slot_optionmenus.append(om)

    # When re-entering the party menu, update the available options to prevent duplicate selection
    chosen = [v.get() for v in slot_vars if v.get() != "Empty"]
    for i, var in enumerate(slot_vars):
        menu = slot_optionmenus[i]["menu"]
        menu.delete(0, "end")
        available_chars = [n for n in unlocked if n not in chosen or n == var.get()]
        for name in ["Empty"] + available_chars:
            menu.add_command(label=name, command=lambda v=var, n=name: v.set(n))

    def choose_level():
        show_level_selector(content_frame)

    # Button frame for party management buttons
    button_frame = tk.Frame(content_frame)
    button_frame.pack(pady=10)
    if dark_mode:
        button_frame.configure(bg='black')
    
    def empty_party():
        # Clear all party slots
        for i in range(5):
            slot_vars[i].set("Empty")
        update_party_slot(0)  # Update all slots
    
    def randomize_party():
        # Get available characters (only unlocked ones)
        available_chars = unlocked.copy()
        if len(available_chars) == 0:
            return  # No characters to randomize with
        
        # Clear current party
        for i in range(5):
            slot_vars[i].set("Empty")
        
        # Randomly fill party slots
        import random
        random.shuffle(available_chars)
        
        # Fill up to 5 slots with available characters
        for i in range(min(5, len(available_chars))):
            slot_vars[i].set(available_chars[i])
        
        update_party_slot(0)  # Update all slots
    
    # Empty Party button
    empty_btn = tk.Button(button_frame, text="Empty Party", font=("Arial", 12, "bold"),
                          command=empty_party, bg='#e74c3c', fg='white')
    empty_btn.pack(side="left", padx=5)
    if dark_mode:
        empty_btn.configure(bg='#e74c3c', fg='white')
    
    # Randomize Party button
    randomize_btn = tk.Button(button_frame, text="Randomize Party", font=("Arial", 12, "bold"),
                              command=randomize_party, bg='#9b59b6', fg='white')
    randomize_btn.pack(side="left", padx=5)
    if dark_mode:
        randomize_btn.configure(bg='#9b59b6', fg='white')
    
    # Choose Level button
    start_btn = tk.Button(button_frame, text="Choose Level", font=("Arial", 12, "bold"),
                          command=choose_level, state="normal" if any(slot is not None and slot != "Empty" for slot in party_slots) else "disabled")
    start_btn.pack(side="left", padx=5)
    if dark_mode:
        start_btn.configure(bg='#333', fg='white')

def show_level_selector(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Level Selector", font=("Arial", 16, "bold"))
    title_label.pack(pady=8)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    test_button = tk.Button(content_frame, text="Test Level", font=("Arial", 12), command=lambda: show_test_level_info(content_frame))
    test_button.pack(pady=8)
    if dark_mode:
        test_button.configure(bg='#333', fg='white')
    
    critter_button = tk.Button(content_frame, text="Critter Pass", font=("Arial", 12), command=lambda: show_critter_pass_levels(content_frame))
    critter_button.pack(pady=8)
    if dark_mode:
        critter_button.configure(bg='#333', fg='white')

def show_critter_pass_levels(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Load stars per level
    unlocks = get_unlock_progress()
    stars_per_level = unlocks.get('stars_per_level', {})
    # Calculate total stars for Critter Pass (levels 1-20)
    total_stars = sum(stars_per_level.get(str(i), 0) for i in range(1, 21))
    
    # Title
    title_label = tk.Label(content_frame, text=f"Critter Pass  ({total_stars}\u2605)", font=("Arial", 16, "bold"))
    title_label.pack(pady=8)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Create main frame for levels with weight distribution
    levels_frame = tk.Frame(content_frame)
    levels_frame.pack(fill="both", expand=True, padx=20, pady=10)
    levels_frame.grid_rowconfigure(0, weight=1)  # Top space
    levels_frame.grid_rowconfigure(4, weight=1)  # Bottom space
    levels_frame.grid_columnconfigure(0, weight=1)  # Full width
    if dark_mode:
        levels_frame.configure(bg='black')
    
    levels = get_levels()
    # Show levels 1-20 (by id) in a grid layout with 5 per row
    current_row = None
    levels_in_current_row = 0
    row_count = 0
    
    for level in levels:
        if 1 <= level.get('id', 0) <= 20:
            stars = stars_per_level.get(str(level['id']), 0)
            label = f"Level {level['id']}  ({stars}\u2605)" if stars else f"Level {level['id']}"
            
            # Create new row every 5 levels
            if levels_in_current_row == 0:
                current_row = tk.Frame(levels_frame)
                current_row.pack(fill="x", pady=20)
                if dark_mode:
                    current_row.configure(bg='black')
                row_count += 1
            
            # Determine button color based on completion status
            if stars > 0:
                # Completed level - use lavender (celestial color)
                button_bg = "#d35af9"  # Celestial color
            else:
                # Incomplete level - use darker blue
                button_bg = "#0a0f4a"  # Darker, more saturated blue
            
            level_button = tk.Button(current_row, text=label, font=("Arial", 14, "bold"), command=lambda lvl=level: show_level_info(content_frame, lvl), bg=button_bg, fg='white')
            level_button.pack(side="left", padx=8, pady=10, fill="both", expand=True)
            level_button.configure(width=12, height=3)
            
            levels_in_current_row += 1
            
            # Start new row after 5 levels
            if levels_in_current_row >= 5:
                levels_in_current_row = 0
    
    # Back button at the bottom
    back_button = tk.Button(content_frame, text="Back", command=lambda: show_level_selector(content_frame))
    back_button.pack(pady=10)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_level_info(content_frame, level):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text=level['name'], font=("Arial", 16, "bold"))
    title_label.pack(pady=6)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Handle wave-based levels
    if 'waves' in level:
        # Multi-wave level
        for wave_idx, wave in enumerate(level['waves'], 1):
            wave_label = tk.Label(content_frame, text=f"Wave {wave['wave']}: {' / '.join(wave['enemies'])}", 
                                font=("Arial", 12, "italic"))
            wave_label.pack(pady=(0, 8))
            if dark_mode:
                wave_label.configure(bg='black', fg='white')
        
        # Use first wave for enemy info display
        enemies_to_show = level['waves'][0]['enemies']
    else:
        # Single wave level
        lineup = ' / '.join(level['enemies'])
        lineup_label = tk.Label(content_frame, text=lineup, font=("Arial", 12, "italic"))
        lineup_label.pack(pady=(0, 8))
        if dark_mode:
            lineup_label.configure(bg='black', fg='white')
        enemies_to_show = level['enemies']
    
    all_enemies = get_enemies()
    enemy_dict = {e['name']: e for e in all_enemies}
    shown = set()
    for enemy_name in enemies_to_show:
        if enemy_name in shown:
            continue
        shown.add(enemy_name)
        e = enemy_dict.get(enemy_name)
        if not e:
            continue
        # --- Patch: Show attack/heal description instead of just ATK stat, no fallback ---
        # Load behavior data
        attack_desc = ''
        passive_desc = ''
        beh = None
        try:
            with open(os.path.join(DATA_DIR, 'enemy_behavior.json'), 'r', encoding='utf-8') as f:
                behavior_sections = json.load(f)
                for section in behavior_sections:
                    if 'enemies' in section:
                        for enemy in section['enemies']:
                            if enemy['enemy'] == enemy_name:
                                beh = enemy
                                break
        except Exception:
            beh = None
        if beh:
            # Collect all attack/heal actions in AI
            action_descs = []
            for rule in beh.get('ai', []):
                for action in rule.get('do', []):
                    if action.get('type') == 'attack':
                        target = action.get('target', 'single')
                        dmg = action.get('damage', None)
                        status = action.get('status', None)
                        if target == 'all':
                            desc = f'Attacks all party members'
                        elif target == 'adjacent':
                            desc = f'Attacks main target and adjacent allies'
                        elif target == 'random':
                            desc = f'Attacks random party member(s)'
                        else:
                            desc = f'Attacks a single party member'
                        if dmg is not None:
                            desc += f' for {dmg} damage'
                        if status:
                            stype = status.get('type', '')
                            chance = status.get('chance', 1.0)
                            duration = status.get('duration', 1)
                            desc += f' [{stype} {int(chance*100)}% {duration}T]'
                        action_descs.append(desc)
                    elif action.get('type') == 'heal':
                        tgt = action.get('target', '')
                        amt = action.get('amount', '')
                        if tgt == 'all_enemies':
                            desc = f'Heals all enemies for {amt} HP'
                        else:
                            desc = f'Heals ({tgt}, {amt})'
                        action_descs.append(desc)
            attack_desc = '\n'.join(action_descs)
            # Add passives for Drill Worm and others
            if enemy_name == 'Drill Worm':
                passive_desc = 'Passive: Burrows underground every other turn, becoming immune to damage.'
            elif enemy_name == 'Flower Dweller':
                passive_desc = ''
            # Add more passives here as needed
        else:
            attack_desc = ''
        # Import element icon manager
        from element_icons import element_icon_manager
        
        frame = tk.Frame(content_frame, relief="groove", borderwidth=2)
        frame.pack(fill="x", padx=20, pady=4)
        if dark_mode:
            frame.configure(bg='black')
        
        # Create enemy info with element icon
        enemy_info_frame = tk.Frame(frame)
        enemy_info_frame.pack(anchor="w", padx=8, pady=4)
        if dark_mode:
            enemy_info_frame.configure(bg='black')
        
        # Add element icon
        element_icon = element_icon_manager.get_element_icon(e['element'])
        if element_icon:
            icon_label = tk.Label(enemy_info_frame, image=element_icon, bg='black' if dark_mode else 'white')
            icon_label.pack(side="left")
            icon_label.image = element_icon  # Keep a reference
        
        # Enemy info text
        block = f"{e['name']}\nElement: {e['element']}.\nHealth: {e['max_hp']}.\nDefense: {e['defense']}."
        if attack_desc:
            block += f"\n{attack_desc}."
        if passive_desc:
            block += f"\n{passive_desc}."
        
        enemy_label = tk.Label(enemy_info_frame, text=block, font=("Consolas", 11), anchor="w", justify="left")
        enemy_label.pack(side="left", padx=(5, 0))
        if dark_mode:
            enemy_label.configure(bg='black', fg='white')
    # Start Battle button
    def do_start_battle():
        party = get_party().get('current_party', [None]*5)
        party = [p for p in party if p and p != "Empty"]
        
        # Handle wave-based levels
        if 'waves' in level:
            # Pass the entire level data for wave handling
            start_battle(party, level['waves'][0]['enemies'], content_frame, level=level)
        else:
            # Single wave level
            start_battle(party, level['enemies'], content_frame, level=level)
    start_button = tk.Button(content_frame, text="Start Battle", font=("Arial", 12, "bold"), command=do_start_battle)
    start_button.pack(pady=8)
    if dark_mode:
        start_button.configure(bg='#333', fg='white')
    
    back_button = tk.Button(content_frame, text="Back", command=lambda: show_critter_pass_levels(content_frame))
    back_button.pack(pady=4)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_test_level_info(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Test Levels", font=("Arial", 16, "bold"))
    title_label.pack(pady=6)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    # Scrollable area for test levels
    outer_frame = tk.Frame(content_frame)
    outer_frame.pack(fill="both", expand=True, padx=10, pady=5)
    if dark_mode:
        outer_frame.configure(bg='black')
    
    canvas = tk.Canvas(outer_frame, borderwidth=0, height=400)
    if dark_mode:
        canvas.configure(bg='black')
    scrollbar = tk.Scrollbar(outer_frame, orient="vertical", command=canvas.yview)
    if dark_mode:
        scrollbar.configure(bg='#333')
    scroll_frame = tk.Frame(canvas)
    if dark_mode:
        scroll_frame.configure(bg='black')
    scroll_frame.bind(
        "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    # Load element colors
    # Test levels (ids 10-19)
    levels = [
        {"id": 10, "name": "Test: Neutral Dummy", "enemy": "Dummy", "element": "Neutral"},
        {"id": 11, "name": "Test: Fire Dummy", "enemy": "Dummy (Fire)", "element": "Fire"},
        {"id": 12, "name": "Test: Water Dummy", "enemy": "Dummy (Water)", "element": "Water"},
        {"id": 13, "name": "Test: Nature Dummy", "enemy": "Dummy (Nature)", "element": "Nature"},
        {"id": 14, "name": "Test: Wind Dummy", "enemy": "Dummy (Wind)", "element": "Wind"},
        {"id": 15, "name": "Test: Lightning Dummy", "enemy": "Dummy (Lightning)", "element": "Lightning"},
        {"id": 16, "name": "Test: Ice Dummy", "enemy": "Dummy (Ice)", "element": "Ice"},
        {"id": 17, "name": "Test: Dark Dummy", "enemy": "Dummy (Dark)", "element": "Dark"},
        {"id": 18, "name": "Test: Light Dummy", "enemy": "Dummy (Light)", "element": "Light"},
        {"id": 19, "name": "Test: Celestial Dummy", "enemy": "Dummy (Celestial)", "element": "Celestial"}
    ]
    for lvl in levels:
        frame = tk.Frame(scroll_frame, relief="groove", borderwidth=2)
        frame.pack(fill="x", padx=20, pady=4)
        if dark_mode:
            frame.configure(bg='black')
        
        color = ELEMENT_COLORS.get(lvl["element"], "#000")
        level_label = tk.Label(frame, text=lvl["name"], font=("Arial", 13, "bold"), fg=color)
        level_label.pack(anchor="w", padx=8, pady=2)
        if dark_mode:
            level_label.configure(bg='black', fg=color)
        
        def make_start(enemy_name):
            return lambda: start_battle(
                [p for p in get_party().get('current_party', [None]*5) if p and p != "Empty"],
                [enemy_name, enemy_name, enemy_name],
                content_frame,
                level=None
            )
        start_button = tk.Button(frame, text="Start Battle", font=("Arial", 12), command=make_start(lvl["enemy"]))
        start_button.pack(anchor="w", padx=8, pady=2)
        if dark_mode:
            start_button.configure(bg='#333', fg='white')
    
    back_button = tk.Button(content_frame, text="Back", command=lambda: show_level_selector(content_frame))
    back_button.pack(pady=4)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_info(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Info", font=("Arial", 16, "bold"))
    title_label.pack(pady=5)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    enemy_button = tk.Button(content_frame, text="Enemy Info", font=("Arial", 12), command=lambda: show_enemy_info_menu(content_frame))
    enemy_button.pack(pady=8)
    if dark_mode:
        enemy_button.configure(bg='#333', fg='white')
    
    gameplay_button = tk.Button(content_frame, text="Gameplay Info", font=("Arial", 12), command=lambda: show_gameplay_info(content_frame))
    gameplay_button.pack(pady=8)
    if dark_mode:
        gameplay_button.configure(bg='#333', fg='white')
    
    back_button = tk.Button(content_frame, text="Back to Menu", command=lambda: show_character_menu(content_frame), font=("Arial", 12))
    back_button.pack(pady=8)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_enemy_info_menu(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Enemy Info", font=("Arial", 16, "bold"))
    title_label.pack(pady=5)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Create menu buttons
    critter_button = tk.Button(content_frame, text="Critter Pass Enemies", font=("Arial", 12), 
              command=lambda: show_critter_pass_enemies(content_frame))
    critter_button.pack(pady=8)
    if dark_mode:
        critter_button.configure(bg='#333', fg='white')
    
    back_button = tk.Button(content_frame, text="Back to Info", command=lambda: show_info(content_frame), font=("Arial", 12))
    back_button.pack(pady=8)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_critter_pass_enemies(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Critter Pass Enemies", font=("Arial", 16, "bold"))
    title_label.pack(pady=5)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    # Scrollable area
    outer_frame = tk.Frame(content_frame)
    outer_frame.pack(fill="both", expand=True, padx=10, pady=5)
    if dark_mode:
        outer_frame.configure(bg='black')
    
    canvas = tk.Canvas(outer_frame, borderwidth=0, height=400)
    if dark_mode:
        canvas.configure(bg='black')
    scrollbar = tk.Scrollbar(outer_frame, orient="vertical", command=canvas.yview)
    if dark_mode:
        scrollbar.configure(bg='#333')
    scroll_frame = tk.Frame(canvas)
    if dark_mode:
        scroll_frame.configure(bg='black')
    scroll_frame.bind(
        "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    enemies = get_enemies()
    # Load enemy behaviors as a dict: name -> behavior dict
    try:
        with open(os.path.join(os.path.dirname(__file__), 'data', 'enemy_behavior.json'), 'r', encoding='utf-8') as f:
            behavior_sections = json.load(f)
            behaviors = {}
            for section in behavior_sections:
                if 'enemies' in section:
                    for enemy in section['enemies']:
                        behaviors[enemy['enemy']] = enemy
    except Exception:
        behaviors = {}
    # Critter Pass section header
    header_label = tk.Label(scroll_frame, text="Critter Pass", font=("Arial", 14, "bold"), fg="#2c3e50")
    header_label.pack(anchor="w", padx=8, pady=(8, 2))
    if dark_mode:
        header_label.configure(bg='black', fg='white')
    shown_dummies = False
    for e in enemies:
        # Handle category headers
        if e['name'].startswith('===') and e['name'].endswith('==='):
            category_name = e['name'].replace('===', '').strip()
            category_color = e.get('color', 'black')
            if dark_mode:
                category_color = e.get('color', 'white')
            
            # Create category header
            category_frame = tk.Frame(scroll_frame)
            category_frame.pack(fill="x", padx=8, pady=(12, 4))
            if dark_mode:
                category_frame.configure(bg='black')
            
            category_label = tk.Label(category_frame, text=category_name, font=("Arial", 16, "bold"), fg=category_color)
            category_label.pack(anchor="w")
            if dark_mode:
                category_label.configure(bg='black')
            continue
        
        # Only show one Dummy entry for all elemental dummies
        if e['name'].startswith('Dummy'):
            if shown_dummies:
                continue
            shown_dummies = True
            dummy_name = 'Dummy (All Elements)'
            dummy_element = 'Any'
            dummy_hp = e['max_hp']
            dummy_def = e['defense']
            frame = tk.Frame(scroll_frame, relief="groove", borderwidth=2)
            frame.pack(fill="x", padx=20, pady=4)
            if dark_mode:
                frame.configure(bg='black')
            
            block = f"{dummy_name}\nElement: {dummy_element}\nHealth: {dummy_hp}\nDefense: {dummy_def}"
            block_label = tk.Label(frame, text=block, font=("Consolas", 11), anchor="w", justify="left")
            block_label.pack(anchor="w", padx=8, pady=4)
            if dark_mode:
                block_label.configure(bg='black', fg='white')
            beh = behaviors.get('Dummy')
            if beh:
                attacks_label = tk.Label(frame, text="Attacks:", font=("Arial", 10, "bold"), fg="#555")
                attacks_label.pack(anchor="w", padx=8, pady=(0, 2))
                if dark_mode:
                    attacks_label.configure(bg='black', fg='white')
                for rule in beh.get('ai', []):
                    for action in rule.get('do', []):
                        desc = ''
                        if action.get('type') == 'attack':
                            target = action.get('target', 'single')
                            dmg = action.get('damage', None)
                            status = action.get('status', None)
                            if target == 'all':
                                desc = f'- Attacks all party members'
                            elif target == 'adjacent':
                                desc = f'- Attacks main target and adjacent allies'
                            elif target == 'random':
                                desc = f'- Attacks random party member(s)'
                            else:
                                desc = f'- Attacks a single party member'
                            if dmg is not None:
                                desc += f' for {dmg} damage'
                            if status:
                                stype = status.get('type', '')
                                chance = status.get('chance', 1.0)
                                duration = status.get('duration', 1)
                                desc += f' [{stype} {int(chance*100)}% {duration}T]'
                        if desc:
                            desc_label = tk.Label(frame, text=desc, font=("Arial", 10), fg="#555")
                            desc_label.pack(anchor="w", padx=16, pady=(0, 1))
                            if dark_mode:
                                desc_label.configure(bg='black', fg='white')
                        elif action.get('type') == 'heal':
                            tgt = action.get('target', '')
                            amt = action.get('amount', '')
                            if tgt == 'all_enemies':
                                desc = f'- Heals all enemies for {amt} HP'
                            else:
                                desc = f'- Heals ({tgt}, {amt})'
                            if desc:
                                heal_label = tk.Label(frame, text=desc, font=("Arial", 10), fg="#555")
                                heal_label.pack(anchor="w", padx=16, pady=(0, 1))
                                if dark_mode:
                                    heal_label.configure(bg='black', fg='white')
                if beh.get('description'):
                    desc_label = tk.Label(frame, text=beh['description'], font=("Arial", 10, "italic"), fg="#888")
                    desc_label.pack(anchor="w", padx=8, pady=(0, 4))
                    if dark_mode:
                        desc_label.configure(bg='black', fg='white')
            else:
                no_data_label = tk.Label(frame, text="No attack data.", font=("Arial", 10, "italic"), fg="#888")
                no_data_label.pack(anchor="w", padx=8, pady=(0, 4))
                if dark_mode:
                    no_data_label.configure(bg='black', fg='white')
            continue
        # Always create a frame for every enemy
        frame = tk.Frame(scroll_frame, relief="groove", borderwidth=2)
        frame.pack(fill="x", padx=20, pady=4)
        if dark_mode:
            frame.configure(bg='black')
        # Custom logic for Crawler, Sparkling, etc.
        attack_desc = ''
        passive_desc = ''
        if e['name'] == 'Crawler':
            attack_desc = 'Attacks main target for 500 damage and deals 250 splash damage to adjacent targets'
        elif e['name'] == 'Sparkling':
            attack_desc = 'Attacks a single target for 700 damage'
            passive_desc = 'Passive: Can attack twice per turn'
        elif e['name'] == 'Bubble Beast':
            attack_desc = 'Phase 1: Attacks single target for 1200 damage with 100% chance to apply bubble (2 turns)\nPhase 2: Attacks all party members for 980 damage'
            passive_desc = 'Passive: While alive, all water enemies take 90% less damage'
        elif e['name'] == 'Lightning Manifestation':
            attack_desc = 'Phase 1: Attacks 3 random party members for 750 damage\nPhase 2: Attacks all party members for 1500 damage and drains 10 energy from each'
            passive_desc = 'Passive: Characters don\'t gain energy from getting hit while alive'
        elif e['name'] == 'Frost Crawler':
            attack_desc = 'Phase 1: Attacks single target for 800 damage with 20% chance to freeze (2 turns)\nPhase 2: Attacks 3 random party members for 200 damage with 10% chance to freeze (2 turns)'
            passive_desc = 'Passive: Summons hail at battle start. Ice enemies heal 10% max HP (max 1000) at start of turn. Non-ice characters take 250 damage at start of turn'
        elif e['name'] == 'Magma Hurdler':
            attack_desc = 'Phase 1: Attacks main target for 700 damage with 400 splash damage to adjacent allies\nPhase 2: Attacks all party members for 500 damage with 60% chance to apply burn (100 damage/turn for 4 turns)'
            passive_desc = 'Passive: Takes 25% less damage and deals 25% less damage for each alive Stone Hurdler (up to 100%)'
        else:
            beh = behaviors.get(e['name'])
            if beh:
                action_descs = []
                for rule in beh.get('ai', []):
                    for action in rule.get('do', []):
                        if action.get('type') == 'attack':
                            target = action.get('target', 'single')
                            dmg = action.get('damage', None)
                            status = action.get('status', None)
                            if target == 'all':
                                desc = f'- Attacks all party members'
                            elif target == 'adjacent':
                                desc = f'- Attacks main target and adjacent allies'
                            elif target == 'random':
                                desc = f'- Attacks random party member(s)'
                            else:
                                desc = f'- Attacks a single party member'
                            if dmg is not None:
                                desc += f' for {dmg} damage'
                            if status:
                                stype = status.get('type', '')
                                chance = status.get('chance', 1.0)
                                duration = status.get('duration', 1)
                                desc += f' [{stype} {int(chance*100)}% {duration}T]'
                            action_descs.append(desc)
                        elif action.get('type') == 'heal':
                            tgt = action.get('target', '')
                            amt = action.get('amount', '')
                            if tgt == 'all_enemies':
                                desc = f'- Heals all enemies for {amt} HP'
                            else:
                                desc = f'- Heals ({tgt}, {amt})'
                            action_descs.append(desc)
                attack_desc = '\n'.join(action_descs)
                if e['name'] == 'Drill Worm':
                    passive_desc = 'Passive: Burrows underground every other turn, becoming immune to damage.'
                elif e['name'] == 'Flower Dweller':
                    passive_desc = ''
        # Import element icon manager
        from element_icons import element_icon_manager
        
        # Create enemy info with element icon
        enemy_info_frame = tk.Frame(frame)
        enemy_info_frame.pack(anchor="w", padx=8, pady=4)
        if dark_mode:
            enemy_info_frame.configure(bg='black')
        
        # Add element icon
        element_icon = element_icon_manager.get_element_icon(e['element'])
        if element_icon:
            icon_label = tk.Label(enemy_info_frame, image=element_icon, bg='black' if dark_mode else 'white')
            icon_label.pack(side="left")
            icon_label.image = element_icon  # Keep a reference
        
        # Enemy info text
        block = f"{e['name']}\nElement: {e['element']}\nHealth: {e['max_hp']}\nDefense: {e['defense']}"
        # Add debuff resist stat if it exists
        if 'debuff_resist' in e:
            block += f"\nDebuff Resist: {e['debuff_resist']}%"
        if attack_desc:
            block += f"\n{attack_desc}"
        if passive_desc:
            block += f"\n{passive_desc}"
        
        block_label = tk.Label(enemy_info_frame, text=block, font=("Consolas", 11), anchor="w", justify="left")
        block_label.pack(side="left", padx=(5, 0))
        if dark_mode:
            block_label.configure(bg='black', fg='white')
    back_button = tk.Button(content_frame, text="Back to Enemy Info", command=lambda: show_enemy_info_menu(content_frame), font=("Arial", 12))
    back_button.pack(pady=8)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_gameplay_info(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    text_widget = tk.Text(content_frame, wrap="word", font=("Arial", 12), height=30, width=80)
    text_widget.pack(padx=10, pady=10, fill="both", expand=True)
    if dark_mode:
        text_widget.configure(bg='black', fg='white')
    text_widget.config(state="normal")
    from elements import ELEMENT_COLORS
    def insert_colored_text(text, color="black"):
        text_widget.insert("end", text, color)
        text_widget.tag_config(color, foreground=color)
    text_widget.insert("1.0", "Primordial Parade\n")
    text_widget.insert("end", "===========\n\n")
    text_widget.insert("end", "SP (Skill Points):\n")
    text_widget.insert("end", "  - SP is shared by the party.\n")
    text_widget.insert("end", "  - Start battle with 5 SP, max is 7 SP.\n")
    text_widget.insert("end", "  - Basic attacks can generate SP, skills consume SP.\n\n")
    text_widget.insert("end", "Defense:\n")
    text_widget.insert("end", "  - Each 100 Def reduces damage taken by 1%.\n")
    text_widget.insert("end", "  - Max reduction cap: 80%.\n\n")
    text_widget.insert("end", "Energy Gain Methods:\n")
    text_widget.insert("end", "  - Getting hit gives 5 energy to the character that got hit.\n")
    text_widget.insert("end", "  - Using a basic attack gives 20 energy.\n")
    text_widget.insert("end", "  - Using a skill gives 40 energy.\n")
    text_widget.insert("end", "  - Defeating an enemy gives 10 energy.\n\n")
    text_widget.insert("end", "Buffs and Debuffs:\n")
    text_widget.insert("end", "  - Unless stated otherwise, buffs and debuffs cannot stack.\n")
    text_widget.insert("end", "  - Buff and debuff duration decreases at the end of the character's/enemy's turn.\n\n")
    text_widget.insert("end", "Type Effectiveness:\n")
    text_widget.insert("end", "-------------------\n")
    text_widget.insert("end", "The following elements deal 25% more damage to the next in the cycle:\n")
    text_widget.insert("end", "  ")
    insert_colored_text("Fire", ELEMENT_COLORS["Fire"])
    text_widget.insert("end", " → ")
    insert_colored_text("Nature", ELEMENT_COLORS["Nature"])
    text_widget.insert("end", " → ")
    insert_colored_text("Water", ELEMENT_COLORS["Water"])
    text_widget.insert("end", " → ")
    insert_colored_text("Fire", ELEMENT_COLORS["Fire"])
    text_widget.insert("end", "\n  ")
    insert_colored_text("Wind", ELEMENT_COLORS["Wind"])
    text_widget.insert("end", " → ")
    insert_colored_text("Lightning", ELEMENT_COLORS["Lightning"])
    text_widget.insert("end", " → ")
    insert_colored_text("Ice", ELEMENT_COLORS["Ice"])
    text_widget.insert("end", " → ")
    insert_colored_text("Wind", ELEMENT_COLORS["Wind"])
    text_widget.insert("end", "\n\n")
    text_widget.insert("end", "")
    insert_colored_text("Dark", ELEMENT_COLORS["Dark"])
    text_widget.insert("end", " and ")
    insert_colored_text("Light", ELEMENT_COLORS["Light"])
    text_widget.insert("end", " deal 20% more damage to each other.\n\n")
    text_widget.insert("end", "")
    insert_colored_text("Neutral", ELEMENT_COLORS["Neutral"])
    text_widget.insert("end", " takes 10% less damage from all elements except ")
    insert_colored_text("Neutral", ELEMENT_COLORS["Neutral"])
    text_widget.insert("end", " and ")
    insert_colored_text("Celestial", ELEMENT_COLORS["Celestial"])
    text_widget.insert("end", ".\n")
    insert_colored_text("Celestial", ELEMENT_COLORS["Celestial"])
    text_widget.insert("end", " deals 10% more damage to all elements except ")
    insert_colored_text("Neutral", ELEMENT_COLORS["Neutral"])
    text_widget.insert("end", " and ")
    insert_colored_text("Celestial", ELEMENT_COLORS["Celestial"])
    text_widget.insert("end", ".\n")
    text_widget.insert("end", "No bonus/reduction for other matchups unless specified.")
    text_widget.config(state="disabled")
    back_button = tk.Button(content_frame, text="Back to Info", command=lambda: show_info(content_frame), font=("Arial", 12))
    back_button.pack(pady=8)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_redeem_code(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    title_label = tk.Label(content_frame, text="Redeem Code", font=("Arial", 16, "bold"))
    title_label.pack(pady=10)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    code_var = tk.StringVar()
    entry = tk.Entry(content_frame, textvariable=code_var, font=("Arial", 12), width=20)
    entry.pack(pady=10)
    if dark_mode:
        entry.configure(bg='#333', fg='white', insertbackground='white')
    entry.focus()
    
    result_label = tk.Label(content_frame, text="", font=("Arial", 12))
    result_label.pack(pady=10)
    if dark_mode:
        result_label.configure(bg='black', fg='white')
    def redeem():
        code = code_var.get().strip()
        DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
        unlock_path = os.path.join(DATA_DIR, 'unlock_progress.json')
        unlocks = get_unlock_progress()
        changed = False
        if code == "char":
            all_chars = [c['name'] for c in get_characters()]
            unlocks['unlocked_characters'] = all_chars
            result_label.config(text="All characters unlocked!", fg="green")
            changed = True
        elif code == "star":
            levels = get_levels()
            unlocks['stars_per_level'] = {str(lvl['id']): 3 for lvl in levels}
            result_label.config(text="All levels set to 3 stars!", fg="green")
            changed = True
        elif code == "art":
            all_arts = [a['name'] for a in get_artifacts()]
            unlocks['unlocked_artifacts'] = all_arts
            result_label.config(text="All artifacts unlocked!", fg="green")
            changed = True
        elif code == "genesis":
            # Reset progress: lock all artifacts and characters except Skip, Nimrod, Noel; set all level stars to 0
            unlocks['unlocked_characters'] = ["Skip", "Noel", "Nimrod"]
            unlocks['unlocked_artifacts'] = []
            levels = get_levels()
            # Reset stars_per_level to all zeros for all levels (1-28)
            unlocks['stars_per_level'] = {str(lvl['id']): 0 for lvl in levels}
            unlocks['completed_levels'] = []  # Clear completed levels so stars can be re-earned
            # Reset highest_stars_earned to allow shards to be earned again
            unlocks['highest_stars_earned'] = {}
            # Remove level_stars if present
            if 'level_stars' in unlocks:
                del unlocks['level_stars']
            # Reset shards to 0
            unlocks['shards'] = 0
            # Reset all character ascension levels to 0
            unlocks['character_ascensions'] = {}
            # Reset all soul fragments to 0
            unlocks['soul_fragments'] = {}
            # Reset all artifact upgrade levels to 0
            unlocks['artifact_upgrades'] = {}
            # Reset all artifact upgrade materials to 0
            unlocks['artifact_materials'] = {}
            # Reset all pity counters to 0
            unlocks['gacha_pity'] = {
                "ten_pull_counter": 0,
                "thirty_pull_counter": 0,
                "hundred_pull_counter": 0,
                "three_hundred_pull_counter": 0
            }
            # Unequip all artifacts
            save_equipped_artifacts({})
            # Set party to default: Skip, Noel, Nimrod, empty, empty
            save_party_slots(["Skip", "Noel", "Nimrod", None, None])
            # Save using the proper function
            save_unlock_progress(unlocks)
            print("DEBUG: Genesis reset completed!")
            print("DEBUG: stars_per_level after reset:", unlocks['stars_per_level'])
            print("DEBUG: completed_levels after reset:", unlocks['completed_levels'])
            print("DEBUG: highest_stars_earned after reset:", unlocks['highest_stars_earned'])
            print("DEBUG: pity counters after reset:", unlocks['gacha_pity'])
            code_var.set("")
            # Show a reset complete screen with navigation
            for widget in content_frame.winfo_children():
                widget.destroy()
            tk.Label(content_frame, text="Account progress reset!", font=("Arial", 16, "bold"), fg="blue").pack(pady=10)
            tk.Button(content_frame, text="Characters", command=lambda: show_character_menu(content_frame), font=("Arial", 12)).pack(pady=5)
            tk.Button(content_frame, text="Party", command=lambda: show_party_menu(content_frame), font=("Arial", 12)).pack(pady=5)
            tk.Button(content_frame, text="Level Selector", command=lambda: show_level_selector(content_frame), font=("Arial", 12)).pack(pady=5)
            tk.Button(content_frame, text="Artifacts", command=lambda: show_artifact_menu(content_frame), font=("Arial", 12)).pack(pady=5)
            return
        elif code == "whale":
            # Give 420000 shards
            unlocks['shards'] = unlocks.get('shards', 0) + 420000
            with open(unlock_path, 'w', encoding='utf-8') as f:
                json.dump(unlocks, f, indent=2)
            result_label.config(text="Received 420,000 Shards of Omnipresence!", fg="green")
            changed = True
        elif code == "Noel":
            # Give 420000 shards
            unlocks['shards'] = unlocks.get('shards', 0) + 420000
            with open(unlock_path, 'w', encoding='utf-8') as f:
                json.dump(unlocks, f, indent=2)
            result_label.config(text="Received 420,000 Shards of Omnipresence!", fg="green")
            changed = True
        elif code.lower() == "max":
            # Set all unlocked characters to max ascension (5 stars)
            character_ascensions = unlocks.get('character_ascensions', {})
            for char_name in unlocks.get('unlocked_characters', []):
                character_ascensions[char_name] = 5
            unlocks['character_ascensions'] = character_ascensions
            
            # Set all unlocked artifacts to max level (10)
            artifact_upgrades = unlocks.get('artifact_upgrades', {})
            for art_name in unlocks.get('unlocked_artifacts', []):
                artifact_upgrades[art_name] = 10
            unlocks['artifact_upgrades'] = artifact_upgrades
            
            # Give plenty of materials for future upgrades
            unlocks['artifact_materials'] = {
                'common': 999,
                'rare': 999,
                'epic': 999,
                'legendary': 999
            }
            
            with open(unlock_path, 'w', encoding='utf-8') as f:
                json.dump(unlocks, f, indent=2)
            result_label.config(text="All unlocked characters and artifacts set to max level!", fg="green")
            changed = True
        else:
            result_label.config(text="Invalid code!", fg="red")
        if changed:
            with open(unlock_path, 'w', encoding='utf-8') as f:
                json.dump(unlocks, f, indent=2)
            code_var.set("")
    def on_enter(event):
        redeem()
    entry.bind('<Return>', on_enter)
    tk.Button(content_frame, text="Redeem", command=redeem, font=("Arial", 12)).pack(pady=5)
    tk.Button(content_frame, text="Back to Menu", command=lambda: show_character_menu(content_frame), font=("Arial", 12)).pack(pady=5)

def show_settings_menu(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Title
    title_label = tk.Label(content_frame, text="Settings", font=("Arial", 16, "bold"))
    title_label.pack(pady=10)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Fullscreen toggle
    fullscreen_var = tk.BooleanVar(value=False)
    def toggle_fullscreen():
        root = content_frame.winfo_toplevel()
        if fullscreen_var.get():
            root.attributes('-fullscreen', True)
        else:
            root.attributes('-fullscreen', False)
    
    fullscreen_check = tk.Checkbutton(content_frame, text="Fullscreen (Press 11 to toggle)", variable=fullscreen_var, command=toggle_fullscreen)
    fullscreen_check.pack(pady=5)
    if dark_mode:
        fullscreen_check.configure(bg='black', fg='white', selectcolor='black')
    
    # Hotkey settings
    hotkey_frame = tk.Frame(content_frame)
    hotkey_frame.pack(pady=10, fill="x", padx=20)
    if dark_mode:
        hotkey_frame.configure(bg='black')
    
    hotkey_title = tk.Label(hotkey_frame, text="Battle Hotkeys:", font=("Arial", 12, "bold"))
    hotkey_title.pack(anchor="w")
    if dark_mode:
        hotkey_title.configure(bg='black', fg='white')
    
    # Load current hotkey settings
    try:
        with open('data/settings.json', 'r') as f:
            settings = json.load(f)
            hotkeys = settings.get('hotkeys', {
                'basic_attack': 'q',
                'skill': 'w', 
                'ultimate': 'e',
                'stellar_ultimate': 'r'
            })
    except:
        hotkeys = {
            'basic_attack': '1',
            'skill': '2',
            'ultimate': '3', 
            'stellar_ultimate': '4'
        }
    
    # Hotkey configuration
    def save_hotkeys():
        try:
            settings = {'dark_mode': True, 'hotkeys': hotkeys}
            save_json('settings.json', settings)
        except Exception as e:
            print(f"Error saving hotkeys: {e}")
    
    def update_hotkey(action, new_key):
        hotkeys[action] = new_key
        save_hotkeys()
    
    hotkey_labels = [
        ("Basic Attack", 'basic_attack'),
        ("Skill", 'skill'),
        ("Ultimate", 'ultimate'),
        ("Stellar Ultimate", 'stellar_ultimate')
    ]
    
    # Store entry widgets for each action to update them when conflicts occur
    entry_widgets = {}
    
    for label_text, action in hotkey_labels:
        row_frame = tk.Frame(hotkey_frame)
        row_frame.pack(fill="x", pady=2)
        if dark_mode:
            row_frame.configure(bg='black')
        
        label = tk.Label(row_frame, text=f"{label_text}:", width=15, anchor="w")
        label.pack(side="left")
        if dark_mode:
            label.configure(bg='black', fg='white')
        
        entry = tk.Entry(row_frame, width=5)
        entry.insert(0, hotkeys.get(action, ''))
        entry.pack(side="left", padx=(5, 0))
        if dark_mode:
            entry.configure(bg='#333', fg='white', insertbackground='white')
        
        # Store the entry widget for this action
        entry_widgets[action] = entry
        
        def make_update_func(action_name):
            def update_func(event):
                new_key = event.widget.get().strip().lower()
                if new_key:
                    # Check if this key is already assigned to another action
                    conflicting_action = None
                    for other_action, other_key in hotkeys.items():
                        if other_action != action_name and other_key == new_key:
                            conflicting_action = other_action
                            break
                    
                    if conflicting_action:
                        # Clear the conflicting action's assignment
                        hotkeys[conflicting_action] = ''
                        if conflicting_action in entry_widgets:
                            entry_widgets[conflicting_action].delete(0, tk.END)
                            entry_widgets[conflicting_action].insert(0, '')
                    
                    update_hotkey(action_name, new_key)
            return update_func
        
        entry.bind('<FocusOut>', make_update_func(action))
        entry.bind('<Return>', make_update_func(action))
    
    # Back button
    back_button = tk.Button(content_frame, text="Back", command=lambda: show_character_menu(content_frame))
    back_button.pack(pady=10)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_artifact_menu(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Title and navigation
    title_label = tk.Label(content_frame, text="Artifacts", font=("Arial", 16, "bold"))
    title_label.pack(pady=8)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Create scrollable area for artifacts
    outer_frame = tk.Frame(content_frame)
    outer_frame.pack(fill="both", expand=True, padx=10, pady=5)
    if dark_mode:
        outer_frame.configure(bg='black')
    
    canvas = tk.Canvas(outer_frame, borderwidth=0, height=400)
    if dark_mode:
        canvas.configure(bg='black')
    scrollbar = tk.Scrollbar(outer_frame, orient="vertical", command=canvas.yview)
    if dark_mode:
        scrollbar.configure(bg='#333')
    scroll_frame = tk.Frame(canvas)
    if dark_mode:
        scroll_frame.configure(bg='black')
    scroll_frame.bind(
        "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)
    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")
    
    artifacts = get_artifacts()
    unlocks = get_unlock_progress()
    unlocked = set(unlocks.get('unlocked_artifacts', []))
    equipped_data = get_equipped_artifacts()
    characters = get_characters()
    unlocked_chars = unlocks.get('unlocked_characters', [])
    # Unlock artifacts based on Critter Pass stars
    stars_per_level = unlocks.get('stars_per_level', {})
    total_stars = sum(stars_per_level.get(str(i), 0) for i in range(1, 21))
    unlock_order = [
        (15, "Foam Slime Gel"),
        (30, "Star Fruit"),
        (45, "Pink Water"),
        (60, '"Legend of Rebirth"')
    ]
    newly_unlocked = False
    for stars_needed, art_name in unlock_order:
        if total_stars >= stars_needed and art_name not in unlocked:
            unlocked.add(art_name)
            newly_unlocked = True
    if newly_unlocked:
        unlocks['unlocked_artifacts'] = list(unlocked)
        DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
        unlock_path = os.path.join(DATA_DIR, 'unlock_progress.json')
        with open(unlock_path, 'w', encoding='utf-8') as f:
            json.dump(unlocks, f, indent=2)
    # Show unlock progress at the top
    progress_label = tk.Label(scroll_frame, text=f"Critter Pass Stars: {total_stars}/60", font=("Arial", 13, "bold"), fg="#1e90ff")
    progress_label.pack(anchor="w", padx=8, pady=(2, 8))
    if dark_mode:
        progress_label.configure(bg='black', fg='light blue')
    
    # Add upgrade button
    upgrade_button = tk.Button(scroll_frame, text="Upgrade Artifacts", font=("Arial", 12, "bold"), 
             command=lambda: show_artifact_upgrade_menu(content_frame), bg="#FF69B4", fg="white")
    upgrade_button.pack(anchor="w", padx=8, pady=5)
    if dark_mode:
        upgrade_button.configure(bg='#333', fg='white')
    for stars_needed, art_name in unlock_order:
        status = "Unlocked" if art_name in unlocked else f"Locked ({stars_needed}★)"
        color = "#228B22" if art_name in unlocked else "#888"
        status_label = tk.Label(scroll_frame, text=f"{art_name}: {status}", font=("Arial", 11, "bold"), fg=color)
        status_label.pack(anchor="w", padx=12)
        if dark_mode:
            status_label.configure(bg='black')
    # Display artifacts
    for art in artifacts:
        frame = tk.Frame(scroll_frame, relief="groove", borderwidth=2)
        frame.pack(fill="x", padx=20, pady=6)
        if dark_mode:
            frame.configure(bg='black')
        
        name = art['name']
        rarity = art.get('rarity', 'Common')
        desc = art.get('description', art.get('effect', ''))
        is_unlocked = name in unlocked
        # Artifact name and rarity
        name_color = "#000" if is_unlocked else "#888"
        name_label = tk.Label(frame, text=f"{name} [{rarity}]", font=("Arial", 14, "bold"), fg=name_color)
        name_label.pack(anchor="w", padx=8, pady=2)
        if dark_mode:
            name_label.configure(bg='black', fg='white' if is_unlocked else '#888')
        # Description with current upgrade values
        if is_unlocked and art['effects']:
            artifact_upgrades = unlocks.get('artifact_upgrades', {})
            current_level = artifact_upgrades.get(name, 0)
            base_value = art['effects'][0].get('value', 0)
            upgrade_multiplier = 1 + (current_level * 0.1)
            current_value = base_value * upgrade_multiplier
            
            if art['effects'][0].get('type') == 'max_hp_bonus':
                current_desc = f"+{int(current_value * 100)}% max HP for equipped character."
            elif art['effects'][0].get('type') == 'healing_bonus':
                current_desc = f"+{int(current_value)}% outgoing healing (Healer only)."
            elif art['effects'][0].get('type') == 'ult_dmg_bonus':
                current_desc = f"+{int(current_value)}% ultimate damage, gain 10 energy after using ultimate (Water only)."
            elif art['effects'][0].get('type') == 'revive_once':
                revive_percentage = int(current_value * 100)
                current_desc = f"First time equipped character dies, revive at {revive_percentage}% max HP (once per battle). (Skip, Noel, Nimrod, Sunday, Tighnari, Ike only)"
            else:
                current_desc = desc
            
            desc_label = tk.Label(frame, text=current_desc, font=("Arial", 12), fg=name_color, wraplength=400, justify="left")
            desc_label.pack(anchor="w", padx=8)
            if dark_mode:
                desc_label.configure(bg='black', fg='white' if is_unlocked else '#888')
        else:
            desc_label = tk.Label(frame, text=desc, font=("Arial", 12), fg=name_color, wraplength=400, justify="left")
            desc_label.pack(anchor="w", padx=8)
            if dark_mode:
                desc_label.configure(bg='black', fg='white' if is_unlocked else '#888')
        # Equipment status
        equipped_to = None
        for char_name, equipped_artifact in equipped_data.items():
            if equipped_artifact == name:
                equipped_to = char_name
                break
        if equipped_to:
            eq_text = f"Equipped to: {equipped_to}"
            eq_color = "#228B22"
        else:
            eq_text = "Not equipped"
            eq_color = "#888"
        eq_label = tk.Label(frame, text=eq_text, font=("Arial", 11, "italic"), fg=eq_color)
        eq_label.pack(anchor="w", padx=8, pady=2)
        if dark_mode:
            eq_label.configure(bg='black')
        # Equip button (only for unlocked artifacts)
        if is_unlocked:
            equip_button = tk.Button(frame, text="Manage Equipment", command=lambda a=art: show_equip_dialog(a, content_frame), 
                     bg="#2196F3", fg="white", font=("Arial", 10))
            equip_button.pack(anchor="w", padx=8, pady=4)
            if dark_mode:
                equip_button.configure(bg='#333', fg='white')
        else:
            locked_label = tk.Label(frame, text="Locked", font=("Arial", 10, "italic"), fg="#888")
            locked_label.pack(anchor="w", padx=8, pady=4)
            if dark_mode:
                locked_label.configure(bg='black', fg='#888')
    # Back button
    back_button = tk.Button(content_frame, text="Back to Menu", command=lambda: show_character_menu(content_frame))
    back_button.pack(pady=10)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_world_select(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    tk.Label(content_frame, text="World Select (stub)", font=("Arial", 16, "bold")).pack(pady=8)
    tk.Button(content_frame, text="Back", command=lambda: show_level_selector(content_frame)).pack(pady=8) 

def show_gacha_menu(content_frame):
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Title
    title_label = tk.Label(content_frame, text="Gacha System", font=("Arial", 16, "bold"))
    title_label.pack(pady=10)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Currency display
    unlocks = get_unlock_progress()
    shards = unlocks.get('shards', 2000)
    shards_label = tk.Label(content_frame, text=f"Shards of Omnipresence: {shards}", font=("Arial", 14, "bold"), fg="#FF69B4")
    shards_label.pack(pady=5)
    if dark_mode:
        shards_label.configure(bg='black', fg='#FF69B4')
    
    # Banner selection
    gacha_data = get_gacha_data()
    
    # Create banner frame
    banner_frame = tk.Frame(content_frame, relief="groove", borderwidth=2)
    banner_frame.pack(fill="x", padx=20, pady=10)
    if dark_mode:
        banner_frame.configure(bg='black')
    
    banner_data = gacha_data['gacha_pools']['standard']
    
    # Banner name and costs
    banner_name_label = tk.Label(banner_frame, text=banner_data['name'], font=("Arial", 12, "bold"))
    banner_name_label.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        banner_name_label.configure(bg='black', fg='white')
    
    single_cost_label = tk.Label(banner_frame, text=f"Single Pull: {banner_data['single_cost']} Shards", font=("Arial", 10))
    single_cost_label.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        single_cost_label.configure(bg='black', fg='white')
    
    ten_cost_label = tk.Label(banner_frame, text=f"Ten Pull: {banner_data['ten_cost']} Shards", font=("Arial", 10))
    ten_cost_label.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        ten_cost_label.configure(bg='black', fg='white')
    
    # Rates display
    rates = banner_data['rates']
    rates_text = f"Rates: Primordial {rates['primordial']}% | Ultra Rare {rates['ultra_rare']}% | Super Rare {rates['super_rare']}% | Rare {rates['rare']}%"
    rates_label = tk.Label(banner_frame, text=rates_text, font=("Arial", 9))
    rates_label.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        rates_label.configure(bg='black', fg='white')
    
    # Pity display
    pity = unlocks['gacha_pity']
    pity_text = f"Pity: 10-pull {pity['ten_pull_counter']}/10 | 30-pull {pity['thirty_pull_counter']}/30 | 100-pull {pity['hundred_pull_counter']}/100 | 300-pull {pity['three_hundred_pull_counter']}/300"
    pity_label = tk.Label(banner_frame, text=pity_text, font=("Arial", 9), fg="#FF6B6B")
    pity_label.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        pity_label.configure(bg='black', fg='#FF6B6B')
    
    # Pull buttons
    def make_single_pull():
        return lambda: perform_pull(content_frame, "standard", "single")
    
    def make_ten_pull():
        return lambda: perform_pull(content_frame, "standard", "ten")
    
    single_btn = tk.Button(banner_frame, text="Pull x1", font=("Arial", 11, "bold"), 
                          command=make_single_pull(), bg="#4CAF50", fg="white")
    single_btn.pack(side="left", padx=8, pady=5)
    if dark_mode:
        single_btn.configure(bg='#333', fg='white')
    
    ten_btn = tk.Button(banner_frame, text="Pull x10", font=("Arial", 11, "bold"), 
                       command=make_ten_pull(), bg="#2196F3", fg="white")
    ten_btn.pack(side="left", padx=8, pady=5)
    if dark_mode:
        ten_btn.configure(bg='#333', fg='white')
    
    # Character ascension display
    ascension_frame = tk.Frame(content_frame, relief="groove", borderwidth=2)
    ascension_frame.pack(fill="x", padx=20, pady=10)
    if dark_mode:
        ascension_frame.configure(bg='black')
    
    ascension_title = tk.Label(ascension_frame, text="Character Ascensions", font=("Arial", 12, "bold"))
    ascension_title.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        ascension_title.configure(bg='black', fg='white')
    
    character_ascensions = unlocks.get('character_ascensions', {})
    for char, ascension in character_ascensions.items():
        moon_symbols = ["🌑", "🌒", "🌓", "🌔", "🌕"]
        moon_display = moon_symbols[ascension] if ascension < 5 else moon_symbols[4]
        char_label = tk.Label(ascension_frame, text=f"{char}: {moon_display} ({ascension}/5)", font=("Arial", 10))
        char_label.pack(anchor="w", padx=8, pady=1)
        if dark_mode:
            char_label.configure(bg='black', fg='white')
    
    # Materials display
    materials_frame = tk.Frame(content_frame, relief="groove", borderwidth=2)
    materials_frame.pack(fill="x", padx=20, pady=10)
    if dark_mode:
        materials_frame.configure(bg='black')
    
    materials_title = tk.Label(materials_frame, text="Artifact Materials", font=("Arial", 12, "bold"))
    materials_title.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        materials_title.configure(bg='black', fg='white')
    
    artifact_materials = unlocks.get('artifact_materials', {})
    for material_type, count in artifact_materials.items():
        material_label = tk.Label(materials_frame, text=f"{material_type.title()}: {count}", font=("Arial", 10))
        material_label.pack(anchor="w", padx=8, pady=1)
        if dark_mode:
            material_label.configure(bg='black', fg='white')
    
    # Back button
    back_button = tk.Button(content_frame, text="Back", command=lambda: show_character_menu(content_frame))
    back_button.pack(pady=10)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def show_in_game_result(content_frame, results, result_type="gacha"):
    """Show results in-game instead of in a separate window"""
    # Clear the content frame
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Create main frame
    main_frame = tk.Frame(content_frame)
    main_frame.pack(fill="both", expand=True, padx=20, pady=20)
    if dark_mode:
        main_frame.configure(bg='black')
    
    # Rarity colors and letters
    rarity_colors = {
        # Characters and fragments
        "rare": "white",  # Rare
        "rare_fragment": "white",  # Rare fragments
        "super_rare": "light green",  # Super rare
        "super_rare_fragment": "light green",  # Super rare fragments
        "ultra_rare": "light blue",  # Ultra rare
        "ultra_rare_fragment": "light blue",  # Ultra rare fragments
        "primordial": "purple",  # Primordial
        "primordial_fragment": "purple",  # Primordial fragments
        # Artifact materials
        "common_mat": "gray",  # Common
        "epic_mat": "orange",  # Epic
        "legendary_mat": "red"  # Legendary
    }
    
    rarity_letters = {
        "rare": "R",
        "rare_fragment": "R",
        "super_rare": "SR",
        "super_rare_fragment": "SR",
        "ultra_rare": "UR",
        "ultra_rare_fragment": "UR",
        "primordial": "P",
        "primordial_fragment": "P",
        "common_mat": "C",
        "epic_mat": "E",
        "legendary_mat": "L"
    }
    
    if result_type == "gacha":
        # Gacha results
        if len(results) > 1:  # 10-pull
            title_label = tk.Label(main_frame, text="🎉 10-PULL RESULTS 🎉", font=("Arial", 20, "bold"))
            title_label.pack(pady=20)
            if dark_mode:
                title_label.configure(bg='black', fg='white')
            
            # Create frame for 10 results (no scrollbar)
            results_frame = tk.Frame(main_frame)
            results_frame.pack(fill="both", expand=True, padx=20)
            if dark_mode:
                results_frame.configure(bg='black')
            
            for i, (item, rarity, quantity) in enumerate(results):
                item_frame = tk.Frame(results_frame, relief="groove", borderwidth=2)
                item_frame.pack(fill="x", padx=10, pady=5)
                if dark_mode:
                    item_frame.configure(bg='black')
                
                # Item name with rarity color and quantity for fragments
                display_text = item
                if "Fragment" in item and quantity > 1:
                    display_text = f"{item} x{quantity}"
                
                item_label = tk.Label(item_frame, text=display_text, font=("Arial", 14, "bold"), 
                       fg=rarity_colors.get(rarity, "black"))
                item_label.pack(side="left", padx=10, pady=5)
                if dark_mode:
                    item_label.configure(bg='black', fg='white' if rarity_colors.get(rarity) == "black" else rarity_colors.get(rarity, "white"))
                
                # Rarity display
                rarity_letter = rarity_letters.get(rarity, "")
                rarity_label = tk.Label(item_frame, text=rarity_letter, font=("Arial", 16, "bold"), 
                       fg=rarity_colors.get(rarity, "black"))
                rarity_label.pack(side="right", padx=10, pady=5)
                if dark_mode:
                    rarity_label.configure(bg='black', fg='white' if rarity_colors.get(rarity) == "black" else rarity_colors.get(rarity, "white"))
        else:  # Single pull
            single_title = tk.Label(main_frame, text="🎉 PULL RESULT 🎉", font=("Arial", 24, "bold"))
            single_title.pack(pady=20)
            if dark_mode:
                single_title.configure(bg='black', fg='white')
            
            item, rarity, quantity = results[0]
            
            # Item name with rarity color and quantity for fragments
            display_text = item
            if "Fragment" in item and quantity > 1:
                display_text = f"{item} x{quantity}"
            
            item_label = tk.Label(main_frame, text=display_text, font=("Arial", 18, "bold"), 
                   fg=rarity_colors.get(rarity, "black"))
            item_label.pack(pady=10)
            if dark_mode:
                item_label.configure(bg='black', fg='white' if rarity_colors.get(rarity) == "black" else rarity_colors.get(rarity, "white"))
            
            # Rarity display
            rarity_letter = rarity_letters.get(rarity, "")
            rarity_label = tk.Label(main_frame, text=rarity_letter, font=("Arial", 28, "bold"), 
                   fg=rarity_colors.get(rarity, "black"))
            rarity_label.pack(pady=10)
            if dark_mode:
                rarity_label.configure(bg='black', fg='white' if rarity_colors.get(rarity) == "black" else rarity_colors.get(rarity, "white"))
            
            # Character info if it's a character or fragment
            if item in ["Skip", "Noel", "Nimrod", "Ike", "Tighnari", "Sunday"] or "Fragment" in item:
                # Extract character name from fragment
                if "Fragment" in item:
                    char_name = item.replace("'s Soul Fragment", "")
                else:
                    char_name = item
                
                characters = get_characters()
                char_data = next((c for c in characters if c['name'] == char_name), None)
                if char_data:
                    if "Fragment" in item:
                        info_text = f"Character: {char_name}\nElement: {char_data['element']}\nClass: {char_data['classtype']}"
                    else:
                        info_text = f"Element: {char_data['element']}\nClass: {char_data['classtype']}\nHP: {char_data['max_hp']}\nATK: {char_data['atk']}"
                    info_label = tk.Label(main_frame, text=info_text, font=("Arial", 12))
                    info_label.pack(pady=15)
                    if dark_mode:
                        info_label.configure(bg='black', fg='white')
    
    elif result_type == "upgrade":
        # Artifact upgrade result
        success, message = results
        if success:
            title_label = tk.Label(main_frame, text="🎉 UPGRADE SUCCESS! 🎉", font=("Arial", 24, "bold"), fg="green")
            title_label.pack(pady=20)
            if dark_mode:
                title_label.configure(bg='black', fg='green')
        else:
            title_label = tk.Label(main_frame, text="❌ UPGRADE FAILED", font=("Arial", 24, "bold"), fg="red")
            title_label.pack(pady=20)
            if dark_mode:
                title_label.configure(bg='black', fg='red')
        
        message_label = tk.Label(main_frame, text=message, font=("Arial", 16))
        message_label.pack(pady=20)
        if dark_mode:
            message_label.configure(bg='black', fg='white')
    
    # Back button at bottom center
    back_button = tk.Button(main_frame, text="Back to Menu", 
                           command=lambda: show_gacha_menu(content_frame) if result_type == "gacha" else show_artifact_upgrade_menu(content_frame),
                           font=("Arial", 14, "bold"), bg="#4CAF50", fg="white")
    back_button.pack(side="bottom", pady=20)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def perform_pull(content_frame, banner_type, pull_type):
    """Perform a gacha pull and show the result"""
    results = perform_gacha_pull(banner_type, pull_type)
    
    if results is None:
        # Show error message in-game
        for widget in content_frame.winfo_children():
            widget.destroy()
        
        error_frame = tk.Frame(content_frame)
        error_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        dark_mode = get_dark_mode_setting()
        if dark_mode:
            error_frame.configure(bg='black')
        
        error_label = tk.Label(error_frame, text="❌ Not enough shards!", font=("Arial", 18, "bold"), fg="red")
        error_label.pack(pady=20)
        if dark_mode:
            error_label.configure(bg='black', fg='red')
        
        back_button = tk.Button(error_frame, text="Back to Gacha", 
                               command=lambda: show_gacha_menu(content_frame),
                               font=("Arial", 14, "bold"), bg="#4CAF50", fg="white")
        back_button.pack(pady=20)
        if dark_mode:
            back_button.configure(bg='#333', fg='white')
        return
    
    # Show results in-game
    show_in_game_result(content_frame, results, "gacha")

def get_rarity_stars(rarity):
    """Get the number of stars for a rarity"""
    rarity_stars = {
        "common_mat": 1,
        "rare": 2,
        "epic_mat": 3,
        "super_rare": 4,
        "legendary_mat": 5,
        "ultra_rare": 6,
        "primordial": 7
    }
    return rarity_stars.get(rarity, 1) 

def upgrade_artifact(artifact_name, rarity):
    """Upgrade an artifact using materials"""
    unlocks = get_unlock_progress()
    artifact_materials = unlocks.get('artifact_materials', {})
    
    # Get current upgrade level
    artifact_upgrades = unlocks.get('artifact_upgrades', {})
    current_level = artifact_upgrades.get(artifact_name, 0)
    
    if current_level >= 10:
        return False, "Artifact is already at maximum level!"
    
    # Calculate material cost for next upgrade
    upgrade_costs = [1, 2, 3, 5, 7, 10, 13, 15, 18, 20]
    material_cost = upgrade_costs[current_level]
    
    # Check if player has enough materials
    material_type = rarity.lower()
    if artifact_materials.get(material_type, 0) < material_cost:
        return False, f"Not enough {material_type} materials! Need {material_cost}."
    
    # Deduct materials and upgrade artifact
    artifact_materials[material_type] -= material_cost
    artifact_upgrades[artifact_name] = current_level + 1
    
    # Save progress
    unlocks['artifact_materials'] = artifact_materials
    unlocks['artifact_upgrades'] = artifact_upgrades
    save_unlock_progress(unlocks)
    
    return True, f"Successfully upgraded {artifact_name} to level {current_level + 1}!"

def show_artifact_upgrade_menu(content_frame):
    """Show the artifact upgrade interface"""
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Title
    title_label = tk.Label(content_frame, text="Artifact Upgrade", font=("Arial", 16, "bold"))
    title_label.pack(pady=10)
    if dark_mode:
        title_label.configure(bg='black', fg='white')
    
    # Materials display
    unlocks = get_unlock_progress()
    artifact_materials = unlocks.get('artifact_materials', {})
    
    materials_frame = tk.Frame(content_frame, relief="groove", borderwidth=2)
    materials_frame.pack(fill="x", padx=20, pady=10)
    if dark_mode:
        materials_frame.configure(bg='black')
    
    materials_title = tk.Label(materials_frame, text="Available Materials", font=("Arial", 12, "bold"))
    materials_title.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        materials_title.configure(bg='black', fg='white')
    
    for material_type, count in artifact_materials.items():
        material_label = tk.Label(materials_frame, text=f"{material_type.title()}: {count}", font=("Arial", 10))
        material_label.pack(anchor="w", padx=8, pady=1)
        if dark_mode:
            material_label.configure(bg='black', fg='white')
    
    # Artifacts display
    artifacts = get_artifacts()
    equipped_artifacts = get_equipped_artifacts()
    unlocked_artifacts = unlocks.get('unlocked_artifacts', [])
    
    artifacts_frame = tk.Frame(content_frame, relief="groove", borderwidth=2)
    artifacts_frame.pack(fill="x", padx=20, pady=10)
    if dark_mode:
        artifacts_frame.configure(bg='black')
    
    artifacts_title = tk.Label(artifacts_frame, text="Artifacts", font=("Arial", 12, "bold"))
    artifacts_title.pack(anchor="w", padx=8, pady=2)
    if dark_mode:
        artifacts_title.configure(bg='black', fg='white')
    
    artifact_upgrades = unlocks.get('artifact_upgrades', {})
    
    for artifact in artifacts:
        # Only show artifacts that are unlocked
        if artifact['name'] not in unlocked_artifacts:
            continue
        artifact_frame = tk.Frame(artifacts_frame, relief="groove", borderwidth=1)
        artifact_frame.pack(fill="x", padx=8, pady=2)
        if dark_mode:
            artifact_frame.configure(bg='black')
        
        # Artifact name and level
        current_level = artifact_upgrades.get(artifact['name'], 0)
        level_text = f"{artifact['name']} (Level {current_level}/10)"
        level_label = tk.Label(artifact_frame, text=level_text, font=("Arial", 10, "bold"))
        level_label.pack(anchor="w", padx=8, pady=2)
        if dark_mode:
            level_label.configure(bg='black', fg='white')
        
        # Show current multiplier
        if artifact['effects']:
            base_value = artifact['effects'][0].get('value', 0)
            upgrade_multiplier = 1 + (current_level * 0.1)
            current_value = base_value * upgrade_multiplier
            
            if artifact['effects'][0].get('type') == 'max_hp_bonus':
                multiplier_text = f"Current: +{int(current_value * 100)}% max HP"
            elif artifact['effects'][0].get('type') == 'healing_bonus':
                multiplier_text = f"Current: +{int(current_value)}% healing"
            elif artifact['effects'][0].get('type') == 'ult_dmg_bonus':
                multiplier_text = f"Current: +{int(current_value)}% ultimate damage"
            else:
                multiplier_text = f"Current: {artifact['effects'][0].get('description', '')}"
            
            multiplier_label = tk.Label(artifact_frame, text=multiplier_text, font=("Arial", 9), fg="#666")
            multiplier_label.pack(anchor="w", padx=8, pady=1)
            if dark_mode:
                multiplier_label.configure(bg='black', fg='white')
        
        # Upgrade cost
        if current_level < 10:
            upgrade_costs = [1, 2, 3, 5, 7, 10, 13, 15, 18, 20]
            next_cost = upgrade_costs[current_level]
            cost_text = f"Next upgrade: {next_cost} {artifact['rarity'].lower()} materials"
            cost_label = tk.Label(artifact_frame, text=cost_text, font=("Arial", 9))
            cost_label.pack(anchor="w", padx=8, pady=1)
            if dark_mode:
                cost_label.configure(bg='black', fg='white')
            
            # Upgrade button
            def make_upgrade(art_name=artifact['name'], art_rarity=artifact['rarity']):
                return lambda: perform_artifact_upgrade(content_frame, art_name, art_rarity)
            
            upgrade_btn = tk.Button(artifact_frame, text="Upgrade", font=("Arial", 9), 
                                  command=make_upgrade(), bg="#4CAF50", fg="white")
            upgrade_btn.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                upgrade_btn.configure(bg='#333', fg='white')
        else:
            max_label = tk.Label(artifact_frame, text="MAX LEVEL", font=("Arial", 9), fg="#FFD700")
            max_label.pack(anchor="w", padx=8, pady=2)
            if dark_mode:
                max_label.configure(bg='black', fg='#FFD700')
    
    # Back button
    back_button = tk.Button(content_frame, text="Back", command=lambda: show_artifact_menu(content_frame))
    back_button.pack(pady=10)
    if dark_mode:
        back_button.configure(bg='#333', fg='white')

def perform_artifact_upgrade(content_frame, artifact_name, rarity):
    """Perform artifact upgrade and show result"""
    success, message = upgrade_artifact(artifact_name, rarity)
    
    # Show results in-game
    show_in_game_result(content_frame, (success, message), "upgrade")

