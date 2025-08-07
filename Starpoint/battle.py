import tkinter as tk
from tkinter import ttk
import random
import os
import json
from elements import element_system, ELEMENT_COLORS
import math
from battle_log import BattleLogger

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
            "sp_system": {
                "starting_sp": 5,
                "max_sp": 7,
                "basic_attack_sp_gain": 1,
                "skill_sp_cost": 1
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
    return True  # Dark mode is always enabled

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
            base_value = effect.get('value', 0)
            
            # Apply upgrade multiplier: each level adds 10% of original value
            upgrade_multiplier = 1 + (upgrade_level * 0.1)
            value = base_value * upgrade_multiplier
            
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
            elif effect_type == 'revive_once':
                character.legend_rebirth = True
                character.legend_rebirth_used = False
                # Apply upgrade scaling: base 40% to 80% at max level
                base_revive_ratio = 0.4  # 40% base
                upgrade_multiplier = 1 + (upgrade_level * 0.1)  # Each level adds 10%
                character.revive_hp_ratio = base_revive_ratio * upgrade_multiplier

def apply_character_ascension(character):
    """Apply character ascension effects based on ascension level."""
    unlocks = get_unlock_progress()
    character_ascensions = unlocks.get('character_ascensions', {})
    ascension_level = character_ascensions.get(character.name, 0)
    
    if ascension_level == 0:
        return
    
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
            # Get base HP from character data and apply all ascension bonuses
            char_data = get_character_stats(character.name)
            if char_data:
                base_hp = char_data.get('max_hp', character.max_hp)
                # Apply 1st ascension bonus first, then 3rd ascension bonus
                if ascension_level >= 1:
                    ascension_bonus = 1.10  # Default for rare characters
                    if character.name in ["Tighnari"]:
                        ascension_bonus = 1.15
                    elif character.name in ["Sunday", "Placeholder Primordial"]:
                        ascension_bonus = 1.20
                    base_hp = int(base_hp * ascension_bonus)
                # Apply 3rd ascension bonus
                character.max_hp = int(base_hp * 1.15)
            character.hp = character.max_hp
        elif character.name == "Noel":
            # Get base defense from character data and apply all ascension bonuses
            char_data = get_character_stats(character.name)
            if char_data:
                base_defense = char_data.get('defense', character.defense)
                # Apply 1st ascension bonus first, then 3rd ascension bonus
                if ascension_level >= 1:
                    ascension_bonus = 1.10  # Default for rare characters
                    if character.name in ["Tighnari"]:
                        ascension_bonus = 1.15
                    elif character.name in ["Sunday", "Placeholder Primordial"]:
                        ascension_bonus = 1.20
                    base_defense = int(base_defense * ascension_bonus)
                # Apply 3rd ascension bonus
                character.defense = int(base_defense * 1.15)
        elif character.name == "Nimrod":
            # Get base ATK from character data and apply all ascension bonuses
            char_data = get_character_stats(character.name)
            if char_data:
                base_atk = char_data.get('atk', character.atk)
                # Apply 1st ascension bonus first, then 3rd ascension bonus
                if ascension_level >= 1:
                    ascension_bonus = 1.10  # Default for rare characters
                    if character.name in ["Tighnari"]:
                        ascension_bonus = 1.15
                    elif character.name in ["Sunday", "Placeholder Primordial"]:
                        ascension_bonus = 1.20
                    base_atk = int(base_atk * ascension_bonus)
                # Apply 3rd ascension bonus
                character.atk = int(base_atk * 1.15)
        elif character.name == "Ike":
            # Get base ATK from character data and apply all ascension bonuses
            char_data = get_character_stats(character.name)
            if char_data:
                base_atk = char_data.get('atk', character.atk)
                # Apply 1st ascension bonus first, then 3rd ascension bonus
                if ascension_level >= 1:
                    ascension_bonus = 1.10  # Default for rare characters
                    if character.name in ["Tighnari"]:
                        ascension_bonus = 1.15
                    elif character.name in ["Sunday", "Placeholder Primordial"]:
                        ascension_bonus = 1.20
                    base_atk = int(base_atk * ascension_bonus)
                # Apply 3rd ascension bonus
                character.atk = int(base_atk * 1.15)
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
        elif trigger == 'skill_on_ally':
            # Only applies during skill use, skip here
            continue
        elif trigger == 'heal_ally_low_hp':
            # Only applies during healing, skip here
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
            if other_casters:
                for t in targets:
                    if not any(e.get('type') == effect['type'] and e.get('value') == effect.get('value') for e in t.effects):
                        new_effect = effect.copy()
                        new_effect['source'] = 'passive'
                        t.effects.append(new_effect)
            else:
                remove_effect_from(targets, effect['type'], effect.get('value'))
        # Add more triggers as needed
    
    # --- Tighnari's 5th ascension: All allies get 10% incoming healing bonus while in party ---
    # This is now handled in a separate function that processes all characters

def process_tighnari_ascension_5(party):
    """Process Tighnari's 5th ascension effect for all characters in the party."""
    # Check if Tighnari is in the party and has ascension 5
    tighnari_in_party = None
    for char in party:
        if char.name == "Tighnari" and char.hp > 0:
            tighnari_in_party = char
            break
    
    # Apply or remove healing bonus effects based on Tighnari's presence
    for ally in party:
        if ally.hp > 0:
            if tighnari_in_party and hasattr(tighnari_in_party, 'tighnari_ascension_5') and tighnari_in_party.tighnari_ascension_5:
                # Add healing bonus if not present
                if not any(e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5' for e in ally.effects):
                    ally.effects.append({
                        "type": "healing_bonus",
                        "value": 10,
                        "source": "Tighnari_Asc5",
                        "description": "10% incoming healing bonus from Tighnari's ascension"
                    })
    else:
                # Remove healing bonus effects if Tighnari is not in party or doesn't have ascension 5
                ally.effects = [e for e in ally.effects if not (e.get('type') == 'healing_bonus' and e.get('source') == 'Tighnari_Asc5')]

# --- Type effectiveness helpers ---
def get_type_multiplier(attacker, defender):
    return element_system.calculate_damage_multiplier(attacker, defender)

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

def calculate_final_damage(attacker, defender, base_damage, is_critical=False, crit_damage=50, log_msg=None, enemies_list=None, battle_flags=None):
    """Calculate final damage including defense, element interactions, and critical hits."""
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
    
    # Apply character elemental passives (vs_element and from_element)
    if hasattr(attacker, 'passive_effects'):
        for passive in attacker.passive_effects:
            if passive.get('trigger') == 'vs_element':
                target_element = passive.get('element')
                if hasattr(defender, 'element') and defender.element == target_element:
                    effect = passive.get('effect', {})
                    if effect.get('type') == 'dmg_bonus':
                        bonus = effect.get('value', 0)
                        base_damage = int(base_damage * (1 + bonus / 100))
                        if log_msg:
                            log_msg(f"{attacker.name}'s passive deals {bonus}% more damage to {target_element} enemies!")
    
    if hasattr(defender, 'passive_effects'):
        for passive in defender.passive_effects:
            if passive.get('trigger') == 'from_element':
                source_element = passive.get('element')
                if hasattr(attacker, 'element') and attacker.element == source_element:
                    effect = passive.get('effect', {})
                    if effect.get('type') == 'dr_buff':
                        dr_bonus = effect.get('value', 0)
                        # Apply DR bonus to defender
                        if not hasattr(defender, 'effects'):
                            defender.effects = []
                        defender.effects.append({
                            "type": "dr_buff",
                            "value": dr_bonus,
                            "source": "Elemental_Passive",
                            "description": f"DR increased by {dr_bonus}% from elemental passive"
                        })
                        if log_msg:
                            log_msg(f"{defender.name}'s passive reduces damage from {source_element} enemies by {dr_bonus}%!")
    
    # Apply ATK buff if present
    atk_buff = 0
    if hasattr(attacker, 'effects'):
        for effect in attacker.effects:
            if effect.get("type") == "atk_buff":
                atk_buff += effect.get("value", 0)
    
    if atk_buff > 0:
        base_damage = int(base_damage * (1 + atk_buff / 100))
    
    # Apply Magma Hurdler stone synergy damage reduction
    if hasattr(attacker, 'name') and attacker.name == 'Magma Hurdler' and enemies_list:
        # Count alive Stone Hurdlers in the enemy lineup
        alive_stone_hurdlers = [e for e in enemies_list if getattr(e, 'name', None) == 'Stone Hurdler' and e.hp > 0]
        stone_hurdler_count = len(alive_stone_hurdlers)
        if stone_hurdler_count > 0:
            damage_reduction = min(25 * stone_hurdler_count, 100)
            base_damage = int(base_damage * (1 - damage_reduction / 100))
    
    # Apply defense reduction
    defense_reduction = calculate_defense_reduction(defender)
    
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
    
    # Always apply DR (damage reduction) for all enemies
    dr = get_total_dr(defender)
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
    
    # Apply Bubble Beast water protection if active
    if hasattr(defender, 'element') and defender.element == 'Water' and hasattr(defender, 'name') and defender.name != 'Bubble Beast':
        # Check if water protection is active using battle_flags
        if battle_flags and battle_flags.get('water_protection_active', False):
            # Apply 90% damage reduction
            final_damage = int(final_damage * 0.1)  # 10% of original damage
            if log_msg:
                log_msg(f"{defender.name} takes reduced damage due to Bubble Beast's water protection!")
    
    # Apply bubble damage immunity if active
    if hasattr(defender, 'effects'):
        bubble_effect = next((eff for eff in defender.effects if eff.get('type') == 'bubble'), None)
        if bubble_effect:
            # Bubble provides complete damage immunity
            final_damage = 0
    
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
        absorbed = 0
        remaining_damage = damage
        
        # Process shield effects in order (FIFO - first applied shields are consumed first)
        for effect in target.effects[:]:
            if effect.get('type') == 'shield' and effect.get('value', 0) > 0:
                shield_value = effect.get('value', 0)
                if shield_value >= remaining_damage:
                    # This shield absorbs all remaining damage
                    effect['value'] = shield_value - remaining_damage
                    absorbed += remaining_damage
                    remaining_damage = 0
                    break
                else:
                    # This shield is completely consumed
                    absorbed += shield_value
                    remaining_damage -= shield_value
                    target.effects.remove(effect)
        
        # Update total shield value
        target.shield = sum(eff.get('value', 0) for eff in target.effects if eff.get('type') == 'shield')
        
        return absorbed, remaining_damage
    else:
        return 0, damage

def calculate_damage_with_crit(attacker, defender, base_damage, multiplier, reduction, enemies_list=None, battle_flags=None):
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
    final_damage, element_multiplier = calculate_final_damage(attacker, defender, base_damage, is_crit, enemies_list=enemies_list, battle_flags=battle_flags)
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
        self.shield = 0  # Shield HP that absorbs damage
        # Stellar charge system
        self.max_stellar_charge = data.get('max_stellar_charge', 100)
        self.stellar_charge = 0
        # New stats
        self.energy_gain_bonus = data.get('energy_gain_bonus', 0)
        self.stellar_charge_gain_bonus = data.get('stellar_charge_gain_bonus', 0)
        self.debuff_hit_rate = data.get('debuff_hit_rate', 0)
        self.debuff_resist = data.get('debuff_resist', 0)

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

def start_battle(party_names, enemy_names, content_frame, level=None):
    global stellar_labels
    # Setup battle state
    stellar_labels = []
    party = [BattleCharacter(get_character_stats(name)) for name in party_names if get_character_stats(name)]
    if not party:
        from ui import show_party_menu
        show_party_menu(content_frame)
        return
    enemies = [BattleEnemy(get_enemy_stats(name)) for name in enemy_names if get_enemy_stats(name)]
    
    # Load and apply artifacts
    equipped_artifacts = get_equipped_artifacts()
    for char in party:
        if char.name in equipped_artifacts:
            char.equipped_artifact = equipped_artifacts[char.name]
            apply_artifact_effects(char, char.equipped_artifact)
        
        # Apply character ascension effects
        apply_character_ascension(char)
    
    # Load SP system constants
    constants = get_game_constants()
    sp_config = constants.get('sp_system', {})
    sp = [sp_config.get('starting_sp', 3)]  # Use list to make it mutable in nested functions
    turn = [0]  # index of current character
    phase = ["player"]  # 'player' or 'enemy'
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
    
    # Wave system tracking
    current_wave = [1]  # Current wave number (1-indexed)
    total_waves = [1]  # Total number of waves
    if level and 'waves' in level:
        total_waves[0] = len(level['waves'])
    
    # --- Apply Magma Hurdler stone synergy passive at battle start ---
    # (Removed hardcoded logic; now handled by process_enemy_synergy_passives)
    process_enemy_synergy_passives(enemies)

    # --- Apply Frost Crawler hail effect at battle start ---
    battle_flags = {}
    process_enemy_battle_start_passives(enemies, battle_flags, level, enemy_names)
    
    # Process character battle start passives
    process_character_battle_start_passives(party, enemies)

    # Battle log with better styling and scrollbar
    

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
            enemy_text = f"{e.name}\n{e.hp}/{e.max_hp} HP"
            element_color = ELEMENT_COLORS.get(e.element, "#e67e22")  # Default to orange if element not found
            enemy_labels[i].config(text=enemy_text, fg=element_color)
        sp_label.config(text=f"{sp[0]}/5")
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
        process_passives(char, party, enemies)
        # Process Tighnari's ascension 5 effect for all characters
        process_tighnari_ascension_5(party)
        # Process data-driven HP threshold passives for enemies
        if hasattr(char, 'is_enemy') and char.is_enemy:
            process_enemy_hp_threshold_passives(char)
        # Process hail effect (Frost Crawler) - only for party members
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
                hp_lost = old_hp - char.hp
                if hasattr(char, 'total_hp_lost'):
                    char.total_hp_lost += hp_lost
                log_msg(f"{char.name} takes {final_hail} damage from hail after defense!")
        # Process shield effects
        for effect in char.effects[:]:
            if effect["type"] == "shield":
                if isinstance(effect["duration"], int):
                    effect["duration"] -= 1
                    if effect["duration"] <= 0:
                        char.effects.remove(effect)
                        # Recalculate total shield value after removing expired shield
                        char.shield = sum(eff.get('value', 0) for eff in char.effects if eff.get('type') == 'shield')
        # If they were frozen last turn and just thawed, skip their action this turn
        if any(effect["type"] == "freeze" and effect["duration"] == 1 for effect in char.effects):
            log_msg(f"{char.name} is still recovering from being frozen and skips their turn!")
            return 'skip_turn'
        
        # Check if character is bubbled and skip their turn
        if any(effect["type"] == "bubble" for effect in char.effects):
            log_msg(f"{char.name} is bubbled and cannot act this turn!")
            return 'skip_turn'
    
    def process_effects_end_of_turn(char):
        """Process effects for a specific character at the end of their turn."""
        # Decrease duration of all effects by 1
        for effect in char.effects[:]:
            # Only decrement and remove effects that have a duration and are not Drill Worm's burrow DR buff
            if effect.get("type") == "dr_buff" and effect.get("source") == "Drill_Worm_Burrow":
                continue  # Do not decrement or remove; handled on emergence
            if "duration" in effect and isinstance(effect["duration"], int):
                effect["duration"] -= 1
                if effect["duration"] <= 0:
                    char.effects.remove(effect)
                    if effect["type"] == "freeze":
                        log_msg(f"{char.name} is no longer frozen!")
                    elif effect["type"] == "def_debuff":
                        value = effect.get("value", 0)
                        log_msg(f"{char.name}'s {value}% defense debuff has expired!")
                    elif effect["type"] == "taunt":
                        char.taunt = False
                        char.dr = 0
                        log_msg(f"{char.name}'s taunt has expired!")
                    elif effect["type"] == "def_buff":
                        value = effect.get("value", 0)
                        log_msg(f"{char.name}'s {value}% defense buff has expired!")
                    elif effect["type"] == "crit_dmg_buff":
                        value = effect.get("value", 0)
                        log_msg(f"{char.name}'s {value}% crit damage buff has expired!")
                    elif effect["type"] == "healing_bonus":
                        value = effect.get("value", 0)
                        log_msg(f"{char.name}'s {value}% healing bonus has expired!")
                    elif effect["type"] == "atk_buff":
                        value = effect.get("value", 0)
                        log_msg(f"{char.name}'s {value}% attack buff has expired!")
                    elif effect["type"] == "bubble":
                        log_msg(f"{char.name} is no longer bubbled!")
                    elif effect["type"] == "shield":
                        # Recalculate total shield value after removing expired shield
                        char.shield = sum(eff.get('value', 0) for eff in char.effects if eff.get('type') == 'shield')

    def next_turn():
        # Check win/lose
        if all(c.hp <= 0 for c in party):
            log_msg("Defeat! All party members have fallen.")
            from ui import show_level_selector
            content_frame.after(2000, lambda: show_level_selector(content_frame))
            return
        
        # Check victory condition
        if all(e.hp <= 0 for e in enemies):
            # Check if this is a multi-wave level and if there are more waves
            if level and 'waves' in level and current_wave[0] < total_waves[0]:
                # Wave completed, start next wave
                current_wave[0] += 1
                next_wave_enemies = level['waves'][current_wave[0] - 1]['enemies']
                
                log_msg("WAVE 1 COMPLETED, STARTING WAVE 2")
                
                # Create new enemies for the next wave
                enemies.clear()
                for enemy_name in next_wave_enemies:
                    enemy_stats = get_enemy_stats(enemy_name)
                    if enemy_stats:
                        enemies.append(BattleEnemy(enemy_stats))
                
                # Re-apply enemy synergy passives for new wave
                process_enemy_synergy_passives(enemies)
                
                # Re-apply battle start passives for new wave
                process_enemy_battle_start_passives(enemies, battle_flags, level, next_wave_enemies)
                
                # Re-apply character battle start passives for new wave
                process_character_battle_start_passives(party, enemies)
                
                # Reset turn to player phase
                phase[0] = "player"
                player_turns_taken[0] = 1
                # Find next living player
                for i, c in enumerate(party):
                    if c.hp > 0:
                        turn[0] = i
                        break
                
                update_ui()
                log_msg(f"{party[turn[0]].name}'s turn!")
                
                # Process effects at the start of the current player's turn
                current_player = party[turn[0]]
                skip = process_effects_for_character(current_player)
                frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                if frozen_effect or skip == 'skip_turn':
                    log_msg(f"{current_player.name} cannot act this turn!")
                    next_turn()
                    return
                return
            else:
                # All waves completed, victory!
                log_msg("Victory! All enemies have been defeated!")
                # Create battle data for star calculation
                battle_data = {
                    'character_deaths': character_deaths,
                    'character_revives': character_revives
                }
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
                    log_msg("Enemy turn!")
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
                        log_msg(f"{party[turn[0]].name}'s turn!")
                        # Process effects at the start of the current player's turn
                        current_player = party[turn[0]]
                        skip = process_effects_for_character(current_player)
                        frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                        if frozen_effect or skip == 'skip_turn':
                            log_msg(f"{current_player.name} cannot act this turn!")
                            next_turn()
                            return
                        return
                    next_turn()
                    return
                current_player = party[turn[0]]
                skip = process_effects_for_character(current_player)
                frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                if frozen_effect or skip == 'skip_turn':
                    log_msg(f"{current_player.name} cannot act this turn!")
                    next_turn()
                    return
                update_ui()
                log_msg(f"{party[turn[0]].name}'s turn!")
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
                update_ui()
                log_msg("Enemies turn!")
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
                    log_msg(f"{party[turn[0]].name}'s turn!")
                    # Process effects at the start of the current player's turn
                    current_player = party[turn[0]]
                    skip = process_effects_for_character(current_player)
                    frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                    if frozen_effect or skip == 'skip_turn':
                        log_msg(f"{current_player.name} cannot act this turn!")
                        next_turn()
                        return
                    return
                next_turn()
                return
            # Process effects at the start of the current player's turn
            current_player = party[turn[0]]
            skip = process_effects_for_character(current_player)
            frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
            if frozen_effect or skip == 'skip_turn':
                log_msg(f"{current_player.name} cannot act this turn!")
                next_turn()
                return
            update_ui()
            log_msg(f"{party[turn[0]].name}'s turn!")
        else:
            # --- Update Magma Hurdler stone synergy effects at the start of every enemy phase ---
            for enemy in enemies:
                if getattr(enemy, 'name', None) == 'Magma Hurdler':
                    alive_stone_hurdlers = [e for e in enemies if getattr(e, 'name', None) == 'Stone Hurdler' and e.hp > 0]
                    stone_hurdler_count = len(alive_stone_hurdlers)
                    # Remove any existing stone synergy effects
                    if hasattr(enemy, 'effects'):
                        enemy.effects = [eff for eff in enemy.effects if not (eff.get('source') == 'Stone_Synergy')]
                    # Apply new effects if any Stone Hurdlers are alive
                    if stone_hurdler_count > 0:
                        dr_val = min(25 * stone_hurdler_count, 100)
                        damage_reduction = min(25 * stone_hurdler_count, 100)
                        if hasattr(enemy, 'effects'):
                            enemy.effects.append({"type": "dr_buff", "value": dr_val, "source": "Stone_Synergy"})
                            enemy.effects.append({"type": "damage_dealt_debuff", "value": damage_reduction, "source": "Stone_Synergy"})
            # --- Update synergy effects for all enemies at the start of every enemy phase ---
            process_enemy_synergy_passives(enemies)
            # Enemy phase: each living enemy acts in sequence
            living_enemies = [e for e in enemies if e.hp > 0]
            def enemy_turn(idx=0):
                if idx >= len(living_enemies):
                    # All enemies have acted, switch back to player phase
                    phase[0] = "player"
                    # Find next living player
                    for i, c in enumerate(party):
                        if c.hp > 0:
                            turn[0] = i
                            break
                    player_turns_taken[0] = 1
                    update_ui()
                    log_msg(f"{party[turn[0]].name}'s turn!")
                    # Process effects at the start of the current player's turn
                    current_player = party[turn[0]]
                    skip = process_effects_for_character(current_player)
                    frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                    if frozen_effect or skip == 'skip_turn':
                        log_msg(f"{current_player.name} cannot act this turn!")
                        next_turn()
                        return
                    return
                enemy = living_enemies[idx]
                beh = behavior_data.get(enemy.name, {})
                state = enemy_ai_states.get(enemy, {})
                def delayed_next():
                    # Process enemy effects at the end of the turn
                    process_effects_end_of_turn(enemy)
                    content_frame.after(300, lambda: enemy_turn(idx+1))
                run_enemy_ai(enemy, beh, state, party, enemies, log_msg, update_ui, content_frame, idx, next_enemy_turn=delayed_next, character_deaths=character_deaths, character_revives=character_revives, battle_flags=battle_flags)
            enemy_turn(0)
            return

    def show_battle_stats(party, enemies, content_frame, level=None, battle_data=None):
        """Display battle statistics after victory."""
        # Check for dark mode
        dark_mode = get_dark_mode_setting()
        
        # Update unlock progress if this was a level completion
        if level is not None:
            try:
                import os
                import json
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
                    # Always keep the highest stars achieved
                    if stars_earned > prev_stars:
                        stars_per_level[str(level_id)] = stars_earned
                        unlocks['stars_per_level'] = stars_per_level
                    # Mark as completed
                    if str(level_id) not in unlocks.get('completed_levels', []):
                        unlocks.setdefault('completed_levels', []).append(str(level_id))
                    # Remove level_stars if present (cleanup)
                    if 'level_stars' in unlocks:
                        del unlocks['level_stars']
                    

                with open(unlock_path, 'w', encoding='utf-8') as f:
                    json.dump(unlocks, f, indent=2)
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
                from ui import award_shards
                shards_earned = award_shards(level.get('id'), stars_earned)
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
        
        # Return to level selector button
        return_btn = tk.Button(main_frame, text="Return to Level Selector", 
                              command=lambda: __import__('ui').show_level_selector(content_frame), font=("Arial", 16),
                              bg="#333" if dark_mode else "#3498db", fg="white", relief="raised", borderwidth=3)
        return_btn.pack(pady=40)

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
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
                # Gain energy and SP from basic attack
                gain_energy_and_stellar(c, constants['battle'].get('basic_attack_energy_gain', 20), battle_flags)
                if hasattr(c, 'stellar_charge'):
                    c.stellar_charge += constants['battle'].get('basic_attack_stellar_gain', 0)
                    if c.stellar_charge > c.max_stellar_charge:
                        c.stellar_charge = c.max_stellar_charge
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
            gain_energy_and_stellar(c, constants['battle'].get('skill_energy_gain', 40), battle_flags)
            if hasattr(c, 'stellar_charge'):
                c.stellar_charge += constants['battle'].get('skill_stellar_gain', 0)
                if c.stellar_charge > c.max_stellar_charge:
                    c.stellar_charge = c.max_stellar_charge
            # Targeting logic for skills
            if target_type.get() == "self":
                # Self-targeting: use the current character's index
                idx = turn[0]
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            elif target_type.get() == "ally":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            elif target_type.get() == "enemy":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            else:
                skill_success = run_skill(action, c, party, enemies, -1, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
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
            if c.energy < energy_cost:
                log_msg(f"{c.name} doesn't have enough energy! Need {energy_cost}, have {c.energy}.")
                return
            c.energy -= energy_cost
            # Targeting logic for ultimates
            if target_type.get() == "self":
                # Self-targeting: use the current character's index
                idx = turn[0]
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            elif target_type.get() == "ally":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            elif target_type.get() == "enemy":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            else:
                skill_success = run_skill(action, c, party, enemies, -1, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            # Gain energy/stellar from ultimate
            gain_energy_and_stellar(c, constants['battle'].get('ultimate_energy_gain', 0), battle_flags)
            if hasattr(c, 'stellar_charge'):
                c.stellar_charge += constants['battle'].get('ultimate_stellar_gain', 0)
                if c.stellar_charge > c.max_stellar_charge:
                    c.stellar_charge = c.max_stellar_charge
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
                # Get energy cost from ultimate (same as regular ultimate)
                energy_cost = char_data['skill_selection'].get('ultimate', {}).get('energy_cost', 100)
            else:
                # Fallback: get from skills.json
                with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
                    skills_data = json.load(f)
                skill_data = next((s for s in skills_data if s['name'] == action), None)
                if not skill_data or 'cost' not in skill_data or 'stellar_charge' not in skill_data['cost']:
                    log_msg(f"{action} does not have a valid stellar charge cost!")
                    return
                stellar_cost = skill_data['cost']['stellar_charge']
                energy_cost = 100  # fallback energy cost
            
            # Check both stellar charge and energy
            if c.stellar_charge < stellar_cost:
                log_msg(f"{c.name} doesn't have enough Stellar Charge! Need {stellar_cost}, have {c.stellar_charge}.")
                return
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
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            elif target_type.get() == "ally":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
                # Special: Sunday's Stellar Ultimate restores 20 stellar charge to the target
                if c.name == "Sunday" and skill_success and 0 <= idx < len(party):
                    target = party[idx]
                    target.stellar_charge += 20
                    if target.stellar_charge > target.max_stellar_charge:
                        target.stellar_charge = target.max_stellar_charge
                    log_msg(f"{target.name} gains 20 Stellar Charge from Sunday's Stellar Ultimate!")
            elif target_type.get() == "enemy":
                idx = target_idx.get()
                skill_success = run_skill(action, c, party, enemies, idx, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            else:
                skill_success = run_skill(action, c, party, enemies, -1, log_msg, character_deaths, character_revives, battle_flags)
                if not skill_success:
                    return
            # Gain energy/stellar from stellar ultimate
            gain_energy_and_stellar(c, constants['battle'].get('stellar_ultimate_energy_gain', 0), battle_flags)
            if hasattr(c, 'stellar_charge'):
                c.stellar_charge += constants['battle'].get('stellar_ultimate_stellar_gain', 0)
                if c.stellar_charge > c.max_stellar_charge:
                    c.stellar_charge = c.max_stellar_charge
            # Process effects at the end of the turn
            process_effects_end_of_turn(c)
            update_ui()
            next_turn()
            return
        # Check for defeat immediately after action
        if all(c.hp <= 0 for c in party):
            log_msg("Defeat! All party members have fallen.")
            from ui import show_level_selector
            content_frame.after(2000, lambda: show_level_selector(content_frame))
            return
        
        # Reset selected action after execution
        # (already done at the top)
        living_players = [c for c in party if c.hp > 0]
        if len(living_players) == 1:
            phase[0] = "enemy"
            player_turns_taken[0] = 1
            update_ui()
            log_msg("Enemy turn!")
            if all(e.hp <= 0 for e in enemies):
                phase[0] = "player"
                for i, c in enumerate(party):
                    if c.hp > 0:
                        turn[0] = i
                        break
                player_turns_taken[0] = 1
                update_ui()
                log_msg(f"{party[turn[0]].name}'s turn!")
                current_player = party[turn[0]]
                skip = process_effects_for_character(current_player)
                frozen_effect = next((eff for eff in current_player.effects if eff["type"] == "freeze"), None)
                if frozen_effect or skip == 'skip_turn':
                    log_msg(f"{current_player.name} cannot act this turn!")
                    next_turn()
                    return
                return
            next_turn()
            return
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
    
    # Left side - Party section (black in dark mode)
    party_bg = "black" if dark_mode else "#ecf0f1"  # Black for party
    left_frame = tk.Frame(main_content, bg=party_bg, relief="groove", borderwidth=2)
    left_frame.pack(side="left", fill="y", padx=(0, 5))
    
    tk.Label(left_frame, text="PARTY", font=("Arial", 12, "bold"), 
             bg=party_bg, fg="white" if dark_mode else "#2c3e50").pack(pady=5)
    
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
        if not action or action not in ["Basic Attack", "Skip's Skill", "Noel's Skill", "Nimrod's Skill", "Ike's Skill", "Tighnari's Skill", "Sunday's Skill", "Skill", "Sunday's Ultimate", "Skip's Ultimate", "Noel's Ultimate", "Nimrod's Ultimate", "Ike's Ultimate", "Tighnari's Ultimate", "Ultimate", "Sunday's Stellar Ultimate", "Skip's Stellar Ultimate", "Noel's Stellar Ultimate", "Nimrod's Stellar Ultimate", "Ike's Stellar Ultimate", "Tighnari's Stellar Ultimate", "Stellar", f"{party[turn[0]].name}'s Stellar Ultimate"]:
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
        
        # Import element icon manager
        from element_icons import element_icon_manager
        
        # Create character info with element icon
        char_name_frame = tk.Frame(char_info_frame, bg=party_bg)
        char_name_frame.pack(side="left", padx=(0, 5))
        
        # Add element icon
        element_icon = element_icon_manager.get_element_icon(c.element)
        if element_icon:
            icon_label = tk.Label(char_name_frame, image=element_icon, bg=party_bg)
            icon_label.pack(side="left")
            icon_label.image = element_icon  # Keep a reference
        
        # Character name and HP text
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
        # Use character-specific max energy if available, otherwise fallback to global constant
        char_data = get_character_stats(c.name)
        if char_data and 'max_energy' in char_data:
            max_energy = char_data['max_energy']
        else:
            constants = get_game_constants()
            max_energy = constants['battle']['max_energy']
        
        # Create a horizontal frame for energy and stellar charge
        resource_frame = tk.Frame(char_frame, bg=party_bg)
        resource_frame.pack(pady=1)
        
        # Energy display
        energy_text = f"{c.energy}/{max_energy}"
        energy_lbl = tk.Label(resource_frame, text=energy_text, font=("Arial", 9), 
                             bg=party_bg, fg="#27ae60")
        energy_lbl.pack(side="left", padx=(0, 10))
        energy_labels.append(energy_lbl)
        
        # Stellar charge display
        stellar_text = f"{c.stellar_charge}/{c.max_stellar_charge}"
        stellar_lbl = tk.Label(resource_frame, text=stellar_text, font=("Arial", 9), 
                              bg=party_bg, fg="#a259e6")  # purple
        stellar_lbl.pack(side="left")
        stellar_labels.append(stellar_lbl)
    
    # Right side - Enemies section (black in dark mode)
    enemy_bg = "black" if dark_mode else "#fdf2e9"  # Black for enemies
    right_frame = tk.Frame(main_content, bg=enemy_bg, relief="groove", borderwidth=2)
    right_frame.pack(side="right", fill="y", padx=(5, 0))
    
    tk.Label(right_frame, text="ENEMIES", font=("Arial", 12, "bold"), 
             bg=enemy_bg, fg="white" if dark_mode else "#e67e22").pack(pady=5)
    
    # Enemy stats with better spacing for up to 5 enemies
    enemy_stats_frame = tk.Frame(right_frame, bg=enemy_bg)
    enemy_stats_frame.pack(fill="x", padx=10, pady=5)
    
    enemy_labels = []
    
    def select_enemy_target(idx):
        if not party:
            return
        global drill_worm_state
        action = selected_action.get()
        if not action or action not in ["Basic Attack", "Skip's Skill", "Noel's Skill", "Nimrod's Skill", "Ike's Skill", "Tighnari's Skill", "Sunday's Skill", "Skill", "Sunday's Ultimate", "Skip's Ultimate", "Noel's Ultimate", "Nimrod's Ultimate", "Ike's Ultimate", "Tighnari's Ultimate", "Ultimate", "Sunday's Stellar Ultimate", "Skip's Stellar Ultimate", "Noel's Stellar Ultimate", "Nimrod's Stellar Ultimate", "Ike's Stellar Ultimate", "Tighnari's Stellar Ultimate", "Stellar", f"{party[turn[0]].name}'s Stellar Ultimate"]:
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
        # global drill_worm_state  # Removed invalid global statement from loop
        enemy_char_frame = tk.Frame(enemy_stats_frame, bg=enemy_bg, relief="flat", borderwidth=1)
        enemy_char_frame.pack(fill="x", pady=2)
        
        # Enemy name and HP (clickable) with stats button
        enemy_info_frame = tk.Frame(enemy_char_frame, bg=enemy_bg)
        enemy_info_frame.pack(pady=2)
        
        # Import element icon manager
        from element_icons import element_icon_manager
        
        # Create enemy info with element icon
        enemy_name_frame = tk.Frame(enemy_info_frame, bg=enemy_bg)
        enemy_name_frame.pack(side="left", padx=(0, 5))
        
        # Add element icon
        element_icon = element_icon_manager.get_element_icon(e.element)
        if element_icon:
            icon_label = tk.Label(enemy_name_frame, image=element_icon, bg=enemy_bg)
            icon_label.pack(side="left")
            icon_label.image = element_icon  # Keep a reference
        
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
                                   command=lambda enemy=e: show_character_stats(enemy, True))
        enemy_stats_btn.pack(side="right")
        
        # Add hover functionality for enemy targeting
        def on_enemy_hover_enter(event, idx=i):
            nonlocal target_selection_label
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
            else:
                target_selection_label.config(text="Select an ability first")
        
        enemy_lbl.bind("<Button-1>", lambda e_, idx=i: select_enemy_target(idx))
        enemy_lbl.bind("<Enter>", on_enemy_hover_enter)
        enemy_lbl.bind("<Leave>", on_enemy_hover_leave)
        enemy_labels.append(enemy_lbl)
    
    # Center - Battle log and controls
    center_frame = tk.Frame(main_content, bg="#f0f0f0")
    center_frame.pack(side="left", fill="both", expand=True, padx=5)

    # SP display on party side
    sp_frame = tk.Frame(left_frame, bg=party_bg, relief="groove", borderwidth=2)
    sp_frame.pack(fill="x", padx=10, pady=5)
    sp_title = tk.Label(sp_frame, text="SP", font=("Arial", 12, "bold"), 
             bg=party_bg, fg="white" if dark_mode else "#2c3e50")
    sp_title.pack(pady=2)
    
    sp_label = tk.Label(sp_frame, text=f"{sp[0]}/5", font=("Arial", 14, "bold"), 
                        bg=party_bg, fg="#27ae60")
    sp_label.pack(pady=5)

    # Action selection with better styling
    action_frame = tk.Frame(center_frame, bg="#34495e", relief="raised", borderwidth=2)
    action_frame.pack(fill="x", pady=5)
    tk.Label(action_frame, text="ACTIONS", font=("Arial", 12, "bold"), 
             fg="white", bg="#34495e").pack(pady=2)
    
    action_buttons_frame = tk.Frame(action_frame, bg="#34495e")
    action_buttons_frame.pack(fill="x", padx=10, pady=5)

    # Target selection label (must be defined before any function that uses it)
    target_selection_label = tk.Label(action_frame, text="Select an ability first", 
                                     bg="#34495e", fg="white", font=("Arial", 10, "bold"))
    target_selection_label.pack(pady=5)

    # Initialize the battle logger (create log widget first)
    log_frame = tk.Frame(center_frame, bg="#f0f0f0" if not dark_mode else "black")
    log_scrollbar = tk.Scrollbar(log_frame, orient="vertical")
    log_scrollbar.pack(side="right", fill="y")
    if dark_mode:
        log_scrollbar.configure(bg="#333")
    log = tk.Text(
        log_frame, height=18, width=60, state="disabled", 
        bg="#f8f8f8" if not dark_mode else "black", 
        fg="#222" if not dark_mode else "white",
        font=("Consolas", 10), wrap="word", yscrollcommand=log_scrollbar.set
    )
    log.pack(side="left", fill="both", expand=True)
    log_scrollbar.config(command=log.yview)

    # Initialize the battle logger
    logger = BattleLogger(log, debug_mode_getter=lambda: DEBUG_MODE[0])
    # Set character data for element-based turn message colors
    logger.set_characters(party)
    log_msg = logger.log_msg
    debug_log = logger.debug_log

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
                                         bg="#9b59b6", fg="black", font=("Arial", 10, "bold"))
    action_buttons['Stellar'].pack(side="left", padx=3)
    
    # Hotkey functionality
    def load_hotkeys():
        try:
            with open('data/settings.json', 'r') as f:
                settings = json.load(f)
                return settings.get('hotkeys', {
                    'basic_attack': 'q',
                    'skill': 'w',
                    'ultimate': 'e',
                    'stellar_ultimate': 'r'
                })
        except:
            return {
                'basic_attack': 'q',
                'skill': 'w',
                'ultimate': 'e',
                'stellar_ultimate': 'r'
            }
    
    def handle_hotkey(event):
        hotkeys = load_hotkeys()
        key = event.keysym.lower()
        
        # Handle action hotkeys
        if key == hotkeys.get('basic_attack', 'q'):
            select_action("Basic")
        elif key == hotkeys.get('skill', 'w'):
            select_action("Skill")
        elif key == hotkeys.get('ultimate', 'e'):
            select_action("Ult")
        elif key == hotkeys.get('stellar_ultimate', 'r'):
            select_action("Stellar")
        

    
    # Fullscreen toggle with 11
    def handle_fullscreen_toggle(event):
        if event.keysym == '1':
            # Track consecutive 1 presses
            if not hasattr(handle_fullscreen_toggle, 'last_press_time'):
                handle_fullscreen_toggle.last_press_time = 0
                handle_fullscreen_toggle.press_count = 0
            
            current_time = event.time
            if current_time - handle_fullscreen_toggle.last_press_time < 500:  # 500ms window
                handle_fullscreen_toggle.press_count += 1
                if handle_fullscreen_toggle.press_count >= 2:  # Two 1s pressed
                    root = content_frame.winfo_toplevel()
                    current_fullscreen = root.attributes('-fullscreen')
                    root.attributes('-fullscreen', not current_fullscreen)
                    handle_fullscreen_toggle.press_count = 0
            else:
                handle_fullscreen_toggle.press_count = 1
            
            handle_fullscreen_toggle.last_press_time = current_time
    
    # Bind hotkeys to the main window
    root = content_frame.winfo_toplevel()
    root.bind('<Key>', handle_hotkey)
    root.bind('<Key-1>', handle_fullscreen_toggle)
    
    # Add End Battle button for dummy fights
    def end_dummy_battle():
        log_msg("Battle ended by player!")
        # Create battle data for star calculation
        battle_data = {
            'character_deaths': character_deaths,
            'character_revives': character_revives
        }
        show_battle_stats(party, enemies, content_frame, level, battle_data)
    
    # Check if any enemies are dummies
    has_dummies = any('Dummy' in e.name for e in enemies)
    if has_dummies:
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
        scrollable_frame = tk.Frame(canvas, bg=bg_color)
        
        scrollable_frame.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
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
        tk.Label(scrollable_frame, text=f"{char.name} - {status_text}", 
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
        
        # Energy and Stellar Charge (for characters only)
        if not is_enemy:
            # Use character-specific max energy if available, otherwise fallback to global constant
            char_data = get_character_stats(char.name)
            if char_data and 'max_energy' in char_data:
                max_energy = char_data['max_energy']
            else:
                constants = get_game_constants()
                max_energy = constants['battle']['max_energy']
            tk.Label(stats_frame, text=f"Energy: {char.energy}/{max_energy}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
            tk.Label(stats_frame, text=f"Stellar Charge: {char.stellar_charge}/{char.max_stellar_charge}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
        # Element and Class
        # Import element icon manager
        from element_icons import element_icon_manager
        
        # Create element frame with icon
        element_frame = tk.Frame(stats_frame, bg=frame_bg)
        element_frame.pack(anchor="w", padx=15)
        
        element_icon = element_icon_manager.get_element_icon(char.element)
        if element_icon:
            # Create icon label
            icon_label = tk.Label(element_frame, image=element_icon, bg=frame_bg)
            icon_label.pack(side="left")
            icon_label.image = element_icon  # Keep a reference
        
        # Element text
        element_text = tk.Label(element_frame, text=f"Element: {char.element}", font=("Arial", 14), bg=frame_bg, fg=fg_color)
        element_text.pack(side="left", padx=(5, 0))
        if not is_enemy:
            tk.Label(stats_frame, text=f"Class: {char.classtype}", font=("Arial", 14), bg=frame_bg, fg=fg_color).pack(anchor="w", padx=15)
        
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
                if effect_type == 'healing_bonus':
                    custom_name = f'+{value}% incoming healing'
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
                    custom_name = f'Shield ({value})'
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
        
        # Close button
        def close_window():
            # Close all stats windows
            for window_name, window in list(open_stats_windows_by_name.items()):
                try:
                    window.destroy()
                except:
                    pass  # Window was already destroyed
            open_stats_windows_by_name.clear()
        
        tk.Button(scrollable_frame, text="Close", command=close_window, 
                 bg="#e74c3c", fg="white", font=("Arial", 14, "bold")).pack(pady=15)
    
    # Initial UI update
    update_ui()
    log_msg("Battle started!")
    log_msg(f"{party[0].name}'s turn!") 

    # After initializing party and enemies in start_battle
    # Initialize enemy_ai_states with default states from enemy_behavior.json
    for e in enemies:
        beh = behavior_data.get(e.name, {})
        default_states = beh.get('states', {})
        # Use the enemy object as the key, not the name, to allow multiple Magma Hurdlers
        enemy_ai_states[e] = dict(default_states)
    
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

def track_enemy_death(enemy, enemies, battle_flags, log_msg):
    """Track when an enemy dies and handle special effects"""
    if enemy.hp <= 0:
        # Check if Bubble Beast died and remove water protection
        if enemy.name == 'Bubble Beast':
            battle_flags['water_protection_active'] = False
            log_msg("Bubble Beast's water protection fades!")
        # Check if Lightning Manifestation died and remove energy gain blocking
        elif enemy.name == 'Lightning Manifestation':
            battle_flags['energy_gain_blocked'] = False
            log_msg("Lightning Manifestation's energy blocking fades!")

def get_total_dr(enemy):
    # Returns total damage reduction, including dr_buff effects
    dr = getattr(enemy, 'dr', 0)
    # Sum all dr_buff effects
    if hasattr(enemy, 'effects'):
        for effect in enemy.effects:
            if effect.get('type') == 'dr_buff':
                dr += effect.get('value', 0)
    return int(dr)

enemies = []
drill_worm_state = {}

# --- Data-driven enemy AI interpreter ---
def run_enemy_ai(enemy, beh, state, party, enemies, log_msg, update_ui, content_frame, idx, next_enemy_turn, character_deaths=None, character_revives=None, battle_flags=None):
    global drill_worm_state
    debug_log(f"run_enemy_ai called for {enemy.name}")
    ai_rules = beh.get('ai', [])
    last_main_target_idx = None  # Track for adjacent attacks
    # Add debug logging for Dummy
    if enemy.name.startswith('Dummy'):
        debug_log(f"Dummy turn - AI rules: {len(ai_rules)}")
        debug_log(f"Dummy state: {state}")
    # Add debug logging for Magma Hurdler
    if enemy.name == "Magma Hurdler":
        debug_log(f"Magma Hurdler turn - AI rules: {len(ai_rules)}")
        debug_log(f"Magma Hurdler state: {state}")
        debug_log(f"Magma Hurdler AI states: {enemy_ai_states.get(enemy, {})}")
    
    # Process enemy passives at turn start
    process_enemy_turn_start_passives(enemy, enemies, log_msg)
    
    # Process enemy effects (including freeze)
    if hasattr(enemy, 'effects'):
        was_frozen = any(effect["type"] == "freeze" and effect["duration"] == 1 for effect in enemy.effects)
        # Process freeze effects immediately (they should expire at turn start)
        for effect in enemy.effects[:]:
            if effect["type"] == "freeze" and "duration" in effect and isinstance(effect["duration"], int):
                effect["duration"] -= 1
                if effect["duration"] <= 0:
                    enemy.effects.remove(effect)
                    log_msg(f"{enemy.name} is no longer frozen!")
        # If enemy was frozen last turn and just thawed, skip their action this turn
        if was_frozen:
            log_msg(f"{enemy.name} is still recovering from being frozen and skips their turn!")
            update_ui()
            content_frame.after(200, next_enemy_turn)
            return
    
    # Check if enemy is currently frozen
    frozen_effect = next((eff for eff in enemy.effects if eff["type"] == "freeze"), None) if hasattr(enemy, 'effects') else None
    if frozen_effect:
        log_msg(f"{enemy.name} is frozen and cannot act this turn!")
        update_ui()
        content_frame.after(200, next_enemy_turn)
        return
    
    # Check if enemy is currently bubbled
    bubble_effect = next((eff for eff in enemy.effects if eff["type"] == "bubble"), None) if hasattr(enemy, 'effects') else None
    if bubble_effect:
        log_msg(f"{enemy.name} is bubbled and cannot act this turn!")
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
        if eval_ai_condition(condition, enemy_ai_states.get(enemy, {}), enemy):
            debug_log(f"Rule matched for {enemy.name}: {condition}")
            actions = rule['do']
            def process_action(action_idx=0):
                nonlocal last_main_target_idx
                targets = []  # Ensure targets is always defined
                if action_idx >= len(actions):
                    update_ui()
                    content_frame.after(200, next_enemy_turn)
                    return
                action = actions[action_idx]
                debug_log(f"Executing action for {enemy.name}: {action}")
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
                        content_frame.after(200, lambda: process_action(action_idx+1))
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
                        if taunted:
                            # If taunt is active, target the most recent taunt
                            # Find the most recent taunt effect
                            most_recent_taunt = None
                            latest_turn = -1
                            for char in taunted:
                                for effect in char.effects:
                                    if effect.get('type') == 'taunt':
                                        # Use turn number or effect order to determine recency
                                        # For now, use the last effect in the list as most recent
                                        if most_recent_taunt is None or char.effects.index(effect) > latest_turn:
                                            most_recent_taunt = char
                                            latest_turn = char.effects.index(effect)
                            
                            if most_recent_taunt:
                                c = most_recent_taunt
                            else:
                                # Fallback to random if no taunt effects found
                                c = random.choice(taunted)
                        else:
                            # Aggro-based targeting
                            alive_characters = [c for c in party if c.hp > 0]
                            if alive_characters:
                                # Create weighted target list based on aggro values
                                weighted_targets = []
                                for char in alive_characters:
                                    # Get aggro value for this character's class
                                    aggro_value = get_class_aggro(char.classtype)
                                    # Add character to weighted list based on aggro
                                    weighted_targets.extend([char] * aggro_value)
                                
                                c = random.choice(weighted_targets)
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
                            final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies, battle_flags=battle_flags)
                            absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                            if absorbed > 0:
                                msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                            if remaining_dmg > 0:
                                c.hp -= remaining_dmg
                                if c.hp < 0: c.hp = 0
                                # Track character death
                                track_character_death(c, character_deaths, character_revives)
                                # Add arrow indicator for element effectiveness
                                arrow = ""
                                if element_multiplier > 1.0:
                                    arrow = " ↑"
                                elif element_multiplier < 1.0:
                                    arrow = " ↓"
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{arrow}", is_crit))
                            else:
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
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
                                final_dmg, is_crit, _ = calculate_damage_with_crit(enemy, adj_target, adjacent_base_dmg, 1, 0, enemies_list=enemies, battle_flags=battle_flags)
                                absorbed, remaining_dmg = apply_damage_with_shield(adj_target, final_dmg)
                                if absorbed > 0:
                                    msg_lines.append(f"{adj_target.name}'s shield absorbs {absorbed} damage!")
                                if remaining_dmg > 0:
                                    adj_target.hp -= remaining_dmg
                                    if adj_target.hp < 0: adj_target.hp = 0
                                    # Track character death
                                    track_character_death(adj_target, character_deaths, character_revives)
                                    # Track damage taken
                                    adj_target.total_damage_taken += remaining_dmg
                                    # Add arrow indicator for element effectiveness (splash damage)
                                    arrow = ""
                                    if element_multiplier > 1.0:
                                        arrow = " ↑"
                                    elif element_multiplier < 1.0:
                                        arrow = " ↓"
                                    msg_lines.append((f"{enemy.name} deals {remaining_dmg} splash damage to {adj_target.name}!{arrow}", is_crit))
                                else:
                                    msg_lines.append((f"{enemy.name} deals {adjacent_base_dmg} splash damage to {adj_target.name} (fully absorbed by shield)!", False))
                        update_ui()
                        for line in msg_lines:
                            if isinstance(line, tuple):
                                log_msg(line[0], line[1])
                            else:
                                log_msg(line)
                        content_frame.after(200, lambda: process_action(action_idx+1))
                        return
                    if 'adjacent' in action:
                        taunted = [c for c in party if c.taunt and c.hp > 0]
                        if taunted:
                            # If taunt is active, target the most recent taunt
                            # Find the most recent taunt effect
                            most_recent_taunt = None
                            latest_turn = -1
                            for char in taunted:
                                for effect in char.effects:
                                    if effect.get('type') == 'taunt':
                                        # Use turn number or effect order to determine recency
                                        # For now, use the last effect in the list as most recent
                                        if most_recent_taunt is None or char.effects.index(effect) > latest_turn:
                                            most_recent_taunt = char
                                            latest_turn = char.effects.index(effect)
                            
                            if most_recent_taunt:
                                c = most_recent_taunt
                            else:
                                # Fallback to random if no taunt effects found
                                c = random.choice(taunted)
                        else:
                            # Aggro-based targeting
                            alive_characters = [c for c in party if c.hp > 0]
                            if alive_characters:
                                # Create weighted target list based on aggro values
                                weighted_targets = []
                                for char in alive_characters:
                                    # Get aggro value for this character's class
                                    aggro_value = get_class_aggro(char.classtype)
                                    # Add character to weighted list based on aggro
                                    weighted_targets.extend([char] * aggro_value)
                                
                                c = random.choice(weighted_targets)
                                main_target_idx = party.index(c)
                                last_main_target_idx = main_target_idx
                            else:
                                # No alive characters, skip this action
                                content_frame.after(200, lambda: process_action(action_idx+1))
                                return
                            base_dmg = action.get('damage', 0)
                            if dmg_modifiers and 'basic' in dmg_modifiers:
                                base_dmg = int(base_dmg * dmg_modifiers['basic'])
                            # Apply damage_dealt_debuff effects
                            if hasattr(enemy, 'effects'):
                                for eff in enemy.effects:
                                    if eff.get('type') == 'damage_dealt_debuff':
                                        base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                            final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies, battle_flags=battle_flags)
                            absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                            if absorbed > 0:
                                msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                            if remaining_dmg > 0:
                                c.hp -= remaining_dmg
                                if c.hp < 0: c.hp = 0
                                # Track damage taken
                                c.total_damage_taken += remaining_dmg
                                # Add arrow indicator for element effectiveness
                                arrow = ""
                                if element_multiplier > 1.0:
                                    arrow = " ↑"
                                elif element_multiplier < 1.0:
                                    arrow = " ↓"
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{arrow}", is_crit))
                            else:
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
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
                                final_dmg, is_crit, _ = calculate_damage_with_crit(enemy, adj_target, adjacent_base_dmg, 1, 0, enemies_list=enemies, battle_flags=battle_flags)
                                absorbed, remaining_dmg = apply_damage_with_shield(adj_target, final_dmg)
                                if absorbed > 0:
                                    msg_lines.append(f"{adj_target.name}'s shield absorbs {absorbed} damage!")
                                if remaining_dmg > 0:
                                    adj_target.hp -= remaining_dmg
                                    if adj_target.hp < 0: adj_target.hp = 0
                                    # Track character death
                                    track_character_death(adj_target, character_deaths, character_revives)
                                    # Add arrow indicator for element effectiveness (splash damage)
                                    arrow = ""
                                    if element_multiplier > 1.0:
                                        arrow = " ↑"
                                    elif element_multiplier < 1.0:
                                        arrow = " ↓"
                                    msg_lines.append((f"{enemy.name} deals {remaining_dmg} splash damage to {adj_target.name}!{arrow}", is_crit))
                                else:
                                    msg_lines.append((f"{enemy.name} deals {adjacent_base_dmg} splash damage to {adj_target.name} (fully absorbed by shield)!", False))
                        update_ui()
                        for line in msg_lines:
                            if isinstance(line, tuple):
                                log_msg(line[0], line[1])
                            else:
                                log_msg(line)
                        content_frame.after(200, lambda: process_action(action_idx+1))
                        return
                    elif action.get('target') == 'all':
                        for c in party:
                            if c.hp > 0:
                                base_dmg = action.get('damage', 0)
                                if dmg_modifiers and 'all' in dmg_modifiers:
                                    base_dmg = int(base_dmg * dmg_modifiers['all'])
                                # Apply damage_dealt_debuff effects
                                if hasattr(enemy, 'effects'):
                                    for eff in enemy.effects:
                                        if eff.get('type') == 'damage_dealt_debuff':
                                            base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                                final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies, battle_flags=battle_flags)
                                absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                                if absorbed > 0:
                                    msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                                if remaining_dmg > 0:
                                    c.hp -= remaining_dmg
                                    if c.hp < 0: c.hp = 0
                                    # Track character death
                                    track_character_death(c, character_deaths, character_revives)
                                    # Track damage taken
                                    c.total_damage_taken += remaining_dmg
                                    # Add arrow indicator for element effectiveness
                                    arrow = ""
                                    if element_multiplier > 1.0:
                                        arrow = " ↑"
                                    elif element_multiplier < 1.0:
                                        arrow = " ↓"
                                    msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{arrow}", is_crit))
                                else:
                                    msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                                if 'energy_drain' in action:
                                    drain = action['energy_drain']
                                    c.energy = max(0, c.energy - drain)
                                    msg_lines.append(f"{c.name} loses {drain} energy!")
                                c.energy += 10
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
                        content_frame.after(200, lambda: process_action(action_idx+1))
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
                                            base_dmg = int(base_dmg * (1 - eff.get('value', 0) / 100))
                                final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(enemy, c, base_dmg, 1, 0, enemies_list=enemies, battle_flags=battle_flags)
                                absorbed, remaining_dmg = apply_damage_with_shield(c, final_dmg)
                                if absorbed > 0:
                                    msg_lines.append(f"{c.name}'s shield absorbs {absorbed} damage!")
                                if remaining_dmg > 0:
                                    c.hp -= remaining_dmg
                                    if c.hp < 0: c.hp = 0
                                    # Track character death
                                    track_character_death(c, character_deaths, character_revives)
                                    # Track damage taken
                                    c.total_damage_taken += remaining_dmg
                                    # Add arrow indicator for element effectiveness
                                    arrow = ""
                                    if element_multiplier > 1.0:
                                        arrow = " ↑"
                                    elif element_multiplier < 1.0:
                                        arrow = " ↓"
                                    msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!{arrow}", is_crit))
                                else:
                                    msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                                if 'energy_drain' in action:
                                    drain = action['energy_drain']
                                    c.energy = max(0, c.energy - drain)
                                    msg_lines.append(f"{c.name} loses {drain} energy!")
                                c.energy += 10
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
                        content_frame.after(200, lambda: process_action(action_idx+1))
                        return
                    else:
                        taunted = [c for c in party if c.taunt and c.hp > 0]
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
                                c.hp -= remaining_dmg
                                if c.hp < 0: c.hp = 0
                                # Track character death
                                track_character_death(c, character_deaths, character_revives)
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {remaining_dmg} damage!", is_crit))
                            else:
                                msg_lines.append((f"{enemy.name} attacks {c.name} for {final_dmg} damage (fully absorbed by shield)!", False))
                            if 'energy_drain' in action:
                                drain = action['energy_drain']
                                c.energy = max(0, c.energy - drain)
                                msg_lines.append(f"{c.name} loses {drain} energy!")
                            c.energy += 10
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
                                chance = status.get('chance', 1.0)
                                if random.random() < chance:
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
                        content_frame.after(200, lambda: process_action(action_idx+1))
                    return
                elif action['type'] == 'energy_drain':
                    amount = action.get('amount', 0)
                    drain_targets = []
                    target_type = action.get('target', 'all_party')
                    if target_type == 'all_party':
                        drain_targets = [c for c in party if c.hp > 0]
                    elif target_type == 'single':
                        # For single target, use the same logic as attack targeting
                        taunted = [c for c in party if c.taunt and c.hp > 0]
                        targets = taunted if taunted else [c for c in party if c.hp > 0]
                        if targets:
                            drain_targets = [random.choice(targets)]
                    
                    for drain_target in drain_targets:
                        old_energy = drain_target.energy
                        drain_target.energy = max(0, drain_target.energy - amount)
                        energy_lost = old_energy - drain_target.energy
                        msg_lines.append((f"{enemy.name} drains {energy_lost} energy from {drain_target.name}!", False))
                    
                    update_ui()
                    for line in msg_lines:
                        log_msg(line)
                    content_frame.after(200, lambda: process_action(action_idx+1))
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
                    content_frame.after(200, lambda: process_action(action_idx+1))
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
                    content_frame.after(200, lambda: process_action(action_idx+1))
                    return
                elif action['type'] == 'set_state':
                    value = action['value']
                    if isinstance(value, str) and value.startswith('state.'):
                        try:
                            expr = value.replace('state.', 'state["')
                            expr = expr.replace(' - ', '"] - ')
                            expr = expr.replace(' + ', '"] + ')
                            expr = expr.replace(' * ', '"] * ')
                            expr = expr.replace(' / ', '"] / ')
                            value_eval = eval(expr, {}, {'state': state})
                            state[action['state']] = value_eval
                        except Exception:
                            pass
                    else:
                        state[action['state']] = value
                    update_ui()
                    content_frame.after(200, lambda: process_action(action_idx+1))
                    return
                elif action['type'] == 'log':
                    msg_lines.append(action['msg'])
                    update_ui()
                    for line in msg_lines:
                        log_msg(line)
                    content_frame.after(200, lambda: process_action(action_idx+1))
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
                    content_frame.after(200, lambda: process_action(action_idx+1))
                    return
                elif action['type'] == 'apply_hail':
                    global hail_active
                    if isinstance(hail_active, list):
                        hail_active[0] = True
                    update_ui()
                    content_frame.after(200, lambda: process_action(action_idx+1))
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
                        content_frame.after(200, lambda: process_action(action_idx+1))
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
                        content_frame.after(200, lambda: process_action(action_idx+1))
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
                    content_frame.after(200, lambda: process_action(action_idx+1))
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
                            log_msg(f"{t.name}'s damage dealt is decreased by {value}% for {duration} turns!", False)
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
                        log_msg(f"{t.name} restores {value} energy!", False)
            action_taken = True
            process_action(0)
            return
    # If no action taken, just move to next enemy
    update_ui()
    content_frame.after(200, next_enemy_turn)
    return False

def eval_ai_condition(condition, state, enemy=None):
    # Add debug logging for Dummy
    if enemy and enemy.name.startswith('Dummy'):
        debug_log(f"Evaluating condition: {condition}")
        debug_log(f"State: {state}")
    # Only supports simple equality checks and self.hp/max_hp for now
    if condition.startswith('state.'):
        try:
            key, rest = condition[6:].split(' == ')
            value = rest.strip()
            if value.isdigit():
                value = int(value)
            elif value.lower() == 'true':
                value = True
            elif value.lower() == 'false':
                value = False
            else:
                value = value.strip("'\"")
            result = state.get(key) == value
            if enemy and enemy.name.startswith('Dummy'):
                debug_log(f"State condition: {key} == {value}, result: {result}")
            return result
        except ValueError:
            # If the condition doesn't contain " == ", treat it as a simple key check
            key = condition[6:]  # Remove "state." prefix
            result = key in state and state[key]
            if enemy and enemy.name.startswith('Dummy'):
                debug_log(f"State condition (simple): {key}, result: {result}")
            return result
    elif condition.startswith('self.') and enemy is not None:
        # Replace self.hp and self.max_hp with actual values
        cond = condition.replace('self.hp', str(enemy.hp)).replace('self.max_hp', str(enemy.max_hp))
        try:
            result = eval(cond, {}, {})
            if enemy.name.startswith('Dummy'):
                debug_log(f"Self condition: {cond}, result: {result}")
            return result
        except Exception:
            if enemy and enemy.name.startswith('Dummy'):
                debug_log(f"Self condition failed: {cond}")
            return False
    elif condition == 'true':
        if enemy and enemy.name.startswith('Dummy'):
            debug_log(f"True condition, result: True")
        return True
    if enemy and enemy.name.startswith('Dummy'):
        debug_log(f"Unknown condition: {condition}, result: False")
    return False

# Add this near the top of the file, after global variables:
enemy_ai_states = {}

def apply_effect_with_source_check(target, effect_type, value, duration, source, **kwargs):
    """
    Apply an effect to a target, replacing any existing effect from the same source.
    This prevents effects from the same source from stacking.
    """
    # Remove any existing effects of the same type from the same source
    target.effects = [eff for eff in target.effects if not (eff.get('type') == effect_type and eff.get('source') == source)]
    
    # Create the new effect
    new_effect = {
        "type": effect_type,
        "value": value,
        "duration": duration,
        "source": source
    }
    
    # Add any additional kwargs to the effect
    new_effect.update(kwargs)
    
    # Apply the new effect
    target.effects.append(new_effect)
    
    return new_effect

# --- Data-driven skill interpreter ---
def run_skill(skill_name, caster, party, enemies, target_idx, log_msg, character_deaths=None, character_revives=None, battle_flags=None):
    # Load skills.json
    with open(os.path.join(DATA_DIR, 'skills.json'), 'r', encoding='utf-8') as f:
        skills_data = json.load(f)
    
    debug_log(f"Looking for skill: '{skill_name}'")
    
    skill_data = next((s for s in skills_data if s['name'] == skill_name), None)
    if not skill_data:
        log_msg(f"Skill {skill_name} not found! (Check skills.json and skill name)")
        return False
    
    # Log the skill being used (costs are handled in do_action)
    # Use generic message for Basic, Skill, Ultimate, Stellar Ultimate
    generic_types = [
        ("Basic Attack", "basic attack"),
        ("Skill", "skill"),
        ("Ultimate", "ultimate"),
        ("Stellar Ultimate", "stellar ultimate")
    ]
    generic_logged = False
    for suffix, label in generic_types:
        if skill_name.endswith(suffix):
            log_msg(f"{caster.name} uses their {label}!")
            generic_logged = True
            break
    if not generic_logged:
        log_msg(f"{caster.name} uses {skill_name}!")
    
    # Targeting
    targets = []
    is_enemy_target = False
    target_type = skill_data.get('target')
    debug_log(f"Skill target type: {target_type}, target_idx: {target_idx}")
    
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
            for t in targets:
                try:
                    amount = eval(amount_expr, {}, {'CASTER': caster, 'math': math})
                except Exception:
                    amount = 0
                
                # Apply ascension bonuses to healing
                if hasattr(caster, 'basic_skill_bonus') and caster.basic_skill_bonus > 0:
                    # Check if this is a basic attack or skill (not ultimate/stellar)
                    if 'Basic Attack' in skill_name or 'Skill' in skill_name:
                        amount = int(amount * (1 + caster.basic_skill_bonus / 100))
                        debug_log(f"[DEBUG] Applied basic_skill_bonus: {caster.basic_skill_bonus}% to {skill_name} healing")
                
                if hasattr(caster, 'ultimate_bonus') and caster.ultimate_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        amount = int(amount * (1 + caster.ultimate_bonus / 100))
                        debug_log(f"[DEBUG] Applied ultimate_bonus: {caster.ultimate_bonus}% to {skill_name} healing")
                
                if hasattr(caster, 'healing_bonus') and caster.healing_bonus > 0:
                    amount = int(amount * (1 + caster.healing_bonus / 100))
                healing_bonus_effects = [e for e in t.effects if e.get('type') == 'healing_bonus']
                for bonus in healing_bonus_effects:
                    amount = int(amount * (1 + bonus.get('value', 0) / 100))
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
                                    amount = int(amount * (1 + bonus_multiplier))
                                    log_msg(f"{t.name} receives {effect.get('value', 20)}% bonus healing from {caster.name}'s passive!")
                
                # Process skill_on_ally passives (like Sunday's debuff removal)
                if target_type == 'ally' and t in targets:
                    for passive in char_data['passive_effects']:
                        if passive.get('trigger') == 'skill_on_ally':
                            effect = passive.get('effect', {})
                            if effect.get('type') == 'remove_debuff':
                                count = effect.get('count', 1)
                                removed_count = 0
                                # Remove debuffs (negative effects)
                                debuffs_to_remove = []
                                for eff in t.effects[:]:
                                    if eff.get('type') in ['def_debuff', 'atk_debuff', 'freeze', 'burn', 'bubble']:
                                        debuffs_to_remove.append(eff)
                                        removed_count += 1
                                        if removed_count >= count:
                                            break
                                
                                for debuff in debuffs_to_remove:
                                    t.effects.remove(debuff)
                                
                                if removed_count > 0:
                                    log_msg(f"{caster.name}'s skill removes {removed_count} debuff(s) from {t.name}!")
                
                # Apply healing debuff effects
                healing_debuff_effects = [e for e in t.effects if e.get('type') == 'healing_debuff']
                for debuff in healing_debuff_effects:
                    debuff_value = debuff.get('value', 0)
                    amount = int(amount * (1 - debuff_value / 100))
                    log_msg(f"{t.name}'s healing is reduced by {debuff_value}% due to healing debuff!")
                
                t.hp += int(amount)
                if t.hp > t.max_hp:
                    t.hp = t.max_hp
                # Track healing done and received
                caster.total_healing_done += int(amount)
                t.total_healing_received += int(amount)
                log_msg(f"{caster.name} heals {t.name} for {int(amount)} HP!")
        elif effect['type'] == 'healing_bonus':
            value = effect.get('value', 0)
            duration = effect.get('duration', 1)
            
            # Check if this is Skip's Stellar Ultimate and he has 5-star ascension
            if skill_name == "Skip's Stellar Ultimate" and hasattr(caster, 'skip_ascension_5') and caster.skip_ascension_5:
                duration += 2
                debug_log(f"[DEBUG] Applied Skip's 5-star ascension: stellar charge buff duration increased by 2 turns")
            
            for t in targets:
                # If this is Skip's Stellar Ultimate, always use 'Skip_Stellar' as the source
                source = f"{caster.name}_Stellar"
                if skill_name == "Skip's Stellar Ultimate":
                    source = "Skip_Stellar"
                t.effects.append({"type": "healing_bonus", "value": value, "duration": duration, "source": source})
                log_msg(f"{t.name} receives {value}% incoming healing bonus for {duration} turns from Skip's Stellar Ultimate!")
        elif effect['type'] == 'damage':
            amount_expr = effect['amount']
            for t in targets:
                try:
                    amount = eval(amount_expr, {}, {'CASTER': caster, 'math': math})
                except Exception:
                    amount = 0
                
                # Apply ascension bonuses
                if hasattr(caster, 'basic_skill_bonus') and caster.basic_skill_bonus > 0:
                    # Check if this is a basic attack or skill (not ultimate/stellar)
                    if 'Basic Attack' in skill_name or 'Skill' in skill_name:
                        amount = int(amount * (1 + caster.basic_skill_bonus / 100))
                        debug_log(f"[DEBUG] Applied basic_skill_bonus: {caster.basic_skill_bonus}% to {skill_name}")
                
                if hasattr(caster, 'ultimate_bonus') and caster.ultimate_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        amount = int(amount * (1 + caster.ultimate_bonus / 100))
                        debug_log(f"[DEBUG] Applied ultimate_bonus: {caster.ultimate_bonus}% to {skill_name}")
                
                # Apply ult_dmg_bonus (Ike's passive)
                if hasattr(caster, 'ult_dmg_bonus') and caster.ult_dmg_bonus > 0:
                    # Check if this is an ultimate or stellar ultimate
                    if 'Ultimate' in skill_name or 'Stellar Ultimate' in skill_name:
                        amount = int(amount * (1 + caster.ult_dmg_bonus / 100))
                        debug_log(f"[DEBUG] Applied ult_dmg_bonus: {caster.ult_dmg_bonus}% to {skill_name}")
                
                debug_log(f"[DEBUG] run_skill: {caster.name} damage effect on {t.name}, amount_expr={amount_expr}, amount={amount}")
                final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(caster, t, int(amount), 1, 0, battle_flags=battle_flags)
                old_hp = t.hp
                t.hp -= final_dmg
                if t.hp < 0: t.hp = 0
                
                # Track character death if this is a party member
                if hasattr(t, 'name') and t in party:
                    track_character_death(t, character_deaths, character_revives)
                
                debug_log(f"[DEBUG] run_skill: {caster.name} dealt {final_dmg} to {t.name} (old_hp={old_hp} new_hp={t.hp})")
                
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
                
                # Track damage dealt
                caster.total_damage_dealt += final_dmg
                if hasattr(t, "total_damage_taken"):
                    t.total_damage_taken += final_dmg
                if hasattr(t, "total_hp_lost"):
                    t.total_hp_lost += (old_hp - t.hp)
                # Add arrow indicator for element effectiveness
                arrow = ""
                if element_multiplier > 1.0:
                    arrow = " ↑"
                elif element_multiplier < 1.0:
                    arrow = " ↓"
                log_msg(f"{caster.name} deals {final_dmg} damage to {t.name}!{arrow}", is_crit=is_crit)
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
                
                if not hasattr(t, 'shield'):
                    t.shield = 0
                t.shield += int(shield_val)
                
                # Use source-aware effect application for shields
                # Shields from the same ability (same source) should not stack
                source = f"{caster.name}_Ult"
                if 'Skill' in skill_name:
                    source = f"{caster.name}_Skill"
                elif 'Stellar Ultimate' in skill_name:
                    source = f"{caster.name}_Stellar"
                elif 'Basic Attack' in skill_name:
                    source = f"{caster.name}_Basic"
                
                apply_effect_with_source_check(t, "shield", int(shield_val), duration, source)
                
                # Apply Noel's ascension 5 bonus: debuff resist for allies
                if hasattr(caster, 'noel_ascension_5') and caster.noel_ascension_5 and ('Ultimate' in skill_name or 'Stellar Ultimate' in skill_name):
                    # Apply debuff resist to all allies, not just the shield target
                    for ally in party:
                        if ally.hp > 0:
                            apply_effect_with_source_check(ally, "debuff_resist", 30, 3, f"{caster.name}_Asc5")
                    log_msg(f"All allies gain 30% debuff resist for 3 turns from Noel's ascension!")
                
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
                # Use source-aware effect application
                source = f"{caster.name}_Ult"
                if 'Skill' in skill_name:
                    source = f"{caster.name}_Skill"
                elif 'Stellar Ultimate' in skill_name:
                    source = f"{caster.name}_Stellar"
                
                apply_effect_with_source_check(t, "def_buff", value, duration, source, is_percentage=True)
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
                
                apply_effect_with_source_check(t, "atk_debuff", value, duration, source)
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
                    
                    apply_effect_with_source_check(t, "def_debuff", value, duration, source)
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
                                log_msg(f"{t.name} resists the damage debuff!")
                            else:
                                log_msg(f"Some enemies resist the damage debuff!")
                            continue
                    
                    # Apply damage dealt debuff (no stacking, replaces existing from same source)
                    apply_effect_with_source_check(t, "damage_dealt_debuff", value, duration, source)
                if effect.get('target') != 'all_enemies':
                    log_msg(f"{t.name} deals {value}% less damage for {duration} turns!")
                else:
                    if effect.get('target') != 'all_enemies':
                        log_msg(f"{t.name} is immune to debuffs!")
                    else:
                        log_msg(f"Some enemies are immune to debuffs!")
        elif effect['type'] == 'crit_dmg_buff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            crit_targets = targets
            if effect.get('target') == 'all_allies':
                crit_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members' crit damage is increased by {value}%!")
            for t in crit_targets:
                apply_effect_with_source_check(t, "crit_dmg_buff", value, duration, f"{caster.name}_Ult")
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name}'s crit damage increases by {value}% for {duration} turns!")
        elif effect['type'] == 'energy_restore':
            value = effect.get('value', 0)
            restore_targets = targets
            if effect.get('target') == 'all_allies':
                restore_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members gain {value} energy!")
            for t in restore_targets:
                t.energy += value
                # Use character-specific max energy if available, otherwise fallback to global constant
                char_data = get_character_stats(t.name)
                if char_data and 'max_energy' in char_data:
                    max_energy = char_data['max_energy']
                else:
                    constants = get_game_constants()
                    max_energy = constants['battle']['max_energy']
                if t.energy > max_energy:
                    t.energy = max_energy
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name} gains {value} energy!")
        elif effect['type'] == 'healing_bonus': 
            value = effect.get('value', 0)
            duration = effect.get('duration', 1)
            heal_targets = targets
            if effect.get('target') == 'all_allies':
                heal_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members' incoming healing is increased by {value}%!")
            for t in heal_targets:
                apply_effect_with_source_check(t, "healing_bonus", value, duration, f"{caster.name}_Stellar")
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name} receives {value}% incoming healing bonus for {duration} turns!")
        elif effect['type'] == 'caster_vulnerability':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            vuln_targets = targets
            if effect.get('target') == 'all_enemies':
                vuln_targets = [e for e in enemies if e.hp > 0]
                log_msg(f"All enemies are more vulnerable to caster character attacks for {duration} turns!")
            for t in vuln_targets:
                apply_effect_with_source_check(t, "caster_vulnerability", value, duration, f"{caster.name}_Stellar")
                if effect.get('target') != 'all_enemies':
                    log_msg(f"{t.name} is more vulnerable to caster character attacks for {duration} turns!")
        elif effect['type'] == 'random_enemies':
            count = effect.get('count', 1)
            living_enemies = [e for e in enemies if e.hp > 0]
            chosen = random.sample(living_enemies, min(count, len(living_enemies)))
            # Apply nested effects to chosen enemies
            for subeffect in effect.get('effects', []):
                for t in chosen:
                    subeff = subeffect.copy()
                    if subeff['type'] == 'damage':
                        try:
                            amount = eval(subeff['amount'], {}, {'CASTER': caster, 'math': math})
                        except Exception:
                            amount = 0
                        final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(caster, t, int(amount), 1, 0, battle_flags=battle_flags)
                        t.hp -= final_dmg
                        if t.hp < 0: t.hp = 0
                        caster.total_damage_dealt += final_dmg
                        # Add arrow indicator for element effectiveness
                        arrow = ""
                        if element_multiplier > 1.0:
                            arrow = " ↑"
                        elif element_multiplier < 1.0:
                            arrow = " ↓"
                        log_msg(f"{caster.name} deals {final_dmg} damage to {t.name}!{arrow}", is_crit=is_crit)
                    elif subeff['type'] == 'def_debuff':
                            value = subeff.get('value', 0)
                            duration = subeff.get('duration', 3)
                            # Check for effect immunity
                            has_effect_immunity = any(eff.get('type') == 'effect_immunity' for eff in t.effects)
                            if not has_effect_immunity:
                                # Remove any existing def_debuff from Tighnari's other ultimates before applying new one
                                if caster.name == "Tighnari":
                                    t.effects = [eff for eff in t.effects if not (eff.get('type') == 'def_debuff' and eff.get('source') in [f"{caster.name}_Ult", f"{caster.name}_Stellar"])]
                                t.effects.append({"type": "def_debuff", "value": value, "duration": duration, "source": f"{caster.name}_Stellar"})
                                log_msg(f"{t.name}'s defense decreases by {value}% for {duration} turns!")
                            else:
                                log_msg(f"{t.name} is immune to debuffs!")
                    elif subeff['type'] == 'freeze':
                        duration = subeff.get('duration', 1)
                        # Check for debuff resist
                        debuff_resist = 0
                        for eff in t.effects:
                            if eff.get('type') == 'debuff_resist':
                                debuff_resist += eff.get('value', 0)
                        
                        # Apply debuff resist (reduce chance of freeze being applied)
                        if debuff_resist > 0:
                            resist_chance = random.randint(1, 100)
                            if resist_chance <= debuff_resist:
                                log_msg(f"{t.name} resists the freeze!")
                                continue
                        
                        t.effects.append({"type": "freeze", "duration": duration, "source": f"{caster.name}_Stellar"})
                        log_msg(f"{t.name} is frozen for {duration} turns!")
        elif effect['type'] == 'random_hits':
            count = effect.get('count', 1)
            living_enemies = [e for e in enemies if e.hp > 0]
            if not living_enemies:
                log_msg("No valid targets for random hits!")
                return True
            # Apply nested effects multiple times to random enemies
            for hit in range(count):
                if living_enemies:  # Re-check in case enemies died
                    chosen = random.choice(living_enemies)
                    for subeffect in effect.get('effects', []):
                        subeff = subeffect.copy()
                        if subeff['type'] == 'damage':
                            try:
                                amount = eval(subeff['amount'], {}, {'CASTER': caster, 'math': math})
                            except Exception:
                                amount = 0
                            final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(caster, chosen, int(amount), 1, 0)
                            chosen.hp -= final_dmg
                            if chosen.hp < 0: chosen.hp = 0
                            caster.total_damage_dealt += final_dmg
                            # Add arrow indicator for element effectiveness
                            arrow = ""
                            if element_multiplier > 1.0:
                                arrow = " ↑"
                            elif element_multiplier < 1.0:
                                arrow = " ↓"
                            log_msg(f"{caster.name} deals {final_dmg} damage to {chosen.name}!{arrow}", is_crit=is_crit)
                        elif subeff['type'] == 'def_debuff':
                            value = subeff.get('value', 0)
                            duration = subeff.get('duration', 3)
                            # Check for effect immunity
                            has_effect_immunity = any(eff.get('type') == 'effect_immunity' for eff in chosen.effects)
                            if not has_effect_immunity:
                                # Remove any existing def_debuff from Tighnari's other ultimates before applying new one
                                if caster.name == "Tighnari":
                                    chosen.effects = [eff for eff in chosen.effects if not (eff.get('type') == 'def_debuff' and eff.get('source') in [f"{caster.name}_Ult", f"{caster.name}_Stellar"])]
                                chosen.effects.append({"type": "def_debuff", "value": value, "duration": duration, "source": f"{caster.name}_Ult"})
                                log_msg(f"{chosen.name}'s defense decreases by {value}% for {duration} turns!")
                            else:
                                log_msg(f"{chosen.name} is immune to debuffs!")
                    # Remove dead enemies from living list
                    if chosen.hp <= 0:
                        living_enemies.remove(chosen)
        elif effect['type'] == 'taunt':
            duration = effect.get('duration', 2)
            for t in targets:
                t.taunt = True
                apply_effect_with_source_check(t, "taunt", 0, duration, f"{caster.name}_Skill")
                log_msg(f"{t.name} taunts all enemies for {duration} turns!")
        elif effect['type'] == 'dr_buff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            for t in targets:
                apply_effect_with_source_check(t, "dr_buff", value, duration, f"{caster.name}_Skill")
                log_msg(f"{t.name} takes {value}% less damage for {duration} turns!")
        elif effect['type'] == 'def_buff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            buff_targets = targets
            if effect.get('target') == 'all_allies':
                buff_targets = [c for c in party if c.hp > 0]
                log_msg(f"All party members' defense is increased by {value}%!")
            for t in buff_targets:
                # Use source-aware effect application
                source = f"{caster.name}_Ult"
                if 'Skill' in skill_name:
                    source = f"{caster.name}_Skill"
                elif 'Stellar Ultimate' in skill_name:
                    source = f"{caster.name}_Stellar"
                
                apply_effect_with_source_check(t, "def_buff", value, duration, source, is_percentage=True)
                if effect.get('target') != 'all_allies':
                    log_msg(f"{t.name}'s defense increases by {value}% for {duration} turns!")
        elif effect['type'] == 'adjacent_splash':
            amount_expr = effect['amount']
            # Only applies if the main target is an enemy and target_idx is valid
            if is_enemy_target and 0 <= target_idx < len(enemies):
                idx = target_idx
                # Find adjacent living enemies
                adj = []
                for direction in [-1, 1]:
                    i = idx + direction
                    while 0 <= i < len(enemies):
                        if enemies[i].hp > 0:
                            adj.append(enemies[i])
                            break
                        i += direction
                for t in adj:
                    try:
                        amount = eval(amount_expr, {}, {'CASTER': caster, 'math': math})
                    except Exception:
                        amount = 0
                    debug_log(f"[DEBUG] run_skill: {caster.name} adjacent_splash effect on {t.name}, amount_expr={amount_expr}, amount={amount}")
                    final_dmg, is_crit, element_multiplier = calculate_damage_with_crit(caster, t, int(amount), 1, 0, battle_flags=battle_flags)
                    old_hp = t.hp
                    t.hp -= final_dmg
                    if t.hp < 0: t.hp = 0
                    debug_log(f"[DEBUG] run_skill: {caster.name} dealt {final_dmg} splash to {t.name} (old_hp={old_hp} new_hp={t.hp})")
                    # Add arrow indicator for element effectiveness
                    arrow = ""
                    if element_multiplier > 1.0:
                        arrow = " ↑"
                    elif element_multiplier < 1.0:
                        arrow = " ↓"
                    log_msg(f"{caster.name} deals {final_dmg} splash damage to {t.name}!{arrow}", is_crit=is_crit)
        elif effect['type'] == 'freeze':
            duration = effect.get('duration', 1)
            chance = effect.get('chance', 1.0)
            
            # Apply Nimrod's 5th ascension: 100% freeze chance on stellar ultimate
            if hasattr(caster, 'nimrod_ascension_5') and caster.nimrod_ascension_5 and 'Stellar Ultimate' in skill_name:
                chance = 1.0
                debug_log(f"[DEBUG] Applied Nimrod's 5-star ascension: freeze chance increased to 100%")
            
            for t in targets:
                # Apply debuff hit rate (increases chance of applying debuffs)
                debuff_hit_rate = 0
                if hasattr(caster, 'debuff_hit_rate'):
                    debuff_hit_rate = caster.debuff_hit_rate
                
                # Check for debuff resist (including base enemy debuff resist)
                debuff_resist = 0
                # Add base debuff resist for enemies
                if hasattr(t, 'base_debuff_resist'):
                    debuff_resist += t.base_debuff_resist
                # Add any additional debuff resist effects
                for eff in t.effects:
                    if eff.get('type') == 'debuff_resist':
                        debuff_resist += eff.get('value', 0)
                
                # Apply debuff resist (reduce chance of freeze being applied)
                if debuff_resist > 0:
                    resist_chance = random.randint(1, 100)
                    # Debuff hit rate reduces the resist chance
                    effective_resist = max(0, debuff_resist - debuff_hit_rate)
                    if resist_chance <= effective_resist:
                        log_msg(f"{t.name} resists the freeze!")
                        continue
                
                if random.random() < chance:
                    apply_effect_with_source_check(t, "freeze", 0, duration, f"{caster.name}_Stellar")
                    log_msg(f"{t.name} is frozen for {duration} turns!")
        elif effect['type'] == 'healing_debuff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 3)
            chance = effect.get('chance', 1.0)
            debuff_targets = targets
            source = f"{caster.name}_Skill"
            if effect.get('target') == 'all_enemies':
                debuff_targets = [e for e in enemies if e.hp > 0]
                log_msg(f"All enemies' healing is decreased by {value}%!")
            for t in debuff_targets:
                # Apply debuff hit rate (increases chance of applying debuffs)
                debuff_hit_rate = 0
                if hasattr(caster, 'debuff_hit_rate'):
                    debuff_hit_rate = caster.debuff_hit_rate
                
                # Check for debuff resist (including base enemy debuff resist)
                debuff_resist = 0
                # Add base debuff resist for enemies
                if hasattr(t, 'base_debuff_resist'):
                    debuff_resist += t.base_debuff_resist
                # Add any additional debuff resist effects
                for eff in t.effects:
                    if eff.get('type') == 'debuff_resist':
                        debuff_resist += eff.get('value', 0)
                
                # Apply debuff resist (reduce chance of debuff being applied)
                if debuff_resist > 0:
                    resist_chance = random.randint(1, 100)
                    # Debuff hit rate reduces the resist chance
                    effective_resist = max(0, debuff_resist - debuff_hit_rate)
                    if resist_chance <= effective_resist:
                        if effect.get('target') != 'all_enemies':
                            log_msg(f"{t.name} resists the healing debuff!")
                        else:
                            log_msg(f"Some enemies resist the healing debuff!")
                        continue
                
                # Check if chance roll succeeds
                if random.random() < chance:
                                    apply_effect_with_source_check(t, "healing_debuff", value, duration, source)
                if effect.get('target') != 'all_enemies':
                    log_msg(f"{t.name}'s healing is decreased by {value}% for {duration} turns!")
        elif effect['type'] == 'damage_dealt_debuff':
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            debuff_targets = targets
            source = f"{caster.name}_Skill"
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
                    t.effects.append({"type": "damage_dealt_debuff", "value": value, "duration": duration, "source": source})
                if effect.get('target') != 'all_enemies':
                    log_msg(f"{t.name}'s damage dealt is decreased by {value}% for {duration} turns!")
        elif effect['type'] in ('crit_rate_buff', 'crit_rate'):
            value = effect.get('value', 0)
            duration = effect.get('duration', 2)
            for t in targets:
                # Use source-aware effect application
                apply_effect_with_source_check(t, "crit_rate_buff", value, duration, f"{caster.name}_Skill")
                # Improved log message for crit rate buff
                log_msg(f"{caster.name} increases {t.name}'s crit rate by {value}%!")
    # ... existing code ...
    # --- Sunday passive: Cleanse latest debuff when using a skill on an ally ---
    if caster.name == 'Sunday' and skill_name == "Sunday's Skill" and targets:
        debuff_types = {"atk_debuff", "def_debuff", "freeze", "caster_vulnerability", "burn"}
        for t in targets:
            # Find latest debuff
            debuffs = [e for e in t.effects if e.get('type') in debuff_types]
            if debuffs:
                latest_debuff = debuffs[-1]
                t.effects.remove(latest_debuff)
                log_msg(f"Sunday cleanses {latest_debuff.get('type','a debuff')} from {t.name}!")
        
        # --- Sunday ascension 3: Give allies next attack damage boost ---
        if hasattr(caster, 'sunday_ascension_3') and caster.sunday_ascension_3:
            for t in targets:
                # Remove any existing next attack boost from Sunday
                t.effects = [e for e in t.effects if not (e.get('type') == 'next_attack_damage_boost' and e.get('source') == 'Sunday_Skill')]
                # Add new next attack boost
                t.effects.append({
                    "type": "next_attack_damage_boost", 
                    "value": 25, 
                    "source": "Sunday_Skill",
                    "description": "Next attack deals 25% more damage"
                })
                log_msg(f"{t.name}'s next attack will deal 25% more damage!")
    
    # --- Sunday ascension 5: Skill gives ATK buff based on Sunday's ATK ---
    if caster.name == 'Sunday' and hasattr(caster, 'sunday_ascension_5') and caster.sunday_ascension_5 and targets:
        if skill_name == "Sunday's Skill":
            # Calculate ATK buff based on Sunday's ATK (1% per 100 ATK)
            atk_buff_percentage = caster.atk / 100  # Use float division instead of integer division
            if atk_buff_percentage > 0:
                for t in targets:
                    # Remove any existing ATK buff from Sunday
                    t.effects = [e for e in t.effects if not (e.get('type') == 'atk_buff' and e.get('source') == 'Sunday_Skill')]
                    # Add new ATK buff effect
                    t.effects.append({
                        "type": "atk_buff", 
                        "value": atk_buff_percentage, 
                        "duration": 2,
                        "source": "Sunday_Skill",
                        "description": f"ATK increased by {atk_buff_percentage}% from Sunday's skill"
                    })
                    log_msg(f"{t.name}'s ATK is increased by {atk_buff_percentage}% from Sunday's skill!")
    
    # --- Ike's 5th ascension: Gain energy and stellar charge when allies hit enemies ---
    if hasattr(caster, 'ike_ascension_5') and caster.ike_ascension_5:
        # Count how many enemies were hit by this ability
        enemies_hit = 0
        for t in targets:
            if hasattr(t, 'hp') and t in enemies and t.hp > 0:
                enemies_hit += 1
        
        if enemies_hit > 0:
            # Find Ike in the party
            for char in party:
                if char.name == 'Ike' and char.hp > 0:
                    # Give Ike energy and stellar charge for each enemy hit
                    gain_energy_and_stellar(char, enemies_hit, battle_flags)
                    if hasattr(char, 'stellar_charge'):
                        char.stellar_charge += enemies_hit
                        if char.stellar_charge > char.max_stellar_charge:
                            char.stellar_charge = char.max_stellar_charge
                    log_msg(f"Ike gains {enemies_hit} energy and {enemies_hit} stellar charge from ally's ability!")
                    break
    
    return True

