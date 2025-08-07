# elements.py
# ElementSystem class, ELEMENT_COLORS, and type effectiveness logic

ELEMENT_COLORS = {
    "Neutral": "#696969",
    "Nature": "#188705",
    "Water": "#1e90ff",
    "Ice": "#02dbd8",
    "Wind": "#08bf4c",
    "Lightning": "#eda509",
    "Dark": "#24045a",
    "Light": "#f5e905",
    "Celestial": "#d35af9",
    "Fire": "#ff4500"
}

class ElementSystem:
    def __init__(self):
        self.elements = {
            "Fire": {"tags": ["fire", "offensive"], "weak_to": ["Water"], "strong_against": ["Nature"]},
            "Water": {"tags": ["water", "defensive"], "weak_to": ["Nature"], "strong_against": ["Fire"]},
            "Nature": {"tags": ["nature", "growth"], "weak_to": ["Fire"], "strong_against": ["Water"]},
            "Wind": {"tags": ["wind", "mobile"], "weak_to": ["Ice"], "strong_against": ["Lightning"]},
            "Lightning": {"tags": ["lightning", "electric"], "weak_to": ["Wind"], "strong_against": ["Ice"]},
            "Ice": {"tags": ["ice", "control"], "weak_to": ["Lightning"], "strong_against": ["Wind"]},
            "Dark": {"tags": ["dark", "corrupt"], "weak_to": ["Light"], "strong_against": ["Light"]},
            "Light": {"tags": ["light", "pure"], "weak_to": ["Dark"], "strong_against": ["Dark"]},
            "Neutral": {"tags": ["neutral", "balanced"], "weak_to": [], "strong_against": []},
            "Celestial": {"tags": ["celestial", "divine"], "weak_to": [], "strong_against": []}
        }
        self.special_rules = {
            "magma_hurdler_ice_water_resistance": {
                "target_tags": ["magma_hurdler"],
                "source_tags": ["ice", "water"],
                "effect": "damage_reduction",
                "value": 0.75
            },
            "nimrod_wind_bonus": {
                "target_tags": ["wind"],
                "source_tags": ["nimrod"],
                "effect": "damage_bonus",
                "value": 1.15
            },
            "nimrod_lightning_resistance": {
                "target_tags": ["lightning"],
                "source_tags": ["nimrod"],
                "effect": "damage_reduction",
                "value": 0.95
            }
        }

    def get_element_tags(self, element_name):
        return self.elements.get(element_name, {}).get("tags", [])

    def get_character_tags(self, character):
        tags = self.get_element_tags(character.element)
        tags.append(character.name.lower().replace(" ", "_"))
        tags.append(character.classtype.lower())
        return tags

    def get_enemy_tags(self, enemy):
        tags = self.get_element_tags(enemy.element)
        tags.append(enemy.name.lower().replace(" ", "_"))
        return tags

    def calculate_damage_multiplier(self, attacker, defender):
        multiplier = 1.0
        attacker_element = attacker.element
        defender_element = defender.element
        # Load constants for element multipliers
        try:
            from battle import get_game_constants
            constants = get_game_constants()
            neutral_damage_taken = constants['element_multipliers']['neutral_damage_taken']
            weak_multiplier = constants['element_multipliers']['weak_multiplier']
        except:
            # Fallback values if constants not available
            neutral_damage_taken = 0.9
            weak_multiplier = 0.75
            
        # Special case: Neutral always deals 1.0x, but takes 0.9x (except from Neutral/Celestial)
        if attacker_element == "Neutral":
            multiplier = 1.0
        elif attacker_element == "Celestial":
            if defender_element not in ["Neutral", "Celestial"]:
                multiplier = 1.1
            else:
                multiplier = 1.0
        else:
            # Only apply offensive bonus: attacker's strong_against
            if defender_element in self.elements.get(attacker_element, {}).get("strong_against", []):
                multiplier *= 1.25
            # Apply weak_multiplier if defender is in attacker's weak_to, except for Light, Dark, Neutral, Celestial
            if attacker_element not in ["Light", "Dark", "Neutral", "Celestial"]:
                if defender_element in self.elements.get(attacker_element, {}).get("weak_to", []):
                    multiplier *= weak_multiplier
            # Special cases:
            if (attacker_element, defender_element) in [("Dark", "Light"), ("Light", "Dark")]:
                multiplier *= 1.2
        # Incoming damage to Neutral (except from Neutral/Celestial) is neutral_damage_taken
        if defender_element == "Neutral" and attacker_element not in ["Neutral", "Celestial"]:
            multiplier *= neutral_damage_taken
        # Celestial takes 1.0x from everything
        # Special rules
        attacker_tags = self.get_character_tags(attacker) if hasattr(attacker, 'classtype') else self.get_enemy_tags(attacker)
        defender_tags = self.get_character_tags(defender) if hasattr(defender, 'classtype') else self.get_enemy_tags(defender)
        for rule_name, rule in self.special_rules.items():
            if self._rule_applies(rule, attacker_tags, defender_tags):
                if rule["effect"] == "damage_bonus":
                    multiplier *= rule["value"]
                elif rule["effect"] == "damage_reduction":
                    multiplier *= rule["value"]
        return multiplier

    def _rule_applies(self, rule, attacker_tags, defender_tags):
        source_match = any(tag in attacker_tags for tag in rule["source_tags"])
        target_match = any(tag in defender_tags for tag in rule["target_tags"])
        return source_match and target_match

element_system = ElementSystem()

def add_element_rule(rule_name, source_tags, target_tags, effect, value):
    element_system.special_rules[rule_name] = {
        "source_tags": source_tags,
        "target_tags": target_tags,
        "effect": effect,
        "value": value
    } 