import tkinter as tk
from tkinter import ttk
import random
import os
import json
from elements import element_system, ELEMENT_COLORS
from element_icons import element_icon_manager
import math
from battle_log import BattleLogger

# Debug toggle system
DEBUG_MODE = [False]  # Debug mode disabled by default

def toggle_debug(enable):
    """Toggle debug mode on/off"""
    DEBUG_MODE[0] = enable

def debug_log(msg):
    """Log message only if debug mode is enabled"""
    if DEBUG_MODE[0]:
        print(f"[DEBUG] {msg}")

# --- Data loading helpers ---
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def load_json(filename):
    with open(os.path.join(DATA_DIR, filename), 'r', encoding='utf-8') as f:
        return json.load(f)

def get_game_constants():
    """Load game constants from the data file."""
    try:
        return load_json('game_constants.json')
    except FileNotFoundError:
        # Fallback constants if file doesn't exist
        return {
            "battle": {
                "max_defense_reduction": 80,
                "max_energy": 200,
                "max_stellar_charge": 300,
                "default_crit_damage": 50,
                "default_crit_chance": 5
            },
            "passives": {
                "hp_thresholds": {
                    "low_hp": 0.5,
                    "critical_hp": 0.25
                },
                "bonus_multipliers": {
                    "noel_def_bonus": 0.6,
                    "skip_healing_bonus": 0.2
                }
            },
            "artifacts": {
                "foam_slime_gel_hp_bonus": 0.10,
                "star_fruit_healing_bonus": 15,
                "pink_water_ult_bonus": 20
            },
            "energy_costs": {
                "default_ultimate": 100,
                "skip_ultimate": 80,
                "sunday_ultimate": 120
            },
            "element_multipliers": {
                "neutral_damage_taken": 0.9,
                "weak_multiplier": 0.75
            }
        }

def get_characters():
    return load_json('characters.json')

def get_enemies():
    return load_json('enemies.json')

def get_party():
    return load_json('partyslots.json').get('current_party', [None]*5)

def get_artifacts():
    return load_json('artifacts.json')

def get_unlock_progress():
    try:
        return load_json('unlock_progress.json')
    except FileNotFoundError:
        return {}

def get_equipped_artifacts():
    try:
        return load_json('equipped_artifacts.json')
    except FileNotFoundError:
        return {}

def get_dark_mode_setting():
    """Check if dark mode is enabled in settings."""
    return True  # Always return True for dark mode

def get_character_display_name(char_name, include_heart=True):
    """Get character display name with heart symbol for affection level 10"""
    if not include_heart:
        return char_name
    
    try:
        from affection_system import get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(char_name, 0)
        affection_level = get_affection_level_from_points(char_name, affection_points)
        
        if affection_level == 10:
            return f"{char_name} ♥"
        else:
            return char_name
    except Exception:
        return char_name

def get_enemy_stats(name):
    for e in get_enemies():
        if e['name'] == name:
            return e.copy()
    return None

def get_character_stats(name):
     for c in get_characters():
         if c['name'] == name:
             return c.copy()
     return None

def get_character_with_affection_bonuses(name):
    """Get character stats with affection bonuses applied"""
    char_data = get_character_stats(name)
    if not char_data:
        return None
    
    # Get affection bonuses
    try:
        from affection_system import calculate_affection_bonuses, get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(name, 0)
        affection_level = get_affection_level_from_points(name, affection_points)
        bonuses = calculate_affection_bonuses(name, affection_level)
        
        # Apply bonuses to stats
        enhanced_char = char_data.copy()
        enhanced_char['max_hp'] = int(char_data['max_hp'] * (1 + bonuses['max_hp_bonus'] / 100))
        enhanced_char['atk'] = int(char_data['atk'] * (1 + bonuses['atk_bonus'] / 100))
        enhanced_char['defense'] = int(char_data['defense'] * (1 + bonuses['def_bonus'] / 100))
        
        return enhanced_char
    except Exception as e:
        print(f"Error applying affection bonuses for {name}: {e}")
        return char_data

def get_effective_defense(character):
    """Calculate effective defense including active buffs, debuffs, and passives."""
    constants = get_game_constants()
    effective_def = character.defense
    
    # Load character data for passive effects
    char_data = get_character_stats(character.name)
    if char_data and 'passive_effects' in char_data:
        for passive in char_data['passive_effects']:
            if passive.get('trigger') == 'hp_below_50':
                threshold = constants['passives']['hp_thresholds']['low_hp']
                if character.hp < character.max_hp * threshold:
                    effect = passive.get('effect', {})
                    if effect.get('type') == 'def_buff':
                        bonus_multiplier = effect.get('value', 60) / 100
                        effective_def += int(character.defense * bonus_multiplier)
    
    # Apply all def buffs
    for effect in character.effects:
        if effect.get("type") == "def_buff":
            if effect.get("is_percentage", False):
                effective_def += int(character.defense * effect["value"] / 100)
            else:
                effective_def += effect["value"]
    # Apply all def debuffs (percentage-based, always subtract)
    for effect in character.effects:
        if effect.get("type") == "def_debuff":
            effective_def -= int(character.defense * effect["value"] / 100)
    if effective_def < 0:
        effective_def = 0
    return effective_def

def apply_artifact_effects(character, artifact_name):
    """Apply artifact effects to a character using data-driven configuration."""
    if not artifact_name:
        return
    
    # Get artifact data
    artifacts = get_artifacts()
    artifact = None
    for art in artifacts:
        if art['name'] == artifact_name:
            artifact = art
            break
    
    if not artifact:
        return
    
    # Get upgrade level
    unlocks = get_unlock_progress()
    artifact_upgrades = unlocks.get('artifact_upgrades', {})
    upgrade_level = artifact_upgrades.get(artifact_name, 0)
    
    # Apply effects based on artifact configuration
    if 'effects' in artifact:
        for effect in artifact['effects']:
            effect_type = effect.get('type')
            
            # Get data-driven effect value
            value = get_artifact_effect_value(artifact_name, effect_type, upgrade_level)
            
            if effect_type == 'max_hp_bonus':
                character.max_hp = int(character.max_hp * (1 + value))
                character.hp = character.max_hp
            elif effect_type == 'healing_bonus':
                if not hasattr(character, 'healing_bonus'):
                    character.healing_bonus = 0
                character.healing_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                if not hasattr(character, 'ult_dmg_bonus'):
                    character.ult_dmg_bonus = 0
                character.ult_dmg_bonus += value
            elif effect_type == 'energy_gain_on_ult':
                if not hasattr(character, 'energy_gain_on_ult'):
                    character.energy_gain_on_ult = 0
                character.energy_gain_on_ult += value
            elif effect_type == 'revive_once':
                character.legend_rebirth = True
                character.legend_rebirth_used = False
                character.revive_hp_ratio = value

def get_enemy_behavior_config(enemy_name):
    """Get behavior configuration for an enemy"""
    enemies = get_enemies()
    enemy_data = next((enemy for enemy in enemies if enemy.get('name') == enemy_name), None)
    
    if enemy_data:
        return enemy_data.get('behavior_config', {})
    return {}

def handle_enemy_death_effect(enemy, enemies, log_msg, handle_enemy_death, level):
    """Handle enemy death effects based on data-driven configuration"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    death_effect = behavior_config.get('death_effect')
    
    if death_effect == 'spawn_slime':
        spawn_config = behavior_config.get('spawn_config', {})
        enemy_name = spawn_config.get('enemy_name', 'Foam Slime')
        max_spawns = spawn_config.get('max_spawns', 2)
        spawn_interval = spawn_config.get('spawn_interval', 2000)
        
        # Spawn new enemies
        for _ in range(max_spawns):
            new_enemy = BattleEnemy(get_enemy_stats(enemy_name))
            enemies.append(new_enemy)
            log_msg(f"{enemy_name} spawned!")
        
        # Update UI after spawn interval
        if hasattr(handle_enemy_death, 'update_ui'):
            handle_enemy_death.update_ui()
    
    elif death_effect == 'end_battle':
        log_msg(f"{enemy.name} defeated! Battle complete!")
        # This will be handled by the calling function

def should_use_special_ai_handling(enemy):
    """Check if enemy requires special AI handling"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('special_ai_handling', False)

def should_debug_log_enemy(enemy):
    """Check if enemy should have debug logging"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('debug_logging', False)

def get_skill_config(skill_name):
    """Get skill configuration for a skill"""
    try:
        with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
            skills_data = json.load(f)
        
        skill_data = next((s for s in skills_data if s['name'] == skill_name), None)
        if skill_data:
            return skill_data.get('skill_config', {})
        return {}
    except Exception:
        return {}

def apply_skill_special_effects(skill_name, caster, targets, log_msg):
    """Apply special effects based on skill configuration"""
    skill_config = get_skill_config(skill_name)
    special_effects = skill_config.get('special_effects', {})
    
    for effect_name, effect_config in special_effects.items():
        effect_type = effect_config.get('type')
        
        if effect_type == 'duration_bonus':
            # Handle Skip's Stellar Ultimate ascension 5 bonus
            if hasattr(caster, 'skip_ascension_5') and caster.skip_ascension_5:
                bonus_duration = effect_config.get('bonus_duration', 0)
                # This will be applied in the main effect processing
                debug_log(f"[DEBUG] Applied {effect_name}: {effect_config.get('description', '')}")
        
        elif effect_type == 'cleanse_debuff':
            # Handle Sunday's passive cleanse
            if caster.name == 'Sunday':
                debuff_types = set(effect_config.get('debuff_types', []))
                for t in targets:
                    debuffs = [e for e in t.effects if e.get('type') in debuff_types]
                    if debuffs:
                        latest_debuff = debuffs[-1]
                        t.effects.remove(latest_debuff)
                        log_msg(f"Sunday cleanses {latest_debuff.get('type','a debuff')} from {t.name}!")
        
        elif effect_type == 'next_attack_boost':
            # Handle Sunday's ascension 3 bonus
            if hasattr(caster, 'sunday_ascension_3') and caster.sunday_ascension_3:
                value = effect_config.get('value', 0)
                for t in targets:
                    # Remove any existing next attack boost from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'next_attack_damage_boost' and e.get('source') == 'Sunday_Skill')]
                    # Add new next attack boost
                    t.effects.append({
                        "type": "next_attack_damage_boost", 
                        "value": value, 
                        "source": "Sunday_Skill",
                        "description": f"Next attack deals {value}% more damage"
                    })
                    log_msg(f"{t.name}'s next attack will deal {value}% more damage!")
        
        elif effect_type == 'atk_buff':
            # Handle Sunday's ascension 5 bonus
            if hasattr(caster, 'sunday_ascension_5') and caster.sunday_ascension_5:
                value = effect_config.get('value', 0)
                duration = effect_config.get('duration', 3)
                for t in targets:
                    # Remove any existing ATK buff from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'atk_buff' and e.get('source') == 'Sunday_Skill')]
                    # Add new ATK buff effect
                    t.effects.append({
                        "type": "atk_buff", 
                        "value": value, 
                        "duration": duration,
                        "source": "Sunday_Skill",
                        "description": f"ATK increased by {value}% from Sunday's skill"
                    })
                    log_msg(f"{t.name}'s ATK is increased by {value}% from Sunday's skill!")

def get_battle_mechanics():
    """Get battle mechanics configuration"""
    try:
        with open(os.path.join(DATA_DIR, 'battle_mechanics.json'), 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def get_battle_flag_config(flag_name):
    """Get configuration for a specific battle flag"""
    mechanics = get_battle_mechanics()
    battle_flags = mechanics.get('battle_flags', {})
    return battle_flags.get(flag_name, {})

def apply_battle_flag_triggers(battle_flags, trigger_type, enemies=None, log_msg=None):
    """Apply battle flag triggers based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_flags_config = mechanics.get('battle_flags', {})
    
    for flag_name, flag_config in battle_flags_config.items():
        triggers = flag_config.get('triggers', [])
        
        for trigger in triggers:
            if trigger.get('trigger') == trigger_type:
                # Check if this trigger applies
                if trigger.get('enemy'):
                    # Enemy-specific trigger
                    if enemies:
                        enemy_names = [e.name for e in enemies]
                        if trigger['enemy'] in enemy_names:
                            action = trigger.get('action')
                            if action == 'set_true':
                                battle_flags[flag_name] = True
                                if log_msg:
                                    log_msg(f"{trigger['enemy']} activates {flag_name}!")
                            elif action == 'set_false':
                                battle_flags[flag_name] = False
                                if log_msg:
                                    log_msg(f"{flag_name} is disabled!")
                else:
                    # General trigger
                    action = trigger.get('action')
                    if action == 'set_false':
                        battle_flags[flag_name] = False

def process_battle_events(battle_flags, event_type, party=None, enemies=None, log_msg=None):
    """Process battle events based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_events = mechanics.get('battle_events', {})
    events = battle_events.get(event_type, [])
    
    for event in events:
        flag_name = event.get('flag')
        condition = event.get('condition')
        
        if flag_name and battle_flags.get(flag_name, False):
            if condition == 'true':
                effects = event.get('effects', [])
                for effect in effects:
                    target_type = effect.get('target')
                    effect_type = effect.get('effect')
                    value = effect.get('value', 0)
                    
                    if target_type == 'ice_enemies' and enemies:
                        for enemy in enemies:
                            if hasattr(enemy, 'element') and enemy.element == 'Ice':
                                if effect_type == 'heal':
                                    heal_amount = min(int(enemy.max_hp * value), effect.get('max_heal', 1000))
                                    enemy.hp = min(enemy.hp + heal_amount, enemy.max_hp)
                                    if log_msg:
                                        log_msg(f"{enemy.name} heals {heal_amount} HP from hail!")
                    
                    elif target_type == 'non_ice_party' and party:
                        for char in party:
                            if hasattr(char, 'element') and char.element != 'Ice':
                                if effect_type == 'damage':
                                    char.hp -= value
                                    if log_msg:
                                        log_msg(f"{char.name} takes {value} damage from hail!")

def get_artifact_effect_value(artifact_name, effect_type, current_level=0):
    """Get the current effect value for an artifact at a given level"""
    artifacts = get_artifacts()
    artifact_data = next((art for art in artifacts if art['name'] == artifact_name), None)
    
    if not artifact_data:
        return 0
    
    upgrade_config = artifact_data.get('upgrade_config', {})
    effect_scaling = upgrade_config.get('effect_scaling', {})
    
    if effect_scaling.get('type') == 'linear':
        base_value = effect_scaling.get('base_value', 0)
        per_level_bonus = effect_scaling.get('per_level_bonus', 0)
        return base_value + (per_level_bonus * current_level)
    
    elif effect_scaling.get('type') == 'multi_effect':
        effects = effect_scaling.get('effects', [])
        for effect in effects:
            if effect.get('type') == effect_type:
                base_value = effect.get('base_value', 0)
                per_level_bonus = effect.get('per_level_bonus', 0)
                return base_value + (per_level_bonus * current_level)
    
    # Fallback to original effect value
    for effect in artifact_data.get('effects', []):
        if effect.get('type') == effect_type:
            return effect.get('value', 0)
    
    return 0

def apply_character_ascension(character):
    """Apply character ascension effects based on ascension level using data-driven approach."""
    unlocks = get_unlock_progress()
    character_ascensions = unlocks.get('character_ascensions', {})
    ascension_level = character_ascensions.get(character.name, 0)
    
    if ascension_level == 0:
        return
    
    # Get character data with ascension effects
    char_data = get_character_stats(character.name)
    if not char_data or 'ascension_effects' not in char_data:
        # Fallback to old hardcoded system if no ascension effects defined
        apply_legacy_ascension_effects(character, ascension_level)
        return
    
    # Apply data-driven ascension effects ONLY (don't fall back to legacy)
    for effect in char_data['ascension_effects']:
        effect_level = effect.get('level', 0)
        if ascension_level >= effect_level:
            apply_ascension_effect(character, effect)

def apply_ascension_effect(character, effect):
    """Apply a single ascension effect to a character."""
    effect_type = effect.get('type')
    target = effect.get('target')
    value = effect.get('value', 0)
    
    if effect_type == 'stat_bonus':
        if target == 'all_stats':
            # Apply bonus to all stats
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
            character.atk = int(character.atk * bonus_multiplier)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'max_hp':
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
        elif target == 'atk':
            bonus_multiplier = 1 + (value / 100)
            character.atk = int(character.atk * bonus_multiplier)
        elif target == 'defense':
            bonus_multiplier = 1 + (value / 100)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'debuff_resist':
            if not hasattr(character, 'debuff_resist'):
                character.debuff_resist = 0
            character.debuff_resist += value
    
    elif effect_type == 'skill_bonus':
        if target == 'basic_and_skill':
            character.basic_skill_bonus = value
        elif target == 'ultimate_and_stellar':
            character.ultimate_bonus = value
    
    elif effect_type == 'special_effect':
        if target == 'debuff_hit_rate':
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += value
        elif target == 'stellar_charge_duration':
            character.skip_ascension_5 = True
        elif target == 'effect_resist_buff':
            character.noel_ascension_5 = True
        elif target == 'freeze_chance':
            character.nimrod_ascension_5 = True
        elif target == 'energy_stellar_gain':
            character.ike_ascension_5 = True
        elif target == 'party_healing_bonus':
            character.tighnari_ascension_5 = True
        elif target == 'next_attack_bonus':
            character.sunday_ascension_3 = True
        elif target == 'atk_buff_per_100_atk':
            character.sunday_ascension_5 = True
        elif target == 'missing_hp_ult_bonus':
            character.missing_hp_ult_bonus = value
        elif target == 'revival_once':
            character.revival_once = value
        elif target == 'party_max_hp_bonus':
            character.party_max_hp_bonus = value

def apply_legacy_ascension_effects(character, ascension_level):
    """Fallback to old hardcoded ascension system for characters without data-driven effects."""
    # Apply 1st ascension effects (level 1+) - boost to all stats based on rarity
    if ascension_level >= 1:
        # Determine ascension bonus based on character rarity
        ascension_bonus = 1.10  # Default 10% for rare_starter and rare
        
        # Super rare characters get 15% bonus
        if character.name in ["Tighnari"]:
            ascension_bonus = 1.15
        
        # Ultra rare and primordial characters get 20% bonus
        if character.name in ["Sunday", "Placeholder Primordial"]:
            ascension_bonus = 1.20
        
        character.max_hp = int(character.max_hp * ascension_bonus)
        character.hp = character.max_hp
        character.atk = int(character.atk * ascension_bonus)
        character.defense = int(character.defense * ascension_bonus)
    
    # Apply 2nd ascension effects (level 2+) - 20% boost to basic attack and skill multipliers
    if ascension_level >= 2:
        character.basic_skill_bonus = 20  # 20% bonus to basic attack and skill multipliers
    
    # Apply 3rd ascension effects (level 3+)
    if ascension_level >= 3:
        if character.name == "Skip":
            character.max_hp = int(character.max_hp * 1.15)
            character.hp = character.max_hp
        elif character.name == "Noel":
            character.defense = int(character.defense * 1.15)
        elif character.name == "Nimrod":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Ike":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Tighnari":
            # Increase debuff hit rate by 15% (handled in skill logic)
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += 15
        elif character.name == "Sunday":
            # When using skill on ally, their next attack deals 25% more damage
            # This is handled in skill logic, just mark the character
            character.sunday_ascension_3 = True
    
    # Apply 4th ascension effects (level 4+) - 20% boost to ultimate and stellar ultimate multipliers
    if ascension_level >= 4:
        character.ultimate_bonus = 20  # 20% bonus to ultimate and stellar ultimate multipliers
    
    # Apply 5th ascension effects (level 5)
    if ascension_level >= 5:
        if character.name == "Skip":
            # Increase stellar charge buff duration by 2 turns
            character.skip_ascension_5 = True
        elif character.name == "Noel":
            # When Noel uses ultimate/stellar ultimate, all allies get +30% effect resist for 3 turns
            character.noel_ascension_5 = True
        elif character.name == "Nimrod":
            # Stellar ult freeze chance increased to 100%
            character.nimrod_ascension_5 = True
        elif character.name == "Ike":
            # When ally uses ability, for every enemy hit, Ike gains 1 energy and 1 stellar charge
            character.ike_ascension_5 = True
        elif character.name == "Tighnari":
            # While Tighnari is in party, all allies get 10% incoming healing bonus
            character.tighnari_ascension_5 = True
        elif character.name == "Sunday":
            # When using skill, for every 100 ATK Sunday has, increase selected ally's ATK by 1%
            character.sunday_ascension_5 = True
def process_passives(character, party, enemies):
    """
    Check and apply/remove passive effects for a character based on their passive_effects data.
    """
    if not hasattr(character, 'passive_effects'):
        # Try to load from character data if not present
        char_data = get_character_stats(character.name)
        if char_data and 'passive_effects' in char_data:
            character.passive_effects = char_data['passive_effects']
        else:
            return
    for passive in character.passive_effects:
        trigger = passive.get('trigger')
        effect = passive.get('effect')
        target = passive.get('target', 'self')
        # Remove any previous effect of this type if the trigger is not met
        def remove_effect_from(targets, effect_type, value=None):
            for t in targets:
                to_remove = []
                for e in t.effects:
                    if e.get('type') == effect_type and (value is None or e.get('value') == value):
                        to_remove.append(e)
                for e in to_remove:
                    t.effects.remove(e)
        # Determine targets
        if target == 'self':
            targets = [character]
        elif target == 'all_allies':
            targets = [c for c in party if c.hp > 0]
        elif target == 'skill_target':
            # Only valid during skill use, skip here
            continue
        else:
            targets = [character]
        # Trigger logic
        if trigger == 'hp_below_50':
            if character.hp < character.max_hp * 0.5:
                # Apply effect if not present
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
        elif trigger == 'ally_hp_below_50':
            # Skip's old passive - removed
            pass
        elif trigger == 'heal_ally_low_hp':
            # Skip's passive: increase incoming healing for all allies under 50% max HP by 20%
            for ally in party:
                if ally.hp > 0 and ally != character:  # Don't apply to self
                    if ally.hp < ally.max_hp * 0.5:  # Ally below 50% HP
                        # Apply healing bonus effect if not present
                        if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in ally.effects):
                            new_effect = effect.copy()
                            new_effect['source'] = 'passive'
                            ally.effects.append(new_effect)
                    else:
                        # Remove healing bonus effect if ally is above 50% HP
                        remove_effect_from([ally], effect['type'], effect.get('value'))
        elif trigger == 'always':
            for t in targets:
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    t.effects.append(new_effect)
        elif trigger == 'vs_element':
            # Only applies during attack, skip here
            continue
        elif trigger == 'from_element':
            # Only applies when being attacked, skip here
            continue
        elif trigger == 'party_has_caster':
            if any(c.classtype == 'Caster' and c.name != character.name for c in party):
                for t in targets:
                    if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                        new_effect = effect.copy()
                        new_effect['source'] = 'passive'
                        t.effects.append(new_effect)
            else:
                remove_effect_from(targets, effect['type'], effect.get('value'))
        elif trigger == 'caster_synergy':
            # Check if there's another caster in the party
            other_casters = [c for c in party if c.classtype == 'Caster' and c.name != character.name and c.hp > 0]
            
            debug_log(f"[PASSIVE DEBUG] {character.name} caster_synergy check: other_casters={[c.name for c in other_casters]}")
            
            if other_casters:
                # Apply effect to the character (Ike) instead of targets
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
                    debug_log(f"[PASSIVE DEBUG] Applied {effect['type']} effect to {character.name}")
                else:
                    debug_log(f"[PASSIVE DEBUG] {effect['type']} effect already exists on {character.name}")
                    
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
                debug_log(f"[PASSIVE DEBUG] Removed {effect['type']} effect from {character.name}")
        # Add more triggers as needed
    
    # Process effects and convert them to character attributes
    for effect in character.effects:
        effect_type = effect.get('type')
        value = effect.get('value', 0)
        
        if effect_type == 'ult_dmg_bonus':
            if not hasattr(character, 'ult_dmg_bonus'):
                character.ult_dmg_bonus = 0
            # Only set the value if it's different to avoid unnecessary resets
            if character.ult_dmg_bonus != value:
                character.ult_dmg_bonus = value
                debug_log(f"[DEBUG] Set {character.name}'s ult_dmg_bonus to {value}")
        elif effect_type == 'healing_bonus':
            if not hasattr(character, 'healing_bonus'):
                character.healing_bonus = 0
            character.healing_bonus = value
        elif effect_type == 'damage_bonus':
            if not hasattr(character, 'damage_bonus'):
                character.damage_bonus = 0
            character.damage_bonus = value
        # Add more effect types as needed

def process_ascension_party_effects(party):
    """Process ascension effects that apply to the entire party."""
    # --- Yakumo's 3rd ascension: All allies get 10% max HP bonus while in party ---
    yakumo_in_party = None
    for char in party:
        if char.name == "Yakumo" and hasattr(char, 'party_max_hp_bonus') and char.party_max_hp_bonus:
            yakumo_in_party = char
            break
    
    if yakumo_in_party:
        for ally in party:
            if ally.hp > 0 and ally != yakumo_in_party:
                # Check if max HP bonus effect already exists
                if not any(e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3' for e in ally.effects):
                    # Calculate the bonus HP
                    bonus_hp = int(ally.max_hp * yakumo_in_party.party_max_hp_bonus / 100)
                    ally.max_hp += bonus_hp
                    ally.hp += bonus_hp  # Also heal them by the same amount
                    ally.effects.append({
                        "type": "max_hp_bonus",
                        "value": yakumo_in_party.party_max_hp_bonus,
                        "source": "Yakumo_Asc3",
                        "description": f"{yakumo_in_party.party_max_hp_bonus}% max HP bonus from Yakumo's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Yakumo A3 max HP bonus to {ally.name}: +{bonus_hp} HP")
    else:
        # Remove max HP bonus effects if Yakumo is not in party or doesn't have ascension 3
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3')]
    
    # --- Tighnari's 5th ascension: All allies get 10% incoming healing bonus while in party ---
    tighnari_in_party = None
    for char in party:
        if char.name == "Tighnari" and hasattr(char, 'tighnari_ascension_5') and char.tighnari_ascension_5:
            tighnari_in_party = char
            break
    
    if tighnari_in_party:
        for ally in party:
            if ally.hp > 0 and ally != tighnari_in_party:
                # Check if incoming healing bonus effect already exists
                if not any(e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5' for e in ally.effects):
                    ally.effects.append({
                        "type": "healing_bonus",
                        "value": 10,
                        "source": "Tighnari_Asc5",
                        "description": "10% incoming healing bonus from Tighnari's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Tighnari A5 incoming healing bonus to {ally.name}")
    else:
        # Remove incoming healing bonus effects if Tighnari is not in party or doesn't have ascension 5
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5')]


# --- Type effectiveness helpers ---
def get_type_multiplier(attacker, defender):
    return element_system.calculate_damage_multiplier(attacker, defender)

def get_type_effectiveness_indicator(attacker, defender):
    """Get type effectiveness indicator (up arrow, down arrow, or empty string)"""
    multiplier = get_type_multiplier(attacker, defender)
    
    if multiplier > 1.0:
        return " ↑"  # Strong against
    elif multiplier < 1.0:
        return " ↓"  # Weak against
    else:
        return ""     # Neutral

def calculate_defense_reduction(defender):
    """Calculate damage reduction from defense stat, using effective defense for all characters and enemies."""
    if not hasattr(defender, 'defense'):
        return 0
    effective_defense = get_effective_defense(defender)
    constants = get_game_constants()
    max_reduction = constants['battle']['max_defense_reduction']
    # Every 10 defense reduces damage by 0.1%, up to max_reduction% max
    defense_reduction = min(max_reduction, effective_defense // 10 * 0.1)
    return defense_reduction

def calculate_final_damage(attacker, defender, base_damage, is_critical=False, crit_damage=50, log_msg=None, enemies_list=None):
    """Calculate final damage including defense, element interactions, and critical hits."""
    debug_log(f"[PASSIVE DEBUG] calculate_final_damage input: base_damage={base_damage}, defender={defender.name}")
    # Debug: Log all effects on defender if defender is an enemy
    if hasattr(defender, 'name') and hasattr(defender, 'effects') and 'DEBUG_MODE' in globals() and DEBUG_MODE[0] and log_msg:
        log_msg(f"[DEBUG] {defender.name} effects at damage calc:")
        for eff in defender.effects:
            log_msg(f"  {eff}")
    # Apply critical hit if applicable
    if is_critical and hasattr(attacker, 'classtype'):
        # Only use crit_dmg if attacker is a player character
        crit_damage_bonus = getattr(attacker, 'crit_dmg', crit_damage) if hasattr(attacker, 'atk') else crit_damage
        base_damage = int(base_damage * (1 + crit_damage_bonus / 100))
    
    # Apply element type effectiveness
    element_multiplier = get_type_multiplier(attacker, defender)
    base_damage = int(base_damage * element_multiplier)
    
    # Apply ATK buff if present
    atk_buff = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "atk_buff":
                atk_buff += effect.get("value", 0)
    
    if atk_buff > 0:
        base_damage = int(base_damage * (1 + atk_buff / 100))
    
    # Apply damage bonus if present (Luca's passive)
    if hasattr(attacker, 'damage_bonus') and attacker.damage_bonus > 0:
        base_damage = int(base_damage * (1 + attacker.damage_bonus / 100))
        debug_log(f"[PASSIVE DEBUG] Applied damage_bonus: {attacker.damage_bonus}% to {attacker.name}'s attack")
    
    # Apply damage type bonuses
    damage_type_bonus = 0
    
    # Get damage type bonuses from effects
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            effect_type = effect.get('type', '')
            value = effect.get('value', 0)
            if effect_type == 'basic_attack_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'skill_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'stellar_ultimate_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'follow_up_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'summon_dmg_bonus':
                damage_type_bonus += value
    
    # Add character's base damage bonuses
    damage_type_bonus += getattr(attacker, 'basic_attack_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'skill_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'ult_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'stellar_ult_dmg_bonus', 0)
    
    if damage_type_bonus > 0:
        base_damage = int(base_damage * (1 + damage_type_bonus / 100))
        debug_log(f"[DAMAGE BONUS] Applied damage type bonus: {damage_type_bonus}% to {attacker.name}'s attack")
    
    # Apply defense reduction
    defense_reduction = calculate_defense_reduction(defender)
    debug_log(f"[PASSIVE DEBUG] defense_reduction: {defense_reduction}% for {defender.name}")
    
    # Apply defense ignore if present (Sunday ascension 5)
    defense_ignore = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "defense_ignore":
                defense_ignore += effect.get("value", 0)
    
    # Reduce defense reduction by the ignore amount
    if defense_ignore > 0:
        defense_reduction = max(0, defense_reduction - defense_ignore)
    
    final_damage = int(base_damage * (1 - defense_reduction / 100))
    debug_log(f"[PASSIVE DEBUG] final_damage after defense: {final_damage} (base_damage={base_damage}, defense_reduction={defense_reduction}%)")
    
    # Always apply DR (damage reduction) for all enemies
    dr = get_total_dr(defender)
    # Debug logging for Magma Hurdler
    if hasattr(defender, 'name') and defender.name == 'Magma Hurdler':
        debug_log(f"[DR DEBUG] {defender.name} DR calculation: base_damage={base_damage}, dr={dr}%")
        debug_log(f"[DR DEBUG] {defender.name} effects: {defender.effects}")
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = int(final_damage * (1 - dr / 100))
    
    # Apply caster vulnerability if present
    if hasattr(defender, 'effects') and hasattr(attacker, 'classtype') and attacker.classtype == 'Caster':
        for effect in defender.effects:
            if effect.get("type") == "caster_vulnerability":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                break
    
    # Apply water protection if present
    if hasattr(defender, 'effects'):
        for effect in defender.effects:
            if effect.get("type") == "water_protection":
                protection_value = effect.get("value", 90)
                final_damage = int(final_damage * (1 - protection_value / 100))
                break
    
    # Apply next attack damage boost if present (Sunday ascension 3)
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "next_attack_damage_boost":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                # Remove the effect after it's used (only for damage-dealing abilities)
                if log_msg:  # Only consume if this is an actual attack (log_msg is present)
                    attacker.effects.remove(effect)
                    log_msg(f"{attacker.name}'s attack was boosted by {effect['value']}%!")
                break
    
    # Ensure minimum damage of 1, unless DR is 100% or more
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = max(1, final_damage)
    
    return final_damage, element_multiplier

def apply_damage_with_shield(target, damage):
    """Apply damage to target, considering shield absorption."""
    if hasattr(target, 'shield') and target.shield > 0:
        if target.shield >= damage:
            # Shield absorbs all damage
            target.shield -= damage
            absorbed = damage
            remaining_damage = 0
        else:
            # Shield is broken, remaining damage goes to HP
            absorbed = target.shield
            remaining_damage = damage - target.shield
            target.shield = 0
        
        if absorbed > 0:
            return absorbed, remaining_damage
        else:
            return 0, remaining_damage
    else:
        return 0, damage

def calculate_damage_with_crit(attacker, defender, base_damage, multiplier, reduction, enemies_list=None):
    is_crit = False
    # Only allow crits for player characters (BattleCharacter), not enemies
    if hasattr(attacker, 'classtype'):
        base_crit_rate = getattr(attacker, 'crit_rate', 10)
        crit_rate_buff = 0
        if hasattr(attacker, 'effects'):
            for effect in attacker.effects:
                if effect.get('type') == 'crit_rate_buff':
                    crit_rate_buff += effect.get('value', 0)
        total_crit_rate = base_crit_rate + crit_rate_buff
        is_crit = random.randint(1, 100) <= total_crit_rate
    final_damage, element_multiplier = calculate_final_damage(attacker, defender, base_damage, is_crit, enemies_list=enemies_list)
    return final_damage, is_crit, element_multiplier

class BattleCharacter:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.classtype = data['classtype']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.atk = data['atk']
        self.defense = data['defense']
        self.skills = data['skills']
        self.passive = data['passive']
        self.energy = 0
        self.sp = 0
        # Crit system is now data-driven
        from battle import get_game_constants
        constants = get_game_constants()
        self.crit_rate = data.get('crit_rate', constants['battle'].get('default_crit_chance', 5))
        self.crit_dmg = data.get('crit_dmg', constants['battle'].get('default_crit_damage', 50))
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_dealt = 0
        self.total_healing_done = 0
        self.total_damage_taken = 0
        self.total_healing_received = 0
        self.total_hp_lost = 0  # New stat: total HP lost
        self.alive = True
        # Artifact-related attributes
        self.equipped_artifact = None
        self.healing_bonus = 0
        self.ult_dmg_bonus = 0
        self.pink_water = False
        self.legend_rebirth = False
        self.legend_rebirth_used = False
        self.revival_used = False  # For Luca's revival mechanic
        self.shield = 0  # Shield HP that absorbs damage
        # Stellar charge system
        self.max_stellar_charge = data.get('max_stellar_charge', 100)
        self.stellar_charge = 0
        # Energy system
        self.max_energy = data.get('max_energy', 100)
        self.energy = 0
        # New stats for energy/stellar charge gain and damage bonuses
        self.energy_gain_bonus = 0
        self.stellar_charge_gain_bonus = 0
        self.basic_attack_dmg_bonus = 0
        self.skill_dmg_bonus = 0
        self.ult_dmg_bonus = 0  # Already exists, but keeping for consistency
        self.stellar_ult_dmg_bonus = 0

class BattleEnemy:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.defense = data['defense']
        self.attack_type = data['attack_type']
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_taken = 0
        self.alive = True
        # Add base debuff resist from enemy data
        self.base_debuff_resist = data.get('debuff_resist', 0)

# Main battle function

# Global farming level variables
# farming_level_globals = {
#     'farming_level': False,
#     'slimes_killed': [0],
#     'slime_generation': [1],
#     'max_slimes': 100,
#     'shards_per_slime': 50,
#     'scaling_factor': 1.05
# }

# def handle_enemy_death(enemy_idx, enemies, log_msg, update_ui, show_battle_stats, level, party, content_frame):
#     """Handle enemy death and spawn new slime if farming level"""
#     if not farming_level_globals['farming_level']:
#         return
#     
#     # Check if this is a Foam Slime
#     if enemies[enemy_idx].name == "Foam Slime":
#         farming_level_globals['slimes_killed'][0] += 1
#         log_msg(f"Slime #{farming_level_globals['slimes_killed'][0]} defeated! ({farming_level_globals['slimes_killed'][0]}/{farming_level_globals['max_slimes']})")
#         
#         # Spawn new slime if we haven't reached the limit
#         if farming_level_globals['slimes_killed'][0] < farming_level_globals['max_slimes']:
#             new_slime = spawn_new_slime()
#             if new_slime:
#                 enemies[enemy_idx] = new_slime
#                 log_msg(f"New Foam Slime (Gen {new_slime.generation}) spawns!")
#                 update_ui()
#         else:
#             # Battle won - all slimes killed
#             log_msg(f"All {farming_level_globals['max_slimes']} slimes defeated! Battle won!")
#             show_battle_stats(party, enemies, content_frame, level, {"slimes_killed": farming_level_globals['slimes_killed'][0], "shards_earned": farming_level_globals['slimes_killed'][0] * farming_level_globals['shards_per_slime']})
# def spawn_new_slime():
#     """Spawn a new Foam Slime with scaled stats"""
#     # Get base Foam Slime stats
#     base_stats = get_enemy_stats("Foam Slime")
#     if not base_stats:
#         return None
#     
#     # Scale stats based on generation
#     scale_multiplier = farming_level_globals['scaling_factor'] ** farming_level_globals['slime_generation'][0]
#     new_stats = base_stats.copy()
#     new_stats['max_hp'] = int(base_stats['max_hp'] * scale_multiplier)
#     new_stats['defense'] = int(base_stats['defense'] * scale_multiplier)
#     
#     # Create the new slime
#     new_slime = BattleEnemy(new_stats)
#     new_slime.generation = farming_level_globals['slime_generation'][0]  # Track generation for display
#     
#     farming_level_globals['slime_generation'][0] += 1
#     return new_slime
import tkinter as tk
from tkinter import ttk
import random
import os
import json
from elements import element_system, ELEMENT_COLORS
from element_icons import element_icon_manager
import math
from battle_log import BattleLogger

# Debug toggle system
DEBUG_MODE = [False]  # Debug mode disabled by default

def toggle_debug(enable):
    """Toggle debug mode on/off"""
    DEBUG_MODE[0] = enable

def debug_log(msg):
    """Log message only if debug mode is enabled"""
    if DEBUG_MODE[0]:
        print(f"[DEBUG] {msg}")

# --- Data loading helpers ---
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def load_json(filename):
    with open(os.path.join(DATA_DIR, filename), 'r', encoding='utf-8') as f:
        return json.load(f)

def get_game_constants():
    """Load game constants from the data file."""
    try:
        return load_json('game_constants.json')
    except FileNotFoundError:
        # Fallback constants if file doesn't exist
        return {
            "battle": {
                "max_defense_reduction": 80,
                "max_energy": 200,
                "max_stellar_charge": 300,
                "default_crit_damage": 50,
                "default_crit_chance": 5
            },
            "passives": {
                "hp_thresholds": {
                    "low_hp": 0.5,
                    "critical_hp": 0.25
                },
                "bonus_multipliers": {
                    "noel_def_bonus": 0.6,
                    "skip_healing_bonus": 0.2
                }
            },
            "artifacts": {
                "foam_slime_gel_hp_bonus": 0.10,
                "star_fruit_healing_bonus": 15,
                "pink_water_ult_bonus": 20
            },
            "energy_costs": {
                "default_ultimate": 100,
                "skip_ultimate": 80,
                "sunday_ultimate": 120
            },
            "element_multipliers": {
                "neutral_damage_taken": 0.9,
                "weak_multiplier": 0.75
            }
        }

def get_characters():
    return load_json('characters.json')

def get_enemies():
    return load_json('enemies.json')

def get_party():
    return load_json('partyslots.json').get('current_party', [None]*5)

def get_artifacts():
    return load_json('artifacts.json')

def get_unlock_progress():
    try:
        return load_json('unlock_progress.json')
    except FileNotFoundError:
        return {}

def get_equipped_artifacts():
    try:
        return load_json('equipped_artifacts.json')
    except FileNotFoundError:
        return {}

def get_dark_mode_setting():
    """Check if dark mode is enabled in settings."""
    return True  # Always return True for dark mode

def get_character_display_name(char_name, include_heart=True):
    """Get character display name with heart symbol for affection level 10"""
    if not include_heart:
        return char_name
    
    try:
        from affection_system import get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(char_name, 0)
        affection_level = get_affection_level_from_points(char_name, affection_points)
        
        if affection_level == 10:
            return f"{char_name} ♥"
        else:
            return char_name
    except Exception:
        return char_name

def get_enemy_stats(name):
    for e in get_enemies():
        if e['name'] == name:
            return e.copy()
    return None

def get_character_stats(name):
     for c in get_characters():
         if c['name'] == name:
             return c.copy()
     return None

def get_character_with_affection_bonuses(name):
    """Get character stats with affection bonuses applied"""
    char_data = get_character_stats(name)
    if not char_data:
        return None
    
    # Get affection bonuses
    try:
        from affection_system import calculate_affection_bonuses, get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(name, 0)
        affection_level = get_affection_level_from_points(name, affection_points)
        bonuses = calculate_affection_bonuses(name, affection_level)
        
        # Apply bonuses to stats
        enhanced_char = char_data.copy()
        enhanced_char['max_hp'] = int(char_data['max_hp'] * (1 + bonuses['max_hp_bonus'] / 100))
        enhanced_char['atk'] = int(char_data['atk'] * (1 + bonuses['atk_bonus'] / 100))
        enhanced_char['defense'] = int(char_data['defense'] * (1 + bonuses['def_bonus'] / 100))
        
        return enhanced_char
    except Exception as e:
        print(f"Error applying affection bonuses for {name}: {e}")
        return char_data

def get_effective_defense(character):
    """Calculate effective defense including active buffs, debuffs, and passives."""
    constants = get_game_constants()
    effective_def = character.defense
    
    # Load character data for passive effects
    char_data = get_character_stats(character.name)
    if char_data and 'passive_effects' in char_data:
        for passive in char_data['passive_effects']:
            if passive.get('trigger') == 'hp_below_50':
                threshold = constants['passives']['hp_thresholds']['low_hp']
                if character.hp < character.max_hp * threshold:
                    effect = passive.get('effect', {})
                    if effect.get('type') == 'def_buff':
                        bonus_multiplier = effect.get('value', 60) / 100
                        effective_def += int(character.defense * bonus_multiplier)
    
    # Apply all def buffs
    for effect in character.effects:
        if effect.get("type") == "def_buff":
            if effect.get("is_percentage", False):
                effective_def += int(character.defense * effect["value"] / 100)
            else:
                effective_def += effect["value"]
    # Apply all def debuffs (percentage-based, always subtract)
    for effect in character.effects:
        if effect.get("type") == "def_debuff":
            effective_def -= int(character.defense * effect["value"] / 100)
    if effective_def < 0:
        effective_def = 0
    return effective_def

def apply_artifact_effects(character, artifact_name):
    """Apply artifact effects to a character using data-driven configuration."""
    if not artifact_name:
        return
    
    # Get artifact data
    artifacts = get_artifacts()
    artifact = None
    for art in artifacts:
        if art['name'] == artifact_name:
            artifact = art
            break
    
    if not artifact:
        return
    
    # Get upgrade level
    unlocks = get_unlock_progress()
    artifact_upgrades = unlocks.get('artifact_upgrades', {})
    upgrade_level = artifact_upgrades.get(artifact_name, 0)
    
    # Apply effects based on artifact configuration
    if 'effects' in artifact:
        for effect in artifact['effects']:
            effect_type = effect.get('type')
            
            # Get data-driven effect value
            value = get_artifact_effect_value(artifact_name, effect_type, upgrade_level)
            
            if effect_type == 'max_hp_bonus':
                character.max_hp = int(character.max_hp * (1 + value))
                character.hp = character.max_hp
            elif effect_type == 'healing_bonus':
                if not hasattr(character, 'healing_bonus'):
                    character.healing_bonus = 0
                character.healing_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                if not hasattr(character, 'ult_dmg_bonus'):
                    character.ult_dmg_bonus = 0
                character.ult_dmg_bonus += value
            elif effect_type == 'energy_gain_on_ult':
                if not hasattr(character, 'energy_gain_on_ult'):
                    character.energy_gain_on_ult = 0
                character.energy_gain_on_ult += value
            elif effect_type == 'revive_once':
                character.legend_rebirth = True
                character.legend_rebirth_used = False
                character.revive_hp_ratio = value

def get_enemy_behavior_config(enemy_name):
    """Get behavior configuration for an enemy"""
    enemies = get_enemies()
    enemy_data = next((enemy for enemy in enemies if enemy.get('name') == enemy_name), None)
    
    if enemy_data:
        return enemy_data.get('behavior_config', {})
    return {}

def handle_enemy_death_effect(enemy, enemies, log_msg, handle_enemy_death, level):
    """Handle enemy death effects based on data-driven configuration"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    death_effect = behavior_config.get('death_effect')
    
    if death_effect == 'spawn_slime':
        spawn_config = behavior_config.get('spawn_config', {})
        enemy_name = spawn_config.get('enemy_name', 'Foam Slime')
        max_spawns = spawn_config.get('max_spawns', 2)
        spawn_interval = spawn_config.get('spawn_interval', 2000)
        
        # Spawn new enemies
        for _ in range(max_spawns):
            new_enemy = BattleEnemy(get_enemy_stats(enemy_name))
            enemies.append(new_enemy)
            log_msg(f"{enemy_name} spawned!")
        
        # Update UI after spawn interval
        if hasattr(handle_enemy_death, 'update_ui'):
            handle_enemy_death.update_ui()
    
    elif death_effect == 'end_battle':
        log_msg(f"{enemy.name} defeated! Battle complete!")
        # This will be handled by the calling function

def should_use_special_ai_handling(enemy):
    """Check if enemy requires special AI handling"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('special_ai_handling', False)

def should_debug_log_enemy(enemy):
    """Check if enemy should have debug logging"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('debug_logging', False)

def get_skill_config(skill_name):
    """Get skill configuration for a skill"""
    try:
        with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
            skills_data = json.load(f)
        
        skill_data = next((s for s in skills_data if s['name'] == skill_name), None)
        if skill_data:
            return skill_data.get('skill_config', {})
        return {}
    except Exception:
        return {}

def apply_skill_special_effects(skill_name, caster, targets, log_msg):
    """Apply special effects based on skill configuration"""
    skill_config = get_skill_config(skill_name)
    special_effects = skill_config.get('special_effects', {})
    
    for effect_name, effect_config in special_effects.items():
        effect_type = effect_config.get('type')
        
        if effect_type == 'duration_bonus':
            # Handle Skip's Stellar Ultimate ascension 5 bonus
            if hasattr(caster, 'skip_ascension_5') and caster.skip_ascension_5:
                bonus_duration = effect_config.get('bonus_duration', 0)
                # This will be applied in the main effect processing
                debug_log(f"[DEBUG] Applied {effect_name}: {effect_config.get('description', '')}")
        
        elif effect_type == 'cleanse_debuff':
            # Handle Sunday's passive cleanse
            if caster.name == 'Sunday':
                debuff_types = set(effect_config.get('debuff_types', []))
                for t in targets:
                    debuffs = [e for e in t.effects if e.get('type') in debuff_types]
                    if debuffs:
                        latest_debuff = debuffs[-1]
                        t.effects.remove(latest_debuff)
                        log_msg(f"Sunday cleanses {latest_debuff.get('type','a debuff')} from {t.name}!")
        
        elif effect_type == 'next_attack_boost':
            # Handle Sunday's ascension 3 bonus
            if hasattr(caster, 'sunday_ascension_3') and caster.sunday_ascension_3:
                value = effect_config.get('value', 0)
                for t in targets:
                    # Remove any existing next attack boost from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'next_attack_damage_boost' and e.get('source') == 'Sunday_Skill')]
                    # Add new next attack boost
                    t.effects.append({
                        "type": "next_attack_damage_boost", 
                        "value": value, 
                        "source": "Sunday_Skill",
                        "description": f"Next attack deals {value}% more damage"
                    })
                    log_msg(f"{t.name}'s next attack will deal {value}% more damage!")
        
        elif effect_type == 'atk_buff':
            # Handle Sunday's ascension 5 bonus
            if hasattr(caster, 'sunday_ascension_5') and caster.sunday_ascension_5:
                value = effect_config.get('value', 0)
                duration = effect_config.get('duration', 3)
                for t in targets:
                    # Remove any existing ATK buff from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'atk_buff' and e.get('source') == 'Sunday_Skill')]
                    # Add new ATK buff effect
                    t.effects.append({
                        "type": "atk_buff", 
                        "value": value, 
                        "duration": duration,
                        "source": "Sunday_Skill",
                        "description": f"ATK increased by {value}% from Sunday's skill"
                    })
                    log_msg(f"{t.name}'s ATK is increased by {value}% from Sunday's skill!")

def get_battle_mechanics():
    """Get battle mechanics configuration"""
    try:
        with open(os.path.join(DATA_DIR, 'battle_mechanics.json'), 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def get_battle_flag_config(flag_name):
    """Get configuration for a specific battle flag"""
    mechanics = get_battle_mechanics()
    battle_flags = mechanics.get('battle_flags', {})
    return battle_flags.get(flag_name, {})

def apply_battle_flag_triggers(battle_flags, trigger_type, enemies=None, log_msg=None):
    """Apply battle flag triggers based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_flags_config = mechanics.get('battle_flags', {})
    
    for flag_name, flag_config in battle_flags_config.items():
        triggers = flag_config.get('triggers', [])
        
        for trigger in triggers:
            if trigger.get('trigger') == trigger_type:
                # Check if this trigger applies
                if trigger.get('enemy'):
                    # Enemy-specific trigger
                    if enemies:
                        enemy_names = [e.name for e in enemies]
                        if trigger['enemy'] in enemy_names:
                            action = trigger.get('action')
                            if action == 'set_true':
                                battle_flags[flag_name] = True
                                if log_msg:
                                    log_msg(f"{trigger['enemy']} activates {flag_name}!")
                            elif action == 'set_false':
                                battle_flags[flag_name] = False
                                if log_msg:
                                    log_msg(f"{flag_name} is disabled!")
                else:
                    # General trigger
                    action = trigger.get('action')
                    if action == 'set_false':
                        battle_flags[flag_name] = False

def process_battle_events(battle_flags, event_type, party=None, enemies=None, log_msg=None):
    """Process battle events based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_events = mechanics.get('battle_events', {})
    events = battle_events.get(event_type, [])
    
    for event in events:
        flag_name = event.get('flag')
        condition = event.get('condition')
        
        if flag_name and battle_flags.get(flag_name, False):
            if condition == 'true':
                effects = event.get('effects', [])
                for effect in effects:
                    target_type = effect.get('target')
                    effect_type = effect.get('effect')
                    value = effect.get('value', 0)
                    
                    if target_type == 'ice_enemies' and enemies:
                        for enemy in enemies:
                            if hasattr(enemy, 'element') and enemy.element == 'Ice':
                                if effect_type == 'heal':
                                    heal_amount = min(int(enemy.max_hp * value), effect.get('max_heal', 1000))
                                    enemy.hp = min(enemy.hp + heal_amount, enemy.max_hp)
                                    if log_msg:
                                        log_msg(f"{enemy.name} heals {heal_amount} HP from hail!")
                    
                    elif target_type == 'non_ice_party' and party:
                        for char in party:
                            if hasattr(char, 'element') and char.element != 'Ice':
                                if effect_type == 'damage':
                                    char.hp -= value
                                    if log_msg:
                                        log_msg(f"{char.name} takes {value} damage from hail!")

def get_artifact_effect_value(artifact_name, effect_type, current_level=0):
    """Get the current effect value for an artifact at a given level"""
    artifacts = get_artifacts()
    artifact_data = next((art for art in artifacts if art['name'] == artifact_name), None)
    
    if not artifact_data:
        return 0
    
    upgrade_config = artifact_data.get('upgrade_config', {})
    effect_scaling = upgrade_config.get('effect_scaling', {})
    
    if effect_scaling.get('type') == 'linear':
        base_value = effect_scaling.get('base_value', 0)
        per_level_bonus = effect_scaling.get('per_level_bonus', 0)
        return base_value + (per_level_bonus * current_level)
    
    elif effect_scaling.get('type') == 'multi_effect':
        effects = effect_scaling.get('effects', [])
        for effect in effects:
            if effect.get('type') == effect_type:
                base_value = effect.get('base_value', 0)
                per_level_bonus = effect.get('per_level_bonus', 0)
                return base_value + (per_level_bonus * current_level)
    
    # Fallback to original effect value
    for effect in artifact_data.get('effects', []):
        if effect.get('type') == effect_type:
            return effect.get('value', 0)
    
    return 0

def apply_character_ascension(character):
    """Apply character ascension effects based on ascension level using data-driven approach."""
    unlocks = get_unlock_progress()
    character_ascensions = unlocks.get('character_ascensions', {})
    ascension_level = character_ascensions.get(character.name, 0)
    
    if ascension_level == 0:
        return
    
    # Get character data with ascension effects
    char_data = get_character_stats(character.name)
    if not char_data or 'ascension_effects' not in char_data:
        # Fallback to old hardcoded system if no ascension effects defined
        apply_legacy_ascension_effects(character, ascension_level)
        return
    
    # Apply data-driven ascension effects ONLY (don't fall back to legacy)
    for effect in char_data['ascension_effects']:
        effect_level = effect.get('level', 0)
        if ascension_level >= effect_level:
            apply_ascension_effect(character, effect)

def apply_ascension_effect(character, effect):
    """Apply a single ascension effect to a character."""
    effect_type = effect.get('type')
    target = effect.get('target')
    value = effect.get('value', 0)
    
    if effect_type == 'stat_bonus':
        if target == 'all_stats':
            # Apply bonus to all stats
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
            character.atk = int(character.atk * bonus_multiplier)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'max_hp':
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
        elif target == 'atk':
            bonus_multiplier = 1 + (value / 100)
            character.atk = int(character.atk * bonus_multiplier)
        elif target == 'defense':
            bonus_multiplier = 1 + (value / 100)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'debuff_resist':
            if not hasattr(character, 'debuff_resist'):
                character.debuff_resist = 0
            character.debuff_resist += value
    
    elif effect_type == 'skill_bonus':
        if target == 'basic_and_skill':
            character.basic_skill_bonus = value
        elif target == 'ultimate_and_stellar':
            character.ultimate_bonus = value
    
    elif effect_type == 'special_effect':
        if target == 'debuff_hit_rate':
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += value
        elif target == 'stellar_charge_duration':
            character.skip_ascension_5 = True
        elif target == 'effect_resist_buff':
            character.noel_ascension_5 = True
        elif target == 'freeze_chance':
            character.nimrod_ascension_5 = True
        elif target == 'energy_stellar_gain':
            character.ike_ascension_5 = True
        elif target == 'party_healing_bonus':
            character.tighnari_ascension_5 = True
        elif target == 'next_attack_bonus':
            character.sunday_ascension_3 = True
        elif target == 'atk_buff_per_100_atk':
            character.sunday_ascension_5 = True
        elif target == 'missing_hp_ult_bonus':
            character.missing_hp_ult_bonus = value
        elif target == 'revival_once':
            character.revival_once = value
        elif target == 'party_max_hp_bonus':
            character.party_max_hp_bonus = value

def apply_legacy_ascension_effects(character, ascension_level):
    """Fallback to old hardcoded ascension system for characters without data-driven effects."""
    # Apply 1st ascension effects (level 1+) - boost to all stats based on rarity
    if ascension_level >= 1:
        # Determine ascension bonus based on character rarity
        ascension_bonus = 1.10  # Default 10% for rare_starter and rare
        
        # Super rare characters get 15% bonus
        if character.name in ["Tighnari"]:
            ascension_bonus = 1.15
        
        # Ultra rare and primordial characters get 20% bonus
        if character.name in ["Sunday", "Placeholder Primordial"]:
            ascension_bonus = 1.20
        
        character.max_hp = int(character.max_hp * ascension_bonus)
        character.hp = character.max_hp
        character.atk = int(character.atk * ascension_bonus)
        character.defense = int(character.defense * ascension_bonus)
    
    # Apply 2nd ascension effects (level 2+) - 20% boost to basic attack and skill multipliers
    if ascension_level >= 2:
        character.basic_skill_bonus = 20  # 20% bonus to basic attack and skill multipliers
    
    # Apply 3rd ascension effects (level 3+)
    if ascension_level >= 3:
        if character.name == "Skip":
            character.max_hp = int(character.max_hp * 1.15)
            character.hp = character.max_hp
        elif character.name == "Noel":
            character.defense = int(character.defense * 1.15)
        elif character.name == "Nimrod":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Ike":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Tighnari":
            # Increase debuff hit rate by 15% (handled in skill logic)
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += 15
        elif character.name == "Sunday":
            # When using skill on ally, their next attack deals 25% more damage
            # This is handled in skill logic, just mark the character
            character.sunday_ascension_3 = True
    
    # Apply 4th ascension effects (level 4+) - 20% boost to ultimate and stellar ultimate multipliers
    if ascension_level >= 4:
        character.ultimate_bonus = 20  # 20% bonus to ultimate and stellar ultimate multipliers
    
    # Apply 5th ascension effects (level 5)
    if ascension_level >= 5:
        if character.name == "Skip":
            # Increase stellar charge buff duration by 2 turns
            character.skip_ascension_5 = True
        elif character.name == "Noel":
            # When Noel uses ultimate/stellar ultimate, all allies get +30% effect resist for 3 turns
            character.noel_ascension_5 = True
        elif character.name == "Nimrod":
            # Stellar ult freeze chance increased to 100%
            character.nimrod_ascension_5 = True
        elif character.name == "Ike":
            # When ally uses ability, for every enemy hit, Ike gains 1 energy and 1 stellar charge
            character.ike_ascension_5 = True
        elif character.name == "Tighnari":
            # While Tighnari is in party, all allies get 10% incoming healing bonus
            character.tighnari_ascension_5 = True
        elif character.name == "Sunday":
            # When using skill, for every 100 ATK Sunday has, increase selected ally's ATK by 1%
            character.sunday_ascension_5 = True
def process_passives(character, party, enemies):
    """
    Check and apply/remove passive effects for a character based on their passive_effects data.
    """
    if not hasattr(character, 'passive_effects'):
        # Try to load from character data if not present
        char_data = get_character_stats(character.name)
        if char_data and 'passive_effects' in char_data:
            character.passive_effects = char_data['passive_effects']
        else:
            return
    for passive in character.passive_effects:
        trigger = passive.get('trigger')
        effect = passive.get('effect')
        target = passive.get('target', 'self')
        # Remove any previous effect of this type if the trigger is not met
        def remove_effect_from(targets, effect_type, value=None):
            for t in targets:
                to_remove = []
                for e in t.effects:
                    if e.get('type') == effect_type and (value is None or e.get('value') == value):
                        to_remove.append(e)
                for e in to_remove:
                    t.effects.remove(e)
        # Determine targets
        if target == 'self':
            targets = [character]
        elif target == 'all_allies':
            targets = [c for c in party if c.hp > 0]
        elif target == 'skill_target':
            # Only valid during skill use, skip here
            continue
        else:
            targets = [character]
        # Trigger logic
        if trigger == 'hp_below_50':
            if character.hp < character.max_hp * 0.5:
                # Apply effect if not present
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
        elif trigger == 'ally_hp_below_50':
            # Skip's old passive - removed
            pass
        elif trigger == 'heal_ally_low_hp':
            # Skip's passive: increase incoming healing for all allies under 50% max HP by 20%
            for ally in party:
                if ally.hp > 0 and ally != character:  # Don't apply to self
                    if ally.hp < ally.max_hp * 0.5:  # Ally below 50% HP
                        # Apply healing bonus effect if not present
                        if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in ally.effects):
                            new_effect = effect.copy()
                            new_effect['source'] = 'passive'
                            ally.effects.append(new_effect)
                    else:
                        # Remove healing bonus effect if ally is above 50% HP
                        remove_effect_from([ally], effect['type'], effect.get('value'))
        elif trigger == 'always':
            for t in targets:
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    t.effects.append(new_effect)
        elif trigger == 'vs_element':
            # Only applies during attack, skip here
            continue
        elif trigger == 'from_element':
            # Only applies when being attacked, skip here
            continue
        elif trigger == 'party_has_caster':
            if any(c.classtype == 'Caster' and c.name != character.name for c in party):
                for t in targets:
                    if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                        new_effect = effect.copy()
                        new_effect['source'] = 'passive'
                        t.effects.append(new_effect)
            else:
                remove_effect_from(targets, effect['type'], effect.get('value'))
        elif trigger == 'caster_synergy':
            # Check if there's another caster in the party
            other_casters = [c for c in party if c.classtype == 'Caster' and c.name != character.name and c.hp > 0]
            
            debug_log(f"[PASSIVE DEBUG] {character.name} caster_synergy check: other_casters={[c.name for c in other_casters]}")
            
            if other_casters:
                # Apply effect to the character (Ike) instead of targets
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
                    debug_log(f"[PASSIVE DEBUG] Applied {effect['type']} effect to {character.name}")
                else:
                    debug_log(f"[PASSIVE DEBUG] {effect['type']} effect already exists on {character.name}")
                    
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
                debug_log(f"[PASSIVE DEBUG] Removed {effect['type']} effect from {character.name}")
        # Add more triggers as needed
    
    # Process effects and convert them to character attributes
    for effect in character.effects:
        effect_type = effect.get('type')
        value = effect.get('value', 0)
        
        if effect_type == 'ult_dmg_bonus':
            if not hasattr(character, 'ult_dmg_bonus'):
                character.ult_dmg_bonus = 0
            # Only set the value if it's different to avoid unnecessary resets
            if character.ult_dmg_bonus != value:
                character.ult_dmg_bonus = value
                debug_log(f"[DEBUG] Set {character.name}'s ult_dmg_bonus to {value}")
        elif effect_type == 'healing_bonus':
            if not hasattr(character, 'healing_bonus'):
                character.healing_bonus = 0
            character.healing_bonus = value
        elif effect_type == 'damage_bonus':
            if not hasattr(character, 'damage_bonus'):
                character.damage_bonus = 0
            character.damage_bonus = value
        # Add more effect types as needed

def process_ascension_party_effects(party):
    """Process ascension effects that apply to the entire party."""
    # --- Yakumo's 3rd ascension: All allies get 10% max HP bonus while in party ---
    yakumo_in_party = None
    for char in party:
        if char.name == "Yakumo" and hasattr(char, 'party_max_hp_bonus') and char.party_max_hp_bonus:
            yakumo_in_party = char
            break
    
    if yakumo_in_party:
        for ally in party:
            if ally.hp > 0 and ally != yakumo_in_party:
                # Check if max HP bonus effect already exists
                if not any(e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3' for e in ally.effects):
                    # Calculate the bonus HP
                    bonus_hp = int(ally.max_hp * yakumo_in_party.party_max_hp_bonus / 100)
                    ally.max_hp += bonus_hp
                    ally.hp += bonus_hp  # Also heal them by the same amount
                    ally.effects.append({
                        "type": "max_hp_bonus",
                        "value": yakumo_in_party.party_max_hp_bonus,
                        "source": "Yakumo_Asc3",
                        "description": f"{yakumo_in_party.party_max_hp_bonus}% max HP bonus from Yakumo's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Yakumo A3 max HP bonus to {ally.name}: +{bonus_hp} HP")
    else:
        # Remove max HP bonus effects if Yakumo is not in party or doesn't have ascension 3
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3')]
    
    # --- Tighnari's 5th ascension: All allies get 10% incoming healing bonus while in party ---
    tighnari_in_party = None
    for char in party:
        if char.name == "Tighnari" and hasattr(char, 'tighnari_ascension_5') and char.tighnari_ascension_5:
            tighnari_in_party = char
            break
    
    if tighnari_in_party:
        for ally in party:
            if ally.hp > 0 and ally != tighnari_in_party:
                # Check if incoming healing bonus effect already exists
                if not any(e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5' for e in ally.effects):
                    ally.effects.append({
                        "type": "healing_bonus",
                        "value": 10,
                        "source": "Tighnari_Asc5",
                        "description": "10% incoming healing bonus from Tighnari's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Tighnari A5 incoming healing bonus to {ally.name}")
    else:
        # Remove incoming healing bonus effects if Tighnari is not in party or doesn't have ascension 5
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5')]


# --- Type effectiveness helpers ---
def get_type_multiplier(attacker, defender):
    return element_system.calculate_damage_multiplier(attacker, defender)

def get_type_effectiveness_indicator(attacker, defender):
    """Get type effectiveness indicator (up arrow, down arrow, or empty string)"""
    multiplier = get_type_multiplier(attacker, defender)
    
    if multiplier > 1.0:
        return " ↑"  # Strong against
    elif multiplier < 1.0:
        return " ↓"  # Weak against
    else:
        return ""     # Neutral

def calculate_defense_reduction(defender):
    """Calculate damage reduction from defense stat, using effective defense for all characters and enemies."""
    if not hasattr(defender, 'defense'):
        return 0
    effective_defense = get_effective_defense(defender)
    constants = get_game_constants()
    max_reduction = constants['battle']['max_defense_reduction']
    # Every 10 defense reduces damage by 0.1%, up to max_reduction% max
    defense_reduction = min(max_reduction, effective_defense // 10 * 0.1)
    return defense_reduction

def calculate_final_damage(attacker, defender, base_damage, is_critical=False, crit_damage=50, log_msg=None, enemies_list=None):
    """Calculate final damage including defense, element interactions, and critical hits."""
    debug_log(f"[PASSIVE DEBUG] calculate_final_damage input: base_damage={base_damage}, defender={defender.name}")
    # Debug: Log all effects on defender if defender is an enemy
    if hasattr(defender, 'name') and hasattr(defender, 'effects') and 'DEBUG_MODE' in globals() and DEBUG_MODE[0] and log_msg:
        log_msg(f"[DEBUG] {defender.name} effects at damage calc:")
        for eff in defender.effects:
            log_msg(f"  {eff}")
    # Apply critical hit if applicable
    if is_critical and hasattr(attacker, 'classtype'):
        # Only use crit_dmg if attacker is a player character
        crit_damage_bonus = getattr(attacker, 'crit_dmg', crit_damage) if hasattr(attacker, 'atk') else crit_damage
        base_damage = int(base_damage * (1 + crit_damage_bonus / 100))
    
    # Apply element type effectiveness
    element_multiplier = get_type_multiplier(attacker, defender)
    base_damage = int(base_damage * element_multiplier)
    
    # Apply ATK buff if present
    atk_buff = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "atk_buff":
                atk_buff += effect.get("value", 0)
    
    if atk_buff > 0:
        base_damage = int(base_damage * (1 + atk_buff / 100))
    
    # Apply damage bonus if present (Luca's passive)
    if hasattr(attacker, 'damage_bonus') and attacker.damage_bonus > 0:
        base_damage = int(base_damage * (1 + attacker.damage_bonus / 100))
        debug_log(f"[PASSIVE DEBUG] Applied damage_bonus: {attacker.damage_bonus}% to {attacker.name}'s attack")
    
    # Apply damage type bonuses
    damage_type_bonus = 0
    
    # Get damage type bonuses from effects
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            effect_type = effect.get('type', '')
            value = effect.get('value', 0)
            if effect_type == 'basic_attack_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'skill_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'stellar_ultimate_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'follow_up_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'summon_dmg_bonus':
                damage_type_bonus += value
    
    # Add character's base damage bonuses
    damage_type_bonus += getattr(attacker, 'basic_attack_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'skill_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'ult_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'stellar_ult_dmg_bonus', 0)
    
    if damage_type_bonus > 0:
        base_damage = int(base_damage * (1 + damage_type_bonus / 100))
        debug_log(f"[DAMAGE BONUS] Applied damage type bonus: {damage_type_bonus}% to {attacker.name}'s attack")
    
    # Apply defense reduction
    defense_reduction = calculate_defense_reduction(defender)
    debug_log(f"[PASSIVE DEBUG] defense_reduction: {defense_reduction}% for {defender.name}")
    
    # Apply defense ignore if present (Sunday ascension 5)
    defense_ignore = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "defense_ignore":
                defense_ignore += effect.get("value", 0)
    
    # Reduce defense reduction by the ignore amount
    if defense_ignore > 0:
        defense_reduction = max(0, defense_reduction - defense_ignore)
    
    final_damage = int(base_damage * (1 - defense_reduction / 100))
    debug_log(f"[PASSIVE DEBUG] final_damage after defense: {final_damage} (base_damage={base_damage}, defense_reduction={defense_reduction}%)")
    
    # Always apply DR (damage reduction) for all enemies
    dr = get_total_dr(defender)
    # Debug logging for Magma Hurdler
    if hasattr(defender, 'name') and defender.name == 'Magma Hurdler':
        debug_log(f"[DR DEBUG] {defender.name} DR calculation: base_damage={base_damage}, dr={dr}%")
        debug_log(f"[DR DEBUG] {defender.name} effects: {defender.effects}")
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = int(final_damage * (1 - dr / 100))
    
    # Apply caster vulnerability if present
    if hasattr(defender, 'effects') and hasattr(attacker, 'classtype') and attacker.classtype == 'Caster':
        for effect in defender.effects:
            if effect.get("type") == "caster_vulnerability":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                break
    
    # Apply water protection if present
    if hasattr(defender, 'effects'):
        for effect in defender.effects:
            if effect.get("type") == "water_protection":
                protection_value = effect.get("value", 90)
                final_damage = int(final_damage * (1 - protection_value / 100))
                break
    
    # Apply next attack damage boost if present (Sunday ascension 3)
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "next_attack_damage_boost":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                # Remove the effect after it's used (only for damage-dealing abilities)
                if log_msg:  # Only consume if this is an actual attack (log_msg is present)
                    attacker.effects.remove(effect)
                    log_msg(f"{attacker.name}'s attack was boosted by {effect['value']}%!")
                break
    
    # Ensure minimum damage of 1, unless DR is 100% or more
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = max(1, final_damage)
    
    return final_damage, element_multiplier

def apply_damage_with_shield(target, damage):
    """Apply damage to target, considering shield absorption."""
    if hasattr(target, 'shield') and target.shield > 0:
        if target.shield >= damage:
            # Shield absorbs all damage
            target.shield -= damage
            absorbed = damage
            remaining_damage = 0
        else:
            # Shield is broken, remaining damage goes to HP
            absorbed = target.shield
            remaining_damage = damage - target.shield
            target.shield = 0
        
        if absorbed > 0:
            return absorbed, remaining_damage
        else:
            return 0, remaining_damage
    else:
        return 0, damage

def calculate_damage_with_crit(attacker, defender, base_damage, multiplier, reduction, enemies_list=None):
    is_crit = False
    # Only allow crits for player characters (BattleCharacter), not enemies
    if hasattr(attacker, 'classtype'):
        base_crit_rate = getattr(attacker, 'crit_rate', 10)
        crit_rate_buff = 0
        if hasattr(attacker, 'effects'):
            for effect in attacker.effects:
                if effect.get('type') == 'crit_rate_buff':
                    crit_rate_buff += effect.get('value', 0)
        total_crit_rate = base_crit_rate + crit_rate_buff
        is_crit = random.randint(1, 100) <= total_crit_rate
    final_damage, element_multiplier = calculate_final_damage(attacker, defender, base_damage, is_crit, enemies_list=enemies_list)
    return final_damage, is_crit, element_multiplier

class BattleCharacter:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.classtype = data['classtype']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.atk = data['atk']
        self.defense = data['defense']
        self.skills = data['skills']
        self.passive = data['passive']
        self.energy = 0
        self.sp = 0
        # Crit system is now data-driven
        from battle import get_game_constants
        constants = get_game_constants()
        self.crit_rate = data.get('crit_rate', constants['battle'].get('default_crit_chance', 5))
        self.crit_dmg = data.get('crit_dmg', constants['battle'].get('default_crit_damage', 50))
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_dealt = 0
        self.total_healing_done = 0
        self.total_damage_taken = 0
        self.total_healing_received = 0
        self.total_hp_lost = 0  # New stat: total HP lost
        self.alive = True
        # Artifact-related attributes
        self.equipped_artifact = None
        self.healing_bonus = 0
        self.ult_dmg_bonus = 0
        self.pink_water = False
        self.legend_rebirth = False
        self.legend_rebirth_used = False
        self.revival_used = False  # For Luca's revival mechanic
        self.shield = 0  # Shield HP that absorbs damage
        # Stellar charge system
        self.max_stellar_charge = data.get('max_stellar_charge', 100)
        self.stellar_charge = 0
        # Energy system
        self.max_energy = data.get('max_energy', 100)
        self.energy = 0
        # New stats for energy/stellar charge gain and damage bonuses
        self.energy_gain_bonus = 0
        self.stellar_charge_gain_bonus = 0
        self.basic_attack_dmg_bonus = 0
        self.skill_dmg_bonus = 0
        self.ult_dmg_bonus = 0  # Already exists, but keeping for consistency
        self.stellar_ult_dmg_bonus = 0

class BattleEnemy:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.defense = data['defense']
        self.attack_type = data['attack_type']
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_taken = 0
        self.alive = True
        # Add base debuff resist from enemy data
        self.base_debuff_resist = data.get('debuff_resist', 0)

# Main battle function

# Global farming level variables
# farming_level_globals = {
#     'farming_level': False,
#     'slimes_killed': [0],
#     'slime_generation': [1],
#     'max_slimes': 100,
#     'shards_per_slime': 50,
#     'scaling_factor': 1.05
# }

# def handle_enemy_death(enemy_idx, enemies, log_msg, update_ui, show_battle_stats, level, party, content_frame):
#     """Handle enemy death and spawn new slime if farming level"""
#     if not farming_level_globals['farming_level']:
#         return
#     
#     # Check if this is a Foam Slime
#     if enemies[enemy_idx].name == "Foam Slime":
#         farming_level_globals['slimes_killed'][0] += 1
#         log_msg(f"Slime #{farming_level_globals['slimes_killed'][0]} defeated! ({farming_level_globals['slimes_killed'][0]}/{farming_level_globals['max_slimes']})")
#         
#         # Spawn new slime if we haven't reached the limit
#         if farming_level_globals['slimes_killed'][0] < farming_level_globals['max_slimes']:
#             new_slime = spawn_new_slime()
#             if new_slime:
#                 enemies[enemy_idx] = new_slime
#                 log_msg(f"New Foam Slime (Gen {new_slime.generation}) spawns!")
#                 update_ui()
#         else:
#             # Battle won - all slimes killed
#             log_msg(f"All {farming_level_globals['max_slimes']} slimes defeated! Battle won!")
#             show_battle_stats(party, enemies, content_frame, level, {"slimes_killed": farming_level_globals['slimes_killed'][0], "shards_earned": farming_level_globals['slimes_killed'][0] * farming_level_globals['shards_per_slime']})
# def spawn_new_slime():
#     """Spawn a new Foam Slime with scaled stats"""
#     # Get base Foam Slime stats
#     base_stats = get_enemy_stats("Foam Slime")
#     if not base_stats:
#         return None
#     
#     # Scale stats based on generation
#     scale_multiplier = farming_level_globals['scaling_factor'] ** farming_level_globals['slime_generation'][0]
#     new_stats = base_stats.copy()
#     new_stats['max_hp'] = int(base_stats['max_hp'] * scale_multiplier)
#     new_stats['defense'] = int(base_stats['defense'] * scale_multiplier)
#     
#     # Create the new slime
#     new_slime = BattleEnemy(new_stats)
#     new_slime.generation = farming_level_globals['slime_generation'][0]  # Track generation for display
#     
#     farming_level_globals['slime_generation'][0] += 1
#     return new_slime
import tkinter as tk
from tkinter import ttk
import random
import os
import json
from elements import element_system, ELEMENT_COLORS
from element_icons import element_icon_manager
import math
from battle_log import BattleLogger

# Debug toggle system
DEBUG_MODE = [False]  # Debug mode disabled by default

def toggle_debug(enable):
    """Toggle debug mode on/off"""
    DEBUG_MODE[0] = enable

def debug_log(msg):
    """Log message only if debug mode is enabled"""
    if DEBUG_MODE[0]:
        print(f"[DEBUG] {msg}")

# --- Data loading helpers ---
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def load_json(filename):
    with open(os.path.join(DATA_DIR, filename), 'r', encoding='utf-8') as f:
        return json.load(f)

def get_game_constants():
    """Load game constants from the data file."""
    try:
        return load_json('game_constants.json')
    except FileNotFoundError:
        # Fallback constants if file doesn't exist
        return {
            "battle": {
                "max_defense_reduction": 80,
                "max_energy": 200,
                "max_stellar_charge": 300,
                "default_crit_damage": 50,
                "default_crit_chance": 5
            },
            "passives": {
                "hp_thresholds": {
                    "low_hp": 0.5,
                    "critical_hp": 0.25
                },
                "bonus_multipliers": {
                    "noel_def_bonus": 0.6,
                    "skip_healing_bonus": 0.2
                }
            },
            "artifacts": {
                "foam_slime_gel_hp_bonus": 0.10,
                "star_fruit_healing_bonus": 15,
                "pink_water_ult_bonus": 20
            },
            "energy_costs": {
                "default_ultimate": 100,
                "skip_ultimate": 80,
                "sunday_ultimate": 120
            },
            "element_multipliers": {
                "neutral_damage_taken": 0.9,
                "weak_multiplier": 0.75
            }
        }

def get_characters():
    return load_json('characters.json')

def get_enemies():
    return load_json('enemies.json')

def get_party():
    return load_json('partyslots.json').get('current_party', [None]*5)

def get_artifacts():
    return load_json('artifacts.json')

def get_unlock_progress():
    try:
        return load_json('unlock_progress.json')
    except FileNotFoundError:
        return {}

def get_equipped_artifacts():
    try:
        return load_json('equipped_artifacts.json')
    except FileNotFoundError:
        return {}

def get_dark_mode_setting():
    """Check if dark mode is enabled in settings."""
    return True  # Always return True for dark mode

def get_character_display_name(char_name, include_heart=True):
    """Get character display name with heart symbol for affection level 10"""
    if not include_heart:
        return char_name
    
    try:
        from affection_system import get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(char_name, 0)
        affection_level = get_affection_level_from_points(char_name, affection_points)
        
        if affection_level == 10:
            return f"{char_name} ♥"
        else:
            return char_name
    except Exception:
        return char_name

def get_enemy_stats(name):
    for e in get_enemies():
        if e['name'] == name:
            return e.copy()
    return None

def get_character_stats(name):
     for c in get_characters():
         if c['name'] == name:
             return c.copy()
     return None

def get_character_with_affection_bonuses(name):
    """Get character stats with affection bonuses applied"""
    char_data = get_character_stats(name)
    if not char_data:
        return None
    
    # Get affection bonuses
    try:
        from affection_system import calculate_affection_bonuses, get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(name, 0)
        affection_level = get_affection_level_from_points(name, affection_points)
        bonuses = calculate_affection_bonuses(name, affection_level)
        
        # Apply bonuses to stats
        enhanced_char = char_data.copy()
        enhanced_char['max_hp'] = int(char_data['max_hp'] * (1 + bonuses['max_hp_bonus'] / 100))
        enhanced_char['atk'] = int(char_data['atk'] * (1 + bonuses['atk_bonus'] / 100))
        enhanced_char['defense'] = int(char_data['defense'] * (1 + bonuses['def_bonus'] / 100))
        
        return enhanced_char
    except Exception as e:
        print(f"Error applying affection bonuses for {name}: {e}")
        return char_data

def get_effective_defense(character):
    """Calculate effective defense including active buffs, debuffs, and passives."""
    constants = get_game_constants()
    effective_def = character.defense
    
    # Load character data for passive effects
    char_data = get_character_stats(character.name)
    if char_data and 'passive_effects' in char_data:
        for passive in char_data['passive_effects']:
            if passive.get('trigger') == 'hp_below_50':
                threshold = constants['passives']['hp_thresholds']['low_hp']
                if character.hp < character.max_hp * threshold:
                    effect = passive.get('effect', {})
                    if effect.get('type') == 'def_buff':
                        bonus_multiplier = effect.get('value', 60) / 100
                        effective_def += int(character.defense * bonus_multiplier)
    
    # Apply all def buffs
    for effect in character.effects:
        if effect.get("type") == "def_buff":
            if effect.get("is_percentage", False):
                effective_def += int(character.defense * effect["value"] / 100)
            else:
                effective_def += effect["value"]
    # Apply all def debuffs (percentage-based, always subtract)
    for effect in character.effects:
        if effect.get("type") == "def_debuff":
            effective_def -= int(character.defense * effect["value"] / 100)
    if effective_def < 0:
        effective_def = 0
    return effective_def

def apply_artifact_effects(character, artifact_name):
    """Apply artifact effects to a character using data-driven configuration."""
    if not artifact_name:
        return
    
    # Get artifact data
    artifacts = get_artifacts()
    artifact = None
    for art in artifacts:
        if art['name'] == artifact_name:
            artifact = art
            break
    
    if not artifact:
        return
    
    # Get upgrade level
    unlocks = get_unlock_progress()
    artifact_upgrades = unlocks.get('artifact_upgrades', {})
    upgrade_level = artifact_upgrades.get(artifact_name, 0)
    
    # Apply effects based on artifact configuration
    if 'effects' in artifact:
        for effect in artifact['effects']:
            effect_type = effect.get('type')
            
            # Get data-driven effect value
            value = get_artifact_effect_value(artifact_name, effect_type, upgrade_level)
            
            if effect_type == 'max_hp_bonus':
                character.max_hp = int(character.max_hp * (1 + value))
                character.hp = character.max_hp
            elif effect_type == 'healing_bonus':
                if not hasattr(character, 'healing_bonus'):
                    character.healing_bonus = 0
                character.healing_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                if not hasattr(character, 'ult_dmg_bonus'):
                    character.ult_dmg_bonus = 0
                character.ult_dmg_bonus += value
            elif effect_type == 'energy_gain_on_ult':
                if not hasattr(character, 'energy_gain_on_ult'):
                    character.energy_gain_on_ult = 0
                character.energy_gain_on_ult += value
            elif effect_type == 'revive_once':
                character.legend_rebirth = True
                character.legend_rebirth_used = False
                character.revive_hp_ratio = value

def get_enemy_behavior_config(enemy_name):
    """Get behavior configuration for an enemy"""
    enemies = get_enemies()
    enemy_data = next((enemy for enemy in enemies if enemy.get('name') == enemy_name), None)
    
    if enemy_data:
        return enemy_data.get('behavior_config', {})
    return {}

def handle_enemy_death_effect(enemy, enemies, log_msg, handle_enemy_death, level):
    """Handle enemy death effects based on data-driven configuration"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    death_effect = behavior_config.get('death_effect')
    
    if death_effect == 'spawn_slime':
        spawn_config = behavior_config.get('spawn_config', {})
        enemy_name = spawn_config.get('enemy_name', 'Foam Slime')
        max_spawns = spawn_config.get('max_spawns', 2)
        spawn_interval = spawn_config.get('spawn_interval', 2000)
        
        # Spawn new enemies
        for _ in range(max_spawns):
            new_enemy = BattleEnemy(get_enemy_stats(enemy_name))
            enemies.append(new_enemy)
            log_msg(f"{enemy_name} spawned!")
        
        # Update UI after spawn interval
        if hasattr(handle_enemy_death, 'update_ui'):
            handle_enemy_death.update_ui()
    
    elif death_effect == 'end_battle':
        log_msg(f"{enemy.name} defeated! Battle complete!")
        # This will be handled by the calling function

def should_use_special_ai_handling(enemy):
    """Check if enemy requires special AI handling"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('special_ai_handling', False)

def should_debug_log_enemy(enemy):
    """Check if enemy should have debug logging"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('debug_logging', False)

def get_skill_config(skill_name):
    """Get skill configuration for a skill"""
    try:
        with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
            skills_data = json.load(f)
        
        skill_data = next((s for s in skills_data if s['name'] == skill_name), None)
        if skill_data:
            return skill_data.get('skill_config', {})
        return {}
    except Exception:
        return {}

def apply_skill_special_effects(skill_name, caster, targets, log_msg):
    """Apply special effects based on skill configuration"""
    skill_config = get_skill_config(skill_name)
    special_effects = skill_config.get('special_effects', {})
    
    for effect_name, effect_config in special_effects.items():
        effect_type = effect_config.get('type')
        
        if effect_type == 'duration_bonus':
            # Handle Skip's Stellar Ultimate ascension 5 bonus
            if hasattr(caster, 'skip_ascension_5') and caster.skip_ascension_5:
                bonus_duration = effect_config.get('bonus_duration', 0)
                # This will be applied in the main effect processing
                debug_log(f"[DEBUG] Applied {effect_name}: {effect_config.get('description', '')}")
        
        elif effect_type == 'cleanse_debuff':
            # Handle Sunday's passive cleanse
            if caster.name == 'Sunday':
                debuff_types = set(effect_config.get('debuff_types', []))
                for t in targets:
                    debuffs = [e for e in t.effects if e.get('type') in debuff_types]
                    if debuffs:
                        latest_debuff = debuffs[-1]
                        t.effects.remove(latest_debuff)
                        log_msg(f"Sunday cleanses {latest_debuff.get('type','a debuff')} from {t.name}!")
        
        elif effect_type == 'next_attack_boost':
            # Handle Sunday's ascension 3 bonus
            if hasattr(caster, 'sunday_ascension_3') and caster.sunday_ascension_3:
                value = effect_config.get('value', 0)
                for t in targets:
                    # Remove any existing next attack boost from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'next_attack_damage_boost' and e.get('source') == 'Sunday_Skill')]
                    # Add new next attack boost
                    t.effects.append({
                        "type": "next_attack_damage_boost", 
                        "value": value, 
                        "source": "Sunday_Skill",
                        "description": f"Next attack deals {value}% more damage"
                    })
                    log_msg(f"{t.name}'s next attack will deal {value}% more damage!")
        
        elif effect_type == 'atk_buff':
            # Handle Sunday's ascension 5 bonus
            if hasattr(caster, 'sunday_ascension_5') and caster.sunday_ascension_5:
                value = effect_config.get('value', 0)
                duration = effect_config.get('duration', 3)
                for t in targets:
                    # Remove any existing ATK buff from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'atk_buff' and e.get('source') == 'Sunday_Skill')]
                    # Add new ATK buff effect
                    t.effects.append({
                        "type": "atk_buff", 
                        "value": value, 
                        "duration": duration,
                        "source": "Sunday_Skill",
                        "description": f"ATK increased by {value}% from Sunday's skill"
                    })
                    log_msg(f"{t.name}'s ATK is increased by {value}% from Sunday's skill!")

def get_battle_mechanics():
    """Get battle mechanics configuration"""
    try:
        with open(os.path.join(DATA_DIR, 'battle_mechanics.json'), 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def get_battle_flag_config(flag_name):
    """Get configuration for a specific battle flag"""
    mechanics = get_battle_mechanics()
    battle_flags = mechanics.get('battle_flags', {})
    return battle_flags.get(flag_name, {})

def apply_battle_flag_triggers(battle_flags, trigger_type, enemies=None, log_msg=None):
    """Apply battle flag triggers based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_flags_config = mechanics.get('battle_flags', {})
    
    for flag_name, flag_config in battle_flags_config.items():
        triggers = flag_config.get('triggers', [])
        
        for trigger in triggers:
            if trigger.get('trigger') == trigger_type:
                # Check if this trigger applies
                if trigger.get('enemy'):
                    # Enemy-specific trigger
                    if enemies:
                        enemy_names = [e.name for e in enemies]
                        if trigger['enemy'] in enemy_names:
                            action = trigger.get('action')
                            if action == 'set_true':
                                battle_flags[flag_name] = True
                                if log_msg:
                                    log_msg(f"{trigger['enemy']} activates {flag_name}!")
                            elif action == 'set_false':
                                battle_flags[flag_name] = False
                                if log_msg:
                                    log_msg(f"{flag_name} is disabled!")
                else:
                    # General trigger
                    action = trigger.get('action')
                    if action == 'set_false':
                        battle_flags[flag_name] = False

def process_battle_events(battle_flags, event_type, party=None, enemies=None, log_msg=None):
    """Process battle events based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_events = mechanics.get('battle_events', {})
    events = battle_events.get(event_type, [])
    
    for event in events:
        flag_name = event.get('flag')
        condition = event.get('condition')
        
        if flag_name and battle_flags.get(flag_name, False):
            if condition == 'true':
                effects = event.get('effects', [])
                for effect in effects:
                    target_type = effect.get('target')
                    effect_type = effect.get('effect')
                    value = effect.get('value', 0)
                    
                    if target_type == 'ice_enemies' and enemies:
                        for enemy in enemies:
                            if hasattr(enemy, 'element') and enemy.element == 'Ice':
                                if effect_type == 'heal':
                                    heal_amount = min(int(enemy.max_hp * value), effect.get('max_heal', 1000))
                                    enemy.hp = min(enemy.hp + heal_amount, enemy.max_hp)
                                    if log_msg:
                                        log_msg(f"{enemy.name} heals {heal_amount} HP from hail!")
                    
                    elif target_type == 'non_ice_party' and party:
                        for char in party:
                            if hasattr(char, 'element') and char.element != 'Ice':
                                if effect_type == 'damage':
                                    char.hp -= value
                                    if log_msg:
                                        log_msg(f"{char.name} takes {value} damage from hail!")

def get_artifact_effect_value(artifact_name, effect_type, current_level=0):
    """Get the current effect value for an artifact at a given level"""
    artifacts = get_artifacts()
    artifact_data = next((art for art in artifacts if art['name'] == artifact_name), None)
    
    if not artifact_data:
        return 0
    
    upgrade_config = artifact_data.get('upgrade_config', {})
    effect_scaling = upgrade_config.get('effect_scaling', {})
    
    if effect_scaling.get('type') == 'linear':
        base_value = effect_scaling.get('base_value', 0)
        per_level_bonus = effect_scaling.get('per_level_bonus', 0)
        return base_value + (per_level_bonus * current_level)
    
    elif effect_scaling.get('type') == 'multi_effect':
        effects = effect_scaling.get('effects', [])
        for effect in effects:
            if effect.get('type') == effect_type:
                base_value = effect.get('base_value', 0)
                per_level_bonus = effect.get('per_level_bonus', 0)
                return base_value + (per_level_bonus * current_level)
    
    # Fallback to original effect value
    for effect in artifact_data.get('effects', []):
        if effect.get('type') == effect_type:
            return effect.get('value', 0)
    
    return 0

def apply_character_ascension(character):
    """Apply character ascension effects based on ascension level using data-driven approach."""
    unlocks = get_unlock_progress()
    character_ascensions = unlocks.get('character_ascensions', {})
    ascension_level = character_ascensions.get(character.name, 0)
    
    if ascension_level == 0:
        return
    
    # Get character data with ascension effects
    char_data = get_character_stats(character.name)
    if not char_data or 'ascension_effects' not in char_data:
        # Fallback to old hardcoded system if no ascension effects defined
        apply_legacy_ascension_effects(character, ascension_level)
        return
    
    # Apply data-driven ascension effects ONLY (don't fall back to legacy)
    for effect in char_data['ascension_effects']:
        effect_level = effect.get('level', 0)
        if ascension_level >= effect_level:
            apply_ascension_effect(character, effect)

def apply_ascension_effect(character, effect):
    """Apply a single ascension effect to a character."""
    effect_type = effect.get('type')
    target = effect.get('target')
    value = effect.get('value', 0)
    
    if effect_type == 'stat_bonus':
        if target == 'all_stats':
            # Apply bonus to all stats
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
            character.atk = int(character.atk * bonus_multiplier)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'max_hp':
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
        elif target == 'atk':
            bonus_multiplier = 1 + (value / 100)
            character.atk = int(character.atk * bonus_multiplier)
        elif target == 'defense':
            bonus_multiplier = 1 + (value / 100)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'debuff_resist':
            if not hasattr(character, 'debuff_resist'):
                character.debuff_resist = 0
            character.debuff_resist += value
    
    elif effect_type == 'skill_bonus':
        if target == 'basic_and_skill':
            character.basic_skill_bonus = value
        elif target == 'ultimate_and_stellar':
            character.ultimate_bonus = value
    
    elif effect_type == 'special_effect':
        if target == 'debuff_hit_rate':
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += value
        elif target == 'stellar_charge_duration':
            character.skip_ascension_5 = True
        elif target == 'effect_resist_buff':
            character.noel_ascension_5 = True
        elif target == 'freeze_chance':
            character.nimrod_ascension_5 = True
        elif target == 'energy_stellar_gain':
            character.ike_ascension_5 = True
        elif target == 'party_healing_bonus':
            character.tighnari_ascension_5 = True
        elif target == 'next_attack_bonus':
            character.sunday_ascension_3 = True
        elif target == 'atk_buff_per_100_atk':
            character.sunday_ascension_5 = True
        elif target == 'missing_hp_ult_bonus':
            character.missing_hp_ult_bonus = value
        elif target == 'revival_once':
            character.revival_once = value
        elif target == 'party_max_hp_bonus':
            character.party_max_hp_bonus = value

def apply_legacy_ascension_effects(character, ascension_level):
    """Fallback to old hardcoded ascension system for characters without data-driven effects."""
    # Apply 1st ascension effects (level 1+) - boost to all stats based on rarity
    if ascension_level >= 1:
        # Determine ascension bonus based on character rarity
        ascension_bonus = 1.10  # Default 10% for rare_starter and rare
        
        # Super rare characters get 15% bonus
        if character.name in ["Tighnari"]:
            ascension_bonus = 1.15
        
        # Ultra rare and primordial characters get 20% bonus
        if character.name in ["Sunday", "Placeholder Primordial"]:
            ascension_bonus = 1.20
        
        character.max_hp = int(character.max_hp * ascension_bonus)
        character.hp = character.max_hp
        character.atk = int(character.atk * ascension_bonus)
        character.defense = int(character.defense * ascension_bonus)
    
    # Apply 2nd ascension effects (level 2+) - 20% boost to basic attack and skill multipliers
    if ascension_level >= 2:
        character.basic_skill_bonus = 20  # 20% bonus to basic attack and skill multipliers
    
    # Apply 3rd ascension effects (level 3+)
    if ascension_level >= 3:
        if character.name == "Skip":
            character.max_hp = int(character.max_hp * 1.15)
            character.hp = character.max_hp
        elif character.name == "Noel":
            character.defense = int(character.defense * 1.15)
        elif character.name == "Nimrod":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Ike":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Tighnari":
            # Increase debuff hit rate by 15% (handled in skill logic)
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += 15
        elif character.name == "Sunday":
            # When using skill on ally, their next attack deals 25% more damage
            # This is handled in skill logic, just mark the character
            character.sunday_ascension_3 = True
    
    # Apply 4th ascension effects (level 4+) - 20% boost to ultimate and stellar ultimate multipliers
    if ascension_level >= 4:
        character.ultimate_bonus = 20  # 20% bonus to ultimate and stellar ultimate multipliers
    
    # Apply 5th ascension effects (level 5)
    if ascension_level >= 5:
        if character.name == "Skip":
            # Increase stellar charge buff duration by 2 turns
            character.skip_ascension_5 = True
        elif character.name == "Noel":
            # When Noel uses ultimate/stellar ultimate, all allies get +30% effect resist for 3 turns
            character.noel_ascension_5 = True
        elif character.name == "Nimrod":
            # Stellar ult freeze chance increased to 100%
            character.nimrod_ascension_5 = True
        elif character.name == "Ike":
            # When ally uses ability, for every enemy hit, Ike gains 1 energy and 1 stellar charge
            character.ike_ascension_5 = True
        elif character.name == "Tighnari":
            # While Tighnari is in party, all allies get 10% incoming healing bonus
            character.tighnari_ascension_5 = True
        elif character.name == "Sunday":
            # When using skill, for every 100 ATK Sunday has, increase selected ally's ATK by 1%
            character.sunday_ascension_5 = True
def process_passives(character, party, enemies):
    """
    Check and apply/remove passive effects for a character based on their passive_effects data.
    """
    if not hasattr(character, 'passive_effects'):
        # Try to load from character data if not present
        char_data = get_character_stats(character.name)
        if char_data and 'passive_effects' in char_data:
            character.passive_effects = char_data['passive_effects']
        else:
            return
    for passive in character.passive_effects:
        trigger = passive.get('trigger')
        effect = passive.get('effect')
        target = passive.get('target', 'self')
        # Remove any previous effect of this type if the trigger is not met
        def remove_effect_from(targets, effect_type, value=None):
            for t in targets:
                to_remove = []
                for e in t.effects:
                    if e.get('type') == effect_type and (value is None or e.get('value') == value):
                        to_remove.append(e)
                for e in to_remove:
                    t.effects.remove(e)
        # Determine targets
        if target == 'self':
            targets = [character]
        elif target == 'all_allies':
            targets = [c for c in party if c.hp > 0]
        elif target == 'skill_target':
            # Only valid during skill use, skip here
            continue
        else:
            targets = [character]
        # Trigger logic
        if trigger == 'hp_below_50':
            if character.hp < character.max_hp * 0.5:
                # Apply effect if not present
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
        elif trigger == 'ally_hp_below_50':
            # Skip's old passive - removed
            pass
        elif trigger == 'heal_ally_low_hp':
            # Skip's passive: increase incoming healing for all allies under 50% max HP by 20%
            for ally in party:
                if ally.hp > 0 and ally != character:  # Don't apply to self
                    if ally.hp < ally.max_hp * 0.5:  # Ally below 50% HP
                        # Apply healing bonus effect if not present
                        if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in ally.effects):
                            new_effect = effect.copy()
                            new_effect['source'] = 'passive'
                            ally.effects.append(new_effect)
                    else:
                        # Remove healing bonus effect if ally is above 50% HP
                        remove_effect_from([ally], effect['type'], effect.get('value'))
        elif trigger == 'always':
            for t in targets:
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    t.effects.append(new_effect)
        elif trigger == 'vs_element':
            # Only applies during attack, skip here
            continue
        elif trigger == 'from_element':
            # Only applies when being attacked, skip here
            continue
        elif trigger == 'party_has_caster':
            if any(c.classtype == 'Caster' and c.name != character.name for c in party):
                for t in targets:
                    if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                        new_effect = effect.copy()
                        new_effect['source'] = 'passive'
                        t.effects.append(new_effect)
            else:
                remove_effect_from(targets, effect['type'], effect.get('value'))
        elif trigger == 'caster_synergy':
            # Check if there's another caster in the party
            other_casters = [c for c in party if c.classtype == 'Caster' and c.name != character.name and c.hp > 0]
            
            debug_log(f"[PASSIVE DEBUG] {character.name} caster_synergy check: other_casters={[c.name for c in other_casters]}")
            
            if other_casters:
                # Apply effect to the character (Ike) instead of targets
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
                    debug_log(f"[PASSIVE DEBUG] Applied {effect['type']} effect to {character.name}")
                else:
                    debug_log(f"[PASSIVE DEBUG] {effect['type']} effect already exists on {character.name}")
                    
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
                debug_log(f"[PASSIVE DEBUG] Removed {effect['type']} effect from {character.name}")
        # Add more triggers as needed
    
    # Process effects and convert them to character attributes
    for effect in character.effects:
        effect_type = effect.get('type')
        value = effect.get('value', 0)
        
        if effect_type == 'ult_dmg_bonus':
            if not hasattr(character, 'ult_dmg_bonus'):
                character.ult_dmg_bonus = 0
            # Only set the value if it's different to avoid unnecessary resets
            if character.ult_dmg_bonus != value:
                character.ult_dmg_bonus = value
                debug_log(f"[DEBUG] Set {character.name}'s ult_dmg_bonus to {value}")
        elif effect_type == 'healing_bonus':
            if not hasattr(character, 'healing_bonus'):
                character.healing_bonus = 0
            character.healing_bonus = value
        elif effect_type == 'damage_bonus':
            if not hasattr(character, 'damage_bonus'):
                character.damage_bonus = 0
            character.damage_bonus = value
        # Add more effect types as needed

def process_ascension_party_effects(party):
    """Process ascension effects that apply to the entire party."""
    # --- Yakumo's 3rd ascension: All allies get 10% max HP bonus while in party ---
    yakumo_in_party = None
    for char in party:
        if char.name == "Yakumo" and hasattr(char, 'party_max_hp_bonus') and char.party_max_hp_bonus:
            yakumo_in_party = char
            break
    
    if yakumo_in_party:
        for ally in party:
            if ally.hp > 0 and ally != yakumo_in_party:
                # Check if max HP bonus effect already exists
                if not any(e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3' for e in ally.effects):
                    # Calculate the bonus HP
                    bonus_hp = int(ally.max_hp * yakumo_in_party.party_max_hp_bonus / 100)
                    ally.max_hp += bonus_hp
                    ally.hp += bonus_hp  # Also heal them by the same amount
                    ally.effects.append({
                        "type": "max_hp_bonus",
                        "value": yakumo_in_party.party_max_hp_bonus,
                        "source": "Yakumo_Asc3",
                        "description": f"{yakumo_in_party.party_max_hp_bonus}% max HP bonus from Yakumo's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Yakumo A3 max HP bonus to {ally.name}: +{bonus_hp} HP")
    else:
        # Remove max HP bonus effects if Yakumo is not in party or doesn't have ascension 3
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3')]
    
    # --- Tighnari's 5th ascension: All allies get 10% incoming healing bonus while in party ---
    tighnari_in_party = None
    for char in party:
        if char.name == "Tighnari" and hasattr(char, 'tighnari_ascension_5') and char.tighnari_ascension_5:
            tighnari_in_party = char
            break
    
    if tighnari_in_party:
        for ally in party:
            if ally.hp > 0 and ally != tighnari_in_party:
                # Check if incoming healing bonus effect already exists
                if not any(e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5' for e in ally.effects):
                    ally.effects.append({
                        "type": "healing_bonus",
                        "value": 10,
                        "source": "Tighnari_Asc5",
                        "description": "10% incoming healing bonus from Tighnari's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Tighnari A5 incoming healing bonus to {ally.name}")
    else:
        # Remove incoming healing bonus effects if Tighnari is not in party or doesn't have ascension 5
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5')]


# --- Type effectiveness helpers ---
def get_type_multiplier(attacker, defender):
    return element_system.calculate_damage_multiplier(attacker, defender)

def get_type_effectiveness_indicator(attacker, defender):
    """Get type effectiveness indicator (up arrow, down arrow, or empty string)"""
    multiplier = get_type_multiplier(attacker, defender)
    
    if multiplier > 1.0:
        return " ↑"  # Strong against
    elif multiplier < 1.0:
        return " ↓"  # Weak against
    else:
        return ""     # Neutral

def calculate_defense_reduction(defender):
    """Calculate damage reduction from defense stat, using effective defense for all characters and enemies."""
    if not hasattr(defender, 'defense'):
        return 0
    effective_defense = get_effective_defense(defender)
    constants = get_game_constants()
    max_reduction = constants['battle']['max_defense_reduction']
    # Every 10 defense reduces damage by 0.1%, up to max_reduction% max
    defense_reduction = min(max_reduction, effective_defense // 10 * 0.1)
    return defense_reduction

def calculate_final_damage(attacker, defender, base_damage, is_critical=False, crit_damage=50, log_msg=None, enemies_list=None):
    """Calculate final damage including defense, element interactions, and critical hits."""
    debug_log(f"[PASSIVE DEBUG] calculate_final_damage input: base_damage={base_damage}, defender={defender.name}")
    # Debug: Log all effects on defender if defender is an enemy
    if hasattr(defender, 'name') and hasattr(defender, 'effects') and 'DEBUG_MODE' in globals() and DEBUG_MODE[0] and log_msg:
        log_msg(f"[DEBUG] {defender.name} effects at damage calc:")
        for eff in defender.effects:
            log_msg(f"  {eff}")
    # Apply critical hit if applicable
    if is_critical and hasattr(attacker, 'classtype'):
        # Only use crit_dmg if attacker is a player character
        crit_damage_bonus = getattr(attacker, 'crit_dmg', crit_damage) if hasattr(attacker, 'atk') else crit_damage
        base_damage = int(base_damage * (1 + crit_damage_bonus / 100))
    
    # Apply element type effectiveness
    element_multiplier = get_type_multiplier(attacker, defender)
    base_damage = int(base_damage * element_multiplier)
    
    # Apply ATK buff if present
    atk_buff = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "atk_buff":
                atk_buff += effect.get("value", 0)
    
    if atk_buff > 0:
        base_damage = int(base_damage * (1 + atk_buff / 100))
    
    # Apply damage bonus if present (Luca's passive)
    if hasattr(attacker, 'damage_bonus') and attacker.damage_bonus > 0:
        base_damage = int(base_damage * (1 + attacker.damage_bonus / 100))
        debug_log(f"[PASSIVE DEBUG] Applied damage_bonus: {attacker.damage_bonus}% to {attacker.name}'s attack")
    
    # Apply damage type bonuses
    damage_type_bonus = 0
    
    # Get damage type bonuses from effects
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            effect_type = effect.get('type', '')
            value = effect.get('value', 0)
            if effect_type == 'basic_attack_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'skill_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'stellar_ultimate_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'follow_up_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'summon_dmg_bonus':
                damage_type_bonus += value
    
    # Add character's base damage bonuses
    damage_type_bonus += getattr(attacker, 'basic_attack_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'skill_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'ult_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'stellar_ult_dmg_bonus', 0)
    
    if damage_type_bonus > 0:
        base_damage = int(base_damage * (1 + damage_type_bonus / 100))
        debug_log(f"[DAMAGE BONUS] Applied damage type bonus: {damage_type_bonus}% to {attacker.name}'s attack")
    
    # Apply defense reduction
    defense_reduction = calculate_defense_reduction(defender)
    debug_log(f"[PASSIVE DEBUG] defense_reduction: {defense_reduction}% for {defender.name}")
    
    # Apply defense ignore if present (Sunday ascension 5)
    defense_ignore = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "defense_ignore":
                defense_ignore += effect.get("value", 0)
    
    # Reduce defense reduction by the ignore amount
    if defense_ignore > 0:
        defense_reduction = max(0, defense_reduction - defense_ignore)
    
    final_damage = int(base_damage * (1 - defense_reduction / 100))
    debug_log(f"[PASSIVE DEBUG] final_damage after defense: {final_damage} (base_damage={base_damage}, defense_reduction={defense_reduction}%)")
    
    # Always apply DR (damage reduction) for all enemies
    dr = get_total_dr(defender)
    # Debug logging for Magma Hurdler
    if hasattr(defender, 'name') and defender.name == 'Magma Hurdler':
        debug_log(f"[DR DEBUG] {defender.name} DR calculation: base_damage={base_damage}, dr={dr}%")
        debug_log(f"[DR DEBUG] {defender.name} effects: {defender.effects}")
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = int(final_damage * (1 - dr / 100))
    
    # Apply caster vulnerability if present
    if hasattr(defender, 'effects') and hasattr(attacker, 'classtype') and attacker.classtype == 'Caster':
        for effect in defender.effects:
            if effect.get("type") == "caster_vulnerability":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                break
    
    # Apply water protection if present
    if hasattr(defender, 'effects'):
        for effect in defender.effects:
            if effect.get("type") == "water_protection":
                protection_value = effect.get("value", 90)
                final_damage = int(final_damage * (1 - protection_value / 100))
                break
    
    # Apply next attack damage boost if present (Sunday ascension 3)
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "next_attack_damage_boost":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                # Remove the effect after it's used (only for damage-dealing abilities)
                if log_msg:  # Only consume if this is an actual attack (log_msg is present)
                    attacker.effects.remove(effect)
                    log_msg(f"{attacker.name}'s attack was boosted by {effect['value']}%!")
                break
    
    # Ensure minimum damage of 1, unless DR is 100% or more
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = max(1, final_damage)
    
    return final_damage, element_multiplier

def apply_damage_with_shield(target, damage):
    """Apply damage to target, considering shield absorption."""
    if hasattr(target, 'shield') and target.shield > 0:
        if target.shield >= damage:
            # Shield absorbs all damage
            target.shield -= damage
            absorbed = damage
            remaining_damage = 0
        else:
            # Shield is broken, remaining damage goes to HP
            absorbed = target.shield
            remaining_damage = damage - target.shield
            target.shield = 0
        
        if absorbed > 0:
            return absorbed, remaining_damage
        else:
            return 0, remaining_damage
    else:
        return 0, damage

def calculate_damage_with_crit(attacker, defender, base_damage, multiplier, reduction, enemies_list=None):
    is_crit = False
    # Only allow crits for player characters (BattleCharacter), not enemies
    if hasattr(attacker, 'classtype'):
        base_crit_rate = getattr(attacker, 'crit_rate', 10)
        crit_rate_buff = 0
        if hasattr(attacker, 'effects'):
            for effect in attacker.effects:
                if effect.get('type') == 'crit_rate_buff':
                    crit_rate_buff += effect.get('value', 0)
        total_crit_rate = base_crit_rate + crit_rate_buff
        is_crit = random.randint(1, 100) <= total_crit_rate
    final_damage, element_multiplier = calculate_final_damage(attacker, defender, base_damage, is_crit, enemies_list=enemies_list)
    return final_damage, is_crit, element_multiplier

class BattleCharacter:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.classtype = data['classtype']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.atk = data['atk']
        self.defense = data['defense']
        self.skills = data['skills']
        self.passive = data['passive']
        self.energy = 0
        self.sp = 0
        # Crit system is now data-driven
        from battle import get_game_constants
        constants = get_game_constants()
        self.crit_rate = data.get('crit_rate', constants['battle'].get('default_crit_chance', 5))
        self.crit_dmg = data.get('crit_dmg', constants['battle'].get('default_crit_damage', 50))
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_dealt = 0
        self.total_healing_done = 0
        self.total_damage_taken = 0
        self.total_healing_received = 0
        self.total_hp_lost = 0  # New stat: total HP lost
        self.alive = True
        # Artifact-related attributes
        self.equipped_artifact = None
        self.healing_bonus = 0
        self.ult_dmg_bonus = 0
        self.pink_water = False
        self.legend_rebirth = False
        self.legend_rebirth_used = False
        self.revival_used = False  # For Luca's revival mechanic
        self.shield = 0  # Shield HP that absorbs damage
        # Stellar charge system
        self.max_stellar_charge = data.get('max_stellar_charge', 100)
        self.stellar_charge = 0
        # Energy system
        self.max_energy = data.get('max_energy', 100)
        self.energy = 0
        # New stats for energy/stellar charge gain and damage bonuses
        self.energy_gain_bonus = 0
        self.stellar_charge_gain_bonus = 0
        self.basic_attack_dmg_bonus = 0
        self.skill_dmg_bonus = 0
        self.ult_dmg_bonus = 0  # Already exists, but keeping for consistency
        self.stellar_ult_dmg_bonus = 0

class BattleEnemy:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.defense = data['defense']
        self.attack_type = data['attack_type']
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_taken = 0
        self.alive = True
        # Add base debuff resist from enemy data
        self.base_debuff_resist = data.get('debuff_resist', 0)

# Main battle function

# Global farming level variables
# farming_level_globals = {
#     'farming_level': False,
#     'slimes_killed': [0],
#     'slime_generation': [1],
#     'max_slimes': 100,
#     'shards_per_slime': 50,
#     'scaling_factor': 1.05
# }

# def handle_enemy_death(enemy_idx, enemies, log_msg, update_ui, show_battle_stats, level, party, content_frame):
#     """Handle enemy death and spawn new slime if farming level"""
#     if not farming_level_globals['farming_level']:
#         return
#     
#     # Check if this is a Foam Slime
#     if enemies[enemy_idx].name == "Foam Slime":
#         farming_level_globals['slimes_killed'][0] += 1
#         log_msg(f"Slime #{farming_level_globals['slimes_killed'][0]} defeated! ({farming_level_globals['slimes_killed'][0]}/{farming_level_globals['max_slimes']})")
#         
#         # Spawn new slime if we haven't reached the limit
#         if farming_level_globals['slimes_killed'][0] < farming_level_globals['max_slimes']:
#             new_slime = spawn_new_slime()
#             if new_slime:
#                 enemies[enemy_idx] = new_slime
#                 log_msg(f"New Foam Slime (Gen {new_slime.generation}) spawns!")
#                 update_ui()
#         else:
#             # Battle won - all slimes killed
#             log_msg(f"All {farming_level_globals['max_slimes']} slimes defeated! Battle won!")
#             show_battle_stats(party, enemies, content_frame, level, {"slimes_killed": farming_level_globals['slimes_killed'][0], "shards_earned": farming_level_globals['slimes_killed'][0] * farming_level_globals['shards_per_slime']})
# def spawn_new_slime():
#     """Spawn a new Foam Slime with scaled stats"""
#     # Get base Foam Slime stats
#     base_stats = get_enemy_stats("Foam Slime")
#     if not base_stats:
#         return None
#     
#     # Scale stats based on generation
#     scale_multiplier = farming_level_globals['scaling_factor'] ** farming_level_globals['slime_generation'][0]
#     new_stats = base_stats.copy()
#     new_stats['max_hp'] = int(base_stats['max_hp'] * scale_multiplier)
#     new_stats['defense'] = int(base_stats['defense'] * scale_multiplier)
#     
#     # Create the new slime
#     new_slime = BattleEnemy(new_stats)
#     new_slime.generation = farming_level_globals['slime_generation'][0]  # Track generation for display
#     
#     farming_level_globals['slime_generation'][0] += 1
#     return new_slime
import tkinter as tk
from tkinter import ttk
import random
import os
import json
from elements import element_system, ELEMENT_COLORS
from element_icons import element_icon_manager
import math
from battle_log import BattleLogger

# Debug toggle system
DEBUG_MODE = [False]  # Debug mode disabled by default

def toggle_debug(enable):
    """Toggle debug mode on/off"""
    DEBUG_MODE[0] = enable

def debug_log(msg):
    """Log message only if debug mode is enabled"""
    if DEBUG_MODE[0]:
        print(f"[DEBUG] {msg}")

# --- Data loading helpers ---
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')

def load_json(filename):
    with open(os.path.join(DATA_DIR, filename), 'r', encoding='utf-8') as f:
        return json.load(f)

def get_game_constants():
    """Load game constants from the data file."""
    try:
        return load_json('game_constants.json')
    except FileNotFoundError:
        # Fallback constants if file doesn't exist
        return {
            "battle": {
                "max_defense_reduction": 80,
                "max_energy": 200,
                "max_stellar_charge": 300,
                "default_crit_damage": 50,
                "default_crit_chance": 5
            },
            "passives": {
                "hp_thresholds": {
                    "low_hp": 0.5,
                    "critical_hp": 0.25
                },
                "bonus_multipliers": {
                    "noel_def_bonus": 0.6,
                    "skip_healing_bonus": 0.2
                }
            },
            "artifacts": {
                "foam_slime_gel_hp_bonus": 0.10,
                "star_fruit_healing_bonus": 15,
                "pink_water_ult_bonus": 20
            },
            "energy_costs": {
                "default_ultimate": 100,
                "skip_ultimate": 80,
                "sunday_ultimate": 120
            },
            "element_multipliers": {
                "neutral_damage_taken": 0.9,
                "weak_multiplier": 0.75
            }
        }

def get_characters():
    return load_json('characters.json')

def get_enemies():
    return load_json('enemies.json')

def get_party():
    return load_json('partyslots.json').get('current_party', [None]*5)

def get_artifacts():
    return load_json('artifacts.json')

def get_unlock_progress():
    try:
        return load_json('unlock_progress.json')
    except FileNotFoundError:
        return {}

def get_equipped_artifacts():
    try:
        return load_json('equipped_artifacts.json')
    except FileNotFoundError:
        return {}

def get_dark_mode_setting():
    """Check if dark mode is enabled in settings."""
    return True  # Always return True for dark mode

def get_character_display_name(char_name, include_heart=True):
    """Get character display name with heart symbol for affection level 10"""
    if not include_heart:
        return char_name
    
    try:
        from affection_system import get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(char_name, 0)
        affection_level = get_affection_level_from_points(char_name, affection_points)
        
        if affection_level == 10:
            return f"{char_name} ♥"
        else:
            return char_name
    except Exception:
        return char_name

def get_enemy_stats(name):
    for e in get_enemies():
        if e['name'] == name:
            return e.copy()
    return None

def get_character_stats(name):
     for c in get_characters():
         if c['name'] == name:
             return c.copy()
     return None

def get_character_with_affection_bonuses(name):
    """Get character stats with affection bonuses applied"""
    char_data = get_character_stats(name)
    if not char_data:
        return None
    
    # Get affection bonuses
    try:
        from affection_system import calculate_affection_bonuses, get_affection_level_from_points
        unlocks = get_unlock_progress()
        affection_points = unlocks.get('affection_levels', {}).get(name, 0)
        affection_level = get_affection_level_from_points(name, affection_points)
        bonuses = calculate_affection_bonuses(name, affection_level)
        
        # Apply bonuses to stats
        enhanced_char = char_data.copy()
        enhanced_char['max_hp'] = int(char_data['max_hp'] * (1 + bonuses['max_hp_bonus'] / 100))
        enhanced_char['atk'] = int(char_data['atk'] * (1 + bonuses['atk_bonus'] / 100))
        enhanced_char['defense'] = int(char_data['defense'] * (1 + bonuses['def_bonus'] / 100))
        
        return enhanced_char
    except Exception as e:
        print(f"Error applying affection bonuses for {name}: {e}")
        return char_data

def get_effective_defense(character):
    """Calculate effective defense including active buffs, debuffs, and passives."""
    constants = get_game_constants()
    effective_def = character.defense
    
    # Load character data for passive effects
    char_data = get_character_stats(character.name)
    if char_data and 'passive_effects' in char_data:
        for passive in char_data['passive_effects']:
            if passive.get('trigger') == 'hp_below_50':
                threshold = constants['passives']['hp_thresholds']['low_hp']
                if character.hp < character.max_hp * threshold:
                    effect = passive.get('effect', {})
                    if effect.get('type') == 'def_buff':
                        bonus_multiplier = effect.get('value', 60) / 100
                        effective_def += int(character.defense * bonus_multiplier)
    
    # Apply all def buffs
    for effect in character.effects:
        if effect.get("type") == "def_buff":
            if effect.get("is_percentage", False):
                effective_def += int(character.defense * effect["value"] / 100)
            else:
                effective_def += effect["value"]
    # Apply all def debuffs (percentage-based, always subtract)
    for effect in character.effects:
        if effect.get("type") == "def_debuff":
            effective_def -= int(character.defense * effect["value"] / 100)
    if effective_def < 0:
        effective_def = 0
    return effective_def

def apply_artifact_effects(character, artifact_name):
    """Apply artifact effects to a character using data-driven configuration."""
    if not artifact_name:
        return
    
    # Get artifact data
    artifacts = get_artifacts()
    artifact = None
    for art in artifacts:
        if art['name'] == artifact_name:
            artifact = art
            break
    
    if not artifact:
        return
    
    # Get upgrade level
    unlocks = get_unlock_progress()
    artifact_upgrades = unlocks.get('artifact_upgrades', {})
    upgrade_level = artifact_upgrades.get(artifact_name, 0)
    
    # Apply effects based on artifact configuration
    if 'effects' in artifact:
        for effect in artifact['effects']:
            effect_type = effect.get('type')
            
            # Get data-driven effect value
            value = get_artifact_effect_value(artifact_name, effect_type, upgrade_level)
            
            if effect_type == 'max_hp_bonus':
                character.max_hp = int(character.max_hp * (1 + value))
                character.hp = character.max_hp
            elif effect_type == 'healing_bonus':
                if not hasattr(character, 'healing_bonus'):
                    character.healing_bonus = 0
                character.healing_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                if not hasattr(character, 'ult_dmg_bonus'):
                    character.ult_dmg_bonus = 0
                character.ult_dmg_bonus += value
            elif effect_type == 'energy_gain_on_ult':
                if not hasattr(character, 'energy_gain_on_ult'):
                    character.energy_gain_on_ult = 0
                character.energy_gain_on_ult += value
            elif effect_type == 'revive_once':
                character.legend_rebirth = True
                character.legend_rebirth_used = False
                character.revive_hp_ratio = value

def get_enemy_behavior_config(enemy_name):
    """Get behavior configuration for an enemy"""
    enemies = get_enemies()
    enemy_data = next((enemy for enemy in enemies if enemy.get('name') == enemy_name), None)
    
    if enemy_data:
        return enemy_data.get('behavior_config', {})
    return {}

def handle_enemy_death_effect(enemy, enemies, log_msg, handle_enemy_death, level):
    """Handle enemy death effects based on data-driven configuration"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    death_effect = behavior_config.get('death_effect')
    
    if death_effect == 'spawn_slime':
        spawn_config = behavior_config.get('spawn_config', {})
        enemy_name = spawn_config.get('enemy_name', 'Foam Slime')
        max_spawns = spawn_config.get('max_spawns', 2)
        spawn_interval = spawn_config.get('spawn_interval', 2000)
        
        # Spawn new enemies
        for _ in range(max_spawns):
            new_enemy = BattleEnemy(get_enemy_stats(enemy_name))
            enemies.append(new_enemy)
            log_msg(f"{enemy_name} spawned!")
        
        # Update UI after spawn interval
        if hasattr(handle_enemy_death, 'update_ui'):
            handle_enemy_death.update_ui()
    
    elif death_effect == 'end_battle':
        log_msg(f"{enemy.name} defeated! Battle complete!")
        # This will be handled by the calling function

def should_use_special_ai_handling(enemy):
    """Check if enemy requires special AI handling"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('special_ai_handling', False)

def should_debug_log_enemy(enemy):
    """Check if enemy should have debug logging"""
    behavior_config = get_enemy_behavior_config(enemy.name)
    return behavior_config.get('debug_logging', False)

def get_skill_config(skill_name):
    """Get skill configuration for a skill"""
    try:
        with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
            skills_data = json.load(f)
        
        skill_data = next((s for s in skills_data if s['name'] == skill_name), None)
        if skill_data:
            return skill_data.get('skill_config', {})
        return {}
    except Exception:
        return {}

def apply_skill_special_effects(skill_name, caster, targets, log_msg):
    """Apply special effects based on skill configuration"""
    skill_config = get_skill_config(skill_name)
    special_effects = skill_config.get('special_effects', {})
    
    for effect_name, effect_config in special_effects.items():
        effect_type = effect_config.get('type')
        
        if effect_type == 'duration_bonus':
            # Handle Skip's Stellar Ultimate ascension 5 bonus
            if hasattr(caster, 'skip_ascension_5') and caster.skip_ascension_5:
                bonus_duration = effect_config.get('bonus_duration', 0)
                # This will be applied in the main effect processing
                debug_log(f"[DEBUG] Applied {effect_name}: {effect_config.get('description', '')}")
        
        elif effect_type == 'cleanse_debuff':
            # Handle Sunday's passive cleanse
            if caster.name == 'Sunday':
                debuff_types = set(effect_config.get('debuff_types', []))
                for t in targets:
                    debuffs = [e for e in t.effects if e.get('type') in debuff_types]
                    if debuffs:
                        latest_debuff = debuffs[-1]
                        t.effects.remove(latest_debuff)
                        log_msg(f"Sunday cleanses {latest_debuff.get('type','a debuff')} from {t.name}!")
        
        elif effect_type == 'next_attack_boost':
            # Handle Sunday's ascension 3 bonus
            if hasattr(caster, 'sunday_ascension_3') and caster.sunday_ascension_3:
                value = effect_config.get('value', 0)
                for t in targets:
                    # Remove any existing next attack boost from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'next_attack_damage_boost' and e.get('source') == 'Sunday_Skill')]
                    # Add new next attack boost
                    t.effects.append({
                        "type": "next_attack_damage_boost", 
                        "value": value, 
                        "source": "Sunday_Skill",
                        "description": f"Next attack deals {value}% more damage"
                    })
                    log_msg(f"{t.name}'s next attack will deal {value}% more damage!")
        
        elif effect_type == 'atk_buff':
            # Handle Sunday's ascension 5 bonus
            if hasattr(caster, 'sunday_ascension_5') and caster.sunday_ascension_5:
                value = effect_config.get('value', 0)
                duration = effect_config.get('duration', 3)
                for t in targets:
                    # Remove any existing ATK buff from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'atk_buff' and e.get('source') == 'Sunday_Skill')]
                    # Add new ATK buff effect
                    t.effects.append({
                        "type": "atk_buff", 
                        "value": value, 
                        "duration": duration,
                        "source": "Sunday_Skill",
                        "description": f"ATK increased by {value}% from Sunday's skill"
                    })
                    log_msg(f"{t.name}'s ATK is increased by {value}% from Sunday's skill!")

def get_battle_mechanics():
    """Get battle mechanics configuration"""
    try:
        with open(os.path.join(DATA_DIR, 'battle_mechanics.json'), 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return {}

def get_battle_flag_config(flag_name):
    """Get configuration for a specific battle flag"""
    mechanics = get_battle_mechanics()
    battle_flags = mechanics.get('battle_flags', {})
    return battle_flags.get(flag_name, {})

def apply_battle_flag_triggers(battle_flags, trigger_type, enemies=None, log_msg=None):
    """Apply battle flag triggers based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_flags_config = mechanics.get('battle_flags', {})
    
    for flag_name, flag_config in battle_flags_config.items():
        triggers = flag_config.get('triggers', [])
        
        for trigger in triggers:
            if trigger.get('trigger') == trigger_type:
                # Check if this trigger applies
                if trigger.get('enemy'):
                    # Enemy-specific trigger
                    if enemies:
                        enemy_names = [e.name for e in enemies]
                        if trigger['enemy'] in enemy_names:
                            action = trigger.get('action')
                            if action == 'set_true':
                                battle_flags[flag_name] = True
                                if log_msg:
                                    log_msg(f"{trigger['enemy']} activates {flag_name}!")
                            elif action == 'set_false':
                                battle_flags[flag_name] = False
                                if log_msg:
                                    log_msg(f"{flag_name} is disabled!")
                else:
                    # General trigger
                    action = trigger.get('action')
                    if action == 'set_false':
                        battle_flags[flag_name] = False

def process_battle_events(battle_flags, event_type, party=None, enemies=None, log_msg=None):
    """Process battle events based on data-driven configuration"""
    mechanics = get_battle_mechanics()
    battle_events = mechanics.get('battle_events', {})
    events = battle_events.get(event_type, [])
    
    for event in events:
        flag_name = event.get('flag')
        condition = event.get('condition')
        
        if flag_name and battle_flags.get(flag_name, False):
            if condition == 'true':
                effects = event.get('effects', [])
                for effect in effects:
                    target_type = effect.get('target')
                    effect_type = effect.get('effect')
                    value = effect.get('value', 0)
                    
                    if target_type == 'ice_enemies' and enemies:
                        for enemy in enemies:
                            if hasattr(enemy, 'element') and enemy.element == 'Ice':
                                if effect_type == 'heal':
                                    heal_amount = min(int(enemy.max_hp * value), effect.get('max_heal', 1000))
                                    enemy.hp = min(enemy.hp + heal_amount, enemy.max_hp)
                                    if log_msg:
                                        log_msg(f"{enemy.name} heals {heal_amount} HP from hail!")
                    
                    elif target_type == 'non_ice_party' and party:
                        for char in party:
                            if hasattr(char, 'element') and char.element != 'Ice':
                                if effect_type == 'damage':
                                    char.hp -= value
                                    if log_msg:
                                        log_msg(f"{char.name} takes {value} damage from hail!")

def get_artifact_effect_value(artifact_name, effect_type, current_level=0):
    """Get the current effect value for an artifact at a given level"""
    artifacts = get_artifacts()
    artifact_data = next((art for art in artifacts if art['name'] == artifact_name), None)
    
    if not artifact_data:
        return 0
    
    upgrade_config = artifact_data.get('upgrade_config', {})
    effect_scaling = upgrade_config.get('effect_scaling', {})
    
    if effect_scaling.get('type') == 'linear':
        base_value = effect_scaling.get('base_value', 0)
        per_level_bonus = effect_scaling.get('per_level_bonus', 0)
        return base_value + (per_level_bonus * current_level)
    
    elif effect_scaling.get('type') == 'multi_effect':
        effects = effect_scaling.get('effects', [])
        for effect in effects:
            if effect.get('type') == effect_type:
                base_value = effect.get('base_value', 0)
                per_level_bonus = effect.get('per_level_bonus', 0)
                return base_value + (per_level_bonus * current_level)
    
    # Fallback to original effect value
    for effect in artifact_data.get('effects', []):
        if effect.get('type') == effect_type:
            return effect.get('value', 0)
    
    return 0

def apply_character_ascension(character):
    """Apply character ascension effects based on ascension level using data-driven approach."""
    unlocks = get_unlock_progress()
    character_ascensions = unlocks.get('character_ascensions', {})
    ascension_level = character_ascensions.get(character.name, 0)
    
    if ascension_level == 0:
        return
    
    # Get character data with ascension effects
    char_data = get_character_stats(character.name)
    if not char_data or 'ascension_effects' not in char_data:
        # Fallback to old hardcoded system if no ascension effects defined
        apply_legacy_ascension_effects(character, ascension_level)
        return
    
    # Apply data-driven ascension effects ONLY (don't fall back to legacy)
    for effect in char_data['ascension_effects']:
        effect_level = effect.get('level', 0)
        if ascension_level >= effect_level:
            apply_ascension_effect(character, effect)

def apply_ascension_effect(character, effect):
    """Apply a single ascension effect to a character."""
    effect_type = effect.get('type')
    target = effect.get('target')
    value = effect.get('value', 0)
    
    if effect_type == 'stat_bonus':
        if target == 'all_stats':
            # Apply bonus to all stats
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
            character.atk = int(character.atk * bonus_multiplier)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'max_hp':
            bonus_multiplier = 1 + (value / 100)
            character.max_hp = int(character.max_hp * bonus_multiplier)
            character.hp = character.max_hp
        elif target == 'atk':
            bonus_multiplier = 1 + (value / 100)
            character.atk = int(character.atk * bonus_multiplier)
        elif target == 'defense':
            bonus_multiplier = 1 + (value / 100)
            character.defense = int(character.defense * bonus_multiplier)
        elif target == 'debuff_resist':
            if not hasattr(character, 'debuff_resist'):
                character.debuff_resist = 0
            character.debuff_resist += value
    
    elif effect_type == 'skill_bonus':
        if target == 'basic_and_skill':
            character.basic_skill_bonus = value
        elif target == 'ultimate_and_stellar':
            character.ultimate_bonus = value
    
    elif effect_type == 'special_effect':
        if target == 'debuff_hit_rate':
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += value
        elif target == 'stellar_charge_duration':
            character.skip_ascension_5 = True
        elif target == 'effect_resist_buff':
            character.noel_ascension_5 = True
        elif target == 'freeze_chance':
            character.nimrod_ascension_5 = True
        elif target == 'energy_stellar_gain':
            character.ike_ascension_5 = True
        elif target == 'party_healing_bonus':
            character.tighnari_ascension_5 = True
        elif target == 'next_attack_bonus':
            character.sunday_ascension_3 = True
        elif target == 'atk_buff_per_100_atk':
            character.sunday_ascension_5 = True
        elif target == 'missing_hp_ult_bonus':
            character.missing_hp_ult_bonus = value
        elif target == 'revival_once':
            character.revival_once = value
        elif target == 'party_max_hp_bonus':
            character.party_max_hp_bonus = value

def apply_legacy_ascension_effects(character, ascension_level):
    """Fallback to old hardcoded ascension system for characters without data-driven effects."""
    # Apply 1st ascension effects (level 1+) - boost to all stats based on rarity
    if ascension_level >= 1:
        # Determine ascension bonus based on character rarity
        ascension_bonus = 1.10  # Default 10% for rare_starter and rare
        
        # Super rare characters get 15% bonus
        if character.name in ["Tighnari"]:
            ascension_bonus = 1.15
        
        # Ultra rare and primordial characters get 20% bonus
        if character.name in ["Sunday", "Placeholder Primordial"]:
            ascension_bonus = 1.20
        
        character.max_hp = int(character.max_hp * ascension_bonus)
        character.hp = character.max_hp
        character.atk = int(character.atk * ascension_bonus)
        character.defense = int(character.defense * ascension_bonus)
    
    # Apply 2nd ascension effects (level 2+) - 20% boost to basic attack and skill multipliers
    if ascension_level >= 2:
        character.basic_skill_bonus = 20  # 20% bonus to basic attack and skill multipliers
    
    # Apply 3rd ascension effects (level 3+)
    if ascension_level >= 3:
        if character.name == "Skip":
            character.max_hp = int(character.max_hp * 1.15)
            character.hp = character.max_hp
        elif character.name == "Noel":
            character.defense = int(character.defense * 1.15)
        elif character.name == "Nimrod":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Ike":
            character.atk = int(character.atk * 1.15)
        elif character.name == "Tighnari":
            # Increase debuff hit rate by 15% (handled in skill logic)
            if not hasattr(character, 'debuff_hit_rate'):
                character.debuff_hit_rate = 0
            character.debuff_hit_rate += 15
        elif character.name == "Sunday":
            # When using skill on ally, their next attack deals 25% more damage
            # This is handled in skill logic, just mark the character
            character.sunday_ascension_3 = True
    
    # Apply 4th ascension effects (level 4+) - 20% boost to ultimate and stellar ultimate multipliers
    if ascension_level >= 4:
        character.ultimate_bonus = 20  # 20% bonus to ultimate and stellar ultimate multipliers
    
    # Apply 5th ascension effects (level 5)
    if ascension_level >= 5:
        if character.name == "Skip":
            # Increase stellar charge buff duration by 2 turns
            character.skip_ascension_5 = True
        elif character.name == "Noel":
            # When Noel uses ultimate/stellar ultimate, all allies get +30% effect resist for 3 turns
            character.noel_ascension_5 = True
        elif character.name == "Nimrod":
            # Stellar ult freeze chance increased to 100%
            character.nimrod_ascension_5 = True
        elif character.name == "Ike":
            # When ally uses ability, for every enemy hit, Ike gains 1 energy and 1 stellar charge
            character.ike_ascension_5 = True
        elif character.name == "Tighnari":
            # While Tighnari is in party, all allies get 10% incoming healing bonus
            character.tighnari_ascension_5 = True
        elif character.name == "Sunday":
            # When using skill, for every 100 ATK Sunday has, increase selected ally's ATK by 1%
            character.sunday_ascension_5 = True
def process_passives(character, party, enemies):
    """
    Check and apply/remove passive effects for a character based on their passive_effects data.
    """
    if not hasattr(character, 'passive_effects'):
        # Try to load from character data if not present
        char_data = get_character_stats(character.name)
        if char_data and 'passive_effects' in char_data:
            character.passive_effects = char_data['passive_effects']
        else:
            return
    for passive in character.passive_effects:
        trigger = passive.get('trigger')
        effect = passive.get('effect')
        target = passive.get('target', 'self')
        # Remove any previous effect of this type if the trigger is not met
        def remove_effect_from(targets, effect_type, value=None):
            for t in targets:
                to_remove = []
                for e in t.effects:
                    if e.get('type') == effect_type and (value is None or e.get('value') == value):
                        to_remove.append(e)
                for e in to_remove:
                    t.effects.remove(e)
        # Determine targets
        if target == 'self':
            targets = [character]
        elif target == 'all_allies':
            targets = [c for c in party if c.hp > 0]
        elif target == 'skill_target':
            # Only valid during skill use, skip here
            continue
        else:
            targets = [character]
        # Trigger logic
        if trigger == 'hp_below_50':
            if character.hp < character.max_hp * 0.5:
                # Apply effect if not present
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
        elif trigger == 'ally_hp_below_50':
            # Skip's old passive - removed
            pass
        elif trigger == 'heal_ally_low_hp':
            # Skip's passive: increase incoming healing for all allies under 50% max HP by 20%
            for ally in party:
                if ally.hp > 0 and ally != character:  # Don't apply to self
                    if ally.hp < ally.max_hp * 0.5:  # Ally below 50% HP
                        # Apply healing bonus effect if not present
                        if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in ally.effects):
                            new_effect = effect.copy()
                            new_effect['source'] = 'passive'
                            ally.effects.append(new_effect)
                    else:
                        # Remove healing bonus effect if ally is above 50% HP
                        remove_effect_from([ally], effect['type'], effect.get('value'))
        elif trigger == 'always':
            for t in targets:
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    t.effects.append(new_effect)
        elif trigger == 'vs_element':
            # Only applies during attack, skip here
            continue
        elif trigger == 'from_element':
            # Only applies when being attacked, skip here
            continue
        elif trigger == 'party_has_caster':
            if any(c.classtype == 'Caster' and c.name != character.name for c in party):
                for t in targets:
                    if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                        new_effect = effect.copy()
                        new_effect['source'] = 'passive'
                        t.effects.append(new_effect)
            else:
                remove_effect_from(targets, effect['type'], effect.get('value'))
        elif trigger == 'caster_synergy':
            # Check if there's another caster in the party
            other_casters = [c for c in party if c.classtype == 'Caster' and c.name != character.name and c.hp > 0]
            
            debug_log(f"[PASSIVE DEBUG] {character.name} caster_synergy check: other_casters={[c.name for c in other_casters]}")
            
            if other_casters:
                # Apply effect to the character (Ike) instead of targets
                if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in character.effects):
                    new_effect = effect.copy()
                    new_effect['source'] = 'passive'
                    character.effects.append(new_effect)
                    debug_log(f"[PASSIVE DEBUG] Applied {effect['type']} effect to {character.name}")
                else:
                    debug_log(f"[PASSIVE DEBUG] {effect['type']} effect already exists on {character.name}")
                    
            else:
                remove_effect_from([character], effect['type'], effect.get('value'))
                debug_log(f"[PASSIVE DEBUG] Removed {effect['type']} effect from {character.name}")
        # Add more triggers as needed
    
    # Process effects and convert them to character attributes
    for effect in character.effects:
        effect_type = effect.get('type')
        value = effect.get('value', 0)
        
        if effect_type == 'ult_dmg_bonus':
            if not hasattr(character, 'ult_dmg_bonus'):
                character.ult_dmg_bonus = 0
            # Only set the value if it's different to avoid unnecessary resets
            if character.ult_dmg_bonus != value:
                character.ult_dmg_bonus = value
                debug_log(f"[DEBUG] Set {character.name}'s ult_dmg_bonus to {value}")
        elif effect_type == 'healing_bonus':
            if not hasattr(character, 'healing_bonus'):
                character.healing_bonus = 0
            character.healing_bonus = value
        elif effect_type == 'damage_bonus':
            if not hasattr(character, 'damage_bonus'):
                character.damage_bonus = 0
            character.damage_bonus = value
        # Add more effect types as needed

def process_ascension_party_effects(party):
    """Process ascension effects that apply to the entire party."""
    # --- Yakumo's 3rd ascension: All allies get 10% max HP bonus while in party ---
    yakumo_in_party = None
    for char in party:
        if char.name == "Yakumo" and hasattr(char, 'party_max_hp_bonus') and char.party_max_hp_bonus:
            yakumo_in_party = char
            break
    
    if yakumo_in_party:
        for ally in party:
            if ally.hp > 0 and ally != yakumo_in_party:
                # Check if max HP bonus effect already exists
                if not any(e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3' for e in ally.effects):
                    # Calculate the bonus HP
                    bonus_hp = int(ally.max_hp * yakumo_in_party.party_max_hp_bonus / 100)
                    ally.max_hp += bonus_hp
                    ally.hp += bonus_hp  # Also heal them by the same amount
                    ally.effects.append({
                        "type": "max_hp_bonus",
                        "value": yakumo_in_party.party_max_hp_bonus,
                        "source": "Yakumo_Asc3",
                        "description": f"{yakumo_in_party.party_max_hp_bonus}% max HP bonus from Yakumo's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Yakumo A3 max HP bonus to {ally.name}: +{bonus_hp} HP")
    else:
        # Remove max HP bonus effects if Yakumo is not in party or doesn't have ascension 3
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'max_hp_bonus' and e.get('source') == 'Yakumo_Asc3')]
    
    # --- Tighnari's 5th ascension: All allies get 10% incoming healing bonus while in party ---
    tighnari_in_party = None
    for char in party:
        if char.name == "Tighnari" and hasattr(char, 'tighnari_ascension_5') and char.tighnari_ascension_5:
            tighnari_in_party = char
            break
    
    if tighnari_in_party:
        for ally in party:
            if ally.hp > 0 and ally != tighnari_in_party:
                # Check if incoming healing bonus effect already exists
                if not any(e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5' for e in ally.effects):
                    ally.effects.append({
                        "type": "healing_bonus",
                        "value": 10,
                        "source": "Tighnari_Asc5",
                        "description": "10% incoming healing bonus from Tighnari's ascension"
                    })
                    debug_log(f"[PASSIVE DEBUG] Applied Tighnari A5 incoming healing bonus to {ally.name}")
    else:
        # Remove incoming healing bonus effects if Tighnari is not in party or doesn't have ascension 5
        for ally in party:
            if ally.hp > 0:
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5')]


# --- Type effectiveness helpers ---
def get_type_multiplier(attacker, defender):
    return element_system.calculate_damage_multiplier(attacker, defender)

def get_type_effectiveness_indicator(attacker, defender):
    """Get type effectiveness indicator (up arrow, down arrow, or empty string)"""
    multiplier = get_type_multiplier(attacker, defender)
    
    if multiplier > 1.0:
        return " ↑"  # Strong against
    elif multiplier < 1.0:
        return " ↓"  # Weak against
    else:
        return ""     # Neutral

def calculate_defense_reduction(defender):
    """Calculate damage reduction from defense stat, using effective defense for all characters and enemies."""
    if not hasattr(defender, 'defense'):
        return 0
    effective_defense = get_effective_defense(defender)
    constants = get_game_constants()
    max_reduction = constants['battle']['max_defense_reduction']
    # Every 10 defense reduces damage by 0.1%, up to max_reduction% max
    defense_reduction = min(max_reduction, effective_defense // 10 * 0.1)
    return defense_reduction

def calculate_final_damage(attacker, defender, base_damage, is_critical=False, crit_damage=50, log_msg=None, enemies_list=None):
    """Calculate final damage including defense, element interactions, and critical hits."""
    debug_log(f"[PASSIVE DEBUG] calculate_final_damage input: base_damage={base_damage}, defender={defender.name}")
    # Debug: Log all effects on defender if defender is an enemy
    if hasattr(defender, 'name') and hasattr(defender, 'effects') and 'DEBUG_MODE' in globals() and DEBUG_MODE[0] and log_msg:
        log_msg(f"[DEBUG] {defender.name} effects at damage calc:")
        for eff in defender.effects:
            log_msg(f"  {eff}")
    # Apply critical hit if applicable
    if is_critical and hasattr(attacker, 'classtype'):
        # Only use crit_dmg if attacker is a player character
        crit_damage_bonus = getattr(attacker, 'crit_dmg', crit_damage) if hasattr(attacker, 'atk') else crit_damage
        base_damage = int(base_damage * (1 + crit_damage_bonus / 100))
    
    # Apply element type effectiveness
    element_multiplier = get_type_multiplier(attacker, defender)
    base_damage = int(base_damage * element_multiplier)
    
    # Apply ATK buff if present
    atk_buff = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "atk_buff":
                atk_buff += effect.get("value", 0)
    
    if atk_buff > 0:
        base_damage = int(base_damage * (1 + atk_buff / 100))
    
    # Apply damage bonus if present (Luca's passive)
    if hasattr(attacker, 'damage_bonus') and attacker.damage_bonus > 0:
        base_damage = int(base_damage * (1 + attacker.damage_bonus / 100))
        debug_log(f"[PASSIVE DEBUG] Applied damage_bonus: {attacker.damage_bonus}% to {attacker.name}'s attack")
    
    # Apply damage type bonuses
    damage_type_bonus = 0
    
    # Get damage type bonuses from effects
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            effect_type = effect.get('type', '')
            value = effect.get('value', 0)
            if effect_type == 'basic_attack_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'skill_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'ult_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'stellar_ultimate_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'follow_up_dmg_bonus':
                damage_type_bonus += value
            elif effect_type == 'summon_dmg_bonus':
                damage_type_bonus += value
    
    # Add character's base damage bonuses
    damage_type_bonus += getattr(attacker, 'basic_attack_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'skill_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'ult_dmg_bonus', 0)
    damage_type_bonus += getattr(attacker, 'stellar_ult_dmg_bonus', 0)
    
    if damage_type_bonus > 0:
        base_damage = int(base_damage * (1 + damage_type_bonus / 100))
        debug_log(f"[DAMAGE BONUS] Applied damage type bonus: {damage_type_bonus}% to {attacker.name}'s attack")
    
    # Apply defense reduction
    defense_reduction = calculate_defense_reduction(defender)
    debug_log(f"[PASSIVE DEBUG] defense_reduction: {defense_reduction}% for {defender.name}")
    
    # Apply defense ignore if present (Sunday ascension 5)
    defense_ignore = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "defense_ignore":
                defense_ignore += effect.get("value", 0)
    
    # Reduce defense reduction by the ignore amount
    if defense_ignore > 0:
        defense_reduction = max(0, defense_reduction - defense_ignore)
    
    final_damage = int(base_damage * (1 - defense_reduction / 100))
    debug_log(f"[PASSIVE DEBUG] final_damage after defense: {final_damage} (base_damage={base_damage}, defense_reduction={defense_reduction}%)")
    
    # Always apply DR (damage reduction) for all enemies
    dr = get_total_dr(defender)
    # Debug logging for Magma Hurdler
    if hasattr(defender, 'name') and defender.name == 'Magma Hurdler':
        debug_log(f"[DR DEBUG] {defender.name} DR calculation: base_damage={base_damage}, dr={dr}%")
        debug_log(f"[DR DEBUG] {defender.name} effects: {defender.effects}")
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = int(final_damage * (1 - dr / 100))
    
    # Apply caster vulnerability if present
    if hasattr(defender, 'effects') and hasattr(attacker, 'classtype') and attacker.classtype == 'Caster':
        for effect in defender.effects:
            if effect.get("type") == "caster_vulnerability":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                break
    
    # Apply water protection if present
    if hasattr(defender, 'effects'):
        for effect in defender.effects:
            if effect.get("type") == "water_protection":
                protection_value = effect.get("value", 90)
                final_damage = int(final_damage * (1 - protection_value / 100))
                break
    
    # Apply next attack damage boost if present (Sunday ascension 3)
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "next_attack_damage_boost":
                final_damage = int(final_damage * (1 + effect["value"] / 100))
                # Remove the effect after it's used (only for damage-dealing abilities)
                if log_msg:  # Only consume if this is an actual attack (log_msg is present)
                    attacker.effects.remove(effect)
                    log_msg(f"{attacker.name}'s attack was boosted by {effect['value']}%!")
                break
    
    # Ensure minimum damage of 1, unless DR is 100% or more
    if dr >= 100:
        final_damage = 0
    else:
        final_damage = max(1, final_damage)
    
    return final_damage, element_multiplier

def apply_damage_with_shield(target, damage):
    """Apply damage to target, considering shield absorption."""
    if hasattr(target, 'shield') and target.shield > 0:
        if target.shield >= damage:
            # Shield absorbs all damage
            target.shield -= damage
            absorbed = damage
            remaining_damage = 0
        else:
            # Shield is broken, remaining damage goes to HP
            absorbed = target.shield
            remaining_damage = damage - target.shield
            target.shield = 0
        
        if absorbed > 0:
            return absorbed, remaining_damage
        else:
            return 0, remaining_damage
    else:
        return 0, damage

def calculate_damage_with_crit(attacker, defender, base_damage, multiplier, reduction, enemies_list=None):
    is_crit = False
    # Only allow crits for player characters (BattleCharacter), not enemies
    if hasattr(attacker, 'classtype'):
        base_crit_rate = getattr(attacker, 'crit_rate', 10)
        crit_rate_buff = 0
        if hasattr(attacker, 'effects'):
            for effect in attacker.effects:
                if effect.get('type') == 'crit_rate_buff':
                    crit_rate_buff += effect.get('value', 0)
        total_crit_rate = base_crit_rate + crit_rate_buff
        is_crit = random.randint(1, 100) <= total_crit_rate
    final_damage, element_multiplier = calculate_final_damage(attacker, defender, base_damage, is_crit, enemies_list=enemies_list)
    return final_damage, is_crit, element_multiplier

class BattleCharacter:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.classtype = data['classtype']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.atk = data['atk']
        self.defense = data['defense']
        self.skills = data['skills']
        self.passive = data['passive']
        self.energy = 0
        self.sp = 0
        # Crit system is now data-driven
        from battle import get_game_constants
        constants = get_game_constants()
        self.crit_rate = data.get('crit_rate', constants['battle'].get('default_crit_chance', 5))
        self.crit_dmg = data.get('crit_dmg', constants['battle'].get('default_crit_damage', 50))
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_dealt = 0
        self.total_healing_done = 0
        self.total_damage_taken = 0
        self.total_healing_received = 0
        self.total_hp_lost = 0  # New stat: total HP lost
        self.alive = True
        # Artifact-related attributes
        self.equipped_artifact = None
        self.healing_bonus = 0
        self.ult_dmg_bonus = 0
        self.pink_water = False
        self.legend_rebirth = False
        self.legend_rebirth_used = False
        self.revival_used = False  # For Luca's revival mechanic
        self.shield = 0  # Shield HP that absorbs damage
        # Stellar charge system
        self.max_stellar_charge = data.get('max_stellar_charge', 100)
        self.stellar_charge = 0
        # Energy system
        self.max_energy = data.get('max_energy', 100)
        self.energy = 0
        # New stats for energy/stellar charge gain and damage bonuses
        self.energy_gain_bonus = 0
        self.stellar_charge_gain_bonus = 0
        self.basic_attack_dmg_bonus = 0
        self.skill_dmg_bonus = 0
        self.ult_dmg_bonus = 0  # Already exists, but keeping for consistency
        self.stellar_ult_dmg_bonus = 0

class BattleEnemy:
    def __init__(self, data):
        self.name = data['name']
        self.element = data['element']
        self.max_hp = data['max_hp']
        self.hp = data['max_hp']
        self.defense = data['defense']
        self.attack_type = data['attack_type']
        self.effects = []
        self.taunt = False
        self.dr = 0
        self.frozen = False
        self.bubbled = False
        self.total_damage_taken = 0
        self.alive = True
        # Add base debuff resist from enemy data
        self.base_debuff_resist = data.get('debuff_resist', 0)

# Main battle function

# Global farming level variables
# farming_level_globals = {
#     'farming_level': False,
#     'slimes_killed': [0],
#     'slime_generation': [1],
#     'max_slimes': 100,
#     'shards_per_slime': 50,
#     'scaling_factor': 1.05
# }

# def handle_enemy_death(enemy_idx, enemies, log_msg, update_ui, show_battle_stats, level, party, content_frame):
#     """Handle enemy death and spawn new slime if farming level"""
#     if not farming_level_globals['farming_level']:
#         return
#     
#     # Check if this is a Foam Slime
#     if enemies[enemy_idx].name == "Foam Slime":
#         farming_level_globals['slimes_killed'][0] += 1
#         log_msg(f"Slime #{farming_level_globals['slimes_killed'][0]} defeated! ({farming_level_globals['slimes_killed'][0]}/{farming_level_globals['max_slimes']})")
#         
#         # Spawn new slime if we haven't reached the limit
#         if farming_level_globals['slimes_killed'][0] < farming_level_globals['max_slimes']:
#             new_slime = spawn_new_slime()
#             if new_slime:
#                 enemies[enemy_idx] = new_slime
#                 log_msg(f"New Foam Slime (Gen {new_slime.generation}) spawns!")
#                 update_ui()
#         else:
#             # Battle won - all slimes killed
#             log_msg(f"All {farming_level_globals['max_slimes']} slimes defeated! Battle won!")
#             show_battle_stats(party, enemies, content_frame, level, {"slimes_killed": farming_level_globals['slimes_killed'][0], "shards_earned": farming_level_globals['slimes_killed'][0] * farming_level_globals['shards_per_slime']})
# def spawn_new_slime():
#     """Spawn a new Foam Slime with scaled stats"""
#     # Get base Foam Slime stats
#     base_stats = get_enemy_stats("Foam Slime")
#     if not base_stats:
#         return None
#     
#     # Scale stats based on generation
#     scale_multiplier = farming_level_globals['scaling_factor'] ** farming_level_globals['slime_generation'][0]
#     new_stats = base_stats.copy()
#     new_stats['max_hp'] = int(base_stats['max_hp'] * scale_multiplier)
#     new_stats['defense'] = int(base_stats['defense'] * scale_multiplier)
#     
#     # Create the new slime
#     new_slime = BattleEnemy(new_stats)
#     new_slime.generation = farming_level_globals['slime_generation'][0]  # Track generation for display
#     
#     farming_level_globals['slime_generation'][0] += 1
#     return new_slime
def start_battle(party_names, enemy_names, content_frame, level=None, current_party=None, current_enemies=None, current_turn=None, current_phase=None, current_sp=None, current_turn_number=None):
    global stellar_labels
    # Setup battle state
    stellar_labels = []
    party = [BattleCharacter(get_character_with_affection_bonuses(name)) for name in party_names if get_character_with_affection_bonuses(name)]
    if not party:
        from ui import show_party_menu
        show_party_menu(content_frame)
        return
    enemies = [BattleEnemy(get_enemy_stats(name)) for name in enemy_names if get_enemy_stats(name)]
    
    # Track which enemy types have been seen to handle "first instance" logic
    seen_enemy_types = set()
    for enemy in enemies:
        if hasattr(enemy, 'name') and enemy.name in seen_enemy_types:
            # This is not the first instance, set is_first_instance to false
            if hasattr(enemy, 'states'):
                enemy.states['is_first_instance'] = False
        else:
            # This is the first instance
            if hasattr(enemy, 'name'):
                seen_enemy_types.add(enemy.name)
    
    # Load and apply artifacts
    equipped_artifacts = get_equipped_artifacts()
    for char in party:
        if char.name in equipped_artifacts:
            char.equipped_artifact = equipped_artifacts[char.name]
            apply_artifact_effects(char, char.equipped_artifact)
        
        # Apply character ascension effects
        apply_character_ascension(char)
    
    # Process passives at battle start
    for char in party:
        process_passives(char, party, enemies)
    process_ascension_party_effects(party)
    
    # Load SP system constants
    constants = get_game_constants()
    sp_config = constants.get('sp_system', {})
    
    # Use current state if provided, otherwise use defaults
    if current_party is not None and current_enemies is not None:
        # Restore current battle state
        party = current_party
        enemies = current_enemies
        sp = [current_sp] if current_sp is not None else [sp_config.get('starting_sp', 3)]
        turn = [current_turn] if current_turn is not None else [0]
        phase = [current_phase] if current_phase is not None else ["player"]
        turn_number = [current_turn_number] if current_turn_number is not None else [1]
    else:
        # Use default values for new battle
        sp = [sp_config.get('starting_sp', 3)]  # Use list to make it mutable in nested functions
        turn = [0]  # index of current character
        phase = ["player"]  # 'player' or 'enemy'
        turn_number = [1]  # overall turn counter
    
    player_turns_taken = [1]  # count of living player turns taken this round (first player starts)
    log_lines = []
    selected_action = tk.StringVar(value="Basic Attack")
    target_idx = tk.IntVar(value=0)
    target_type = tk.StringVar(value="enemy")
    action_buttons = {}

    # Remember last selected targets
    last_enemy_target_idx = [0]
    last_ally_target_idx = [0]

    # Load enemy behaviors
    with open(os.path.join(DATA_DIR, 'enemy_behavior.json'), 'r', encoding='utf-8') as f:
        behavior_sections = json.load(f)
        behavior_data = {}
        for section in behavior_sections:
            if 'enemies' in section:
                for enemy in section['enemies']:
                    behavior_data[enemy['enemy']] = enemy

    # Track open stats windows to allow closing them
    open_stats_windows_by_name = {}
    
    # Track special boss effects
    bubble_beast_cooldown = [0]  # Use list to make it mutable in nested functions
    # --- Custom enemy state trackers ---
    # For Stone Hurdler: alternates between two attacks
    stone_hurdler_state = {}
    # For Sparkling: no persistent state needed, but will attack twice per turn
    # For Frost Flower Dweller: no persistent state needed
    # Track per-battle usage of Stellar Ultimates
    stellar_used = {c.name: False for c in party}
    # Track character deaths for star calculation
    character_deaths = set()  # Set of character names who died during battle
    character_revives = set()  # Set of character names who were revived
    
    # --- Farming level variables ---
    farming_level = level and level.get('special_type') == 'farming'
    slimes_killed = [0]  # Use list to make it mutable in nested functions
    slime_generation = [1]  # Current generation of slimes (for scaling)
    max_slimes = level.get('max_slimes', 100) if level else 100
    shards_per_slime = level.get('shards_per_slime', 50) if level else 50
    scaling_factor = level.get('scaling_factor', 1.10) if level else 1.10
    debug_log(f"[DEBUG] Farming level init: farming_level={farming_level}, shards_per_slime={shards_per_slime}, max_slimes={max_slimes}")
    
    # Create a simple logger early so log_msg is available
    def simple_log_msg(msg, is_crit=False):
        # Simple logging that can be replaced later
        pass
    
    log_msg = simple_log_msg
    
    # For farming level, set up the initial lineup with generations
    if farming_level:
        # Clear existing enemies and create the new lineup
        enemies.clear()
        # Create lineup: Foam Slime (Gen 0), Gen 1, Gen 2, Gen 3, Gen 4
        for gen in range(5):  # 0, 1, 2, 3, 4
            base_stats = get_enemy_stats("Foam Slime")
            if base_stats:
                # Scale stats based on generation (additive +10% of base stats per generation)
                new_stats = base_stats.copy()
                new_stats['max_hp'] = int(base_stats['max_hp'] + (base_stats['max_hp'] * 0.1 * gen))
                new_stats['defense'] = int(base_stats['defense'] + (base_stats['defense'] * 0.1 * gen))
                
                # Create the slime
                new_slime = BattleEnemy(new_stats)
                new_slime.generation = gen  # Track generation for display
                
                # Apply damage and defense buff effects based on generation
                if gen > 0:  # Gen 0 has no buffs
                    damage_buff_value = gen * 10  # 10% per generation
                    defense_buff_value = gen * 10  # 10% per generation
                    new_slime.effects.append({
                        "type": "atk_buff", 
                        "value": damage_buff_value, 
                        "duration": 999, 
                        "source": "Slime_Generation",
                        "description": f"Damage increased by {damage_buff_value}%"
                    })
                    new_slime.effects.append({
                        "type": "def_buff", 
                        "value": defense_buff_value, 
                        "duration": 999, 
                        "source": "Slime_Generation",
                        "description": f"Defense increased by {defense_buff_value}%"
                    })
                
                enemies.append(new_slime)
        
        # Set the next generation to 5 (since we have gens 0-4)
        slime_generation[0] = 5
    
    # --- Wave system variables ---
    wave_level = level and 'waves' in level
    current_wave = [1]  # Use list to make it mutable in nested functions
    waves = level.get('waves', []) if level else []
    debug_log(f"[DEBUG] Wave level init: wave_level={wave_level}, waves={waves}")
    
    def spawn_new_slime():
        """Spawn a new Foam Slime with scaled stats"""
        # Get base Foam Slime stats
        base_stats = get_enemy_stats("Foam Slime")
        if not base_stats:
            return None
        # Scale stats based on generation (additive +10% of base stats per generation)
        new_stats = base_stats.copy()
        new_stats['max_hp'] = int(base_stats['max_hp'] + (base_stats['max_hp'] * 0.1 * slime_generation[0]))
        new_stats['defense'] = int(base_stats['defense'] + (base_stats['defense'] * 0.1 * slime_generation[0]))
        # Create the new slime
        new_slime = BattleEnemy(new_stats)
        new_slime.generation = slime_generation[0]  # Track generation for display
        
        # Apply damage and defense buff effects based on generation
        if slime_generation[0] > 1:  # First generation has no buffs
            damage_buff_value = (slime_generation[0] - 1) * 10  # 10% per generation
            defense_buff_value = (slime_generation[0] - 1) * 10  # 10% per generation
            new_slime.effects.append({
                "type": "atk_buff", 
                "value": damage_buff_value, 
                "duration": 999, 
                "source": "Slime_Generation",
                "description": f"Damage increased by {damage_buff_value}%"
            })
            new_slime.effects.append({
                "type": "def_buff", 
                "value": defense_buff_value, 
                "duration": 999, 
                "source": "Slime_Generation",
                "description": f"Defense increased by {defense_buff_value}%"
            })
            debug_log(f"[DEBUG] Applied buffs to Gen {slime_generation[0]}: +{damage_buff_value}% ATK, +{defense_buff_value}% DEF")
        
        slime_generation[0] += 1
        return new_slime
    
    def recreate_enemy_ui():
        """Recreate the enemy UI frames for the current enemies"""
        # Clear existing enemy UI
        for widget in enemy_stats_frame.winfo_children():
            widget.destroy()
        
        # Clear enemy_labels list
        enemy_labels.clear()
        
        # Recreate enemy UI for current enemies
        for i, e in enumerate(enemies):
            enemy_char_frame = tk.Frame(enemy_stats_frame, bg=enemy_bg, relief="flat", borderwidth=1)
            enemy_char_frame.pack(fill="x", pady=2)
            
            # Enemy name and HP (clickable) with stats button
            enemy_info_frame = tk.Frame(enemy_info_frame, bg=enemy_bg)
            enemy_info_frame.pack(pady=2)
            
            # Create enemy info with element icon
            enemy_name_frame = tk.Frame(enemy_name_frame, bg=enemy_bg)
            enemy_name_frame.pack(side="left", padx=(0, 5))
            
            # Add element icon
            element_icon = element_icon_manager.create_icon_label(enemy_name_frame, e.element)
            element_icon.pack(side="left", padx=(0, 2))
            
            # Show (untargetable) if burrowed
            show_name = e.name
            if hasattr(e, 'name') and e.name == "Drill Worm":
                if e in drill_worm_state and drill_worm_state[e]["burrowed"]:
                    only_drill_worms = all(en.hp <= 0 or en.name == "Drill Worm" for en in enemies)
                    if not only_drill_worms:
                        show_name += " (burrowed)"
            
            # Show generation number for Foam Slimes in farming level
            if farming_level and e.name == "Foam Slime" and hasattr(e, 'generation'):
                enemy_text = f"{show_name} (Gen {e.generation})\n{e.hp}/{e.max_hp} HP"
            else:
                enemy_text = f"{show_name}\n{e.hp}/{e.max_hp} HP"
            
            element_color = ELEMENT_COLORS.get(e.element, "#e67e22")  # Default to orange if element not found
            enemy_lbl = tk.Label(enemy_lbl, text=enemy_text, font=("Arial", 10, "bold"), 
                                bg=enemy_bg, fg=element_color, justify="center", cursor="hand2",
                                relief="flat", borderwidth=2)
            enemy_lbl.pack(side="left")
            if e.hp > 0:
                enemy_lbl.bind("<Button-1>", lambda e_, idx=i: select_enemy_target(idx))
            else:
                enemy_lbl.config(fg="#aaa", cursor="arrow")
            
            # Stats button
            enemy_stats_btn = tk.Button(enemy_stats_btn, text="!", font=("Arial", 8, "bold"), 
                                       bg="#e74c3c", fg="white", width=2, height=1,
                                       command=lambda idx=i: show_character_stats(enemies[idx], True) if idx < len(enemies) else None)
            enemy_stats_btn.pack(side="right")
            
            # Add hover functionality for enemy targeting
            def on_enemy_hover_enter(event, idx=i):
                nonlocal target_selection_label
                # Check if enemy index is valid
                if idx >= len(enemies):
                    return
                action = selected_action.get()
                if action == "Basic Attack":
                    target_selection_label.config(text=f"Would attack: {enemies[idx].name}")
                elif action == "Nimrod's Skill":
                    main_target = enemies[idx].name
                    adjacent_targets = []
                    if idx > 0 and enemies[idx-1].hp > 0:
                        adjacent_targets.append(enemies[idx-1].name)
                    if idx < len(enemies)-1 and enemies[idx+1].hp > 0:
                        adjacent_targets.append(enemies[idx+1].name)
                    if adjacent_targets:
                        target_selection_label.config(text=f"Would attack: {main_target}\nSplash damage to: {', '.join(adjacent_targets)}")
                    else:
                        target_selection_label.config(text=f"Would attack: {main_target}")
                elif action in ["Ultimate", "Stellar Ultimate", "Noel's Ultimate", "Noel's Stellar Ultimate", "Nimrod's Ultimate", "Nimrod's Stellar Ultimate", "Ike's Ultimate", "Ike's Stellar Ultimate", "Tighnari's Ultimate", "Tighnari's Stellar Ultimate"]:
                    all_enemies = [e.name for e in enemies if e.hp > 0]
                    if len(all_enemies) > 1:
                        target_selection_label.config(text=f"Would attack all: {', '.join(all_enemies)}")
                    elif len(all_enemies) == 1:
                        target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
                elif action == "Ike's Skill":
                    all_enemies = [e.name for e in enemies if e.hp > 0]
                    if len(all_enemies) > 1:
                        target_selection_label.config(text=f"Would attack all: {', '.join(all_enemies)}")
                    elif len(all_enemies) == 1:
                        target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
                elif action == "Tighnari's Skill":
                    all_enemies = [e.name for e in enemies if e.hp > 0]
                    if len(all_enemies) > 1:
                        target_selection_label.config(text=f"Would attack all: {', '.join(all_enemies)}")
                    elif len(all_enemies) == 1:
                        target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
                elif action == "Tighnari's Ultimate":
                    all_enemies = [e.name for e in enemies if e.hp > 0]
                    if len(all_enemies) > 1:
                        target_selection_label.config(text=f"Would attack 3 random enemies")
                    elif len(all_enemies) == 1:
                        target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
                elif action == "Tighnari's Stellar Ultimate":
                    all_enemies = [e.name for e in enemies if e.hp > 0]
                    if len(all_enemies) > 1:
                        target_selection_label.config(text=f"Would attack 3 random enemies")
                    elif len(all_enemies) == 1:
                        target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
                elif action == "Sunday's Skill":
                    target_selection_label.config(text=f"Would buff: {enemies[idx].name}")
                elif action == "Sunday's Ultimate":
                    target_selection_label.config(text=f"Would buff: {enemies[idx].name}")
                elif action == "Sunday's Stellar":
                    target_selection_label.config(text=f"Would buff: {enemies[idx].name}")
                elif action == "Skip's Ultimate":
                    target_selection_label.config(text=f"Would heal all allies")
                elif action == "Skip's Stellar":
                    target_selection_label.config(text=f"Would heal all allies and apply healing bonus")
                elif action == "Noel's Ultimate":
                    target_selection_label.config(text=f"Would shield all allies")
                elif action == "Noel's Stellar":
                    target_selection_label.config(text=f"Would shield all allies")
                elif action == "Nimrod's Ultimate":
                    target_selection_label.config(text=f"Would attack all enemies")
                elif action == "Nimrod's Stellar":
                    target_selection_label.config(text=f"Would attack all enemies")
                elif action == "Ike's Ultimate":
                    target_selection_label.config(text=f"Would attack all enemies")
                elif action == "Ike's Stellar":
                    target_selection_label.config(text=f"Would attack all enemies")
                else:
                    target_selection_label.config(text=f"Would target: {enemies[idx].name}")
            
            def on_enemy_hover_leave(event, idx=i):
                nonlocal target_selection_label
                action = selected_action.get()
                if action == "Basic Attack":
                    target_selection_label.config(text="Click an enemy to attack")
                elif action == "Skip's Skill":
                    target_selection_label.config(text="Click an ally to heal")
                elif action == "Noel's Skill":
                    if party[turn[0]].hp > 0:
                        target_selection_label.config(text=f"Click {party[turn[0]].name} to target self")
                    else:
                        target_selection_label.config(text="Noel is not alive!")
                elif action == "Nimrod's Skill":
                    target_selection_label.config(text="Click enemy: main target + adjacent splash")
                elif action == "Sunday's Ultimate":
                    target_selection_label.config(text="Click an ally to buff")
                elif action == "Sunday's Stellar":
                    target_selection_label.config(text="Click an ally to buff")
                elif action == "Skip's Ultimate":
                    target_selection_label.config(text="Click any ally to heal all allies")
                elif action == "Skip's Stellar":
                    target_selection_label.config(text="Click anywhere to heal all allies and apply healing bonus")
                elif action in ["Ultimate", "Stellar Ultimate"]:
                    target_selection_label.config(text="Click any enemy to attack all")
                elif action == "Ike's Skill":
                    target_selection_label.config(text="Click any enemy to attack all")
                elif action == "Tighnari's Skill":
                    target_selection_label.config(text="Click any enemy to attack all")
                elif action == "Tighnari's Ultimate":
                    target_selection_label.config(text="Click any enemy to attack all")
                elif action == "Tighnari's Stellar Ultimate":
                    target_selection_label.config(text="Click any enemy to attack all")
                elif action:
                    target_selection_label.config(text="Select target")
                else:
                    target_selection_label.config(text="Select an ability first")
            
            enemy_lbl.bind("<Enter>", on_enemy_hover_enter)
            enemy_lbl.bind("<Leave>", on_enemy_hover_leave)
            
            # Add to enemy_labels list for update_ui
            enemy_labels.append(enemy_lbl)
    
    def spawn_next_wave():
        """Spawn the next wave of enemies"""
        if not wave_level or current_wave[0] >= len(waves):
            return False
        
        next_wave_data = waves[current_wave[0]]
        next_wave_enemies = next_wave_data['enemies']
        
        # Create new enemies for the next wave
        new_enemies = [BattleEnemy(get_enemy_stats(name)) for name in next_wave_enemies if get_enemy_stats(name)]
        
        if new_enemies:
            # Replace current enemies with new wave
            enemies.clear()
            enemies.extend(new_enemies)
            current_wave[0] += 1
            
            # Clear enemy AI states for new wave
            enemy_ai_states.clear()
            
            # Initialize AI states for new enemies
            for e in enemies:
                beh = behavior_data.get(e.name, {})
                default_states = beh.get('states', {})
                enemy_ai_states[e] = dict(default_states)
                debug_log(f"[DEBUG] Initialized {e.name} AI states for wave {current_wave[0]}: {enemy_ai_states[e]}")
            
            # Apply synergy passives for new enemies
            process_enemy_synergy_passives(enemies)
            
            # Apply battle start passives for new enemies
            process_enemy_battle_start_passives(enemies, battle_flags, level, [e.name for e in enemies])
            
            # Recreate enemy UI for new enemies
            recreate_enemy_ui()
            
            log_msg(f"Wave {current_wave[0]-1} complete! Wave {current_wave[0]} begins!")
            update_ui()
            return True
        
        return False

    def handle_enemy_death(enemy_idx):
        """Handle enemy death and spawn new slime if farming level, or check for wave completion"""
        dead_enemy = enemies[enemy_idx]
        
        # Handle enemy death effects using data-driven configuration
        behavior_config = get_enemy_behavior_config(dead_enemy.name)
        
        # Handle data-driven enemy death events
        mechanics = get_battle_mechanics()
        battle_events = mechanics.get('battle_events', {})
        enemy_death_events = battle_events.get('enemy_death', [])
        
        for event in enemy_death_events:
            if event.get('enemy') == dead_enemy.name:
                action = event.get('action')
                if action == 'remove_water_protection':
                    for enemy in enemies:
                        if enemy.element == "Water" and enemy.hp > 0 and enemy.name != 'Bubble Beast':
                            # Remove water protection effects
                            if hasattr(enemy, 'effects'):
                                enemy.effects = [eff for eff in enemy.effects if eff.get('type') != 'water_protection']
                    try:
                        log_msg("Bubble Beast's water protection fades!")
                    except NameError:
                        pass  # log_msg not available in this scope
                
                elif action == 'disable_hail':
                    battle_flags['hail_active'] = False
                    try:
                        log_msg("The hail stops as Frost Crawler falls!")
                    except NameError:
                        pass  # log_msg not available in this scope
        
        # Check for wave completion
        if wave_level and all(enemy.hp <= 0 for enemy in enemies):
            if spawn_next_wave():
                return  # Wave spawned, continue battle
            else:
                # All waves complete, battle won
                try:
                    log_msg("All waves defeated! Battle won!")
                except NameError:
                    pass
                try:
                    show_battle_stats(party, enemies, content_frame, level)
                except NameError:
                    pass
                return
        
        if not farming_level:
            return
        # Check if this is a Foam Slime
        if dead_enemy.name == "Foam Slime":
            slimes_killed[0] += 1
            try:
                log_msg(f"Slime #{slimes_killed[0]} defeated! ({slimes_killed[0]}/{max_slimes})")
            except NameError:
                pass  # log_msg not available in this scope
            try:
                debug_log(f"[DEBUG] handle_enemy_death: slimes_killed={slimes_killed[0]}, shards_per_slime={shards_per_slime}")
            except NameError:
                pass  # debug_log not available in this scope
            # Spawn new slime if we haven't reached the limit
            if slimes_killed[0] < max_slimes:
                new_slime = spawn_new_slime()
                if new_slime:
                    enemies[enemy_idx] = new_slime
                    try:
                        log_msg(f"New Foam Slime (Gen {new_slime.generation}) spawns!")
                    except NameError:
                        pass  # log_msg not available in this scope
                    # Only call update_ui if it's available in scope
                    try:
                        update_ui()
                    except NameError:
                        pass  # update_ui not available in this scope
            else:
                # Battle won - all slimes killed
                try:
                    log_msg(f"All {max_slimes} slimes defeated! Battle won!")
                except NameError:
                    pass  # log_msg not available in this scope
                try:
                    show_battle_stats(party, enemies, content_frame, level, {"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime})
                except NameError:
                    pass  # show_battle_stats not available in this scope
    
    # --- Apply Magma Hurdler stone synergy passive at battle start ---
    # (Removed hardcoded logic; now handled by process_enemy_synergy_passives)
    # Debug: Test get_enemy_stats
    magma_data = get_enemy_stats("Magma Hurdler")
    debug_log(f"[BATTLE START DEBUG] Magma Hurdler data: {magma_data}")
    process_enemy_synergy_passives(enemies)
    # Debug: Check if synergy effects were applied
    for enemy in enemies:
        if enemy.name == 'Magma Hurdler':
            debug_log(f"[BATTLE START DEBUG] {enemy.name} effects after synergy processing: {enemy.effects}")
            debug_log(f"[BATTLE START DEBUG] {enemy.name} total DR: {get_total_dr(enemy)}")

    # --- Create battle log early so log_msg is available ---

    # --- Farming level variables ---
    def update_ui():
        global drill_worm_state, stellar_labels
        if not party:
            return
        # Update party/enemy HP, energy, etc.
        for i, c in enumerate(party):
            hp_text = f"{c.name}\n{c.hp}/{c.max_hp} HP"
            element_color = ELEMENT_COLORS.get(c.element, "#2c3e50")  # Default to dark gray if element not found
            hp_labels[i].config(text=hp_text, fg=element_color)
            # Use character-specific max energy if available, otherwise fallback to global constant
            char_data = get_character_stats(c.name)
            if char_data and 'max_energy' in char_data:
                max_energy = char_data['max_energy']
            else:
                constants = get_game_constants()
                max_energy = constants['battle']['max_energy']
            energy_text = f"{c.energy}/{max_energy}"
            # Show energy in yellowish orange, stellar charge in purple
            energy_labels[i].config(text=energy_text, fg="#ffb84d")  # yellowish orange
            # Add or update stellar charge label
            if hasattr(c, 'stellar_charge'):
                stellar_text = f"{c.stellar_charge}/{c.max_stellar_charge}"
                if i < len(stellar_labels):
                    try:
                        stellar_labels[i].config(text=stellar_text, fg="#a259e6")  # purple
                    except tk.TclError:
                        pass  # Label was destroyed, skip
                else:
                    lbl = tk.Label(energy_labels[i].master, text=stellar_text, font=("Arial", 9), bg="#ecf0f1", fg="#a259e6")
                    lbl.pack(pady=1)
                    stellar_labels.append(lbl)
                
        for i, e in enumerate(enemies):
            # Show generation number for Foam Slimes in farming level
            if farming_level and e.name == "Foam Slime" and hasattr(e, 'generation'):
                enemy_text = f"{e.name} (Gen {e.generation})\n{e.hp}/{e.max_hp} HP"
            else:
                enemy_text = f"{e.name}\n{e.hp}/{e.max_hp} HP"
            element_color = ELEMENT_COLORS.get(e.element, "#e67e22")  # Default to orange if element not found
            enemy_labels[i].config(text=enemy_text, fg=element_color)
        sp_label.config(text=f"{sp[0]}/5")
        
        # Update wave display for wave-based levels
        if wave_level and len(waves) > 0:
            wave_text = f"Wave {current_wave[0]}/{len(waves)}"
            wave_label.config(text=wave_text)
        else:
            wave_label.config(text="")
        
        # Update turn counter
        turn_counter_label.config(text=str(turn_number[0]))
        
        # Update kill counter for farming levels
        if farming_level:
            kill_counter_label.config(text=str(slimes_killed[0]))
        # Update target selection label based on selected action
        action = selected_action.get()
        if action == "Basic Attack":
            target_selection_label.config(text="Click an enemy to attack")
        elif action == "Skip's Skill":
            target_selection_label.config(text="Click an ally to heal")
        elif action == "Noel's Skill":
            if party[turn[0]].hp > 0:
                target_selection_label.config(text=f"Click {party[turn[0]].name} to target self")
            else:
                target_selection_label.config(text="Noel is not alive!")
        elif action == "Nimrod's Skill":
            target_selection_label.config(text="Click enemy: main target + adjacent splash")
        elif action == "Sunday's Ultimate":
            target_selection_label.config(text="Click an ally to buff")
        elif action == "Sunday's Stellar":
            target_selection_label.config(text="Click an ally to buff")
        elif action == "Skip's Ultimate":
            target_selection_label.config(text="Click any ally to heal all allies")
        elif action == "Skip's Stellar":
            target_selection_label.config(text="Click anywhere to heal all allies and apply healing bonus")
        elif action in ["Ultimate", "Stellar Ultimate"]:
            target_selection_label.config(text="Click any enemy to attack all")
        elif action == "Ike's Skill":
            target_selection_label.config(text="Click any enemy to attack all")
        elif action == "Tighnari's Skill":
            target_selection_label.config(text="Click any enemy to attack all")
        elif action == "Tighnari's Ultimate":
            target_selection_label.config(text="Click any enemy to attack all")
        elif action == "Tighnari's Stellar Ultimate":
            target_selection_label.config(text="Click any enemy to attack all")
        elif action:
            # If an ability is selected but not one of the above, prompt for target
            target_selection_label.config(text="Select target")
        else:
            # No ability selected at all
            target_selection_label.config(text="Select an ability first")
        
        # Enable/disable action buttons
        if phase[0] == "player":
            c = party[turn[0]]
            action_buttons['Basic'].config(state="normal", fg="black")
            if sp[0] >= 1:
                action_buttons['Skill'].config(state="normal", fg="black")
            else:
                action_buttons['Skill'].config(state="disabled", fg="black")
            # Use data-driven energy cost calculation
            char_data = get_character_stats(c.name)
            if char_data and 'skill_selection' in char_data:
                energy_cost = char_data['skill_selection'].get('ultimate', {}).get('energy_cost', 100)
                stellar_cost = char_data['skill_selection'].get('stellar', {}).get('stellar_cost', 150)
            else:
                energy_cost = 100  # fallback
                stellar_cost = 150  # fallback
            
            # Enable/disable Ultimate button based on energy
            if c.energy >= energy_cost:
                action_buttons['Ult'].config(state="normal", fg="black")
            else:
                action_buttons['Ult'].config(state="disabled", fg="black")
            
            # Enable/disable Stellar button based on stellar charge
            if c.stellar_charge >= stellar_cost:
                action_buttons['Stellar'].config(state="normal", fg="black")
            else:
                action_buttons['Stellar'].config(state="disabled", fg="black")
        else:
            for btn in action_buttons.values():
                btn.config(state="disabled", fg="black")
        # Disable Stellar button if used
        if stellar_used.get(party[turn[0]].name, False):
            action_buttons['Stellar'].config(state="disabled", fg="black")
    def process_effects_for_character(char):
        """Process effects for a specific character at the start of their turn."""
        debug_log(f"[DEBUG] Processing effects for {char.name} at start of turn")
        debug_log(f"[DEBUG] {char.name} has {len(char.effects)} effects: {[e.get('type', 'unknown') for e in char.effects]}")
        for effect in char.effects:
            if 'duration' in effect:
                debug_log(f"[DEBUG] {char.name} effect {effect['type']}: duration {effect['duration']}")
        
        # Check if character just finished thawing and can act normally
        thaw_effect = next((eff for eff in char.effects if eff["type"] == "thaw"), None)
        if not thaw_effect:
            # Character doesn't have thaw effect, check if they just finished thawing
            # Check if they have the "just_finished_thawing" flag
            if hasattr(char, 'just_finished_thawing') and char.just_finished_thawing:
                log_msg(f"{char.name} has finished thawing and can act normally!")
                char.just_finished_thawing = False  # Clear the flag
        else:
            # Character still has thaw effect, they cannot act
            pass
            
        process_passives(char, party, enemies)
        process_ascension_party_effects(party)
        # Process data-driven HP threshold passives for enemies
        if hasattr(char, 'is_enemy') and char.is_enemy:
            process_enemy_hp_threshold_passives(char)
        # Process shield effects
        for effect in char.effects[:]:
            if effect["type"] == "shield":
                if isinstance(effect["duration"], int):
                    effect["duration"] -= 1
                    if effect["duration"] <= 0:
                        char.effects.remove(effect)
        # Process freeze effects immediately (they should expire at turn start)
        for effect in char.effects[:]:
            if effect["type"] == "freeze" and "duration" in effect and isinstance(effect["duration"], int):
                effect["duration"] -= 1
                if effect["duration"] <= 0:
                    char.effects.remove(effect)
                    log_msg(f"{char.name} is no longer frozen!")
                    # Add thaw effect - character needs 1 turn to recover
                    char.effects.append({"type": "thaw", "duration": 1, "source": "freeze_recovery"})
                    debug_log(f"[DEBUG] Added thaw effect to {char.name} with duration 1")
                    log_msg(f"{char.name} is thawing and cannot act this turn!")
        

        # Process Noel's buffs at the start of his turn (except shields which are handled normally)
        if char.name == "Noel":
            for effect in char.effects[:]:
                if effect.get("noel_buff") and "duration" in effect and isinstance(effect["duration"], int) and effect["type"] != "shield":
                    effect["duration"] -= 1
                    if effect["duration"] <= 0:
                        char.effects.remove(effect)
                        if effect["type"] == "def_buff":
                            log_msg(f"{char.name}'s defense buff has expired!")
                        elif effect["type"] == "debuff_resist":
                            log_msg(f"{char.name}'s debuff resist has expired!")
                        elif effect["type"] == "taunt":
                            char.taunt = False
                            char.dr = 0
                            log_msg(f"{char.name}'s taunt has expired!")

    def process_hail_effect(char):
        """Process hail effect for a character after their turn starts."""
        if hasattr(char, 'element') and battle_flags.get('hail_active', False):  # This is a party member
            if char.element == "Ice":
                heal_amount = int(char.max_hp * 0.1)
                char.hp += heal_amount
                if char.hp > char.max_hp: char.hp = char.max_hp
                log_msg(f"{char.name} is healed by hail for {heal_amount} HP!")
            else:
                hail_dmg = 250
                dr = calculate_defense_reduction(char)
                final_hail = int(hail_dmg * (1 - dr / 100))
                old_hp = char.hp
                char.hp -= final_hail
                if char.hp < 0: char.hp = 0
                
                # Remove bubble effect when character's HP decreases
                remove_bubble_effects_on_damage(char, old_hp, log_msg)
                
                hp_lost = old_hp - char.hp
                if hasattr(char, 'total_hp_lost'):
                    char.total_hp_lost += hp_lost
                log_msg(f"{char.name} takes {final_hail} damage from hail after defense!")

    def process_burn_effect(char):
        """Process burn effect for a character at the start of their turn."""
        for effect in char.effects[:]:
            if effect["type"] == "burn":
                burn_damage = effect.get("value", 150)
                dr = calculate_defense_reduction(char)
                final_burn = int(burn_damage * (1 - dr / 100))
                old_hp = char.hp
                char.hp -= final_burn
                if char.hp < 0: char.hp = 0
                
                # Remove bubble effect when character's HP decreases
                remove_bubble_effects_on_damage(char, old_hp, log_msg)
                
                hp_lost = old_hp - char.hp
                if hasattr(char, 'total_hp_lost'):
                    char.total_hp_lost += hp_lost
                log_msg(f"{char.name} takes {final_burn} damage from burn after defense!")

    
    def process_effects_end_of_turn(char):
        """Process effects for a specific character at the end of their turn."""
        # Decrease duration of all effects by 1
        for effect in char.effects[:]:
            # Only decrement and remove effects that have a duration and are not Drill Worm's burrow DR buff
            if effect.get("type") == "dr_buff" and effect.get("source") == "Drill_Worm_Burrow":
                continue  # Do not decrement or remove; handled on emergence
            # Special handling for Noel's buffs - they don't decrement at end of turn
            if effect.get("noel_buff"):
                continue  # Noel's buffs are handled at the start of his next turn
            if "duration" in effect and isinstance(effect["duration"], int):
                old_duration = effect["duration"]
                effect["duration"] -= 1
                debug_log(f"[DEBUG] {char.name} effect {effect['type']}: duration {old_duration} -> {effect['duration']}")
                if effect["type"] == "thaw":
                    debug_log(f"[DEBUG] {char.name} thaw effect duration: {old_duration} -> {effect['duration']}")
                if effect["duration"] <= 0:
                    char.effects.remove(effect)
                    if effect["type"] == "def_debuff":
                        log_msg(f"{char.name}'s defense debuff has expired!")
                    elif effect["type"] == "taunt":
                        char.taunt = False
                        char.dr = 0
                        log_msg(f"{char.name}'s taunt has expired!")
                    elif effect["type"] == "def_buff":
                        log_msg(f"{char.name}'s defense buff has expired!")
                    elif effect["type"] == "crit_dmg_buff":
                        log_msg(f"{char.name}'s crit damage buff has expired!")
                    elif effect["type"] == "healing_bonus":
                        log_msg(f"{char.name}'s healing bonus has expired!")
                    elif effect["type"] == "atk_buff":
                        log_msg(f"{char.name}'s attack buff has expired!")
                    elif effect["type"] == "bubble":
                        log_msg(f"{char.name} is no longer bubbled!")
                    elif effect["type"] == "burn":
                        log_msg(f"{char.name}'s burn has expired!")
                    elif effect["type"] == "thaw":
                        debug_log(f"[DEBUG] Removed thaw effect from {char.name}")
                        # Set flag to show message at start of next turn
                        char.just_finished_thawing = True
                    elif effect["type"] == "shield":
                        log_msg(f"{char.name}'s shield has expired!")

    def next_turn():
        # Check for farming level enemy deaths that might have been missed
        if farming_level:
            for i, enemy in enumerate(enemies):
                if enemy.hp == 0 and enemy.name == "Foam Slime":
                    handle_enemy_death(i)
        
        # Check for any enemy deaths (not just farming level)
        for i, enemy in enumerate(enemies):
            if enemy.hp == 0 and enemy.name == "Bubble Beast":
                handle_enemy_death(i)
            elif enemy.hp == 0 and enemy.name == "Frost Crawler":
                handle_enemy_death(i)
        
        # Check win/lose
        if all(c.hp <= 0 for c in party):
            log_msg("Defeat! All party members have fallen.")
            # Award shards for farming level even on defeat
            if farming_level:
                debug_log(f"[DEBUG] Defeat: slimes_killed={slimes_killed[0]}, shards_per_slime={shards_per_slime}")
                battle_data = {"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime}
                show_battle_stats(party, enemies, content_frame, level, battle_data)
            else:
                def return_to_level_area():
                    if level is None:
                        __import__('ui').show_level_selector(content_frame)
                    else:
                        level_id = level.get('id')
                        if level_id is None:
                            __import__('ui').show_level_selector(content_frame)
                        elif 1 <= level_id <= 20:
                            __import__('ui').show_critter_pass_levels(content_frame)
                        else:
                            __import__('ui').show_level_selector(content_frame)
                content_frame.after(2000, return_to_level_area)
            return
        
        # Check victory condition
        if all(e.hp <= 0 for e in enemies):
            # Check for wave completion first
            if wave_level and current_wave[0] < len(waves):
                if spawn_next_wave():
                    return  # Wave spawned, continue battle
            # No more waves or not a wave level - battle won
            log_msg("Victory! All enemies have been defeated!")
            # Create battle data for star calculation
            battle_data = {
                'character_deaths': character_deaths,
                'character_revives': character_revives
            }
            # Add farming level data if applicable
            if farming_level:
                debug_log(f"[DEBUG] Victory: slimes_killed={slimes_killed[0]}, shards_per_slime={shards_per_slime}")
                battle_data.update({"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime})
            show_battle_stats(party, enemies, content_frame, level, battle_data)
            return
        if phase[0] == "player":
            living_players = [c for c in party if c.hp > 0]
            if len(living_players) == 1:
                turn[0] = party.index(living_players[0])
                player_turns_taken[0] += 1
                if player_turns_taken[0] > 1:
                    # Single player has acted, switch to enemy phase
                    phase[0] = "enemy"
                    player_turns_taken[0] = 1  # reset for next round
                    update_ui()
                # If there are no living enemies, immediately switch back to player phase
                    if all(e.hp <= 0 for e in enemies):
                        phase[0] = "player"
                        # Find next living player
                        for i, c in enumerate(party):
                            if c.hp > 0:
                                turn[0] = i
                                break
                        player_turns_taken[0] = 1
                        update_ui()
                        # Process effects at the start of the current player's turn
                        current_player = party[turn[0]]
                        skip = process_effects_for_character(current_player)
                        frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                        thaw_effect = next((eff for eff in current_player.effects if eff["type"] == "thaw"), None)
                        if frozen_effect or thaw_effect or skip == 'skip_turn':
                            if frozen_effect:
                                log_msg(f"{current_player.name} cannot act this turn!")
                            elif thaw_effect:
                                # Don't show message again - it was already shown when thaw effect was applied
                                debug_log(f"[DEBUG] {current_player.name} has thaw effect with duration {thaw_effect.get('duration', 'unknown')}, skipping turn")
                            else:
                                log_msg(f"{current_player.name} cannot act this turn!")
                            # Process effects at end of turn even when skipping
                            process_effects_end_of_turn(current_player)
                            next_turn()
                            return
                        return
                    next_turn()
                    return
                current_player = party[turn[0]]
                skip = process_effects_for_character(current_player)
                frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                thaw_effect = next((eff for eff in current_player.effects if eff["type"] == "thaw"), None)
                if frozen_effect or thaw_effect or skip == 'skip_turn':
                    if frozen_effect:
                        log_msg(f"{current_player.name} cannot act this turn!")
                    elif thaw_effect:
                        # Don't show message - thaw effect was already applied
                        pass
                    else:
                        log_msg(f"{current_player.name} cannot act this turn!")
                    # Process effects at end of turn even when skipping
                    process_effects_end_of_turn(current_player)
                    next_turn()
                    return
                update_ui()
                return
            # Multi-member party logic (unchanged)
            for _ in range(len(party)):
                turn[0] = (turn[0] + 1) % len(party)
                if party[turn[0]].hp > 0:
                    break
            living_players_count = len(living_players)
            player_turns_taken[0] += 1
            if player_turns_taken[0] > living_players_count:
                # All living players have acted, switch to enemy phase
                phase[0] = "enemy"
                player_turns_taken[0] = 1  # reset for next round
                turn_number[0] += 1  # Increment turn counter
                update_ui()
                # If there are no living enemies, immediately switch back to player phase
                if all(e.hp <= 0 for e in enemies):
                    phase[0] = "player"
                    turn_number[0] += 1  # Increment turn counter
                    # Find next living player
                    for i, c in enumerate(party):
                        if c.hp > 0:
                            turn[0] = i
                            break
                    player_turns_taken[0] = 1
                    update_ui()
                    # Process effects at the start of the current player's turn
                    current_player = party[turn[0]]
                    skip = process_effects_for_character(current_player)
                    frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                    thaw_effect = next((eff for eff in current_player.effects if eff["type"] == "thaw"), None)
                    bubble_effect = next((eff for eff in current_player.effects if eff["type"] == "bubble"), None)
                    if frozen_effect or thaw_effect or bubble_effect or skip == 'skip_turn':
                        if frozen_effect:
                            log_msg(f"{current_player.name} cannot act this turn!")
                        elif thaw_effect:
                            # Don't show message - thaw effect was already applied
                            pass
                        elif bubble_effect:
                            log_msg(f"{current_player.name} is bubbled and cannot act this turn!")
                        else:
                            log_msg(f"{current_player.name} cannot act this turn!")
                        # Process effects at end of turn even when skipping
                        process_effects_end_of_turn(current_player)
                        next_turn()
                        return
                    return
                next_turn()
                return
            # Process effects at the start of the current player's turn
            current_player = party[turn[0]]
            skip = process_effects_for_character(current_player)
            frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
            thaw_effect = next((eff for eff in current_player.effects if eff["type"] == "thaw"), None)
            bubble_effect = next((eff for eff in current_player.effects if eff["type"] == "bubble"), None)
            if frozen_effect or thaw_effect or bubble_effect or skip == 'skip_turn':
                if frozen_effect:
                    log_msg(f"{current_player.name} cannot act this turn!")
                elif thaw_effect:
                    # Don't show message again - it was already shown when thaw effect was applied
                    pass
                elif bubble_effect:
                    log_msg(f"{current_player.name} is bubbled and cannot act this turn!")
                else:
                    log_msg(f"{current_player.name} cannot act this turn!")
                # Process effects at end of turn even when skipping
                process_effects_end_of_turn(current_player)
                next_turn()
                return
            update_ui()
            # Log the current player's name in their element color
            element_tag = f'element_{current_player.element.lower()}'
            logger.log_colored_msg(f"{current_player.name}'s turn", element_tag)
            debug_log(f"[DEBUG] {current_player.name}'s turn - effects: {[e.get('type', 'unknown') for e in current_player.effects]}")
            # Check if character just finished thawing and can act normally
            thaw_effect = next((eff for eff in current_player.effects if eff["type"] == "thaw"), None)
            if not thaw_effect:
                # Character can act normally, check if they just finished thawing
                # This would be indicated by the character being able to act normally after having been thawed
                debug_log(f"[DEBUG] {current_player.name} has no thaw effect, can act normally")
            else:
                debug_log(f"[DEBUG] {current_player.name} still has thaw effect with duration {thaw_effect.get('duration', 'unknown')}")
            # Process hail effect after turn starts
            process_hail_effect(current_player)
            # Process burn effect after turn starts
            process_burn_effect(current_player)
        else:

            # --- Update synergy effects for all enemies at the start of every enemy phase ---
            process_enemy_synergy_passives(enemies)
            # Debug: Check if synergy effects were maintained
            for enemy in enemies:
                if enemy.name == 'Magma Hurdler':
                    debug_log(f"[ENEMY PHASE DEBUG] {enemy.name} effects after synergy processing: {enemy.effects}")
                    debug_log(f"[ENEMY PHASE DEBUG] {enemy.name} total DR: {get_total_dr(enemy)}")
            # Log enemy turn in red
            logger.log_colored_msg("ENEMY TURN", 'red')
            # Enemy phase: each living enemy acts in sequence
            living_enemies = [e for e in enemies if e.hp > 0]
            def enemy_turn(idx=0):
                # Recalculate living enemies in case some died during the turn
                current_living_enemies = [e for e in enemies if e.hp > 0]
                debug_log(f"[DEBUG] enemy_turn called with idx={idx}, living_enemies count={len(current_living_enemies)}")
                debug_log(f"[DEBUG] Current living enemies: {[e.name for e in current_living_enemies]}")
                debug_log(f"[DEBUG] Current phase: {phase[0]}, player_turns_taken: {player_turns_taken[0]}")
                if idx >= len(current_living_enemies):
                    debug_log(f"[DEBUG] All enemies have acted, switching to player phase")
                    # All enemies have acted, switch back to player phase
                    phase[0] = "player"
                    turn_number[0] += 1  # Increment turn counter
                    # Find next living player
                    for i, c in enumerate(party):
                        if c.hp > 0:
                            turn[0] = i
                            break
                    player_turns_taken[0] = 1
                    update_ui()
                    # Process effects at the start of the current player's turn
                    current_player = party[turn[0]]
                    skip = process_effects_for_character(current_player)
                    frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                    thaw_effect = next((eff for eff in current_player.effects if eff["type"] == "thaw"), None)
                    bubble_effect = next((eff for eff in current_player.effects if eff["type"] == "bubble"), None)
                    if frozen_effect or thaw_effect or bubble_effect or skip == 'skip_turn':
                        if frozen_effect:
                            log_msg(f"{current_player.name} cannot act this turn!")
                        elif thaw_effect:
                            # Don't show message - thaw effect was already applied
                            pass
                        elif bubble_effect:
                            log_msg(f"{current_player.name} is bubbled and cannot act this turn!")
                        else:
                            log_msg(f"{current_player.name} cannot act this turn!")
                        # Process effects at end of turn even when skipping
                        process_effects_end_of_turn(current_player)
                        next_turn()
                        return
                    # Log the current player's name in their element color
                    element_tag = f'element_{current_player.element.lower()}'
                    logger.log_colored_msg(f"{current_player.name}'s turn", element_tag)
                    # Process hail effect after turn starts
                    process_hail_effect(current_player)
                    # Process burn effect after turn starts
                    process_burn_effect(current_player)
                    return
                enemy = current_living_enemies[idx]
                debug_log(f"[DEBUG] Processing enemy {idx}: {enemy.name} (HP: {enemy.hp})")
                beh = behavior_data.get(enemy.name, {})
                state = enemy_ai_states.get(enemy, {})
                def delayed_next():
                    debug_log(f"[DEBUG] delayed_next called for {enemy.name}")
                    # Process enemy effects at the end of the turn
                    process_effects_end_of_turn(enemy)
                    # Check for immediate defeat after enemy action
                    if all(char.hp <= 0 for char in party):
                        debug_log(f"[DEBUG] All party members defeated, ending battle")
                        log_msg("Defeat! All party members have fallen.")
                        # Award shards for farming level even on defeat
                        if farming_level:
                            battle_data = {"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime}
                            show_battle_stats(party, enemies, content_frame, level, battle_data)
                        else:
                            from ui import show_level_selector
                            content_frame.after(2000, lambda: show_level_selector(content_frame))
                        return
                    
                    # Check for wave completion after enemy death
                    if all(e.hp <= 0 for e in enemies):
                        if wave_level and current_wave[0] < len(waves):
                            if spawn_next_wave():
                                # Wave spawned, continue with next enemy turn
                                content_frame.after(300, lambda: enemy_turn(idx+1))
                                return
                    
                    debug_log(f"[DEBUG] Moving to next enemy turn: {idx+1}")
                    debug_log(f"[DEBUG] Current living enemies after {enemy.name}'s turn: {[e.name for e in [e for e in enemies if e.hp > 0]]}")
                    if enemy.name == "Bubble Beast":
                        debug_log(f"[DEBUG] Moving to next enemy after Bubble Beast - next idx: {idx+1}")
                    content_frame.after(300, lambda: enemy_turn(idx+1))
                debug_log(f"[DEBUG] About to call run_enemy_ai for {enemy.name}")
                debug_log(f"[DEBUG] Enemy AI state: {state}")
                debug_log(f"[DEBUG] Enemy behavior: {beh}")
                if enemy.name == "Bubble Beast":
                    debug_log(f"[DEBUG] Bubble Beast bubble_cooldown: {state.get('bubble_cooldown', 'NOT SET')}")
                    debug_log(f"[DEBUG] Bubble Beast HP: {enemy.hp}/{enemy.max_hp}")
                    debug_log(f"[DEBUG] Bubble Beast in enemies list: {enemy in enemies}")
                    debug_log(f"[DEBUG] Living enemies: {[e.name for e in enemies if e.hp > 0]}")
                run_enemy_ai(enemy, beh, state, party, enemies, log_msg, update_ui, content_frame, idx, next_enemy_turn=delayed_next, character_deaths=character_deaths, character_revives=character_revives, show_battle_stats=show_battle_stats, level=level)
                debug_log(f"[DEBUG] run_enemy_ai completed for {enemy.name}")
                if enemy.name == "Bubble Beast":
                    debug_log(f"[DEBUG] After Bubble Beast turn - bubble_cooldown: {enemy_ai_states.get(enemy, {}).get('bubble_cooldown', 'NOT SET')}")
                    debug_log(f"[DEBUG] After Bubble Beast turn - living enemies: {[e.name for e in enemies if e.hp > 0]}")
            enemy_turn(0)
            return
    def do_action(action):
        global drill_worm_state
        c = party[turn[0]]
        # Load game constants for data-driven values
        constants = get_game_constants()
        # Reset selected action after execution (before next_turn to prevent double actions)
        selected_action.set("")
        debug_log(f"do_action called with: {action}")
        # Parse the action to determine the type
        if action.endswith("'s Basic Attack"):
            action_type = "Basic"
        elif action.endswith("'s Skill"):
            action_type = "Skill"
        elif action.endswith("'s Ultimate"):
            action_type = "Ult"
        elif action.endswith("'s Stellar Ultimate"):
            action_type = "Stellar"
        elif action == "Basic Attack":
            action = f"{c.name}'s Basic Attack"
            action_type = "Basic"
        elif action == "Skill":
            action = f"{c.name}'s Skill"
            action_type = "Skill"
        elif action == "Ultimate":
            action = f"{c.name}'s Ultimate"
            action_type = "Ult"
        elif action == "Stellar Ultimate":
            action = f"{c.name}'s Stellar Ultimate"
            action_type = "Stellar"
        else:
            log_msg(f"Unknown action: {action}")
            return
        debug_log(f"Parsed action type: {action_type}, full action: {action}")
        if action_type == "Basic":
            if target_type.get() != "enemy":
                log_msg("Basic Attack can only target enemies!")
                return
            valid_enemies = [i for i, e in enumerate(enemies) if e.hp > 0]
            if not valid_enemies:
                log_msg("No valid enemy targets!")
                return
            idx = target_idx.get()
            if 0 <= idx < len(enemies) and enemies[idx].hp > 0:
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives)
                if not skill_success:
                    return
                # Check for farming level enemy death
                if farming_level and enemies[idx].hp == 0 and enemies[idx].name == "Foam Slime":
                    handle_enemy_death(idx)
                # Gain energy and SP from basic attack
                gain_energy_and_stellar(c, constants['battle'].get('basic_attack_energy_gain', 20))
                gain_stellar_charge(c, constants['battle'].get('basic_attack_stellar_gain', 0))
                sp[0] += sp_config.get('basic_attack_sp_gain', 1)
                if sp[0] > sp_config.get('max_sp', 5): sp[0] = sp_config.get('max_sp', 5)
                # Process effects at the end of the turn
                process_effects_end_of_turn(c)
                update_ui()
                next_turn()
                return
            else:
                log_msg("No valid enemy target!")
                return
        elif action_type == "Skill":
            skill_sp_cost = sp_config.get('skill_sp_cost', 1)
            if sp[0] < skill_sp_cost:
                log_msg(f"Not enough SP! Need {skill_sp_cost} SP to use skills.")
                return
            sp[0] -= skill_sp_cost
            gain_energy_and_stellar(c, constants['battle'].get('skill_energy_gain', 40))
            gain_stellar_charge(c, constants['battle'].get('skill_stellar_gain', 0))
            # Targeting logic for skills
            if target_type.get() == "self":
                # Self-targeting: use the current character's index
                idx = turn[0]
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
            elif target_type.get() == "ally":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
            elif target_type.get() == "enemy":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
                # Check for farming level enemy death
                if farming_level and enemies[idx].hp == 0 and enemies[idx].name == "Foam Slime":
                    handle_enemy_death(idx)
            else:
                skill_success = run_skill(action, c, party, enemies, -1, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
                # Check for farming level enemy death (for AOE skills)
                if farming_level:
                    for i, enemy in enumerate(enemies):
                        if enemy.hp == 0 and enemy.name == "Foam Slime":
                            handle_enemy_death(i)
            # Process effects at the end of the turn
            process_effects_end_of_turn(c)
            update_ui()
            next_turn()
            return
        elif action_type == "Ult":
            # Use data-driven energy cost calculation
            char_data = get_character_stats(c.name)
            if char_data and 'skill_selection' in char_data:
                energy_cost = char_data['skill_selection'].get('ultimate', {}).get('energy_cost', 100)
            else:
                energy_cost = 100  # fallback
            debug_log(f"[DEBUG] {c.name} Ultimate energy check: need {energy_cost}, have {c.energy}")
            if c.energy < energy_cost:
                log_msg(f"{c.name} doesn't have enough energy! Need {energy_cost}, have {c.energy}.")
                return
            c.energy -= energy_cost
            debug_log(f"[DEBUG] {c.name} Ultimate energy consumed: {energy_cost}, remaining: {c.energy}")
            # Targeting logic for ultimates
            if target_type.get() == "self":
                # Self-targeting: use the current character's index
                idx = turn[0]
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
            elif target_type.get() == "ally":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
            elif target_type.get() == "enemy":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
                # Check for farming level enemy death
                if farming_level and enemies[idx].hp == 0 and enemies[idx].name == "Foam Slime":
                    handle_enemy_death(idx)
            else:
                skill_success = run_skill(action, c, party, enemies, -1, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
            # Gain energy/stellar from ultimate
            gain_energy_and_stellar(c, constants['battle'].get('ultimate_energy_gain', 0))
            gain_stellar_charge(c, constants['battle'].get('ultimate_stellar_gain', 0))
            # Check for farming level enemy death (for AOE ultimates)
            if farming_level:
                for i, enemy in enumerate(enemies):
                    if enemy.hp == 0 and enemy.name == "Foam Slime":
                        handle_enemy_death(i)
            # Process effects at the end of the turn
            process_effects_end_of_turn(c)
            update_ui()
            next_turn()
            return
        elif action_type == "Stellar":
            # Use data-driven stellar charge cost calculation
            char_data = get_character_stats(c.name)
            if char_data and 'skill_selection' in char_data:
                stellar_cost = char_data['skill_selection'].get('stellar', {}).get('stellar_cost', 150)
            else:
                # Fallback: get from skills.json
                with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
                    skills_data = json.load(f)
                skill_data = next((s for s in skills_data if s['name'] == action), None)
                if not skill_data or 'cost' not in skill_data or 'stellar_charge' not in skill_data['cost']:
                    log_msg(f"{action} does not have a valid stellar charge cost!")
                    return
                stellar_cost = skill_data['cost']['stellar_charge']
            if c.stellar_charge < stellar_cost:
                log_msg(f"{c.name} doesn't have enough Stellar Charge! Need {stellar_cost}, have {c.stellar_charge}.")
                return
            
            # Get the corresponding ultimate's energy cost
            ultimate_skill_name = action.replace("Stellar Ultimate", "Ultimate")
            with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
                skills_data = json.load(f)
            ultimate_skill_data = next((s for s in skills_data if s['name'] == ultimate_skill_name), None)
            energy_cost = 0
            if ultimate_skill_data and 'cost' in ultimate_skill_data and 'energy' in ultimate_skill_data['cost']:
                energy_cost = ultimate_skill_data['cost']['energy']
            
            # Check if character has enough energy
            if c.energy < energy_cost:
                log_msg(f"{c.name} doesn't have enough Energy! Need {energy_cost}, have {c.energy}.")
                return
            
            # Consume both stellar charge and energy
            c.stellar_charge -= stellar_cost
            c.energy -= energy_cost
            # Targeting logic for stellar ultimates
            if target_type.get() == "self":
                # Self-targeting: use the current character's index
                idx = turn[0]
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
            elif target_type.get() == "ally":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
                # Special: Sunday's Stellar Ultimate restores 20 stellar charge to the target
                if c.name == "Sunday" and skill_success and 0 <= idx < len(party):
                    target = party[idx]
                    gain_stellar_charge(target, 20)
                    log_msg(f"{target.name} gains 20 Stellar Charge from Sunday's Stellar Ultimate!")
            elif target_type.get() == "enemy":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
                # Check for farming level enemy death
                if farming_level and enemies[idx].hp == 0 and enemies[idx].name == "Foam Slime":
                    handle_enemy_death(idx)
            else:
                skill_success = run_skill(action, c, party, enemies, -1, log_msg, character_deaths, character_revives, handle_enemy_death)
                if not skill_success:
                    return
                # Check for farming level enemy death (for AOE stellar ultimates)
                if farming_level:
                    for i, enemy in enumerate(enemies):
                        if enemy.hp == 0 and enemy.name == "Foam Slime":
                            handle_enemy_death(i)
            # Gain energy/stellar from stellar ultimate
            gain_energy_and_stellar(c, constants['battle'].get('stellar_ultimate_energy_gain', 0))
            gain_stellar_charge(c, constants['battle'].get('stellar_ultimate_stellar_gain', 0))
            # Process effects at the end of the turn
            process_effects_end_of_turn(c)
            update_ui()
            next_turn()
            return
        # Check for defeat immediately after action
        if all(c.hp <= 0 for c in party):
            log_msg("Defeat! All party members have fallen.")
            def return_to_level_area():
                if level is None:
                    __import__('ui').show_level_selector(content_frame)
                else:
                    level_id = level.get('id')
                    if level_id is None:
                        __import__('ui').show_level_selector(content_frame)
                    elif 1 <= level_id <= 20:
                        __import__('ui').show_critter_pass_levels(content_frame)
                    else:
                        __import__('ui').show_level_selector(content_frame)
            content_frame.after(2000, return_to_level_area)
            return
        
        # Let next_turn() handle all turn transitions
        next_turn()

    # --- UI Setup ---
    for widget in content_frame.winfo_children():
        widget.destroy()
    
    # Main battle frame with better styling
    battle_frame = tk.Frame(content_frame, bg="#f0f0f0")
    battle_frame.pack(fill="both", expand=True, padx=10, pady=10)
    

    
    # Battle header
    header_frame = tk.Frame(battle_frame, bg="#2c3e50", relief="raised", borderwidth=2)
    header_frame.pack(fill="x", pady=(0, 10))
    tk.Label(header_frame, text="BATTLE", font=("Arial", 16, "bold"), 
             fg="white", bg="#2c3e50").pack(pady=8)
    
    # Check for dark mode
    dark_mode = get_dark_mode_setting()
    
    # Main content area with left-right layout
    main_content = tk.Frame(battle_frame, bg="#f0f0f0" if not dark_mode else "black")
    main_content.pack(fill="both", expand=True)
    
    # Left side - Party section (black background)
    party_bg = "black"  # Black background
    left_frame = tk.Frame(main_content, bg=party_bg, relief="groove", borderwidth=2)
    left_frame.pack(side="left", fill="y", padx=(0, 5))
    
    tk.Label(left_frame, text="PARTY", font=("Arial", 12, "bold"), 
             bg=party_bg, fg="white").pack(pady=5)
    
    # Party stats with better spacing for up to 5 characters
    party_stats_frame = tk.Frame(left_frame, bg=party_bg)
    party_stats_frame.pack(fill="x", padx=10, pady=5)
    
    # Only create stellar_labels once
    if 'stellar_labels' not in globals():
        stellar_labels = []
    else:
        # Clear any extra labels if party size shrinks
        while len(stellar_labels) > len(party):
            lbl = stellar_labels.pop()
            lbl.destroy()
    
    hp_labels = []
    energy_labels = []
    
    def select_ally_target(idx):
        if not party:
            return
        action = selected_action.get()
        if not action or action not in ["Basic Attack", "Skip's Skill", "Noel's Skill", "Nimrod's Skill", "Ike's Skill", "Tighnari's Skill", "Sunday's Skill", "Luca's Skill", "Yakumo's Skill", "Skill", "Sunday's Ultimate", "Skip's Ultimate", "Noel's Ultimate", "Nimrod's Ultimate", "Ike's Ultimate", "Tighnari's Ultimate", "Luca's Ultimate", "Yakumo's Ultimate", "Ultimate", "Sunday's Stellar Ultimate", "Skip's Stellar Ultimate", "Noel's Stellar Ultimate", "Nimrod's Stellar Ultimate", "Ike's Stellar Ultimate", "Tighnari's Stellar Ultimate", "Luca's Stellar Ultimate", "Yakumo's Stellar Ultimate", "Stellar", f"{party[turn[0]].name}'s Stellar Ultimate"]:
            return  # Only allow if a valid action is selected
        if (target_type.get() == "ally" or target_type.get() == "self") and party[idx].hp > 0:
            target_idx.set(idx)
            last_ally_target_idx[0] = idx
            # Now execute the action
            do_action(selected_action.get())
    
    for i, c in enumerate(party):
        char_frame = tk.Frame(party_stats_frame, bg=party_bg, relief="flat", borderwidth=1)
        char_frame.pack(fill="x", pady=2)
        
        # Character name and HP (clickable) with stats button
        char_info_frame = tk.Frame(char_frame, bg=party_bg)
        char_info_frame.pack(pady=2)
        
        # Create character info with element icon
        char_name_frame = tk.Frame(char_info_frame, bg=party_bg)
        char_name_frame.pack(side="left", padx=(0, 5))
        
        # Add element icon
        element_icon = element_icon_manager.create_icon_label(char_name_frame, c.element)
        element_icon.pack(side="left", padx=(0, 2))
        
        # Character name and HP
        hp_text = f"{c.name}\n{c.hp}/{c.max_hp} HP"
        element_color = ELEMENT_COLORS.get(c.element, "#2c3e50")  # Default to dark gray if element not found
        hp_lbl = tk.Label(char_name_frame, text=hp_text, font=("Arial", 10, "bold"), 
                         bg=party_bg, fg=element_color, justify="center", cursor="hand2",
                         relief="flat", borderwidth=2)
        hp_lbl.pack(side="left")
        hp_lbl.bind("<Button-1>", lambda e, idx=i: select_ally_target(idx))
        
        # Stats button
        stats_btn = tk.Button(char_info_frame, text="!", font=("Arial", 8, "bold"), 
                             bg="#e74c3c", fg="white", width=2, height=1,
                             command=lambda char=c: show_character_stats(char, False))
        stats_btn.pack(side="right")
        
        # Add hover functionality for ally targeting
        def on_ally_hover_enter(event, idx=i):
            nonlocal target_selection_label
            action = selected_action.get()
            if action == "Skip's Skill":
                target_selection_label.config(text=f"Would heal: {party[idx].name}")
            elif action == "Skip's Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies")
            elif action == "Skip's Stellar Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies and apply healing bonus")
            elif action == "Sunday's Ultimate":
                target_selection_label.config(text=f"Would buff: {party[idx].name}")
            elif action == "Sunday's Stellar Ultimate":
                target_selection_label.config(text=f"Would buff: {party[idx].name}")
            elif action == "Yakumo's Skill":
                target_selection_label.config(text="Click anywhere to heal all allies")
            elif action == "Yakumo's Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies")
            elif action == "Yakumo's Stellar Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies and buff ATK")
            elif action == "Noel's Skill":
                if idx == turn[0]:
                    target_selection_label.config(text=f"Would target: {party[turn[0]].name} (self)")
                else:
                    target_selection_label.config(text="No effect")
            elif action == "Sunday's Skill":
                target_selection_label.config(text=f"Would buff: {party[idx].name}")
            elif action == "Sunday's Ultimate":
                target_selection_label.config(text=f"Would buff: {party[idx].name}")
            elif action == "Noel's Ultimate":
                target_selection_label.config(text="Click anywhere to attack all enemies and shield party")
            elif action == "Noel's Stellar Ultimate":
                target_selection_label.config(text="Click anywhere to attack all enemies, shield party, and buff defense")
            else:
                target_selection_label.config(text="Select an ability first")
        
        def on_ally_hover_leave(event, idx=i):
            nonlocal target_selection_label
            # Restore default targeting info
            action = selected_action.get()
            if action == "Skip's Skill":
                target_selection_label.config(text="Click an ally to heal")
            elif action == "Skip's Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies")
            elif action == "Skip's Stellar Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies and apply healing bonus")
            elif action == "Sunday's Ultimate":
                target_selection_label.config(text="Click an ally to buff")
            elif action == "Sunday's Stellar Ultimate":
                target_selection_label.config(text="Click an ally to buff")
            elif action == "Yakumo's Skill":
                target_selection_label.config(text="Click anywhere to heal all allies")
            elif action == "Yakumo's Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies")
            elif action == "Yakumo's Stellar Ultimate":
                target_selection_label.config(text="Click anywhere to heal all allies and buff ATK")
            elif action == "Noel's Skill":
                if party[turn[0]].hp > 0:
                    target_selection_label.config(text=f"Click {party[turn[0]].name} to target self")
                else:
                    target_selection_label.config(text="Noel is not alive!")
            elif action == "Sunday's Skill":
                target_selection_label.config(text=f"Would buff: {party[turn[0]].name}")
            elif action == "Sunday's Ultimate":
                target_selection_label.config(text=f"Would buff: {party[turn[0]].name}")
            elif action == "Noel's Ultimate":
                target_selection_label.config(text="Click any enemy to attack all enemies and shield party")
            elif action == "Noel's Stellar Ultimate":
                target_selection_label.config(text="Click any enemy to attack all enemies, shield party, and buff defense")
            else:
                target_selection_label.config(text="Select an ability first")
        
        hp_lbl.bind("<Button-1>", lambda e, idx=i: select_ally_target(idx))
        hp_lbl.bind("<Enter>", on_ally_hover_enter)
        hp_lbl.bind("<Leave>", on_ally_hover_leave)
        hp_labels.append(hp_lbl)
        
        # Energy and Stellar charge display side by side
        # Show current resource vs cost for ultimate/stellar ultimate
        char_data = get_character_stats(c.name)
        if char_data and 'skill_selection' in char_data:
            energy_cost = char_data['skill_selection'].get('ultimate', {}).get('energy_cost', 100)
            stellar_cost = char_data['skill_selection'].get('stellar', {}).get('stellar_cost', 150)
        else:
            energy_cost = 100  # fallback
            stellar_cost = 150  # fallback
        energy_text = f"{c.energy}/{energy_cost}"
        stellar_text = f"{c.stellar_charge}/{stellar_cost}"
        
        # Create a frame to hold both displays side by side
        resource_frame = tk.Frame(char_frame, bg=party_bg)
        resource_frame.pack(pady=1)
        
        energy_lbl = tk.Label(resource_frame, text=energy_text, font=("Arial", 9), 
                             bg=party_bg, fg="#27ae60")
        energy_lbl.pack(side="left", padx=(0, 10))
        energy_labels.append(energy_lbl)
        
        stellar_lbl = tk.Label(resource_frame, text=stellar_text, font=("Arial", 9), 
                              bg=party_bg, fg="#a259e6")  # purple
        stellar_lbl.pack(side="left")
        stellar_labels.append(stellar_lbl)
    
    # Right side - Enemies section (keep white background in dark mode for better readability)
    enemy_bg = "black"  # Black background
    right_frame = tk.Frame(main_content, bg=enemy_bg, relief="groove", borderwidth=2)
    right_frame.pack(side="right", fill="y", padx=(5, 0))
    
    tk.Label(right_frame, text="ENEMIES", font=("Arial", 12, "bold"), 
             bg=enemy_bg, fg="white").pack(pady=5)
    # Enemy stats with better spacing for up to 5 enemies
    enemy_stats_frame = tk.Frame(right_frame, bg=enemy_bg)
    enemy_stats_frame.pack(fill="x", padx=10, pady=5)
    
    enemy_labels = []
    
    def select_enemy_target(idx):
        if not party:
            return
        # Check if enemy index is valid
        if idx >= len(enemies):
            return
        global drill_worm_state
        action = selected_action.get()
        if not action or action not in ["Basic Attack", "Skip's Skill", "Noel's Skill", "Nimrod's Skill", "Ike's Skill", "Tighnari's Skill", "Sunday's Skill", "Luca's Skill", "Yakumo's Skill", "Skill", "Sunday's Ultimate", "Skip's Ultimate", "Noel's Ultimate", "Nimrod's Ultimate", "Ike's Ultimate", "Tighnari's Ultimate", "Luca's Ultimate", "Yakumo's Ultimate", "Ultimate", "Sunday's Stellar Ultimate", "Skip's Stellar Ultimate", "Noel's Stellar Ultimate", "Nimrod's Stellar Ultimate", "Ike's Stellar Ultimate", "Tighnari's Stellar Ultimate", "Luca's Stellar Ultimate", "Yakumo's Stellar Ultimate", "Stellar", f"{party[turn[0]].name}'s Stellar Ultimate"]:
            return  # Only allow if a valid action is selected
        e = enemies[idx]
        if not (e.hp > 0):
            return
        # Drill Worm is always targetable, even when burrowed
        if target_type.get() == "enemy" and e.hp > 0:
            target_idx.set(idx)
            last_enemy_target_idx[0] = idx
            # Now execute the action
            do_action(selected_action.get())
    
    for i, e in enumerate(enemies):
        enemy_char_frame = tk.Frame(enemy_stats_frame, bg=enemy_bg, relief="flat", borderwidth=1)
        enemy_char_frame.pack(fill="x", pady=2)
        
        # Enemy name and HP (clickable) with stats button
        enemy_info_frame = tk.Frame(enemy_char_frame, bg=enemy_bg)
        enemy_info_frame.pack(pady=2)
        
        # Create enemy info with element icon
        enemy_name_frame = tk.Frame(enemy_info_frame, bg=enemy_bg)
        enemy_name_frame.pack(side="left", padx=(0, 5))
        
        # Add element icon
        element_icon = element_icon_manager.create_icon_label(enemy_name_frame, e.element)
        element_icon.pack(side="left", padx=(0, 2))
        
        # Show (untargetable) if burrowed
        show_name = e.name
        if hasattr(e, 'name') and e.name == "Drill Worm":
            if e in drill_worm_state and drill_worm_state[e]["burrowed"]:
                only_drill_worms = all(en.hp <= 0 or en.name == "Drill Worm" for en in enemies)
                if not only_drill_worms:
                    show_name += " (burrowed)"
        enemy_text = f"{show_name}\n{e.hp}/{e.max_hp} HP"
        element_color = ELEMENT_COLORS.get(e.element, "#e67e22")  # Default to orange if element not found
        enemy_lbl = tk.Label(enemy_name_frame, text=enemy_text, font=("Arial", 10, "bold"), 
                            bg=enemy_bg, fg=element_color, justify="center", cursor="hand2",
                            relief="flat", borderwidth=2)
        enemy_lbl.pack(side="left")
        if e.hp > 0:
            enemy_lbl.bind("<Button-1>", lambda e_, idx=i: select_enemy_target(idx))
        else:
            enemy_lbl.config(fg="#aaa", cursor="arrow")
        
        # Stats button
        enemy_stats_btn = tk.Button(enemy_info_frame, text="!", font=("Arial", 8, "bold"), 
                                   bg="#e74c3c", fg="white", width=2, height=1,
                                   command=lambda idx=i: show_character_stats(enemies[idx], True) if idx < len(enemies) else None)
        enemy_stats_btn.pack(side="right")
        
        # Add hover functionality for enemy targeting
        def on_enemy_hover_enter(event, idx=i):
            nonlocal target_selection_label
            # Check if enemy index is valid
            if idx >= len(enemies):
                return
            action = selected_action.get()
            if action == "Basic Attack":
                target_selection_label.config(text=f"Would attack: {enemies[idx].name}")
            elif action == "Nimrod's Skill":
                main_target = enemies[idx].name
                adjacent_targets = []
                if idx > 0 and enemies[idx-1].hp > 0:
                    adjacent_targets.append(enemies[idx-1].name)
                if idx < len(enemies)-1 and enemies[idx+1].hp > 0:
                    adjacent_targets.append(enemies[idx+1].name)
                if adjacent_targets:
                    target_selection_label.config(text=f"Would attack: {main_target}\nSplash damage to: {', '.join(adjacent_targets)}")
                else:
                    target_selection_label.config(text=f"Would attack: {main_target}")
            elif action in ["Ultimate", "Stellar Ultimate", "Noel's Ultimate", "Noel's Stellar Ultimate", "Nimrod's Ultimate", "Nimrod's Stellar Ultimate", "Ike's Ultimate", "Ike's Stellar Ultimate", "Tighnari's Ultimate", "Tighnari's Stellar Ultimate"]:
                all_enemies = [e.name for e in enemies if e.hp > 0]
                if len(all_enemies) > 1:
                    target_selection_label.config(text=f"Would attack all: {', '.join(all_enemies)}")
                elif len(all_enemies) == 1:
                    target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
            elif action == "Ike's Skill":
                all_enemies = [e.name for e in enemies if e.hp > 0]
                if len(all_enemies) > 1:
                    target_selection_label.config(text=f"Would attack all: {', '.join(all_enemies)}")
                elif len(all_enemies) == 1:
                    target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
            elif action == "Tighnari's Skill":
                all_enemies = [e.name for e in enemies if e.hp > 0]
                if len(all_enemies) > 1:
                    target_selection_label.config(text=f"Would attack all: {', '.join(all_enemies)}")
                elif len(all_enemies) == 1:
                    target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
            elif action == "Tighnari's Ultimate":
                all_enemies = [e.name for e in enemies if e.hp > 0]
                if len(all_enemies) > 1:
                    target_selection_label.config(text=f"Would attack 3 random enemies")
                elif len(all_enemies) == 1:
                    target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
            elif action == "Tighnari's Stellar Ultimate":
                all_enemies = [e.name for e in enemies if e.hp > 0]
                if len(all_enemies) > 1:
                    target_selection_label.config(text=f"Would attack 3 random enemies")
                elif len(all_enemies) == 1:
                    target_selection_label.config(text=f"Would attack: {all_enemies[0]}")
            elif action == "Luca's Skill":
                target_selection_label.config(text=f"Would attack: {enemies[idx].name} (with self-damage)")
            elif action == "Luca's Ultimate":
                main_target = enemies[idx].name
                adjacent_targets = []
                if idx > 0 and enemies[idx-1].hp > 0:
                    adjacent_targets.append(enemies[idx-1].name)
                if idx < len(enemies)-1 and enemies[idx+1].hp > 0:
                    adjacent_targets.append(enemies[idx+1].name)
                if adjacent_targets:
                    target_selection_label.config(text=f"Would attack: {main_target}\nSplash damage to: {', '.join(adjacent_targets)}")
                else:
                    target_selection_label.config(text=f"Would attack: {main_target}")
            elif action == "Luca's Stellar Ultimate":
                main_target = enemies[idx].name
                adjacent_targets = []
                if idx > 0 and enemies[idx-1].hp > 0:
                    adjacent_targets.append(enemies[idx-1].name)
                if idx < len(enemies)-1 and enemies[idx+1].hp > 0:
                    adjacent_targets.append(enemies[idx+1].name)
                if adjacent_targets:
                    target_selection_label.config(text=f"Would attack: {main_target}\nSplash damage to: {', '.join(adjacent_targets)}\nHeal self")
                else:
                    target_selection_label.config(text=f"Would attack: {main_target}\nHeal self")
            else:
                target_selection_label.config(text="No effect")
        
        def on_enemy_hover_leave(event, idx=i):
            nonlocal target_selection_label
            # Restore default targeting info
            action = selected_action.get()
            if action == "Basic Attack":
                target_selection_label.config(text="Click an enemy to attack")
            elif action == "Nimrod's Skill":
                target_selection_label.config(text="Click enemy: main target + adjacent splash")
            elif action in ["Ultimate", "Stellar Ultimate", "Noel's Ultimate", "Noel's Stellar Ultimate", "Nimrod's Ultimate", "Nimrod's Stellar Ultimate", "Ike's Ultimate", "Ike's Stellar Ultimate", "Tighnari's Ultimate", "Tighnari's Stellar Ultimate"]:
                target_selection_label.config(text="Click any enemy to attack all")
            elif action == "Ike's Skill":
                target_selection_label.config(text="Click any enemy to attack all")
            elif action == "Tighnari's Skill":
                target_selection_label.config(text="Click any enemy to attack all")
            elif action == "Tighnari's Ultimate":
                target_selection_label.config(text="Click any enemy to attack all")
            elif action == "Tighnari's Stellar Ultimate":
                target_selection_label.config(text="Click any enemy to attack all")
            elif action == "Luca's Skill":
                target_selection_label.config(text="Click enemy to attack (with self-damage)")
            elif action == "Luca's Ultimate":
                target_selection_label.config(text="Click enemy: main target + adjacent splash")
            elif action == "Luca's Stellar Ultimate":
                target_selection_label.config(text="Click enemy: main target + adjacent splash + heal self")
            elif action == "Yakumo's Basic Attack":
                target_selection_label.config(text="Click an enemy to attack")
            else:
                target_selection_label.config(text="Select an ability first")
        
        enemy_lbl.bind("<Button-1>", lambda e_, idx=i: select_enemy_target(idx))
        enemy_lbl.bind("<Enter>", on_enemy_hover_enter)
        enemy_lbl.bind("<Leave>", on_enemy_hover_leave)
        enemy_labels.append(enemy_lbl)
    
    # Add turn counter at the bottom of enemy side
    turn_counter_frame = tk.Frame(right_frame, bg=enemy_bg, relief="groove", borderwidth=2)
    turn_counter_frame.pack(fill="x", padx=10, pady=5)
    
    turn_counter_title = tk.Label(turn_counter_frame, text="TURN", font=("Arial", 12, "bold"), 
                                 bg=enemy_bg, fg="#e67e22")
    turn_counter_title.pack(pady=2)
    
    turn_counter_label = tk.Label(turn_counter_frame, text="1", font=("Arial", 14, "bold"), 
                                 bg=enemy_bg, fg="#e67e22")
    turn_counter_label.pack(pady=5)
    # Add kill counter for farming levels (Slime Apocalypse)
    if farming_level:
        kill_counter_frame = tk.Frame(right_frame, bg=enemy_bg, relief="groove", borderwidth=2)
        kill_counter_frame.pack(fill="x", padx=10, pady=5)
        
        kill_counter_title = tk.Label(kill_counter_frame, text="KILLS", font=("Arial", 12, "bold"), 
                                     bg=enemy_bg, fg="#e74c3c")
        kill_counter_title.pack(pady=2)
        
        kill_counter_label = tk.Label(kill_counter_frame, text="0", font=("Arial", 14, "bold"), 
                                     bg=enemy_bg, fg="#e74c3c")
        kill_counter_label.pack(pady=5)
    
    # Center - Battle log and controls
    center_frame = tk.Frame(main_content, bg="#f0f0f0")
    center_frame.pack(side="left", fill="both", expand=True, padx=5)

    # SP display on party side
    sp_frame = tk.Frame(left_frame, bg=party_bg, relief="groove", borderwidth=2)
    sp_frame.pack(fill="x", padx=10, pady=5)
    sp_title = tk.Label(sp_frame, text="SP", font=("Arial", 12, "bold"), 
             bg=party_bg, fg="#2c3e50")
    sp_title.pack(pady=2)
    
    sp_label = tk.Label(sp_frame, text=f"{sp[0]}/5", font=("Arial", 14, "bold"), 
                        bg=party_bg, fg="#27ae60")
    sp_label.pack(pady=5)
    
    # Wave display for wave-based levels
    wave_label = tk.Label(sp_frame, text="", font=("Arial", 12, "bold"), 
                          bg=party_bg, fg="#8e44ad")
    wave_label.pack(pady=2)

    # Action selection with better styling
    action_frame = tk.Frame(center_frame, bg="#34495e", relief="raised", borderwidth=2)
    action_frame.pack(fill="x", pady=5)
    tk.Label(action_frame, text="ACTIONS", font=("Arial", 12, "bold"), 
             fg="white", bg="#34495e").pack(pady=2)
    
    action_buttons_frame = tk.Frame(action_frame, bg="#34495e")
    action_buttons_frame.pack(fill="x", padx=10, pady=5)

    # Target selection frame (above the battle log)
    target_frame = tk.Frame(center_frame, bg="#34495e", relief="raised", borderwidth=2)
    target_frame.pack(fill="x", pady=5)
    tk.Label(target_frame, text="TARGET SELECTION", font=("Arial", 12, "bold"), 
             fg="white", bg="#34495e").pack(pady=2)

    # Target selection label (must be defined before any function that uses it)
    target_selection_label = tk.Label(target_frame, text="Select an ability first", 
                                     bg="#34495e", fg="white", font=("Arial", 10, "bold"))
    target_selection_label.pack(pady=5)

    # Initialize the battle logger (create log widget first)
    log_frame = tk.Frame(center_frame, bg="#f0f0f0" if not dark_mode else "black")
    log_scrollbar = tk.Scrollbar(log_frame, orient="vertical")
    log_scrollbar.pack(side="right", fill="y")
    if dark_mode:
        log_scrollbar.configure(bg="#333", troughcolor="black", highlightthickness=0)
    else:
        log_scrollbar.configure(highlightthickness=0)
    log = tk.Text(
        log_frame, height=18, width=60, state="disabled", 
        bg="#f8f8f8" if not dark_mode else "black", 
        fg="#222" if not dark_mode else "white",
        font=("Consolas", 10), wrap="word", yscrollcommand=log_scrollbar.set
    )
    log.pack(side="left", fill="both", expand=True)
    log_scrollbar.config(command=log.yview)
    

    
    # Add mouse wheel scrolling to battle log
    def _on_log_mousewheel(event):
        log.yview_scroll(int(-1*(event.delta/120)), "units")
    log.bind("<MouseWheel>", _on_log_mousewheel)

    # Pack the log frame into the main UI
    log_frame.pack(fill="both", expand=True, padx=5, pady=5)

    # Initialize the battle logger
    logger = BattleLogger(log, debug_mode_getter=lambda: DEBUG_MODE[0])
    log_msg = logger.log_msg  # Replace the simple logger with the real one

    # --- Apply data-driven battle mechanics at battle start ---
    battle_flags = {}
    apply_battle_flag_triggers(battle_flags, 'battle_start', enemies, log_msg)
    process_enemy_battle_start_passives(enemies, battle_flags, level, enemy_names)

    def select_action(action):
        if not party:
            return
        c = party[turn[0]]
        
        # Get character data for skill selection
        char_data = get_character_stats(c.name)
        if not char_data or 'skill_selection' not in char_data:
            log_msg(f"No skill selection data found for {c.name}")
            return
            
        skill_data = char_data['skill_selection']
        
        if action == "Basic":
            selected_action.set("Basic Attack")
            target_type.set("enemy")
            valid_enemies = [i for i, e in enumerate(enemies) if e.hp > 0]
            if valid_enemies:
                idx = last_enemy_target_idx[0] if last_enemy_target_idx[0] in valid_enemies else valid_enemies[0]
                target_idx.set(idx)
            target_selection_label.config(text="Click an enemy to attack")
        elif action == "Skill":
            skill_sp_cost = sp_config.get('skill_sp_cost', 1)
            if sp[0] < skill_sp_cost:
                log_msg(f"Not enough SP! Need {skill_sp_cost} SP to use skills.")
                return
                
            skill_info = skill_data.get('skill', {})
            skill_name = skill_info.get('name', 'Skill')
            target_type_val = skill_info.get('target_type', 'enemy')
            
            selected_action.set(skill_name)
            target_type.set(target_type_val)
            
            if target_type_val == "self":
                # Self-targeting: automatically target the current character
                target_idx.set(turn[0])
                target_selection_label.config(text=f"Click {c.name} to target self")
            elif target_type_val == "ally":
                valid_allies = [i for i, c in enumerate(party) if c.hp > 0]
                if valid_allies:
                    idx = last_ally_target_idx[0] if last_ally_target_idx[0] in valid_allies else valid_allies[0]
                    target_idx.set(idx)
                target_selection_label.config(text="Click an ally to target")
            else:
                valid_enemies = [i for i, e in enumerate(enemies) if e.hp > 0]
                if valid_enemies:
                    idx = last_enemy_target_idx[0] if last_enemy_target_idx[0] in valid_enemies else valid_enemies[0]
                    target_idx.set(idx)
                target_selection_label.config(text="Click an enemy to target")
        elif action == "Ult":
            ult_info = skill_data.get('ultimate', {})
            skill_name = ult_info.get('name', 'Ultimate')
            target_type_val = ult_info.get('target_type', 'enemy')
            energy_cost = ult_info.get('energy_cost', 100)
            
            if c.energy < energy_cost:
                log_msg(f"{c.name} doesn't have enough energy! Need {energy_cost}, have {c.energy}.")
                return
                
            selected_action.set(skill_name)
            target_type.set(target_type_val)
            
            if target_type_val == "self":
                # Self-targeting: automatically target the current character
                target_idx.set(turn[0])
                target_selection_label.config(text=f"Click {c.name} to target self")
            elif target_type_val == "ally":
                valid_allies = [i for i, c in enumerate(party) if c.hp > 0]
                if valid_allies:
                    idx = last_ally_target_idx[0] if last_ally_target_idx[0] in valid_allies else valid_allies[0]
                    target_idx.set(idx)
                target_selection_label.config(text="Click an ally to target")
            else:
                valid_enemies = [i for i, e in enumerate(enemies) if e.hp > 0]
                if valid_enemies:
                    idx = last_enemy_target_idx[0] if last_enemy_target_idx[0] in valid_enemies else valid_enemies[0]
                    target_idx.set(idx)
                target_selection_label.config(text="Click any enemy to attack all")
        elif action == "Stellar":
            stellar_info = skill_data.get('stellar', {})
            skill_name = stellar_info.get('name', 'Stellar Ultimate')
            target_type_val = stellar_info.get('target_type', 'enemy')
            stellar_cost = stellar_info.get('stellar_cost', 150)
            
            if c.stellar_charge < stellar_cost:
                log_msg(f"{c.name} doesn't have enough stellar charge! Need {stellar_cost}, have {c.stellar_charge}.")
                return
                
            selected_action.set(skill_name)
            target_type.set(target_type_val)
            
            if target_type_val == "self":
                # Self-targeting: automatically target the current character
                target_idx.set(turn[0])
                target_selection_label.config(text=f"Click {c.name} to target self")
            elif target_type_val == "ally":
                valid_allies = [i for i, c in enumerate(party) if c.hp > 0]
                if valid_allies:
                    idx = last_ally_target_idx[0] if last_ally_target_idx[0] in valid_allies else valid_allies[0]
                    target_idx.set(idx)
                target_selection_label.config(text="Click an ally to target")
            else:
                valid_enemies = [i for i, e in enumerate(enemies) if e.hp > 0]
                if valid_enemies:
                    idx = last_enemy_target_idx[0] if last_enemy_target_idx[0] in valid_enemies else valid_enemies[0]
                    target_idx.set(idx)
                target_selection_label.config(text="Click any enemy to attack all")

    # Create action buttons (without cost display)
    action_buttons['Basic'] = tk.Button(action_buttons_frame, text="Basic Attack", width=12, 
                                       command=lambda: select_action("Basic"), 
                                       bg="white", fg="black", font=("Arial", 10, "bold"))
    action_buttons['Basic'].pack(side="left", padx=3)
    
    action_buttons['Skill'] = tk.Button(action_buttons_frame, text="Skill", width=12, 
                                       command=lambda: select_action("Skill"), 
                                       bg="#3498db", fg="black", font=("Arial", 10, "bold"))
    action_buttons['Skill'].pack(side="left", padx=3)
    
    action_buttons['Ult'] = tk.Button(action_buttons_frame, text="Ultimate", width=12, 
                                     command=lambda: select_action("Ult"), 
                                     bg="#f39c12", fg="black", font=("Arial", 10, "bold"))
    action_buttons['Ult'].pack(side="left", padx=3)
    
    action_buttons['Stellar'] = tk.Button(action_buttons_frame, text="Stellar Ult", width=12, 
                                         command=lambda: select_action("Stellar"), 
                                         bg="#9b59b6", fg="white", font=("Arial", 10, "bold"))
    action_buttons['Stellar'].pack(side="left", padx=3)
    
    # Add End Battle button for dummy fights
    def end_dummy_battle():
        log_msg("Battle ended by player!")
        # Create battle data for star calculation
        battle_data = {
            'character_deaths': character_deaths,
            'character_revives': character_revives
        }
        show_battle_stats(party, enemies, content_frame, level, battle_data)
    
    # Check if any enemies are dummies or if this is a farming level
    has_dummies = any('Dummy' in e.name for e in enemies)
    if has_dummies or farming_level:
        end_battle_btn = tk.Button(action_buttons_frame, text="End Battle", width=12,
                                  command=end_dummy_battle,
                                  bg="#e74c3c", fg="white", font=("Arial", 10, "bold"))
        end_battle_btn.pack(side="left", padx=3)
    

    
    # Target selection with better styling
    target_frame = tk.Frame(center_frame, bg="#95a5a6", relief="raised", borderwidth=2)
    target_frame.pack(fill="x", pady=5)
    tk.Label(target_frame, text="TARGET", font=("Arial", 12, "bold"), 
             fg="white", bg="#95a5a6").pack(pady=2)
    
    target_controls_frame = tk.Frame(target_frame, bg="#95a5a6")
    target_controls_frame.pack(fill="x", padx=10, pady=5)
    
    # Target selection label
    target_selection_label = tk.Label(target_controls_frame, text="Select an ability first", 
                                     bg="#95a5a6", fg="white", font=("Arial", 10, "bold"))
    target_selection_label.pack(side="left", padx=10)
    
    # Debug toggle switch
    debug_frame = tk.Frame(target_controls_frame, bg="#95a5a6")
    debug_frame.pack(side="right", padx=10)
    
    debug_var = tk.BooleanVar(value=DEBUG_MODE[0])
    
    def toggle_debug_ui():
        DEBUG_MODE[0] = debug_var.get()
        status = "enabled" if DEBUG_MODE[0] else "disabled"
        log_msg(f"Debug mode {status}!")
    
    debug_checkbox = tk.Checkbutton(debug_frame, text="Debug", variable=debug_var, 
                                   command=toggle_debug_ui, bg="#95a5a6", fg="white",
                                   selectcolor="#34495e", font=("Arial", 9, "bold"))
    debug_checkbox.pack(side="left", padx=2)
    # Pack the log frame after the target frame (so actions and targeting are above the log)
    log_frame.pack(fill="both", expand=True, padx=5, pady=5)
    
    # Function to show detailed stats for a character
    def show_character_stats(char, is_enemy=False):
        # Close any existing stats windows first
        for window_name, window in list(open_stats_windows_by_name.items()):
            try:
                window.destroy()
            except:
                pass  # Window was already destroyed
        open_stats_windows_by_name.clear()
        
        # Check for dark mode
        dark_mode = get_dark_mode_setting()
        bg_color = "black" if dark_mode else "#f0f0f0"
        fg_color = "white" if dark_mode else "black"
        frame_bg = "#2c2c2c" if dark_mode else "white"
        text_color = "#cccccc" if dark_mode else "#666"
        
        # Create a new window for detailed stats
        stats_window = tk.Toplevel()
        stats_window.title(f"{char.name} - Battle Info")
        # Make it larger
        stats_window.geometry("800x700")
        stats_window.configure(bg=bg_color)
        
        # Center the window on screen
        stats_window.update_idletasks()
        width = stats_window.winfo_width()
        height = stats_window.winfo_height()
        x = (stats_window.winfo_screenwidth() // 2) - (width // 2)
        y = (stats_window.winfo_screenheight() // 2) - (height // 2)
        stats_window.geometry(f"{width}x{height}+{x}+{y}")
        open_stats_windows_by_name[char.name] = stats_window
        
        # Create scrollable frame
        main_frame = tk.Frame(stats_window, bg=bg_color)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        canvas = tk.Canvas(main_frame, bg=bg_color)
        scrollbar = tk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        if dark_mode:
            scrollbar.configure(bg='#333', troughcolor='black', highlightthickness=0)
        else:
            scrollbar.configure(highlightthickness=0)
        scrollable_frame = tk.Frame(canvas, bg=bg_color)
        
        scrollable_frame.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Add mouse wheel scrolling
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind("<MouseWheel>", _on_mousewheel)
        
        # Navigation section for switching between characters/enemies
        nav_frame = tk.Frame(scrollable_frame, bg=bg_color)
        nav_frame.pack(fill="x", padx=10, pady=5)
        
        # Character/Enemy switching buttons
        tk.Label(nav_frame, text="Battle Info Navigation:", font=("Arial", 12, "bold"), bg=bg_color, fg=fg_color).pack(anchor="w")
        
        # Create buttons for all characters and enemies
        button_frame = tk.Frame(nav_frame, bg=bg_color)
        button_frame.pack(fill="x", pady=5)
        
        # Add character buttons
        for i, party_char in enumerate(party):
            if party_char.hp > 0:
                btn_color = "#4CAF50" if party_char.name == char.name else "#2196F3"
            else:
                btn_color = "#f44336" if party_char.name == char.name else "#9E9E9E"
            tk.Button(button_frame, text=f"{party_char.name}", 
                     command=lambda c=party_char: switch_to_character(c, False),
                     bg=btn_color, fg="white", font=("Arial", 10)).pack(side="left", padx=2)
        
        # Add enemy buttons
        for i, enemy in enumerate(enemies):
            if enemy.hp > 0:
                btn_color = "#FF9800" if enemy.name == char.name else "#FF5722"
            else:
                btn_color = "#f44336" if enemy.name == char.name else "#9E9E9E"
            tk.Button(button_frame, text=f"{enemy.name}", 
                     command=lambda e=enemy: switch_to_character(e, True),
                     bg=btn_color, fg="white", font=("Arial", 10)).pack(side="left", padx=2)
        
        # Function to switch to a different character/enemy
        def switch_to_character(target_char, target_is_enemy):
            # Close current window and open new one
            try:
                stats_window.destroy()
            except:
                pass  # Window was already destroyed
            # Open new window
            show_character_stats(target_char, target_is_enemy)
        
        # Character name and status
        status_color = "green" if char.hp > 0 else "red"
        status_text = "Alive" if char.hp > 0 else "Defeated"
        display_name = get_character_display_name(char.name)
        tk.Label(scrollable_frame, text=f"{display_name} - {status_text}", 
                font=("Arial", 20, "bold"), fg=status_color, bg=bg_color).pack(pady=10)
        
        # Artifact section (for characters only)
        if not is_enemy and hasattr(char, 'equipped_artifact') and char.equipped_artifact:
            artifact_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
            artifact_frame.pack(fill="x", padx=5, pady=5)
            
            tk.Label(artifact_frame, text="EQUIPPED ARTIFACT", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
            
            # Get artifact description
            artifacts = get_artifacts()
            artifact_desc = "Unknown artifact"
            for art in artifacts:
                if art['name'] == char.equipped_artifact:
                    artifact_desc = art.get('description', 'No description available')
                    break
            
            tk.Label(artifact_frame, text=f"• {char.equipped_artifact}", 
                    font=("Arial", 14, "bold"), fg="#1e90ff", bg=frame_bg).pack(anchor="w", padx=15, pady=3)
            tk.Label(artifact_frame, text=f"  {artifact_desc}", 
                    font=("Arial", 12), fg=text_color, bg=frame_bg, wraplength=600, justify="left").pack(anchor="w", padx=15, pady=3)
        
        # Stats section
        stats_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
        stats_frame.pack(fill="x", padx=5, pady=5)
        tk.Label(stats_frame, text="STATS", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
        # HP
        hp_text = f"HP: {char.hp}/{char.max_hp}"
        if hasattr(char, 'shield') and char.shield > 0:
            hp_text += f" (Shield: {char.shield})"
        tk.Label(stats_frame, text=hp_text, font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        # ATK, Crit Rate, Crit Damage (only for player characters)
        if not is_enemy:
            tk.Label(stats_frame, text=f"ATK: {char.atk}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
            # Calculate total crit rate buff
            base_crit_rate = char.crit_rate if hasattr(char, 'crit_rate') else 5
            crit_rate_buff = 0
            if hasattr(char, 'effects'):
                for effect in char.effects:
                    if effect.get('type') == 'crit_rate_buff':
                        crit_rate_buff += effect.get('value', 0)
            total_crit_rate = base_crit_rate + crit_rate_buff
            if crit_rate_buff > 0:
                crit_rate_text = f"Crit Rate: {total_crit_rate}% (+{crit_rate_buff}%)"
            else:
                crit_rate_text = f"Crit Rate: {base_crit_rate}%"
            tk.Label(stats_frame, text=crit_rate_text, font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
            crit_dmg = char.crit_dmg if hasattr(char, 'crit_dmg') else 150
            # Calculate total crit damage buff
            crit_dmg_buff = 0
            if hasattr(char, 'effects'):
                for effect in char.effects:
                    if effect.get('type') == 'crit_dmg_buff':
                        crit_dmg_buff += effect.get('value', 0)
            total_crit_dmg = crit_dmg + crit_dmg_buff
            if crit_dmg_buff > 0:
                crit_dmg_text = f"Crit Damage: {total_crit_dmg}% (+{crit_dmg_buff}%)"
            else:
                crit_dmg_text = f"Crit Damage: {crit_dmg}%"
            tk.Label(stats_frame, text=crit_dmg_text, font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        # DEF
        effective_def = get_effective_defense(char)
        def_text = f"DEF: {effective_def}"
        
        # Calculate total flat defense buff amount
        def_buff_total = 0
        if hasattr(char, 'effects'):
            for effect in char.effects:
                if effect.get('type') == 'def_buff':
                    def_buff_total += int(char.defense * effect.get('value', 0) / 100)
                elif effect.get('type') == 'def_debuff':
                    def_buff_total -= int(char.defense * effect.get('value', 0) / 100)
        
        # Show buff/debuff amount if any
        if def_buff_total != 0:
            if def_buff_total > 0:
                def_text += f" (+{def_buff_total})"
            else:
                def_text += f" ({def_buff_total})"
        elif effective_def != char.defense:
            def_text += f" (base: {char.defense})"
            
        tk.Label(stats_frame, text=def_text, font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
        # Energy (for characters only)
        if not is_enemy:
            # Use character-specific max energy if available, otherwise fallback to global constant
            char_data = get_character_stats(char.name)
            if char_data and 'max_energy' in char_data:
                max_energy = char_data['max_energy']
            else:
                constants = get_game_constants()
                max_energy = constants['battle']['max_energy']
            tk.Label(stats_frame, text=f"Energy: {char.energy}/{max_energy}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
        # Element and Class
        tk.Label(stats_frame, text=f"Element: {char.element}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        if not is_enemy:
            tk.Label(stats_frame, text=f"Class: {char.classtype}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
        # Debuff Resistance (for characters only)
        if not is_enemy and hasattr(char, 'debuff_resist') and char.debuff_resist > 0:
            tk.Label(stats_frame, text=f"Debuff Resist: {char.debuff_resist}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
        # Incoming Healing Bonus (for characters only)
        if not is_enemy:
            # Calculate total incoming healing bonus from effects
            incoming_healing_bonus = 0
            if hasattr(char, 'effects'):
                for effect in char.effects:
                    if effect.get('type') == 'healing_bonus':
                        incoming_healing_bonus += effect.get('value', 0)
            
            if incoming_healing_bonus > 0:
                tk.Label(stats_frame, text=f"Incoming Healing Bonus: +{incoming_healing_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
        # --- Patch: Load all effect data for readable names/descriptions ---
        effect_data = None
        try:
            with open(os.path.join(DATA_DIR, 'effects.json'), 'r', encoding='utf-8') as f:
                effect_data = json.load(f)
        except Exception:
            effect_data = []
        effect_lookup = {e.get('effect_type', e.get('type', e.get('name', ''))): e for e in effect_data}
        name_lookup = {e.get('name', ''): e for e in effect_data}

        # Effects section
        if char.effects:
            effects_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
            effects_frame.pack(fill="x", padx=5, pady=5)
            tk.Label(effects_frame, text="ACTIVE EFFECTS", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
            for effect in char.effects:
                effect_type = effect.get('type', effect.get('effect_type', ''))
                duration = effect.get('duration', None)
                value = effect.get('value', 0)
                # --- Patch: Show what the buff does, not the source ---
                effect_info = None
                custom_name = None
                desc = ''
                # Skip healing_bonus effects as they are shown in detailed stats instead
                if effect_type == 'healing_bonus':
                    continue
                elif effect_type == 'def_buff':
                    custom_name = f'+{value}% defense'
                elif effect_type == 'def_debuff':
                    custom_name = f'-{value}% defense'
                elif effect_type == 'crit_dmg_buff':
                    custom_name = f'+{value}% crit damage'
                elif effect_type == 'crit_rate_buff':
                    custom_name = f'+{value}% crit rate'
                elif effect_type == 'dr_buff':
                    custom_name = f'-{value}% damage taken'
                elif effect_type == 'damage_dealt_debuff':
                    custom_name = f'-{value}% damage dealt'
                elif effect_type == 'atk_debuff':
                    custom_name = f'-{value}% attack'
                elif effect_type == 'atk_buff':
                    custom_name = f'+{value}% attack'
                elif effect_type == 'defense_ignore':
                    custom_name = f'+{value}% defense ignore'
                elif effect_type == 'next_attack_damage_boost':
                    custom_name = f'+{value}% next attack damage'
                elif effect_type == 'caster_vulnerability':
                    custom_name = f'+{value}% damage from casters'
                elif effect_type == 'freeze':
                    custom_name = 'Frozen'
                elif effect_type == 'bubble':
                    custom_name = 'Bubbled'
                elif effect_type == 'taunt':
                    custom_name = 'Taunted'
                elif effect_type == 'shield':
                    custom_name = f'Shield ({value} HP)'
                elif effect_type == 'debuff_resist':
                    custom_name = f'+{value}% debuff resist'
                elif effect_type == 'ult_dmg_bonus':
                    custom_name = f'+{value}% ultimate damage'
                else:
                    # Try to get a readable name/desc from effects.json by both type+value and name
                    if effect.get('name'):
                        effect_info = name_lookup.get(effect.get('name'))
                    if not effect_info:
                        effect_info = next((e for e in effect_data if e.get('effect_type', e.get('type')) == effect_type and e.get('value', None) == value), None)
                    if not effect_info:
                        effect_info = effect_lookup.get(effect_type)
                    if effect_info:
                        custom_name = effect_info.get('name', effect_type.replace('_', ' ').title())
                        desc = effect_info.get('desc', '')
                    else:
                        custom_name = effect_type.replace('_', ' ').title()
                        desc = ''
                # Compose effect text
                if duration is not None and (isinstance(duration, int) and duration > 0):
                    if desc:
                        effect_text = f"• {custom_name}: {desc} ({duration} turn{'s' if duration != 1 else ''} left)"
                    else:
                        effect_text = f"• {custom_name} ({duration} turn{'s' if duration != 1 else ''} left)"
                else:
                    # For effects without duration (like permanent passives or special values)
                    if desc:
                        effect_text = f"• {custom_name}: {desc} (permanent)"
                    else:
                        effect_text = f"• {custom_name} (permanent)"
                # Do not show source
                tk.Label(effects_frame, text=effect_text, font=("Arial", 12), fg=text_color, bg=frame_bg).pack(anchor="w", padx=15, pady=2)
        else:
            no_effects_frame = tk.Frame(scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
            no_effects_frame.pack(fill="x", padx=5, pady=5)
            tk.Label(no_effects_frame, text="No active effects", font=("Arial", 14), fg=text_color, bg=frame_bg).pack(pady=8)
        # Button frame for multiple buttons
        button_frame = tk.Frame(scrollable_frame, bg=bg_color)
        button_frame.pack(pady=10)
        
        # Detailed Stats button (for characters only)
        if not is_enemy:
            def show_detailed_stats_window():
                # Create a new window with even more detailed stats
                detailed_window = tk.Toplevel()
                detailed_window.title(f"{char.name} - Detailed Stats")
                detailed_window.geometry("900x800")
                detailed_window.configure(bg=bg_color)
                
                # Center the window
                detailed_window.update_idletasks()
                width = detailed_window.winfo_width()
                height = detailed_window.winfo_height()
                x = (detailed_window.winfo_screenwidth() // 2) - (width // 2)
                y = (detailed_window.winfo_screenheight() // 2) - (height // 2)
                detailed_window.geometry(f"{width}x{height}+{x}+{y}")
                
                # Create scrollable frame
                detailed_main_frame = tk.Frame(detailed_window, bg=bg_color)
                detailed_main_frame.pack(fill="both", expand=True, padx=10, pady=10)
                
                detailed_canvas = tk.Canvas(detailed_main_frame, bg=bg_color)
                detailed_scrollbar = tk.Scrollbar(detailed_main_frame, orient="vertical", command=detailed_canvas.yview)
                if dark_mode:
                    detailed_scrollbar.configure(bg='#333', troughcolor='black', highlightthickness=0)
                else:
                    detailed_scrollbar.configure(highlightthickness=0)
                detailed_scrollable_frame = tk.Frame(detailed_canvas, bg=bg_color)
                
                detailed_scrollable_frame.bind(
                    "<Configure>", lambda e: detailed_canvas.configure(scrollregion=detailed_canvas.bbox("all"))
                )
                detailed_canvas.create_window((0, 0), window=detailed_scrollable_frame, anchor="nw")
                detailed_canvas.configure(yscrollcommand=detailed_scrollbar.set)
                
                detailed_canvas.pack(side="left", fill="both", expand=True)
                detailed_scrollbar.pack(side="right", fill="y")
                
                # Add mouse wheel scrolling
                def _on_detailed_mousewheel(event):
                    detailed_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
                detailed_canvas.bind("<MouseWheel>", _on_detailed_mousewheel)
                
                # Character name and status
                status_color = "green" if char.hp > 0 else "red"
                status_text = "Alive" if char.hp > 0 else "Defeated"
                display_name = get_character_display_name(char.name)
                tk.Label(detailed_scrollable_frame, text=f"{display_name} - {status_text}", 
                        font=("Arial", 20, "bold"), fg=status_color, bg=bg_color).pack(pady=10)
                
                # Get character data for detailed stats
                char_data = get_character_stats(char.name)
                
                # Healing Stats section
                healing_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                healing_frame.pack(fill="x", padx=5, pady=5)
                tk.Label(healing_frame, text="Healing Stats", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                
                # Calculate incoming healing bonus
                incoming_healing_bonus = 0
                if hasattr(char, 'effects'):
                    for effect in char.effects:
                        if effect.get('type') == 'healing_bonus':
                            incoming_healing_bonus += effect.get('value', 0)
                
                tk.Label(healing_frame, text=f"Incoming Healing Bonus: {incoming_healing_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(healing_frame, text="Outgoing Healing Bonus: 0%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                
                # Critical Stats section
                crit_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                crit_frame.pack(fill="x", padx=5, pady=5)
                tk.Label(crit_frame, text="Critical Stats", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                
                base_crit_rate = char.crit_rate if hasattr(char, 'crit_rate') else 5
                crit_rate_buff = 0
                if hasattr(char, 'effects'):
                    for effect in char.effects:
                        if effect.get('type') == 'crit_rate_buff':
                            crit_rate_buff += effect.get('value', 0)
                total_crit_rate = base_crit_rate + crit_rate_buff
                
                crit_dmg = char.crit_dmg if hasattr(char, 'crit_dmg') else 150
                crit_dmg_buff = 0
                if hasattr(char, 'effects'):
                    for effect in char.effects:
                        if effect.get('type') == 'crit_dmg_buff':
                            crit_dmg_buff += effect.get('value', 0)
                total_crit_dmg = crit_dmg + crit_dmg_buff
                
                tk.Label(crit_frame, text=f"Crit Rate: {total_crit_rate}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(crit_frame, text=f"Crit Damage: {total_crit_dmg}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                
                # Effect Stats section
                effect_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                effect_frame.pack(fill="x", padx=5, pady=5)
                tk.Label(effect_frame, text="Effect Stats", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                
                # Debuff resistance (effect resistance)
                debuff_resist = char.debuff_resist if hasattr(char, 'debuff_resist') else 0
                tk.Label(effect_frame, text=f"Effect Resistance: {debuff_resist}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(effect_frame, text="Effect Hit Rate: 0%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                
                # Elemental DMG Bonuses section
                elemental_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                elemental_frame.pack(fill="x", padx=5, pady=5)
                tk.Label(elemental_frame, text="Elemental DMG Bonuses", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                
                elements = ["Neutral", "Nature", "Water", "Ice", "Wind", "Lightning", "Dark", "Light", "Celestial", "Fire"]
                for element in elements:
                    tk.Label(elemental_frame, text=f"{element}: 0%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                
                # Damage Type Bonuses section
                damage_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                damage_frame.pack(fill="x", padx=5, pady=5)
                tk.Label(damage_frame, text="Damage Type Bonuses", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                
                # Calculate damage bonuses from effects
                basic_attack_bonus = 0
                skill_dmg_bonus = 0
                ult_dmg_bonus = 0
                stellar_ult_dmg_bonus = 0
                follow_up_bonus = 0
                summon_bonus = 0
                
                if hasattr(char, 'effects'):
                    for effect in char.effects:
                        effect_type = effect.get('type', '')
                        value = effect.get('value', 0)
                        if effect_type == 'basic_attack_dmg_bonus':
                            basic_attack_bonus += value
                        elif effect_type == 'skill_dmg_bonus':
                            skill_dmg_bonus += value
                        elif effect_type == 'ult_dmg_bonus':
                            ult_dmg_bonus += value
                        elif effect_type == 'stellar_ultimate_dmg_bonus':
                            stellar_ult_dmg_bonus += value
                        elif effect_type == 'follow_up_dmg_bonus':
                            follow_up_bonus += value
                        elif effect_type == 'summon_dmg_bonus':
                            summon_bonus += value
                
                # Add character's base bonuses
                basic_attack_bonus += getattr(char, 'basic_attack_dmg_bonus', 0)
                skill_dmg_bonus += getattr(char, 'skill_dmg_bonus', 0)
                ult_dmg_bonus += getattr(char, 'ult_dmg_bonus', 0)
                stellar_ult_dmg_bonus += getattr(char, 'stellar_ult_dmg_bonus', 0)
                
                tk.Label(damage_frame, text=f"Basic Attack DMG Bonus: {basic_attack_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(damage_frame, text=f"Skill DMG Bonus: {skill_dmg_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(damage_frame, text=f"Ultimate DMG Bonus: {ult_dmg_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(damage_frame, text=f"Stellar Ultimate DMG Bonus: {stellar_ult_dmg_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(damage_frame, text=f"Follow Up Attack DMG Bonus: {follow_up_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(damage_frame, text=f"Summon DMG Bonus: {summon_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                
                # Energy/Stellar Charge Gain Bonuses section
                gain_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                gain_frame.pack(fill="x", padx=5, pady=5)
                tk.Label(gain_frame, text="Energy/Stellar Charge Gain Bonuses", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                
                # Calculate gain bonuses from effects
                energy_gain_bonus = 0
                stellar_charge_gain_bonus = 0
                
                if hasattr(char, 'effects'):
                    for effect in char.effects:
                        effect_type = effect.get('type', '')
                        value = effect.get('value', 0)
                        if effect_type == 'energy_gain_bonus':
                            energy_gain_bonus += value
                        elif effect_type == 'stellar_charge_gain_bonus':
                            stellar_charge_gain_bonus += value
                
                # Add character's base bonuses
                energy_gain_bonus += getattr(char, 'energy_gain_bonus', 0)
                stellar_charge_gain_bonus += getattr(char, 'stellar_charge_gain_bonus', 0)
                
                tk.Label(gain_frame, text=f"Energy Gain Bonus: {energy_gain_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                tk.Label(gain_frame, text=f"Stellar Charge Gain Bonus: {stellar_charge_gain_bonus}%", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
                
                # Active Effects section (shows all current buffs and debuffs)
                if hasattr(char, 'effects') and char.effects:
                    effects_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                    effects_frame.pack(fill="x", padx=5, pady=5)
                    tk.Label(effects_frame, text="ACTIVE EFFECTS", font=("Arial", 16, "bold"), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15, pady=8)
                    
                    # --- Patch: Load all effect data for readable names/descriptions ---
                    effect_data = None
                    try:
                        with open(os.path.join(DATA_DIR, 'effects.json'), 'r', encoding='utf-8') as f:
                            effect_data = json.load(f)
                    except Exception:
                        effect_data = []
                    effect_lookup = {e.get('effect_type', e.get('type', e.get('name', ''))): e for e in effect_data}
                    name_lookup = {e.get('name', ''): e for e in effect_data}
                    
                    for effect in char.effects:
                        effect_type = effect.get('type', effect.get('effect_type', ''))
                        duration = effect.get('duration', None)
                        value = effect.get('value', 0)
                        source = effect.get('source', 'Unknown')
                        
                        # --- Patch: Show what the buff does, not the source ---
                        effect_info = None
                        custom_name = None
                        desc = ''
                        
                        if effect_type == 'def_buff':
                            custom_name = f'Defense +{value}%'
                        elif effect_type == 'def_debuff':
                            custom_name = f'Defense -{value}%'
                        elif effect_type == 'crit_dmg_buff':
                            custom_name = f'Critical Damage +{value}%'
                        elif effect_type == 'crit_rate_buff':
                            custom_name = f'Critical Rate +{value}%'
                        elif effect_type == 'dr_buff':
                            custom_name = f'Damage Reduction +{value}%'
                        elif effect_type == 'damage_dealt_debuff':
                            custom_name = f'Damage Dealt -{value}%'
                        elif effect_type == 'atk_debuff':
                            custom_name = f'Attack -{value}%'
                        elif effect_type == 'atk_buff':
                            custom_name = f'Attack +{value}%'
                        elif effect_type == 'defense_ignore':
                            custom_name = f'Defense Ignore +{value}%'
                        elif effect_type == 'next_attack_damage_boost':
                            custom_name = f'Next Attack Damage +{value}%'
                        elif effect_type == 'caster_vulnerability':
                            custom_name = f'Caster Damage +{value}%'
                        elif effect_type == 'freeze':
                            custom_name = 'Frozen'
                        elif effect_type == 'bubble':
                            custom_name = 'Bubbled'
                        elif effect_type == 'taunt':
                            custom_name = 'Taunted'
                        elif effect_type == 'shield':
                            custom_name = f'Shield ({value} HP)'
                        elif effect_type == 'debuff_resist':
                            custom_name = f'Debuff Resistance +{value}%'
                        elif effect_type == 'ult_dmg_bonus':
                            custom_name = f'Ultimate Damage +{value}%'
                        elif effect_type == 'healing_bonus':
                            custom_name = f'Incoming Healing +{value}%'
                        elif effect_type == 'healing_debuff':
                            custom_name = f'Incoming Healing -{value}%'
                        elif effect_type == 'water_vulnerability':
                            custom_name = f'Water Vulnerability +{value}%'
                        elif effect_type == 'max_hp_bonus':
                            custom_name = f'Max HP +{value}%'
                        elif effect_type == 'max_hp_buff':
                            custom_name = f'Max HP +{value}%'
                        elif effect_type == 'max_hp_debuff':
                            custom_name = f'Max HP -{value}%'
                        elif effect_type == 'speed_buff':
                            custom_name = f'Speed +{value}%'
                        elif effect_type == 'speed_debuff':
                            custom_name = f'Speed -{value}%'
                        elif effect_type == 'effect_hit_rate':
                            custom_name = f'Effect Hit Rate +{value}%'
                        elif effect_type == 'effect_resistance':
                            custom_name = f'Effect Resistance +{value}%'
                        elif effect_type == 'skill_dmg_bonus':
                            custom_name = f'Skill Damage +{value}%'
                        elif effect_type == 'basic_attack_dmg_bonus':
                            custom_name = f'Basic Attack Damage +{value}%'
                        elif effect_type == 'follow_up_dmg_bonus':
                            custom_name = f'Follow Up Damage +{value}%'
                        elif effect_type == 'summon_dmg_bonus':
                            custom_name = f'Summon Damage +{value}%'
                        elif effect_type == 'stellar_ultimate_dmg_bonus':
                            custom_name = f'Stellar Ultimate Damage +{value}%'
                        elif effect_type == 'energy_gain_bonus':
                            custom_name = f'Energy Gain +{value}%'
                        elif effect_type == 'stellar_charge_gain_bonus':
                            custom_name = f'Stellar Charge Gain +{value}%'
                        else:
                            # Try to get a readable name/desc from effects.json by both type+value and name
                            if effect.get('name'):
                                effect_info = name_lookup.get(effect.get('name'))
                            if not effect_info:
                                effect_info = next((e for e in effect_data if e.get('effect_type', e.get('type')) == effect_type and e.get('value', None) == value), None)
                            if not effect_info:
                                effect_info = effect_lookup.get(effect_type)
                            if effect_info:
                                custom_name = effect_info.get('name', effect_type.replace('_', ' ').title())
                                desc = effect_info.get('desc', '')
                            else:
                                custom_name = effect_type.replace('_', ' ').title()
                                desc = ''
                        
                        # Compose effect text
                        if duration is not None and (isinstance(duration, int) and duration > 0):
                            if desc:
                                effect_text = f"• {custom_name}: {desc} ({duration} turn{'s' if duration != 1 else ''} left)"
                            else:
                                effect_text = f"• {custom_name} ({duration} turn{'s' if duration != 1 else ''} left)"
                        else:
                            # For effects without duration (like permanent passives or special values)
                            # Always show the percentage for max_hp_bonus, max_hp_buff, max_hp_debuff
                            if effect_type in ('max_hp_bonus', 'max_hp_buff', 'max_hp_debuff'):
                                effect_text = f"• {custom_name} (permanent)"
                            elif desc:
                                effect_text = f"• {custom_name}: {desc} (permanent)"
                            else:
                                effect_text = f"• {custom_name} (permanent)"
                        
                        tk.Label(effects_frame, text=effect_text, font=("Arial", 12), fg=text_color, bg=frame_bg).pack(anchor="w", padx=15, pady=2)
                else:
                    no_effects_frame = tk.Frame(detailed_scrollable_frame, relief="groove", borderwidth=2, bg=frame_bg)
                    no_effects_frame.pack(fill="x", padx=5, pady=5)
                    tk.Label(no_effects_frame, text="No active effects", font=("Arial", 14), fg=text_color, bg=frame_bg).pack(pady=8)
                
                # Close button for detailed window
                def close_detailed_window():
                    try:
                        detailed_window.destroy()
                    except:
                        pass
                
                detailed_close_button = tk.Button(detailed_scrollable_frame, text="Close", 
                                               command=close_detailed_window, 
                                               bg="#e74c3c", fg="white", font=("Arial", 14, "bold"))
                detailed_close_button.pack(pady=15)
            
            detailed_stats_button = tk.Button(button_frame, text="Detailed Stats", 
                                            command=show_detailed_stats_window,
                                            bg="#27ae60", fg="white", font=("Arial", 12, "bold"))
            detailed_stats_button.pack(side="left", padx=5)
        
        # Close button
        # Add back button to return to battle
        def close_window():
            # Remove from tracking and destroy window
            if char.name in open_stats_windows_by_name:
                del open_stats_windows_by_name[char.name]
            try:
                stats_window.destroy()
            except:
                pass  # Window was already destroyed
        
        close_button = tk.Button(button_frame, text="Close", 
                                command=close_window, 
                                bg="#e74c3c", fg="white", font=("Arial", 12, "bold"))
        close_button.pack(side="left", padx=5)
    
    # Initial UI update
    update_ui()
    # Log the first player's turn in their element color
    current_player = party[turn[0]]
    element_tag = f'element_{current_player.element.lower()}'
    logger.log_colored_msg(f"{current_player.name}'s turn", element_tag)

    # After initializing party and enemies in start_battle
    # Initialize enemy_ai_states with default states from enemy_behavior.json
    for e in enemies:
        beh = behavior_data.get(e.name, {})
        default_states = beh.get('states', {})
        # Use the enemy object as the key, not the name, to allow multiple Magma Hurdlers
        enemy_ai_states[e] = dict(default_states)
        debug_log(f"[DEBUG] Initialized {e.name} AI states: {enemy_ai_states[e]}")
    
                # Check if any enemy is a Dummy (any element) and give energy immediately
    dummy_enemies = [e for e in enemies if e.name.startswith('Dummy')]
    if dummy_enemies and not battle_flags.get('dummy_energy_given', False):
        for char in party:
            # Use character-specific max energy if available, otherwise fallback to global constant
            char_data = get_character_stats(char.name)
            if char_data and 'max_energy' in char_data:
                max_energy = char_data['max_energy']
            else:
                constants = get_game_constants()
                max_energy = constants['battle']['max_energy']
            char.energy = max_energy
            # Also give max stellar charge
            if hasattr(char, 'max_stellar_charge'):
                char.stellar_charge = char.max_stellar_charge
        log_msg("All party members gain full energy and full Stellar Charge from Dummy's passive!")
        update_ui()
        # Set the Dummy's energy_given state to true so it attacks on its turn
        for e in enemies:
            if e.name.startswith('Dummy'):
                if e not in enemy_ai_states:
                    enemy_ai_states[e] = {}
                enemy_ai_states[e]['energy_given'] = True
        # Mark that dummy energy has been given for this battle
        battle_flags['dummy_energy_given'] = True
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
            
            debug_log(f"[STAR CALC] Deaths: {deaths}, Revives: {revives}, Total deaths: {total_deaths}")
            
            # 1 star if no character dies
            if total_deaths == 0:
                stars += 1
                debug_log(f"[STAR CALC] +1 star for no deaths")
            
            # 1 star if less than 3 characters die
            if total_deaths < 3:
                stars += 1
                debug_log(f"[STAR CALC] +1 star for less than 3 deaths")
        else:
            # Fallback: if no death tracking, use old system
            total = len(party)
            alive = sum(1 for c in party if c.hp > 0)
            debug_log(f"[STAR CALC] Using fallback system: {alive}/{total} alive")
            if alive == total:
                stars = 3
            elif alive >= max(1, total // 2):
                stars = 2
            elif alive > 0:
                stars = 1
            else:
                stars = 0
        
        debug_log(f"[STAR CALC] Final stars: {stars}")
        return stars

def process_enemy_synergy_passives(enemies):
    """
    For each enemy, process synergy passives as defined in their data.
    Applies/removes effects based on the presence of required synergy partners.
    """
    for enemy in enemies:
        passives = getattr(enemy, 'passives', None)
        if not passives:
            # Try to load from enemy data if not present
            if hasattr(enemy, 'name'):
                data = get_enemy_stats(enemy.name)
                passives = data.get('passives', []) if data else []
                # Also check for traits
                traits = data.get('traits', []) if data else []
                passives.extend(traits)
                enemy.passives = passives
                # Debug logging for Magma Hurdler
                if enemy.name == 'Magma Hurdler':
                    debug_log(f"[SYNERGY DEBUG] Loaded passives for {enemy.name}: {passives}")
                    debug_log(f"[SYNERGY DEBUG] Enemy data: {data}")
            else:
                continue
        for passive in passives:
            if passive.get('trigger') == 'synergy':
                synergy_with = passive.get('synergy_with')
                # Count alive synergy partners
                synergy_partners = [e for e in enemies if getattr(e, 'name', None) == synergy_with and e.hp > 0]
                count = len(synergy_partners)
                # Debug logging for Magma Hurdler
                if enemy.name == 'Magma Hurdler':
                    debug_log(f"[SYNERGY DEBUG] {enemy.name} synergy check: {synergy_with} count = {count}")
                    debug_log(f"[SYNERGY DEBUG] Current effects before: {enemy.effects}")
                    debug_log(f"[SYNERGY DEBUG] Passives found: {passives}")
                    debug_log(f"[SYNERGY DEBUG] Synergy passive: {passive}")
                # Remove any existing synergy effects from this source
                if hasattr(enemy, 'effects'):
                    # Remove all effects with this source
                    for eff in passive.get('effect', []):
                        source = eff.get('source')
                        enemy.effects = [e for e in enemy.effects if e.get('source') != source]
                # Apply new effects if any synergy partners are alive
                if count > 0:
                    for eff in passive.get('effect', []):
                        # If the effect is stackable (like 25% per partner), scale value
                        value = eff.get('value', 0)
                        max_val = 100
                        scaled_value = min(value * count, max_val)
                        effect_copy = eff.copy()
                        effect_copy['value'] = scaled_value
                        enemy.effects.append(effect_copy)
                        # Debug logging for Magma Hurdler
                        if enemy.name == 'Magma Hurdler':
                            debug_log(f"[SYNERGY DEBUG] Applied effect: {effect_copy}")
                # Debug logging for Magma Hurdler
                if enemy.name == 'Magma Hurdler':
                    debug_log(f"[SYNERGY DEBUG] Final effects: {enemy.effects}")

def process_enemy_battle_start_passives(enemies, battle_flags, level, enemy_names):
    """
    For each enemy, process battle_start passives as defined in their data.
    Applies effects at the start of battle (e.g., sets global flags like hail).
    """
    for enemy in enemies:
        passives = getattr(enemy, 'passives', None)
        if not passives:
            # Try to load from enemy data if not present
            if hasattr(enemy, 'name'):
                data = get_enemy_stats(enemy.name)
                passives = data.get('passives', []) if data else []
                # Also check for traits
                traits = data.get('traits', []) if data else []
                passives.extend(traits)
                enemy.passives = passives
            else:
                continue
        for passive in passives:
            if passive.get('trigger') == 'battle_start':
                for eff in passive.get('effect', []):
                    if eff.get('type') == 'hail':
                        battle_flags['hail_active'] = True
                    elif eff.get('type') == 'water_protection':
                        # Apply water protection to all water enemies except Bubble Beast itself
                        protection_value = eff.get('value', 90)
                        for target_enemy in enemies:
                            if target_enemy.element == 'Water' and target_enemy.hp > 0 and target_enemy.name != 'Bubble Beast':
                                # Add water protection effect
                                if not hasattr(target_enemy, 'effects'):
                                    target_enemy.effects = []
                                target_enemy.effects.append({
                                    "type": "water_protection",
                                    "value": protection_value,
                                    "source": eff.get('source', 'Bubble_Beast'),
                                    "description": f"Takes {protection_value}% less damage while Bubble Beast is alive"
                                })
            elif passive.get('type') == 'hail' and passive.get('first_instance_only', False):
                # Check if this is the first instance of this enemy type
                if hasattr(enemy, 'states') and enemy.states.get('is_first_instance', True):
                    battle_flags['hail_active'] = True
                    debug_log(f"[HAIL] Applied hail effect from first instance of {enemy.name}")
                else:
                    debug_log(f"[HAIL] Skipped hail effect for non-first instance of {enemy.name}")
            elif passive.get('type') == 'energy_gain_block' and passive.get('first_instance_only', False):
                # Check if this is the first instance of this enemy type
                if hasattr(enemy, 'states') and enemy.states.get('is_first_instance', True):
                    # Apply energy gain block effect to all party members
                    for char in party:
                        if not any(e.get('type') == 'energy_gain_block' and e.get('source') == passive.get('source', 'Lightning_Dummy_First') for e in char.effects):
                            char.effects.append({
                                "type": "energy_gain_block",
                                "source": passive.get('source', 'Lightning_Dummy_First'),
                                "description": "Cannot gain energy from being hit while Lightning Dummy is alive"
                            })
                    debug_log(f"[ENERGY BLOCK] Applied energy gain block from first instance of {enemy.name}")
                else:
                    debug_log(f"[ENERGY BLOCK] Skipped energy gain block for non-first instance of {enemy.name}")
    # Also support legacy hail triggers for Dummy (Ice) and test level 25
    if (level is not None and (level.get('id') == 25 or 'Dummy (Ice)' in enemy_names)):
        battle_flags['hail_active'] = True

def track_character_death(character, character_deaths, character_revives):
    """Track when a character dies and handle revives"""
    if character.hp <= 0 and character.name not in character_deaths:
        character_deaths.add(character.name)
        debug_log(f"[DEBUG] Character {character.name} died and was added to death tracking")
    
    # If character was revived, remove from deaths and add to revives
    if character.hp > 0 and character.name in character_deaths:
        character_deaths.remove(character.name)
        character_revives.add(character.name)
        debug_log(f"[DEBUG] Character {character.name} was revived and removed from death tracking")

def get_total_dr(enemy):
    # Returns total damage reduction, including dr_buff effects
    dr = getattr(enemy, 'dr', 0)
    # Sum all dr_buff effects
    if hasattr(enemy, 'effects'):
        for effect in enemy.effects:
            if effect.get('type') == 'dr_buff':
                dr += effect.get('value', 0)
    # Debug logging for Magma Hurdler
    if hasattr(enemy, 'name') and enemy.name == 'Magma Hurdler':
        debug_log(f"[DR DEBUG] {enemy.name} get_total_dr: base_dr={getattr(enemy, 'dr', 0)}, effects={enemy.effects}, total_dr={int(dr)}")
    return int(dr)

def remove_bubble_effects_on_damage(target, old_hp, log_msg=None):
    """
    Centralized function to remove bubble effects when a character takes damage.
    This prevents bubble effects from being removed by the same attack that applied them.
    """
    if hasattr(target, 'effects') and target.effects and target.hp < old_hp:
        # Only remove bubble effects if this damage is from a different source than the bubble
        # This prevents bubble effects from being removed by the same attack that applied them
        bubble_effects = [eff for eff in target.effects if eff.get('type') == 'bubble']
        for bubble_eff in bubble_effects:
            # Check if this bubble effect was just applied in this same action
            if not hasattr(bubble_eff, '_just_applied'):
                target.effects.remove(bubble_eff)
                if log_msg:
                    log_msg(f"{target.name}'s bubble effect is removed!")
            else:
                # Remove the flag so it can be removed by future damage
                delattr(bubble_eff, '_just_applied')
enemies = []
drill_worm_state = {}

# --- Data-driven enemy AI interpreter ---
def run_enemy_ai(enemy, beh, state, party, enemies, log_msg, update_ui, content_frame, idx, next_enemy_turn, character_deaths=None, character_revives=None, show_battle_stats=None, level=None):
    global drill_worm_state
    debug_log(f"run_enemy_ai called for {enemy.name}")
    ai_rules = beh.get('ai', [])
    last_main_target_idx = None  # Track for adjacent attacks
    
    # Calculate farming_level from level parameter
    farming_level = level and level.get('special_type') == 'farming'
    # Add debug logging for Dummy
    # Add debug logging based on data-driven configuration
    if should_debug_log_enemy(enemy):
        debug_log(f"{enemy.name} turn - AI rules: {len(ai_rules)}")
        debug_log(f"{enemy.name} state: {state}")
        if enemy.name == "Magma Hurdler":
            debug_log(f"{enemy.name} AI states: {enemy_ai_states.get(enemy, {})}")
    
    # Process enemy passives at turn start
    process_enemy_turn_start_passives(enemy, enemies, log_msg)
    
    # Process enemy effects (including freeze)
    if hasattr(enemy, 'effects'):
        # Process freeze effects immediately (they should expire at turn start)
        for effect in enemy.effects[:]:
            if effect["type"] == "freeze" and "duration" in effect and isinstance(effect["duration"], int):
                effect["duration"] -= 1
                if effect["duration"] <= 0:
                    enemy.effects.remove(effect)
                    log_msg(f"{enemy.name} is no longer frozen!")
                    # Add thaw effect - enemy needs 1 turn to recover
                    enemy.effects.append({"type": "thaw", "duration": 1, "source": "freeze_recovery"})
                    debug_log(f"[DEBUG] Added thaw effect to {enemy.name} with duration 1")
                    log_msg(f"{enemy.name} is thawing and cannot act this turn!")
        


    
    # Check if enemy is currently frozen
    frozen_effect = next((eff for eff in enemy.effects if eff["type"] == "freeze"), None) if hasattr(enemy, 'effects') else None
    if frozen_effect:
        log_msg(f"{enemy.name} is frozen and cannot act this turn!")
        update_ui()
        content_frame.after(200, next_enemy_turn)
        return
    
    # --- Drillowrm burrow state initialization ---
    if enemy.name == "Drill Worm" and enemy not in drill_worm_state:
        drill_worm_state[enemy] = {"burrowed": False}
    # Determine damage modifiers from states_effects if present
    dmg_modifiers = None
    if 'states_effects' in beh:
        for state_key, effect in beh['states_effects'].items():
            if state.get(state_key):
                if 'dmg_modifiers' in effect:
                    dmg_modifiers = effect['dmg_modifiers']
    action_taken = False
    # Find the first matching rule
    for rule in ai_rules:
        condition = rule['if']
        debug_log(f"Evaluating AI rule for {enemy.name}: {condition}")
        if should_use_special_ai_handling(enemy):
            debug_log(f"[DEBUG] {enemy.name} AI state during rule evaluation: {state}")
        condition_result = eval_ai_condition(condition, state, enemy)
        debug_log(f"Condition evaluation for {enemy.name}: {condition} = {condition_result}")
        if condition_result:
            debug_log(f"Rule matched for {enemy.name}: {condition}")
            if should_use_special_ai_handling(enemy):
                debug_log(f"[DEBUG] {enemy.name} rule matched! Actions: {rule['do']}")
            actions = rule['do']
            def process_action(action_idx=0):
                nonlocal last_main_target_idx
                targets = []  # Ensure targets is always defined
                
                debug_log(f"[DEBUG] process_action called for {enemy.name}, action_idx={action_idx}, total_actions={len(actions)}, enemy in enemies={enemy in enemies}, enemy.hp={getattr(enemy, 'hp', 'N/A')}")
                debug_log(f"[DEBUG] process_action: actions = {actions}")
                
                # Check if enemy is still alive before processing actions
                if enemy not in enemies or enemy.hp <= 0:
                    debug_log(f"[DEBUG] {enemy.name} is no longer alive, skipping remaining actions")
                    update_ui()
                    content_frame.after(200, next_enemy_turn)
                    return
                
                if action_idx >= len(actions):
                    debug_log(f"[DEBUG] {enemy.name} completed all actions (action_idx={action_idx}, total_actions={len(actions)}), moving to next enemy")
                    update_ui()
                    content_frame.after(200, next_enemy_turn)
                    return
                
                # Helper function to safely continue to next action
                def continue_to_next_action():
                    if enemy not in enemies or enemy.hp <= 0:
                        debug_log(f"[DEBUG] {enemy.name} died during action, skipping remaining actions")
                        content_frame.after(200, next_enemy_turn)
                    else:
                        debug_log(f"[DEBUG] {enemy.name} continuing to next action: action_idx={action_idx + 1}, total_actions={len(actions)}")
                        process_action(action_idx + 1)
                action = actions[action_idx]
                debug_log(f"Executing action for {enemy.name}: {action}")
                debug_log(f"[DEBUG] Action type: {action.get('type')}, target: {action.get('target')}")
                msg_lines = []
                # --- Drillowrm burrow/DR logic ---
                if enemy.name == "Drill Worm":
                    # Handle burrowed state
                    if action.get('type') == 'add_effect' and action.get('effect') == 'Burrowed':
                        drill_worm_state[enemy] = {"burrowed": True}
                        # Add DR buff if not present (100% DR)
                        if not any(eff.get('type') == 'dr_buff' and eff.get('source') == 'Drill_Worm_Burrow' for eff in enemy.effects):
                            enemy.effects.append({"type": "dr_buff", "value": 100, "source": "Drill_Worm_Burrow"})
                        # Add effect immunity if not present
                        if not any(eff.get('type') == 'effect_immunity' and eff.get('source') == 'Drill_Worm_Burrow' for eff in enemy.effects):
                            enemy.effects.append({"type": "effect_immunity", "value": 100, "source": "Drill_Worm_Burrow"})
                        update_ui()
                        for line in msg_lines:
                            log_msg(line)
                        continue_to_next_action()
                        return
                    # Handle emerging (attack phase)
                    if action.get('type') == 'set_state' and action.get('state') == 'burrowed' and action.get('value') == False:
                        drill_worm_state[enemy] = {"burrowed": False}
                        # Remove DR buff and effect immunity
                        enemy.effects[:] = [eff for eff in enemy.effects if not (eff.get('type') in ['dr_buff', 'effect_immunity'] and eff.get('source') == 'Drill_Worm_Burrow')]
                        update_ui()
                # --- End Drillowrm logic ---
                # --- Begin full action handling logic ---
                if action['type'] == 'attack':
                    # --- PATCH: Always hit main target, even if no adjacents ---
                    if 'adjacent' in action:
                        taunted = [c for c in party if c.taunt and c.hp > 0]
                        debug_log(f"[TAUNT DEBUG] {enemy.name} single target with adjacent: taunted characters = {[c.name for c in taunted]}")
                        if taunted:
                            # If taunt is active, only target taunted characters
                            targets = taunted
                            c = random.choice(targets)
                            debug_log(f"[TAUNT DEBUG] {enemy.name} targeting taunted character: {c.name}")
                        else:
                            # Aggro-based targeting system
                            alive_characters = [c for c in party if c.hp > 0]
                            if alive_characters:
                                # Define base aggro points for each class
                                aggro_points = {
                                    "Caster": 3,
                                    "Healer": 4,
                                    "Debuffer": 4,
                                    "Support": 4,
                                    "Warrior": 5,
                                    "Tank": 6,
                                    "Summon": 5
                                }
                                
                                # Calculate aggro for each character
                                total_aggro = 0
                                character_aggro = []
                                
                                for char in alive_characters:
                                    base_aggro = aggro_points.get(char.classtype, 3)  # Default to Caster if unknown
                                    char_aggro = base_aggro
                                    character_aggro.append((char, char_aggro))
                                    total_aggro += char_aggro
                                
                                # Select target based on aggro weights
                                if total_aggro > 0:
                                    rand_val = random.randint(1, total_aggro)
                                    current_sum = 0
                                    for char, aggro in character_aggro:
                                        current_sum += aggro
                                        if rand_val <= current_sum:
                                            c = char
                                            break
                                else:
                                    c = random.choice(alive_characters)
                        
                        # Execute the attack (moved outside the if/else blocks)
                        main_target_idx = party.index(c)
                        last_main_target_idx = main_target_idx
                        base_dmg = action.get('damage', 0)
                        if dmg_modifiers and 'basic' in dmg_modifiers:
                            base_dmg = int(base_dmg * dmg_modifiers['basic'])
                        # Apply damage_dealt_debuff effects
                        if hasattr(enemy, 'effects'):
                            for eff in enemy.effects:
                                if eff.get('type') == 'damage_dealt_debuff':
                                    old_dmg = base_dmg
                                    base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                                    debug_log(f"[DAMAGE DEBUG] {enemy.name} damage_dealt_debuff: {old_dmg} -> {base_dmg} (reduction: {eff.get('value', 0)}%)")
                        final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies)
                        absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                        debug_log(f"[ATTACK DEBUG] {enemy.name} attacking {c.name}: base_dmg={base_dmg}, final_dmg={final_dmg}, absorbed={absorbed}, remaining_dmg={remaining_dmg}")
                        if absorbed > 0:
                            msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                        if remaining_dmg > 0:
                            old_hp = c.hp
                            c.hp -= remaining_dmg
                            if c.hp < 0: c.hp = 0
                            
                            # Remove bubble effect when character's HP decreases
                            remove_bubble_effects_on_damage(c, old_hp, log_msg)
                            
                            # Check for Legend of Rebirth revive
                            if c.hp <= 0 and hasattr(c, 'legend_rebirth') and c.legend_rebirth and not c.legend_rebirth_used:
                                revive_ratio = getattr(c, 'revive_hp_ratio', 0.4)
                                revive_hp = int(c.max_hp * revive_ratio)
                                c.hp = revive_hp
                                c.legend_rebirth_used = True
                                # Track character revive
                                track_character_death(c, character_deaths, character_revives)
                                log_msg(f"{c.name} is revived by Legend of Rebirth at {int(revive_ratio * 100)}% HP!")
                            
                            # Check for Luca's revival mechanic (ascension 5)
                            if c.hp <= 0 and hasattr(c, 'revival_once') and c.revival_once and not getattr(c, 'revival_used', False):
                                c.hp = c.max_hp
                                c.energy = 0
                                c.stellar_charge = 0
                                c.revival_used = True
                                # Track character revive
                                track_character_death(c, character_deaths, character_revives)
                                log_msg(f"{c.name} is revived at max HP but loses all energy and stellar charge!")
                            
                            # Track character death (only if not revived)
                            if c.hp <= 0:
                                track_character_death(c, character_deaths, character_revives)
                            # Check for immediate defeat
                            if all(char.hp <= 0 for char in party):
                                log_msg("Defeat! All party members have fallen.")
                                # Award shards for farming level even on defeat
                                if farming_level:
                                    battle_data = {"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime}
                                    show_battle_stats(party, enemies, content_frame, level, battle_data)
                                else:
                                    from ui import show_level_selector
                                    content_frame.after(2000, lambda: show_level_selector(content_frame))
                                return
                            type_indicator = get_type_effectiveness_indicator(enemy, c)
                            msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{type_indicator}", is_crit))
                            debug_log(f"[ATTACK DEBUG] {enemy.name} dealt {remaining_dmg} damage to {c.name}, new HP: {c.hp}")
                            if farming_level and c in enemies and c.hp == 0:
                                handle_enemy_death(enemies.index(c))
                        else:
                            msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                            debug_log(f"[ATTACK DEBUG] {enemy.name} attack fully absorbed by {c.name}'s shield")
                        
                        # --- Only do splash if adjacents exist ---
                        adj_targets = []
                        for i in range(main_target_idx-1, -1, -1):
                            if party[i].hp > 0:
                                adj_targets.append(party[i])
                                break
                        for i in range(main_target_idx+1, len(party)):
                            if party[i].hp > 0:
                                adj_targets.append(party[i])
                                break
                        adjacent_base_dmg = action.get('adjacent', 0)
                        if dmg_modifiers and 'basic' in dmg_modifiers:
                            adjacent_base_dmg = int(adjacent_base_dmg * dmg_modifiers['basic'])
                        for adj_target in adj_targets:
                            final_dmg, is_crit, _ = calculate_damage_with_crit(enemy, adj_target, adjacent_base_dmg, 1, 0, enemies_list=enemies)
                            absorbed, remaining_dmg = apply_damage_with_shield(adj_target, final_dmg)
                            if absorbed > 0:
                                msg_lines.append(f"{adj_target.name}'s shield absorbs {absorbed} damage!")
                            if remaining_dmg > 0:
                                old_hp = adj_target.hp
                                adj_target.hp -= remaining_dmg
                                if adj_target.hp < 0: adj_target.hp = 0
                                
                                # Remove bubble effect when character's HP decreases
                                remove_bubble_effects_on_damage(adj_target, old_hp, log_msg)
                                
                                # Check for Legend of Rebirth revive
                                if adj_target.hp <= 0 and hasattr(adj_target, 'legend_rebirth') and adj_target.legend_rebirth and not adj_target.legend_rebirth_used:
                                    revive_ratio = getattr(adj_target, 'revive_hp_ratio', 0.4)
                                    revive_hp = int(adj_target.max_hp * revive_ratio)
                                    adj_target.hp = revive_hp
                                    adj_target.legend_rebirth_used = True
                                    # Track character revive
                                    track_character_death(adj_target, character_deaths, character_revives)
                                    log_msg(f"{adj_target.name} is revived by Legend of Rebirth at {int(revive_ratio * 100)}% HP!")
                                
                                # Check for Luca's revival mechanic (ascension 5)
                                if adj_target.hp <= 0 and hasattr(adj_target, 'revival_once') and adj_target.revival_once and not getattr(adj_target, 'revival_used', False):
                                    adj_target.hp = adj_target.max_hp
                                    adj_target.energy = 0
                                    adj_target.stellar_charge = 0
                                    adj_target.revival_used = True
                                    # Track character revive
                                    track_character_death(adj_target, character_deaths, character_revives)
                                    log_msg(f"{adj_target.name} is revived at max HP but loses all energy and stellar charge!")
                                
                                # Track character death (only if not revived)
                                if adj_target.hp <= 0:
                                    track_character_death(adj_target, character_deaths, character_revives)
                                # Check for immediate defeat
                                if all(char.hp <= 0 for char in party):
                                    log_msg("Defeat! All party members have fallen.")
                                    # Award shards for farming level even on defeat
                                    if farming_level:
                                        battle_data = {"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime}
                                        show_battle_stats(party, enemies, content_frame, level, battle_data)
                                    else:
                                        def return_to_level_area():
                                            if level is None:
                                                __import__('ui').show_level_selector(content_frame)
                                            else:
                                                level_id = level.get('id')
                                                if level_id is None:
                                                    __import__('ui').show_level_selector(content_frame)
                                                elif 1 <= level_id <= 20:
                                                    __import__('ui').show_critter_pass_levels(content_frame)
                                                else:
                                                    __import__('ui').show_level_selector(content_frame)
                                        content_frame.after(2000, return_to_level_area)
                                    return
                                # Track damage taken
                                adj_target.total_damage_taken += remaining_dmg
                                msg_lines.append((f"{enemy.name} deals {remaining_dmg} splash damage to {adj_target.name}!", is_crit))
                                if farming_level and adj_target in enemies and adj_target.hp == 0:
                                    handle_enemy_death(enemies.index(adj_target))
                            else:
                                msg_lines.append((f"{enemy.name} deals {adjacent_base_dmg} splash damage to {adj_target.name} (fully absorbed by shield)!", False))
                        update_ui()
                        for line in msg_lines:
                            if isinstance(line, tuple):
                                log_msg(line[0], line[1])
                            else:
                                log_msg(line)
                        
                        continue_to_next_action()
                        return

                    elif action.get('target') == 'all':
                        debug_log(f"[DEBUG] {enemy.name} executing 'all' attack")
                        # AOE attacks should always target all living characters, regardless of taunt
                        targets = [c for c in party if c.hp > 0]
                        debug_log(f"[TAUNT DEBUG] {enemy.name} AOE targeting all living characters: {[c.name for c in targets]}")
                        
                        for c in targets:
                            base_dmg = action.get('damage', 0)
                            if dmg_modifiers and 'all' in dmg_modifiers:
                                base_dmg = int(base_dmg * dmg_modifiers['all'])
                            # Apply damage_dealt_debuff effects
                            if hasattr(enemy, 'effects'):
                                for eff in enemy.effects:
                                    if eff.get('type') == 'damage_dealt_debuff':
                                        old_dmg = base_dmg
                                        base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                                        debug_log(f"[DAMAGE DEBUG] {enemy.name} damage_dealt_debuff: {old_dmg} -> {base_dmg} (reduction: {eff.get('value', 0)}%)")
                            final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies)
                            absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                            debug_log(f"[ATTACK DEBUG] {enemy.name} AOE attacking {c.name}: base_dmg={base_dmg}, final_dmg={final_dmg}, absorbed={absorbed}, remaining_dmg={remaining_dmg}")
                            if enemy.name == 'Magma Hurdler':
                                debug_log(f"[MAGMA DEBUG] {enemy.name} attack on {c.name}: base={base_dmg}, final={final_dmg}, remaining={remaining_dmg}")
                            if absorbed > 0:
                                msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                            if remaining_dmg > 0:
                                old_hp = c.hp
                                c.hp -= remaining_dmg
                                if c.hp < 0: c.hp = 0
                                
                                # Remove bubble effect when character's HP decreases
                                remove_bubble_effects_on_damage(c, old_hp, log_msg)
                                
                                # Check for Legend of Rebirth revive
                                if c.hp <= 0 and hasattr(c, 'legend_rebirth') and c.legend_rebirth and not c.legend_rebirth_used:
                                    revive_ratio = getattr(c, 'revive_hp_ratio', 0.4)
                                    revive_hp = int(c.max_hp * revive_ratio)
                                    c.hp = revive_hp
                                    c.legend_rebirth_used = True
                                    # Track character revive
                                    track_character_death(c, character_deaths, character_revives)
                                    log_msg(f"{c.name} is revived by Legend of Rebirth at {int(revive_ratio * 100)}% HP!")
                                
                                # Check for Luca's revival mechanic (ascension 5)
                                if c.hp <= 0 and hasattr(c, 'revival_once') and c.revival_once and not getattr(c, 'revival_used', False):
                                    c.hp = c.max_hp
                                    c.energy = 0
                                    c.stellar_charge = 0
                                    c.revival_used = True
                                    # Track character revive
                                    track_character_death(c, character_deaths, character_revives)
                                    log_msg(f"{c.name} is revived at max HP but loses all energy and stellar charge!")
                                
                                # Track character death (only if not revived)
                                if c.hp <= 0:
                                    track_character_death(c, character_deaths, character_revives)
                                # Check for immediate defeat
                                if all(char.hp <= 0 for char in party):
                                    log_msg("Defeat! All party members have fallen.")
                                    # Award shards for farming level even on defeat
                                    if farming_level:
                                        battle_data = {"slimes_killed": slimes_killed[0], "shards_earned": slimes_killed[0] * shards_per_slime}
                                        show_battle_stats(party, enemies, content_frame, level, battle_data)
                                    else:
                                        def return_to_level_area():
                                            if level is None:
                                                __import__('ui').show_level_selector(content_frame)
                                            else:
                                                level_id = level.get('id')
                                                if level_id is None:
                                                    __import__('ui').show_level_selector(content_frame)
                                                elif 1 <= level_id <= 20:
                                                    __import__('ui').show_critter_pass_levels(content_frame)
                                                else:
                                                    __import__('ui').show_level_selector(content_frame)
                                        content_frame.after(2000, return_to_level_area)
                                    return
                                # Track damage taken
                                c.total_damage_taken += remaining_dmg
                                type_indicator = get_type_effectiveness_indicator(enemy, c)
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{type_indicator}", is_crit))
                                debug_log(f"[ATTACK DEBUG] {enemy.name} AOE dealt {remaining_dmg} damage to {c.name}, new HP: {c.hp}")
                                if farming_level and c in enemies and c.hp == 0:
                                    handle_enemy_death(enemies.index(c))
                            else:
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                                debug_log(f"[ATTACK DEBUG] {enemy.name} AOE attack fully absorbed by {c.name}'s shield")
                            if 'energy_drain' in action:
                                drain = action['energy_drain']
                                c.energy = max(0, c.energy - drain)
                                msg_lines.append(f"{c.name} loses {drain} energy!")
                            # Check for energy gain block effect
                            if not any(e.get('type') == 'energy_gain_block' for e in c.effects):
                                # Calculate energy gain with bonuses
                                base_energy_gain = 5
                                energy_gain_bonus = 0
                                stellar_charge_gain_bonus = 0
                                
                                # Get bonuses from effects
                                for effect in c.effects:
                                    if effect.get('type') == 'energy_gain_bonus':
                                        energy_gain_bonus += effect.get('value', 0)
                                    elif effect.get('type') == 'stellar_charge_gain_bonus':
                                        stellar_charge_gain_bonus += effect.get('value', 0)
                                
                                # Add character's base bonuses
                                energy_gain_bonus += getattr(c, 'energy_gain_bonus', 0)
                                stellar_charge_gain_bonus += getattr(c, 'stellar_charge_gain_bonus', 0)
                                
                                # Calculate final energy gain (rounded up)
                                final_energy_gain = math.ceil(base_energy_gain * (1 + energy_gain_bonus / 100))
                                c.energy += final_energy_gain
                                
                                if hasattr(c, 'stellar_charge'):
                                    # Calculate final stellar charge gain (rounded up)
                                    final_stellar_gain = math.ceil(base_energy_gain * (1 + stellar_charge_gain_bonus / 100))
                                    c.stellar_charge += final_stellar_gain
                                    if c.stellar_charge > c.max_stellar_charge:
                                        c.stellar_charge = c.max_stellar_charge
                            else:
                                debug_log(f"[ENERGY BLOCK] {c.name} cannot gain energy from being hit due to energy gain block effect")
                            # Use character-specific max energy if available, otherwise fallback to global constant
                            char_data = get_character_stats(c.name)
                            if char_data and 'max_energy' in char_data:
                                max_energy = char_data['max_energy']
                            else:
                                constants = get_game_constants()
                                max_energy = constants['battle']['max_energy']
                            if c.energy > max_energy: c.energy = max_energy
                            # Apply status effects for AOE attacks
                            if 'status' in action:
                                status = action['status']
                                chance = status.get('chance', 1.0)
                                if random.random() < chance:
                                    # Check for debuff resistance
                                    debuff_resist = 0
                                    # Add character debuff resist attribute
                                    if hasattr(c, 'debuff_resist'):
                                        debuff_resist += c.debuff_resist
                                    # Add any additional debuff resist effects
                                    for eff in c.effects:
                                        if eff.get('type') == 'debuff_resist':
                                            debuff_resist += eff.get('value', 0)
                                    
                                    # Apply debuff resist (reduce chance of status being applied)
                                    if debuff_resist > 0:
                                        resist_chance = random.randint(1, 100)
                                        if resist_chance <= debuff_resist:
                                            msg_lines.append(f"{c.name} resists the {status['type']}!")
                                            continue
                                    
                                    effect = {k: v for k, v in status.items() if k != 'chance'}
                                    effect['duration'] = status.get('duration', 1)
                                    c.effects.append(effect)
                                    msg_lines.append(f"{c.name} is affected by {status['type']}!")
                                    debug_log(f"[STATUS] Applied {status['type']} to {c.name} with value {effect.get('value', 'N/A')} for {effect['duration']} turns")
                        update_ui()
                        for line in msg_lines:
                            if isinstance(line, tuple):
                                log_msg(line[0], line[1])
                            else:
                                log_msg(line)
                        continue_to_next_action()
                        return
                    elif action.get('target') == 'random':
                        num_targets = action.get('targets', 1)
                        living_targets = [c for c in party if c.hp > 0]
                        if living_targets:
                            chosen = random.sample(living_targets, min(num_targets, len(living_targets)))
                            for c in chosen:
                                base_dmg = action.get('damage', 0)
                                if dmg_modifiers and 'skill' in dmg_modifiers:
                                    base_dmg = int(base_dmg * dmg_modifiers['skill'])
                                # Apply damage_dealt_debuff effects
                                if hasattr(enemy, 'effects'):
                                    for eff in enemy.effects:
                                        if eff.get('type') == 'damage_dealt_debuff':
                                            old_dmg = base_dmg
                                            base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                                            debug_log(f"[DAMAGE DEBUG] {enemy.name} damage_dealt_debuff: {old_dmg} -> {base_dmg} (reduction: {eff.get('value', 0)}%)")
                                final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies)
                                absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                                if absorbed > 0:
                                    msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                                if remaining_dmg > 0:
                                    old_hp = c.hp
                                    c.hp -= remaining_dmg
                                    if c.hp < 0: c.hp = 0
                                    
                                    # Remove bubble effect when character's HP decreases
                                    remove_bubble_effects_on_damage(c, old_hp, log_msg)
                                    
                                    # Track character death
                                    track_character_death(c, character_deaths, character_revives)
                                    # Track damage taken
                                    c.total_damage_taken += remaining_dmg
                                    type_indicator = get_type_effectiveness_indicator(enemy, c)
                                    msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{type_indicator}", is_crit))
                                else:
                                    msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                                if 'energy_drain' in action:
                                    drain = action['energy_drain']
                                    c.energy = max(0, c.energy - drain)
                                    msg_lines.append(f"{c.name} loses {drain} energy!")
                                # Check for energy gain block effect
                                if not any(e.get('type') == 'energy_gain_block' for e in c.effects):
                                    c.energy += 5
                                    if hasattr(c, 'stellar_charge'):
                                        c.stellar_charge += 5
                                        if c.stellar_charge > c.max_stellar_charge:
                                            c.stellar_charge = c.max_stellar_charge
                                    else:
                                        debug_log(f"[ENERGY BLOCK] {c.name} cannot gain energy from being hit due to energy gain block effect")
                                # Use character-specific max energy if available, otherwise fallback to global constant
                                char_data = get_character_stats(c.name)
                                if char_data and 'max_energy' in char_data:
                                    max_energy = char_data['max_energy']
                                else:
                                    constants = get_game_constants()
                                    max_energy = constants['battle']['max_energy']
                                if c.energy > max_energy: c.energy = max_energy
                        update_ui()
                        for line in msg_lines:
                            if isinstance(line, tuple):
                                log_msg(line[0], line[1])
                            else:
                                log_msg(line)
                        continue_to_next_action()
                        return
                    else:
                        taunted = [c for c in party if c.taunt and c.hp > 0]
                        debug_log(f"[TAUNT DEBUG] {enemy.name} single target: taunted characters = {[c.name for c in taunted]}")
                        targets = taunted if taunted else [c for c in party if c.hp > 0]
                        if targets:
                            c = random.choice(targets)
                            main_target_idx = party.index(c)
                            last_main_target_idx = main_target_idx
                            base_dmg = action.get('damage', 0)
                            if dmg_modifiers and 'basic' in dmg_modifiers:
                                base_dmg = int(base_dmg * dmg_modifiers['basic'])
                            # Apply damage_dealt_debuff effects
                            if hasattr(enemy, 'effects'):
                                for eff in enemy.effects:
                                    if eff.get('type') == 'damage_dealt_debuff':
                                        base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                            final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies)
                            absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                            if absorbed > 0:
                                msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                            if remaining_dmg > 0:
                                old_hp = c.hp
                                c.hp -= remaining_dmg
                                if c.hp < 0: c.hp = 0
                                
                                # Remove bubble effect when character's HP decreases
                                remove_bubble_effects_on_damage(c, old_hp, log_msg)
                                
                                # Check for Legend of Rebirth revive
                                if c.hp <= 0 and hasattr(c, 'legend_rebirth') and c.legend_rebirth and not c.legend_rebirth_used:
                                    revive_ratio = getattr(c, 'revive_hp_ratio', 0.4)
                                    revive_hp = int(c.max_hp * revive_ratio)
                                    c.hp = revive_hp
                                    c.legend_rebirth_used = True
                                    # Track character revive
                                    track_character_death(c, character_deaths, character_revives)
                                    log_msg(f"{c.name} is revived by Legend of Rebirth at {int(revive_ratio * 100)}% HP!")
                                
                                # Check for Luca's revival mechanic (ascension 5)
                                if c.hp <= 0 and hasattr(c, 'revival_once') and c.revival_once and not getattr(c, 'revival_used', False):
                                    c.hp = c.max_hp
                                    c.energy = 0
                                    c.stellar_charge = 0
                                    c.revival_used = True
                                    # Track character revive
                                    track_character_death(c, character_deaths, character_revives)
                                    log_msg(f"{c.name} is revived at max HP but loses all energy and stellar charge!")
                                
                                # Track character death (only if not revived)
                                if c.hp <= 0:
                                    track_character_death(c, character_deaths, character_revives)
                                type_indicator = get_type_effectiveness_indicator(enemy, c)
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{type_indicator}", is_crit))
                            else:
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                            if 'energy_drain' in action:
                                drain = action['energy_drain']
                                c.energy = max(0, c.energy - drain)
                                msg_lines.append(f"{c.name} loses {drain} energy!")
                            # Check for energy gain block effect
                            if not any(e.get('type') == 'energy_gain_block' for e in c.effects):
                                # Calculate energy gain with bonuses
                                base_energy_gain = 5
                                energy_gain_bonus = 0
                                stellar_charge_gain_bonus = 0
                                
                                # Get bonuses from effects
                                for effect in c.effects:
                                    if effect.get('type') == 'energy_gain_bonus':
                                        energy_gain_bonus += effect.get('value', 0)
                                    elif effect.get('type') == 'stellar_charge_gain_bonus':
                                        stellar_charge_gain_bonus += effect.get('value', 0)
                                
                                # Add character's base bonuses
                                energy_gain_bonus += getattr(c, 'energy_gain_bonus', 0)
                                stellar_charge_gain_bonus += getattr(c, 'stellar_charge_gain_bonus', 0)
                                
                                # Calculate final energy gain (rounded up)
                                final_energy_gain = math.ceil(base_energy_gain * (1 + energy_gain_bonus / 100))
                                c.energy += final_energy_gain
                                
                                if hasattr(c, 'stellar_charge'):
                                    # Calculate final stellar charge gain (rounded up)
                                    final_stellar_gain = math.ceil(base_energy_gain * (1 + stellar_charge_gain_bonus / 100))
                                    c.stellar_charge += final_stellar_gain
                                    if c.stellar_charge > c.max_stellar_charge:
                                        c.stellar_charge = c.max_stellar_charge
                            else:
                                debug_log(f"[ENERGY BLOCK] {c.name} cannot gain energy from being hit due to energy gain block effect")
                            # Use character-specific max energy if available, otherwise fallback to global constant
                            char_data = get_character_stats(c.name)
                            if char_data and 'max_energy' in char_data:
                                max_energy = char_data['max_energy']
                            else:
                                constants = get_game_constants()
                                max_energy = constants['battle']['max_energy']
                            if c.energy > max_energy: c.energy = max_energy
                            if 'status' in action:
                                status = action['status']
                                # Check if this is a Fire Dummy and if it's the first instance
                                if enemy.name == "Dummy (Fire)" and hasattr(enemy, 'states') and not enemy.states.get('is_first_instance', True):
                                    # Skip status effects for non-first Fire Dummies
                                    debug_log(f"[STATUS] Skipping status effect for non-first Fire Dummy: {enemy.name}")
                                else:
                                    chance = status.get('chance', 1.0)
                                    if random.random() < chance:
                                        # Check for debuff resistance
                                        debuff_resist = 0
                                        # Add character debuff resist attribute
                                        if hasattr(c, 'debuff_resist'):
                                            debuff_resist += c.debuff_resist
                                        # Add any additional debuff resist effects
                                        for eff in c.effects:
                                            if eff.get('type') == 'debuff_resist':
                                                debuff_resist += eff.get('value', 0)
                                        
                                        # Apply debuff resist (reduce chance of status being applied)
                                        if debuff_resist > 0:
                                            resist_chance = random.randint(1, 100)
                                            if resist_chance <= debuff_resist:
                                                msg_lines.append(f"{c.name} resists the {status['type']}!")
                                            else:
                                                effect = {k: v for k, v in status.items() if k != 'chance'}
                                                effect['duration'] = status.get('duration', 1)
                                                c.effects.append(effect)
                                                # Mark bubble effects as just applied to prevent immediate removal
                                                if status['type'] == 'bubble':
                                                    effect['_just_applied'] = True
                                                msg_lines.append(f"{c.name} is affected by {status['type']}!")
                                                debug_log(f"[STATUS] Applied {status['type']} to {c.name} with value {effect.get('value', 'N/A')} for {effect['duration']} turns")
                                        else:
                                            effect = {k: v for k, v in status.items() if k != 'chance'}
                                            effect['duration'] = status.get('duration', 1)
                                            c.effects.append(effect)
                                            # Mark bubble effects as just applied to prevent immediate removal
                                            if status['type'] == 'bubble':
                                                effect['_just_applied'] = True
                                            msg_lines.append(f"{c.name} is affected by {status['type']}!")
                                            debug_log(f"[STATUS] Applied {status['type']} to {c.name} with value {effect.get('value', 'N/A')} for {effect['duration']} turns")
                        update_ui()
                        for line in msg_lines:
                            if isinstance(line, tuple):
                                log_msg(line[0], line[1])
                            else:
                                log_msg(line)
                        continue_to_next_action()
                        return
                elif action['type'] == 'heal':
                    amount = action.get('amount', 0)
                    heal_targets = []
                    target_type = action.get('target', 'all_enemies')
                    if target_type == 'all_enemies':
                        heal_targets = [e for e in enemies if e.hp > 0]
                    elif target_type == 'self':
                        heal_targets = [enemy] if enemy.hp > 0 else []
                    elif target_type == 'adjacent':
                        if enemy in enemies:
                            idx_e = enemies.index(enemy)
                            for i in range(idx_e-1, -1, -1):
                                if enemies[i].hp > 0:
                                    heal_targets.append(enemies[i])
                                    break
                            for i in range(idx_e+1, len(enemies)):
                                if enemies[i].hp > 0:
                                    heal_targets.append(enemies[i])
                                    break
                    elif target_type == 'self_and_adjacent':
                        if enemy in enemies:
                            idx_e = enemies.index(enemy)
                            if enemy.hp > 0:
                                heal_targets.append(enemy)
                            for i in range(idx_e-1, -1, -1):
                                if enemies[i].hp > 0:
                                    heal_targets.append(enemies[i])
                                    break
                            for i in range(idx_e+1, len(enemies)):
                                if enemies[i].hp > 0:
                                    heal_targets.append(enemies[i])
                                    break
                    if not heal_targets:
                        heal_targets = [e for e in enemies if e.hp > 0]
                    debug_log(f"[HEAL] {enemy.name} heal_targets: {[t.name for t in heal_targets]}")
                    for heal_target in heal_targets:
                        debug_log(f"[HEAL] Healing {heal_target.name} (before: {heal_target.hp})")
                        heal_target.hp += amount
                        if heal_target.hp > heal_target.max_hp:
                            heal_target.hp = heal_target.max_hp
                        debug_log(f"[HEAL] {heal_target.name} after heal: {heal_target.hp}")
                        msg_lines.append(f"{enemy.name} heals {heal_target.name} for {amount} HP!")
                    update_ui()
                    for line in msg_lines:
                        log_msg(line)
                    continue_to_next_action()
                    return
                elif action['type'] == 'heal_missing_hp':
                    percent = action.get('percent', 0.2)
                    cap = action.get('cap', 5000)
                    if enemy in enemies:
                        idx_e = enemies.index(enemy)
                        heal_targets = [enemy]
                        for i in range(idx_e-1, -1, -1):
                            if enemies[i].hp > 0:
                                heal_targets.append(enemies[i])
                                break
                        for i in range(idx_e+1, len(enemies)):
                            if enemies[i].hp > 0:
                                heal_targets.append(enemies[i])
                                break
                        for heal_target in heal_targets:
                            missing = heal_target.max_hp - heal_target.hp
                            heal_amt = int(missing * percent)
                            # Apply cap
                            heal_amt = min(heal_amt, cap)
                            if heal_amt > 0:
                                heal_target.hp += heal_amt
                                if heal_target.hp > heal_target.max_hp:
                                    heal_target.hp = heal_target.max_hp
                                msg_lines.append(f"{enemy.name} heals {heal_target.name} for {heal_amt} HP!")
                    update_ui()
                    for line in msg_lines:
                        log_msg(line)
                    continue_to_next_action()
                    return
                elif action['type'] == 'set_state':
                    value = action['value']
                    debug_log(f"[DEBUG] {enemy.name} set_state: {action['state']} = {value}")
                    if isinstance(value, str) and value.startswith('state.'):
                        try:
                            expr = value.replace('state.', 'state["')
                            expr = expr.replace(' - ', '"] - ')
                            expr = expr.replace(' + ', '"] + ')
                            expr = expr.replace(' * ', '"] * ')
                            expr = expr.replace(' / ', '"] / ')
                            value_eval = eval(expr, {}, {'state': state})
                            state[action['state']] = value_eval
                            # Also update the global enemy_ai_states
                            if enemy not in enemy_ai_states:
                                enemy_ai_states[enemy] = {}
                            enemy_ai_states[enemy][action['state']] = value_eval
                            debug_log(f"[DEBUG] {enemy.name} evaluated state: {action['state']} = {value_eval}")
                        except Exception as e:
                            debug_log(f"[DEBUG] {enemy.name} state evaluation failed: {e}")
                    else:
                        state[action['state']] = value
                        # Also update the global enemy_ai_states
                        if enemy not in enemy_ai_states:
                            enemy_ai_states[enemy] = {}
                        enemy_ai_states[enemy][action['state']] = value
                        debug_log(f"[DEBUG] {enemy.name} direct state: {action['state']} = {value}")
                    update_ui()
                    continue_to_next_action()
                    return
                elif action['type'] == 'log':
                    msg_lines.append(action['msg'])
                    update_ui()
                    for line in msg_lines:
                        log_msg(line)
                    continue_to_next_action()
                    return
                elif action['type'] == 'grant_energy':
                    if action['target'] == 'all_party':
                        for c in party:
                            # Use character-specific max energy if available, otherwise fallback to global constant
                            char_data = get_character_stats(c.name)
                            if char_data and 'max_energy' in char_data:
                                max_energy = char_data['max_energy']
                            else:
                                constants = get_game_constants()
                                max_energy = constants['battle']['max_energy']
                            c.energy = max_energy
                    update_ui()
                    continue_to_next_action()
                    return
                elif action['type'] == 'apply_hail':
                    global hail_active
                    if isinstance(hail_active, list):
                        hail_active[0] = True
                    update_ui()
                    continue_to_next_action()
                    return
                elif action['type'] == 'add_effect':
                    # Load effects data if not already loaded
                    if not hasattr(run_enemy_ai, '_effects_data'):
                        with open(os.path.join(DATA_DIR, 'effects.json'), 'r', encoding='utf-8') as f:
                            run_enemy_ai._effects_data = json.load(f)
                    effects_data = run_enemy_ai._effects_data
                    effect_name = action['effect']
                    # Find effect by name
                    effect_data = next((e for e in effects_data if e['name'] == effect_name), None)
                    if not effect_data:
                        debug_log(f"[add_effect] Effect '{effect_name}' not found in effects.json")
                        continue_to_next_action()
                        return
                    # Make a copy so we don't mutate the global data
                    effect = effect_data.copy()
                    # Determine targets
                    target_type = action.get('target', 'self')
                    targets = []
                    if target_type == 'self':
                        targets = [enemy]
                    elif target_type == 'all_enemies':
                        targets = [e for e in enemies if e.hp > 0]
                    elif target_type == 'adjacent':
                        if enemy in enemies:
                            idx_e = enemies.index(enemy)
                            for i in range(idx_e-1, -1, -1):
                                if enemies[i].hp > 0:
                                    targets.append(enemies[i])
                                    break
                            for i in range(idx_e+1, len(enemies)):
                                if enemies[i].hp > 0:
                                    targets.append(enemies[i])
                                    break
                    elif target_type == 'self_and_adjacent':
                        if enemy in enemies:
                            idx_e = enemies.index(enemy)
                            if enemy.hp > 0:
                                targets.append(enemy)
                            for i in range(idx_e-1, -1, -1):
                                if enemies[i].hp > 0:
                                    targets.append(enemies[i])
                                    break
                            for i in range(idx_e+1, len(enemies)):
                                if enemies[i].hp > 0:
                                    targets.append(enemies[i])
                                    break
                    if not targets:
                        debug_log(f"[add_effect] No valid targets for effect '{effect_name}'")
                        continue_to_next_action()
                        return
                    for tgt in targets:
                        # Remove any existing effect of the same type and name (no stacking unless specified)
                        tgt.effects = [e for e in tgt.effects if e.get('effect_type') != effect['effect_type'] or e.get('name') != effect['name']]
                        tgt.effects.append(effect.copy())
                        # Optionally, call a stat update if needed
                    msg_lines.append(f"{enemy.name} gains effect: {effect['name']}!")
                    update_ui()
                    for line in msg_lines:
                        log_msg(line)
                    continue_to_next_action()
                    return
                elif action['type'] == 'damage_dealt_debuff':
                    effect = action.get('effect', {})
                    value = effect.get('value', 0)
                    duration = effect.get('duration', 2)
                    debuff_targets = targets
                    if effect.get('target') == 'all_enemies':
                        debuff_targets = [e for e in enemies if e.hp > 0]
                        log_msg(f"All enemies' damage dealt is decreased by {value}%!")
                    for t in debuff_targets:
                        # Check for existing debuff and refresh duration if present
                        found = False
                        for eff in t.effects:
                            if eff.get('type') == 'damage_dealt_debuff':
                                eff['duration'] = duration
                                eff['value'] = value  # Optionally update value to latest
                                found = True
                                break
                        if not found:
                            t.effects.append({"type": "damage_dealt_debuff", "value": value, "duration": duration, "source": f"{enemy.name}_Skill"})
                        if effect.get('target') != 'all_enemies':
                            log_msg(f"{t.name}'s damage dealt is decreased by {value}% for {duration} turns!")
                    update_ui()
                    continue_to_next_action()
                    return
                elif action['type'] == 'energy_drain':
                    amount = action.get('amount', 0)
                    target_type = action.get('target', 'all_party')
                    if target_type == 'all_party':
                        for c in party:
                            c.energy = max(0, c.energy - amount)
                            log_msg(f"{c.name} loses {amount} energy!")
                    update_ui()
                    continue_to_next_action()
                    return
                elif action['type'] == 'energy_restore':
                    effect = action.get('effect', {})
                    value = effect.get('value', 0)
                    for t in targets:
                        # Use character-specific max energy if available, otherwise fallback to global constant
                        char_data = get_character_stats(t.name)
                        if char_data and 'max_energy' in char_data:
                            max_energy = char_data['max_energy']
                        else:
                            constants = get_game_constants()
                            max_energy = constants['battle']['max_energy']
                        t.energy = min(t.energy + value, max_energy)
                        log_msg(f"{t.name} restores {value} energy!")
                    update_ui()
                    continue_to_next_action()
                    return
            debug_log(f"[DEBUG] Action taken for {enemy.name}, starting process_action(0)")
            action_taken = True
            debug_log(f"[DEBUG] About to call process_action(0) for {enemy.name}")
            process_action(0)
            debug_log(f"[DEBUG] process_action(0) completed for {enemy.name}")
            return
# Add this near the top of the file, after global variables:
enemy_ai_states = {}

# --- Data-driven skill interpreter ---
def run_skill(skill_name, caster, party, enemies, target_idx, log_msg, character_deaths=None, character_revives=None, handle_enemy_death=None):
    # Load skills.json
    with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
        skills_data = json.load(f)
    
    debug_log(f"Looking for skill: '{skill_name}'")
    debug_log(f"run_skill called with: skill_name={skill_name}, caster={caster.name}, target_idx={target_idx}")
    
    skill_data = next((s for s in skills_data if s['name'] == skill_name), None)
    debug_log(f"Skill data found: {skill_data is not None}")
    if not skill_data:
        log_msg(f"Skill {skill_name} not found! (Check skills.json and skill name)")
        return False
    
    # Process passives right before skill execution to ensure they're active
    debug_log(f"[PASSIVE DEBUG] Processing passives for {caster.name} before skill execution")
    process_passives(caster, party, enemies)
    process_ascension_party_effects(party)
    debug_log(f"[PASSIVE DEBUG] {caster.name} ult_dmg_bonus after processing: {getattr(caster, 'ult_dmg_bonus', 0)}")
    
    # Log the skill being used (costs are handled in do_action)
    # Use generic message for Basic, Skill, Ultimate, Stellar Ultimate
    generic_types = [
        ("Basic Attack", "basic attack"),
        ("Skill", "skill"),
        ("Ultimate", "ultimate"),
        ("Stellar Ultimate", "stellar ultimate")
    ]
    # Removed individual skill usage messages to avoid duplicate turn logging
    
    # Targeting
    targets = []
    is_enemy_target = False
    target_type = skill_data.get('target')
    debug_log(f"Skill target type: {target_type}, target_idx: {target_idx}")
    debug_log(f"Available enemies: {[e.name for e in enemies if e.hp > 0]}")
    
    if target_type == 'ally':
        if 0 <= target_idx < len(party) and party[target_idx].hp > 0:
            targets = [party[target_idx]]
    elif target_type == 'all_allies':
        targets = [c for c in party if c.hp > 0]
    elif target_type == 'enemy':
        if 0 <= target_idx < len(enemies) and enemies[target_idx].hp > 0:
            targets = [enemies[target_idx]]
            is_enemy_target = True
    elif target_type == 'self':
        targets = [caster]
    elif target_type == 'all_enemies':
        targets = [e for e in enemies if e.hp > 0]
        is_enemy_target = True
        debug_log(f"all_enemies targeting: {[t.name for t in targets]}")
    elif target_type == 'random_enemies':
        targets = [e for e in enemies if e.hp > 0]
        is_enemy_target = True
    if not targets:
        log_msg(f"No valid targets for {skill_name}!")
        return False
    
    debug_log(f"Targets found: {[t.name for t in targets]}")
    # Effects
    for effect in skill_data.get('effect', []):
        if effect['type'] == 'heal':
            amount_expr = effect['amount']
            # Check if this heal effect has its own target specification
            heal_targets = targets
            if effect.get('target') == 'self':
                heal_targets = [caster]
            elif effect.get('target') == 'ally':
                if 0 <= target_idx < len(party) and party[target_idx].hp > 0:
                    heal_targets = [party[target_idx]]
            elif effect.get('target') == 'all_allies':
                heal_targets = [c for c in party if c.hp > 0]
            
            # Apply Yakumo's skill_heal passive (only once per skill use)
            char_data = get_character_stats(caster.name)
            if char_data and 'passive_effects' in char_data:
                for passive in char_data['passive_effects']:
                    if passive.get('trigger') == 'skill_heal':
                        effect = passive.get('effect', {})
                        if effect.get('type') == 'heal_lowest_ally':
                            # Only trigger on Skill, not Ultimate or Stellar Ultimate
                            if 'Skill' in skill_name and 'Ultimate' not in skill_name:
                                # Find the ally with the lowest HP percentage
                                lowest_allies = []
                                lowest_hp_ratio = 1.0
                                
                                for ally in party:
                                    if ally.hp > 0 and ally != caster:
                                        hp_ratio = ally.hp / ally.max_hp
                                        if hp_ratio < lowest_hp_ratio:
                                            lowest_hp_ratio = hp_ratio
                                            lowest_allies = [ally]
                                        elif hp_ratio == lowest_hp_ratio:
                                            lowest_allies.append(ally)
                                
                                if lowest_allies:
                                    # Randomly select one if there's a tie
                                    import random
                                    selected_ally = random.choice(lowest_allies)
                                    bonus_heal = int(caster.atk * effect.get('value', 40) / 100)
                                    selected_ally.hp = min(selected_ally.max_hp, selected_ally.hp + bonus_heal)
                                    log_msg(f"{caster.name}'s passive heals {selected_ally.name} for {bonus_heal} HP!")
            
            for t in heal_targets:
                try:
                    amount = eval(amount_expr, {}, {'CASTER': caster, 'math': math})
                except Exception:
                    amount = 0
                
                # Apply ascension bonuses to healing (only for actual healing, not damage)
                if hasattr(caster, 'basic_skill_bonus') and caster.basic_skill_bonus > 0:
                    # Check if this is a basic attack or skill (not ultimate/stellar) AND it's actually healing
                    if ('Basic Attack' in skill_name or 'Skill' in skill_name) and effect['type'] == 'heal':
                        amount = int(amount * (1 + caster.basic_skill_bonus / 100))
                        debug_log(f"[DEBUG] Applied basic_skill_bonus: {caster.basic_skill_bonus}% to {skill_name} healing")
                
                if hasattr(caster, 'ultimate_bonus') and caster.ultimate_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate AND it's actually healing
                    if ('Ultimate' in skill_name or 'Stellar Ultimate' in skill_name) and effect['type'] == 'heal':
                        amount = int(amount * (1 + caster.ultimate_bonus / 100))
                        debug_log(f"[DEBUG] Applied ultimate_bonus: {caster.ultimate_bonus}% to {skill_name} healing")
                
                if hasattr(caster, 'healing_bonus') and caster.healing_bonus > 0:
                    amount = math.ceil(amount * (1 + caster.healing_bonus / 100))
                healing_bonus_effects = [e for e in t.effects if e.get('type') == 'healing_bonus']
                for bonus in healing_bonus_effects:
                    amount = math.ceil(amount * (1 + bonus.get('value', 0) / 100))
                
                # Apply healing debuff effects
                healing_debuff_effects = [e for e in t.effects if e.get('type') == 'healing_debuff']
                for debuff in healing_debuff_effects:
                    amount = math.ceil(amount * (1 - debuff.get('value', 0) / 100))
                # Apply character-specific healing passives
                char_data = get_character_stats(caster.name)
                if char_data and 'passive_effects' in char_data:
                    constants = get_game_constants()
                    for passive in char_data['passive_effects']:
                        if passive.get('trigger') == 'heal_ally_low_hp':
                            threshold = constants['passives']['hp_thresholds']['low_hp']
                            if hasattr(t, 'max_hp') and t.hp < t.max_hp * threshold:
                                effect = passive.get('effect', {})
                                if effect.get('type') == 'healing_bonus':
                                    bonus_multiplier = effect.get('value', 20) / 100
                                    amount = math.ceil(amount * (1 + bonus_multiplier))
                                    log_msg(f"{t.name} receives {effect.get('value', 20)}% bonus healing from {caster.name}'s passive!")
                t.hp += int(amount)
                if t.hp > t.max_hp:
                    t.hp = t.max_hp
                # Track healing done and received
                caster.total_healing_done += int(amount)
                if hasattr(t, 'total_healing_received'):
                    t.total_healing_received += int(amount)
                log_msg(f"{caster.name} heals {t.name} for {int(amount)} HP!")
        elif effect['type'] == 'self_damage':
            amount_expr = effect['amount']
            try:
                damage_amount = eval(amount_expr, {}, {'CASTER': caster, 'math': math})
                damage_amount = math.floor(damage_amount)  # Round down self-damage
            except Exception:
                damage_amount = 0
            
            # Check if Luca's HP is under 10% - if so, skip self-damage
            if caster.name == "Luca" and caster.hp <= caster.max_hp * 0.1:
                log_msg(f"{caster.name} is too low on HP to take self-damage!")
            else:
                old_hp = caster.hp
                caster.hp = max(1, caster.hp - damage_amount)  # Don't let self-damage kill the caster
                actual_damage = old_hp - caster.hp
                
                log_msg(f"{caster.name} takes {actual_damage} self-damage!")
        elif effect['type'] == 'healing_bonus':
            value = effect.get('value', 0)
            duration = effect.get('duration', 1)
            
            # Apply data-driven special effects
            skill_config = get_skill_config(skill_name)
            special_effects = skill_config.get('special_effects', {})
            
            # Check for duration bonus effects
            for effect_name, effect_config in special_effects.items():
                if effect_config.get('type') == 'duration_bonus':
                    if hasattr(caster, 'skip_ascension_5') and caster.skip_ascension_5:
                        duration += effect_config.get('bonus_duration', 0)
                        debug_log(f"[DEBUG] Applied {effect_name}: {effect_config.get('description', '')}")
            
            for t in targets:
                # Use data-driven effect source if configured
                source = f"{caster.name}_Stellar"
                effect_source = skill_config.get('effect_source')
                if effect_source:
                    source = effect_source
                t.effects.append({"type": "healing_bonus", "value": value, "duration": duration, "source": source})
                log_msg(f"{t.name} receives {value}% incoming healing bonus for {duration} turns from {caster.name}'s Stellar Ultimate!")
        elif effect['type'] == 'damage':
            amount_expr = effect['amount']
            debug_log(f"Processing damage effect: amount_expr={amount_expr}, targets={[t.name for t in targets]}")
            for t in targets:
                # Apply ascension bonuses to the multiplier in the expression
                modified_amount_expr = amount_expr
                
                # Apply ascension bonuses
                if hasattr(caster, 'basic_skill_bonus') and caster.basic_skill_bonus > 0:
                    # Check if this is a basic attack or skill (not ultimate/stellar)
                    if 'Basic Attack' in skill_name or 'Skill' in skill_name:
                        # Replace the multiplier in the expression (e.g., "1.0 * CASTER.atk" becomes "1.2 * CASTER.atk")
                        if "1.0 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.atk", f"{1.0 + caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "0.6 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("0.6 * CASTER.atk", f"{0.6 + 0.6 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "0.7 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("0.7 * CASTER.atk", f"{0.7 + 0.7 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "1.2 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.2 * CASTER.atk", f"{1.2 + 1.2 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "0.5 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("0.5 * CASTER.atk", f"{0.5 + 0.5 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "1.0 * CASTER.defense" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.defense", f"{1.0 + caster.basic_skill_bonus/100} * CASTER.defense")
                        elif "0.5 * CASTER.max_hp" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("0.5 * CASTER.max_hp", f"{0.5 + 0.5 * caster.basic_skill_bonus/100} * CASTER.max_hp")
                        debug_log(f"[DEBUG] Applied basic_skill_bonus: {caster.basic_skill_bonus}% to {skill_name}")
                
                # Apply ult_dmg_bonus (Ike's passive) FIRST

                if hasattr(caster, 'ult_dmg_bonus') and caster.ult_dmg_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        debug_log(f"[PASSIVE DEBUG] {caster.name} has ult_dmg_bonus: {caster.ult_dmg_bonus}% for {skill_name}")
                        debug_log(f"[PASSIVE DEBUG] Original amount_expr: {amount_expr}")
                        # Replace the multiplier in the expression
                        if "1.0 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.atk", f"{1.0 + caster.ult_dmg_bonus/100} * CASTER.atk")
                        elif "1.3 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.3 * CASTER.atk", f"{1.3 + 1.3 * caster.ult_dmg_bonus/100} * CASTER.atk")
                        elif "1.4 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.4 * CASTER.atk", f"{1.4 + 1.4 * caster.ult_dmg_bonus/100} * CASTER.atk")
                        elif "1.5 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.5 * CASTER.atk", f"{1.5 + 1.5 * caster.ult_dmg_bonus/100} * CASTER.atk")
                        elif "1.6 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.6 * CASTER.atk", f"{1.6 + 1.6 * caster.ult_dmg_bonus/100} * CASTER.atk")
                        elif "2.0 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("2.0 * CASTER.atk", f"{2.0 + 2.0 * caster.ult_dmg_bonus/100} * CASTER.atk")
                        elif "2.5 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("2.5 * CASTER.atk", f"{2.5 + 2.5 * caster.ult_dmg_bonus/100} * CASTER.atk")
                        debug_log(f"[PASSIVE DEBUG] Modified amount_expr: {modified_amount_expr}")
                        debug_log(f"[PASSIVE DEBUG] Applied ult_dmg_bonus: {caster.ult_dmg_bonus}% to {skill_name}")
                else:
                    debug_log(f"[PASSIVE DEBUG] {caster.name} has no ult_dmg_bonus or it's 0")
                
                # Apply ultimate_bonus (ascension) SECOND
                if hasattr(caster, 'ultimate_bonus') and caster.ultimate_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        # Replace the multiplier in the expression
                        if "1.0 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.atk", f"{1.0 + caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.3 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.3 * CASTER.atk", f"{1.3 + 1.3 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.4 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.4 * CASTER.atk", f"{1.4 + 1.4 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.5 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.5 * CASTER.atk", f"{1.5 + 1.5 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.6 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.6 * CASTER.atk", f"{1.6 + 1.6 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "2.0 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("2.0 * CASTER.atk", f"{2.0 + 2.0 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "2.5 * CASTER.atk" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("2.5 * CASTER.atk", f"{2.5 + 2.5 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.0 * CASTER.defense" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.defense", f"{1.0 + caster.ultimate_bonus/100} * CASTER.defense")
                        elif "1.45 * CASTER.defense" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.45 * CASTER.defense", f"{1.45 + 1.45 * caster.ultimate_bonus/100} * CASTER.defense")
                        elif "1.0 * CASTER.max_hp" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.max_hp", f"{1.0 + caster.ultimate_bonus/100} * CASTER.max_hp")
                        elif "1.5 * CASTER.max_hp" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.5 * CASTER.max_hp", f"{1.5 + 1.5 * caster.ultimate_bonus/100} * CASTER.max_hp")
                        debug_log(f"[DEBUG] Applied ultimate_bonus: {caster.ultimate_bonus}% to {skill_name}")
                
                # Apply Luca's missing HP bonus (ascension 3)
                if hasattr(caster, 'missing_hp_ult_bonus') and caster.missing_hp_ult_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        missing_hp = caster.max_hp - caster.hp
                        missing_hp_bonus = missing_hp * (caster.missing_hp_ult_bonus / 100)
                        # Add the missing HP bonus to the damage
                        if "1.0 * CASTER.max_hp" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.0 * CASTER.max_hp", f"1.0 * CASTER.max_hp + {missing_hp_bonus}")
                        elif "1.5 * CASTER.max_hp" in modified_amount_expr:
                            modified_amount_expr = modified_amount_expr.replace("1.5 * CASTER.max_hp", f"1.5 * CASTER.max_hp + {missing_hp_bonus}")
                        debug_log(f"[DEBUG] Applied missing_hp_ult_bonus: {missing_hp_bonus} to {skill_name}")
                
                try:
                    amount = eval(modified_amount_expr, {}, {'CASTER': caster, 'math': math})
                    debug_log(f"[PASSIVE DEBUG] eval result: {amount} from expression: {modified_amount_expr}")
                except Exception as e:
                    amount = 0
                    debug_log(f"[PASSIVE DEBUG] eval error: {e}")
                
                debug_log(f"[DEBUG] run_skill: {caster.name} damage effect on {t.name}, amount_expr={modified_amount_expr}, amount={amount}")
                final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(caster, t, math.ceil(amount), 1, 0)
                debug_log(f"[PASSIVE DEBUG] calculate_damage_with_crit input: base_damage={math.ceil(amount)}, final_dmg={final_dmg}")
                debug_log(f"[DEBUG] run_skill: {caster.name} calculated damage: {final_dmg} to {t.name}")
                old_hp = t.hp
                t.hp -= final_dmg
                if t.hp < 0: t.hp = 0
                
                # Process HP threshold passives for enemies after taking damage
                if t in enemies:
                    process_enemy_hp_threshold_passives(t)
                
                # Track character death if this is a party member
                if hasattr(t, 'name') and t in party:
                    track_character_death(t, character_deaths, character_revives)
                
                debug_log(f"[DEBUG] run_skill: {caster.name} dealt {final_dmg} to {t.name} (old_hp={old_hp} new_hp={t.hp})")
                type_indicator = get_type_effectiveness_indicator(caster, t)
                log_msg(f"{caster.name} deals {final_dmg} damage to {t.name}!{type_indicator}", is_crit=is_crit)
                
                # Remove bubble effect when character's HP decreases
                remove_bubble_effects_on_damage(t, old_hp, log_msg)
                
                # Check for Legend of Rebirth revive
                if t.hp <= 0 and hasattr(t, 'legend_rebirth') and t.legend_rebirth and not t.legend_rebirth_used:
                    revive_ratio = getattr(t, 'revive_hp_ratio', 0.5)
                    revive_hp = int(t.max_hp * revive_ratio)
                    t.hp = revive_hp
                    t.legend_rebirth_used = True
                    # Track character revive if this is a party member
                    if hasattr(t, 'name') and t in party:
                        track_character_death(t, character_deaths, character_revives)
                    log_msg(f"{t.name} is revived by Legend of Rebirth at {int(revive_ratio * 100)}% HP!")
                
                # Check for Luca's revival mechanic (ascension 5)
                if t.hp <= 0 and hasattr(t, 'revival_once') and t.revival_once and not getattr(t, 'revival_used', False):
                    t.hp = t.max_hp
                    t.energy = 0
                    t.stellar_charge = 0
                    t.revival_used = True
                    # Track character revive if this is a party member
                    if hasattr(t, 'name') and t in party:
                        track_character_death(t, character_deaths, character_revives)
                    log_msg(f"{t.name} is revived at max HP but loses all energy and stellar charge!")
                
                # Track damage dealt
                caster.total_damage_dealt += final_dmg
                if hasattr(t, "total_damage_taken"):
                    t.total_damage_taken += final_dmg
                if hasattr(t, "total_hp_lost"):
                    t.total_hp_lost += (old_hp - t.hp)
                
                # Handle enemy death for farming level
                if t in enemies and t.hp <= 0:
                    enemy_idx = enemies.index(t)
                    # Call handle_enemy_death to process special enemy death effects
                    if handle_enemy_death is not None:
                        handle_enemy_death(enemy_idx)
                    # Note: update_ui and show_battle_stats are not available in run_skill scope
                    # This will be handled by the calling function
        elif effect['type'] == 'shield':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            shield_targets = targets
            if effect.get('target') == 'all_allies':
                shield_targets = [c for c in party if c.hp > 0]
                # Calculate shield value for log (use first ally as reference)
                if isinstance(value, str):
                    try:
                        shield_val = eval(value, {}, {'CASTER': caster, 'math': math})
                    except Exception:
                        shield_val = 0
                else:
                    shield_val = value
                
                # Apply ascension bonuses to shield
                if hasattr(caster, 'basic_skill_bonus') and caster.basic_skill_bonus > 0:
                    if 'Basic Attack' in skill_name or 'Skill' in skill_name:
                        shield_val = int(shield_val * (1 + caster.basic_skill_bonus / 100))
                        debug_log(f"[DEBUG] Applied basic_skill_bonus: {caster.basic_skill_bonus}% to {skill_name} shield")
                
                if hasattr(caster, 'ultimate_bonus') and caster.ultimate_bonus > 0:
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        shield_val = int(shield_val * (1 + caster.ultimate_bonus / 100))
                        debug_log(f"[DEBUG] Applied ultimate_bonus: {caster.ultimate_bonus}% to {skill_name} shield")
                
                log_msg(f"{caster.name} shields the party for {int(shield_val)} HP!")
            for t in shield_targets:
                if isinstance(value, str):
                    # Apply ascension bonuses to the multiplier in the expression
                    modified_value = value
                
                # Apply ascension bonuses to shield
                if hasattr(caster, 'basic_skill_bonus') and caster.basic_skill_bonus > 0:
                    if 'Basic Attack' in skill_name or 'Skill' in skill_name:
                        # Replace the multiplier in the expression
                        if "1.0 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("1.0 * CASTER.atk", f"{1.0 + caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "0.7 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("0.7 * CASTER.atk", f"{0.7 + 0.7 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "1.2 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("1.2 * CASTER.atk", f"{1.2 + 1.2 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "0.5 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("0.5 * CASTER.atk", f"{0.5 + 0.5 * caster.basic_skill_bonus/100} * CASTER.atk")
                        elif "1.0 * CASTER.defense" in modified_value:
                            modified_value = modified_value.replace("1.0 * CASTER.defense", f"{1.0 + caster.basic_skill_bonus/100} * CASTER.defense")
                        elif "0.5 * CASTER.max_hp" in modified_value:
                            modified_value = modified_value.replace("0.5 * CASTER.max_hp", f"{0.5 + 0.5 * caster.basic_skill_bonus/100} * CASTER.max_hp")
                        debug_log(f"[DEBUG] Applied basic_skill_bonus: {caster.basic_skill_bonus}% to {skill_name} shield")
                
                if hasattr(caster, 'ultimate_bonus') and caster.ultimate_bonus > 0:
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        # Replace the multiplier in the expression
                        if "1.0 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("1.0 * CASTER.atk", f"{1.0 + caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.3 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("1.3 * CASTER.atk", f"{1.3 + 1.3 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.5 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("1.5 * CASTER.atk", f"{1.5 + 1.5 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "2.0 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("2.0 * CASTER.atk", f"{2.0 + 2.0 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "2.5 * CASTER.atk" in modified_value:
                            modified_value = modified_value.replace("2.5 * CASTER.atk", f"{2.5 + 2.5 * caster.ultimate_bonus/100} * CASTER.atk")
                        elif "1.0 * CASTER.defense" in modified_value:
                            modified_value = modified_value.replace("1.0 * CASTER.defense", f"{1.0 + caster.ultimate_bonus/100} * CASTER.defense")
                        elif "1.45 * CASTER.defense" in modified_value:
                            modified_value = modified_value.replace("1.45 * CASTER.defense", f"{1.45 + 1.45 * caster.ultimate_bonus/100} * CASTER.defense")
                        debug_log(f"[DEBUG] Applied ultimate_bonus: {caster.ultimate_bonus}% to {skill_name} shield")
                
                # Evaluate the shield value expression
                try:
                    shield_val = eval(modified_value, {}, {'CASTER': caster, 'math': math})
                except Exception:
                    shield_val = 0
                
                if not hasattr(t, 'shield'):
                    t.shield = 0
                t.shield += int(shield_val)
                # Apply shield with independent duration (no special Noel handling)
                t.effects.append({"type": "shield", "value": int(shield_val), "duration": duration, "source": f"{caster.name}_Ult"})
                
                # Apply Noel's ascension 5 bonus: debuff resist for allies
                if hasattr(caster, 'noel_ascension_5') and caster.noel_ascension_5 and ('Ultimate' in skill_name or 'Stellar Ultimate' in skill_name):
                    t.effects.append({"type": "debuff_resist", "value": 30, "duration": 3, "source": f"{caster.name}_Asc5", "noel_buff": True})
                    log_msg(f"{t.name} gains 30% debuff resist for 3 turns from Noel's ascension!")
                
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name} gains a shield of {int(shield_val)} for {duration} turns!")
        elif effect['type'] == 'def_buff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            buff_targets = targets
            if effect.get('target') == 'all_allies':
                buff_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members' defense is increased by {value}%!")
            for t in buff_targets:
                # Special handling for Noel's buffs - they last until the start of his next turn
                if caster.name == "Noel":
                    t.effects.append({"type": "def_buff", "value": value, "duration": duration, "source": f"{caster.name}_Ult", "is_percentage": True, "noel_buff": True})
                else:
                    t.effects.append({"type": "def_buff", "value": value, "duration": duration, "source": f"{caster.name}_Ult", "is_percentage": True})
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name}'s defense increases by {value}% for {duration} turns!")
        elif effect['type'] == 'atk_debuff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 3)
            debuff_targets = targets
            source = f"{caster.name}_Skill"
            if effect.get('target') == 'all_enemies':
                debuff_targets = [e for e in enemies if e.hp > 0]
                log_msg(f"All enemies' attack is decreased by {value}%!")
            for t in debuff_targets:
                # Apply Tighnari's debuff hit rate (increases chance of applying debuffs)
                debuff_hit_rate = 0
                if hasattr(caster, 'debuff_hit_rate'):
                    debuff_hit_rate = caster.debuff_hit_rate
                
                # Check for debuff resist (including base enemy debuff resist)
                debuff_resist = 0
                # Add base debuff resist for enemies
                if hasattr(t, 'base_debuff_resist'):
                    debuff_resist += t.base_debuff_resist
                    # Add character debuff resist attribute
                    if hasattr(t, 'debuff_resist'):
                        debuff_resist += t.debuff_resist
                # Add any additional debuff resist effects
                for eff in t.effects:
                    if eff.get('type') == 'debuff_resist':
                        debuff_resist += eff.get('value', 0)
                
                # Apply debuff resist (reduce chance of debuff being applied)
                if debuff_resist > 0:
                    resist_chance = random.randint(1, 100)
                    # Tighnari's debuff hit rate reduces the resist chance
                    effective_resist = max(0, debuff_resist - debuff_hit_rate)
                    if resist_chance <= effective_resist:
                        if effect.get('target') != 'all_enemies':
                            log_msg(f"{t.name} resists the attack debuff!")
                        else:
                            log_msg(f"Some enemies resist the attack debuff!")
                        continue
                
                t.effects.append({"type": "atk_debuff", "value": value, "duration": duration, "source": source})
                if effect.get('target') != 'all_enemies':
                    log_msg(f"{t.name}'s attack decreases by {value}% for {duration} turns!")
        elif effect['type'] == 'def_debuff':
            value = effect.get('value', 0)
            # Use correct duration: 2 for Skill/Ultimate, 3 for Stellar Ultimate
            duration = effect.get('duration', 2)
            debuff_targets = targets
            source = f"{caster.name}_Skill"
            if effect.get('target') == 'all_enemies':
                debuff_targets = [e for e in enemies if e.hp > 0]
                log_msg(f"All enemies' defense is decreased by {value}%!")
            if skill_name and 'Stellar Ultimate' in skill_name:
                source = f"{caster.name}_Stellar"
            for t in debuff_targets:
                # Check for effect immunity
                has_effect_immunity = any(eff.get('type') == 'effect_immunity' for eff in t.effects)
                if not has_effect_immunity:
                    # Apply Tighnari's debuff hit rate (increases chance of applying debuffs)
                    debuff_hit_rate = 0
                    if hasattr(caster, 'debuff_hit_rate'):
                        debuff_hit_rate = caster.debuff_hit_rate
                    
                    # Check for debuff resist (including base enemy debuff resist)
                    debuff_resist = 0
                    # Add base debuff resist for enemies
                    if hasattr(t, 'base_debuff_resist'):
                        debuff_resist += t.base_debuff_resist
                    # Add character debuff resist attribute
                    if hasattr(t, 'debuff_resist'):
                        debuff_resist += t.debuff_resist
                    # Add any additional debuff resist effects
                    for eff in t.effects:
                        if eff.get('type') == 'debuff_resist':
                            debuff_resist += eff.get('value', 0)
                    
                    # Apply debuff resist (reduce chance of debuff being applied)
                    if debuff_resist > 0:
                        resist_chance = random.randint(1, 100)
                        # Tighnari's debuff hit rate reduces the resist chance
                        effective_resist = max(0, debuff_resist - debuff_hit_rate)
                        if resist_chance <= effective_resist:
                            if effect.get('target') != 'all_enemies':
                                log_msg(f"{t.name} resists the defense debuff!")
                            else:
                                log_msg(f"Some enemies resist the defense debuff!")
                            continue
                    
                    # Check for existing DEF debuffs from the same source (Tighnari's ults shouldn't stack with themselves)
                    existing_def_debuffs = [eff for eff in t.effects if eff.get('type') == 'def_debuff' and eff.get('source') == source]
                    if existing_def_debuffs:
                        # Replace existing DEF debuff with new one (refresh duration)
                        for existing_eff in existing_def_debuffs:
                            t.effects.remove(existing_eff)
                    
                    t.effects.append({"type": "def_debuff", "value": value, "duration": duration, "source": source})
                    if effect.get('target') != 'all_enemies':
                        log_msg(f"{t.name}'s defense decreases by {value}% for {duration} turns!")
                else:
                    if effect.get('target') != 'all_enemies':
                        log_msg(f"{t.name} is immune to debuffs!")
                    else:
                        log_msg(f"Some enemies are immune to debuffs!")
        elif effect['type'] == 'damage_dealt_debuff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            max_stacks = effect.get('max_stacks', 1)
            debuff_targets = targets
            source = f"{caster.name}_Skill"
            if effect.get('target') == 'all_enemies':
                debuff_targets = [e for e in enemies if e.hp > 0]
                log_msg(f"All enemies deal {value}% less damage for {duration} turns!")
            for t in debuff_targets:
                # Check for effect immunity
                has_effect_immunity = any(eff.get('type') == 'effect_immunity' for eff in t.effects)
                debug_log(f"[DEBUG] {t.name} effect_immunity check: has_effect_immunity={has_effect_immunity}, effects={[eff.get('type') for eff in t.effects]}")
                if not has_effect_immunity:
                    # Apply Tighnari's debuff hit rate (increases chance of applying debuffs)
                    debuff_hit_rate = 0
                    if hasattr(caster, 'debuff_hit_rate'):
                        debuff_hit_rate = caster.debuff_hit_rate
                    
                    # Check for debuff resist (including base enemy debuff resist)
                    debuff_resist = 0
                    # Add base debuff resist for enemies
                    if hasattr(t, 'base_debuff_resist'):
                        debuff_resist += t.base_debuff_resist
                    # Add character debuff resist attribute
                    if hasattr(t, 'debuff_resist'):
                        debuff_resist += t.debuff_resist
                    # Add any additional debuff resist effects
                    for eff in t.effects:
                        if eff.get('type') == 'debuff_resist':
                            debuff_resist += eff.get('value', 0)
                    
                    # Apply debuff resist (reduce chance of debuff being applied)
                    if debuff_resist > 0:
                        resist_chance = random.randint(1, 100)
                        # Tighnari's debuff hit rate reduces the resist chance
                        effective_resist = max(0, debuff_resist - debuff_hit_rate)
                        if resist_chance <= effective_resist:
                            log_msg(f"{t.name} resists the damage debuff!")
                            continue
                    
                    # Check for existing stacks
                    existing_stacks = [eff for eff in t.effects if eff.get('type') == 'damage_dealt_debuff' and eff.get('source') == source]
                    if len(existing_stacks) < max_stacks:
                        t.effects.append({"type": "damage_dealt_debuff", "value": value, "duration": duration, "source": source})
                        if effect.get('target') != 'all_enemies':
                            log_msg(f"{t.name} deals {value}% less damage for {duration} turns!")
                else:
                    log_msg(f"{t.name} is immune to debuffs!")
        elif effect['type'] == 'crit_dmg_buff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            crit_targets = targets
            if effect.get('target') == 'all_allies':
                crit_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members' crit damage is increased by {value}%!")
            for t in crit_targets:
                # Check for existing crit_dmg_buff from Sunday and refresh if present
                found = False
                for eff in t.effects:
                    if eff.get('type') == 'crit_dmg_buff' and eff.get('source', '').startswith('Sunday'):
                        eff['duration'] = duration
                        eff['value'] = value
                        found = True
                        log_msg(f"{t.name}'s crit damage buff is refreshed for {duration} turns!")
                        break
                if not found:
                    t.effects.append({"type": "crit_dmg_buff", "value": value, "duration": duration, "source": f"{caster.name}_Ult"})
                    if effect.get('target') != 'all_allies':
                        log_msg(f"{t.name}'s crit damage increases by {value}% for {duration} turns!")
        elif effect['type'] == 'energy_restore':
            value = effect.get('value', 0)
            restore_targets = targets
            if effect.get('target') == 'all_allies':
                restore_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members gain {value} energy!")
            for t in restore_targets:
                gain_energy(t, value)
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name} gains {value} energy!")
        elif effect['type'] == 'stellar_charge_restore':
            value = effect.get('value', 0)
            restore_targets = targets
            if effect.get('target') == 'all_allies':
                restore_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members gain {value} stellar charge!")
            for t in restore_targets:
                gain_stellar_charge(t, value)
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name} gains {value} stellar charge!")