# Add this at the module level, before any function that uses hail_active
hail_active = [False]

# Debug toggle system
DEBUG_MODE = [False]  # Use list to make it mutable in nested functions

def toggle_debug(enable):
    """Toggle debug mode on/off"""
    DEBUG_MODE[0] = enable

def debug_log(msg):
    """Log message only if debug mode is enabled"""
    if DEBUG_MODE[0]:
        print(f"[DEBUG] {msg}")

# Redeem code system
def process_redeem_code(code):
    """Process redeem codes"""
    if code.lower() == "showdebug":
        toggle_debug(True)
        print("Debug mode enabled!")
        return True
    elif code.lower() == "hidedebug":
        toggle_debug(False)
        print("Debug mode disabled!")
        return True
    return False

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
                from battle import get_enemy_stats
                data = get_enemy_stats(enemy.name)
                passives = data.get('passives', []) if data else []
                # Also check for traits
                traits = data.get('traits', []) if data else []
                passives.extend(traits)
                enemy.passives = passives
            else:
                continue
        for passive in passives:
            if passive.get('trigger') == 'synergy':
                synergy_with = passive.get('synergy_with')
                # Count alive synergy partners
                synergy_partners = [e for e in enemies if getattr(e, 'name', None) == synergy_with and e.hp > 0]
                count = len(synergy_partners)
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

def process_enemy_hp_threshold_passives(enemy):
    """
    For a given enemy, process hp_below_50 passives as defined in their data.
    Applies/removes effects based on current HP.
    """
    passives = getattr(enemy, 'passives', None)
    if not passives:
        # Try to load from enemy data if not present
        if hasattr(enemy, 'name'):
            from battle import get_enemy_stats
            data = get_enemy_stats(enemy.name)
            passives = data.get('passives', []) if data else []
            # Also check for traits
            traits = data.get('traits', []) if data else []
            passives.extend(traits)
            enemy.passives = passives
        else:
            return
    for passive in passives:
        if passive.get('trigger') == 'hp_below_50':
            has_effect = lambda src: any(eff.get('source') == src for eff in enemy.effects)
            for eff in passive.get('effect', []):
                source = eff.get('source')
                if enemy.hp < enemy.max_hp * 0.5:
                    if not has_effect(source):
                        enemy.effects.append(eff.copy())
                        # Optional: log message if desired
                        # log_msg(f"{enemy.name} becomes enraged and gains {eff['type']}!")
                else:
                    before = len(enemy.effects)
                    enemy.effects = [e for e in enemy.effects if e.get('source') != source]
                    # Optional: log message if desired
                    # if has_effect(source) and len(enemy.effects) < before:
                    #     log_msg(f"{enemy.name}'s {eff['type']} from enrage has faded!")

def process_character_battle_start_passives(party, enemies):
    """
    For each character, process battle_start passives as defined in their data.
    Applies effects at the start of battle (e.g., Ike's ATK buff per enemy).
    """
    for char in party:
        if not hasattr(char, 'passive_effects'):
            # Try to load from character data if not present
            char_data = get_character_stats(char.name)
            if char_data and 'passive_effects' in char_data:
                char.passive_effects = char_data['passive_effects']
            else:
                continue
        
        for passive in char.passive_effects:
            if passive.get('trigger') == 'battle_start':
                effect = passive.get('effect', {})
                if effect.get('type') == 'atk_buff_per_enemy':
                    # Ike's passive: ATK buff per enemy
                    enemy_count = len([e for e in enemies if e.hp > 0])
                    value_per_enemy = effect.get('value', 5)
                    max_value = effect.get('max_value', 25)
                    total_buff = min(enemy_count * value_per_enemy, max_value)
                    
                    if total_buff > 0:
                        char.effects.append({
                            "type": "atk_buff",
                            "value": total_buff,
                            "source": "Ike_Passive",
                            "description": f"ATK increased by {total_buff}% from Ike's passive"
                        })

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
                from battle import get_enemy_stats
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
    
    # Check for Bubble Beast and activate water protection
    bubble_beast_alive = any(e.name == 'Bubble Beast' and e.hp > 0 for e in enemies)
    if bubble_beast_alive:
        battle_flags['water_protection_active'] = True
    
    # Check for Lightning Manifestation and activate energy gain blocking
    lightning_manifestation_alive = any(e.name == 'Lightning Manifestation' and e.hp > 0 for e in enemies)
    if lightning_manifestation_alive:
        battle_flags['energy_gain_blocked'] = True
    
    # Also support legacy hail triggers for Dummy (Ice) and test level 17
    if (level is not None and (level.get('id') == 17 or 'Dummy (Ice)' in enemy_names)):
        battle_flags['hail_active'] = True


def process_enemy_turn_start_passives(enemy, enemies, log_msg):
    """
    Process passives that trigger at the start of an enemy's turn.
    """
    passives = getattr(enemy, 'passives', None)
    if not passives:
        # Load from enemy_behavior.json
        import os
        import json
        DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
        try:
            with open(os.path.join(DATA_DIR, 'enemy_behavior.json'), 'r', encoding='utf-8') as f:
                enemy_behavior_data = json.load(f)
            # Flatten the data structure
            all_enemy_data = []
            for section in enemy_behavior_data:
                if 'enemies' in section:
                    all_enemy_data.extend(section['enemies'])
            data = next((e for e in all_enemy_data if e.get('enemy') == enemy.name), None)
            passives = data.get('passives', []) if data else []
            # Also check for traits (synonym for passives)
            traits = data.get('traits', []) if data else []
            passives.extend(traits)
            enemy.passives = passives
        except Exception as e:
            debug_log(f"Error loading enemy behavior data: {e}")
            enemy.passives = []
    
    for passive in passives:
        if passive.get('type') == 'heal_missing_hp':
            # Process heal_missing_hp passive
            percent = passive.get('percent', 0.2)
            cap = passive.get('cap', 5000)
            
            if enemy in enemies:
                idx_e = enemies.index(enemy)
                heal_targets = [enemy]
                # Add adjacent enemies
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
                        log_msg(f"{enemy.name} heals {heal_target.name} for {heal_amt} HP!")
        elif passive.get('type') == 'hail':
            # Process hail passive for ice enemies
            heal_percent = passive.get('heal_percent', 0.1)
            heal_cap = passive.get('heal_cap', 1000)
            damage = passive.get('damage', 250)
            
            # Heal ice enemies
            for e in enemies:
                if e.element == "Ice" and e.hp > 0:
                    heal_amt = int(e.max_hp * heal_percent)
                    heal_amt = min(heal_amt, heal_cap)
                    e.hp += heal_amt
                    if e.hp > e.max_hp:
                        e.hp = e.max_hp
                    log_msg(f"{e.name} heals for {heal_amt} HP from hail!")
            
            # Note: Party damage from hail is handled elsewhere in the code
            # This function only processes enemy passives

# --- Helper: Gain energy and stellar charge ---
def gain_energy_and_stellar(char, amount, battle_flags=None):
    # Get character data for stats
    char_data = get_character_stats(char.name)
    
    # Check if energy gain is blocked (Lightning Manifestation)
    if battle_flags and battle_flags.get('energy_gain_blocked', False):
        return  # Don't gain energy if blocked
    
    # Apply energy gain bonus
    energy_gain_bonus = char_data.get('energy_gain_bonus', 0) if char_data else 0
    stellar_charge_gain_bonus = char_data.get('stellar_charge_gain_bonus', 0) if char_data else 0
    
    # Calculate bonus amounts
    energy_bonus = int(amount * (energy_gain_bonus / 100))
    stellar_bonus = int(amount * (stellar_charge_gain_bonus / 100))
    
    # Total amounts to gain
    energy_gain = amount + energy_bonus
    stellar_gain = amount + stellar_bonus
    
    # Use character-specific max energy if available, otherwise fallback to global constant
    if char_data and 'max_energy' in char_data:
        max_energy = char_data['max_energy']
    else:
        constants = get_game_constants()
        max_energy = constants['battle']['max_energy']
    
    # Gain energy first
    char.energy += energy_gain
    overflow_energy = 0
    if char.energy > max_energy:
        overflow_energy = char.energy - max_energy
        char.energy = max_energy
    
    # Gain stellar charge (including overflow from energy)
    char.stellar_charge += stellar_gain + overflow_energy
    if char.stellar_charge > char.max_stellar_charge:
        char.stellar_charge = char.max_stellar_charge